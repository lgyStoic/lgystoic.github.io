#!/usr/bin/env python3
"""生成 docs/prd/index.html：站点产品说明总览（人读版）。

用法：python3 tools/prd_index.py && python3 tools/build.py
"""

from pathlib import Path

import build

ROOT = Path(__file__).resolve().parent.parent
GH = "https://github.com/lgyStoic/lgystoic.github.io/blob/master/docs/prd/"

MODULES = [
    ("site", "站点框架", "site.json 注册表、公共顶栏注入、双主题现代工程风样式、SEO/GEO 与 AdSense 规则"),
    ("sglang-daily", "SGLang 工程日报", "两仓主干与单卡优化巡检、静态归档搜索、RSS、无广告"),
    ("notes", "技术笔记", "notes/notes.json 索引、按年归档、关键词搜索、标签筛选、RSS 与 BlogPosting 结构化数据"),
    ("guides", "上手指南", "租电脑 → 代理软件 → ChatGPT 三步路径、推荐位注册表与打赏卡片注入"),
    ("shexian", "三维古城与沙盘", "香港/澳门/徽州像素沙盘与一城徽州三维走读游记"),
    ("geo", "GEO（AI 搜索引用）", "llms.txt、sitemap.xml、canonical 与全站 schema.org JSON-LD"),
]

PIPELINES = [
    ("交互作品", "site.json -> works", "tools/build.py", "site.json", "/#works、/huizhou-diorama/、/shexian/"),
    ("SGLang 日报", "sglang-daily/issues/*.md", "tools/sglang_daily.py", "sglang-daily/issues.json", "/sglang-daily/、/sglang-daily/feed.xml"),
    ("技术笔记", "notes/notes.json", "tools/build.py", "notes/notes.json", "/notes/、/feed.xml、/sitemap.xml"),
    ("上手指南", "guides/guides.json、links.json", "tools/build.py", "guides/*.json", "/guides/、/guides/<step>/"),
    ("PRD 总览", "docs/prd/*.md", "tools/prd_index.py", "docs/prd/agent.md", "/docs/prd/"),
]


def main() -> None:
    cards = "".join(
        f'<article class="prd-card"><h3><a href="{GH}{k}.md" rel="noopener">{n}</a></h3><p>{b}</p></article>'
        for k, n, b in MODULES
    )
    rows = "".join(
        f"<tr><td><b>{m}</b></td><td>{s}</td><td><code>{t}</code></td><td><code>{d}</code></td><td>{p}</td></tr>"
        for m, s, t, d, p in PIPELINES
    )
    html_text = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="robots" content="noindex" />
<title>站点产品说明 · 人读版 | Anaxagore</title>
<link rel="stylesheet" href="../../site.css" />
<style>
.prd-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,17rem),1fr));gap:1rem;margin:1.2rem 0}}
.prd-card{{padding:1.1rem 1.2rem;border:1px solid var(--line);border-radius:var(--radius);background:var(--surface)}}
.prd-card h3{{margin:0 0 .4rem;font-size:1.02rem}}
.prd-card p{{margin:0;color:var(--ink-soft);font-size:.9rem;line-height:1.6}}
.pipe{{width:100%;border-collapse:collapse;font-size:.88rem}}
.pipe th,.pipe td{{padding:.55rem .6rem;border-top:1px solid var(--line-soft);vertical-align:top;text-align:left;line-height:1.55}}
.pipe th{{color:var(--muted);font-size:.74rem;font-family:var(--mono)}}
.rule{{margin:.45rem 0;line-height:1.7;color:var(--ink-soft)}}
</style>
</head>
<body class="wide">
<!-- build:header -->
<!-- /build:header -->
<main class="wrap">
<section class="intro">
<p class="kicker">PRD</p>
<h1>站点产品说明（人读版）</h1>
<p class="bio">聚焦核心模块的产品与工程总览；给 Agent 使用的压缩规格在 <a href="{GH}agent.md" rel="noopener">agent.md</a>。</p>
</section>

<section class="section">
<h2>一、核心模块</h2>
<div class="prd-grid">{cards}</div>
</section>

<section class="section">
<h2>二、构建管线</h2>
<div class="table-wrap"><table class="pipe"><thead><tr><th>模块</th><th>配置 / 源</th><th>脚本</th><th>数据</th><th>产物页面</th></tr></thead><tbody>{rows}</tbody></table></div>
</section>

<section class="section">
<h2>三、站点不变量</h2>
<ul>
<li class="rule">纯静态 HTML/CSS/JS，无前端框架，零外部字体请求。</li>
<li class="rule">手机 340–430px 宽度零横向溢出。</li>
<li class="rule">本地草稿、数据与密钥统一放 <code>_local/</code>（由 <code>.git/info/exclude</code> 纯本地忽略）。</li>
<li class="rule">推荐位统一写「推荐」，不写「推广」或免责声明。</li>
</ul>
</section>
</main>
<footer class="site-footer"><div class="wrap"><span>© 2026 <!-- build:site-name -->Anaxagore<!-- /build:site-name --></span><span><a href="../../about/">关于</a></span></div></footer>
<script src="../../site.js" defer></script>
</body>
</html>
"""
    out = ROOT / "docs/prd/index.html"
    out.write_text(html_text, encoding="utf-8")
    site = build.load_site()
    build.inject(out, {"header": build.render_site_header(site, "../../", None),
                       "site-name": build.esc(site["name"])})
    print(f"写入 {out.relative_to(ROOT)}（{len(out.read_text(encoding='utf-8'))} 字）")


if __name__ == "__main__":
    main()
