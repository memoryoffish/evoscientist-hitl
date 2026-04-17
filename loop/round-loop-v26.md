# Loop V26: Pipeline Check Summary in `evoscientist status`

**日期:** 2026-04-18
**触发:** RETROSPECTIVE.md 剩余 gap — `runs check` 结果未集成进 `status` 命令

---

## 问题

`evoscientist status` 显示 run 状态、阶段、日志尾，但看不出 pipeline 是否完整。
用户回来看 run 结果时，需要再跑一次 `runs check <run>` 才能知道哪些产出缺失。

---

## 实现

在 `status` 命令的 Artifacts 行之后，增加 **Pipeline 摘要行**：

```
  Pipeline:  9/10 mandatory  ⚠ 1 fail(s): expert-panel-review-revised.md
  Pipeline:  9/9 mandatory   ✓ all passed
```

### 检查范围（10 项 mandatory）

| 检查项 | 始终 mandatory |
|--------|----------------|
| landscape.md | ✓ |
| deep-analysis.md | ✓ |
| questions.md | ✓ |
| crystallized-methods.md | ✓ |
| critic-reviews/ | ✓ |
| expert-panel-review.md | ✓ |
| expert-panel-review-revised.md | 仅当 expert panel 有 REVISE verdict |
| summary.md | ✓ |
| report.md | ✓ |
| summary-plain.md | ✓ |

Optional 检查项（trend scout, gap-map, iterations, killed-ideas, zh）不在 status 里显示，避免噪音。

### 颜色逻辑

- 0 fails → `[green]✓ all passed[/green]`
- 1-2 fails → `[yellow]N fail(s): ...[/yellow]`
- 3+ fails → `[red]N fail(s): ...[/red]`

---

## 验证

```
$ evoscientist status
kv-routing-v1  UNKNOWN
  Artifacts: 17 files  (325.6KB)
  Pipeline:  9/10 mandatory  1 fail(s): expert-panel-review-revised.md

$ evoscientist status val-kvcache-v3
val-kvcache-v3  UNKNOWN
  Artifacts: 20 files  (480.6KB)
  Pipeline:  8/9 mandatory  1 fail(s): summary-plain.md
```

两个 run 的结果与 V24 的 `runs check --all` 矩阵一致。

---

## 下一轮方向 (V27)

候选：
- `runs check --all` 矩阵可读性优化（窄终端列截断问题）
- 想法去重：跨 run 检测相同 idea（需要 embedding 或关键词）
- Phase 时间线：`.run-status.json` 里加 per-phase 时间戳
- 启动 EvoScientist 后自动展示 `status` 快照（welcome screen）
