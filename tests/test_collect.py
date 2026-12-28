import json
import os
import unittest
from datetime import datetime, timezone

from trend import feeds, github, papers
from trend.http import decode_body, strip_html

FIX = os.path.join(os.path.dirname(__file__), "fixtures")
SINCE = datetime(2026, 12, 25, tzinfo=timezone.utc)


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return f.read()


class DecodeBodyTest(unittest.TestCase):
    TEXT = "<rss>한글 feed</rss>"

    def test_plain(self):
        self.assertEqual(decode_body(self.TEXT.encode(), None), self.TEXT)

    def test_gzip_when_declared(self):
        import gzip
        self.assertEqual(decode_body(gzip.compress(self.TEXT.encode()), "gzip"), self.TEXT)

    def test_gzip_sent_without_a_header(self):
        import gzip
        self.assertEqual(decode_body(gzip.compress(self.TEXT.encode()), None), self.TEXT)

    def test_deflate(self):
        import zlib
        self.assertEqual(decode_body(zlib.compress(self.TEXT.encode()), "deflate"), self.TEXT)


class StripHtmlTest(unittest.TestCase):
    def test_removes_tags_and_decodes_entities(self):
        self.assertEqual(strip_html("<p>a &amp; <b>b</b>\n c</p>"), "a & b c")

    def test_none_is_empty(self):
        self.assertEqual(strip_html(None), "")

    def test_drops_script_contents(self):
        self.assertEqual(strip_html("x<script>alert(1)</script>y"), "x y")


class TrendingTest(unittest.TestCase):
    def test_parses_saved_page(self):
        repos = github.parse_trending(fixture("trending.html"))
        self.assertEqual(len(repos), 6)
        for r in repos:
            self.assertRegex(r["repo"], r"^[\w.-]+/[\w.-]+$")
            self.assertEqual(r["url"], "https://github.com/" + r["repo"])
            self.assertRegex(r["stars"], r"^[\d,]+$")
            self.assertRegex(r["stars_gained"], r"^[\d,]+$")
        self.assertTrue(any(r["description"] for r in repos))

    def test_unknown_markup_gives_no_repos(self):
        self.assertEqual(github.parse_trending("<html></html>"), [])

    def test_fetch_fails_loudly_when_nothing_parses(self):
        with self.assertRaisesRegex(RuntimeError, "no repos parsed"):
            github.fetch_trending(get=lambda url: "<html></html>")

    def test_repo_details_survives_failed_lookups(self):
        def get(url, headers=None):
            if url.endswith("/languages"):
                return {"Python": 3, "C": 1}
            raise OSError("down")

        def get_raw(url, headers=None):
            raise OSError("down")

        out = github.repo_details("a/b", datetime(2026, 12, 28, tzinfo=timezone.utc), get, get_raw)
        self.assertEqual(out, {"languages": {"Python": 75, "C": 25}})


class PapersTest(unittest.TestCase):
    def test_parses_and_sorts_by_upvotes(self):
        found = papers.parse_daily_papers(json.loads(fixture("daily_papers.json")))
        self.assertEqual(len(found), 4)
        votes = [p["upvotes"] for p in found]
        self.assertEqual(votes, sorted(votes, reverse=True))
        p = found[0]
        self.assertEqual(p["url"], "https://huggingface.co/papers/" + p["paper_id"])
        self.assertEqual(p["arxiv"], "https://arxiv.org/abs/" + p["paper_id"])
        self.assertLessEqual(len(p["summary"]), 700)

    def test_skips_entries_without_id(self):
        self.assertEqual(papers.parse_daily_papers([{"paper": {"title": "x"}}, {}]), [])


class FeedsTest(unittest.TestCase):
    def test_rss_keeps_recent_dated_items_only(self):
        items = feeds.parse_feed(fixture("rss.xml"), "Example", SINCE)
        self.assertEqual([i["url"] for i in items],
                         ["https://example.com/new", "https://example.com/empty"])
        self.assertEqual(items[0]["title"], "New model & API")
        self.assertEqual(items[0]["summary"], "A new model is out.")
        self.assertEqual(items[0]["published"], "2026-12-27")

    def test_atom_keeps_recent_items_only(self):
        items = feeds.parse_feed(fixture("atom.xml"), "Releases", SINCE)
        self.assertEqual([i["url"] for i in items], ["https://example.com/releases/v1.2.0"])
        self.assertEqual(items[0]["summary"], "Adds streaming.")

    def test_broken_source_is_reported_and_others_continue(self):
        pages = {"good": fixture("atom.xml"), "bad": "<rss><channel>"}
        items, failed = feeds.fetch_news(
            [{"name": "Bad", "url": "bad", "site": "https://bad.example/blog"},
             {"name": "Good", "url": "good"}], SINCE,
            get=lambda url: pages[url])
        self.assertEqual(failed, [{"name": "Bad", "url": "https://bad.example/blog"}])
        self.assertEqual(len(items), 1)

    def test_empty_summary_is_filled_from_the_post(self):
        pages = {"feed": fixture("rss.xml"),
                 "https://example.com/empty": "<html><body><nav>Menu Products</nav><main>"
                                              + "Full post text. " * 20 + "</main></body></html>"}
        items, failed = feeds.fetch_news([{"name": "Example", "url": "feed"}], SINCE,
                                         get=lambda url: pages[url])
        self.assertEqual(failed, [])
        self.assertTrue(items[1]["summary"].startswith("Full post text. Full post text."))
        self.assertNotIn("Menu", items[1]["summary"])

    def test_post_text_falls_back_to_description_then_nothing(self):
        page = '<html><head><meta property="og:description" content="Short &amp; clear."></head><body><nav>Menu</nav></body></html>'
        self.assertEqual(feeds.post_text(page), "Short & clear.")
        self.assertEqual(feeds.post_text("<html><body><nav>Menu only</nav></body></html>"), "")


if __name__ == "__main__":
    unittest.main()
