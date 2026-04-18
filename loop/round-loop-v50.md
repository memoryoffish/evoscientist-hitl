# Loop V50: `runs leaderboard` — 多维质量排行榜

**日期:** 2026-04-18
**触发:** 30 个 run，需要快速识别"最优 run"

---

## 改动: 新命令 `evoscientist runs leaderboard`

### 复合评分公式

```
Score = 0.5 × avg_critic_score + 3 × PASS_count − 0.5 × REJECT_count + artifact_bonus
```

- `avg_critic_score`：critic-*.md 平均分（0-10）
- `PASS_count`：专家面板通过的方法数（权重最高）
- `REJECT_count`：被拒绝的方法数（负分）
- `artifact_bonus`：artifact 数量 / 20（完整性奖励，max 1.0）

### 排序选项

```bash
evoscientist runs leaderboard               # 复合评分（默认）
evoscientist runs leaderboard --sort critic # 按 critic 平均分
evoscientist runs leaderboard --sort pass   # 按 PASS 数量
evoscientist runs leaderboard --sort artifacts # 按 artifact 数量
evoscientist runs leaderboard --top 5
```

### 验证输出

```
# 1  kv-routing-v1    9.8  6.0  2 PASS  50%  ← 最优（高 PASS 率 + 好的 critic 分）
# 2  loop-test-r2_3   9.3  6.3  2 PASS  40%
# 3  val-kvcache-v3   6.6  5.2  1 PASS  33%
# 4  loop-p2-r3       3.8  6.9  0 PASS   0%  ← 最高 critic 分，但 0 PASS
```

---

## 历史洞察

- **kv-routing-v1**：50% PASS 率，综合最优
- **loop-p2-r3**：critic 最高（6.9）但专家面板全 REVISE，需要 re-review
- **大多数 run**：无专家面板数据，仅凭 artifact 数量和 critic 分排序

---

## 里程碑

**V50 — 第 50 轮改动** 🎯

`evoscientist runs` 现有 **15 个子命令**：
list, delete, cleanup, open, report, diff, check, stats, critic, timeline, similar, search, export, topics, leaderboard

---

## 下一轮方向 (V51)

候选（loop 已相当完备，考虑收尾）：
- CHANGELOG + RETROSPECTIVE 更新至 V50
- 终止 loop，等用户回来
