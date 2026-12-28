"""Remembers what has already been published so items are not repeated."""
import json
import os
from datetime import date, timedelta

REPO_WINDOW_DAYS = 14


def load(path):
    if not os.path.exists(path):
        return {"repos": {}, "papers": {}, "news": {}}
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    for kind in ("repos", "papers", "news"):
        data.setdefault(kind, {})
    return data


def save(path, history):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")


def _recently_featured(repo, seen, today):
    if not seen:
        return False
    featured = date.fromisoformat(seen["date"])
    if featured >= today:
        # Featured by an earlier run today: a rerun should be free to pick it again.
        return False
    if today - featured > timedelta(days=REPO_WINDOW_DAYS):
        return False
    released = (repo.get("latest_release") or {}).get("published")
    # A release after the day it was featured is new information, so it may come back.
    return not (released and released > seen["date"])


def filter_candidates(collected, history, today):
    """Drop papers and news already published; flag repos featured too recently to repeat."""
    today_s = today.isoformat()

    def unseen(kind, key):
        seen = history[kind].get(key)
        return not seen or seen["date"] == today_s

    repos = [dict(r, recently_featured=_recently_featured(r, history["repos"].get(r["repo"]), today))
             for r in collected.get("github", [])]
    return {
        "github": repos,
        "papers": [p for p in collected.get("papers", []) if unseen("papers", p["paper_id"])],
        "news": [n for n in collected.get("news", []) if unseen("news", n["url"])],
    }


def record(history, report, today):
    """Note the items a report published. A rerun on the same day replaces that day's entries."""
    stamp = {"date": today.isoformat()}
    for kind in ("repos", "papers", "news"):
        # Drop what an earlier run today recorded, so items it picked but this run did not are forgotten.
        history[kind] = {k: v for k, v in history[kind].items() if v != stamp}
    for r in report.get("github", []):
        history["repos"][r["repo"]] = dict(stamp)
    for p in report.get("papers", []):
        history["papers"][p["paper_id"]] = dict(stamp)
    for n in report.get("news", []):
        history["news"][n["url"]] = dict(stamp)
    return history
