# 产品说明（PRD）索引

两个版本：**人读版**总览在站内 `/docs/prd/`（源文件 `index.html`，由 `tools/prd_index.py` 生成）；**agent 版**压缩规格 `agent.md`，仓库根目录的 `AGENTS.md` / `CLAUDE.md` 让每次会话先读它。

| 模块 | 页面 | 文档 |
|---|---|---|
| 站点框架与交互作品入口 | 全站 | [site.md](site.md) |
| SGLang 工程日报 | `/sglang-daily/` | [sglang-daily.md](sglang-daily.md) |
| 技术笔记 | `/notes/` | [notes.md](notes.md) |
| 上手指南 | `/guides/` | [guides.md](guides.md) |
| 歙县古城三维游记 | `/shexian/` | [shexian.md](shexian.md) |
| GEO（AI 搜索引用） | 全站 | [geo.md](geo.md) |

站点级共同约束：纯静态、无框架、零外部字体请求；页面不加载多余第三方脚本（GoatCounter、giscus 与允许页的 AdSense 除外）；手机 340–430px 宽不横向溢出；数据即文件（`site.json` / `notes/notes.json` / `guides/guides.json` / `sglang-daily/issues/`），本地私密与草稿文件一律放 `_local/`。
