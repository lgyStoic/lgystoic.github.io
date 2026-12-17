# PRD：SGLang & SGLang-Omni 工程日报

## 范围与呈现

- 每日 20:00 CST 更新，聚焦 `sgl-project/sglang` 和 `sgl-project/sglang-omni` 默认分支的高价值合入、单卡参与机会、路线图及在途 PR。巡检时间窗以源报告为准。
- 首页展示最新一期，导航「日报」进入 `/sglang-daily/`；归档页预渲染所有期次，复用 `site.js` 的搜索支持，按标题、摘要、标签过滤。
- 每期永久链接 `/sglang-daily/YYYY-MM-DD/` 包含统计、完整正文、前后期导航、分享与公共评论标记。
- 全部页面可索引，具备 canonical、OG 和 JSON-LD；日报路径禁止 AdSense 脚本及广告位，保留统一统计。

## 源数据与构建

每期 Markdown 位于 `sglang-daily/issues/YYYY-MM-DD.md`，首部由 `---` 包裹，以单行 `key: value` 表示元数据。

| 字段 | 内容 |
|---|---|
| date | ISO 日期，与文件名一致 |
| title | 日报标题 |
| summary | 当日核心摘要 |
| window | 巡检时间窗说明 |
| sglang_commits / sglang_featured | SGLang 合入与精选计数 |
| omni_commits / omni_featured | SGLang-Omni 合入与精选计数 |
| tags | 逗号分隔标签 |

导入本地巡检报告（支持多个日期文件或目录）：

```bash
python3 tools/import_sglang_watch.py /Volumes/CodexNAS/Codex/_shared/repos/studio/tools/sglang-watch/reports/YYYY-MM-DD.md
python3 tools/build.py
```

导入脚本按章节过滤、重算两仓统计与 PR 对账合计；保留源报告硬件边界，混合假设仅提取能独立归属的验证步骤。出现无法归属的其他仓库内容时拒绝写出。构建仅使用 Python 标准库，支持标题锚点、列表、引用、围栏代码、表格、水平线及行内代码、粗体、链接；所有表格位于可横向滚动的 `.table-wrap` 中，页面在移动端保持视口宽度。

构建产物为归档页、各期 HTML、`sglang-daily/issues.json`（日期倒序）和 `sglang-daily/feed.xml`（RSS 2.0），并加入首页、站点地图及 `llms.txt`。源 Markdown 与生成产物随站点发布。

## 验证

```bash
python3 tools/build.py
python3 tools/prd_index.py
python3 -m unittest discover -s tests -v
```
