"""Native X (Twitter) search retriever for GPT Researcher.

Searches X through Monid (https://monid.ai), a pay-per-call gateway, with your own
MONID_API_KEY. Three search sources sit behind that one key; the next is asked when
one fails or finds nothing. Read-only: the gateway contacts X, this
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
import logging
import os
import re
import sys
from typing import Any, Dict, List, Optional

from .monid import Fetched, NoAnswer, PaidOnce, SourceError, SpendCap, api_key, as_dict, env_int, rows, run as monid_run

logger = logging.getLogger(__name__)

MIN_RAW_CONTENT = 100
_HANDLE = re.compile(r"\w{1,15}", re.ASCII)
_POST_ID = re.compile(r"[0-9]{1,20}")

QUERY_TYPE = "Latest" if os.getenv("X_SEARCH_QUERY_TYPE", "").strip().lower() == "latest" else "Top"
QUERY_LANG = os.getenv("X_SEARCH_QUERY_LANG", "").strip()
FILTER_RETWEETS = os.getenv("X_SEARCH_FILTER_RETWEETS", "true").strip().lower() not in ("0", "false", "no", "off")
MAX_CHARS = env_int("X_SEARCH_MAX_CHARS", 4000, least=100)
TIMEOUT = env_int("X_SEARCH_TIMEOUT", 45)
MAX_CALLS_PER_WINDOW = env_int("X_SEARCH_MAX_CALLS_PER_WINDOW", 60, least=0)
WINDOW_SECONDS = env_int("X_SEARCH_WINDOW_SECONDS", 300)

_cap = SpendCap(lambda: MAX_CALLS_PER_WINDOW, lambda: WINDOW_SECONDS)
_results = PaidOnce()


# --- Sources ------------------------------------------------------------------

def _run(key: str, provider: str, endpoint: str, body: dict, max_cost: float) -> Dict[str, Any]:
    return monid_run(key, _cap, provider, endpoint, body, max_cost, TIMEOUT)


def _anyapi(key: str, query: str, route: str = "lynx", max_cost: float = 0.002) -> List[Dict[str, Any]]:
    out = _run(key, "anyapi", "/twitter.search", {"query": query, "queryType": QUERY_TYPE, "route": route}, max_cost)
    return [{
        "id": r.get("id"), "text": r.get("text"), "handle": r.get("authorUsername"),
        "name": r.get("authorName"), "followers": r.get("authorFollowers"), "created": r.get("createdUtc"),
        "quoted": as_dict(r.get("quotedPost")).get("text"), "likes": r.get("likeCount"),
        "bookmarks": r.get("bookmarkCount"), "reposts": r.get("retweetCount"),
        "replies": r.get("replyCount"), "quotes": r.get("quoteCount"), "views": r.get("viewCount"),
    } for r in rows(as_dict(out.get("data")).get("items"))]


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
    } for r in rows(out.get("results"))]


def _backchannel(key: str, query: str) -> List[Dict[str, Any]]:
    """Seven times the price of the first two, and the most reliable: asked only when they do not settle it."""
    return _anyapi(key, query, "backchannel", 0.0035)


SOURCES = (("anyapi", _anyapi), ("everyinfra", _everyinfra), ("anyapi-backchannel", _backchannel))
AGREE = 2       # sources that must find nothing before "no posts" is believed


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
    return Fetched(href=f"https://x.com/{handle}/status/{post['id']}", title=f"@{handle}: {text[:120]}",
                   body=text[:280], raw_content=raw)


# --- Search -------------------------------------------------------------------

def _ask_sources(query: str, key: str) -> List[Dict[str, Any]]:
    """Results from the first source that has any. [] only when AGREE sources found nothing at all."""
    errors, unusable, empty = [], 0, 0
    for name, source in SOURCES:
        try:
            found = source(key, query)
            posts = [r for r in found if is_post(r)]
            if found and not posts:
                raise SourceError("no row in the reply is a post")
        except SourceError as e:
            logger.warning("x_search: %s failed: %s", name, e)
            errors.append(f"{name}: {e}")
            continue
        results = [r for r in map(format_post, posts) if r]
        if results:
            return results
        unusable += len(posts)
        empty += not posts
        if empty == AGREE:
            break
    if unusable:
        raise NoAnswer(f"{unusable} posts found, all empty or too short to use")
    if empty < min(AGREE, len(SOURCES)):
        raise NoAnswer(f"X was not searched properly: {empty} source(s) found nothing and the rest failed (" + "; ".join(errors) + ")"
                       if empty else "X was not searched, every source failed (" + "; ".join(errors) + ")")
    logger.warning("x_search: no posts for %r", query)
    return []


def find_posts(query: str, key: str) -> List[Dict[str, Any]]:
    """Cached search. Identical searches running at once share one outcome, good or bad."""
    return _results.get(query, lambda: _ask_sources(query, key))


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
            if not query or limit < 1 or not _x_allowed(self.query_domains):
                return []
            key = api_key("X is not searched")
            return [Fetched(r) for r in find_posts(query, key)[:limit]]     # the cache keeps its own copies
        except NoAnswer as e:
            logger.error("x_search: %s", e)
        except Exception as e:      # must never break the conductor
            logger.error("x_search: X was not searched (%s)", type(e).__name__)
        return []


def main() -> int:
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    query = build_query(" ".join(sys.argv[1:]))
    if not query:
        print('usage: MONID_API_KEY=... python -m gpt_researcher.retrievers.x_search.x_search "query"')
        return 2
    try:
        posts = find_posts(query, api_key("X is not searched"))
    except NoAnswer as e:
        print(f"FAILED: {e}")
        return 1
    for r in posts[:3]:
        print(r["raw_content"], end="\n\n")
    print(f"OK: {len(posts)} posts")
    return 0


if __name__ == "__main__":
    sys.exit(main())
