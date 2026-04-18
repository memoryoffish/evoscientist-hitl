# Loop V56: `runs dashboard` — 单屏组合总览

**日期:** 2026-04-18
**触发:** 审查 30 个 run 需要跑 4-5 个命令，体验摩擦太大

---

## 改动: 新命令 `evoscientist runs dashboard`

### 功能

将 leaderboard + topics + method-patterns + suggest 的核心视图合并为单屏展示，适合每日快速回顾研究进展。

### 输出结构（4 个 section）

```
EvoScientist Portfolio Dashboard  (26 runs)

Top 5 Runs (by composite score)
 #   Run                    Score  Critic   PASS%
 1   kv-routing-v1            9.8     6.0     50%
 2   loop-test-r2_3           8.2     4.2     40%
 ...
Portfolio: 6/30 methods PASS (20% overall)

Topic Distribution
 KV Cache Compression               15     31%  ▪▪▪▪▪▪▪▪▪▪▪▪
 PEFT / Fine-Tuning                  4       —  ▪▪▪▪
 ...

Method Category Survival
 Quantization                  17     82%  ██████████░░
 Sparse Attention               6    100%  ████████████
 ...

Next Run Suggestion
   → Try Speculative Decoding methods (never explored)
```

### 参数

```bash
evoscientist runs dashboard          # 默认展示 top 5
evoscientist runs dashboard --top 3  # 只展示 top 3
```

---

## 下一轮方向 (V57)

- CHANGELOG + RETROSPECTIVE 更新至 V56
- 考虑停止 loop（17 个子命令 + dashboard，功能已相当完备）
