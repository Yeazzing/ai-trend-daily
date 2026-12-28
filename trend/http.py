"""Small HTTP and text helpers shared by the collectors."""
import gzip
import html
import json
import os
import re
import urllib.request
import zlib

USER_AGENT = "Mozilla/5.0 (compatible; ai-trend-daily)"


def decode_body(raw, encoding):
    """Response bytes as text. Some servers compress even when not asked to."""
    encoding = (encoding or "").lower()
    if "gzip" in encoding or raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    elif "deflate" in encoding:
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
    return raw.decode("utf-8", "replace")


def get_text(url, headers=None, timeout=30):
    req = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return decode_body(resp.read(), resp.headers.get("Content-Encoding"))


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
