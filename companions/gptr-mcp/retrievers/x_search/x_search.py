"""Native X (Twitter) search retriever for GPT Researcher.

Searches X through Monid (https://monid.ai), a pay-per-call gateway, with your own
MONID_API_KEY. Two search sources sit behind that one key, and the second is asked
when the first fails or finds nothing. Read-only: the gateway contacts X, this
machine never does.

What the rest of GPT Researcher can rely on:
  * Every result carries `raw_content` over 100 characters, or it is dropped. The
    conductor treats longer raw_content as already fetched and does not scrape the
    link, so a bare x.com URL must never be returned.
  * `search()` never raises. Every failure is logged at WARNING or ERROR with its
    reason, and the result is [].
  * Requests go to two fixed paths on api.monid.ai, for two fixed search endpoints.
    Redirects are refused, so the key cannot be carried to another host.
  * Spend is bounded twice: `maxCost` on every paid call, and a process-wide cap on
    paid calls per rolling window.

Check a key without running a whole research job:
    python -m gpt_researcher.retrievers.x_search.x_search "your query"

Stdlib only.
"""

import datetime
import http.client
import json
import logging
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import OrderedDict, deque
from concurrent.futures import Future
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

API = "https://api.monid.ai"
MIN_RAW_CONTENT = 100
_RUN_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_HANDLE = re.compile(r"\w{1,15}", re.ASCII)
_POST_ID = re.compile(r"[0-9]{1,20}")
_KEY = re.compile(r"[!-~]+")      # anything else would surface in an HTTP client error, key included
CACHE_SECONDS = 600
CACHE_MAX = 128


def _env_int(name: str, default: int, least: int = 1) -> int:
    try:
        return max(least, int(os.getenv(name, "") or default))
    except ValueError:
        return default


QUERY_TYPE = "Latest" if os.getenv("X_SEARCH_QUERY_TYPE", "").strip().lower() == "latest" else "Top"
QUERY_LANG = os.getenv("X_SEARCH_QUERY_LANG", "").strip()
FILTER_RETWEETS = os.getenv("X_SEARCH_FILTER_RETWEETS", "true").strip().lower() not in ("0", "false", "no", "off")
MAX_CHARS = _env_int("X_SEARCH_MAX_CHARS", 4000, least=100)
TIMEOUT = _env_int("X_SEARCH_TIMEOUT", 45)
MAX_CALLS_PER_WINDOW = _env_int("X_SEARCH_MAX_CALLS_PER_WINDOW", 60, least=0)
WINDOW_SECONDS = _env_int("X_SEARCH_WINDOW_SECONDS", 300)


class SourceError(Exception):
    """One source could not answer; the next one may."""


class NoAnswer(Exception):
    """The search has no usable answer. The text is safe to show and log."""


# --- HTTP ---------------------------------------------------------------------

class _RefuseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect refused", headers, fp)


_OPENER = urllib.request.build_opener(_RefuseRedirect())


def _http(path: str, key: str, body: Optional[dict], timeout: float) -> Dict[str, Any]:
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json",
               "User-Agent": "gpt-researcher-x-search/1"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=data, headers=headers)
    try:
        with _OPENER.open(req, timeout=timeout) as resp:
            out = json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        reason = {401: "key refused", 402: "no credit left", 403: "key refused"}.get(e.code)
        if reason:
            raise NoAnswer(f"Monid HTTP {e.code}: {reason}") from None
        raise SourceError(f"Monid HTTP {e.code}") from None
    except TimeoutError:
        raise SourceError("Monid: timed out") from None
    except (OSError, ValueError, http.client.HTTPException) as e:
        # Only the type is reported: exception text can quote request headers.
        raise SourceError(f"Monid: unreadable or no reply ({type(e).__name__})") from None
    if not isinstance(out, dict):
        raise SourceError("Monid: the reply is not an object")
    return out


# --- Spend cap ----------------------------------------------------------------

_lock = threading.Lock()
_paid_calls: "deque[float]" = deque()
_cache: "OrderedDict[str, Tuple[float, List[Dict[str, Any]]]]" = OrderedDict()
_in_flight: Dict[str, Future] = {}


def _reserve() -> None:
    """Count one paid call, or refuse it. The conductor runs sub-queries in threads."""
    with _lock:
        now = time.monotonic()
        while _paid_calls and _paid_calls[0] <= now - WINDOW_SECONDS:
            _paid_calls.popleft()
        if len(_paid_calls) >= MAX_CALLS_PER_WINDOW:
            raise NoAnswer(f"spend cap: {MAX_CALLS_PER_WINDOW} paid calls in {WINDOW_SECONDS}s")
        _paid_calls.append(now)


# --- Sources ------------------------------------------------------------------

def _run(key: str, provider: str, endpoint: str, body: dict, max_cost: float) -> Dict[str, Any]:
    """One paid run. Returns the provider's output object."""
    _reserve()
    deadline = time.monotonic() + TIMEOUT
    out = _http("/v1/run", key, {"provider": provider, "endpoint": endpoint,
                                 "input": {"body": body}, "maxCost": max_cost}, TIMEOUT)
    while out.get("status") in ("READY", "PENDING", "RUNNING"):
        run_id = str(out.get("runId") or "")
        if not _RUN_ID.fullmatch(run_id):
            raise SourceError("unfinished run without a usable id")
        time.sleep(2)
        left = deadline - time.monotonic()
        if left <= 0:
            raise SourceError(f"no answer in {TIMEOUT}s")
        out = _http(f"/v1/runs/{run_id}", key, None, left)
    if out.get("status") != "COMPLETED":
        raise SourceError("the run did not complete")
    if _dict(out.get("providerResponse")).get("httpStatus") != 200:
        raise SourceError("the provider behind Monid returned an error")
    if not isinstance(out.get("output"), dict):
        raise SourceError("the run has no output object")
    return out["output"]


def _dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _rows(value: Any) -> List[dict]:
    """A missing list is a broken reply, never 'no results'."""
    if not isinstance(value, list):
        raise SourceError("the reply has no result list")
    return [_dict(r) for r in value]


def _anyapi(key: str, query: str) -> List[Dict[str, Any]]:
    out = _run(key, "anyapi", "/twitter.search",
               {"query": query, "queryType": QUERY_TYPE, "route": "lynx"}, 0.002)
    return [{
        "id": r.get("id"), "text": r.get("text"), "handle": r.get("authorUsername"),
        "name": r.get("authorName"), "followers": r.get("authorFollowers"), "created": r.get("createdUtc"),
        "quoted": _dict(r.get("quotedPost")).get("text"), "likes": r.get("likeCount"),
        "bookmarks": r.get("bookmarkCount"), "reposts": r.get("retweetCount"),
        "replies": r.get("replyCount"), "quotes": r.get("quoteCount"), "views": r.get("viewCount"),
    } for r in _rows(_dict(out.get("data")).get("items"))]


def _everyinfra(key: str, query: str) -> List[Dict[str, Any]]:
    out = _run(key, "everyinfra", "/twitter/search",
               {"keyword": query, "sort": QUERY_TYPE.lower(), "limit": 20}, 0.002)
    return [{
        "id": r.get("id"), "text": r.get("text"), "handle": r.get("author_username"),
        "name": r.get("author_name"), "followers": r.get("author_follower_count"),
        "created": r.get("posted_at"), "likes": r.get("like_count"),
        # This source sends null for zero. A field it did not send at all stays unknown.
        "bookmarks": 0 if r.get("bookmark_count", 0) is None else r.get("bookmark_count"),
        "reposts": r.get("retweet_count"), "replies": r.get("reply_count"),
        "quotes": r.get("quote_count"), "views": r.get("view_count"),
    } for r in _rows(out.get("results"))]


SOURCES = (("anyapi", _anyapi), ("everyinfra", _everyinfra))


# --- Results ------------------------------------------------------------------

def build_query(raw: str) -> str:
    parts = [(raw or "").strip()]
    if not parts[0]:
        return ""
    if FILTER_RETWEETS:
        parts.append("-filter:retweets")
    if QUERY_LANG:
        parts.append(f"lang:{QUERY_LANG}")
    return " ".join(parts)


def _when(value: Any) -> str:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        try:
            return datetime.datetime.fromtimestamp(value, datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        except (OverflowError, ValueError, OSError):
            return ""
    return str(value or "").strip()


def is_post(post: Dict[str, Any]) -> bool:
    return (isinstance(post.get("text"), str) and bool(_HANDLE.fullmatch(str(post.get("handle") or "")))
            and bool(_POST_ID.fullmatch(str(post.get("id") or ""))))


def _cut(text: str) -> str:
    return text if len(text) <= MAX_CHARS else text[:MAX_CHARS].rstrip() + " …"


def format_post(post: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """One retriever result from a well-formed post, or None when it is too thin."""
    text, handle = post["text"].strip(), post["handle"]
    if not text:
        return None
    who = [f"@{handle}" + (f" ({post['name']})" if post.get("name") else "")]
    if post.get("followers") is not None:
        who.append(f"{post['followers']} followers")
    if _when(post.get("created")):
        who.append(_when(post["created"]))
    lines = [f"[X/Twitter post — {' · '.join(who)}]", _cut(text)]
    if isinstance(post.get("quoted"), str) and post["quoted"].strip():
        lines.append(f"Quoting: {_cut(post['quoted'].strip())}")
    # A count the source did not report is left out: absent and zero are different facts.
    counts = [f"{post[k]} {k}" for k in ("likes", "bookmarks", "reposts", "replies", "quotes", "views")
              if post.get(k) is not None]
    if counts:
        lines.append(f"[{', '.join(counts)}]")
    raw = "\n".join(lines)
    if len(raw) <= MIN_RAW_CONTENT:
        return None
    # The link is built here from checked parts, never copied from the reply.
    return {"href": f"https://x.com/{handle}/status/{post['id']}", "title": f"@{handle}: {text[:120]}",
            "body": text[:280], "raw_content": raw}


# --- Search -------------------------------------------------------------------

def _ask_sources(query: str, key: str) -> List[Dict[str, Any]]:
    """Results from the first source that has any. [] only when every source agrees."""
    errors, unusable = [], 0
    for name, source in SOURCES:
        try:
            rows = source(key, query)
            posts = [r for r in rows if is_post(r)]
            if rows and not posts:
                raise SourceError("no row in the reply is a post")
        except SourceError as e:
            logger.warning("x_search: %s failed: %s", name, e)
            errors.append(f"{name}: {e}")
            continue
        results = [r for r in map(format_post, posts) if r]
        if results:
            return results
        unusable += len(posts)
    if len(errors) == len(SOURCES):
        raise NoAnswer("X was not searched, every source failed (" + "; ".join(errors) + ")")
    found = f"{unusable} posts found, all empty or too short to use" if unusable else "no posts found"
    if errors:
        raise NoAnswer(f"{found}, and not every source answered ({'; '.join(errors)})")
    if unusable:
        raise NoAnswer(found)
    logger.warning("x_search: no posts for %r", query)
    return []


def find_posts(query: str, key: str) -> List[Dict[str, Any]]:
    """Cached search. Identical searches running at once share one outcome, good or bad."""
    if not _KEY.fullmatch(key):
        raise NoAnswer("MONID_API_KEY contains a space, a line break or another invalid character")
    with _lock:
        hit = _cache.get(query)
        if hit and time.monotonic() - hit[0] < CACHE_SECONDS:
            return hit[1]
        flight = _in_flight.get(query)
        mine = flight is None
        if mine:
            flight = _in_flight[query] = Future()
    if not mine:
        return flight.result()
    try:
        results = _ask_sources(query, key)
    except BaseException as e:
        with _lock:
            del _in_flight[query]
        flight.set_exception(e)
        raise
    with _lock:
        del _in_flight[query]
        _cache.pop(query, None)
        if results:
            _cache[query] = (time.monotonic(), results)
            while len(_cache) > CACHE_MAX:
                _cache.popitem(last=False)
    flight.set_result(results)
    return results


def _x_allowed(domains: Any) -> bool:
    """False when the caller limited the research to domains that do not include X."""
    if not domains:
        return True
    names = [domains] if isinstance(domains, str) else domains
    hosts = {re.sub(r"^(https?://)?(www\.)?", "", str(d).strip().lower()).split("/")[0] for d in names}
    return bool(hosts & {"x.com", "twitter.com"})


class XSearch:
    """GPT Researcher retriever: [{title, href, body, raw_content}, ...]."""

    def __init__(self, query, query_domains=None, **kwargs) -> None:
        self.query = query
        self.query_domains = query_domains

    def search(self, max_results: int = 10) -> List[Dict[str, Any]]:
        try:
            limit = int(max_results or 10) if max_results != 0 else 0
            query = build_query(self.query)
            key = os.getenv("MONID_API_KEY", "").strip()
            if not query or limit < 1 or not _x_allowed(self.query_domains):
                return []
            if not key:
                raise NoAnswer("MONID_API_KEY is not set, so X is not searched")
            return [dict(r) for r in find_posts(query, key)[:limit]]     # the cache keeps its own copies
        except NoAnswer as e:
            logger.error("x_search: %s", e)
        except Exception as e:      # must never break the conductor
            logger.error("x_search: X was not searched (%s)", type(e).__name__)
        return []


def main() -> int:
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    key = os.getenv("MONID_API_KEY", "").strip()
    query = build_query(" ".join(sys.argv[1:]))
    if not key or not query:
        print('usage: MONID_API_KEY=... python -m gpt_researcher.retrievers.x_search.x_search "query"')
        return 2
    try:
        posts = find_posts(query, key)
    except NoAnswer as e:
        print(f"FAILED: {e}")
        return 1
    for r in posts[:3]:
        print(r["raw_content"], end="\n\n")
    print(f"OK: {len(posts)} posts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
