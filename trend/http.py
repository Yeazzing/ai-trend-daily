"""Small HTTP and text helpers shared by the collectors."""
import html
import json
import os
import re
import urllib.request

USER_AGENT = "Mozilla/5.0 (compatible; ai-trend-daily)"


def get_text(url, headers=None, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", "replace")


def get_json(url, headers=None):
    return json.loads(get_text(url, headers))


def github_headers():
    token = os.environ.get("GITHUB_TOKEN")
    return {"Authorization": "Bearer " + token} if token else {}


def strip_html(s):
    """Plain text from an HTML fragment: no tags, entities decoded, whitespace collapsed."""
    if not s:
        return ""
    s = re.sub(r"<(script|style)\b.*?</\1>", " ", s, flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", html.unescape(s)).strip()
