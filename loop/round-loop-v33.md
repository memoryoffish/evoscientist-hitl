# Loop V33: Bottleneck 标记 + Critic 轮数统计

**日期:** 2026-04-18
**触发:** V31 timeline --all 无视觉 bottleneck 标记；runs stats 没有 critic 轮数

---

## 改动 1: `runs timeline --all` — Bottleneck 标记

最慢 Phase（按平均耗时）用红色加粗 + ⚠ 标记：

```
│ Phase 3  Critic        │ 23m 25s ⚠ │ 1m 37s │ 54m 19s │   18 │
```

计算方式：`avgs = {lbl: avg_secs}` → `bottleneck = max(avgs, key=avgs.__getitem__)`

---

## 改动 2: `runs stats` — Critic# 列

### 单 run（`runs stats loop-p2-r3`）

在输出末尾加一行：
```
  Critic rounds: 3  (critic-1.md, critic-2.md, critic-final.md)
```

### 跨 run 表（`runs stats --all`）

加入 `Critic#` 列，显示每个 run 的 critic 文件数量：
```
┃ Run            ┃ ... ┃ Re-Re… ┃ Crit… ┃
│ kv-routing-v1  │ ... │   ✗    │     2 │
│ loop-p2-r3     │ ... │   ✗    │     3 │
```

---

## 洞察（基于历史数据）

- 所有 5 个有 REVISE 的 run 都用了 3 轮 critic（kv-routing-v1 用了 2 轮）
- critic 轮数与 expert panel REVISE 率无明显相关（还需要更多数据）

---

## 下一轮方向 (V34)

候选：
- 终止 loop，等用户回来
- 在 `runs critic <run>` 里显示 critic 分数趋势图（ASCII sparkline）
- `runs stats --all` 里加入平均 critic 轮数（底部汇总行）
- 修复 `val-kvcache-v3` runs stats 解析失败（"Could not parse any verdicts"）
