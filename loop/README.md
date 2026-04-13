# Deep-Survey Pipeline 改进记录

8 轮迭代，14 个结构性改进，Pipeline 从"产出 0 个 METHOD"提升到"B+ 级别产出"。

## 迭代总览

| 轮次 | 核心改动 | 产出 Grade | METHOD 数 | 改动文件 |
|------|---------|-----------|----------|---------|
| [R0](round-0.md) | 初始 pipeline（crystallizer + checklist gate） | - | 0 | subagent.yaml, SKILL.md |
| [R1](round-1.md) | Crystallizer 接通 + Exploitation Thinking | B- | 3 | SKILL.md, prompts.py, subagent.yaml |
| [R2](round-2.md) | Quantify lens + derivation_basis + reframe 重审 | B | 4 | prompts.py, subagent.yaml, SKILL.md |
| [R3](round-3.md) | Quantify enforcement + critic gate 对齐 | B- | 2 | SKILL.md, subagent.yaml |
| [R4](round-4.md) | Idea 多样性 + panel 深度 150 字要求 | B | 3 | SKILL.md, subagent.yaml |
| [R5](round-5.md) | Post-panel re-review + readiness 自动化 | C- | 0 (题目饱和) | SKILL.md |
| [R6](round-6.md) | Topic pivot（无代码改动） | **B+** | **1** | 无 |
| [R7](round-7.md) | 拓宽漏斗 + 早期 kill + killed-ideas.md | D+ | 0 (同题二遍) | SKILL.md |

## 关键里程碑

- **R1:** 从 0→3 个 METHOD idea（crystallizer 接通是转折点）
- **R2:** derivation_basis 让预期数字有推导（LHEV 从 PyramidInfer 数据反推）
- **R4:** expert panel 从 60 行/idea 跃升到 198 行/idea
- **R6:** CRAQ T1 PASS——pipeline 最强产出，expert panel approved after re-review
- **R7:** STOP——Lite Mode 能力上限，瓶颈转移到题目新鲜度

## 最终 Pipeline 架构

```
Phase 1-2: 文献搜索 + 深读
    ↓
Phase 2.5: 提问（≥3 paradigm, 6-10 method sketches）
    ↓
Phase 3: Critic Loop
    crystallizer（kill characterization, ≥30% kill rate）
    → critic（derivation gate, early kill INCREMENTAL at iter-3）
    → research deeper / PIVOT
    → 送 score≥5.0 的 METHOD idea 到 panel（至少 top 3）
    ↓
Phase 3.5: Expert Panel（4 experts, 150字+, re-review MANDATORY）
    ↓
Phase 4: Summary + killed-ideas.md + report
```
