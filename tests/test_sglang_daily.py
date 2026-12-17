import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import sglang_daily as daily
import import_sglang_watch as importer


class DailyTests(unittest.TestCase):
    def test_markdown_blocks_and_escaping(self):
        source = """## 核心更新
### Details
#### Details
- **important** and `a < b`
  - nested

1. ordered
2. [source](https://example.org/pull/1)

> quote

---

| header | data |
| --- | --- |
| token | <\\|message\\|> |
| code | `a|b` |

```python
<script>alert(1)</script>
```

[unsafe](javascript:alert(1))
"""
        rendered = daily.render_markdown(source)
        self.assertIn('<h2 id="核心更新">', rendered)
        self.assertIn('<h3 id="details">', rendered)
        self.assertIn('<h4 id="details-2">', rendered)
        self.assertIn("<strong>important</strong>", rendered)
        self.assertIn("<code>a &lt; b</code>", rendered)
        self.assertIn("<ul>\n<li>nested", rendered)
        self.assertIn("<ol>", rendered)
        self.assertIn('target="_blank" rel="noopener noreferrer"', rendered)
        self.assertIn("<blockquote>", rendered)
        self.assertIn("<hr>", rendered)
        self.assertIn('<div class="table-wrap"><table class="daily-table">', rendered)
        self.assertIn("<td>&lt;|message|&gt;</td>", rendered)
        self.assertIn("<td><code>a|b</code></td>", rendered)
        self.assertIn("<pre><code>&lt;script&gt;", rendered)
        self.assertNotIn('<script>', rendered)
        self.assertNotIn('href="javascript:', rendered)

    def test_scope_and_table_rows(self):
        directory = ROOT / "sglang-daily"
        issues = daily.load_issues(directory / "issues")
        self.assertGreater(len(issues), 0)
        self.assertEqual([issue["date"] for issue in issues], sorted((issue["date"] for issue in issues), reverse=True))
        for issue in issues:
            with self.subTest(day=issue["date"]):
                source = (directory / "issues" / (issue["date"] + ".md")).read_text(encoding="utf-8")
                page = (directory / issue["date"] / "index.html").read_text(encoding="utf-8")
                for forbidden in ("vllm-project/vllm", "ggml-org/llama.cpp", "vllm", "llama.cpp", "四仓"):
                    self.assertNotIn(forbidden, source.lower())
                    self.assertNotIn(forbidden, page.lower())
                self.assertIn("<div class=\"daily-prose\">", page)
                table_rows = 0
                for block in importer.table_blocks(source):
                    table_rows += len(block.strip().splitlines()) - 2
                self.assertEqual(page.count("<tbody>"), page.count('<div class="table-wrap"><table class="daily-table">'))
                self.assertEqual(page.count("<tr>") - page.count("<thead>"), table_rows)
                self.assertNotRegex(page, r"<p>\|")

    def test_feed_and_index(self):
        directory = ROOT / "sglang-daily"
        issues = json.loads((directory / "issues.json").read_text(encoding="utf-8"))
        rss = ET.parse(directory / "feed.xml").getroot()
        self.assertEqual(rss.tag, "rss")
        self.assertEqual(rss.attrib["version"], "2.0")
        self.assertEqual(rss.findtext("channel/link"), "https://427795.xyz/sglang-daily/")
        self.assertEqual(rss.find("channel/{http://www.w3.org/2005/Atom}link").get("href"), "https://427795.xyz/sglang-daily/feed.xml")
        self.assertEqual([item.findtext("guid") for item in rss.findall("channel/item")],
                         ["https://427795.xyz" + issue["url"] for issue in issues])
        archive = (directory / "index.html").read_text(encoding="utf-8")
        self.assertEqual(archive.count("data-search="), len(issues))
        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        for issue in issues:
            self.assertIn(issue["url"], llms)
            self.assertIn(f'./{issue["date"]}/', archive)

    def test_import_filters_and_recalculates(self):
        source = """# 巡检日报（2026-12-17）
## 一、今日巡检速览
- **巡检时间窗**为 `2026-12-16T02:00:00Z` 至 `2026-12-17T02:00:00Z`。
- **路线图**无新增。
- **SGLang（2 项）**缓存优化。
- **SGLang-Omni（1 项）**音频优化。
| 仓库 | Commit | 精选 | 更新 Issue | 新建 Issue | 更新 PR | 退出 | 追踪 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `sgl-project/sglang@main` | 4 | 2 | 6 | 2 (1) | 7 (5 / 2) | 3 (2/1) | 8 |
| `sgl-project/sglang-omni@main` | 3 | 1 | 2 | 1 (1) | 5 (4 / 1) | 1 (1/0) | 3 |
| `vllm-project/vllm@main` | 100 | 10 | 20 | 10 (8) | 20 (10 / 4) | 7 (5/2) | 90 |
## 二、新合并入主干的高价值 Commit 解析
原硬件边界说明
### SGLang
- 第一条
### SGLang-Omni
- 第二条
### vLLM
- 范围外
## 三、单卡可接手参与机会筛查
### 新增官方明确待办（2）
- SGLang [#1](https://github.com/sgl-project/sglang/issues/1)
  - 保留硬件说明
- vLLM [#2](https://github.com/vllm-project/vllm/issues/2)
  - 排除整个条目
### 昨日候选保留（2）
| 仓库 | 内容 |
| --- | --- |
| [sgl-project/sglang-omni#3](https://github.com/sgl-project/sglang-omni/issues/3) | 保留 |
| [ggml-org/llama.cpp#4](https://github.com/ggml-org/llama.cpp/issues/4) | 范围外 |
## 四、核心路线图与重点在途 PR 跟踪
### 昨日重点 PR 增量对账
| 仓库 | 昨日 | MERGED | CLOSED | retained | total |
| --- | --- | --- | --- | --- | --- |
| `sgl-project/sglang` | 9 | 2 | 1 | 6 | 8 |
| `sgl-project/sglang-omni` | 3 | 1 | 0 | 2 | 3 |
| `ggml-org/llama.cpp` | 4 | 0 | 1 | 3 | 3 |
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "2026-12-17.md"
            path.write_text(source, encoding="utf-8")
            result = importer.import_report(path)
        self.assertIn("| **合计** | **7** | **3** | **8** | **3 (2)** | **12 (9 / 3)** | **4 (3/1)** | **11** |", result)
        self.assertIn("| **合计** | **12** | **3** | **1** | **8** | **11** |", result)
        self.assertIn("新增官方明确待办（1）", result)
        self.assertIn("保留硬件说明", result)
        self.assertIn("原硬件边界说明", result)
        self.assertIn("昨日候选保留（1）", result)
        self.assertNotRegex(result.lower(), r"vllm|llama\.cpp|四仓|排除整个条目")

    def test_build_is_idempotent(self):
        directory = ROOT / "sglang-daily"
        paths = [directory / "index.html", directory / "feed.xml", directory / "issues.json",
                 *sorted(directory.glob("????-??-??/index.html")), ROOT / "index.html",
                 ROOT / "llms.txt", ROOT / "sitemap.xml"]
        before = {path: path.read_bytes() for path in paths}
        subprocess.run([sys.executable, str(ROOT / "tools/build.py")], cwd=ROOT, check=True, capture_output=True)
        for path, initial in before.items():
            self.assertEqual(path.read_bytes(), initial, str(path.relative_to(ROOT)))
