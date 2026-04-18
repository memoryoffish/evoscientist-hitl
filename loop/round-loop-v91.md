# Loop V91: `runs funnel` — Idea Lifecycle Funnel

**日期:** 2026-04-18
**触发:** V89 Prior Art Vicinity check 新增了 Phase 2.5 kill，但没有地方可视化完整的想法漏斗（从 Phase 2.5 sketches 到最终 PASS）

---

## 改动

### 新命令: `evoscientist runs funnel <run>`

显示完整的想法生命周期漏斗，含每个阶段的磨损：

```
Idea Lifecycle Funnel  kv-routing-v1

  Phase 2.5 sketches           ██████████████████████████████   30  100%
  Phase 3 entry                ██████████████████████████████   30  100%
    Crystallizer kills         ███░░░░░░░░░░░░░░░░░░░░░░░░░░░    3   10%  low novelty / trivial extension
    Critic kills               ███░░░░░░░░░░░░░░░░░░░░░░░░░░░    3   10%  failed to reach PASS score
  Phase 3 survivors            █████░░░░░░░░░░░░░░░░░░░░░░░░░    5   17%
    Expert Panel REVISE        ██░░░░░░░░░░░░░░░░░░░░░░░░░░░░    2    7%  needs re-review
  Final PASS                   ██░░░░░░░░░░░░░░░░░░░░░░░░░░░░    2    7%

  Overall survival rate: 5/30 = 17%
  Prior Art pre-filter (V89): no DROP annotations found (V89 data requires a new run)
```

### 数据来源

| 漏斗层级 | 数据来源 |
|---------|----------|
| Phase 2.5 sketches | questions.md `**Method sketch` 计数 |
| Prior Art drops (V89) | questions.md 中的 DROP 标注 |
| Crystallizer kills | killed-ideas.md `## Crystallizer Kills` 节 |
| Critic kills | killed-ideas.md `## Critic Kills` 节 |
| Phase 3 survivors | crystallized-methods.md `### Method N` 计数 |
| Expert Panel results | expert-panel-review.md → `_parse_expert_panel()` |
| Final PASS | 同上 |

### V89 集成

Prior Art pre-filter 行只在检测到 DROP 标注时显示百分比+目标颜色（≥30% 为绿色）。
对于 V89 之前的 run，显示说明信息（"requires a new run"）。

### 实测

```bash
evoscientist runs funnel kv-routing-v1
# kv-routing-v1: 30 sketches → 3 cryst + 3 critic killed → 5 survived → 2 PASS
# Overall survival rate: 17%
```

---

## 背景

`runs stats` 显示 Expert Panel 层面的统计，`runs stats <run>` 显示 crystallizer kill rate，
但没有一个命令把整个漏斗从 Phase 2.5 到最终 PASS 展示出来。

`runs funnel` 补全了这个视角：
- 马上可以看到想法在哪个阶段被 kill 最多
- V89 Prior Art Vicinity check 的效果（Phase 2.5 kill rate）可以直接监控
- 为后续调整 pipeline 参数（比如 Phase 2.5 sketch 数量）提供数据依据
