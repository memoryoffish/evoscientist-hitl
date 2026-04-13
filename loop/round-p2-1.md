# Phase 2 Round 1: Prior Art Sweep + Source Check Gate + Translator Fix

**Commit:** 待提交
**改动文件:** `SKILL.md`, `subagent.yaml`
**产出版本:** v10 (待运行) → Grade 待评

## 改了什么

1. **SKILL.md Phase 2.25 Step 0（新增）** — Prior Art Sweep
   - Gap map 构建前强制执行一轮全面补充文献搜索
   - 每个轴至少 3 个不同查询，搜最近 12 个月论文
   - 记录搜索查询和结果数到 landscape.md
   - 如果找到 ≥3 篇遗漏论文，先更新 landscape 再建 gap map

2. **subagent.yaml crystallizer Step 3.5（新增）** — Source Check Gate
   - 每个量化声明必须追溯到具体论文 table/figure
   - 无来源的数字标记为 ⚠️ UNGROUNDED
   - ≥2 个 UNGROUNDED 数字 → KILL as FABRICATED_NUMBERS

3. **SKILL.md Orchestrator Tips（更新）** — Phase 5 调用指令
   - 明确告诉 orchestrator 在 Phase 4 后必须调用 translator-agent
   - "DO NOT SKIP THIS STEP — the user reads Chinese, not English"

## 为什么改

v9 (speculative decoding) 暴露 3 个问题：
1. Gap map 初始版本漏了 5 篇 2025 论文 → questioner 瞄准假空白 → 前 2 轮浪费
2. MathSpec 的 fabricated numbers (35% NUMERIC, 85% acceptance) 过了 2 轮才被 catch
3. zh/ 翻译目录为空 → orchestrator 没有被告知要调用 translator

## 预期效果

- Gap map 初始准确性大幅提升（Prior Art Sweep 补漏）
- Fabricated numbers 在 crystallizer 阶段就被拦截
- 翻译产出到 zh/ 目录
- Kill rate 回到合理区间（50-60% 而非 93%）
