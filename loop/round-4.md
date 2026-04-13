# Round 4: Idea 多样性 + Critic Derivation Gate + Expert Panel 深度

**Commit:** `d0c332f`
**改动文件:** `SKILL.md`, `subagent.yaml`
**产出版本:** v5 (loop-test-r4) → Grade B，3 个 METHOD idea

## 改了什么

1. **SKILL.md Phase 2.5** — questioner 要求至少 2 个 method sketches 来自不同角度（signal-based vs architecture-based），目标 6-10 total sketches
2. **SKILL.md Phase 3** — critic PASS 前必须验证 expected_improvement 有 derivation chain + 具体 first step
3. **subagent.yaml** — expert-panel-agent 加 Minimum Review Depth：每个 expert 每个 idea 至少 150 字分析

## 为什么改

v4 只有 4 个初始 idea 到 crystallizer，太少。expert panel 只写 3-4 行 one-liner。critic 给 PASS 但 derivation 仍然缺。

## 效果

- **8 个 method sketches**（diversity 达标）
- Expert panel **593 行 for 3 ideas**（~198 lines/idea），从 ~60 lines/idea 飞跃
- RAC idea Expert D 给 NOVEL 8/10——pipeline 至今最强 idea
- Crystallizer 5/8 killed（62.5%），独立 killed-ideas.md 含 lessons learned
- **问题**：AKVE/DPCE REVISE 后 revision 未 re-submit panel；readiness 标签误导（AKVE 标 🟢 但 panel 给 REVISE）
