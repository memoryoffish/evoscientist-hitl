# Loop V89: Phase 2.5 Prior Art Vicinity Check (MANDATORY)

**日期:** 2026-04-18
**触发:** Expert D 反复以"prior art"理由 REJECT/REVISE 方法，但先验筛查发生在 Phase 3 末期才被发现，浪费大量 critic 迭代

---

## 改动

### `EvoScientist/skills/deep-survey/SKILL.md` — Phase 2.5 新增 Step 4

在 Phase 2.5 Questioning 的 step 列表中，插入新的强制步骤：

**Step 4: Prior Art Vicinity check (NEW — MANDATORY)**

- 每个 Q3 方法 sketch 在定稿前，必须执行 2 次 arXiv 搜索：
  1. 精确机制查询：`"[core mechanism name]" arXiv 2024 2025`
  2. 组合查询：`"[technique A] + [technique B]" arXiv [topic domain]`
- 搜索结果以 `Prior Art Vicinity:` 字段内联记录在 questions.md
- **若搜到完整实现该方法的论文 → 立刻 DROP 该 sketch**
- 若最近先验只有部分重叠 → 保留 sketch，记录 `Novelty Delta:` 说明差异

### 更新示例输出

Phase 2.5 示例 Q3 方法 sketch 新增字段：
```
**Prior Art Vicinity** (arXiv pre-check):
- Search 1: "per-head KV routing" arXiv 2024 → 3 results, closest: KIVI (2-bit uniform per group)
- Search 2: "MSE-guided attention head pruning" arXiv KV cache → 1 result, closest: SnapKV (positional patterns only)
- **Novelty Delta**: KIVI and similar work use uniform precision per group; no prior work uses MSE sensitivity as a per-head routing signal. PROCEED.
```

### 退出条件更新

Phase 2.5 完成条件新增：
- ✅ Prior Art Vicinity check did NOT find a full duplicate

### 步骤重新编号

插入新 Step 4 后，原有步骤编号顺移：
- 原 Step 4 (Save questions) → Step 7
- 原 Step 5 (These questions become SEED) → Step 8

---

## 背景

**为什么在 Phase 2.5 而非 Phase 3 做？**

Phase 3 Critic 是整个 pipeline 的最慢阶段（平均 23 分钟，最高 54 分钟）。
Expert D (Prior Art Assassin) 的 REJECT 通常发生在 Phase 3 末期的 expert panel 环节，
此时已经投入了多轮 critic 迭代的时间。

Prior Art Vicinity check 在 Phase 2.5 对每个方法 sketch 做 2 次轻量级搜索，
可以在进入昂贵的 Phase 3 循环之前消灭显而易见的重复。

**预期效果：**
- Phase 3 进入的 ideas 数量减少（质量提高）
- Expert D REJECT 率下降
- Crystallizer kill rate 中 "prior art" 类型的 kill 减少
- 整体 runs 用时缩短

**目标：** ≥ 30% 的初始 sketches 在 Phase 2.5 被 kill（进入 Phase 3 前的 kill rate）
