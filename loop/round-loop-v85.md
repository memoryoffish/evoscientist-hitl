# Loop V85: `evoscientist status` 显示 Grade

**日期:** 2026-04-18
**触发:** 查看 completed run 的 status 时，看不到质量等级，需要额外跑 `runs grade`

---

## 改动

### `evoscientist status` — completed run 显示 Grade

在 Pipeline 行之后，对 completed runs 显示：

```
kv-routing-v1  COMPLETED
  Phase:     Phase 5
  Started:   2026-04-18 09:23:11
  Ended:     2026-04-18 10:45:22
  Artifacts: 17 files  (325KB)
  Pipeline:  10/10 mandatory  ✓ all passed
  Grade:     B-  (PASS 3/6 = 50%, critic 6.0/10)
```

- 颜色同 leaderboard（A=green, B=cyan, C=yellow, D/F=red）
- 仅在 `run_status == "completed"` 且有 expert panel 数据时显示
- 使用模块级 `_score_to_grade` 和 `_parse_expert_panel`/`_parse_critic_review`
- `critic_avg_s / 10` 因为 grade composite 计算中 critic 分已乘以 10，显示时还原

### 背景

`evoscientist status` 是看一个 run 的第一入口点。对于 completed run，
用户最关心的问题是"这次跑得怎么样？"——现在 status 输出直接回答这个问题，
不需要再开新终端跑 `runs grade`。
