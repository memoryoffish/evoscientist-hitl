# Loop V58: Phase 3 Critic Loop 性能优化

**日期:** 2026-04-18
**触发:** 用户反馈 Phase 3 Critic 是最大瓶颈（平均 23 分钟，最高 54 分钟）

---

## 根本原因分析

从 `runs timeline --all` 数据：Phase 3 Critic 平均 23 分钟，最高 54 分钟。

主要原因：
1. **没有快速退出路径** — 即使 iteration 1 评分 ≥ 8.0，也没有明确的 skip 规则
2. **dig_deeper 无上限** — Critic 可以要求 5-8 项修改，导致 research-agent 每次写 3000+ 字
3. **没有收敛检测** — 评分没有改善也继续迭代
4. **Phase 3 入口没有预筛选** — 12+ 个 idea 全部进入 iteration 1

---

## 改动

### SKILL.md（Phase 3 Loop Protocol 新增 4 条规则）

**⚡ Fast-PASS shortcut（预计减少约 40% Phase 3 时间）**
- Iteration 1 评分 ≥ 8.0 + checklist gate 满足 + ≥ 2 METHOD 存活 → 直接跳到 Phase 3.5
- 不再强制要求第 2 轮迭代

**🔴 dig_deeper item cap**
- 每个 idea 的 dig_deeper 列表 **最多 3 项**
- 强制 Critic 按严重性排序，只保留最关键的阻断项
- 超过 3 项 → Orchestrator 截断

**📉 Convergence Kill**
- 连续 2 轮 score delta < 0.3 的 REVISE idea → 自动 kill
- 理由："评分不再改善，继续迭代是浪费"

**Pre-triage before Phase 3**
- Phase 2.5 产出 > 8 个 idea → Phase 3 开始前截断到 8 个
- 防止 iteration 1 处理 12-15 个 idea 造成的时间浪费

### subagent.yaml（critic-agent 系统 prompt 更新）

- 添加 `fast_pass_eligible` 字段到 JSON 输出格式
- 添加 `score_delta` 字段（供 orchestrator 检测收敛）
- 明确要求 dig_deeper ≤ 3 项
- 添加 Fast-PASS 和 Convergence Kill 行为说明

### prompts.py（Phase 3 描述更新）

- 在 checklist gate 后添加三条新规则摘要（Fast-PASS / dig_deeper cap / Convergence Kill）

---

## 预期效果

| 场景 | 改进前 | 改进后 |
|------|--------|--------|
| Iteration 1 高分（≥8） | 继续跑 2-4 轮 | 直接退出 |
| Critic 要求 7 项修改 | Research 写 3000+ 字 | 只修改 3 项 |
| 评分停滞（5.5→5.6→5.5） | 继续到第 5 轮 | 第 2 轮 kill |
| 12 个 idea 进 Phase 3 | 全部处理 | 预筛选到 8 个 |
