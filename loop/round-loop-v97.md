# Loop V97: prompts.py — 将 V89/V95 同步到主编排 Prompt

**日期:** 2026-04-18
**触发:** V89 (Prior Art Vicinity check) 和 V95 (Phase 3 pre-triage GATE) 只添加到了 SKILL.md，
但 prompts.py 是 orchestrator 在读 SKILL.md 之前就看到的主 prompt。如果主 prompt 不提这些规则，
agent 在高层规划时可能忽略它们。

---

## 改动

### `EvoScientist/prompts.py` — Phase 2.5 和 Phase 3 描述新增关键提醒

**Phase 2.5 新增（3行）：**
```
**⚠️ Prior Art Vicinity check (MANDATORY):** For each Q3 method sketch, run 2 arXiv
searches before finalizing. If a paper fully implements the proposed method: DROP the
sketch immediately. Target: ≥30% of sketches killed here (pre-Phase-3 kill rate).
Log drops to killed-ideas.md `## Prior Art Vicinity Drops` section.
```

**Phase 3 新增（2行，在 Phase 3 正文之前）：**
```
**⛔ PHASE 3 GATE (before iteration 1):** Count Phase 2.5 ideas minus Prior Art drops.
If > 8 remaining: rank by (mechanism_specificity × insight × feasibility), keep top 8,
log cuts to killed-ideas.md `## Pre-Triage Kills` section. Then begin iteration 1.
```

---

## 背景

双层强制机制：
- **prompts.py**（第一层）：orchestrator 的主 prompt，在读 SKILL.md 之前执行
- **SKILL.md**（第二层）：详细的工作流说明，包含 GATE 框和具体步骤

V89 和 V95 只更新了第二层，V97 补全第一层，确保这两个关键规则在编排早期就被看到。

完整的双重提醒链：
- prompts.py Phase 2.5 → SKILL.md Phase 2.5 Step 4 (Prior Art Vicinity)
- prompts.py Phase 3 GATE → SKILL.md Phase 3 GATE 框 + Method Count Cap 段落
