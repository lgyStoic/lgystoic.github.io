# Agent 规格（精简版）

> 本文档供接手仓库的 Agent 快速对齐站点架构、不变量与构建命令。人读总览见 `/docs/prd/`。

## 1. 站点定位与模块

- **主域名**：`https://427795.xyz`（GitHub Pages 静态托管，无后端服务器）
- **核心模块**：
  - **首页** (`index.html`)：现代工程风双主题（浅/深），展示四大交互作品、最新一期 SGLang 日报、最新 6 篇笔记与 3 步上手指南入口。
  - **交互作品** (`site.json -> works`)：
    - 香港全境像素志 (`https://hk.427795.xyz/`)
    - 澳门全境像素志 (`https://macau.427795.xyz/`)
    - 徽州古城 16K 动态像素沙盘 (`/huizhou-diorama/`)
    - 一城徽州 · 歙县古城游记 (`/shexian/`)
  - **SGLang 工程日报** (`/sglang-daily/`，`sglang-daily/issues/`)：每日 20:00 CST，聚焦两仓，静态归档搜索与独立 RSS。
  - **技术笔记** (`/notes/`，`notes/notes.json`)：18 篇笔记，支持关键词搜索与标签筛选。
  - **上手指南** (`/guides/`，`guides/guides.json`)：3 步教程与推荐位/打赏卡片注入。
  - **关于与隐私政策** (`/about/`、`/privacy/`)。
- **纯本地工作区**：`_local/{scratch,drafts,data,secrets}`，通过 `.git/info/exclude` 忽略，绝不提交到 Git。

## 2. 不变量

1. 纯静态 HTML/CSS/JS，无前端框架，零外部字体请求。
2. 第三方脚本仅允许 GoatCounter（统计）、giscus（评论）与允许页 `<head>` 内的 Google AdSense。
3. 手机 340–430px 宽度零横向溢出（`scrollWidth <= viewport`）。
4. `guides/proxy/` 与 `notes/gcp-e2-micro-vps-monitoring/` 保持 `noindex, follow` 且不加载广告脚本、不进入 `sitemap.xml`。
5. `/sglang-daily/` 及各期保持可索引，禁用 AdSense 脚本与广告位。
6. 指南文案写「推荐」不写「推广」，无免责声明、无地址生成器。
7. 严禁提交 `_local/`、`.mcp/`、`.pixi/`、`pixi.toml`、`pixi.lock`、`._*` 或密钥。
8. 提交信息与 PR 不写 AI 模型名称。

## 3. 常用命令

```bash
# 重建首页、归档页、指南注入、RSS、sitemap 与 llms.txt
python3 tools/build.py

# 重建 PRD 索引页
python3 tools/prd_index.py

# 运行测试
python3 -m pytest -q tests

# 移动端视口巡检（需 Playwright）
python3 tools/check_mobile.py
```
