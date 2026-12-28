"""Builds the static site from stored report JSON. Every value is escaped on the way out."""
import glob
import json
import os
from datetime import date
from html import escape

SITE_TITLE = "AI 트렌드 데일리"
WEEKDAYS = "월화수목금토일"

CSS = """
:root{ /* one reading column; bold one-line lead per item; quiet meta lines; tags for tech */
 --bg:#f6f7f5;--surface:#ffffff;--ink:#1b2422;--muted:#5f6b68;--line:#d9dedb;--accent:#0f6b5c;--tag:#e7eeeb;
 --body:"Pretendard","Apple SD Gothic Neo","Malgun Gothic","Noto Sans KR",system-ui,sans-serif;
 --mono:ui-monospace,"SFMono-Regular",Menlo,Consolas,monospace}
@media (prefers-color-scheme: dark){:root{--bg:#121816;--surface:#19211f;--ink:#e4ebe8;--muted:#98a5a1;--line:#2c3835;--accent:#5fc9b4;--tag:#22302c;color-scheme:dark}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--body);font-size:16px;line-height:1.7}
main{max-width:46rem;margin:0 auto;padding:1.5rem 1.25rem 4rem}
a{color:var(--accent);text-underline-offset:2px}
a:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
header{display:flex;flex-wrap:wrap;align-items:baseline;gap:.25rem 1rem;justify-content:space-between}
.site{font-weight:700;color:var(--ink);text-decoration:none}
.pager{display:flex;gap:1rem;font-size:.9rem}
h1{font-size:1.6rem;line-height:1.3;margin:1.2rem 0 .6rem;font-variant-numeric:tabular-nums}
.lead{font-size:1.08rem;margin:0}
h2{font-size:1.15rem;margin:2.6rem 0 .4rem;padding-top:1rem;border-top:2px solid var(--ink)}
.item{padding:1.1rem 0;border-bottom:1px solid var(--line)}
.item:last-child{border-bottom:0}
h3{font-size:.95rem;font-weight:600;margin:0;overflow-wrap:anywhere}
.item .headline{font-weight:700;font-size:1.05rem;line-height:1.5;margin:.25rem 0 .35rem;text-wrap:pretty}
.item p{margin:.3rem 0}
.meta{font-family:var(--mono);font-size:.78rem;color:var(--muted);font-variant-numeric:tabular-nums;margin:.5rem 0 0;display:flex;flex-wrap:wrap;gap:.2rem .8rem}
.tags{display:flex;flex-wrap:wrap;gap:.35rem;margin:.55rem 0 0;padding:0;list-style:none}
.tags li{background:var(--tag);border-radius:4px;padding:.05rem .45rem;font-size:.8rem}
.themes{margin:.4rem 0 0;padding:0;list-style:none}
.themes li{padding:.7rem 0;border-bottom:1px solid var(--line)}
.themes li:last-child{border-bottom:0}
.themes strong{display:block}
.refs{font-size:.85rem;color:var(--muted)}
.rest{font-size:.9rem;margin:.3rem 0 0;padding-left:1.1rem}
.rest li{margin:.15rem 0;overflow-wrap:anywhere}
.rest-label{font-size:.85rem;color:var(--muted);margin:1.1rem 0 0}
.note{color:var(--muted);font-size:.85rem;margin-top:2.5rem;border-left:3px solid var(--line);padding-left:.75rem}
.archive{display:flex;flex-wrap:wrap;gap:.3rem .9rem;font-family:var(--mono);font-size:.85rem;padding:0;list-style:none;margin:.6rem 0 0}
footer{margin-top:3rem;padding-top:1rem;border-top:1px solid var(--line);color:var(--muted);font-size:.8rem}
"""


def _link(url, label):
    return f'<a href="{escape(url, quote=True)}">{escape(label)}</a>'


def _pretty_date(d):
    y, m, day = (int(x) for x in d.split("-"))
    return f"{y}년 {m}월 {day}일 ({WEEKDAYS[date(y, m, day).weekday()]})"


def _short(d):
    return f"{int(d[5:7])}월 {int(d[8:10])}일" if d else ""


def _meta(parts):
    spans = "".join(f"<span>{escape(str(p))}</span>" for p in parts if p)
    return f'<p class="meta">{spans}</p>' if spans else ""


def _repo(r):
    stars = f"★ {r['stars']}" if r.get("stars") else ""
    if stars and r.get("stars_gained"):
        stars += f" (오늘 +{r['stars_gained']})"
    meta = _meta([stars,
                  f"{r['created_at'][:4]}년 공개" if r.get("created_at") else "",
                  f"최근 릴리스 {_short(r['release_date'])}" if r.get("release_date") else "",
                  f"7일간 커밋 {r['commits_last_7d']}" if r.get("commits_last_7d") not in (None, "") else ""])
    tags = "".join(f"<li>{escape(t)}</li>" for t in r.get("tech", []))
    return (f'<article class="item"><h3>{_link(r["url"], r["repo"])}</h3>'
            f'<p class="headline">{escape(r["headline"])}</p>'
            + (f'<p>{escape(r["body"])}</p>' if r.get("body") else "")
            + (f'<ul class="tags">{tags}</ul>' if tags else "") + meta + "</article>")


def _paper(p):
    meta = _meta([f"발표 {_short(p['published'])}" if p.get("published") else "",
                  f"추천 {p['upvotes']}" if p.get("upvotes") else ""])
    arxiv = f' · {_link(p["arxiv"], "arXiv")}' if p.get("arxiv") else ""
    return (f'<article class="item"><h3>{_link(p["url"], p["title"])}{arxiv}</h3>'
            f'<p class="headline">{escape(p["headline"])}</p>'
            + (f'<p>{escape(p["body"])}</p>' if p.get("body") else "") + meta + "</article>")


def _news(n):
    meta = _meta([n.get("source"), _short(n.get("published"))])
    return (f'<article class="item"><h3>{_link(n["url"], n["title"])}</h3>'
            f'<p class="headline">{escape(n["headline"])}</p>'
            + (f'<p>{escape(n["body"])}</p>' if n.get("body") else "") + meta + "</article>")


def _rest(rest):
    groups = (("그 외 AI 관련 리포", True), ("AI와 직접 관련 없는 리포", False), ("그 밖의 트렌딩 리포", None))
    out = []
    for label, flag in groups:
        rows = [r for r in rest if r.get("ai_related") is flag]
        if rows:
            lis = "".join(f'<li>{_link(r["url"], r["repo"])}'
                          + (f' — {escape(r["one_line"])}' if r.get("one_line") else "") + "</li>"
                          for r in rows)
            out.append(f'<p class="rest-label">{label}</p><ul class="rest">{lis}</ul>')
    return "".join(out)


def _page(title, body):
    return (f'<!DOCTYPE html>\n<html lang="ko"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{escape(title)}</title><style>{CSS}</style></head>"
            f"<body><main>{body}</main></body></html>\n")


def render_report(report, all_dates):
    d = report["date"]
    dates = sorted(all_dates)
    i = dates.index(d) if d in dates else -1
    older = dates[i - 1] if i > 0 else None
    newer = dates[i + 1] if 0 <= i < len(dates) - 1 else None
    pager = "".join([
        f'<a href="{older}.html">← {_short(older)}</a>' if older else "",
        f'<a href="{newer}.html">{_short(newer)} →</a>' if newer else "",
    ])
    parts = [f'<header><a class="site" href="index.html">{SITE_TITLE}</a>'
             f'<nav class="pager" aria-label="다른 날짜">{pager}</nav></header>',
             f"<h1>{_pretty_date(d)}</h1>", f'<p class="lead">{escape(report["headline"])}</p>']

    if report.get("themes"):
        lis = []
        for t in report["themes"]:
            refs = " · ".join(_link(r["url"], r["label"]) for r in t.get("refs", []))
            lis.append(f'<li><strong>{escape(t["name"])}</strong>{escape(t.get("explanation", ""))}'
                       + (f'<div class="refs">{refs}</div>' if refs else "") + "</li>")
        parts.append(f'<h2>오늘의 기술 흐름</h2><ul class="themes">{"".join(lis)}</ul>')

    if report.get("github") or report.get("github_rest"):
        parts.append("<h2>GitHub 트렌딩</h2>" + "".join(_repo(r) for r in report.get("github", []))
                     + _rest(report.get("github_rest", [])))
    if report.get("papers"):
        parts.append("<h2>논문</h2>" + "".join(_paper(p) for p in report["papers"]))
    if report.get("news"):
        parts.append("<h2>기업 발표·릴리스</h2>" + "".join(_news(n) for n in report["news"]))

    if report.get("failed_sources"):
        # Older reports stored plain names; newer ones carry a page to check by hand.
        names = ", ".join(_link(s["url"], s["name"]) if isinstance(s, dict) else escape(s)
                          for s in report["failed_sources"])
        parts.append(f'<p class="note">오늘 읽지 못한 출처: {names} (직접 확인해 보세요)</p>')

    archive = "".join(f'<li><a href="{x}.html">{x}</a></li>' for x in reversed(dates) if x != d)
    if archive:
        parts.append(f'<h2>지난 리포트</h2><ul class="archive">{archive}</ul>')
    parts.append('<footer>매일 오전 9시에 자동으로 수집하고 AI가 요약합니다. 사람이 검토하지 않으니, '
                 '중요한 내용은 링크된 원문에서 확인하세요.</footer>')
    return _page(f"{SITE_TITLE} {d}", "".join(parts))


def build_site(reports_dir, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    reports = {}
    for path in sorted(glob.glob(os.path.join(reports_dir, "*.json"))):
        with open(path, encoding="utf-8") as f:
            report = json.load(f)
        reports[report["date"]] = report
    written = []

    def write(name, text):
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            f.write(text)
        written.append(name)

    dates = sorted(reports)
    for d in dates:
        write(d + ".html", render_report(reports[d], dates))
    if dates:
        write("index.html", render_report(reports[dates[-1]], dates))
    else:
        write("index.html", _page(SITE_TITLE, f'<header><span class="site">{SITE_TITLE}</span></header>'
                                              '<p class="lead">첫 리포트가 아직 나오지 않았습니다.</p>'))
    write(".nojekyll", "")
    return written
