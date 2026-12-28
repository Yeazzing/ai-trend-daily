"""Builds the static site from stored report JSON. Every value is escaped on the way out."""
import glob
import json
import os
import shutil
import urllib.parse
from datetime import date
from html import escape

SITE_TITLE = "AI 트렌드 데일리"
SITE_URL = "https://yeazzing.github.io/ai-trend-daily/"
SITE_DESCRIPTION = "평일 아침, 오늘 뜨는 GitHub 리포와 AI 기술을 한 페이지로 정리합니다."
FAVICON = ("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E"
           "%3Crect width='32' height='32' rx='9' fill='%232457f5'/%3E"
           "%3Cpath d='M7 21l5.5-6 4 3.5L25 10' fill='none' stroke='%23fff' stroke-width='2.8' "
           "stroke-linecap='round' stroke-linejoin='round'/%3E%3Ccircle cx='25' cy='10' r='2.6' fill='%23fff'/%3E%3C/svg%3E")
WEEKDAYS = "월화수목금토일"
FONT_CSS = ("https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/variable/"
            "pretendardvariable-dynamic-subset.min.css")

# Dot colors for the most common repo languages, as GitHub shows them.
LANG_COLORS = {"Python": "#3572A5", "TypeScript": "#3178c6", "JavaScript": "#f1e05a", "Rust": "#dea584",
               "Go": "#00ADD8", "C++": "#f34b7d", "C": "#555555", "Java": "#b07219",
               "Jupyter Notebook": "#DA5B0B", "Shell": "#89e051", "Swift": "#F05138", "Kotlin": "#A97BFF"}

ICONS = {
    "star": '<path d="M8 .9l2.2 4.5 5 .7-3.6 3.5.9 4.9L8 12.2l-4.5 2.3.9-4.9L.8 6.1l5-.7z"/>',
    "up": '<path d="M8 2.5l5.5 6h-3.6v5H6.1v-5H2.5z"/>',
    "tag": '<path d="M1.5 1.5h6l7 7-6 6-7-7zM5 4a1 1 0 100 2 1 1 0 000-2z" fill-rule="evenodd"/>',
    "commit": '<path d="M8 5a3 3 0 012.9 2.25H15v1.5h-4.1a3 3 0 01-5.8 0H1v-1.5h4.1A3 3 0 018 5zm0 1.5a1.5 1.5 0 100 3 1.5 1.5 0 000-3z"/>',
    "ext": '<path d="M9 2h5v5h-1.5V4.6L7.5 9.6 6.4 8.5l5-5H9zM3 4h4v1.5H4.5v6h6V9H12v4H3z"/>',
}

CSS = """
/* App-like trend board: sticky bar, tinted summary, image-led cards, one saturated blue + a warm "rising" color. */
:root{--bg:#f5f7fb;--surface:#ffffff;--ink:#0e141b;--body:#2c3643;--muted:#667085;--line:#e4e8ef;
 --brand:#2457f5;--brand-soft:#eaf0ff;--hot:#f0580c;--hot-soft:#fff0e6;--chip:#f0f3f8;--shadow:0 1px 2px rgba(16,24,40,.05),0 6px 20px rgba(16,24,40,.05);
 --font:"Pretendard Variable",Pretendard,-apple-system,BlinkMacSystemFont,"Apple SD Gothic Neo","Malgun Gothic",system-ui,sans-serif}
@media (prefers-color-scheme: dark){:root{--bg:#0b0f16;--surface:#141a24;--ink:#f2f5f9;--body:#cfd6e0;--muted:#8d98a8;--line:#232b38;
 --brand:#7b9cff;--brand-soft:#18233f;--hot:#ff8a4a;--hot-soft:#33200f;--chip:#1c2431;--shadow:none;color-scheme:dark}}
*{box-sizing:border-box}
html{scroll-behavior:smooth;scroll-padding-top:5rem}
body{margin:0;background:var(--bg);color:var(--body);font-family:var(--font);font-size:16px;line-height:1.7;
 word-break:keep-all;overflow-wrap:anywhere;-webkit-font-smoothing:antialiased}
a{color:inherit;text-decoration:none}
a:focus-visible{outline:2px solid var(--brand);outline-offset:2px;border-radius:4px}
svg.i{width:1em;height:1em;fill:currentColor;flex:none;vertical-align:-.12em}
img{max-width:100%}

.bar{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 86%,transparent);backdrop-filter:blur(10px);border-bottom:1px solid var(--line)}
.bar-in{max-width:70rem;margin:0 auto;padding:.7rem 1.25rem;display:flex;flex-wrap:wrap;align-items:center;gap:.5rem 1.5rem}
.logo{display:flex;align-items:center;gap:.55rem;font-weight:800;color:var(--ink);font-size:1.05rem;letter-spacing:-.02em}
.logo svg{width:1.6rem;height:1.6rem}
.tabs{display:flex;gap:.25rem;font-size:.92rem;font-weight:600}
.tabs a{padding:.3rem .75rem;border-radius:999px;color:var(--muted)}
.tabs a:hover{background:var(--chip);color:var(--ink)}
.days{margin-left:auto;display:flex;align-items:center;gap:.4rem;font-size:.9rem;font-weight:600;color:var(--ink);font-variant-numeric:tabular-nums}
.days a,.days span.off{display:grid;place-items:center;width:1.9rem;height:1.9rem;border-radius:8px;border:1px solid var(--line);background:var(--surface)}
.days a:hover{border-color:var(--brand);color:var(--brand)}
.days span.off{opacity:.35}

.page{max-width:70rem;margin:0 auto;padding:1.5rem 1.25rem 4rem;display:grid;gap:2rem;grid-template-columns:minmax(0,1fr) 17rem;align-items:start}
.side{position:sticky;top:5rem;display:grid;gap:1rem}
@media (max-width:900px){.page{grid-template-columns:minmax(0,1fr)}.side{position:static}}

.hero{background:linear-gradient(135deg,var(--brand-soft),var(--surface) 70%);border:1px solid var(--line);border-radius:20px;padding:1.6rem 1.7rem 1.7rem}
.eyebrow{display:inline-flex;align-items:center;gap:.4rem;font-size:.8rem;font-weight:700;color:var(--brand);background:var(--surface);border:1px solid var(--line);border-radius:999px;padding:.15rem .7rem}
.hero h1{margin:.8rem 0 0;font-size:clamp(1.35rem,3.2vw,1.8rem);line-height:1.45;font-weight:800;letter-spacing:-.025em;color:var(--ink);text-wrap:pretty}

h2{display:flex;align-items:center;gap:.6rem;margin:2.6rem 0 1rem;font-size:1.3rem;font-weight:800;letter-spacing:-.02em;color:var(--ink)}
h2 small{font-size:.8rem;font-weight:600;color:var(--muted);background:var(--chip);border-radius:999px;padding:.05rem .6rem}

.themes{display:grid;gap:.9rem;margin-top:1rem}
.theme{display:grid;grid-template-columns:2rem minmax(0,1fr);gap:0 1rem;background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:1.15rem 1.35rem;box-shadow:var(--shadow)}
.theme .n{display:grid;place-items:center;width:2rem;height:2rem;border-radius:9px;background:var(--brand);color:#fff;font-size:.9rem;font-weight:800}
.theme h3{margin:.1rem 0 .3rem;font-size:1.12rem;line-height:1.45;font-weight:750;letter-spacing:-.02em;color:var(--ink)}
.theme p{margin:0;font-size:.98rem}
.refs{display:flex;flex-wrap:wrap;gap:.3rem;margin-top:.7rem}
.refs a{font-size:.78rem;font-weight:600;color:var(--brand);background:var(--brand-soft);border-radius:6px;padding:.05rem .45rem;max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}

.card{background:var(--surface);border:1px solid var(--line);border-radius:16px;box-shadow:var(--shadow)}
.repos{display:grid;gap:.9rem}
.repo{display:grid;grid-template-columns:3rem minmax(0,1fr);gap:0 1rem;padding:1.25rem 1.35rem}
.avatar{position:relative;width:3rem;height:3rem}
.avatar img{width:3rem;height:3rem;border-radius:12px;background:var(--chip);border:1px solid var(--line);object-fit:cover;display:block}
.rank{position:absolute;left:-.5rem;top:-.5rem;display:grid;place-items:center;width:1.45rem;height:1.45rem;border-radius:999px;background:var(--ink);color:var(--surface);font-size:.75rem;font-weight:800;border:2px solid var(--surface)}
.top{display:flex;flex-wrap:wrap;align-items:center;gap:.3rem .7rem}
.name{font-size:.92rem;font-weight:600;color:var(--muted)}
.name b{color:var(--ink);font-weight:700}
.name:hover b{color:var(--brand)}
.gain{margin-left:auto;display:inline-flex;align-items:center;gap:.25rem;font-size:.85rem;font-weight:800;color:var(--hot);background:var(--hot-soft);border-radius:999px;padding:.1rem .65rem;font-variant-numeric:tabular-nums;white-space:nowrap}
.repo h3,.paper h3,.news h3{margin:.35rem 0 .35rem;font-size:1.2rem;line-height:1.45;font-weight:750;letter-spacing:-.02em;color:var(--ink);text-wrap:pretty}
.repo p,.paper p,.news p{margin:0;font-size:.98rem}
.chips{display:flex;flex-wrap:wrap;gap:.35rem;margin:.8rem 0 0;padding:0;list-style:none}
.chips li{font-size:.8rem;font-weight:600;color:var(--body);background:var(--chip);border-radius:7px;padding:.1rem .55rem}
.meta{display:flex;flex-wrap:wrap;gap:.3rem 1rem;margin-top:.8rem;font-size:.82rem;color:var(--muted);font-variant-numeric:tabular-nums}
.meta span{display:inline-flex;align-items:center;gap:.3rem}
.dot{width:.65rem;height:.65rem;border-radius:50%;display:inline-block}

.more{margin-top:.9rem;padding:.4rem 1.35rem}
.more h4{margin:.8rem 0 .2rem;font-size:.82rem;font-weight:700;color:var(--muted)}
.mini{display:grid;grid-template-columns:1.5rem minmax(0,15rem) minmax(0,1fr);gap:.2rem .7rem;align-items:center;padding:.5rem 0;border-top:1px solid var(--line);font-size:.9rem}
.mini:first-of-type{border-top:0}
.mini img{width:1.5rem;height:1.5rem;border-radius:6px;background:var(--chip);display:block}
.mini a{font-weight:650;color:var(--ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.mini a:hover{color:var(--brand)}
.mini span{color:var(--muted)}
@media (max-width:560px){.mini{grid-template-columns:1.5rem minmax(0,1fr)}.mini span{grid-column:2}}

.papers{display:grid;gap:.9rem}
.paper{overflow:hidden;display:grid;grid-template-columns:13.5rem minmax(0,1fr)}
.thumb{display:block;background:var(--chip);border-right:1px solid var(--line);min-height:100%}
.thumb img{width:100%;height:100%;object-fit:cover;object-position:top;display:block}
.paper .in{padding:1.15rem 1.35rem 1.2rem;display:flex;flex-direction:column;grid-column:2}
.paper .thumb+.in{grid-column:auto}
.paper .title{font-size:.85rem;font-weight:600;color:var(--muted);line-height:1.45}
.paper .title:hover{color:var(--brand)}
.paper .meta{margin-top:auto;padding-top:.8rem}
@media (max-width:640px){.paper{grid-template-columns:minmax(0,1fr)}.thumb{aspect-ratio:1200/500;border-right:0;border-bottom:1px solid var(--line);min-height:0}.paper .in{grid-column:auto}}
.vote{color:var(--hot);font-weight:800}
.btn{display:inline-flex;align-items:center;gap:.25rem;font-weight:700;color:var(--brand)}

.newslist{display:grid;gap:.9rem}
.news{padding:1.2rem 1.35rem}
.source{display:inline-flex;align-items:center;gap:.4rem;font-size:.8rem;font-weight:700;color:var(--brand);background:var(--brand-soft);border-radius:999px;padding:.1rem .65rem}

.box{padding:1.1rem 1.2rem}
.box h4{margin:0 0 .7rem;font-size:.9rem;font-weight:800;color:var(--ink)}
.kw{display:flex;flex-wrap:wrap;gap:.35rem}
.kw a{font-size:.8rem;font-weight:600;background:var(--chip);border-radius:7px;padding:.1rem .55rem}
.kw a:hover{background:var(--brand-soft);color:var(--brand)}
.arch{display:grid;gap:.15rem;margin:0;padding:0;list-style:none;font-size:.9rem;font-variant-numeric:tabular-nums}
.arch a{display:flex;justify-content:space-between;padding:.3rem .5rem;border-radius:8px;color:var(--body)}
.arch a:hover{background:var(--chip)}
.arch a[aria-current]{background:var(--brand-soft);color:var(--brand);font-weight:700}
.arch span{color:var(--muted)}
.warn{margin-top:1.5rem;font-size:.88rem;color:var(--muted);background:var(--surface);border:1px dashed var(--line);border-radius:12px;padding:.7rem 1rem}
.foot{margin:2.5rem 0 0;font-size:.82rem;color:var(--muted);text-align:center}
.warn a{color:var(--brand);font-weight:600;text-decoration:underline;text-underline-offset:2px}
"""

LOGO = ('<svg viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="9" fill="var(--brand)"/>'
        '<path d="M7 21l5.5-6 4 3.5L25 10" fill="none" stroke="#fff" stroke-width="2.8" '
        'stroke-linecap="round" stroke-linejoin="round"/><circle cx="25" cy="10" r="2.6" fill="#fff"/></svg>')


def _icon(name):
    return f'<svg class="i" viewBox="0 0 16 16" aria-hidden="true">{ICONS[name]}</svg>'


def _href(url):
    return escape(url, quote=True)


def _link(url, label):
    return f'<a href="{_href(url)}">{escape(label)}</a>'


def _search_url(keyword):
    return "https://www.google.com/search?q=" + urllib.parse.quote(keyword)


def _pretty_date(d):
    y, m, day = (int(x) for x in d.split("-"))
    return f"{y}년 {m}월 {day}일 ({WEEKDAYS[date(y, m, day).weekday()]})"


def _short(d):
    return f"{int(d[5:7])}월 {int(d[8:10])}일" if d else ""


def _avatar(repo, size):
    owner = repo.split("/")[0]
    return (f'<img src="https://github.com/{_href(owner)}.png?size={size}" alt="" loading="lazy" '
            f'width="{size // 2}" height="{size // 2}">')


def _repo_name(repo):
    owner, _, name = repo.partition("/")
    return f"{escape(owner)}/<b>{escape(name)}</b>"


def _chips(tags):
    lis = "".join(f"<li>{escape(t)}</li>" for t in tags or [])
    return f'<ul class="chips">{lis}</ul>' if lis else ""


def _meta(parts):
    spans = "".join(f"<span>{p}</span>" for p in parts if p)
    return f'<div class="meta">{spans}</div>' if spans else ""


def _repo(r, rank):
    gain = (f'<span class="gain" title="오늘 늘어난 별">{_icon("up")}{escape(r["stars_gained"])}</span>'
            if r.get("stars_gained") else "")
    lang = r.get("language")
    meta = _meta([
        (f'<i class="dot" style="background:{LANG_COLORS.get(lang, "#98a2b3")}"></i>{escape(lang)}'
         if lang else ""),
        f'{_icon("star")}{escape(r["stars"])}' if r.get("stars") else "",
        f'{_icon("tag")}릴리스 {_short(r["release_date"])}' if r.get("release_date") else "",
        (f'{_icon("commit")}7일간 커밋 {escape(str(r["commits_last_7d"]))}'
         if r.get("commits_last_7d") not in (None, "") else ""),
        f'{escape(r["created_at"][:4])}년 공개' if r.get("created_at") else "",
    ])
    return (f'<article class="card repo"><div class="avatar">{_avatar(r["repo"], 96)}'
            f'<span class="rank">{rank}</span></div><div>'
            f'<div class="top"><a class="name" href="{_href(r["url"])}">{_repo_name(r["repo"])}</a>{gain}</div>'
            f'<h3>{escape(r["headline"])}</h3>'
            + (f'<p>{escape(r["body"])}</p>' if r.get("body") else "")
            + _chips(r.get("tech")) + meta + "</div></article>")


def _rest(rest):
    groups = (("그 외 AI 관련 리포", True), ("AI와 직접 관련 없는 리포", False), ("그 밖의 트렌딩 리포", None))
    out = []
    for label, flag in groups:
        rows = [r for r in rest if r.get("ai_related") is flag]
        if not rows:
            continue
        out.append(f"<h4>{label}</h4>" + "".join(
            f'<div class="mini">{_avatar(r["repo"], 48)}<a href="{_href(r["url"])}">{escape(r["repo"])}</a>'
            f'<span>{escape(r.get("one_line") or "")}</span></div>' for r in rows))
    return f'<div class="card more">{"".join(out)}</div>' if out else ""


def _paper(p):
    thumb = (f'<a class="thumb" href="{_href(p["url"])}" tabindex="-1" aria-hidden="true">'
             f'<img src="{_href(p["thumbnail"])}" alt="" loading="lazy"></a>'
             if (p.get("thumbnail") or "").startswith("https://") else "")
    meta = _meta([
        f'<span class="vote">{_icon("up")}{escape(str(p["upvotes"]))}</span>' if p.get("upvotes") else "",
        f'발표 {_short(p["published"])}' if p.get("published") else "",
        f'<a class="btn" href="{_href(p["arxiv"])}">arXiv{_icon("ext")}</a>' if p.get("arxiv") else "",
    ])
    return (f'<article class="card paper">{thumb}<div class="in">'
            f'<a class="title" href="{_href(p["url"])}">{escape(p["title"])}</a>'
            f'<h3>{escape(p["headline"])}</h3>'
            + (f'<p>{escape(p["body"])}</p>' if p.get("body") else "") + meta + "</div></article>")


def _news(n):
    return (f'<article class="card news"><div class="top"><span class="source">{escape(n.get("source") or "")}</span>'
            f'<span class="name">{_short(n.get("published"))}</span></div>'
            f'<h3>{escape(n["headline"])}</h3>'
            + (f'<p>{escape(n["body"])}</p>' if n.get("body") else "")
            + _meta([f'<a class="btn" href="{_href(n["url"])}">{escape(n["title"])}{_icon("ext")}</a>'])
            + "</article>")


def _page(title, body, description=SITE_DESCRIPTION, path=""):
    """One HTML page. The description and image are what chat apps show when the link is shared."""
    desc = escape(description, quote=True)
    return (f'<!DOCTYPE html>\n<html lang="ko"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">'
            f"<title>{escape(title)}</title>"
            f'<meta name="description" content="{desc}">'
            f'<meta property="og:type" content="website"><meta property="og:site_name" content="{SITE_TITLE}">'
            f'<meta property="og:title" content="{escape(title, quote=True)}">'
            f'<meta property="og:description" content="{desc}">'
            f'<meta property="og:url" content="{SITE_URL}{path}">'
            f'<meta property="og:image" content="{SITE_URL}og.png">'
            f'<meta name="twitter:card" content="summary_large_image">'
            f'<link rel="icon" href="{FAVICON}">'
            f'<link rel="stylesheet" href="{FONT_CSS}"><style>{CSS}</style></head>'
            f"<body>{body}</body></html>\n")


def _bar(tabs, days):
    return (f'<div class="bar"><div class="bar-in"><a class="logo" href="index.html">{LOGO}{SITE_TITLE}</a>'
            f'<nav class="tabs" aria-label="섹션">{tabs}</nav>{days}</div></div>')


def render_report(report, all_dates):
    d = report["date"]
    dates = sorted(all_dates)
    i = dates.index(d) if d in dates else -1
    older = dates[i - 1] if i > 0 else None
    newer = dates[i + 1] if 0 <= i < len(dates) - 1 else None

    def step(target, arrow, label):
        if not target:
            return f'<span class="off" aria-hidden="true">{arrow}</span>'
        return f'<a href="{target}.html" aria-label="{label} {_short(target)}">{arrow}</a>'

    days = (f'<div class="days">{step(older, "‹", "이전 날짜")}<span>{_pretty_date(d)}</span>'
            f'{step(newer, "›", "다음 날짜")}</div>')

    github, rest = report.get("github", []), report.get("github_rest", [])
    papers, news = report.get("papers", []), report.get("news", [])
    tabs = "".join(f'<a href="#{anchor}">{label}</a>' for anchor, label, show in (
        ("flow", "흐름", report.get("themes")), ("github", "GitHub", github or rest),
        ("papers", "논문", papers), ("news", "발표", news)) if show)

    main = [f'<section class="hero"><span class="eyebrow">{_icon("up")}오늘의 흐름</span>'
            f'<h1>{escape(report["headline"])}</h1></section>']

    if report.get("themes"):
        cards = []
        for n, t in enumerate(report["themes"], 1):
            refs = "".join(_link(r["url"], r["label"]) for r in t.get("refs", [])[:3])
            cards.append(f'<div class="theme"><span class="n">{n}</span><div><h3>{escape(t["name"])}</h3>'
                         f'<p>{escape(t.get("explanation", ""))}</p>'
                         + (f'<div class="refs">{refs}</div>' if refs else "") + "</div></div>")
        main.append(f'<div class="themes" id="flow">{"".join(cards)}</div>')

    if github or rest:
        main.append(f'<h2 id="github">GitHub 트렌딩<small>오늘 {len(github) + len(rest)}개 중 {len(github)}개</small></h2>'
                    f'<div class="repos">{"".join(_repo(r, n) for n, r in enumerate(github, 1))}</div>'
                    + _rest(rest))
    if papers:
        main.append(f'<h2 id="papers">논문<small>{len(papers)}편</small></h2>'
                    f'<div class="papers">{"".join(_paper(p) for p in papers)}</div>')
    if news:
        main.append(f'<h2 id="news">기업 발표·릴리스<small>{len(news)}건</small></h2>'
                    f'<div class="newslist">{"".join(_news(n) for n in news)}</div>')

    if report.get("failed_sources"):
        # Older reports stored plain names; newer ones carry a page to check by hand.
        names = ", ".join(_link(s["url"], s["name"]) if isinstance(s, dict) else escape(s)
                          for s in report["failed_sources"])
        main.append(f'<p class="warn">오늘 읽지 못한 출처: {names} (직접 확인해 보세요)</p>')

    main.append('<p class="foot">AI가 자동으로 요약한 내용이며 사람이 검토하지 않았습니다. '
                '중요한 내용은 링크된 원문에서 확인하세요.</p>')

    side = []
    keywords = []
    for r in github:
        for t in r.get("tech", []):
            if t not in keywords:
                keywords.append(t)
    if keywords:
        side.append('<div class="card box"><h4>오늘 등장한 기술</h4><div class="kw">'
                    + "".join(f'<a href="{_href(_search_url(k))}" target="_blank" rel="noopener" '
                              f'title="{escape(k, quote=True)} 검색">{escape(k)}</a>'
                              for k in keywords[:18]) + "</div></div>")
    if len(dates) > 1:
        current = ' aria-current="page"'
        rows = "".join(
            f'<li><a href="{x}.html"{current if x == d else ""}>'
            f'{_short(x)}<span>{WEEKDAYS[date.fromisoformat(x).weekday()]}</span></a></li>'
            for x in list(reversed(dates))[:14])
        side.append(f'<div class="card box"><h4>지난 리포트</h4><ul class="arch">{rows}</ul></div>')

    body = (_bar(tabs, days) + f'<div class="page"><main>{"".join(main)}</main>'
            f'<aside class="side">{"".join(side)}</aside></div>')
    return _page(f"{SITE_TITLE} {_short(d)}", body, report["headline"], d + ".html")


def build_site(reports_dir, out_dir, static_dir=None):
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
        write("index.html", _page(SITE_TITLE, _bar("", "") + '<div class="page"><main><section class="hero">'
                                              '<h1>첫 리포트가 아직 나오지 않았습니다.</h1></section></main></div>'))
    write(".nojekyll", "")
    if static_dir and os.path.isdir(static_dir):
        for name in sorted(os.listdir(static_dir)):
            shutil.copyfile(os.path.join(static_dir, name), os.path.join(out_dir, name))
            written.append(name)
    return written
