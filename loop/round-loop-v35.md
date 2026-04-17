# Loop V35: `runs critic` 多格式分数解析 + ASCII Sparkline

**日期:** 2026-04-18
**触发:** val-kvcache-v3 runs critic 所有轮次显示 0 分；runs critic 无可视化趋势

---

## 改动 1: `_parse_critic_review` 多格式分数支持

原来只支持两种格式，现在支持 5 种：

| Format | 示例 | 覆盖 run |
|--------|------|---------|
| 1 | `**Score: 6.5/10**` | 大多数旧 run |
| 2 | `**Score:** 6.5/10` | 较新 run |
| 3 | `**Verdict Score:** 5.5/10` | val-kvcache-v3 critic-2 |
| 4 | JSON `"overall": 4.4` in code block | val-kvcache-v3 critic-1 |
| 5 | Summary table `| Method | Score | ...` | val-kvcache-v3 critic-3/4 |

Format 5 的关键改进：仅解析含 "Score" 或 "Overall" 列头的表格（避免 Novelty/Depth 等子维度表格干扰）。

---

## 改动 2: ASCII Sparkline

在 `Score trend: X → Y` 行之后，输出 8 级方块字符趋势图：

```
Score trend: 6.5 → 6.9 (+0.4 over 3 rounds)
Sparkline:   ▆▆▆  (scale 0–10)

Score trend: 4.4 → 5.1 (+0.7 over 4 rounds)
Sparkline:   ▄▅▅▅  (scale 0–10)
```

字符集：▁▂▃▄▅▆▇█（对应 0-10 线性映射到 8 级）

---

## 验证

```
$ runs critic loop-p2-r3
Rounds: 1(6.5), 2(7.2), final(6.9)
Sparkline: ▆▆▆  ✓

$ runs critic val-kvcache-v3
Rounds: 1(4.4), 2(5.6), 3(5.9), 4(5.1)
Sparkline: ▄▅▅▅  ✓ (was: all 0.0 before V35)
```

---

## 下一轮方向 (V36)

候选：
- 终止 loop，等用户回来（已 35 轮）
- `runs stats --all` 在 cross-run 表底部加平均 critic 轮数
- 跨 run 关键词相似度分析
- CHANGELOG 更新到 V35
