"""Off-IP Reddit thread reader for the social_openai retriever.

Reddit blocks scrapers and rate-limits by source IP, so this module never contacts
reddit.com. It reads a thread's comments through Monid (https://monid.ai), a
pay-per-call gateway, with your own MONID_API_KEY. The gpt-researcher conductor
treats a retriever result as already fetched, and does NOT scrape its link, only when
it carries `raw_content` longer than 100 chars, so the text is returned that way.

(Until v0.16.0 it read the Arctic Shift archive, which Reddit cut off in December 2026.)

Load-bearing invariants:
  * NEVER request a reddit.com URL. A permalink is read only for its post id; every
    request goes to api.monid.ai (see ../x_search/monid.py) and refuses redirects.
  * `>100-or-drop`: a recognized reddit URL must leave the retriever with
    `raw_content` > 100 chars, or be dropped from results; it is never handed back as
    a bare scrapeable href. This also holds with no key and when the reader is off:
    the search snippet is used if it is long enough, and says that it is a snippet.
  * Every thread that could not be read is logged with its reason.

Check your key: python -m gpt_researcher.retrievers.social_openai.reddit_resolver <reddit thread URL>

Stdlib only; no new pip dependency.
"""

import logging
import os
import re
import sys
import threading
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from typing import Any, Dict, List, Optional, Protocol

from ..x_search.monid import NoAnswer, PaidOnce, SourceError, SpendCap, api_key, as_dict, env_int, rows, run

logger = logging.getLogger(__name__)

# --- Configuration (env, all optional with safe defaults) -------------------

def _enabled() -> bool:
    new, old = os.getenv("REDDIT_COMMENTS_ENABLED"), os.getenv("ARCTIC_SHIFT_ENABLED")
    if new is None and old is not None:
        # The switch this one replaced. Whoever had it off, by any value it took for "off", is not charged now.
        return old.strip().lower() in ("1", "true", "yes", "on")
    return (new or "true").strip().lower() not in ("0", "false", "no", "off")


ENABLED = _enabled()
MAX_COMMENTS = env_int("REDDIT_MAX_COMMENTS", 30)
MAX_CHARS = env_int("REDDIT_MAX_CHARS", 6000, least=500)
TIMEOUT = env_int("REDDIT_TIMEOUT", 45)
MAX_CALLS_PER_WINDOW = env_int("REDDIT_MAX_CALLS_PER_WINDOW", 60, least=0)
WINDOW_SECONDS = env_int("REDDIT_WINDOW_SECONDS", 300)
PARALLEL = 4
_MIN_RAW_CONTENT = 100  # conductor's prefetch threshold (must be EXCEEDED)

# --- URL parsing -------------------------------------------------------------

# base36 reddit post id inside a permalink, or a redd.it short link.
_POST_ID_RE = re.compile(r"/comments/([a-z0-9]+)", re.IGNORECASE)
_SHORTLINK_RE = re.compile(r"^/([a-z0-9]+)/?$", re.IGNORECASE)
_ID_OK_RE = re.compile(r"^[a-z0-9]+$", re.IGNORECASE)


def _host_of(url: str) -> str:
    try:
        return (urllib.parse.urlsplit(url.strip()).hostname or "").rstrip(".").lower()
    except ValueError:
        return ""


def is_reddit_url(url: str) -> bool:
    """True for any reddit.com / redd.it input URL (so it is never scraped).

    NOTE: this checks an INPUT permalink for routing only — we never REQUEST it.
    Uses exact host / dotted-suffix matching so `notreddit.com` does not match.
    """
    host = _host_of(url)
    if not host:
        return False
    return (
        host == "reddit.com"
        or host.endswith(".reddit.com")
        or host == "redd.it"
        or host.endswith(".redd.it")
    )


def is_x_url(url: str) -> bool:
    host = _host_of(url)
    return any(host == d or host.endswith("." + d) for d in ("x.com", "twitter.com", "t.co"))


def parse_post_id(url: str) -> Optional[str]:
    """Extract the base36 post id from a Reddit thread permalink, else None.

    Handles www/old/np/m subdomains, trailing slug, comment-permalinks (the
    thread id is still the /comments/<id> segment), query/fragment, and
    redd.it/<id> short links. Returns None for non-thread reddit URLs
    (subreddit / user / search pages) and non-reddit URLs.
    """
    if not url or not is_reddit_url(url):
        return None
    try:
        parts = urllib.parse.urlsplit(url)
    except ValueError:
        return None
    path = parts.path or ""

    m = _POST_ID_RE.search(path)
    if m:
        pid = m.group(1).lower()
        return pid if _ID_OK_RE.match(pid) else None

    # redd.it/<id> short link — id is the whole path
    if _host_of(url) in ("redd.it",) or _host_of(url).endswith(".redd.it"):
        m = _SHORTLINK_RE.match(path)
        if m:
            pid = m.group(1).lower()
            return pid if _ID_OK_RE.match(pid) else None
    return None


# --- Backend -----------------------------------------------------------------

class CommentBackend(Protocol):
    name: str

    def fetch_comments(self, post_id: str) -> List[Dict[str, Any]]:
        """Return a list of comment dicts ({id, body, author, score}) or []."""
        ...


_cap = SpendCap(lambda: MAX_CALLS_PER_WINDOW, lambda: WINDOW_SECONDS)


def _anyapi(key: str, link: str) -> List[Dict[str, Any]]:
    """The first page: about 25 comments, which is what MAX_CHARS holds, plus the post's title and comment count."""
    data = as_dict(run(key, _cap, "anyapi", "/reddit.post_comments", {"url": link, "route": "albatross"}, 0.001, TIMEOUT).get("data"))
    found = [{"id": r.get("id"), "author": r.get("author"), "score": r.get("score"), "body": r.get("body")}
             for r in rows(data.get("comments"))]
    post = as_dict(data.get("post"))
    if isinstance(post.get("title"), str):
        found = [{**c, "thread_title": post["title"], "thread_total": post.get("numComments")} for c in found]
    return found


def _crawl4ai(key: str, link: str) -> List[Dict[str, Any]]:
    out = run(key, _cap, "crawl4ai", "/reddit/post-comments", {"url": link, "limit": 100, "sort": "top"}, 0.001, TIMEOUT)
    return [{"id": r.get("id"), "author": r.get("author"), "score": r.get("score"), "body": r.get("text")}
            for r in rows(out.get("rows"))]


SOURCES = (("anyapi", _anyapi), ("crawl4ai", _crawl4ai))


_BAD_BODIES = {"", "[deleted]", "[removed]", "[deleted by user]"}


def _usable(comments: List[Any]) -> List[Dict[str, Any]]:
    """Comments with words in them. A body that is not text is a broken row, not somebody's opinion."""
    return [c for c in comments if isinstance(c.get("body"), str) and " ".join(c["body"].split()).lower() not in _BAD_BODIES]


class MonidBackend:
    """A thread's comments, best first, from the first source that has any. Raises NoAnswer when none has.

    Different threads are read side by side; the same one is paid for once (see PaidOnce).
    """

    name = "monid"

    def __init__(self) -> None:
        self._threads = PaidOnce()

    def fetch_comments(self, post_id: str) -> List[Dict[str, Any]]:
        if not post_id or not _ID_OK_RE.match(post_id):
            return []
        post_id = post_id.lower()
        key = api_key("its comments are not read")
        return list(self._threads.get(post_id, lambda: self._read(key, post_id)))

    def _read(self, key: str, post_id: str) -> List[Dict[str, Any]]:
        link = f"https://www.reddit.com/comments/{post_id}/"       # an argument for the gateway, never opened here
        problems = []
        for name, source in SOURCES:
            try:
                found = _usable(source(key, link))
                if found:
                    return found
                problem = f"{name}: no readable comments"
            except SourceError as e:
                problem = f"{name}: {e}"
            logger.warning("reddit thread %s: %s", post_id, problem)      # said even when the backup then answers
            problems.append(problem)
        raise NoAnswer("; ".join(problems))


# --- Formatting --------------------------------------------------------------

def _snippet_block(title: str, body: str, note: str) -> str:
    title = (title or "").strip()
    body = (body or "").strip()
    parts = [f"[Reddit thread — {note}]"]
    if title:
        parts.append(title)
    if body:
        parts.append(body)
    return "\n".join(parts).strip()[:MAX_CHARS]


def format_comments(
    comments: List[Dict[str, Any]],
    title: str = "",
    body: str = "",
    max_comments: Optional[int] = None,
    max_chars: Optional[int] = None,
) -> str:
    """A thread's comments as a readable block, after the search title/snippet. Keeps the source's order, which is
    Reddit's own. The header counts the comments that are really in the block."""
    max_comments, max_chars = max_comments or MAX_COMMENTS, max_chars or MAX_CHARS
    usable, seen = [], set()
    for c in _usable(comments):
        text = " ".join(c["body"].split())
        # Dedup by comment id when present, else by normalized body text.
        key = c.get("id") or text.lower()
        if key not in seen:
            seen.add(key)
            usable.append((c, text))

    if not usable:
        return ""
    first = usable[0][0]
    title = first.get("thread_title") or (title or "").strip()
    header = "\n".join(p for p in (title, (body or "").strip()) if p)[:max_chars // 2]
    total = first.get("thread_total")
    of = f"{total} in the thread" if isinstance(total, int) and total >= len(usable) else f"{len(usable)} read"
    shown: List[str] = []
    room = max_chars - len(header) - 60
    for c, text in usable[:max_comments]:
        score = c.get("score")
        line = f"- u/{c.get('author') or '?'}" + (f" (score={score})" if isinstance(score, (int, float)) else "") + f": {text}"
        if shown and len(line) > room:
            break
        shown.append(line if len(line) <= room else line[:room].rstrip() + " …")
        room -= len(line) + 1
    lines = [header, ""] if header else []
    return "\n".join(lines + [f"Top comments ({len(shown)} of {of}):"] + shown).strip()


# --- Resolver ----------------------------------------------------------------

class RedditCommentResolver:
    """Resolve a Reddit URL to comment text via off-IP backends, or fall back to
    the OpenAI snippet. Returns text > 100 chars, or None (caller then DROPS the
    result so a reddit URL is never handed to the scraper)."""

    def __init__(self, backends: Optional[List[CommentBackend]] = None) -> None:
        if backends is not None:
            self.backends = backends
        else:
            self.backends = [MonidBackend()] if ENABLED else []

    def is_reddit_url(self, url: str) -> bool:
        return is_reddit_url(url)

    def prefetch(self, urls: List[str]) -> Dict[Any, Any]:
        """Read several threads side by side, so that resolving them one by one is instant. {(backend, post id): comments
        or what went wrong}, for `resolve`: the cache alone may have forgotten a failure by the time the slowest is done."""
        ids = list(dict.fromkeys(filter(None, map(parse_post_id, urls))))
        if len(ids) < 2 or not self.backends:
            return {}
        with ThreadPoolExecutor(PARALLEL) as pool:
            return dict(zip([(0, i) for i in ids], pool.map(lambda i: self._outcome(self.backends[0], i), ids)))

    @staticmethod
    def _outcome(backend: CommentBackend, post_id: str) -> Any:
        try:
            return backend.fetch_comments(post_id)
        except Exception as e:
            return e

    def resolve(self, url: str, title: str = "", body: str = "", read: Optional[Dict[Any, Any]] = None) -> Optional[str]:
        """Returns comment text (or honest snippet fallback) > 100 chars, else None.

        Guarantees the caller never gets a scrapeable reddit href back: either a
        substantial block is returned, or None (→ caller drops the result).
        `read` holds what came of threads read earlier for the same list; it is added to.
        """
        if not is_reddit_url(url):
            return None  # caller only routes reddit URLs here

        post_id = parse_post_id(url)
        if post_id:
            read = {} if read is None else read
            for n, backend in enumerate(self.backends):
                if (n, post_id) not in read:
                    read[n, post_id] = self._outcome(backend, post_id)
                comments = read[n, post_id]
                if isinstance(comments, NoAnswer):      # no key, no credit, spend cap: the text is written to be shown
                    logger.error("reddit thread %s was not read: %s", post_id, comments)
                    comments = []
                elif isinstance(comments, Exception):   # backend must never break the retriever
                    logger.warning("backend %s failed for t3_%s: %s",
                                   getattr(backend, "name", "?"), post_id, type(comments).__name__)
                    comments = []
                if comments:
                    text = format_comments(comments, title=title, body=body)
                    if len(text) > _MIN_RAW_CONTENT:
                        return text
                    logger.warning("reddit thread %s: its comments are too short to use", post_id)
            # thread known but no comments fetched -> snippet fallback
            fb = _snippet_block(title, body, "comments could not be read; search snippet")
            return fb if len(fb) > _MIN_RAW_CONTENT else None

        # Non-thread reddit URL (subreddit/user/search) -> snippet only, never scrape
        fb = _snippet_block(title, body, "non-thread reddit page; search snippet")
        return fb if len(fb) > _MIN_RAW_CONTENT else None


# --- Process-wide singleton --------------------------------------------------
# The conductor builds a fresh retriever instance per sub-query, so the cache must
# live on a shared singleton (not per-instance) to be process-wide.

_DEFAULT_RESOLVER: Optional["RedditCommentResolver"] = None
_DEFAULT_RESOLVER_LOCK = threading.Lock()


def get_default_resolver() -> "RedditCommentResolver":
    global _DEFAULT_RESOLVER
    if _DEFAULT_RESOLVER is None:
        with _DEFAULT_RESOLVER_LOCK:
            if _DEFAULT_RESOLVER is None:
                _DEFAULT_RESOLVER = RedditCommentResolver()
    return _DEFAULT_RESOLVER


def main() -> int:
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    post_id = parse_post_id(sys.argv[1]) if len(sys.argv) == 2 else None
    if not post_id:
        print("usage: MONID_API_KEY=... python -m gpt_researcher.retrievers.social_openai.reddit_resolver <reddit thread URL>")
        return 2
    if not ENABLED:
        print("FAILED: the reader is switched off (REDDIT_COMMENTS_ENABLED or ARCTIC_SHIFT_ENABLED is false)")
        return 1
    try:
        comments = MonidBackend().fetch_comments(post_id)
    except NoAnswer as e:
        print(f"FAILED: {e}")
        return 1
    print(format_comments(comments, max_comments=3))
    return 0


if __name__ == "__main__":
    sys.exit(main())
