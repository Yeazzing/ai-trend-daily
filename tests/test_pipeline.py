import json
import os
import tempfile
import unittest
from datetime import date

from trend import history, render, report, summarize

TODAY = date(2026, 12, 28)


def repo(name, **extra):
    return {"repo": name, "url": "https://github.com/" + name, "description": "desc of " + name,
            "stars": "1,000", "stars_gained": "100", **extra}


def paper(pid):
    return {"paper_id": pid, "title": "Paper " + pid, "url": "https://huggingface.co/papers/" + pid,
            "arxiv": "https://arxiv.org/abs/" + pid, "published": "2026-12-24", "upvotes": 10,
            "summary": "abstract"}


def news(url):
    return {"source": "Example", "title": "Post", "url": url, "published": "2026-12-27", "summary": "s"}


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.history = {"repos": {}, "papers": {"p-old": {"date": "2026-12-20"}},
                        "news": {"https://example.com/old": {"date": "2026-12-20"}}}

    def filter(self, **collected):
        return history.filter_candidates(collected, self.history, TODAY)

    def test_published_papers_and_news_are_dropped(self):
        out = self.filter(papers=[paper("p-old"), paper("p-new")],
                          news=[news("https://example.com/old"), news("https://example.com/new")])
        self.assertEqual([p["paper_id"] for p in out["papers"]], ["p-new"])
        self.assertEqual([n["url"] for n in out["news"]], ["https://example.com/new"])

    def test_repo_featured_recently_is_flagged(self):
        self.history["repos"]["a/b"] = {"date": "2026-12-25"}
        self.assertTrue(self.filter(github=[repo("a/b")])["github"][0]["recently_featured"])

    def test_new_release_since_featured_brings_repo_back(self):
        self.history["repos"]["a/b"] = {"date": "2026-12-25"}
        fresh = repo("a/b", latest_release={"published": "2026-12-27"})
        self.assertFalse(self.filter(github=[fresh])["github"][0]["recently_featured"])

    def test_release_before_featured_does_not_count(self):
        self.history["repos"]["a/b"] = {"date": "2026-12-25"}
        stale = repo("a/b", latest_release={"published": "2026-12-25"})
        self.assertTrue(self.filter(github=[stale])["github"][0]["recently_featured"])

    def test_repo_comes_back_after_the_window(self):
        self.history["repos"]["a/b"] = {"date": "2026-12-13"}
        self.assertFalse(self.filter(github=[repo("a/b")])["github"][0]["recently_featured"])

    def test_rerun_on_the_same_day_does_not_hide_todays_items(self):
        self.history["repos"]["a/b"] = {"date": "2026-12-28"}
        self.history["papers"]["p-today"] = {"date": "2026-12-28"}
        out = self.filter(github=[repo("a/b")], papers=[paper("p-today")])
        self.assertFalse(out["github"][0]["recently_featured"])
        self.assertEqual(len(out["papers"]), 1)

    def test_recording_twice_is_idempotent(self):
        published = {"github": [repo("a/b")], "papers": [paper("p1")], "news": [news("https://e.com/1")]}
        once = json.dumps(history.record(self.history, published, TODAY), sort_keys=True)
        twice = json.dumps(history.record(self.history, published, TODAY), sort_keys=True)
        self.assertEqual(once, twice)
        self.assertEqual(self.history["repos"]["a/b"], {"date": "2026-12-28"})

    def test_rerun_forgets_items_only_the_earlier_run_picked(self):
        history.record(self.history, {"github": [repo("a/b"), repo("c/d")], "papers": [paper("p1")]}, TODAY)
        history.record(self.history, {"github": [repo("a/b")], "papers": [paper("p2")]}, TODAY)
        self.assertEqual(sorted(self.history["repos"]), ["a/b"])
        self.assertEqual(sorted(self.history["papers"]), ["p-old", "p2"])

    def test_load_missing_file_and_round_trip(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "history.json")
            self.assertEqual(history.load(path), {"repos": {}, "papers": {}, "news": {}})
            history.save(path, self.history)
            self.assertEqual(history.load(path), self.history)


class AssembleTest(unittest.TestCase):
    def setUp(self):
        self.items = summarize.build_items({
            "github": [repo(f"o/r{i}") for i in range(1, 9)],
            "papers": [paper("p1")], "news": [news("https://example.com/n1")]})
        self.raw = {
            "headline": "오늘의 흐름입니다.",
            "themes": [{"name": "흐름", "explanation": "설명입니다.", "ids": ["G1", "P1", "X9"]}],
            "github": [{"id": f"G{i}", "headline": f"소개 {i}", "body": "본문", "tech": ["MCP"]}
                       for i in range(1, 8)],
            "github_rest": [],
            "papers": [{"id": "P1", "headline": "논문 요약", "body": "본문"}],
            "news": [{"id": "N1", "headline": "발표 요약", "body": "본문"}],
        }

    def build(self):
        return report.assemble(self.raw, self.items, "2026-12-28", ["Bad Feed"], "test-model")

    def test_ids_follow_collection_order(self):
        self.assertEqual(list(self.items)[:2] + list(self.items)[-2:], ["G1", "G2", "P1", "N1"])

    def test_at_most_five_repos_and_every_repo_appears_once(self):
        out = self.build()
        self.assertEqual([r["repo"] for r in out["github"]], [f"o/r{i}" for i in range(1, 6)])
        # G6 and G7 were over the limit; G8 was never mentioned by the model.
        self.assertEqual([r["repo"] for r in out["github_rest"]], ["o/r6", "o/r7", "o/r8"])
        self.assertEqual(out["github_rest"][2]["one_line"], "desc of o/r8")
        self.assertIsNone(out["github_rest"][2]["ai_related"])

    def test_unknown_and_wrong_kind_ids_are_dropped(self):
        self.raw["papers"] += [{"id": "P99", "headline": "없는 논문"}, {"id": "G1", "headline": "리포"}]
        self.raw["news"].append({"id": "N1", "headline": "중복"})
        out = self.build()
        self.assertEqual(len(out["papers"]), 1)
        self.assertEqual(len(out["news"]), 1)
        self.assertEqual([r["label"] for r in out["themes"][0]["refs"]], ["o/r1", "Paper p1"])

    def test_links_and_numbers_come_from_collected_data(self):
        self.raw["github"][0].update(url="https://evil.example/", stars="999,999")
        self.raw["papers"][0]["url"] = "https://evil.example/"
        out = self.build()
        self.assertEqual(out["github"][0]["url"], "https://github.com/o/r1")
        self.assertEqual(out["github"][0]["stars"], "1,000")
        self.assertEqual(out["papers"][0]["url"], "https://huggingface.co/papers/p1")

    def test_recently_featured_repo_is_moved_to_the_short_list(self):
        self.items["G1"]["recently_featured"] = True
        out = self.build()
        self.assertNotIn("o/r1", [r["repo"] for r in out["github"]])
        self.assertIn("o/r1", [r["repo"] for r in out["github_rest"]])
        self.assertEqual(len(out["github"]), 5)

    def test_classification_from_the_model_is_kept(self):
        self.raw["github_rest"] = [{"id": "G8", "ai_related": False, "one_line": "최적화 도구"}]
        last = self.build()["github_rest"][-1]
        self.assertEqual((last["ai_related"], last["one_line"]), (False, "최적화 도구"))

    def test_item_ids_leaked_into_prose_are_removed(self):
        self.raw["headline"] = "오늘은 RSIBench(P2)와 MinerU (G1, G3)가 주목받았습니다."
        self.raw["themes"][0]["explanation"] = "Uspace(P4)는 GPT(3세대)와 다릅니다."
        out = self.build()
        self.assertEqual(out["headline"], "오늘은 RSIBench와 MinerU가 주목받았습니다.")
        self.assertEqual(out["themes"][0]["explanation"], "Uspace는 GPT(3세대)와 다릅니다.")

    def test_missing_headline_is_rejected(self):
        self.raw["headline"] = "  "
        with self.assertRaises(ValueError):
            self.build()

    def test_empty_selection_is_rejected(self):
        self.raw.update(github=[], papers=[], news=[])
        with self.assertRaises(ValueError):
            self.build()

    def test_failed_sources_and_model_are_stored(self):
        out = self.build()
        self.assertEqual((out["failed_sources"], out["model"], out["date"]),
                         (["Bad Feed"], "test-model", "2026-12-28"))


class CallModelTest(unittest.TestCase):
    ITEMS = {"G1": repo("a/b", readme_head="readme", recently_featured=False)}

    @staticmethod
    def response(text):
        return {"output": [{"type": "message", "content": [{"type": "output_text", "text": text}]}],
                "usage": {"input_tokens": 5, "output_tokens": 7}}

    def test_returns_parsed_json_and_usage(self):
        sent = []

        def post(payload):
            sent.append(payload)
            return self.response('{"headline": "h"}')

        parsed, usage = summarize.call_model(self.ITEMS, "2026-12-28", post=post, model="m")
        self.assertEqual(parsed, {"headline": "h"})
        self.assertEqual(usage["output_tokens"], 7)
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0]["max_output_tokens"], 8000)
        self.assertIn("2026-12-28", sent[0]["instructions"])
        # The model is not shown links or star counts, so it cannot echo altered ones.
        self.assertEqual(json.loads(sent[0]["input"]),
                         {"G1": {"repo": "a/b", "description": "desc of a/b", "readme_head": "readme"}})

    def test_retries_once_then_succeeds(self):
        replies = [self.response("not json"), self.response('{"headline": "h"}')]
        parsed, _ = summarize.call_model(self.ITEMS, "2026-12-28", post=lambda p: replies.pop(0), model="m")
        self.assertEqual(parsed["headline"], "h")
        self.assertEqual(replies, [])

    def test_gives_up_after_two_failures(self):
        calls = []

        def post(payload):
            calls.append(1)
            raise OSError("boom")

        with self.assertRaisesRegex(RuntimeError, "failed twice"):
            summarize.call_model(self.ITEMS, "2026-12-28", post=post, model="m")
        self.assertEqual(len(calls), 2)


class RenderTest(unittest.TestCase):
    def report(self, day="2026-12-28"):
        return {
            "date": day, "model": "m", "headline": "흐름 <script>alert(1)</script> & 끝",
            "themes": [{"name": "흐름", "explanation": "설명",
                        "refs": [{"label": "o/r1", "url": "https://github.com/o/r1"}]}],
            "github": [{"repo": "o/r1", "url": "https://github.com/o/r1", "stars": "1,000",
                        "stars_gained": "100", "created_at": "2026-02-20", "release_date": "2026-12-27",
                        "commits_last_7d": "100+", "headline": "한 줄 <b>소개</b>", "body": "본문",
                        "tech": ["MCP", "<img src=x>"]}],
            "github_rest": [{"repo": "o/r2", "url": "https://github.com/o/r2", "ai_related": False,
                             "one_line": "최적화 도구"}],
            "papers": [{"paper_id": "p1", "title": "Paper", "url": "https://huggingface.co/papers/p1",
                        "arxiv": "https://arxiv.org/abs/p1", "published": "2026-12-24", "upvotes": 10,
                        "headline": "논문 요약", "body": "본문"}],
            "news": [{"title": "Post", "url": "https://example.com/n?a=1&b=2", "source": "Example",
                      "published": "2026-12-27", "headline": "발표 요약", "body": "본문"}],
            "failed_sources": ["Bad <Feed>"],
        }

    def test_untrusted_text_is_escaped(self):
        page = render.render_report(self.report(), ["2026-12-28"])
        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; 끝", page)
        self.assertNotIn("<img src=x>", page)
        self.assertNotIn("<b>소개</b>", page)
        self.assertIn("Bad &lt;Feed&gt;", page)

    def test_images_come_from_known_hosts_only(self):
        r = self.report()
        r["github"][0]["repo"] = 'o"><script>x/r1'
        r["papers"][0]["thumbnail"] = "https://cdn-thumbnails.huggingface.co/social-thumbnails/papers/p1.png"
        page = render.render_report(r, ["2026-12-28"])
        self.assertIn('src="https://github.com/o&quot;&gt;&lt;script&gt;x.png?size=96"', page)
        self.assertIn('src="https://cdn-thumbnails.huggingface.co/social-thumbnails/papers/p1.png"', page)
        self.assertNotIn("<script>x", page)

    def test_tech_keywords_link_to_a_search(self):
        r = self.report()
        r["github"][0]["tech"] = ["MCP 연결", "C++ & CUDA"]
        page = render.render_report(r, ["2026-12-28"])
        self.assertIn('href="https://www.google.com/search?q=MCP%20%EC%97%B0%EA%B2%B0"', page)
        self.assertIn('href="https://www.google.com/search?q=C%2B%2B%20%26%20CUDA"', page)
        self.assertNotIn("이 사이트는", page)

    def test_share_preview_and_review_notice(self):
        r = self.report()
        r["headline"] = '오늘은 "MinerU"가 주목받았습니다.'
        page = render.render_report(r, ["2026-12-28"])
        self.assertIn('<meta property="og:description" content="오늘은 &quot;MinerU&quot;가 주목받았습니다.">', page)
        self.assertIn('<meta property="og:image" content="https://yeazzing.github.io/ai-trend-daily/og.png">', page)
        self.assertIn('<meta property="og:url" content="https://yeazzing.github.io/ai-trend-daily/2026-12-28.html">', page)
        self.assertIn('<link rel="icon"', page)
        self.assertIn("사람이 검토하지 않았습니다", page)

    def test_static_files_are_copied_into_the_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            static = os.path.join(tmp, "static")
            os.makedirs(static)
            with open(os.path.join(static, "og.png"), "wb") as f:
                f.write(b"png")
            written = render.build_site(os.path.join(tmp, "none"), os.path.join(tmp, "site"), static)
            self.assertIn("og.png", written)
            self.assertTrue(os.path.exists(os.path.join(tmp, "site", "og.png")))

    def test_failed_source_links_to_its_page(self):
        r = self.report()
        r["failed_sources"] = [{"name": "Google DeepMind", "url": "https://deepmind.google/blog/"}]
        page = render.render_report(r, ["2026-12-28"])
        self.assertIn('<a href="https://deepmind.google/blog/">Google DeepMind</a>', page)

    def test_every_item_links_to_its_source(self):
        page = render.render_report(self.report(), ["2026-12-28"])
        for url in ("https://github.com/o/r1", "https://github.com/o/r2",
                    "https://huggingface.co/papers/p1", "https://arxiv.org/abs/p1",
                    "https://example.com/n?a=1&amp;b=2"):
            self.assertIn(f'href="{url}"', page)

    def test_sections_and_dates_are_shown(self):
        page = render.render_report(self.report(), ["2026-12-27", "2026-12-28"])
        for text in ("2026년 12월 28일 (월)", "오늘의 흐름", "GitHub 트렌딩", "논문",
                     "기업 발표·릴리스", "AI와 직접 관련 없는 리포", "오늘 읽지 못한 출처",
                     'href="2026-12-27.html"', "지난 리포트"):
            self.assertIn(text, page)

    def test_empty_sections_are_left_out(self):
        r = self.report()
        r.update(papers=[], news=[], failed_sources=[], themes=[])
        page = render.render_report(r, ["2026-12-28"])
        for text in ('id="papers"', "기업 발표·릴리스", "오늘 읽지 못한 출처", "지난 리포트", 'id="flow"'):
            self.assertNotIn(text, page)

    def test_build_site_writes_each_day_and_latest_as_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, out = os.path.join(tmp, "reports"), os.path.join(tmp, "site")
            os.makedirs(src)
            for day in ("2026-12-27", "2026-12-28"):
                with open(os.path.join(src, day + ".json"), "w", encoding="utf-8") as f:
                    json.dump(self.report(day), f, ensure_ascii=False)
            written = render.build_site(src, out)
            self.assertEqual(sorted(written),
                             [".nojekyll", "2026-12-27.html", "2026-12-28.html", "index.html"])

            def read(name):
                with open(os.path.join(out, name), encoding="utf-8") as f:
                    return f.read()

            self.assertEqual(read("index.html"), read("2026-12-28.html"))

    def test_build_site_without_reports_writes_a_placeholder(self):
        with tempfile.TemporaryDirectory() as tmp:
            written = render.build_site(os.path.join(tmp, "none"), os.path.join(tmp, "site"))
            self.assertIn("index.html", written)
            with open(os.path.join(tmp, "site", "index.html"), encoding="utf-8") as f:
                self.assertIn("첫 리포트가 아직 나오지 않았습니다", f.read())


if __name__ == "__main__":
    unittest.main()
