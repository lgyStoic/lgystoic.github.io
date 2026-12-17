#!/usr/bin/env python3
"""从本地巡检报告提取两仓工程日报。"""

from __future__ import annotations

import argparse
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from sglang_daily import COUNTS, FORBIDDEN, ROOT, plain, table_cells

REPOS = ("sgl-project/sglang", "sgl-project/sglang-omni")
TARGET = re.compile(r"sgl-project/sglang(?:-omni)?(?![\w-])|\bsglang(?:-omni)?\b", re.I)
REPO_CELL = re.compile(r"^[`\[]?sgl-project/sglang(?:-omni)?(?=`|@|#|\s|$)")
SECTION = re.compile(r"^## ([一二三四])、[^\n]*\n", re.M)
SUBSECTION = re.compile(r"^### (.+)$", re.M)
LIST_ITEM = re.compile(r"^(- |\d+\. )", re.M)


def sections(text, pattern):
    matches = list(pattern.finditer(text))
    return [(match[1], text[match.end():matches[i + 1].start() if i + 1 < len(matches) else len(text)].strip())
            for i, match in enumerate(matches)]


def clean(text):
    return not FORBIDDEN.search(text)


def table_line(cells):
    return "| " + " | ".join(cell.replace("|", r"\|") for cell in cells) + " |"


def table_blocks(text):
    return re.findall(r"(?m)(?:^\|[^\n]*\n?)+", text)


def sum_cells(cells):
    """保留原统计字段格式，同时逐个累加括号中的子计数。"""
    patterns = [re.sub(r"\d+", "{}", cell) for cell in cells]
    numbers = [list(map(int, re.findall(r"\d+", cell))) for cell in cells]
    if len(set(patterns)) != 1 or not numbers[0]:
        raise ValueError(f"无法合计统计字段 {cells}")
    return patterns[0].format(*(sum(values) for values in zip(*numbers)))


def filter_table(table, *, totals=False):
    lines = table.strip().splitlines()
    headers = table_cells(lines[0])
    # 源表的历史追踪池基数涵盖其他仓库，去掉该基数。
    headers = [re.sub(r"昨日 [\d,]+\s*", "昨日", header) for header in headers]
    rows = []
    for line in lines[2:]:
        cells = table_cells(line)
        if not REPO_CELL.match(cells[0]):
            continue
        # 保留同仓 RFC 本身，去掉跨仓对照备注。
        cells = [re.sub(r"，与 vLLM #\d+ 对照。", "。", cell, flags=re.I) for cell in cells]
        if not clean(" ".join(cells)):
            raise ValueError(f"需核查同仓表格中的跨仓描述：{cells[0]}")
        if len(cells) != len(headers):
            raise ValueError(f"表格列数不一致：{cells[0]}")
        rows.append(cells)
    if totals:
        if [row[0].split("@")[0].strip("`") for row in rows] != list(REPOS):
            raise ValueError("统计表缺少两仓行")
        sums = [sum_cells(values) for values in zip(*(row[1:] for row in rows))]
        rows.append(["**合计**", *[f"**{value}**" for value in sums]])
    if not rows:
        return "", []
    return "\n".join([table_line(headers), lines[1], *map(table_line, rows)]), rows


def scoped_list(text):
    """按顶层条目归属筛选，保留入选条目的全部缩进说明。"""
    matches = list(LIST_ITEM.finditer(text))
    items = [text[match.start():matches[i + 1].start() if i + 1 < len(matches) else len(text)].strip()
             for i, match in enumerate(matches)]
    selected = []
    for item in items:
        item = re.sub(r"，且类似问题亦曾在 SM89 vLLM 现身", "", item, flags=re.I)
        if TARGET.search(item) and clean(item):
            selected.append(item)
    return selected


def commit_sections(text):
    parts = sections(text, SUBSECTION)
    first = SUBSECTION.search(text)
    if not first:
        raise ValueError("缺少 Commit 解析小节")
    intro = text[:first.start()].strip()
    selected = [(heading, body) for heading, body in parts if re.match(r"SGLang(?:-Omni)?(?:[（(]|$)", heading)]
    if len(selected) != 2:
        raise ValueError("缺少两仓 Commit 小节")
    # 同仓条目的技术与测试数据保留，移除另一仓的比较来源和性能数字。
    result = [intro]
    for heading, body in selected:
        body = re.sub(r"模仿 vLLM #\d+，", "", body, flags=re.I)
        body = re.sub(r"，对比 `vLLM-Omni [^`]+` `[^`]+`（[^）]+）与 ", "，对比 ", body, flags=re.I)
        result.append(f"### {heading}\n\n{body}")
    return "\n\n".join(result)


def opportunities(text, open_issues):
    output = []
    new_count = 0
    for heading, body in sections(text, SUBSECTION):
        if heading.startswith("新增官方"):
            items = scoped_list(body)
            new_count = len(items)
            content = "\n\n".join(items) or "本窗两仓无新增未认领单卡官方待办。"
            output.append(f"### 新增官方明确待办（{new_count}）\n\n{content}")
        elif "优化假设" in heading:
            items = scoped_list(body)
            # 混合条目的独立验证步骤可按原 PR 来源拆出。
            for line in body.splitlines():
                if not re.match(r"^\d+\. ", line) or clean(line) or not TARGET.search(line):
                    continue
                items.extend(project_hypothesis(line))
            content = "\n\n".join(re.sub(r"^\d+\.", f"{i}.", item) for i, item in enumerate(items, 1))
            output.append(f"### 单卡优化假设（{len(items)}，非官方待办）\n\n" +
                          (content or "本窗无独立归属两仓的优化假设。"))
        elif "昨日候选" in heading:
            for table in table_blocks(body):
                rendered, rows = filter_table(table)
                label = "昨日候选移出" if "移出" in table.splitlines()[0] or "最新状态" in table.splitlines()[0] else "昨日候选保留"
                output.append(f"### {label}（{len(rows)}）\n\n" + (rendered or "本窗无此类条目。"))
        elif "Issue 筛查" in heading or "Issue 全量筛查" in heading:
            tables = table_blocks(body)
            output.append(f"### 本窗新建且仍 OPEN 的 Issue 筛查（{open_issues} 条，入选 {new_count} 条）")
            for table in tables:
                rendered, _ = filter_table(table)
                if rendered:
                    output.append(rendered)
            if not tables:
                examples = screening_examples(body, open_issues)
                if examples:
                    output.append("\n\n".join(examples))
    return "\n\n".join(output), new_count


def project_hypothesis(line):
    """从已知混合假设中抽出有独立证据的同仓验证步骤。"""
    # 匹配独立 PR 引用并保留对应原文片段。无法可靠拆分的混合条目跳过。
    rules = [
        ("56240", r"(今日 `sglang#56240`[^；]+)", "在 Colab T4 (16 GB) / L4 (24 GB) 验证稳定吞吐与长上下文余量。"),
        ("56757", r"(今日 `sglang#56757`[^；]+)", "在 Colab T4 (16 GB) / L4 (24 GB) 验证 FP8/NF4 显存边界。"),
        ("5105", r"(验证 `sglang-omni` MLX DFlash[^。]+)", "Mac mini M6 (16 GB) 本地复测。"),
        ("53989", r"(在 RTX PRO 6000 \(SM120\) 上独立实测[^与]+)", "复测视觉注意力路径延迟。"),
        ("54581", r"(`sglang#54581` 也将[^。]+)", "在 A100 (40 GB) 验证反量化与 KV 量化的可行性。"),
        ("54709", r"(`sglang#54709` 在[^。]+)", "在 L4 (24 GB) 复测暂存显存与并发上限。"),
        ("55712", r"(先核算权重[^。]+。SGLang 侧[^；]+)", ""),
        ("51984", r"(在 A100 40 GB 验证开启[^；]+)", ""),
        ("58179", r"(L4 用拆分视图验证[^。]+。)", ""),
    ]
    selected = []
    for ref, pattern, suffix in rules:
        for match in re.finditer(pattern, line):
            if ref not in line or not clean(match[1]):
                continue
            repo = REPOS[1] if ref == "5105" else REPOS[0]
            links = f"[#{ref}](https://github.com/{repo}/pull/{ref})"
            if ref == "58179" and "54445" in line:
                links += f"、[#54445](https://github.com/{repo}/pull/54445)"
            selected.append(f"1. {match[1].rstrip('。')}。{suffix} {links}")
            break
    return selected


def screening_examples(body, open_issues):
    """保留筛查说明中具备明确同仓来源的独立句段。"""
    result = []
    for line in body.splitlines():
        if not line.lstrip().startswith("- "):
            continue
        label = re.match(r"\s*- \*\*(.+?)\*\*[。】【：：]?", line)
        if not label or not clean(label[1]):
            continue
        fragments = re.split(r"[。；]", line[label.end():])
        selected = []
        for fragment in fragments:
            if not clean(fragment):
                # 列表以明确的他仓名称分隔时，可以保留之前的同仓句段。
                fragment = re.split(r"[，、]\s*(?:vllm|llama\.cpp)", fragment, maxsplit=1, flags=re.I)[0]
            if TARGET.search(fragment) and clean(fragment):
                selected.append(fragment.strip())
        if selected:
            content = "。".join(selected)
            content = re.sub(r"不计入 \d+ 条 Issue", f"不计入 {open_issues} 条 Issue", content)
            result.append(f"- **{label[1]}**。{content}。")
    return result


def roadmap(text, exited):
    output = []
    for heading, body in sections(text, SUBSECTION):
        label = re.sub(r"（[^）]*）$", "", heading)
        label = re.sub(r"昨日 [\d,]+ 项", "昨日", label)
        if "OPEN PR" in heading:
            label = "重点在途 OPEN PR 与退出情况"
        output.append("### " + label)
        # 按表格与独立列表条目读取，重算对账表合计。
        tables = table_blocks(body)
        for table in tables:
            totals = "retained" in table.splitlines()[0]
            rendered, _ = filter_table(table, totals=totals)
            if rendered:
                output.append(rendered)
        bullets = []
        for line in body.splitlines():
            if re.match(r"^\s*- ", line):
                line = re.split(r"；另 `vllm`", line, maxsplit=1, flags=re.I)[0]
                if TARGET.search(line) and clean(line):
                    bullets.append(line.lstrip())
        if bullets:
            output.append("\n".join(bullets))
        if "OPEN PR" in heading and not any("retained" in table for table in tables):
            total, merged, closed = exited
            output.append(f"两仓昨日重点 PR 本窗共退出 {total} 项（{merged} MERGED / {closed} CLOSED）。")
    return "\n\n".join(output)


def import_report(path):
    day = date.fromisoformat(path.stem).isoformat()
    text = path.read_text(encoding="utf-8")
    if day not in text.splitlines()[0]:
        raise ValueError(f"{path}: 标题日期与文件名不一致")
    parts = dict(sections(text, SECTION))
    if set(parts) != set("一二三四"):
        raise ValueError(f"{path}: 缺少巡检章节")
    overview = parts["一"]
    times = re.findall(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", next(line for line in overview.splitlines() if "巡检时间窗" in line))
    if len(times) != 2:
        raise ValueError(f"{path}: 无法解析巡检时间窗")
    cst = timezone(timedelta(hours=8))
    local_times = [datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(cst).strftime("%Y-%m-%d %H:%M:%S") for value in times]
    window = f"{times[0]} 至 {times[1]}（UTC，CST {local_times[0]} 至 {local_times[1]}）"
    rendered, rows = filter_table(table_blocks(overview)[0], totals=True)
    counts = dict(zip(COUNTS, [int(rows[0][1]), int(rows[0][2]), int(rows[1][1]), int(rows[1][2])]))
    total = rows[-1]
    open_issues = int(re.findall(r"\d+", total[4])[-1])
    exited = list(map(int, re.findall(r"\d+", total[6])))
    highlights = []
    road = ""
    for line in overview.splitlines():
        if re.match(r"^\s*(?:- |\d+\. )\*\*SGLang(?:-Omni)?[（(]", line):
            highlights.append(re.sub(r"^\s*\d+\. ", "- ", line))
        if line.startswith("- **路线图"):
            # 全局活动总数紧随核心路线图描述，后续按具体活动条目展示。
            road = re.split(r"跨\s*4\s*仓|本窗(?:共|有)?\s*\*\*\d+ 项\*\* Roadmap|\*\*\d+ 项\*\* Roadmap", line)[0].rstrip()
    if len(highlights) != 2 or not clean(road):
        raise ValueError(f"{path}: 无法提取两仓速览")
    opportunities_text, new_count = opportunities(parts["三"], open_issues)
    new = f"本窗两仓新增 {new_count} 项未认领单卡官方待办。" if new_count else "本窗两仓无新增未认领单卡官方待办。"
    summary_parts = []
    for highlight in highlights:
        first = highlight.split("；", 1)[0].split("。", 1)[0]
        first = re.sub(r"\*\*SGLang(?:-Omni)?[（(][^）)]+[）)]\*\*", lambda m: m[0].split("（")[0].strip("*"), first)
        summary_parts.append(plain(first).lstrip("- ").strip("。") + "。")
    summary = " ".join(summary_parts)
    body = "\n\n".join([
        "## 一、今日巡检速览",
        f"- **巡检时间窗**：{window}。两仓共 {sum(counts[k] for k in ('sglang_commits', 'omni_commits'))} 条新合并 Commit，精选 {sum(counts[k] for k in ('sglang_featured', 'omni_featured'))} 项。",
        road, "\n".join(highlights), "- " + new, rendered,
        "## 二、新合并入主干的高价值 Commit 解析", commit_sections(parts["二"]),
        "## 三、单卡可接手参与机会筛查", opportunities_text,
        "## 四、核心路线图与重点在途 PR 跟踪", roadmap(parts["四"], exited),
    ])
    metadata = {"date": day, "title": f"SGLang & SGLang-Omni 日报 · {day}", "summary": summary, "window": window,
                **counts, "tags": "SGLang, SGLang-Omni, 单卡优化, 主干更新, 路线图"}
    result = "---\n" + "\n".join(f"{key}: {value}" for key, value in metadata.items()) + "\n---\n\n" + body.strip() + "\n"
    if not clean(result):
        raise ValueError(f"{path}: 导入结果仍包含范围外内容")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sources", nargs="+", type=Path)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "sglang-daily/issues")
    args = parser.parse_args()
    paths = sorted({path for source in args.sources for path in
                    (source.glob("????-??-??.md") if source.is_dir() else [source])})
    if not paths:
        parser.error("未找到巡检报告")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for path in paths:
        content = import_report(path)
        target = args.out_dir / path.name
        target.write_text(content, encoding="utf-8")
        print(f"写入 {target}")


if __name__ == "__main__":
    main()
