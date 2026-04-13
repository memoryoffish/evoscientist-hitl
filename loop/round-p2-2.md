# Phase 2 Round 2: Translator Pseudocode + Published Paper Filter + Wider Funnel

**改动文件:** `SKILL.md`, `subagent.yaml`
**产出版本:** v11 (待运行) → Grade 待评

## 改了什么

1. **SKILL.md Orchestrator Pseudocode（新增）** — Phase 5 翻译伪代码
   - 在 critic loop 伪代码块后新增 Phase 5 伪代码
   - 显式 delegate_to(translator-agent) + assert zh/ 非空
   - v9 和 v10 zh/ 为空的根因是 orchestrator 伪代码里没有 Phase 5

2. **subagent.yaml crystallizer Step 3.25（新增）** — Published Paper Filter
   - 已发表论文不能算原创 idea，必须标记为 REFERENCE_IMPLEMENTATION
   - v10 把 HAX（ICML 2025 论文）算作 "Idea 1"——这是文献综述不是 idea 生成

3. **SKILL.md Phase 2.5（更新）** — Wider funnel: 10-15 sketches (was 6-10)
   - v9: 10 sketches → 1 METHOD; v10: 8 sketches → 1 genuine METHOD
   - 漏斗不够宽，提高初始数量到 10-15

## 为什么改

v10 (SSM/Mamba hybrid) 三个退出条件全 FAIL：
1. Grade B- (需 >= B), 1 genuine METHOD (需 >= 2) — HAX 是已发表论文不算
2. Kill rate 75% (需 < 70%)
3. zh/ 还是空的 — orchestrator 伪代码里根本没写 Phase 5

## 预期效果

- zh/ 翻译终于产出（退出条件 c 解决）
- 已发表论文不再被算作原创 idea
- 更宽的漏斗 → 更多 METHOD 存活 → 退出条件 a 更容易达标
