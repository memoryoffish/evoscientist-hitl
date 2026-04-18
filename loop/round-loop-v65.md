# Loop V65: Phase 4 Gate — Re-Review Compliance Enforcement

**日期:** 2026-04-18
**触发:** 5/5 历史 run 在有 REVISE verdict 时跳过了 Phase 3.5 re-review 步骤

---

## 问题根因

Phase 3.5 的 re-review box（ASCII 警告框）在 SKILL.md 中是 Phase 3.5 的末尾。当 agent 从 Phase 3.5 过渡到 Phase 4 时，它已经过了那个检查点，不再回头看。

**关键洞察：** 执行失败发生在 Phase 4 *入口*，而不是 Phase 3.5 *出口*。需要在 Phase 4 入口处设门。

## 改动

### SKILL.md: Phase 4 入口添加 GATE 检查框

在 `## Phase 4` 节标题后，添加了强制检查框：

```
╔══════════════════════════════════════════════════════════════════════╗
║  ⛔ PHASE 4 GATE — VERIFY BEFORE READING FURTHER                    ║
║                                                                      ║
║  STEP 1: Open expert-panel-review.md                                ║
║  STEP 2: Count any idea with panel verdict = REVISE                 ║
║  STEP 3:                                                             ║
║    IF REVISE count > 0 AND expert-panel-review-revised.md MISSING:  ║
║      → DO NOT CONTINUE TO PHASE 4                                   ║
║      → call report_phase("Phase 3.5-rerev")                        ║
║      → rewrite REVISE ideas, re-run all 4 experts                   ║
║      → save result to expert-panel-review-revised.md               ║
║      → THEN return to this Phase 4 section                          ║
╚══════════════════════════════════════════════════════════════════════╝
```

### prompts.py: Phase 4 gate 简短提示

在 Phase 3.5 描述后追加：
```
**⛔ PHASE 4 GATE:** At Phase 4 entry, check expert-panel-review.md for REVISE verdicts.
IF any REVISE verdict AND expert-panel-review-revised.md is missing → stop, do Phase 3.5 re-review first.
```

## 设计思路

| 原有机制 | 问题 | V65 改动 |
|----------|------|---------|
| Phase 3.5 末尾 ASCII 警告框 | 跨 Phase 后不再可见 | Phase 4 **入口** GATE（agent 必须经过） |
| "RE-REVIEW MANDATORY" 文字 | 提醒但无结构性约束 | 明确的 IF/THEN 条件 + report_phase 动作 |

Phase 4 gate 的位置选择是关键：agent 无论如何都会读到 "Phase 4: Final Synthesis" 标题，
在标题正下方的检查框是最后一道防线。
