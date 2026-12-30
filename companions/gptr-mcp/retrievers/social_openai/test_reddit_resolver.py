"""Bug-first tests for the Reddit comment resolver.

Run from the gpt-researcher repo root with the project venv:
    .venv/bin/python -m pytest gpt_researcher/retrievers/social_openai/test_reddit_resolver.py
or, dependency-free:
    .venv/bin/python -m unittest gpt_researcher.retrievers.social_openai.test_reddit_resolver

These assert CORRECT behavior (the safety contract), so a regression that
re-opens the "never scrape reddit.com" hole fails the suite. NO test ever
contacts a live network: the Monid client's opener is replaced.
"""

import io
import json
import os
import threading
import unittest
import urllib.error
from unittest import mock

from ..x_search import monid

from . import reddit_resolver as rr
from .reddit_resolver import (
    MonidBackend,
    RedditCommentResolver,
    format_comments,
    is_reddit_url,
    parse_post_id,
)


class TestParsing(unittest.TestCase):
    def test_thread_url_variants_yield_id(self):
        cases = {
            "https://www.reddit.com/r/python/comments/1txuzkb/some_slug/": "1txuzkb",
            "https://old.reddit.com/r/Python/comments/1txuzkb/some_slug": "1txuzkb",
            "https://reddit.com/comments/1txuzkb": "1txuzkb",
            "https://np.reddit.com/r/x/comments/abc123/t/": "abc123",
            # comment permalink — thread id is still the /comments/<id> segment
            "https://www.reddit.com/r/x/comments/1txuzkb/slug/labc999/": "1txuzkb",
            "https://www.reddit.com/r/x/comments/1txuzkb/slug/?utm=1#c": "1txuzkb",
            "https://redd.it/1txuzkb": "1txuzkb",
        }
        for url, expected in cases.items():
            self.assertEqual(parse_post_id(url), expected, url)

    def test_non_thread_reddit_urls_yield_none(self):
        for url in [
            "https://www.reddit.com/r/python/",
            "https://www.reddit.com/user/spez",
            "https://www.reddit.com/search/?q=x",
            "https://reddit.com/",
        ]:
            self.assertIsNone(parse_post_id(url), url)

    def test_non_reddit_hosts_never_parse(self):
        # Look-alike host must NOT be treated as reddit.
        self.assertFalse(is_reddit_url("https://notreddit.com/comments/abc"))
        self.assertIsNone(parse_post_id("https://notreddit.com/comments/abc"))
        self.assertIsNone(parse_post_id("https://example.com/r/x/comments/abc"))

    def test_is_reddit_url(self):
        for u in ["https://reddit.com/x", "https://www.reddit.com/x",
                  "https://old.reddit.com/x", "https://redd.it/abc"]:
            self.assertTrue(is_reddit_url(u), u)
        for u in ["https://notreddit.com/x", "https://example.com",
                  "https://x.com/i", "https://youtube.com/watch"]:
            self.assertFalse(is_reddit_url(u), u)


class TestFormat(unittest.TestCase):
    def test_filters_deleted_and_empty(self):
        comments = [
            {"body": "[deleted]", "author": "a", "score": 5},
            {"body": "", "author": "b", "score": 5},
            {"body": "[removed]", "author": "c", "score": 5},
            {"body": "real content here that is meaningful", "author": "d", "score": 1},
        ]
        out = format_comments(comments, title="T", body="B")
        self.assertIn("real content here", out)
        self.assertNotIn("[deleted]", out)
        self.assertNotIn("[removed]", out)
        self.assertIn("u/d", out)

    def test_prepends_title_and_body(self):
        out = format_comments([{"body": "x" * 50, "author": "z"}], title="MyTitle", body="OPBody")
        self.assertIn("MyTitle", out)
        self.assertIn("OPBody", out)

    def test_preserves_api_order_not_score(self):
        # The source's order is Reddit's own; score must NOT reorder.
        comments = [
            {"body": "low score but first", "author": "a", "score": 1},
            {"body": "high score but second", "author": "b", "score": 99},
        ]
        out = format_comments(comments, max_comments=10)
        self.assertLess(out.index("u/a"), out.index("u/b"))  # API order kept

    def test_dedup_repeated_comments(self):
        # Same comment id returned twice -> rendered once (the real archive case).
        by_id = [
            {"body": "alpha text", "author": "a", "id": "c1"},
            {"body": "alpha text", "author": "a", "id": "c1"},
        ]
        self.assertEqual(format_comments(by_id, max_comments=10).count("alpha text"), 1)
        # No ids: dedup by normalized body text instead.
        by_body = [
            {"body": "beta text", "author": "a"},
            {"body": "beta text", "author": "b"},
        ]
        self.assertEqual(format_comments(by_body, max_comments=10).count("beta text"), 1)

    def test_char_cap(self):
        big = [{"body": "y" * 500, "author": f"u{i}", "score": 0} for i in range(50)]
        out = format_comments(big, max_chars=300)
        self.assertLessEqual(len(out), 302)

    def test_header_counts_what_is_shown(self):
        out = format_comments([{"body": f"{i} " + "y" * 300, "author": f"u{i}"} for i in range(50)], max_chars=1000)
        self.assertIn(f"Top comments ({out.count('- u/')} of 50 read)", out)
        self.assertLess(out.count("- u/"), 5)

    def test_a_long_search_snippet_leaves_room_for_comments(self):
        out = format_comments([{"body": "the comment", "author": "a"}], title="t", body="z" * 20000, max_chars=1000)
        self.assertIn("the comment", out)
        self.assertLessEqual(len(out), 1000)


def done(output):
    return {"status": "COMPLETED", "providerResponse": {"httpStatus": 200}, "output": output}


def crawl4ai(*texts):
    return done({"rows": [{"id": f"c{i}", "author": "a", "score": 3, "text": t} for i, t in enumerate(texts)]})


def anyapi(*texts, post=None):
    return done({"data": {"post": post, "comments": [{"id": f"d{i}", "author": "b", "score": 1, "body": t} for i, t in enumerate(texts)]}})


def http_error(code):
    return urllib.error.HTTPError("u", code, "m", {}, io.BytesIO(b"secret body"))


class TestBackend(unittest.TestCase):
    def setUp(self):
        rr._cap.reset()
        self.requests = []
        for p in (mock.patch.dict(os.environ, {"MONID_API_KEY": "test-key"}), mock.patch.object(monid.time, "sleep"),
                  mock.patch.multiple(rr, MAX_CALLS_PER_WINDOW=60, WINDOW_SECONDS=300, TIMEOUT=45, ENABLED=True)):
            p.start()
            self.addCleanup(p.stop)

    def answers(self, *replies):
        replies = list(replies)

        def fake_open(req, timeout=None):
            self.requests.append(req)
            r = replies.pop(0)
            if isinstance(r, Exception):
                raise r
            return io.BytesIO(json.dumps(r).encode())
        return mock.patch.object(monid._OPENER, "open", fake_open)

    def test_reads_a_thread_from_the_gateway_only(self):
        with self.answers(anyapi("hello")):
            out = MonidBackend().fetch_comments("abc123")
        self.assertEqual([(c["body"], c["author"], c["score"]) for c in out], [("hello", "b", 1)])
        self.assertEqual([r.full_url for r in self.requests], ["https://api.monid.ai/v1/run"])
        sent = json.loads(self.requests[0].data)
        self.assertEqual(sent["input"]["body"]["url"], "https://www.reddit.com/comments/abc123/")
        self.assertLessEqual(sent["maxCost"], 0.001)

    def test_the_block_opens_with_the_post_and_its_real_comment_count(self):
        with self.answers(anyapi("a useful answer " * 10, post={"title": "How do I X?", "numComments": 144})):
            out = RedditCommentResolver().resolve("https://redd.it/abc123")
        self.assertTrue(out.startswith("How do I X?"))
        self.assertIn("Top comments (1 of 144 in the thread)", out)

    def test_redirects_are_refused(self):
        req = urllib.request.Request("https://api.monid.ai/v1/run")
        with self.assertRaises(urllib.error.HTTPError):
            monid._RefuseRedirect().redirect_request(req, None, 302, "Found", {}, "https://www.reddit.com/evil")

    def test_the_backup_answers_when_the_first_fails_or_is_empty(self):
        for bad in (http_error(502), TimeoutError(), {"status": "FAILED"}, done({}), anyapi(), anyapi(None)):
            with self.answers(bad, crawl4ai("from the backup")):
                self.assertEqual(MonidBackend().fetch_comments("abc123")[0]["body"], "from the backup", bad)

    def test_failures_are_remembered_between_prefetch_and_resolve(self):
        for last in (crawl4ai(), http_error(402), http_error(401)):
            self.requests.clear()
            with self.answers(anyapi(), last), self.assertLogs(rr.logger, "ERROR") as log:
                b = MonidBackend()
                for _ in range(3):
                    with self.assertRaises(monid.NoAnswer):
                        b.fetch_comments("abc123")
                self.assertIsNone(RedditCommentResolver(backends=[b]).resolve("https://redd.it/abc123"))
            self.assertEqual(len(self.requests), 2)
            self.assertIn("reddit thread abc123 was not read", log.output[0])

    def test_deleted_or_broken_rows_send_us_to_the_backup(self):
        for useless in (("[deleted]", "[removed]"), ({"a": 1},), (None,), ("  ",)):
            with self.answers(anyapi(*useless), crawl4ai("a real comment")):
                self.assertEqual([c["body"] for c in MonidBackend().fetch_comments("abc123")], ["a real comment"], useless)
        with self.answers(anyapi("fine", {"a": 1}, "[deleted]")):
            self.assertEqual([c["body"] for c in MonidBackend().fetch_comments("abc123")], ["fine"])

    def test_a_bad_status_read_does_not_buy_the_thread_twice(self):
        running = {"runId": "r1", "status": "RUNNING"}
        with self.answers(running, http_error(503), {**anyapi("someone else's"), "runId": "other"}, anyapi("mine")):
            self.assertEqual(MonidBackend().fetch_comments("abc123")[0]["body"], "mine")
        self.assertEqual(sum(q.data is not None for q in self.requests), 1)

    def test_comments_too_short_to_use_are_reported(self):
        with self.answers(anyapi("ok")), self.assertLogs(rr.logger, "WARNING") as log:
            self.assertIsNone(RedditCommentResolver().resolve("https://redd.it/abc123"))
        self.assertIn("abc123: its comments are too short", log.output[0])

    def test_who_had_the_reader_off_is_not_charged(self):
        names = ("REDDIT_COMMENTS_ENABLED", "ARCTIC_SHIFT_ENABLED")
        clean = {k: v for k, v in os.environ.items() if k not in names}
        for new, old, on in ((None, None, True), ("false", None, False), ("true", None, True), ("", None, True), ("off", "true", False), ("true", "false", True),
                             (None, "false", False), (None, "", False), (None, "disabled", False), (None, "true", True), (None, "1", True)):
            env = {**clean, **{k: v for k, v in zip(names, (new, old)) if v is not None}}
            with mock.patch.dict(os.environ, env, clear=True):
                self.assertIs(rr._enabled(), on, (new, old))
        with mock.patch.object(rr, "ENABLED", False), mock.patch.object(rr.sys, "argv", ["x", "https://redd.it/abc123"]), \
             mock.patch("builtins.print") as out, self.answers():
            self.assertEqual(rr.main(), 1)
        self.assertIn("switched off", out.call_args[0][0])
        self.assertEqual(self.requests, [])

    def test_a_status_without_meaning_does_not_buy_the_thread_twice(self):
        running = {"runId": "r1", "status": "RUNNING"}
        for odd in ({}, {"error": "x"}, {"runId": "r1", "status": "WAITING"}, {"status": None}, {"status": {"a": 1}}, {"status": ["COMPLETED"]}):
            self.requests.clear()
            with self.answers(running, odd, anyapi("mine")):
                self.assertEqual(MonidBackend().fetch_comments("abc123")[0]["body"], "mine")
            self.assertEqual(sum(q.data is not None for q in self.requests), 1, odd)

    def test_a_slow_neighbour_does_not_make_a_failed_thread_be_bought_again(self):
        """The failure is remembered for a minute; the other thread of the same list takes longer."""
        clock, bought = [0.0], []

        def source(key, link):
            bought.append(link)
            if "aaa111" in link:
                raise monid.SourceError("down")
            while sum("aaa111" in b for b in bought) < 2:      # let the other one fail at both sources first
                threading.Event().wait(0.01)
            clock[0] += 34
            return [{"id": "1", "body": "words " * 30}]
        resolver = RedditCommentResolver(backends=[MonidBackend()])
        items = [{"href": f"https://redd.it/{i}", "title": "", "body": ""} for i in ("aaa111", "bbb222", "aaa111")]
        from . import social_openai as so
        with mock.patch.dict(os.environ, {"OPENAI_API_KEY": "k"}), mock.patch.object(rr, "SOURCES", (("one", source), ("two", source))), \
             mock.patch.object(monid.time, "monotonic", lambda: clock[0]), mock.patch.object(so, "get_default_resolver", lambda: resolver), \
             mock.patch.object(resolver.backends[0]._threads, "failed_seconds", 30), self.assertLogs(rr.logger, "WARNING"):
            out = so.SocialOpenAIRetriever("q")._enrich_and_select(items, 10)
        self.assertEqual((len(out), len(bought)), (1, 3))

    def test_a_failing_first_source_is_named_even_when_the_backup_answers(self):
        for second in (crawl4ai("fine"), http_error(402)):
            with self.answers(http_error(503), second), self.assertLogs(rr.logger, "WARNING") as log:
                try:
                    MonidBackend().fetch_comments("abc123")
                except monid.NoAnswer:
                    pass
            self.assertIn("reddit thread abc123: anyapi: Monid HTTP 503", log.output[0])

    def test_the_length_limit_holds_for_snippets(self):
        with mock.patch.object(rr, "MAX_CHARS", 500):
            for url in ("https://redd.it/abc123", "https://www.reddit.com/r/python/"):
                self.assertEqual(len(RedditCommentResolver(backends=[]).resolve(url, "T", "z" * 800)), 500)

    def test_no_key_makes_no_request_and_says_so(self):
        with mock.patch.dict(os.environ, {"MONID_API_KEY": ""}), self.answers(), self.assertLogs(rr.logger, "ERROR") as log:
            out = RedditCommentResolver().resolve("https://redd.it/abc123", "T", "a long enough search snippet " * 5)
        self.assertIn("MONID_API_KEY is not set", log.output[0])
        self.assertIn("search snippet", out)
        self.assertEqual(self.requests, [])

    def test_a_refused_key_stops_there_and_is_never_logged(self):
        with self.answers(http_error(402)), self.assertLogs(rr.logger, "ERROR") as log:
            self.assertIsNone(RedditCommentResolver().resolve("https://redd.it/abc123"))
        self.assertIn("no credit left", log.output[0])
        self.assertNotIn("test-key", "".join(log.output))

    def test_the_spend_cap_holds(self):
        with mock.patch.object(rr, "MAX_CALLS_PER_WINDOW", 1), self.answers(anyapi("x"), anyapi("y")):
            b = MonidBackend()
            b.fetch_comments("abc123")
            with self.assertRaisesRegex(monid.NoAnswer, "spend cap"):
                b.fetch_comments("def456")
        self.assertEqual(len(self.requests), 1)

    def test_the_same_thread_at_once_is_paid_for_once(self):
        gate, paid = threading.Barrier(4), []

        def slow(key, link):
            paid.append(link)
            threading.Event().wait(0.1)
            return [{"id": "1", "body": "x"}]
        b = MonidBackend()

        def go():
            gate.wait()
            b.fetch_comments("abc123")
        with mock.patch.object(rr, "SOURCES", (("one", slow),)):
            threads = [threading.Thread(target=go) for _ in range(4)]
            [t.start() for t in threads]
            [t.join() for t in threads]
        self.assertEqual(len(paid), 1)

    def test_bad_post_id_no_request(self):
        with self.answers():
            self.assertEqual(MonidBackend().fetch_comments("../etc"), [])
        self.assertEqual(self.requests, [])


class _FakeBackend:
    name = "fake"

    def __init__(self, comments):
        self._comments = comments

    def fetch_comments(self, post_id):
        return list(self._comments)


class TestResolver(unittest.TestCase):
    def test_thread_resolves_to_comment_text(self):
        comments = [{"body": "a real substantive comment " * 5, "author": "u", "score": 2}]
        r = RedditCommentResolver(backends=[_FakeBackend(comments)])
        out = r.resolve("https://www.reddit.com/r/x/comments/abc123/s/", title="T", body="B")
        self.assertIsNotNone(out)
        self.assertGreater(len(out), 100)
        self.assertIn("a real substantive comment", out)

    def test_thread_no_comments_falls_back_to_snippet(self):
        r = RedditCommentResolver(backends=[_FakeBackend([])])
        long_body = "This is the OpenAI snippet body with enough characters to exceed one hundred chars threshold easily."
        out = r.resolve("https://www.reddit.com/r/x/comments/abc123/s/", title="Q", body=long_body)
        self.assertIsNotNone(out)
        self.assertIn(long_body, out)
        self.assertIn("snippet", out.lower())

    def test_short_snippet_drops_to_none(self):
        # >100-or-drop: a thread with no comments and a tiny snippet -> None
        r = RedditCommentResolver(backends=[_FakeBackend([])])
        out = r.resolve("https://www.reddit.com/r/x/comments/abc123/s/", title="hi", body="short")
        self.assertIsNone(out)

    def test_non_thread_reddit_url_snippet_or_none(self):
        r = RedditCommentResolver(backends=[_FakeBackend([])])
        long_body = "z" * 120
        out = r.resolve("https://www.reddit.com/r/python/", title="Subreddit", body=long_body)
        self.assertIsNotNone(out)
        self.assertGreater(len(out), 100)

    def test_non_reddit_url_returns_none(self):
        r = RedditCommentResolver(backends=[_FakeBackend([{"body": "x" * 200, "author": "a"}])])
        self.assertIsNone(r.resolve("https://example.com/page", title="T", body="B"))

    def test_disabled_backend_still_snippet_or_drop(self):
        # REDDIT_COMMENTS_ENABLED=false path == no backends: never returns a bare href,
        # only snippet (>100) or None. Crucially does NOT raise / does NOT scrape.
        r = RedditCommentResolver(backends=[])
        long_body = "w" * 130
        out = r.resolve("https://www.reddit.com/r/x/comments/abc123/s/", title="", body=long_body)
        self.assertIsNotNone(out)
        self.assertGreater(len(out), 100)

    def test_env_disabled_builds_no_backends(self):
        # Env-driven disable: REDDIT_COMMENTS_ENABLED false -> resolver has no backends
        # (so it never calls the API), but still does snippet-or-drop.
        with mock.patch.object(rr, "ENABLED", False):
            r = RedditCommentResolver()
        self.assertEqual(r.backends, [])

    def test_all_deleted_comments_fall_back_to_op_context(self):
        # A thread whose comments are all [deleted]/[removed] must still carry the
        # OP title/body (>100), never a bare scrapeable href.
        r = RedditCommentResolver(backends=[_FakeBackend([{"body": "[deleted]", "author": "a"}])])
        long_body = ("useful OP context that comfortably exceeds one hundred characters "
                     "so the fallback carries real content here")
        out = r.resolve("https://www.reddit.com/r/x/comments/abc123/s/", title="Q", body=long_body)
        self.assertIsNotNone(out)
        self.assertIn(long_body, out)
        self.assertIn("search snippet", out)


class TestEnrichAndSelect(unittest.TestCase):
    """The retriever-level seam: reddit -> raw_content or drop; never bare href."""

    def setUp(self):
        import os
        p = mock.patch.dict(os.environ, {"OPENAI_API_KEY": "test-key"})
        p.start()
        self.addCleanup(p.stop)
        from .social_openai import SocialOpenAIRetriever
        self.R = SocialOpenAIRetriever

    def _patch_resolver(self, resolver):
        # _enrich_and_select calls get_default_resolver imported into social_openai
        return mock.patch(
            "gpt_researcher.retrievers.social_openai.social_openai.get_default_resolver",
            return_value=resolver,
        )

    def test_reddit_gets_raw_content_non_reddit_passthrough(self):
        comments = [{"body": "useful answer " * 20, "author": "u", "score": 5}]
        resolver = RedditCommentResolver(backends=[_FakeBackend(comments)])
        retr = self.R("q", query_domains=["reddit.com"])
        candidates = [
            {"href": "https://www.reddit.com/r/x/comments/abc123/s/", "title": "T", "body": "B"},
            {"href": "https://youtube.com/watch?v=1", "title": "Y", "body": "snippet"},
        ]
        with self._patch_resolver(resolver):
            out = retr._enrich_and_select(candidates, max_results=10)
        self.assertEqual(len(out), 2)
        reddit_item = [o for o in out if "reddit.com" in o["href"]][0]
        self.assertIn("raw_content", reddit_item)
        self.assertGreater(len(reddit_item["raw_content"]), 100)
        # quick search's summary asks for these two names; the planner prints the whole result and must not see the text twice
        self.assertEqual((reddit_item.get("content"), reddit_item["url"]), (reddit_item["raw_content"], reddit_item["href"]))
        self.assertEqual(str(out).count("Top comments"), 1)
        self.assertNotIn("raw_content", [o for o in out if "youtube.com" in o["href"]][0])  # untouched

    def test_x_links_and_odd_reddit_spellings_never_reach_the_scraper(self):
        retr = self.R("q", query_domains=["x.com", "reddit.com"])
        links = ["https://x.com/a/status/1", "https://mobile.twitter.com/a", "https://t.co/a", "https://www.reddit.com./r/x/", "HTTPS://REDDIT.COM/r/x"]
        with self._patch_resolver(RedditCommentResolver(backends=[])):
            self.assertEqual(retr._enrich_and_select([{"href": u, "title": "", "body": ""} for u in links], 10), [])

    def test_two_links_into_one_thread_are_one_result(self):
        reader = mock.Mock(side_effect=lambda post_id: [{"id": "1", "body": f"about {post_id} " * 20}])
        links = ["https://www.reddit.com/r/x/comments/aaa111/t/", "https://www.reddit.com/r/x/comments/AAA111/t/c9/", "https://redd.it/bbb222", "https://youtube.com/watch?v=1"]
        items = [{"href": u, "title": t, "body": ""} for u, t in zip(links, ("", "The title", "", ""))]
        with self._patch_resolver(RedditCommentResolver(backends=[mock.Mock(fetch_comments=reader)])):
            out = self.R("q")._enrich_and_select(items, 2)
        self.assertEqual([o["href"] for o in out], [links[0], links[2]])
        self.assertTrue(out[0]["raw_content"].startswith("The title"))
        self.assertEqual((items[0]["title"], reader.call_count), ("", 2))         # the caller's list is left as it was

    def test_the_order_of_the_links_does_not_decide_whether_a_thread_survives(self):
        links = [("https://www.reddit.com/r/x/comments/aaa111/t/c9/", "Reddit"), ("https://www.reddit.com/r/x/comments/aaa111/t/", "A title that says what the thread is about " * 3)]
        with self._patch_resolver(RedditCommentResolver(backends=[])):
            for order in (links, links[::-1]):
                out = self.R("q")._enrich_and_select([{"href": u, "title": t, "body": ""} for u, t in order], 5)
                self.assertEqual([o["href"] for o in out], [order[0][0]])
                self.assertIn("what the thread is about", out[0]["raw_content"])

    def test_each_backend_keeps_its_own_outcome(self):
        one, two = mock.Mock(**{"fetch_comments.return_value": [{"id": "1", "body": "short"}]}), mock.Mock(**{"fetch_comments.return_value": []})
        resolver, read = RedditCommentResolver(backends=[one, two]), {}
        with self.assertLogs(rr.logger, "WARNING"):
            self.assertIsNone(resolver.resolve("https://redd.it/abc123", "", "", read))
            self.assertIn("short", resolver.resolve("https://redd.it/abc123", "a longer title " * 8, "", read))
        self.assertEqual((one.fetch_comments.call_count, two.fetch_comments.call_count), (1, 1))

    def test_no_results_wanted_reads_nothing(self):
        backend = mock.Mock()
        with self._patch_resolver(RedditCommentResolver(backends=[backend])):
            for n in (0, -1):
                self.assertEqual(self.R("q")._enrich_and_select([{"href": f"https://redd.it/abc{i}"} for i in range(4)], n), [])
        backend.fetch_comments.assert_not_called()

    def test_a_link_seen_bare_and_then_with_a_title_keeps_the_title(self):
        import sys
        ns = __import__("types").SimpleNamespace
        url = "https://youtube.com/watch?v=1"
        reply = ns(output=[ns(action=ns(sources=[ns(url=url), ns(url=url, title="You")])), ns(content=[ns(annotations=[ns(url=url, title="The title")])])])
        client = mock.Mock(**{"responses.create.return_value": reply})
        with mock.patch.dict(sys.modules, {"openai": mock.Mock(OpenAI=lambda **kw: client)}):
            self.assertEqual(self.R("q", query_domains=["youtube.com"]).search(), [{"href": url, "body": "", "title": "The title"}])

    def test_unresolvable_reddit_is_dropped_never_bare(self):
        resolver = RedditCommentResolver(backends=[_FakeBackend([])])  # no comments
        retr = self.R("q", query_domains=["reddit.com"])
        candidates = [
            {"href": "https://www.reddit.com/r/x/comments/abc123/s/", "title": "hi", "body": "x"},  # tiny -> drop
            {"href": "https://youtube.com/watch?v=1", "title": "Y", "body": "B"},
        ]
        with self._patch_resolver(resolver):
            out = retr._enrich_and_select(candidates, max_results=10)
        # The reddit item MUST be gone (no bare reddit href to the scraper)
        self.assertTrue(all("reddit.com" not in o.get("href", "") for o in out))
        self.assertEqual(len(out), 1)

    def test_backfill_keeps_count_when_reddit_dropped(self):
        resolver = RedditCommentResolver(backends=[_FakeBackend([])])  # all reddit unresolvable
        retr = self.R("q", query_domains=["reddit.com"])
        # First two are unresolvable reddit; later non-reddit should backfill.
        candidates = [
            {"href": "https://www.reddit.com/r/x/comments/aaa111/s/", "title": "h", "body": "x"},
            {"href": "https://www.reddit.com/r/x/comments/bbb222/s/", "title": "h", "body": "x"},
            {"href": "https://vimeo.com/a", "title": "1", "body": "b"},
            {"href": "https://youtube.com/b", "title": "2", "body": "b"},
        ]
        with self._patch_resolver(resolver):
            out = retr._enrich_and_select(candidates, max_results=2)
        self.assertEqual(len(out), 2)
        self.assertTrue(all("reddit.com" not in o["href"] for o in out))

    def test_resolver_unavailable_drops_reddit_keeps_rest(self):
        # If resolver setup itself raises, reddit URLs must still be dropped (never
        # scraped) and non-reddit results kept — the safety invariant must not
        # depend on the resolver being constructible.
        retr = self.R("q", query_domains=["reddit.com"])
        candidates = [
            {"href": "https://www.reddit.com/r/x/comments/abc/s/", "title": "T", "body": "B"},
            {"href": "https://vimeo.com/a", "title": "V", "body": "b"},
        ]
        with mock.patch(
            "gpt_researcher.retrievers.social_openai.social_openai.get_default_resolver",
            side_effect=RuntimeError("boom"),
        ):
            out = retr._enrich_and_select(candidates, max_results=10)
        self.assertTrue(all("reddit.com" not in o.get("href", "") for o in out))
        self.assertEqual(len(out), 1)


if __name__ == "__main__":
    unittest.main()
