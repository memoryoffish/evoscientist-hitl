# Phase 2 Round 3: Wider Funnel + METHOD-Orientation + Borderline Rehabilitation + Figure Analysis

**改动文件:** `SKILL.md`, `subagent.yaml`, `paper_reader.py`, `prompts.py`
**产出版本:** v12 (待运行) → Grade 待评

## v11 Output Judge 结果

v11c (PEFT/LoRA) — `loop-p2-r2c/artifacts/peft-survey-20260413-1700/`

| 维度 | 结果 |
|------|------|
| Grade | B+ |
| METHOD ideas | 2 (CKA-DoRA, DoRA-QD) — both T2, expert-panel approved |
| Kill rate | 83% (12 → 2) — 超标, 需 < 70% |
| zh/ | summary.zh.md 存在 ✅ |
| Critic iterations | 3 轮 |
| Expert panel | 通过 + revised |

**退出条件:** (a) ✅ B+ + 2 METHOD (b) ❌ 83% kill rate (c) ✅ zh/ non-empty

## 改了什么

1. **SKILL.md Phase 2.5（更新）** — Wider funnel 15-20 sketches (was 10-15)
   - v11: 12 sketches → 2 METHOD (83% kill); 需要更多初始量
   - 加了 METHOD-orientation requirement: 至少 80% question chains 必须包含方法提案

2. **subagent.yaml crystallizer Step 3.75（新增）** — Borderline Rehabilitation
   - WEAK_SIGNAL 和 SPECULATIVE_CLAIM 的 idea 在杀之前尝试一次 rescue
   - 目标：每轮多救回 1-2 个 borderline idea

3. **paper_reader.py（更新）** — Figure analysis prompt 加了 "Research gap / Inspiration"
   - 原来只问 type/data/trends/surprise/research question
   - 现在加了启发性意义分析

4. **SKILL.md Phase 2 Step 4（更新）** — analysis_focus 标注为 MANDATORY
   - v11 的 index.md 只有元数据没有分析 — 因为 agent 没传 analysis_focus

5. **prompts.py（更新）** — artifacts 目录加时间戳 `{topic}-survey-{YYYYMMDD-HHMM}/`
   - 同主题重跑不再覆盖旧产出

## 为什么改

v11 (PEFT/LoRA) 退出条件 (b) 未达标：
- 23 question chains → 只有 12 算 method sketch → 12 → 4 (crystallizer) → 2 (critic+panel)
- 67% crystallizer kill × 50% critic kill = 83% total kill rate
- 需要更宽漏斗 + 更高 METHOD 占比 + borderline 修复机制

## 预期效果

- 15-20 method sketches (而非 12)
- 80% METHOD-oriented (而非 ~52%)
- Borderline rehabilitation 每轮救回 1-2 个
- 目标 total kill rate: ~65-70% (4-6 survivors from 15-20)
