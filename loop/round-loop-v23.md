# Loop V23: `evoscientist runs check` — Pipeline Completeness Checker

**日期:** 2026-04-18
**触发:** V22 完成后，没有工具能快速判断一个 run 跑了哪些 Phase、哪些跳过了

---

## 问题

一个 run 可能在任意 Phase 失败或被跳过。目前只能手动 `ls` artifacts 目录来判断。
用户回来看结果时，不清楚：
- Phase 4.5 是否产出了 summary-plain.md？
- expert panel re-review 是否运行了？
- 翻译器是否产出了中文版本？

---

## 实现

新增 `evoscientist runs check <run>` 命令。

### 功能

```bash
evoscientist runs check loop-p2-r3
```

### 输出示例

```
Pipeline Check: loop-p2-r3  (efficient-attention-long-context-survey...)

  ✓  Phase 1  — Landscape         landscape.md
  ✓  Phase 1.5 — Trend Scout      landscape.md (trend appended)
  ✓  Phase 2  — Deep Analysis     deep-analysis.md
  ✓  Phase 2.25— Gap Map          gap-map.md
  ✓  Phase 2.5 — Sketches         questions.md
  ✓  Phase 3  — Crystallized      crystallized-methods.md
  ✓  Phase 3  — Critic ≥1         critic-reviews/critic-N.md
  ✓  Phase 3  — Iterations        iterations/iteration-N.md
  ✓  Phase 3  — Killed ideas      killed-ideas.md
  ✓  Phase 3.5 — Expert Panel     expert-panel-review.md
  ✗  Phase 3.5 — Re-Review ⚠      expert-panel-review-revised.md (mandatory)
  ✓  Phase 4  — Summary           summary.md
  ✓  Phase 4  — Report            report.md
  ✗  Phase 4.5 — Plain summary    summary-plain.md ⭐ (mandatory)
  ✓  Phase 5  — ZH summary        zh/summary.zh.md
  –  Phase 5  — ZH plain          zh/summary-plain.zh.md

2 mandatory check(s) failed (13/16 total passed).
```

### 设计细节

- 16 个检查点，覆盖 Phase 1 到 Phase 5（+Phase 6 归档）
- **Mandatory** 标记：核心产出不存在 → 红色 ✗
- **Optional** 标记：黄色 `–`（Phase 1.5 Trend Scout、Gap Map、ZH 等）
- **Re-Review 智能判断**：只在 expert-panel-review.md 里有 REVISE verdict 时才变为 mandatory
- 自动找最近修改的 topic 目录（不需要用户知道具体路径）

---

## 验证结果

```bash
runs check loop-p2-r3:
  失败: Re-Review (有 REVISE 但无 revised 文件) + summary-plain.md (Phase 4.5 未实现)
  → 2 mandatory fails ✓

runs check kv-routing-v1:
  失败: Re-Review only (summary-plain.md 存在)
  → 1 mandatory fail ✓
```

kv-routing-v1 是 v7 之后的 run，已有 summary-plain.md，说明 Phase 4.5 在该时间点已经生效。
loop-p2-r3 是 2026-04-13 的较早 run，Phase 4.5 尚未加入，结果正确。

---

## 下一轮方向 (V24)

候选：
- `evoscientist runs check --all` — 批量检查所有 run，显示合规率矩阵
- 在 `evoscientist status` 里集成 check 结果（显示 pass/fail 汇总）
- 或者：终止 loop，写 V24 总结报告
