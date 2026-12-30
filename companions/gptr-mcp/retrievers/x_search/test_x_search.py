"""Offline tests: no request leaves the process.

    python -m unittest gpt_researcher.retrievers.x_search.test_x_search
"""

import io
import json
import os
import threading
import unittest
import urllib.error
from unittest import mock

from . import monid
from . import x_search as xs

TEXT = "a substantive post about the topic " * 3


def anyapi(*posts):
    return {"status": "COMPLETED", "providerResponse": {"httpStatus": 200}, "output": {"data": {"items": list(posts)}}}


def everyinfra(*posts):
    return {"status": "COMPLETED", "providerResponse": {"httpStatus": 200}, "output": {"results": list(posts)}}


def post(n=1, **kw):
    return {"id": str(n), "text": TEXT, "authorUsername": "alice", "createdUtc": 1797897600,
            "likeCount": 10, "bookmarkCount": 25, **kw}


def http_error(code):
    return urllib.error.HTTPError("u", code, "m", {}, io.BytesIO(b"secret body"))


class Base(unittest.TestCase):
    def setUp(self):
        xs._results.reset()
        xs._cap.reset()
        self.requests = []
        for p in (mock.patch.dict(os.environ, {"MONID_API_KEY": "test-key"}), mock.patch.object(monid.time, "sleep"),
                  mock.patch.multiple(xs, MAX_CALLS_PER_WINDOW=60, WINDOW_SECONDS=300, TIMEOUT=45, MAX_CHARS=4000,
                                      QUERY_TYPE="Top", QUERY_LANG="", FILTER_RETWEETS=True)):
            p.start()
            self.addCleanup(p.stop)

    def search(self, *replies, query="topic", n=10):
        replies = list(replies)

        def fake_open(req, timeout=None):
            self.requests.append(req)
            r = replies.pop(0)
            if isinstance(r, Exception):
                raise r
            return io.BytesIO(r if isinstance(r, bytes) else json.dumps(r).encode())
        with mock.patch.object(monid._OPENER, "open", fake_open):
            return xs.XSearch(query).search(n)

    def bodies(self):
        return [json.loads(r.data) for r in self.requests if r.data]


class Search(Base):
    def test_result_is_prefetched_and_carries_engagement(self):
        r = self.search(anyapi(post()))[0]
        self.assertEqual(r["href"], "https://x.com/alice/status/1")
        self.assertGreater(len(r["raw_content"]), 100)
        self.assertIn("10 likes, 25 bookmarks", r["raw_content"])

    def test_request_shape(self):
        self.search(anyapi(post()))
        req = self.requests[0]
        self.assertEqual((req.full_url, req.get_header("Authorization")), ("https://api.monid.ai/v1/run", "Bearer test-key"))
        self.assertLessEqual(self.bodies()[0]["maxCost"], 0.002)

    def test_no_key_makes_no_request_and_says_so(self):
        with mock.patch.dict(os.environ, {"MONID_API_KEY": ""}), self.assertLogs(xs.logger, "ERROR") as log:
            self.assertEqual(self.search(), [])
        self.assertIn("MONID_API_KEY", log.output[0])
        self.assertEqual(self.requests, [])

    def test_second_source_answers_when_the_first_fails(self):
        for bad in (http_error(502), TimeoutError(), b"<html>", {"status": "FAILED"}, anyapi() | {"output": {}},
                    {**anyapi(), "providerResponse": {"httpStatus": 400}}):
            self.setUp()
            row = {"id": "2", "text": TEXT, "author_username": "bob", "like_count": 3, "bookmark_count": None}
            r = self.search(bad, everyinfra(row))
            self.assertEqual(r[0]["href"], "https://x.com/bob/status/2", bad)
            self.assertIn("0 bookmarks", r[0]["raw_content"])

    def test_rows_that_are_not_posts_are_a_failure_not_an_empty_result(self):
        for junk in (None, "error", {}, {"id": "1"}, {"id": "1", "authorUsername": "a", "author_username": "a"}, post(text={"a": 1})):
            self.setUp()
            with self.assertLogs(xs.logger, "ERROR") as log:
                self.assertEqual(self.search(anyapi(junk), everyinfra(junk), anyapi(junk)), [], junk)
            self.assertIn("not searched", log.output[-1])

    def test_one_bad_field_does_not_cost_the_other_posts(self):
        r = self.search(anyapi(post(1, createdUtc=10 ** 30), post(2, quotedPost="x"), post(3)))
        self.assertEqual(len(r), 3)

    def test_key_with_a_line_break_is_refused_and_never_logged(self):
        with mock.patch.dict(os.environ, {"MONID_API_KEY": "test-key\nmore"}), self.assertLogs(xs.logger, "ERROR") as log:
            self.assertEqual(self.search(), [])
        self.assertNotIn("test-key", "".join(log.output))

    def test_exception_text_is_not_logged(self):
        with self.assertLogs(xs.logger, "WARNING") as log:
            self.search(ValueError("Bearer test-key"), OSError("Bearer test-key"), OSError("Bearer test-key"))
        self.assertNotIn("test-key", "".join(log.output))

    def test_no_results_wanted_costs_nothing(self):
        self.assertEqual(self.search(n=0) + self.search(n=-1), [])
        self.assertEqual(self.requests, [])

    def test_identical_searches_at_once_pay_once_whatever_the_outcome(self):
        good = [{"id": "1", "handle": "alice", "text": TEXT}]
        for outcome in (good, [], monid.SourceError("down"), monid.NoAnswer("no credit")):
            self.setUp()
            gate, paid = threading.Barrier(4), []

            def slow(key, query):
                paid.append(query)
                threading.Event().wait(0.1)
                if isinstance(outcome, Exception):
                    raise outcome
                return outcome

            def go():
                gate.wait()
                xs.XSearch("same").search()
            with mock.patch.object(xs, "SOURCES", (("one", slow),)):
                threads = [threading.Thread(target=go) for _ in range(4)]
                [t.start() for t in threads]
                [t.join() for t in threads]
            self.assertEqual((len(paid), xs._results._running), (1, {}), outcome)

    def test_a_source_with_only_thin_posts_does_not_block_the_next(self):
        row = {"id": "2", "text": TEXT, "author_username": "bob"}
        self.assertEqual(len(self.search(anyapi(post(text="hi", likeCount=None, bookmarkCount=None)), everyinfra(row))), 1)

    def test_unconfirmed_empty_is_reported(self):
        for replies in ((anyapi(), http_error(503), http_error(503)), (http_error(503), everyinfra(), http_error(503))):
            self.setUp()
            with self.assertLogs(xs.logger, "ERROR") as log:
                self.assertEqual(self.search(*replies), [])
            self.assertIn("1 source(s) found nothing and the rest failed", log.output[-1])
            self.assertNotIn("no posts", log.output[-1])

    def test_domain_limits_are_respected(self):
        with mock.patch.object(xs, "find_posts", return_value=[{"href": "u"}]) as find:
            self.assertEqual(xs.XSearch("q", query_domains=["reddit.com"]).search(), [])
            find.assert_not_called()
            self.assertEqual(xs.XSearch("q", query_domains=["reddit.com", "https://www.x.com/"]).search(), [{"href": "u"}])

    def test_a_bad_limit_from_config_does_not_raise(self):
        self.assertEqual(len(self.search(anyapi(post()), n="5")), 1)
        self.assertEqual(len(self.search(n=None)), 1)
        with self.assertLogs(xs.logger, "ERROR"):
            self.assertEqual(self.search(n="many"), [])

    def test_a_zero_spend_cap_means_no_paid_calls(self):
        with mock.patch.dict(os.environ, {"CAP": "0"}):
            cap = monid.env_int("CAP", 60, least=0)
        with mock.patch.object(xs, "MAX_CALLS_PER_WINDOW", cap), self.assertLogs(xs.logger, "ERROR"):
            self.assertEqual(self.search(), [])
        self.assertEqual(self.requests, [])

    def test_outcomes_expire_and_are_bounded(self):
        clock, calls = [0.0], []

        def fetch(outcome):
            calls.append(outcome)
            if isinstance(outcome, Exception):
                raise outcome
            return outcome
        once = monid.PaidOnce(seconds=600, failed_seconds=60, size=2)
        with mock.patch.object(monid.time, "monotonic", lambda: clock[0]):
            for at, key, outcome, bought in ((0, "a", 1, 1), (599, "a", 2, 1), (601, "a", 3, 2), (601, "b", 4, 3), (601, "c", 5, 4), (602, "a", 6, 5)):
                clock[0] = at
                once.get(key, lambda: fetch(outcome))
                self.assertEqual(len(calls), bought, (at, key))
            for error, at, bought in ((monid.NoAnswer("x"), 700, 6), (monid.NoAnswer("x"), 759, 6), (monid.NoAnswer("x"), 761, 7),
                                      (monid.CapReached("x"), 900, 8), (monid.CapReached("x"), 900, 9)):
                clock[0] = at
                with self.assertRaises(monid.NoAnswer):
                    once.get("f", lambda: fetch(error))
                self.assertEqual(len(calls), bought, at)

    def test_empty_first_source_is_checked_on_the_second(self):
        self.assertEqual(self.search(anyapi(), everyinfra()), [])
        self.assertEqual([b["provider"] for b in self.bodies()], ["anyapi", "everyinfra"])

    def test_the_dearer_source_is_asked_only_when_the_cheap_ones_do_not_settle_it(self):
        for first, second in ((http_error(502), http_error(503)), (anyapi(), http_error(503)), (http_error(502), everyinfra())):
            self.setUp()
            self.assertEqual(len(self.search(first, second, anyapi(post()))), 1)
            last = self.bodies()[-1]
            self.assertEqual((last["input"]["body"]["route"], last["maxCost"]), ("backchannel", 0.0035))

    def test_total_failure_is_logged_as_an_error(self):
        with self.assertLogs(xs.logger, "ERROR") as log:
            self.assertEqual(self.search(http_error(500), http_error(500), http_error(500)), [])
        self.assertIn("not searched", log.output[-1])

    def test_refused_key_or_no_credit_stops_at_once_and_leaks_nothing(self):
        for code in (401, 402, 403):
            self.setUp()
            with self.assertLogs(xs.logger, "ERROR") as log:
                self.assertEqual(self.search(http_error(code)), [])
            self.assertEqual(len(self.requests), 1)
            self.assertNotIn("secret body", log.output[0])
            self.assertNotIn("test-key", log.output[0])

    def test_pending_run_is_polled(self):
        self.assertEqual(len(self.search({"status": "RUNNING", "runId": "01AB"}, anyapi(post()))), 1)
        self.assertEqual(self.requests[1].full_url, "https://api.monid.ai/v1/runs/01AB")

    def test_run_id_cannot_steer_the_request(self):
        self.search({"status": "RUNNING", "runId": "../wallet/topup"}, everyinfra(), anyapi())
        self.assertEqual({r.full_url for r in self.requests}, {"https://api.monid.ai/v1/run"})

    def test_spend_cap_counts_every_paid_call(self):
        with mock.patch.object(xs, "MAX_CALLS_PER_WINDOW", 1), self.assertLogs(xs.logger, "ERROR") as log:
            self.assertEqual(self.search(http_error(500)), [])
        self.assertEqual(len(self.requests), 1)
        self.assertIn("spend cap", log.output[-1])

    def test_a_caller_cannot_change_the_cache(self):
        self.search(anyapi(post()))[0].pop("raw_content")
        self.assertIn("raw_content", self.search()[0])

    def test_discarded_posts_are_not_reported_as_nothing_found(self):
        for others in ((everyinfra(), anyapi()), (http_error(503), http_error(503))):
            self.setUp()
            with self.assertLogs(xs.logger, "ERROR") as log:
                self.assertEqual(self.search(anyapi(post(text=" ")), *others), [])
            self.assertIn("1 posts found, all empty", log.output[-1])

    def test_a_short_post_does_not_count_as_finding_nothing(self):
        self.assertEqual(len(self.search(anyapi(post(text=" ")), everyinfra(), anyapi(post()))), 1)

    def test_a_confirmed_zero_and_a_failure_are_not_bought_again(self):
        for replies in ((anyapi(), everyinfra()), (http_error(503),) * 3, (http_error(402),)):
            self.setUp()
            self.search(*replies)
            self.assertEqual(self.search(), [])
            self.assertEqual(len(self.requests), len(replies))

    def test_a_bad_status_read_does_not_buy_the_search_twice(self):
        self.assertEqual(len(self.search({"status": "RUNNING", "runId": "01AB"}, http_error(503), anyapi(post()))), 1)
        self.assertEqual(len(self.bodies()), 1)

    def test_quick_search_can_read_the_result(self):
        r = self.search(anyapi(post()))[0]
        self.assertEqual((r["url"], r.get("content")), (r["href"], r["raw_content"]))
        self.assertEqual(str([r]).count("10 likes"), 1)      # the planner gets the list as text and must not pay twice
        self.assertIsNone(r.get("nothing"))
        with self.assertRaises(KeyError):
            r["nothing"]

    def test_a_remembered_failure_does_not_grow(self):
        once, raised = monid.PaidOnce(), []

        def fail():
            raise monid.NoAnswer("why")
        for _ in range(3):
            with self.assertRaisesRegex(monid.NoAnswer, "why") as e:
                once.get("k", fail)
            raised.append(e.exception)
        self.assertEqual(len({id(e) for e in raised}), 3)
        self.assertFalse([x for x in once._done.values() if any(isinstance(v, BaseException) for v in x)])

    def test_everyone_waiting_for_a_call_hears_how_it_ended(self):
        once, go, heard = monid.PaidOnce(), threading.Event(), []

        def fail():
            go.wait(5)
            raise KeyError("odd")

        def ask():
            try:
                once.get("k", fail)
            except Exception as e:
                heard.append(type(e))
        asking = [threading.Thread(target=ask) for _ in range(3)]
        [t.start() for t in asking]
        while len(once._running) < 1:
            threading.Event().wait(0.01)
        threading.Event().wait(0.1)
        go.set()
        [t.join(5) for t in asking]
        self.assertEqual(sorted(t.__name__ for t in heard), ["KeyError", "NoAnswer", "NoAnswer"])

    def test_redirect_is_refused(self):
        with self.assertRaises(urllib.error.HTTPError):
            monid._RefuseRedirect().redirect_request(mock.Mock(full_url="u"), None, 302, "m", {}, "https://evil.example")


class Format(Base):
    def test_unusable_posts_are_dropped(self):
        bad = [post(text=""), post(text="hi", likeCount=None, bookmarkCount=None), post(authorUsername="a/../b"), post(id="1/x"), post(authorUsername=None)]
        self.assertEqual(self.search(anyapi(*bad), everyinfra()), [])

    def test_unreported_count_is_left_out_not_zeroed(self):
        self.assertNotIn("bookmarks", self.search(anyapi(post(bookmarkCount=None)))[0]["raw_content"])

    def test_null_means_zero_only_where_the_source_uses_it(self):
        row = {"id": "2", "text": TEXT, "author_username": "bob"}
        self.assertNotIn("bookmarks", self.search(anyapi(), everyinfra(row))[0]["raw_content"])

    def test_long_post_keeps_its_engagement_line(self):
        self.assertTrue(self.search(anyapi(post(text="x" * 9000)))[0]["raw_content"].endswith("25 bookmarks]"))

    def test_a_small_cap_cuts_the_text_not_the_post(self):
        with mock.patch.object(xs, "MAX_CHARS", 100):
            raw = self.search(anyapi(post(authorName="N" * 200, text="y" * 500)))[0]["raw_content"]
        self.assertIn("y" * 100, raw)


class Registry(unittest.TestCase):
    def test_config_accepts_the_name(self):
        """The whole path a RETRIEVER value takes. Fails when the patch was not applied."""
        from gpt_researcher.actions.retriever import get_retriever
        from gpt_researcher.config.config import Config
        self.assertEqual(Config.parse_retrievers(mock.Mock(), "x_search"), ["x_search"])
        self.assertIs(get_retriever("x_search"), xs.XSearch)


if __name__ == "__main__":
    unittest.main()
