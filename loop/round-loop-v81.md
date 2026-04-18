# Loop V81: `runs stats` 新增 Crystallizer Kill Rate

**日期:** 2026-04-18
**触发:** Phase 3 crystallizer 的目标是 ≥30% kill rate，但没有任何命令显示实际 kill rate

---

## 改动

### `runs stats <run>` 单 run 详情 — 新增 kill rate 行

在 Critic rounds 之后，显示 crystallizer kill rate：

```
  Critic rounds: 3  (critic-1.md, critic-2.md, critic-3.md)
  Crystallizer kill rate: 40%  (4 killed / 10 total — target ≥30%)
```

- 绿色 ≥30%（达标），黄色 <30%（未达标）
- 从 `crystallized-methods.md` 中统计 ✅/🔄 (survived) 和 ❌ (killed) 标记

### 实现

解析 `crystallized-methods.md` 中的第三级标题标记：
- `### ✅ METHOD N: ...` → survived
- `### 🔄 METHOD N: ...` → survived (REVISE = still alive)
- `### ❌ METHOD N: ...` → killed

Kill rate = ❌ count / (✅ + 🔄 + ❌) × 100%

### 背景

EXPERIMENT_WORKFLOW prompt 中明确规定 crystallizer 应当 kill ≥30% 的想法：
> `method-crystallizer-agent FIRST — forces question chains into concrete METHODs. Kills pure characterization and replication. Searches arXiv/S2 for the PROPOSED METHOD. Expect ≥30% kill rate.`

但之前没有任何命令能验证这个目标是否被达到。现在 `runs stats <run>` 直接显示 kill rate 并与 30% 目标对比。
