# AGENTS.md

给任何接手这个仓库的 agent（Claude Code、Codex、Cursor 等）。人读的说明见 `README.md`，Claude Code 会自动读同内容的 `CLAUDE.md`。

## 这是什么

Anaxagore（`https://427795.xyz` / `lgystoic.github.io`）：托管在 GitHub Pages 上的纯静态个人站点。核心内容包括：
- 交互作品：香港全境像素志（`https://hk.427795.xyz/`）、澳门全境像素志（`https://macau.427795.xyz/`）、徽州古城 16K 动态像素沙盘（`/huizhou-diorama/`）、一城徽州三维游记（`/shexian/`）
- SGLang 工程日报（`/sglang-daily/`，每日 20:00 CST，源 Markdown 在 `sglang-daily/issues/`）
- 技术笔记（`/notes/`，索引 `notes/notes.json`）
- 上手指南（`/guides/`，索引 `guides/guides.json`）
- 关于与隐私政策（`/about/`、`/privacy/`）

本地不入库的草稿、数据、密钥统一放在 `_local/`（通过 `.git/info/exclude` 纯本地忽略，绝不进入公开 Git 历史）。

## 开始任何任务前

1. 读 `docs/prd/agent.md`：不变量、仓库地图、命令与发布流程。
2. 读要动的模块的 PRD：`docs/prd/<模块>.md`（索引 `docs/prd/README.md`）。

## 铁律

- 纯静态、无框架、零外部字体请求；页面不加载第三方脚本（GoatCounter 统计、giscus 评论与允许页的 AdSense 除外）。
- 日报仅收录 SGLang 与 SGLang-Omni，保持可索引且禁用 AdSense。
- 手机 340–430px 不横向溢出：可用 `tools/check_mobile.py` 验证 `scrollWidth <= viewport`。
- 指南用词写「推荐」不写「推广」；无免责声明、无地址生成器。
- 严禁提交 `_local/`、`.mcp/`、`.pixi/`、`pixi.toml`、`pixi.lock`、`._*` 或任何密钥。
- 不把 AI 模型型号写进 commit / PR。

## 改完怎么交

```bash
python3 tools/build.py && python3 -m pytest -q tests
```

## 相关目录

- `projects/`：外部开源项目的浅克隆 submodule；主仓库只提交 submodule 指针，流程见 `projects/README.md`。
- `_local/`：纯本地工作区（`scratch/`、`drafts/`、`data/`、`secrets/`），仅本机存在。
