#!/usr/bin/env python3
"""生成笔记、SGLang 日报与主站静态列表、RSS 和 sitemap。

用法：
    python3 tools/build.py

会改写的内容：
  - index.html       首页「最新笔记」列表、统计行、SGLang 日报区块
  - notes/index.html 归档页按年分组的完整列表、标签筛选器、计数
  - sglang-daily/    日报归档、各期页面、RSS 和元信息索引
  - feed.xml         笔记 RSS 2.0
  - sitemap.xml      站点地图

页面里用 <!-- build:xxx --> ... <!-- /build:xxx --> 标记注入区间，
标记之外的排版可以随便改，重新跑脚本不会覆盖。
"""

from __future__ import annotations

import html
import json
import re
from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import sglang_daily

ROOT = Path(__file__).resolve().parent.parent
NOTES_JSON = ROOT / "notes" / "notes.json"
SITE_JSON = ROOT / "site.json"
_SITE_META = json.loads(SITE_JSON.read_text(encoding="utf-8")) if SITE_JSON.exists() else {}
SITE_URL = (_SITE_META.get("url") or "https://427795.xyz").rstrip("/")
SITE_TITLE = _SITE_META.get("name", "Anaxagore")
SITE_DESC = _SITE_META.get("description", "GPU kernel、训练性能、生成模型和空间可视化的中文笔记与交互作品站。")
LATEST_ON_HOME = 6
GUIDES_DIR = ROOT / "guides"
GUIDES_JSON = GUIDES_DIR / "guides.json"
GUIDE_LINKS = GUIDES_DIR / "links.json"
GUIDE_SUPPORT = GUIDES_DIR / "support.json"
NOINDEX_PREFIXES = (
    "guides/proxy/",
    "notes/gcp-e2-micro-vps-monitoring/",
)
NOADS_PREFIXES = (
    *NOINDEX_PREFIXES,
    "sglang-daily/",
    "404.html",
)
SKIP_PREFIXES = (
    "_local/",
    ".pixi/",
    ".mcp/",
    "projects/",
    "node_modules/",
    "templates/",
)


def is_noindex_page(rel: str) -> bool:
    rel = rel.lstrip("/")
    return any(rel == p.rstrip("/") or rel.startswith(p) for p in NOINDEX_PREFIXES)


def ads_allowed(rel: str) -> bool:
    rel = rel.lstrip("/")
    return not any(rel == p.rstrip("/") or rel.startswith(p) for p in NOADS_PREFIXES)


def esc(value: str) -> str:
    return html.escape(str(value or ""), quote=True)


def load_notes() -> list[dict]:
    notes = json.loads(NOTES_JSON.read_text(encoding="utf-8"))
    notes.sort(key=lambda n: (n.get("updated") or "", n.get("title") or ""), reverse=True)
    return notes


def note_href(note: dict, *, from_root: bool) -> str:
    if from_root:
        return note.get("url") or f"./notes/{note['slug']}/"
    return note.get("absoluteUrl") or f"/notes/{note['slug']}/"


def render_hero_stats(site: dict, notes: list[dict], guides: list[dict]) -> str:
    works_n = len(site.get("works", []))
    notes_n = len(notes)
    pub_guides = sum(1 for g in guides if g.get("status") == "published")
    latest = notes[0].get("updated", "") if notes else ""
    items = [
        f'      <div class="stat-item"><span class="stat-val">{works_n}</span><span class="stat-label">交互作品</span></div>',
        f'      <div class="stat-item"><span class="stat-val">{notes_n}</span><span class="stat-label">技术笔记</span></div>',
        f'      <div class="stat-item"><span class="stat-val">{pub_guides}</span><span class="stat-label">上手指南</span></div>',
    ]
    if latest:
        items.append(
            f'      <div class="stat-item"><span class="stat-val stat-val-mono">{esc(latest)}</span><span class="stat-label">最近更新</span></div>'
        )
    return '    <div class="hero-stats">\n' + "\n".join(items) + "\n    </div>"


def render_works(site: dict) -> str:
    cards = []
    for w in site.get("works", []):
        raw_url = w.get("url", "#")
        is_ext = bool(w.get("external")) or raw_url.startswith("http")
        href = raw_url if is_ext else ("." + raw_url if raw_url.startswith("/") else raw_url)
        ext_attrs = ' target="_blank" rel="noopener noreferrer"' if is_ext else ""
        arrow = "↗" if is_ext else "→"
        tone = esc(w.get("tone", "default"))
        badge = esc(w.get("badge", ""))
        kicker = esc(w.get("kicker", ""))
        tags_html = "".join(f"<span>{esc(t)}</span>" for t in w.get("tags", []))
        note_html = ""
        if w.get("note_url"):
            n_href = "." + w["note_url"] if w["note_url"].startswith("/") else w["note_url"]
            note_html = f'<a class="work-note-link" href="{esc(n_href)}">{esc(w.get("note_label", "技术复盘"))} →</a>'
        cards.append(
            f'      <article class="work-card" data-tone="{tone}">\n'
            f'        <div class="work-top">\n'
            f'          <span class="work-badge">{badge}</span>\n'
            f'          <span class="work-arrow" aria-hidden="true">{arrow}</span>\n'
            f'        </div>\n'
            f'        <p class="work-kicker">{kicker}</p>\n'
            f'        <h3 class="work-title"><a class="work-primary-link" href="{esc(href)}"{ext_attrs}>{esc(w.get("name", ""))}</a></h3>\n'
            f'        <p class="work-summary">{esc(w.get("summary", ""))}</p>\n'
            f'        <div class="work-foot">\n'
            f'          <div class="work-tags">{tags_html}</div>\n'
            f'          {note_html}\n'
            f'        </div>\n'
            f'      </article>'
        )
    return '    <div class="works-grid">\n' + "\n".join(cards) + "\n    </div>"


def render_home_guides(guides: list[dict]) -> str:
    cards = []
    for g in guides:
        href = "." + g["path"] if g["path"].startswith("/") else g["path"]
        step = f'{int(g.get("step", 0)):02d}' if str(g.get("step", "")).isdigit() else esc(str(g.get("step", "")))
        cards.append(
            f'      <li>\n'
            f'        <a class="guide-mini" href="{esc(href)}">\n'
            f'          <span class="guide-mini-step">STEP {step}</span>\n'
            f'          <h3>{esc(g.get("title", ""))}</h3>\n'
            f'          <p>{esc(g.get("blurb", ""))}</p>\n'
            f'        </a>\n'
            f'      </li>'
        )
    return '    <ol class="guide-strip">\n' + "\n".join(cards) + "\n    </ol>"


def render_post(note: dict, *, from_root: bool) -> str:
    tags = [t for t in note.get("tags", []) if t]
    tag_html = "".join(f"<span>{esc(t)}</span>" for t in tags)
    haystack = " ".join([note.get("title", ""), note.get("summary", ""), note.get("source", ""), *tags]).lower()
    return f"""      <li data-tags="{esc('|'.join(tags))}" data-search="{esc(haystack)}">
        <a class="post" href="{esc(note_href(note, from_root=from_root))}">
          <p class="post-date">{esc(note.get('updated', ''))}</p>
          <div class="post-body">
            <h3 class="post-title">{esc(note.get('title', ''))}</h3>
            <p class="post-summary">{esc(note.get('summary', ''))}</p>
            <div class="post-tags">{tag_html}</div>
          </div>
        </a>
      </li>"""


def render_home_note(note: dict) -> str:
    tags = [t for t in note.get("tags", []) if t][:3]
    tag_html = "".join(f"<span>{esc(t)}</span>" for t in tags)
    return (
        f'      <li>\n'
        f'        <a class="post-card" href="{esc(note_href(note, from_root=True))}">\n'
        f'          <p class="post-date">{esc(note.get("updated", ""))}</p>\n'
        f'          <h3 class="post-title">{esc(note.get("title", ""))}</h3>\n'
        f'          <p class="post-summary">{esc(note.get("summary", ""))}</p>\n'
        f'          <div class="post-tags">{tag_html}</div>\n'
        f'        </a>\n'
        f'      </li>'
    )


def render_latest(notes: list[dict]) -> str:
    items = "\n".join(render_home_note(n) for n in notes[:LATEST_ON_HOME])
    return f'    <ul class="post-grid">\n{items}\n    </ul>'


def render_archive(notes: list[dict]) -> str:
    groups: dict[str, list[dict]] = {}
    for note in notes:
        year = (note.get("updated") or "----")[:4]
        groups.setdefault(year, []).append(note)

    blocks = []
    for year in sorted(groups, reverse=True):
        items = "\n".join(render_post(n, from_root=False) for n in groups[year])
        blocks.append(
            f'    <section class="year-group" data-year="{esc(year)}">\n'
            f'      <p class="year-label">{esc(year)}</p>\n'
            f'      <ul class="post-list">\n{items}\n      </ul>\n'
            f"    </section>"
        )
    return "\n".join(blocks)


def tag_counts(notes: list[dict]) -> list[tuple[str, int]]:
    counts: dict[str, int] = {}
    for note in notes:
        for tag in note.get("tags", []):
            if tag:
                counts[tag] = counts.get(tag, 0) + 1
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))


def render_topic_links(notes: list[dict], limit: int = 14) -> str:
    chips = "\n".join(
        f'      <li><a class="tag-chip" href="./notes/?tag={esc(tag)}">{esc(tag)} <b>{count}</b></a></li>'
        for tag, count in tag_counts(notes)[:limit]
    )
    return f'    <ul class="tag-cloud">\n{chips}\n    </ul>'


def render_tag_filters(notes: list[dict], primary: int = 10) -> str:
    """常用标签直接摆出来，长尾折进 <details>，不写 JS 也能展开。"""
    counts = tag_counts(notes)
    head, tail = counts[:primary], counts[primary:]

    def chip(tag: str, count: int) -> str:
        return (
            f'      <li><button class="tag-chip" type="button" data-tag="{esc(tag)}" '
            f'aria-pressed="false">{esc(tag)} <b>{count}</b></button></li>'
        )

    rows = ['      <li><button class="tag-chip" type="button" data-tag="" aria-pressed="true">全部</button></li>']
    rows += [chip(tag, count) for tag, count in head]
    block = '    <ul class="tag-cloud">\n' + "\n".join(rows) + "\n    </ul>"

    if tail:
        extra = "\n".join(chip(tag, count) for tag, count in tail)
        block += (
            '\n    <details class="more-tags">\n'
            f'      <summary>其余 {len(tail)} 个标签</summary>\n'
            f'      <ul class="tag-cloud">\n{extra}\n      </ul>\n'
            "    </details>"
        )
    return block



# ---------------------------------------------------------------- 结构化数据


def _ld(data) -> str:
    return f'    <script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>'


def render_note_jsonld(note: dict, *, include_meta: bool = False) -> str:
    """笔记页：BreadcrumbList + BlogPosting，字段来自 notes.json。早期独立样式页缺少 canonical / OG 时一并补齐。"""
    url = SITE_URL + note.get("absoluteUrl", "/notes/" + note.get("slug", "") + "/")
    title = note.get("title", "")
    summary = note.get("summary", "")
    meta_lines = []
    if include_meta:
        meta_lines = [
            f'    <meta name="description" content="{esc(summary)}" />',
            f'    <link rel="canonical" href="{esc(url)}" />',
            '    <meta property="og:type" content="article" />',
            f'    <meta property="og:title" content="{esc(title)} | {esc(SITE_TITLE)}" />',
            f'    <meta property="og:description" content="{esc(summary)}" />',
            f'    <meta property="og:url" content="{esc(url)}" />',
            f'    <meta property="og:image" content="{SITE_URL}/assets/og/notes.png" />',
            '    <meta name="twitter:card" content="summary_large_image" />',
        ]
    breadcrumbs = _ld({
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_TITLE, "item": f"{SITE_URL}/"},
            {"@type": "ListItem", "position": 2, "name": "笔记", "item": f"{SITE_URL}/notes/"},
            {"@type": "ListItem", "position": 3, "name": title, "item": url},
        ],
    })
    posting = _ld({
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": title,
        "description": summary,
        "url": url,
        "mainEntityOfPage": url,
        "inLanguage": "zh-CN",
        "dateModified": note.get("updated", ""),
        "datePublished": note.get("published") or note.get("updated", ""),
        "keywords": ", ".join(note.get("tags", [])),
        "isBasedOn": note.get("source", ""),
        "author": {"@type": "Person", "@id": f"{SITE_URL}/#person", "name": SITE_TITLE, "url": f"{SITE_URL}/about/"},
        "publisher": {"@type": "Person", "@id": f"{SITE_URL}/#person", "name": SITE_TITLE, "url": f"{SITE_URL}/"},
        "image": f"{SITE_URL}/assets/og/notes.png",
    })
    return "\n".join([*meta_lines, breadcrumbs, posting])


def inject_note_jsonld(notes: list[dict]) -> int:
    """给带 <!-- build:jsonld --> 标记的笔记页填结构化数据（模板已带标记）。"""
    n = 0
    for note in notes:
        page = ROOT / note.get("absoluteUrl", "").strip("/") / "index.html"
        if page.exists():
            raw = page.read_text(encoding="utf-8")
            if "<!-- build:jsonld -->" in raw:
                outside = re.sub(r"<!-- build:jsonld -->.*?<!-- /build:jsonld -->", "", raw, flags=re.DOTALL)
                need_meta = 'rel="canonical"' not in outside
                inject(page, {"jsonld": render_note_jsonld(note, include_meta=need_meta)})
                n += 1
    return n


def write_llms_txt(site: dict, notes: list[dict], guides: list[dict], issues: list[dict] = ()) -> None:
    """/llms.txt：站点内容索引说明。"""
    lines = [
        f"# {SITE_TITLE}",
        "",
        f"> {site.get('description', SITE_DESC)}",
        "",
        f"作者 {SITE_TITLE}（GitHub：lgyStoic），方向：GPU kernel 与训练性能优化、生成模型（DiT / 视频生成）推理加速与空间可视化交互作品。",
        f"主域名 `{SITE_URL}`。站点纯静态，所有列表页预渲染。",
        "",
        "## 交互作品",
        "",
    ]
    for w in site.get("works", []):
        raw_url = w.get("url", "")
        full_url = raw_url if raw_url.startswith("http") else f"{SITE_URL}{raw_url}"
        lines.append(f"- [{w.get('name', '')}]({full_url}): {w.get('summary', '')}")
    lines += ["", "## 上手指南", ""]
    for g in guides or []:
        if g.get("status") == "published" and not is_noindex_page(g.get("path", "")):
            lines.append(f"- [{g['title']}]({SITE_URL}{g['path']}): {g.get('blurb', '')}（更新 {g.get('updated', '')}）")
    lines += ["", "## SGLang 日报", "",
              f"- [日报归档]({SITE_URL}/sglang-daily/)",
              f"- [日报 RSS]({SITE_URL}/sglang-daily/feed.xml)"]
    for issue in issues:
        lines.append(f"- [{issue['title']}]({SITE_URL}{issue['url']}): {issue['summary']}")
    lines += ["", "## 技术笔记", ""]
    for n in notes:
        if not is_noindex_page(note_href(n, from_root=False)):
            lines.append(f"- [{n['title']}]({SITE_URL}{n.get('absoluteUrl', '')}): {n.get('summary', '')}（更新 {n.get('updated', '')}）")
    lines += [
        "",
        "## 其他",
        "",
        f"- [关于]({SITE_URL}/about/)",
        f"- [隐私政策]({SITE_URL}/privacy/)",
        f"- [站点地图]({SITE_URL}/sitemap.xml)",
        f"- [笔记 RSS]({SITE_URL}/feed.xml)",
        "",
    ]
    (ROOT / "llms.txt").write_text("\n".join(lines), encoding="utf-8")


VERIFICATION_META = {"bing": "msvalidate.01", "google": "google-site-verification", "baidu": "baidu-site-verification",
                     "sogou": "sogou_site_verification", "shenma": "shenma-site-verification"}


def render_verification(site: dict) -> str:
    """站长平台验证 meta + Google AdSense 站点归属验证 meta：非空才输出。"""
    codes = ((site.get("seo") or {}).get("verification") or {})
    tags = [f'    <meta name="{VERIFICATION_META[k]}" content="{esc(v)}" />' for k, v in codes.items() if k in VERIFICATION_META and v]
    ads_client = ((site.get("ads") or {}).get("client") or "").strip()
    if ads_client:
        tags.append(f'    <meta name="google-adsense-account" content="{esc(ads_client)}" />')
    return "\n".join(tags)


def load_site() -> dict:
    return json.loads(SITE_JSON.read_text(encoding="utf-8")) if SITE_JSON.exists() else {"modules": []}



# ---------------------------------------------------------------- 指南 / 推荐链接

def load_guides() -> tuple[list[dict], dict]:
    guides = json.loads(GUIDES_JSON.read_text(encoding="utf-8")) if GUIDES_JSON.exists() else []
    links = json.loads(GUIDE_LINKS.read_text(encoding="utf-8")) if GUIDE_LINKS.exists() else {}
    return sorted(guides, key=lambda g: g.get("step", 0)), links


def guide_href(g: dict, *, from_root: bool) -> str:
    return ("." + g["path"]) if from_root else ("./" + g["path"].split("/guides/", 1)[1])


def render_guides_path(guides: list[dict]) -> str:
    rows = []
    for g in guides:
        published = g.get("status") == "published"
        title = esc(g["title"])
        head = f'<a href="{esc(guide_href(g, from_root=False))}">{title}</a>'
        meta = f'更新于 {esc(g["updated"])}' if published and g.get("updated") else "草稿 · 整理中，可先看"
        cls = "guide-step" + ("" if published else " is-draft")
        rows.append(
            f'      <li class="{cls}"><span class="guide-num">{g.get("step", "")}</span>'
            f'<div><h3>{head}</h3><p>{esc(g.get("blurb", ""))}</p><p class="guide-meta">{meta}</p></div></li>'
        )
    return '    <ol class="guide-path">\n' + "\n".join(rows) + "\n    </ol>"


_OFFER_RE = re.compile(r'(<div class="offer"[^>]*\bdata-aff="([^"]+)"[^>]*>)(.*?)(</div>)', re.DOTALL)
_INLINE_AFF_RE = re.compile(r'<a\b([^>]*)\bdata-aff="([^"]+)"([^>]*)>')


def _set_attr(tag: str, name: str, value: str | None) -> str:
    """把 <a …> 开标签里的某个属性设为 value；value 为 None 时删除。"""
    tag = re.sub(rf'\s{re.escape(name)}(="[^"]*")?(?=[\s>])', "", tag)
    if value is None:
        return tag
    return tag[:-1] + f' {name}="{esc(value)}">'


def apply_affiliate_links(path: Path, links: dict) -> tuple[int, int]:
    """填充推荐链接。空链接的 .offer 整块 hidden；返回 (已填, 已隐藏)。幂等。"""
    table = links.get("links", {})
    text = path.read_text(encoding="utf-8")
    filled = hidden = 0

    def offer(m: re.Match) -> str:
        nonlocal filled, hidden
        open_tag, key, body, close = m.groups()
        url = (table.get(key) or {}).get("url", "").strip()
        open_tag = re.sub(r"\s+hidden(?=[\s>])", "", open_tag)
        if url:
            filled += 1
            body = re.sub(r'(<a\b[^>]*\bdata-aff-link\b[^>]*)\bhref="[^"]*"', lambda a: a.group(1) + f'href="{esc(url)}"', body)
        else:
            hidden += 1
            open_tag = open_tag[:-1] + " hidden>"
            body = re.sub(r'(<a\b[^>]*\bdata-aff-link\b[^>]*)\bhref="[^"]*"', lambda a: a.group(1) + 'href="#"', body)
        return open_tag + body + close

    text = _OFFER_RE.sub(offer, text)

    def inline(m: re.Match) -> str:
        nonlocal filled
        before, key, after = m.groups()
        tag = f"<a{before}data-aff=\"{key}\"{after}>"
        url = (table.get(key) or {}).get("url", "").strip()
        if url:
            filled += 1
            tag = _set_attr(tag, "href", url)
            tag = _set_attr(tag, "rel", "sponsored noopener noreferrer")
            tag = _set_attr(tag, "class", "aff")
        else:
            tag = _set_attr(tag, "href", None)
            tag = _set_attr(tag, "rel", None)
            tag = _set_attr(tag, "class", "aff aff-off")
        return tag

    text = _INLINE_AFF_RE.sub(inline, text)

    path.write_text(text, encoding="utf-8")
    return filled, hidden


def apply_guide_support(path: Path, *, from_index: bool = False) -> None:
    """Insert the optional support card into every current and future guide."""
    config = json.loads(GUIDE_SUPPORT.read_text(encoding="utf-8")) if GUIDE_SUPPORT.exists() else {}
    prefix = "../" if from_index else "../../"
    methods = []
    for key, label in (("wechat_image", "微信"), ("alipay_image", "支付宝")):
        image = str(config.get(key, "")).strip().lstrip("/")
        if image:
            methods.append(
                f'<figure class="support-method"><img src="{prefix}{esc(image)}" alt="{label}打赏码" '
                f'loading="lazy" width="220" height="220"><figcaption>{label}</figcaption></figure>'
            )
    hidden = "" if config.get("enabled") and methods else " hidden"
    block = (
        f'<!-- build:guide-support -->\n<section class="guide-support" data-support{hidden}>'
        f'<div><p class="kicker">Support</p><h2>{esc(config.get("title", "支持继续创作"))}</h2>'
        f'<p>{esc(config.get("description", ""))}</p><p class="support-note">完全自愿，所有指南免费阅读。</p></div>'
        f'<div class="support-methods">{"".join(methods)}</div></section>\n<!-- /build:guide-support -->'
    )
    text = path.read_text(encoding="utf-8")
    text = re.sub(r'<!-- build:guide-support -->.*?<!-- /build:guide-support -->', block, text, flags=re.DOTALL)
    if "build:guide-support" not in text:
        anchor = '<div class="share" data-share>' if not from_index else '</main>'
        text = text.replace(anchor, block + "\n\n      " + anchor, 1)
    path.write_text(text, encoding="utf-8")


def render_guide_jsonld(g: dict, page: Path) -> str:
    """给指南子页生成 BreadcrumbList + HowTo 结构化数据（步骤取自 <ol class="steps">）。"""
    html = page.read_text(encoding="utf-8")
    url = SITE_URL + g["path"]
    steps = []
    for li in re.findall(r'<ol class="steps">(.*?)</ol>', html, re.DOTALL):
        for name, body in re.findall(r"<h3>(.*?)</h3>\s*<p>(.*?)</p>", li, re.DOTALL):
            steps.append({"@type": "HowToStep", "name": re.sub(r"<[^>]+>", "", name).strip(),
                          "text": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", body)).strip()})
    desc_m = re.search(r'<meta name="description" content="([^"]*)"', html)
    faq = []
    faq_m = re.search(r'<h2>[^<]*不通时先查[^<]*</h2>\s*<table class="kv">(.*?)</table>', html, re.DOTALL)
    for q, a in re.findall(r"<tr><td>(.*?)</td><td>(.*?)</td></tr>", faq_m.group(1) if faq_m else "", re.DOTALL):
        plain = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x)).strip()
        faq.append({"@type": "Question", "name": plain(q) + "怎么办？", "acceptedAnswer": {"@type": "Answer", "text": plain(a)}})
    data = [
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": SITE_TITLE, "item": SITE_URL + "/"},
            {"@type": "ListItem", "position": 2, "name": "上手指南", "item": SITE_URL + "/guides/"},
            {"@type": "ListItem", "position": 3, "name": g["title"], "item": url}]},
        {"@context": "https://schema.org", "@type": "HowTo", "name": g["title"],
         "description": desc_m.group(1) if desc_m else g.get("blurb", ""),
         "inLanguage": "zh-CN", "url": url, "dateModified": g.get("updated", ""),
         "author": {"@type": "Person", "name": SITE_TITLE, "url": SITE_URL + "/about/"},
         "publisher": {"@type": "Person", "name": SITE_TITLE, "url": SITE_URL + "/"},
         "image": f"{SITE_URL}/assets/og/{g['id']}.png",
         "step": steps},
    ]
    if faq:
        data.append({"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": faq})
    return "\n".join(f'    <script type="application/ld+json">{json.dumps(d, ensure_ascii=False)}</script>' for d in data)

def build_guides() -> list[dict]:
    if not (GUIDES_DIR / "index.html").exists():
        return []
    guides, links = load_guides()
    inject(GUIDES_DIR / "index.html", {"guides-path": render_guides_path(guides)})
    apply_guide_support(GUIDES_DIR / "index.html", from_index=True)
    by_dir = {g["path"].rstrip("/").rsplit("/", 1)[-1]: g for g in guides}
    for page in sorted(GUIDES_DIR.glob("*/index.html")):
        filled, hidden = apply_affiliate_links(page, links)
        apply_guide_support(page)
        g = by_dir.get(page.parent.name)
        if g and "build:jsonld" in page.read_text(encoding="utf-8"):
            inject(page, {"jsonld": render_guide_jsonld(g, page)})
        print(f"guides/{page.parent.name}: 推荐位 {filled} 个已填 · {hidden} 个隐藏")
    return guides


# ---------------------------------------------------------------- 访问统计（GoatCounter）与广告（Google AdSense）

ANALYTICS_EVENTS_JS = """(function(){
  function gc(){return window.goatcounter&&window.goatcounter.count?window.goatcounter:null}
  function send(path,title){var g=gc();if(g)g.count({path:path,title:title||path,event:true})}
  document.addEventListener("click",function(e){
    var ad=e.target.closest&&e.target.closest("[data-ad],.adsbygoogle");
    if(ad){send("ad/"+(ad.getAttribute("data-ad")||"adsense"),"广告位 @ "+location.pathname);return}
    var a=e.target.closest&&e.target.closest("a");
    if(!a)return;
    var offer=a.closest(".offer");
    if(a.hasAttribute("data-aff-link")||a.hasAttribute("data-aff")||(a.rel||"").indexOf("sponsored")>-1){
      var key=(offer&&offer.getAttribute("data-aff"))||a.getAttribute("data-aff")||"link";
      send("aff/"+key,"推荐位："+key+" @ "+location.pathname);return}
    if(a.host&&a.host!==location.host){send("out/"+a.host,"外链："+a.host+" @ "+location.pathname)}
  });
  document.addEventListener("click",function(e){
    var b=e.target.closest&&e.target.closest("[data-share-copy],[data-share-native]");
    if(b)send("share/"+(b.hasAttribute("data-share-copy")?"copy":"native"),"分享 @ "+location.pathname)
  });
})();"""


def render_analytics(site: dict) -> str:
    """GoatCounter 计数脚本 + 推荐位 / 广告位 / 外链 / 分享事件埋点。未配置项不发任何外部请求。"""
    parts = []
    a = site.get("analytics") or {}
    code = (a.get("code") or "").strip()
    if code and a.get("provider", "goatcounter") == "goatcounter":
        parts.append(f'    <script data-goatcounter="https://{esc(code)}.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>')
        parts.append(f"    <script>{ANALYTICS_EVENTS_JS}</script>")
    return "\n".join(parts)


def render_adsense_head(site: dict) -> str:
    """Google AdSense <head> 脚本：仅在允许展示广告且已配置 client 时输出。"""
    ads = site.get("ads") or {}
    client = (ads.get("client") or "").strip()
    if client and ads.get("provider", "adsense") == "adsense" and ads.get("auto_ads", True):
        return (
            f'    <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client={esc(client)}" '
            'crossorigin="anonymous"></script>'
        )
    return ""


def render_ad_slot(site: dict) -> str:
    """文末或段落间广告位（<!-- build:ad -->）：仅当 site.json -> ads.client 与 ads.slot 同时非空时渲染，否则为空。"""
    ads = site.get("ads") or {}
    client = (ads.get("client") or "").strip()
    slot = (ads.get("slot") or "").strip()
    if not (client and slot) or ads.get("provider", "adsense") != "adsense":
        return ""
    return (
        '    <aside class="ad-slot" data-ad="adsense" aria-label="赞助广告">\n'
        '      <p class="ad-label">赞助内容</p>\n'
        f'      <ins class="adsbygoogle" style="display:block" data-ad-client="{esc(client)}" '
        f'data-ad-slot="{esc(slot)}" data-ad-format="auto" data-full-width-responsive="true"></ins>\n'
        "      <script>(adsbygoogle = window.adsbygoogle || []).push({});</script>\n"
        "    </aside>"
    )


def write_ads_txt(site: dict) -> None:
    """当 site.json -> ads.client 非空时，在站点根目录生成 /ads.txt 供 Google AdSense 抓取验证；为空时删除残留文件。"""
    ads = site.get("ads") or {}
    client = (ads.get("client") or "").strip()
    ads_txt = ROOT / "ads.txt"
    if client and ads.get("provider", "adsense") == "adsense":
        pub_id = client[3:] if client.startswith("ca-pub-") else (client if client.startswith("pub-") else f"pub-{client}")
        ads_txt.write_text(f"google.com, {pub_id}, DIRECT, f08c47fec0942fa0\n", encoding="utf-8")
    elif ads_txt.exists():
        ads_txt.unlink()


def write_cname_and_robots() -> None:
    """保持 CNAME 与 robots.txt 里的 Sitemap 指向 site.json.url 对应的主域名。"""
    from urllib.parse import urlparse
    host = urlparse(SITE_URL).netloc
    if host and not host.endswith(".github.io"):
        (ROOT / "CNAME").write_text(host + "\n", encoding="utf-8")
    robots = ROOT / "robots.txt"
    if robots.exists():
        raw = robots.read_text(encoding="utf-8")
        updated = re.sub(r"^Sitemap:\s*\S+", f"Sitemap: {SITE_URL}/sitemap.xml", raw, flags=re.MULTILINE)
        if updated != raw:
            robots.write_text(updated, encoding="utf-8")


def analytics_dashboard(site: dict) -> str:
    a = site.get("analytics") or {}
    code = (a.get("code") or "").strip()
    return f"https://{code}.goatcounter.com" if code else ""


# ---------------------------------------------------------------- 评论（giscus）

def render_comments(site: dict) -> str:
    """giscus 评论区。repo_id / category_id 为空时输出空字符串（页面上不出现评论区）。"""
    c = site.get("comments") or {}
    if c.get("provider", "giscus") != "giscus" or not (c.get("repo_id") and c.get("category_id")):
        return ""
    return (
        '    <section class="section comments" id="comments">\n'
        '      <h2>留言</h2>\n'
        '      <p class="comments-note">评论存放在本站仓库的 GitHub Discussions 里，需要 GitHub 账号。国内直连不稳的话，先看完再来留。</p>\n'
        '      <script src="https://giscus.app/client.js"\n'
        f'        data-repo="{esc(c["repo"])}"\n'
        f'        data-repo-id="{esc(c["repo_id"])}"\n'
        f'        data-category="{esc(c.get("category", "Comments"))}"\n'
        f'        data-category-id="{esc(c["category_id"])}"\n'
        '        data-mapping="pathname"\n'
        '        data-strict="1"\n'
        '        data-reactions-enabled="1"\n'
        '        data-emit-metadata="0"\n'
        '        data-input-position="top"\n'
        '        data-theme="preferred_color_scheme"\n'
        '        data-lang="zh-CN"\n'
        '        data-loading="lazy"\n'
        '        crossorigin="anonymous"\n'
        '        async></script>\n'
        '    </section>'
    )


# ---------------------------------------------------------------- 站点公共头部

def page_prefix(rel_path: str) -> str:
    """页面相对站点根的路径（如 'guides/pc/index.html'）→ 回到根目录的前缀。"""
    depth = rel_path.count("/")
    return "./" if depth == 0 else "../" * depth


def current_module(site: dict, url_path: str) -> str | None:
    """按最长路径前缀匹配当前页面属于哪个导航模块（忽略锚点路径）。"""
    best, best_len = None, -1
    for mod in site.get("modules", []):
        p = mod.get("path", "")
        if p.startswith("/") and not p.startswith("/#") and url_path.startswith(p) and len(p) > best_len:
            best, best_len = mod["id"], len(p)
    return best


def render_site_header(site: dict, prefix: str, current: str | None) -> str:
    mods = {m["id"]: m for m in site.get("modules", [])}
    links = []
    for mid in site.get("nav", []):
        m = mods.get(mid)
        if not m:
            continue
        raw = m["path"]
        if raw.startswith("/#"):
            href = raw[1:] if prefix == "./" else (raw if prefix == "/" else prefix + raw.lstrip("/"))
        elif raw.startswith("/"):
            href = raw if prefix == "/" else (prefix + raw.lstrip("/"))
        else:
            href = raw
        cur = ' aria-current="page"' if mid == current else ""
        links.append(f'          <a href="{esc(href)}"{cur}>{esc(m.get("nav_label", m["name"]))}</a>')
    home = "/" if prefix == "/" else prefix
    name = esc(site.get("name", SITE_TITLE))
    return (
        '    <header class="site-header">\n'
        '      <div class="wrap">\n'
        f'        <a class="brand" href="{home}" aria-label="首页">\n'
        f'          <span class="brand-mark">{esc(name[:1])}</span>\n'
        f'          <span>{name}</span>\n'
        '        </a>\n'
        '        <nav class="site-nav" aria-label="主导航">\n'
        + "\n".join(links) + "\n"
        '          <button class="theme-toggle" type="button" data-theme-toggle aria-label="切换深浅色">\n'
        '            <span data-theme-icon>◑</span>\n'
        '          </button>\n'
        '        </nav>\n'
        '      </div>\n'
        '    </header>'
    )


def sync_head_tags(text: str, rel: str, site: dict) -> str:
    """统一维护页面 <head> 内的 robots（noindex, follow）与 Google AdSense 脚本。"""
    if "</head>" not in text:
        return text
    if is_noindex_page(rel):
        if re.search(r'<meta\s+name="robots"\s+content="[^"]*"\s*/?>', text):
            text = re.sub(
                r'<meta\s+name="robots"\s+content="[^"]*"\s*/?>',
                '<meta name="robots" content="noindex, follow" />',
                text,
                count=1,
            )
        else:
            text = text.replace("</head>", '    <meta name="robots" content="noindex, follow" />\n  </head>', 1)
    text = re.sub(r'[ \t]*<!-- build:adsense -->.*?<!-- /build:adsense -->\n?', "", text, flags=re.DOTALL)
    text = re.sub(
        r'[ \t]*<script[^>]*pagead2\.googlesyndication\.com/pagead/js/adsbygoogle\.js[^>]*></script>\n?',
        "",
        text,
    )
    if ads_allowed(rel) and "<!-- build:analytics -->" in text:
        ads_script = render_adsense_head(site)
        if ads_script:
            block = f"    <!-- build:adsense -->\n{ads_script}\n    <!-- /build:adsense -->\n  </head>"
            text = text.replace("</head>", block, 1)
    return text


def inject_site_chrome(site: dict) -> int:
    """给所有带 <!-- build:header --> 的页面生成头部；带 build:site-name 的位置填站名；统一 canonical、robots 与 AdSense <head> 注入。"""
    n = 0
    for page in sorted(ROOT.glob("**/*.html")):
        rel = page.relative_to(ROOT).as_posix()
        if page.name.startswith("._") or rel.startswith(SKIP_PREFIXES):
            continue
        text = page.read_text(encoding="utf-8")
        rewritten = re.sub(
            r'(<(?:link\s+rel="canonical"|meta\s+property="og:(?:url|image)")[^>]*\b(?:href|content)=")(?:https://lgystoic\.github\.io|https://garryling\.427795\.xyz)(?=[/"])',
            lambda m: m.group(1) + SITE_URL,
            text,
        )
        rewritten = sync_head_tags(rewritten, rel, site)
        if rewritten != text:
            page.write_text(rewritten, encoding="utf-8")
            text = rewritten
        blocks = {}
        if "<!-- build:header -->" in text:
            if rel == "404.html":
                prefix, current = "/", None
            else:
                prefix = page_prefix(rel)
                url_path = "/" + rel[: -len("index.html")] if rel.endswith("index.html") else "/" + rel
                current = current_module(site, url_path)
            blocks["header"] = render_site_header(site, prefix, current)
        if "<!-- build:site-name -->" in text:
            blocks["site-name"] = esc(site.get("name", SITE_TITLE))
        if "<!-- build:analytics -->" in text:
            blocks["analytics"] = render_analytics(site)
        if "<!-- build:ad -->" in text:
            blocks["ad"] = render_ad_slot(site) if ads_allowed(rel) else ""
        if "<!-- build:comments -->" in text:
            blocks["comments"] = render_comments(site)
        if blocks:
            inject(page, blocks)
            n += 1
    return n


def inject(path: Path, blocks: dict[str, str]) -> None:
    text = path.read_text(encoding="utf-8")
    for name, content in blocks.items():
        pattern = re.compile(
            rf"(<!-- build:{re.escape(name)} -->)(.*?)(<!-- /build:{re.escape(name)} -->)",
            re.DOTALL,
        )
        if not pattern.search(text):
            raise SystemExit(f"{path}: 缺少 <!-- build:{name} --> 标记")
        text = pattern.sub(lambda m: f"{m.group(1)}\n{content}\n    {m.group(3)}", text)
    path.write_text(text, encoding="utf-8")


def pubdate(value: str) -> str:
    try:
        dt = datetime.strptime(value, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        dt = datetime.now(timezone.utc)
    return format_datetime(dt)


def write_feed(notes: list[dict]) -> None:
    items = []
    for note in notes:
        link = SITE_URL + note_href(note, from_root=False)
        items.append(
            "    <item>\n"
            f"      <title>{esc(note.get('title', ''))}</title>\n"
            f"      <link>{esc(link)}</link>\n"
            f"      <guid isPermaLink=\"true\">{esc(link)}</guid>\n"
            f"      <pubDate>{pubdate(note.get('updated', ''))}</pubDate>\n"
            f"      <description>{esc(note.get('summary', ''))}</description>\n"
            + "".join(f"      <category>{esc(t)}</category>\n" for t in note.get("tags", []))
            + "    </item>"
        )
    feed = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">\n'
        "  <channel>\n"
        f"    <title>{esc(SITE_TITLE)}</title>\n"
        f"    <link>{SITE_URL}/</link>\n"
        f"    <description>{esc(SITE_DESC)}</description>\n"
        "    <language>zh-CN</language>\n"
        f'    <atom:link href="{SITE_URL}/feed.xml" rel="self" type="application/rss+xml" />\n'
        f"    <lastBuildDate>{pubdate(notes[0].get('updated', '') if notes else '')}</lastBuildDate>\n"
        + "\n".join(items)
        + "\n  </channel>\n</rss>\n"
    )
    (ROOT / "feed.xml").write_text(feed, encoding="utf-8")


def write_sitemap(notes: list[dict], guides: list[dict] | None = None, issues: list[dict] = ()) -> None:
    indexable_notes = [n for n in notes if not is_noindex_page(note_href(n, from_root=False))]
    latest = indexable_notes[0].get("updated") if indexable_notes else (notes[0].get("updated") if notes else None)
    urls = [(f"{SITE_URL}/", latest), (f"{SITE_URL}/notes/", latest), (f"{SITE_URL}/about/", None)]
    for extra in ("privacy", "shexian"):
        if (ROOT / extra / "index.html").exists():
            urls.append((f"{SITE_URL}/{extra}/", None))
    urls.append((f"{SITE_URL}/sglang-daily/", issues[0]["date"] if issues else None))
    urls += [(SITE_URL + issue["url"], issue["date"]) for issue in issues]
    if issues:
        urls[0] = (urls[0][0], max(latest or "", issues[0]["date"]))
    urls += [(SITE_URL + note_href(n, from_root=False), n.get("updated")) for n in indexable_notes]
    pub = [g for g in (guides or []) if g.get("status") == "published" and not is_noindex_page(g.get("path", ""))]
    if pub:
        urls.append((f"{SITE_URL}/guides/", max(g.get("updated", "") for g in pub) or None))
        urls += [(SITE_URL + g["path"], g.get("updated")) for g in pub]
    body = "\n".join(
        f"  <url>\n    <loc>{esc(loc)}</loc>\n"
        + (f"    <lastmod>{esc(mod)}</lastmod>\n" if mod else "")
        + "  </url>"
        for loc, mod in urls
    )
    (ROOT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{body}\n</urlset>\n",
        encoding="utf-8",
    )


def main() -> None:
    notes = load_notes()
    site = load_site()
    guides = build_guides()
    write_cname_and_robots()
    write_ads_txt(site)
    issues = sglang_daily.build_daily(site)
    inject_site_chrome(site)
    inject(
        ROOT / "index.html",
        {
            "verification": render_verification(site),
            "hero-stats": render_hero_stats(site, notes, guides),
            "works": render_works(site),
            "latest": render_latest(notes),
            "sglang-daily": sglang_daily.render_home_daily(issues),
            "home-guides": render_home_guides(guides),
        },
    )
    inject(
        ROOT / "notes" / "index.html",
        {
            "archive": render_archive(notes),
            "tags": render_tag_filters(notes),
            "count": f'    <p class="result-count" data-result-count>{len(notes)} 篇</p>',
        },
    )
    inject_note_jsonld(notes)
    write_feed(notes)
    write_sitemap(notes, guides, issues)
    write_llms_txt(site, notes, guides, issues)
    print(f"已生成：{len(site.get('works', []))} 个交互作品 · {len(notes)} 篇笔记 · {len(guides)} 篇指南 · {len(issues)} 期日报 · feed.xml · sitemap.xml · llms.txt")


if __name__ == "__main__":
    main()
