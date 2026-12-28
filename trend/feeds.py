"""Vendor announcements and library releases from RSS and Atom feeds."""
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime

from .http import get_text, strip_html

ATOM = "{http://www.w3.org/2005/Atom}"
SUMMARY_CHARS = 600
PER_SOURCE = 5


def _first(node, *tags):
    for tag in tags:
        for name in (tag, ATOM + tag):
            found = node.find(name)
            if found is not None:
                return found
    return None


def _parse_date(text):
    if not text:
        return None
    text = text.strip()
    try:
        when = parsedate_to_datetime(text)
    except (TypeError, ValueError):
        try:
            when = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            return None
    return when if when.tzinfo else when.replace(tzinfo=timezone.utc)


def parse_feed(xml_text, source, since):
    """Items published at or after `since`. Items without a readable date are dropped."""
    root = ET.fromstring(xml_text)
    nodes = root.findall(".//item") or root.findall(".//" + ATOM + "entry")
    items = []
    for node in nodes:
        title = _first(node, "title")
        link = _first(node, "link")
        date = _first(node, "pubDate", "published", "updated")
        body = _first(node, "description", "summary", "content")
        url = None
        if link is not None:
            url = (link.get("href") or link.text or "").strip() or None
        when = _parse_date(date.text if date is not None else None)
        if not url or not when or when < since:
            continue
        items.append({
            "source": source,
            "title": strip_html(title.text if title is not None else ""),
            "url": url,
            "published": when.date().isoformat(),
            "summary": strip_html(body.text if body is not None else "")[:SUMMARY_CHARS],
        })
    return items[:PER_SOURCE]


def post_text(page):
    """The readable part of a post page: its article or main block, not the site navigation."""
    for tag in ("article", "main"):
        block = re.search(r"<%s\b.*?</%s>" % (tag, tag), page, re.S | re.I)
        if block and len(strip_html(block.group(0))) > 200:
            return strip_html(block.group(0))
    meta = re.search(r'<meta[^>]+(?:name|property)="(?:og:)?description"[^>]+content="([^"]*)"', page, re.I)
    return strip_html(meta.group(1)) if meta else ""


def fetch_news(sources, since, get=get_text):
    """All in-window items, plus the sources that could not be read (name and a page to visit)."""
    items, failed = [], []
    for src in sources:
        try:
            found = parse_feed(get(src["url"]), src["name"], since)
        except Exception:
            failed.append({"name": src["name"], "url": src.get("site") or src["url"]})
            continue
        for item in found:
            if not item["summary"]:
                # Some feeds carry titles only. Read the post itself so there is something to summarize.
                try:
                    item["summary"] = post_text(get(item["url"]))[:SUMMARY_CHARS]
                except Exception:
                    pass
        items += found
    return items, failed
