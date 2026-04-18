# Loop V111: runs brief — quick one-screen run summary

**日期:** 2026-04-18
**触发:** 用户 check 一个 run 的状态需要跑 3 个命令（`runs grade`、`runs funnel`、`runs check`）。新增 `runs brief` 命令，在一屏内展示 run 的关键统计 + surviving methods + summary 摘录。

---

## 改动

### `EvoScientist/cli/commands.py` — 新增 `runs brief` 命令

```bash
evoscientist runs brief                    # 最新 run
evoscientist runs brief kv-routing-v1     # 指定 run
evoscientist runs brief --lines 15        # 更长的 summary 摘录
```

输出结构：

```
Run: kv-routing-v1

  PASS 55%  |  Critic 7.8  |  Sketches 12  |  Kill 44%  |  Final PASS 2

Surviving methods (3):
  • Head-Aware KV Routing with MSE Reweighting
  • Dynamic Sink Threshold via Gradient Proxies
  ... +1 more

Summary excerpt (summary-plain.md):
────────────────────────────────────────────────────────────
  KV cache compression faces a fundamental tradeoff between...
  ... (6 more lines — open summary-plain.md for full text)
```

**数据来源：**
- Stats: `_parse_expert_panel` + `_parse_critic_review` + `_collect_funnel`（复用已有 helpers）
- Methods: `crystallized-methods.md` 中 `### Method N: ...` 模式
- Summary: 优先 `summary-plain.md`，fallback 到 `summary.md`；跳过标题行和空行

---

## 说明

- 默认展示最新 run（按 mtime 排序）
- Kill% ≥ 30% 显示绿色（复用 `runs trend` 的视觉规范）
- Summary 摘录从第一个非标题、非空行开始，默认 8 行
- 设计目标：用户 1 秒内了解 run 质量，决定是否需要 `supervise --inject`
