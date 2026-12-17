"""构建 SGLang 工程日报的静态页面、RSS 和元信息索引。"""

from __future__ import annotations

import html
import json
import re
from datetime import date, datetime, time, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
TITLE = "SGLang & SGLang-Omni 工程日报"
DESCRIPTION = "每日 20:00 CST 跟踪 sgl-project/sglang 与 sgl-project/sglang-omni 主干高价值更新、单卡优化与路线图。"
COUNTS = ("sglang_commits", "sglang_featured", "omni_commits", "omni_featured")
FORBIDDEN = re.compile(r"vllm|llama\.cpp|四仓", re.I)
INLINE = re.compile(r"`([^`]+)`|\*\*(.+?)\*\*|\[([^\[\]]+)\]\(([^\s()]+(?:\([^()]*\)[^\s()]*)?)\)")
LIST = re.compile(r"^( *)([-+*]|\d+\.)\s+(.*)$")
HEADING = re.compile(r"^(#{2,4})\s+(.+)$")
RULE = re.compile(r"^\s*---+\s*$")


def esc(value):
    return html.escape(str(value), quote=True)


def inline(text):
    """先识别 Markdown 标记，再转义文本与属性，避免原始 HTML 注入。"""
    parts = []
    end = 0
    for match in INLINE.finditer(text):
        parts.append(esc(text[end:match.start()]))
        code, bold, label, url = match.groups()
        if code is not None:
            parts.append(f"<code>{esc(code)}</code>")
        elif bold is not None:
            parts.append(f"<strong>{inline(bold)}</strong>")
        else:
            try:
                parsed = urlsplit(url)
                safe = parsed.scheme in ("http", "https", "mailto", "") and not url.startswith("//") and "\\" not in url
            except ValueError:
                safe = False
            if safe:
                external = ' target="_blank" rel="noopener noreferrer"' if parsed.scheme in ("http", "https") else ""
                parts.append(f'<a href="{esc(url)}"{external}>{inline(label)}</a>')
            else:
                parts.append(esc(match.group()))
        end = match.end()
    parts.append(esc(text[end:]))
    return "".join(parts)


def plain(text):
    """从行内 Markdown 获取摘要及搜索文本。"""
    text = re.sub(r"\[([^\[\]]+)\]\([^)]*\)", r"\1", text)
    return text.replace("**", "").replace("`", "")


def table_cells(line):
    """允许单元格内的代码管道和转义管道。"""
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|") and not line.endswith(r"\|"):
        line = line[:-1]
    cells = [""]
    in_code = False
    for token in re.findall(r"\\\||`|\||[^\\`|]+|\\", line):
        if token == "`":
            in_code = not in_code
        if token == "|" and not in_code:
            cells.append("")
        else:
            cells[-1] += token.replace(r"\|", "|")
    return [cell.strip() for cell in cells]


def is_table(lines, index):
    if index + 1 >= len(lines) or "|" not in lines[index]:
        return False
    headers = table_cells(lines[index])
    separators = table_cells(lines[index + 1])
    return len(headers) == len(separators) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in separators)


def render_markdown(markdown):
    lines = markdown.splitlines()
    anchors = set()

    def anchor(title):
        base = re.sub(r"[^\w\-]+", "-", plain(title).lower()).strip("-") or "section"
        value = base
        suffix = 2
        while value in anchors:
            value = f"{base}-{suffix}"
            suffix += 1
        anchors.add(value)
        return value

    def render_list(index):
        first = LIST.match(lines[index])
        indent = len(first[1])
        ordered = first[2].endswith(".")
        tag = "ol" if ordered else "ul"
        start = int(first[2][:-1]) if ordered else 1
        attr = f' start="{start}"' if start != 1 else ""
        result = [f"<{tag}{attr}>"]
        while index < len(lines):
            match = LIST.match(lines[index])
            if not match or len(match[1]) != indent or match[2].endswith(".") != ordered:
                break
            result.append(f"<li>{inline(match[3])}")
            index += 1
            while index < len(lines) and lines[index].strip():
                nested = LIST.match(lines[index])
                if nested and len(nested[1]) > indent:
                    rendered, index = render_list(index)
                    result.append(rendered)
                elif not nested and len(lines[index]) - len(lines[index].lstrip()) > indent:
                    result.append(" " + inline(lines[index].strip()))
                    index += 1
                else:
                    break
            result.append("</li>")
        result.append(f"</{tag}>")
        return "\n".join(result), index

    def starts_block(index):
        line = lines[index]
        return (not line.strip() or HEADING.match(line) or LIST.match(line)
                or RULE.match(line) or line.lstrip().startswith(("```", ">")) or is_table(lines, index))

    result = []
    i = 0
    while i < len(lines):
        line = lines[i]
        heading = HEADING.match(line)
        if not line.strip():
            i += 1
        elif heading:
            level = len(heading[1])
            result.append(f'<h{level} id="{esc(anchor(heading[2]))}">{inline(heading[2])}</h{level}>')
            i += 1
        elif line.lstrip().startswith("```"):
            fence = re.match(r"`{3,}", line.lstrip())[0]
            i += 1
            code = []
            while i < len(lines) and lines[i].strip() != fence:
                code.append(lines[i])
                i += 1
            result.append(f"<pre><code>{esc(chr(10).join(code))}</code></pre>")
            i += 1
        elif RULE.match(line):
            result.append("<hr>")
            i += 1
        elif is_table(lines, i):
            headers = table_cells(line)
            result.append('<div class="table-wrap"><table class="daily-table"><thead><tr>' +
                          "".join(f'<th scope="col">{inline(cell)}</th>' for cell in headers) + "</tr></thead><tbody>")
            i += 2
            while i < len(lines) and lines[i].strip() and "|" in lines[i] and not HEADING.match(lines[i]):
                cells = table_cells(lines[i])
                if len(cells) != len(headers):
                    break
                result.append("<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in cells) + "</tr>")
                i += 1
            result.append("</tbody></table></div>")
        elif LIST.match(line):
            rendered, i = render_list(i)
            result.append(rendered)
        elif line.lstrip().startswith(">"):
            quote = []
            while i < len(lines) and lines[i].lstrip().startswith(">"):
                quote.append(lines[i].lstrip()[1:].strip())
                i += 1
            result.append(f"<blockquote><p>{inline(' '.join(quote))}</p></blockquote>")
        else:
            paragraph = [line.strip()]
            i += 1
            while i < len(lines) and not starts_block(i):
                paragraph.append(lines[i].strip())
                i += 1
            result.append(f"<p>{inline(' '.join(paragraph))}</p>")
    return "\n".join(result)


def load_issues(directory):
    issues = []
    for path in sorted(directory.glob("????-??-??.md"), reverse=True):
        raw = path.read_text(encoding="utf-8")
        if FORBIDDEN.search(raw):
            raise ValueError(f"{path}: 日报包含范围外仓库内容")
        parts = re.split(r"^---\s*$", raw, maxsplit=2, flags=re.M)
        if len(parts) != 3 or parts[0].strip():
            raise ValueError(f"{path}: 缺少 frontmatter")
        meta = dict(line.split(":", 1) for line in parts[1].strip().splitlines())
        meta = {key.strip(): value.strip() for key, value in meta.items()}
        if date.fromisoformat(meta["date"]).isoformat() != path.stem:
            raise ValueError(f"{path}: date 与文件名不一致")
        for key in COUNTS:
            meta[key] = int(meta[key])
            if meta[key] < 0:
                raise ValueError(f"{path}: {key} 不能为负数")
        for key in ("title", "summary", "window"):
            if not meta[key]:
                raise ValueError(f"{path}: 缺少 {key}")
        meta["tags"] = [tag.strip() for tag in meta["tags"].split(",") if tag.strip()]
        meta["url"] = f"/sglang-daily/{meta['date']}/"
        meta["body"] = parts[2].strip()
        overview = meta["body"].split("## 二、")[0]
        meta["highlights"] = [m[1].strip() for m in re.finditer(
            r"^\s*(?:- |\d+\. )(\*\*SGLang(?:-Omni)?[（(].+)$", overview, re.M)]
        issues.append(meta)
    return issues


def stats(issue):
    return '<div class="daily-stats">' + "".join(
        f'<div><strong>{name}</strong><span>{issue[key + "_commits"]} Commit · {issue[key + "_featured"]} 精选</span></div>'
        for name, key in (("SGLang", "sglang"), ("SGLang-Omni", "omni"))
    ) + "</div>"


def latest_card(issue, prefix, *, highlights=False):
    href = f"{prefix}{issue['date']}/"
    points = ""
    if highlights and issue["highlights"]:
        points = '<ul class="daily-highlights">' + "".join(
            f"<li>{inline(point)}</li>" for point in issue["highlights"][:3]
        ) + "</ul>"
    return (f'<article class="daily-card"><time datetime="{issue["date"]}">{issue["date"]}</time>'
            f'<h3><a href="{href}">{esc(issue["title"])}</a></h3><p>{esc(issue["summary"])}</p>'
            f'{stats(issue)}{points}<a class="daily-button" href="{href}">阅读本期 →</a></article>')


def render_home_daily(issues):
    return latest_card(issues[0], "./sglang-daily/") if issues else '<p>暂无日报。</p>'


def ld(data):
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False).replace("<", "\\u003c") + "</script>"


def page(site, title, description, path, content, schema, *, article=False):
    base = site["url"].rstrip("/")
    url = base + path
    prefix = "../../" if article else "../"
    name = esc(site["name"])
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>{esc(title)} | {name}</title>
  <meta name="description" content="{esc(description)}" />
  <link rel="canonical" href="{esc(url)}" />
  <meta property="og:type" content="{'article' if article else 'website'}" />
  <meta property="og:title" content="{esc(title)}" />
  <meta property="og:description" content="{esc(description)}" />
  <meta property="og:url" content="{esc(url)}" />
  <meta property="og:site_name" content="{name}" />
  <link rel="alternate" type="application/rss+xml" title="{esc(TITLE)}" href="{'../feed.xml' if article else './feed.xml'}" />
  <link rel="stylesheet" href="{prefix}site.css" />
  {ld(schema)}
</head>
<body class="wide">
  <!-- build:header -->
  <!-- /build:header -->
  <main class="wrap daily-main">
{content}
  </main>
  <footer class="site-footer"><div class="wrap"><span>© 2026 <!-- build:site-name -->{name}<!-- /build:site-name --></span><a href="{prefix}about/">关于</a></div></footer>
  <script src="{prefix}site.js" defer></script>
  <!-- build:analytics -->
  <!-- /build:analytics -->
</body>
</html>
"""


def archive_page(site, issues):
    rows = []
    for issue in issues:
        search = " ".join([issue["title"], issue["summary"], *issue["tags"]]).lower()
        tags = " · ".join(issue["tags"])
        tag_values = "|".join(issue["tags"])
        rows.append(f'<li data-search="{esc(search)}" data-tags="{esc(tag_values)}"><time datetime="{issue["date"]}">{issue["date"]}</time>'
                    f'<h3><a href="./{issue["date"]}/">{esc(issue["title"])}</a></h3>'
                    f'<p>{esc(issue["summary"])}</p><p class="daily-tags">{esc(tags)}</p>{stats(issue)}</li>')
    content = f"""<section class="intro">
  <h1>{esc(TITLE)}</h1>
  <p class="bio">{DESCRIPTION}</p>
  <ul class="links">
    <li><a href="./feed.xml">RSS 订阅</a></li>
    <li><a href="https://github.com/sgl-project/sglang" target="_blank" rel="noopener noreferrer">SGLang ↗</a></li>
    <li><a href="https://github.com/sgl-project/sglang-omni" target="_blank" rel="noopener noreferrer">SGLang-Omni ↗</a></li>
  </ul>
</section>
<section class="section">
  <div class="section-head"><h2>最新一期</h2></div>
  {latest_card(issues[0], "./", highlights=True) if issues else '<p>暂无日报。</p>'}
</section>
<section class="section">
  <div class="section-head"><h2>全部往期归档</h2></div>
  <label class="daily-search">搜索日报<input type="search" data-search-input placeholder="标题、摘要或标签" /></label>
  <p class="result-count" data-result-count data-unit="期">{len(issues)} 期</p>
  <ul class="daily-archive" data-archive>{''.join(rows)}</ul>
  <p data-empty hidden>暂无匹配日报。</p>
</section>"""
    return page(site, TITLE, DESCRIPTION, "/sglang-daily/", content, {
        "@context": "https://schema.org", "@type": "CollectionPage", "name": TITLE,
        "description": DESCRIPTION, "url": site["url"].rstrip("/") + "/sglang-daily/",
        "inLanguage": "zh-CN",
    })


def issue_page(site, issues, index):
    issue = issues[index]
    base = site["url"].rstrip("/")
    url = base + issue["url"]
    links = []
    for label, neighbor in (("上一期", index + 1), ("下一期", index - 1)):
        if 0 <= neighbor < len(issues):
            day = issues[neighbor]["date"]
            links.append(f'<a href="../{day}/">{label} · {day}</a>')
    content = f"""<article>
  <section class="intro">
    <a class="text-link" href="../">← 日报归档</a>
    <p class="daily-date"><time datetime="{issue["date"]}">{issue["date"]}</time></p>
    <h1>{esc(issue["title"])}</h1>
    <p class="bio">{esc(issue["summary"])}</p>
    <p class="daily-window">{esc(issue["window"])}</p>
    {stats(issue)}
  </section>
  <div class="daily-prose">{render_markdown(issue["body"])}</div>
</article>
<nav class="daily-pagination" aria-label="往期导航">{''.join(links)}</nav>
<div class="share" data-share>
  <button class="btn-sm" type="button" data-share-copy>复制链接</button>
  <button class="btn-sm" type="button" data-share-native hidden>分享…</button>
</div>
<!-- build:comments -->
<!-- /build:comments -->"""
    crumbs = [{"@type": "ListItem", "position": i, "name": name, "item": href}
              for i, (name, href) in enumerate([(site["name"], base + "/"), (TITLE, base + "/sglang-daily/"), (issue["title"], url)], 1)]
    schema = {"@context": "https://schema.org", "@graph": [
        {"@type": "BreadcrumbList", "itemListElement": crumbs},
        {"@type": "TechArticle", "headline": issue["title"], "description": issue["summary"],
         "datePublished": issue["date"], "dateModified": issue["date"], "url": url,
         "mainEntityOfPage": url, "inLanguage": "zh-CN", "keywords": issue["tags"],
         "author": {"@type": "Person", "name": site["name"], "url": base + "/about/"}},
    ]}
    return page(site, issue["title"], issue["summary"], issue["url"], content, schema, article=True)


def write_feed(directory, site, issues):
    base = site["url"].rstrip("/")
    rss = ET.Element("rss", version="2.0")
    channel = ET.SubElement(rss, "channel")
    for name, value in (("title", TITLE), ("link", base + "/sglang-daily/"), ("description", DESCRIPTION), ("language", "zh-CN")):
        ET.SubElement(channel, name).text = value
    ET.register_namespace("atom", "http://www.w3.org/2005/Atom")
    ET.SubElement(channel, "{http://www.w3.org/2005/Atom}link", href=base + "/sglang-daily/feed.xml", rel="self", type="application/rss+xml")

    def pubdate(issue):
        return format_datetime(datetime.combine(date.fromisoformat(issue["date"]), time(20), timezone(timedelta(hours=8))))

    if issues:
        ET.SubElement(channel, "lastBuildDate").text = pubdate(issues[0])
    for issue in issues:
        item = ET.SubElement(channel, "item")
        link = base + issue["url"]
        for name, value in (("title", issue["title"]), ("link", link), ("description", issue["summary"]), ("pubDate", pubdate(issue))):
            ET.SubElement(item, name).text = value
        ET.SubElement(item, "guid", isPermaLink="true").text = link
        for tag in issue["tags"]:
            ET.SubElement(item, "category").text = tag
    ET.indent(rss, space="  ")
    ET.ElementTree(rss).write(directory / "feed.xml", encoding="utf-8", xml_declaration=True)


def build_daily(site, root=ROOT):
    directory = root / "sglang-daily"
    directory.mkdir(exist_ok=True)
    issues = load_issues(directory / "issues")
    (directory / "index.html").write_text(archive_page(site, issues), encoding="utf-8")
    for index, issue in enumerate(issues):
        target = directory / issue["date"]
        target.mkdir(exist_ok=True)
        (target / "index.html").write_text(issue_page(site, issues, index), encoding="utf-8")
    metadata = [{key: value for key, value in issue.items() if key not in ("body", "highlights")} for issue in issues]
    (directory / "issues.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_feed(directory, site, issues)
    return issues
