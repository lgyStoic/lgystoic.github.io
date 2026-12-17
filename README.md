# Anaxagore（427795.xyz）

**站点：<https://427795.xyz>**（`lgystoic.github.io` 自动跳转至此）

纯静态个人作品与中文技术笔记站，零框架、零外部字体，GitHub Pages 直接托管仓库根目录：

- **交互作品** — 香港全境像素志（`hk.427795.xyz`）、澳门全境像素志（`macau.427795.xyz`）、徽州古城 16K 动态像素沙盘（`/huizhou-diorama/`）、一城徽州 · 歙县古城游记（`/shexian/`）
- **[SGLang 工程日报](https://427795.xyz/sglang-daily/)** — 每日 20:00 CST 跟踪 SGLang 与 SGLang-Omni 主干、单卡优化与路线图
- **[技术笔记](https://427795.xyz/notes/)** — GPU kernel、训练性能、生成模型与空间可视化
- **[上手指南](https://427795.xyz/guides/)** — 从零开始用 AI 工具的三步实操教程
- **[关于](https://427795.xyz/about/)** / **[隐私政策](https://427795.xyz/privacy/)**

内容索引由 `site.json`、`notes/notes.json`、`guides/guides.json` 与 `sglang-daily/issues/` 驱动，列表、导航、RSS、sitemap 与 `llms.txt` 全部由 `tools/build.py` 预渲染生成。

## 结构

每个模块的产品说明（功能清单、管线、数据模型、规则、待办、改动去哪改）在 [`docs/prd/`](docs/prd/README.md)，改功能前先读、改完顺手更新。


```text
index.html         首页：Hero + 交互作品（2×2 网格）+ SGLang 日报 + 最新笔记 + 上手指南
sglang-daily/      工程日报源 Markdown、归档、各期正文与 RSS
notes/             技术笔记归档页（notes.json 为唯一内容索引）与各篇正文
guides/            三步上手指南（guides.json / links.json / support.json）
huizhou-diorama/   徽州古城 16K 动态像素沙盘
shexian/           一城徽州 · 歙县古城游记
about/ privacy/    关于页与隐私政策
site.json          站点元数据、导航、交互作品注册表与配置
site.css site.js   现代工程风样式（深浅双主题）与搜索/筛选/分享交互
tools/build.py     预渲染全站列表、公共头部、JSON-LD、feed.xml、sitemap.xml、llms.txt
tools/prd_index.py 生成 docs/prd/index.html
projects/          外部开源项目 submodule 控制面（不发布到 Pages）
templates/note/    新笔记起步模板
_local/            纯本地工作区（仅本机忽略，不入库）
```

## 开源贡献项目

`projects/` 把个人站的任务卡、Gemini 审查与实际 fork 连接起来。它以 Git submodule 管理 fork，只保存固定提交指针，因此不会把 SGLang 等大型项目源码与历史塞进 Pages 仓库。开发流程见 [`projects/README.md`](projects/README.md)。

列表是**预渲染进 HTML** 的，不是前端 fetch 出来的：搜索引擎和社交卡片能抓到内容，
禁用 JS 也能正常读。JS 只负责深浅色切换和归档页的搜索/筛选。

## 本地预览

```bash
python3 -m http.server 8765
# http://localhost:8765/
```

## 添加新笔记

1. 复制模板并写内容：

```bash
cp -R templates/note notes/my-new-note
```

2. 在 `notes/notes.json` 追加一条元数据（`updated` 决定排序）：

```json
{
  "title": "新笔记标题",
  "slug": "my-new-note",
  "url": "./notes/my-new-note/",
  "absoluteUrl": "/notes/my-new-note/",
  "source": "课程或论文来源",
  "tags": ["tag-1", "tag-2"],
  "summary": "一句话说明这篇笔记讲什么。",
  "status": "已发布",
  "featured": false,
  "updated": "2026-09-13"
}
```

3. 重新生成列表、RSS 和 sitemap：

```bash
python3 tools/build.py
```

4. 走分支 + PR 合并（内容改动也一样，不直接推 master，见 `docs/prd/site.md` §2）：

```bash
git checkout -b notes/my-new-note
git add -A && git commit -m "notes: 新增 xxx"
git push -u origin notes/my-new-note   # 然后开 PR，squash 合到 master
```

> 脚本只改写页面里 `<!-- build:xxx -->` 到 `<!-- /build:xxx -->` 之间的内容，
> 标记之外的排版随便改，重跑不会被覆盖。`featured` 字段目前不影响首页，
> 首页展示的是最近更新的 6 篇。

## 发布

GitHub Pages：Deploy from a branch，`master` 分支，`/ (root)` 目录，线上地址 <https://427795.xyz/>。

## 来源与版权提醒

MIT 6.S184 页面是个人学习整理，原课程网站是 <https://diffusion.csail.mit.edu/>。
公开发布时请保留来源说明；不确定课程图表是否允许转载的，建议换成自己的图解或只留文字总结。
