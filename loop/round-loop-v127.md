# Loop V127: `runs check --all` — "Reflected?" column

**日期:** 2026-04-18
**触发:** V117 实现了 `runs reflect`，V119 让 prep-note 读取 ideation-memory.md。但研究者不容易知道哪些已完成的 run 还没有 reflect。`runs check --all` 是最常用的诊断命令，是添加这个信息的最佳位置。

---

## 改动

### `EvoScientist/cli/commands.py` — `runs check --all` 输出

**新增第 4 列 "Reflected?"：**

```
Pipeline Completeness — 5 runs
┌─────────────────┬───────┬──────────────────────────┬───────────┐
│ Run             │ Pass  │ Missing mandatory items   │ Reflected?│
├─────────────────┼───────┼──────────────────────────┼───────────┤
│ kv-cache-v1     │ 15/16 │ ✓ all mandatory passed   │ ✓         │
│ kv-routing-v1   │ 14/16 │ expert-panel-review-rev  │ –         │
│ kv-merge-v1     │ 10/16 │ summary.md, report.md    │ ·         │
└─────────────────┴───────┴──────────────────────────┴───────────┘
Tip: 2 completed run(s) not yet reflected — run: evoscientist runs reflect kv-routing-v1
```

**图例：**
- `✓` (green) — run 名在 `memory/ideation-memory.md` 的某个 `## YYYY-MM-DD — <name>` 条目中
- `–` (yellow) — summary.md 存在（已完成）但未 reflect  
- `·` (dim) — 尚未完成，不适用

**若有未 reflect 的完成 run：**
在表格下方追加 Tip 提示，显示第一个未处理 run 的 reflect 命令。

**实现细节：**
- 读取 `MEMORY_DIR/ideation-memory.md`（V117 写入位置）
- regex 扫描 `## YYYY-MM-DD — <run-name>` 标题行
- 每个 run 目录与这个 set 对比
- `is_complete` = summary.md 存在

---

## 意义

让 `runs reflect` 的使用时机变得显而易见：

```
runs check --all  → 一眼看到哪些 run 还没被 reflect
  → Tip: run `evoscientist runs reflect kv-routing-v1`
    → runs reflect 写入 ideation-memory.md
      → runs prep-note (next run) 读取 lessons ← V119
```
