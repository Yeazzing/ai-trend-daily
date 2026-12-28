"""Turns the model's picks into the stored report. Links and numbers come from collected data only."""
import re

MAX_PER_KIND = 5

# Item ids are for the model's bookkeeping. If one leaks into prose, e.g. "RSIBench(P2)", remove it.
_ID_NOTE = re.compile(r"\s*\(\s*[GPN]\d+(?:\s*[,·]\s*[GPN]\d+)*\s*\)")


def _text(value):
    return _ID_NOTE.sub("", value).strip() if isinstance(value, str) else ""


def _entries(raw, key, prefix, items):
    """The model's entries for one kind: known ids of the right type, first mention only."""
    seen, out = set(), []
    for entry in raw.get(key) or []:
        if not isinstance(entry, dict):
            continue
        ref = entry.get("id")
        if not isinstance(ref, str) or not ref.startswith(prefix) or ref not in items or ref in seen:
            continue
        seen.add(ref)
        out.append(entry)
    return out


def _label(item):
    return item.get("repo") or item.get("title") or ""


def assemble(raw, items, date, failed_sources, model):
    headline = _text(raw.get("headline"))
    if not headline:
        raise ValueError("model output has no headline")

    github, rest, placed = [], [], set()
    for entry in _entries(raw, "github", "G", items):
        item = items[entry["id"]]
        text = _text(entry.get("headline"))
        if len(github) >= MAX_PER_KIND or item.get("recently_featured") or not text:
            continue  # falls through to the short list below
        placed.add(entry["id"])
        release = item.get("latest_release") or {}
        github.append({
            "repo": item["repo"], "url": item["url"], "language": item.get("language"),
            "stars": item.get("stars"), "stars_gained": item.get("stars_gained"),
            "created_at": item.get("created_at"), "release_date": release.get("published"),
            "commits_last_7d": item.get("commits_last_7d"),
            "headline": text, "body": _text(entry.get("body")),
            "tech": [_text(t) for t in (entry.get("tech") or []) if _text(t)][:6],
        })

    notes = {e["id"]: e for e in _entries(raw, "github_rest", "G", items)}
    for ref, item in items.items():
        if not ref.startswith("G") or ref in placed:
            continue
        note = notes.get(ref, {})
        ai = note.get("ai_related")
        rest.append({
            "repo": item["repo"], "url": item["url"],
            # Unclassified repos (the model skipped them) stay visible with their own description.
            "ai_related": ai if isinstance(ai, bool) else None,
            "one_line": _text(note.get("one_line")) or item.get("description") or "",
        })

    papers = []
    for entry in _entries(raw, "papers", "P", items)[:MAX_PER_KIND]:
        item = items[entry["id"]]
        if not _text(entry.get("headline")):
            continue
        papers.append({
            "paper_id": item["paper_id"], "title": item["title"], "url": item["url"],
            "arxiv": item.get("arxiv"), "published": item.get("published"),
            "upvotes": item.get("upvotes"), "thumbnail": item.get("thumbnail"), "org": item.get("org"),
            "headline": _text(entry.get("headline")), "body": _text(entry.get("body")),
        })

    news = []
    for entry in _entries(raw, "news", "N", items)[:MAX_PER_KIND]:
        item = items[entry["id"]]
        if not _text(entry.get("headline")):
            continue
        news.append({
            "title": item["title"], "url": item["url"], "source": item.get("source"),
            "published": item.get("published"),
            "headline": _text(entry.get("headline")), "body": _text(entry.get("body")),
        })

    if not (github or papers or news):
        raise ValueError("model selected nothing to publish")

    themes = []
    for theme in (raw.get("themes") or [])[:4]:
        if not isinstance(theme, dict) or not _text(theme.get("name")):
            continue
        refs = [{"label": _label(items[i]), "url": items[i]["url"]}
                for i in (theme.get("ids") or []) if isinstance(i, str) and i in items]
        themes.append({"name": _text(theme.get("name")),
                       "explanation": _text(theme.get("explanation")), "refs": refs})

    return {
        "date": date, "model": model, "headline": headline, "themes": themes,
        "github": github, "github_rest": rest, "papers": papers, "news": news,
        "failed_sources": list(failed_sources),
    }
