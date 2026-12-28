"""Command line entry: `python -m trend.run daily` and `python -m trend.run site`."""
import argparse
import json
import os
import sys
from datetime import datetime, timedelta, timezone

from . import feeds, github, history, papers, render, report, summarize

KST = timezone(timedelta(hours=9))
NEWS_WINDOW_DAYS = 3
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORTS_DIR = os.path.join(ROOT, "data", "reports")
HISTORY_PATH = os.path.join(ROOT, "data", "history.json")
SOURCES_PATH = os.path.join(ROOT, "sources.json")


def collect(now):
    repos = github.fetch_trending()
    for repo in repos:
        repo.update(github.repo_details(repo["repo"], now))
    failed = []
    try:
        found_papers = papers.fetch_papers()
    except Exception:
        found_papers, failed = [], [{"name": "Hugging Face 논문", "url": "https://huggingface.co/papers"}]
    with open(SOURCES_PATH, encoding="utf-8") as f:
        sources = json.load(f)
    news, failed_feeds = feeds.fetch_news(sources, now - timedelta(days=NEWS_WINDOW_DAYS))
    return {"github": repos, "papers": found_papers, "news": news}, failed + failed_feeds


def daily():
    if not os.environ.get("OPENAI_API_KEY"):
        raise RuntimeError("OPENAI_API_KEY is not set")
    now = datetime.now(timezone.utc)
    today = now.astimezone(KST).date()
    collected, failed = collect(now)
    seen = history.load(HISTORY_PATH)
    candidates = history.filter_candidates(collected, seen, today)
    print("candidates:", {k: len(v) for k, v in candidates.items()}, "failed sources:", failed)

    items = summarize.build_items(candidates)
    model = os.environ.get("OPENAI_MODEL") or summarize.DEFAULT_MODEL
    raw, usage = summarize.call_model(items, today.isoformat(), model=model)
    result = report.assemble(raw, items, today.isoformat(), failed, model)
    print("tokens:", usage.get("input_tokens"), "in,", usage.get("output_tokens"), "out")

    # Nothing is written until the report is complete, so a failed run leaves yesterday's site intact.
    os.makedirs(REPORTS_DIR, exist_ok=True)
    path = os.path.join(REPORTS_DIR, today.isoformat() + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
        f.write("\n")
    history.save(HISTORY_PATH, history.record(seen, result, today))
    print("wrote", os.path.relpath(path, ROOT), {k: len(result[k]) for k in ("github", "papers", "news")})


def main(argv=None):
    parser = argparse.ArgumentParser(prog="trend")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("daily", help="collect, summarize and store today's report")
    site = sub.add_parser("site", help="build the static site from stored reports")
    site.add_argument("--out", default="_site")
    args = parser.parse_args(argv)
    try:
        if args.command == "daily":
            daily()
        else:
            print("built:", len(render.build_site(REPORTS_DIR, args.out, os.path.join(ROOT, "static"))), "files in", args.out)
    except Exception as e:
        print(f"failed: {type(e).__name__}: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
