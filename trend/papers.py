"""Popular recent papers from Hugging Face daily papers."""
from .http import get_json, strip_html

DAILY_PAPERS_URL = "https://huggingface.co/api/daily_papers"
MAX_CANDIDATES = 15


def parse_daily_papers(data):
    papers = []
    for entry in data:
        p = entry.get("paper") or {}
        pid = p.get("id")
        if not pid or not p.get("title"):
            continue
        papers.append({
            "paper_id": pid,
            "title": strip_html(p["title"]),
            "url": "https://huggingface.co/papers/" + pid,
            "arxiv": "https://arxiv.org/abs/" + pid,
            "published": (p.get("publishedAt") or "")[:10] or None,
            "upvotes": p.get("upvotes") or 0,
            "summary": strip_html(p.get("summary"))[:700],
            "thumbnail": entry.get("thumbnail") or None,
            "org": ((entry.get("organization") or {}).get("fullname")
                    or (entry.get("organization") or {}).get("name")),
        })
    papers.sort(key=lambda x: -x["upvotes"])
    return papers[:MAX_CANDIDATES]


def fetch_papers(get=get_json):
    return parse_daily_papers(get(DAILY_PAPERS_URL))
