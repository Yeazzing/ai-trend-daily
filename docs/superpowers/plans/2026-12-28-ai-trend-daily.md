# AI Trend Daily Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every day at 09:00 KST, collect GitHub trending repos, papers and vendor news, have an OpenAI model select and summarize them in Korean, and publish the result as a static site on GitHub Pages with no human approval.

**Architecture:** A Python package `trend` with one module per stage: collect (`github`, `papers`, `feeds`), dedupe (`history`), summarize (`summarize`), assemble and render (`report`, `render`). The daily run writes `data/reports/YYYY-MM-DD.json` and `data/history.json` and commits them; the site is rebuilt from all stored report JSON on every deploy. The model only ever refers to items by id; links and numbers are attached from collected data.

**Tech Stack:** Python 3.10+ standard library only (`urllib`, `json`, `re`, `xml.etree`, `html`, `unittest`). GitHub Actions, GitHub Pages, OpenAI Responses API.

**Spec:** `docs/superpowers/specs/2026-12-28-ai-trend-daily-design.md`

## Global Constraints

- No third-party Python packages.
- Tests never touch the network or OpenAI. Parsers take text and return data; fetchers are thin wrappers.
- Max 5 items per kind (GitHub detailed, papers, news).
- The model output never supplies a URL, star count or date. Unknown ids are dropped.
- Report prose is Korean, sentences end in "~합니다/~입니다".
- Report date is the KST date (`Asia/Seoul`).
- Secrets: `OPENAI_API_KEY` from env only; never logged, never written to disk by the code.
- Model name from env `OPENAI_MODEL`, default `gpt-6-luna`.
- One OpenAI call per run, one retry, `max_output_tokens` 8000.
- On summarize failure or invalid output: write nothing, exit non-zero.
- Repo re-feature window 14 days; news window 3 days.

## Review Focus

1. Trending page markup changes and zero repos parse → run must fail loudly, not publish an empty GitHub section. (Task 2 test)
2. Model returns ids not in the input, or more than 5 → dropped / truncated. (Task 5 test)
3. Text from READMEs, feeds or the model containing `<script>` or `&` → escaped in HTML. (Task 6 test)
4. One feed is down or returns malformed XML → that source is listed as failed, the run continues. (Task 3 test)
5. Second run on the same date → overwrites that date's report without recording duplicates in history. (Task 4 test)

---

### Task 1: Shared HTTP and text helpers

**Files:** Create `trend/__init__.py`, `trend/http.py`, `tests/__init__.py`, `tests/test_http.py`

**Interfaces — Produces:**
- `get_text(url: str, headers: dict | None = None, timeout: int = 30) -> str`
- `get_json(url: str, headers: dict | None = None) -> object`
- `github_headers() -> dict` (adds `Authorization: Bearer $GITHUB_TOKEN` when the env var is set)
- `strip_html(s: str | None) -> str` (tags removed, entities unescaped, whitespace collapsed)

- [ ] Test `strip_html("<p>a &amp; <b>b</b>\n c</p>") == "a & b c"` and `strip_html(None) == ""`; run, fail; implement; pass; commit.

### Task 2: GitHub trending and repo details

**Files:** Create `trend/github.py`, `tests/test_github.py`, `tests/fixtures/trending.html` (saved real page)

**Interfaces — Produces:**
- `parse_trending(page: str) -> list[dict]` with keys `repo, url, description, language, stars, stars_gained`
- `fetch_trending() -> list[dict]`; raises `RuntimeError("trending: no repos parsed")` when the list is empty
- `repo_details(repo: str, now: datetime) -> dict` with keys `topics, created_at, languages, latest_release{tag,name,published,notes_head}, commits_last_7d, readme_head` (README head 2500 chars; each sub-call failure leaves its key out)

- [ ] Tests: fixture parses to ≥5 repos, each `repo` matches `^[\w.-]+/[\w.-]+$`, `url` starts with `https://github.com/`; `parse_trending("<html></html>") == []`; `fetch_trending` with a stubbed getter returning empty HTML raises `RuntimeError`. Run, fail; implement; pass; commit.

### Task 3: Papers and feeds

**Files:** Create `trend/papers.py`, `trend/feeds.py`, `sources.json`, `tests/test_papers.py`, `tests/test_feeds.py`, fixtures `tests/fixtures/daily_papers.json`, `rss.xml`, `atom.xml`

**Interfaces — Produces:**
- `parse_daily_papers(data: list) -> list[dict]` keys `paper_id, title, url, arxiv, published, upvotes, summary` (summary ≤700 chars), sorted by upvotes desc, top 15
- `fetch_papers() -> list[dict]`
- `parse_feed(xml_text: str, source: str, since: datetime) -> list[dict]` keys `source, title, url, published, summary`; handles RSS and Atom; items older than `since` dropped; undated items dropped
- `fetch_news(sources: list[dict], since: datetime, get=get_text) -> tuple[list[dict], list[str]]` returns items and the names of failed sources; when an item's summary is empty, fetch its URL and use the first 600 chars of stripped body (failure leaves it empty)

- [ ] Tests: RSS and Atom fixtures each yield the in-window item and drop the old one; malformed XML for one source puts its name in the failed list while the other source's items are returned; empty summary triggers body fetch via the injected `get`. Run, fail; implement; pass; commit.

### Task 4: History and dedupe

**Files:** Create `trend/history.py`, `tests/test_history.py`

**Interfaces — Produces:**
- `load(path) -> dict` (`{"repos": {}, "papers": {}, "news": {}}` when missing)
- `save(path, history) -> None`
- `filter_candidates(collected: dict, history: dict, today: date) -> dict` — removes papers and news whose key is in history; marks each repo `recently_featured: bool` (featured within 14 days and no release published after the featured date)
- `record(history: dict, report: dict, today: date) -> dict` — keys: repo full name, `paper_id`, news `url`; value `{"date": "YYYY-MM-DD"}`; recording the same date twice is idempotent

- [ ] Tests: seen paper removed; repo featured 3 days ago with no new release is `recently_featured`; same repo with a release dated after the featured date is not; repo featured 15 days ago is not; `record` twice yields identical history. Run, fail; implement; pass; commit.

### Task 5: Summarize and assemble

**Files:** Create `trend/summarize.py`, `trend/report.py`, `tests/test_summarize.py`, `tests/test_report.py`

**Interfaces — Produces:**
- `build_items(collected: dict) -> dict[str, dict]` ids `G1..`, `P1..`, `N1..`
- `SYSTEM_PROMPT: str` (the spike's second prompt, with format B fields: `github[].headline`, `github[].body`, `github[].tech`; `papers[].headline`, `papers[].body`; `news[].headline`, `news[].body`; `github_rest[].ai_related`, `github_rest[].one_line`; `themes[]`; top-level `headline`)
- `call_model(items: dict, today: str, post=None) -> tuple[dict, dict]` returns parsed JSON and usage; retries once; raises `RuntimeError` on second failure or non-JSON
- `assemble(raw: dict, items: dict, date: str, failed_sources: list[str], model: str) -> dict` — the stored report: drops unknown ids, drops `recently_featured` repos from the detailed list into `github_rest`, truncates each kind to 5, copies `url/stars/stars_gained/created_at/latest_release/published/upvotes/source` from items, guarantees every collected repo appears exactly once across `github` and `github_rest`; raises `ValueError` when `headline` is missing or all three kinds are empty

- [ ] Tests: unknown id dropped; 7 repos returned → 5 kept, other 2 land in `github_rest`; a repo the model omitted entirely still appears in `github_rest`; URL in the report equals the collected URL even when the model adds a `url` field; missing `headline` raises; `call_model` with a `post` stub failing twice raises and is called exactly twice. Run, fail; implement; pass; commit.

### Task 6: Render the site

**Files:** Create `trend/render.py`, `tests/test_render.py`

**Interfaces — Produces:**
- `render_report(report: dict, all_dates: list[str]) -> str` full HTML page, format B, light and dark themes, archive nav
- `build_site(reports_dir: str, out_dir: str) -> list[str]` writes `index.html` (latest), `YYYY-MM-DD.html` per report, `.nojekyll`; returns written file names; with no reports writes an `index.html` saying the first report is not out yet

- [ ] Tests: `<script>` in a description and in model text is escaped; every repo URL appears as an `href`; a report with `failed_sources` shows them; `build_site` on two reports writes three HTML files and `index.html` equals the newer date's page; empty dir writes a placeholder. Run, fail; implement; pass; commit.

### Task 7: CLI, workflow, README

**Files:** Create `trend/run.py`, `.github/workflows/daily.yml`, `README.md`, `.gitignore`, `data/history.json`, `data/reports/.gitkeep`

**Interfaces — Produces:**
- `python -m trend.run daily` — collect → filter → summarize → assemble → write report JSON → record history. Prints counts and token usage. Exit 1 on failure with nothing written.
- `python -m trend.run site --out _site` — build the site from stored reports.
- Workflow: `schedule: cron "0 0 * * *"` and `workflow_dispatch`; steps: checkout, setup-python 3.12, run tests, `daily` with `OPENAI_API_KEY` secret and `GITHUB_TOKEN`, commit `data/` if changed, `site`, upload-pages-artifact, deploy-pages. Permissions `contents: write, pages: write, id-token: write`. Concurrency group `daily`.

- [ ] Run `python -m unittest` (all pass); run `daily` locally with the real key and inspect the report; run `site` and open the page; commit.
- [ ] Create the public repo, set the secret, enable Pages (source: GitHub Actions), push, trigger the workflow, confirm the site URL serves today's report.
