# Loop V11: `evoscientist runs report` — Cross-Run Research Summary

**日期:** 2026-04-18
**触发:** V10 之后 — 用户无法从多个 run 快速对比研究结果

---

## 问题背景

每个 run 会生成自己的 `artifacts/*/summary-plain.*.md`，但用户要了解整个研究项目的进展（跨多个 run 的汇总），需要手动打开每个目录。

一个命令生成统一的 `RESULTS.md` 能极大提升研究效率。

---

## 实现方案

### 新命令: `evoscientist runs report`

```bash
evoscientist runs report                          # 默认: RESULTS.md, 只含 completed 和 unknown 状态
evoscientist runs report --all --output ALL.md    # 包含所有 run（含 running/failed/crashed）
```

### 算法

1. 遍历 `RUNS_DIR` 下所有子目录
2. 读取 `.run-status.json`（若无则视为 unknown）
3. 按 `--completed-only` 过滤（默认 True，只含 completed/unknown）
4. 在 `artifacts/` 下按优先级查找 summary 文件：
   - `**/summary-plain.*.md`（最详细、面向读者的摘要）
   - `**/summary.md`（标准摘要）
   - `**/summary-plain.md`（通用名称）
5. 每个 run 输出一个 H2 section，包含 status/时间戳 + summary 全文
6. 写入 `{WORKSPACE_ROOT}/RESULTS.md`（或 `--output` 指定路径）

### 输出格式

```markdown
# EvoScientist Research Report

**Generated:** 2026-04-18 12:00:00  
**Runs included:** 5  
**Workspace:** /path/to/runs

---

## kv-routing-v1

**Status:** completed  |  **started 2026-04-17 10:00 → ended 2026-04-17 14:22**

[summary-plain.zh.md 全文]

---

## kv-routing-v2

...
```

---

## 效果

```bash
$ evoscientist runs report
Report written: /path/to/RESULTS.md  (18 runs, 0 skipped)
```

生成的 `RESULTS.md` 包含所有完成 run 的研究摘要，用户可以：
- 直接在编辑器中对比不同 topic/run 的发现
- 将其提交到 git 作为研究历史记录
- 发送给合作者概览整体进展

---

## 下一轮方向 (V12)

考虑以下方向：
- `evoscientist runs open <name>` — 在 Finder/Explorer 中打开 run 目录
- 改进 Phase 推断 — 当前基于文件名 string match，可改为从 `.run-status.json` 写入实际 Phase 值
- `evoscientist runs diff <run1> <run2>` — 对比两个 run 的 summary
