"""GitHub trending repos and the per-repo facts used to explain why a repo is trending."""
import re
import urllib.parse
from datetime import timedelta

from .http import get_json, get_text, github_headers, strip_html

TRENDING_URL = "https://github.com/trending?since=daily"
API = "https://api.github.com/repos/"
README_CHARS = 2500


def parse_trending(page):
    """Repos listed on the trending page. There is no official API, so this reads the HTML."""
    repos = []
    for block in re.findall(r'<article class="Box-row">(.*?)</article>', page, re.S):
        name = re.search(r'<h2[^>]*>\s*<a[^>]*href="/([\w.-]+/[\w.-]+)"', block, re.S)
        if not name:
            continue
        repo = name.group(1)
        desc = re.search(r'<p class="col-9[^"]*"[^>]*>(.*?)</p>', block, re.S)
        lang = re.search(r'itemprop="programmingLanguage">([^<]+)<', block)
        stars = re.search(r'href="/%s/stargazers"[^>]*>(.*?)</a>' % re.escape(repo), block, re.S)
        gained = re.search(r"([\d,]+)\s+stars? today", block)
        repos.append({
            "repo": repo,
            "url": "https://github.com/" + repo,
            "description": strip_html(desc.group(1)) if desc else "",
            "language": lang.group(1).strip() if lang else None,
            "stars": strip_html(stars.group(1)) if stars else None,
            "stars_gained": gained.group(1) if gained else None,
        })
    return repos


def fetch_trending(get=get_text):
    repos = parse_trending(get(TRENDING_URL))
    if not repos:
        # An empty list means the page markup changed. Fail rather than publish without GitHub.
        raise RuntimeError("trending: no repos parsed")
    return repos


def repo_details(repo, now, get=get_json, get_raw=get_text):
    """Facts about one repo. Each lookup is independent: a failed one just leaves its key out."""
    headers = github_headers()
    base = API + repo
    out = {}
    try:
        meta = get(base, headers)
        out["topics"] = meta.get("topics") or []
        out["created_at"] = (meta.get("created_at") or "")[:10] or None
    except Exception:
        pass
    try:
        langs = get(base + "/languages", headers)
        total = sum(langs.values()) or 1
        out["languages"] = {k: round(v * 100 / total) for k, v in list(langs.items())[:5]}
    except Exception:
        pass
    try:
        releases = get(base + "/releases?per_page=1", headers)
        if releases:
            r = releases[0]
            out["latest_release"] = {
                "tag": r.get("tag_name"),
                "name": r.get("name"),
                "published": (r.get("published_at") or "")[:10] or None,
                "notes_head": strip_html(r.get("body"))[:300],
            }
    except Exception:
        pass
    try:
        since = (now - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        commits = get(base + "/commits?per_page=100&since=" + urllib.parse.quote(since), headers)
        out["commits_last_7d"] = "100+" if len(commits) >= 100 else len(commits)
    except Exception:
        pass
    try:
        readme = get_raw(base + "/readme", {**headers, "Accept": "application/vnd.github.raw"})
        out["readme_head"] = strip_html(readme)[:README_CHARS]
    except Exception:
        pass
    return out
