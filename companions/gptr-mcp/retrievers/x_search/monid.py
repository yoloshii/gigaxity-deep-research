"""Client for Monid (https://monid.ai), the pay-per-call gateway behind `x_search` and `social_openai`'s Reddit reader.

It reaches two paths on api.monid.ai with your own MONID_API_KEY and refuses redirects, so the key cannot be carried
to another host. Every paid call carries a `maxCost` and counts against a cap per rolling window. Stdlib only.
"""

import http.client
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from collections import OrderedDict, deque
from concurrent.futures import Future
from typing import Any, Callable, Dict, List, Optional

API = "https://api.monid.ai"
_RUN_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_KEY = re.compile(r"[!-~]+")      # anything else would surface in an HTTP client error, key included


class SourceError(Exception):
    """One source could not answer; the next one may."""


class NoAnswer(Exception):
    """No source can answer. The text is safe to show and log."""


class CapReached(NoAnswer):
    """Our own spend cap refused the call."""


def env_int(name: str, default: int, least: int = 1) -> int:
    try:
        return max(least, int(os.getenv(name, "") or default))
    except ValueError:
        return default


def api_key(consequence: str) -> str:
    key = os.getenv("MONID_API_KEY", "").strip()
    if not key:
        raise NoAnswer(f"MONID_API_KEY is not set, so {consequence}")
    if not _KEY.fullmatch(key):
        raise NoAnswer("MONID_API_KEY contains a space, a line break or another invalid character")
    return key


class SpendCap:
    """At most `calls()` paid calls per `seconds()`, across threads."""

    def __init__(self, calls: Callable[[], int], seconds: Callable[[], int]) -> None:
        self._limit, self._seconds = calls, seconds
        self._lock = threading.Lock()
        self._paid: "deque[float]" = deque()

    def reserve(self) -> None:
        with self._lock:
            now, limit, seconds = time.monotonic(), self._limit(), self._seconds()
            while self._paid and self._paid[0] <= now - seconds:
                self._paid.popleft()
            if len(self._paid) >= limit:
                raise CapReached(f"spend cap: {limit} paid calls in {seconds}s")
            self._paid.append(now)

    def reset(self) -> None:
        with self._lock:
            self._paid.clear()


class PaidOnce:
    """Results by key, so that nothing is bought twice: callers at the same time share one call, and later ones its
    outcome. A failure is remembered too, but only for a minute, and as its text: a kept exception would grow with
    every caller it is raised for."""

    def __init__(self, seconds: float = 600, failed_seconds: float = 60, size: int = 256) -> None:
        self.seconds, self.failed_seconds, self.size = seconds, failed_seconds, size
        self._lock = threading.Lock()
        self._done: "OrderedDict[str, tuple]" = OrderedDict()       # key: (until, result, why there is none)
        self._running: Dict[str, Future] = {}

    def get(self, key: str, fetch: Callable[[], Any]) -> Any:
        with self._lock:
            until, result, failure = self._done.get(key, (0.0, None, None))
            if time.monotonic() < until:
                if failure is not None:
                    raise NoAnswer(failure)
                return result
            self._done.pop(key, None)
            call = self._running.get(key)
            mine = call is None
            if mine:
                call = self._running[key] = Future()
        if not mine:
            result, failure = call.result()
            if failure is not None:
                raise failure[0](failure[1])
            return result
        result, failure, keep = None, None, self.seconds
        try:
            result = fetch()
            return result
        except NoAnswer as e:
            failure, keep = (type(e), str(e)), 0 if isinstance(e, CapReached) else self.failed_seconds
            raise
        except BaseException as e:
            failure, keep = (NoAnswer, f"unexpected {type(e).__name__}"), 0
            raise
        finally:
            with self._lock:
                del self._running[key]
                if keep:
                    self._done[key] = (time.monotonic() + keep, result, failure and failure[1])
                    while len(self._done) > self.size:
                        self._done.popitem(last=False)
            call.set_result((result, failure))

    def reset(self) -> None:
        with self._lock:
            self._done.clear()


class _RefuseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise urllib.error.HTTPError(req.full_url, code, "redirect refused", headers, fp)


_OPENER = urllib.request.build_opener(_RefuseRedirect())


def _http(path: str, key: str, body: Optional[dict], timeout: float) -> Dict[str, Any]:
    headers = {"Authorization": f"Bearer {key}", "Accept": "application/json",
               "User-Agent": "gpt-researcher-social/1"}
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


_GOING = {"READY", "PENDING", "RUNNING"}
_OVER = {"COMPLETED", "FAILED", "ERROR", "CANCELLED", "CANCELED", "STOPPED", "TIMED_OUT", "TIMEOUT"}


def run(key: str, cap: SpendCap, provider: str, endpoint: str, body: dict, max_cost: float, timeout: float) -> Dict[str, Any]:
    """One paid run. Returns the provider's output object."""
    cap.reserve()
    deadline = time.monotonic() + timeout
    out = _http("/v1/run", key, {"provider": provider, "endpoint": endpoint,
                                 "input": {"body": body}, "maxCost": max_cost}, timeout)
    run_id = str(out.get("runId") or "")
    while str(out.get("status")) not in _OVER:
        if not _RUN_ID.fullmatch(run_id):
            raise SourceError("unfinished run without a usable id")
        time.sleep(2)
        left = deadline - time.monotonic()
        if left <= 0:
            raise SourceError(f"no answer in {timeout}s")
        # The run is already paid for, and a status read that fails or makes no sense says nothing about it: ask again.
        try:
            seen = _http(f"/v1/runs/{run_id}", key, None, min(left, 20))
        except SourceError:
            continue
        if str(seen.get("status")) in _GOING | _OVER and str(seen.get("runId") or run_id) == run_id:
            out = seen
    if out.get("status") != "COMPLETED":
        raise SourceError("the run did not complete")
    if as_dict(out.get("providerResponse")).get("httpStatus") != 200:
        raise SourceError("the provider behind Monid returned an error")
    if not isinstance(out.get("output"), dict):
        raise SourceError("the run has no output object")
    return out["output"]


def as_dict(value: Any) -> Dict[str, Any]:
    return value if isinstance(value, dict) else {}


def rows(value: Any) -> List[dict]:
    """A missing list is a broken reply, never 'no results'."""
    if not isinstance(value, list):
        raise SourceError("the reply has no result list")
    return [as_dict(r) for r in value]


class Fetched(dict):
    """A retriever result that carries its text. GPT Researcher's conductor reads `href` and `raw_content`, and its
    quick-search summary `url` and `content`. The second pair is answered but not stored: the planner is given the whole
    list as text, and would pay for everything twice."""

    _ALSO = {"url": "href", "content": "raw_content"}

    def __missing__(self, key):
        return self[self._ALSO[key]]        # KeyError for any other name

    def get(self, key, default=None):
        return super().get(key if key in self else self._ALSO.get(key, key), default)
