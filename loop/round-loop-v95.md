# Loop V95: Phase 3 Entry GATE — Pre-Triage Enforcement

**日期:** 2026-04-18
**触发:** V58 的 pre-triage 规则（>8 ideas → 切到 8）是文字说明，缺少像 V65 Phase 4 gate 那样的视觉强制。历史 runs 的 funnel 显示 30 sketches 直接进入 Phase 3，说明 pre-triage 没有被强制执行。

---

## 改动

### `EvoScientist/skills/deep-survey/SKILL.md` — Phase 3 顶部新增 GATE 框

在 Phase 3 标题（"## Phase 3: Critic Loop..."）之后，加入 ASCII GATE 框，样式与 V65 的 Phase 4 GATE 保持一致：

```
╔══════════════════════════════════════════════════════════════════════╗
║  ⛔ PHASE 3 GATE — PRE-TRIAGE BEFORE FIRST CRITIC ITERATION        ║
║                                                                      ║
║  STEP 1: Count all method sketches from Phase 2.5 questions.md     ║
║  STEP 2: Subtract any Prior Art Vicinity drops (DROPPED sketches)  ║
║  STEP 3:                                                             ║
║    IF remaining ideas > 8:                                          ║
║      → Rank ALL by: mechanism_specificity × insight × feasibility  ║
║      → Keep top 8 only (or fewer if some are clearly weak)        ║
║      → Kill the rest: log to killed-ideas.md ## Pre-Triage Kills  ║
║      → ONLY THEN begin iteration 1                                  ║
║    IF ideas ≤ 8: proceed to iteration 1 directly                   ║
║                                                                      ║
║  Skipping pre-triage = method flooding = diluted expert panel       ║
║  (detectable via runs funnel and runs stats)                        ║
╚══════════════════════════════════════════════════════════════════════╝
```

---

## 背景

V58 已经在 Phase 3 Method Count Cap 中添加了 pre-triage 规则，但这是文字规则埋在
Method Count Cap 段落里，很容易被 orchestrator 跳过。

对比 V65 的 Phase 4 gate：Phase 4 gate 用 ASCII box 放在 Phase 4 章节顶部，
强制 orchestrator 在读到 Phase 4 内容之前先检查 REVISE 状态。这个设计非常有效。

V95 对 Phase 3 做同样的处理：把 pre-triage 从"规则文本"升级为"入口 GATE"。

与 V93 协同：pre-triage 现在不仅有 GATE 框强制执行，还有 killed-ideas.md 记录
（V93 增加的 `## Pre-Triage Kills` section）和 `runs funnel` 监控（V91/V93 升级）。

完整执行链：
```
Phase 3 GATE box → agent counts ideas → pre-triage cut to ≤8
                                           ↓
                                     killed-ideas.md ## Pre-Triage Kills
                                           ↓
                                     runs funnel 显示正确的 Phase 3 entry 数量
```
