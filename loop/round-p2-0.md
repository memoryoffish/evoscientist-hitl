# Phase 2 Round 0: Gap Map + Questioner Gap Targeting

**改动文件:** `SKILL.md`
**产出版本:** v9 (待运行) → Grade 待评

## 改了什么

1. **SKILL.md Phase 2.25（新增）** — Gap Map 阶段
   - 深读后、提问前，从 landscape.md 提取方法维度
   - 构建 2-3 组正交轴，填充覆盖矩阵（✅ covered / 🟡 partial / ❌ gap / ⚠️ infeasible）
   - 识别高价值空白（adjacent to ✅，有应用需求）
   - 保存 gap-map.md，传递给 Phase 2.5

2. **SKILL.md Phase 2.5（更新）** — Questioner 接收 gap map
   - 新 Step 2：加载 gap-map.md，❌ 和 🟡 是优先目标，✅ 是 no-fly zone
   - Gap targeting requirement：每个 method sketch 标注对应 gap cell
   - Filter 增加条件：必须对准 ❌ 或 🟡（不是 ✅）

3. **SKILL.md Architecture diagram（更新）** — 加入 Phase 2.25 gap-map 和 Phase 5 translator

## 为什么改

Phase 1 的核心瓶颈："先提再查"模式导致 70-80% kill rate。questioner 不知道哪些方向已被覆盖，盲目提出大量与已发表工作重叠的 method sketch，浪费 crystallizer 和 critic 的 token。

Gap Map 让 questioner 在提 idea 之前就看到 prior art 全貌，精准对准空白区域。

## 预期效果

- Kill rate 从 70-80% 降到 40-50%
- Method sketches 质量提升（每个有明确 gap 对应关系）
- Pipeline 从"大量提→大量杀"变为"精准提→精细打磨"

## 实际效果 (v9 — speculative decoding)

- **Grade: B-** | 1 METHOD (BWDT) | 4/4 Expert PASS (after REVISE)
- **Gap map 结构好**：3 轴覆盖矩阵，48% 空白，7 个排好优先级的 gap
- **Gap targeting 生效**：questions.md 100% 引用 gap cells
- **但初始文献搜索漏了 5 篇论文** → 前 2 轮瞄准假空白 → kill rate 93%（反而更高）
- **zh/ 翻译未运行** → translator 未被触发
- **结论：方向对但执行有缺陷，需要 Round 1 修复**
