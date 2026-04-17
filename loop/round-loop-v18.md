# Loop V18: `evoscientist runs critic` — Critic Score Evolution

**日期:** 2026-04-18
**触发:** V17 完成后，Phase 3 critic loop 的分数演变无可视化入口

---

## 问题

Critic loop（Phase 3）是 EvoScientist 最耗时的阶段，也是筛选 idea 的核心。
但目前没有工具可以看：
- 每轮 critic 的平均分是多少？
- 分数是在上升还是下降？
- 各轮 PASS/REVISE/FAIL 分布如何变化？

---

## 实现

新增 `evoscientist runs critic <run>` 命令（`EvoScientist/cli/commands.py`）。

### 功能

```bash
evoscientist runs critic loop-p2-r3
```

### 输出示例

```
Critic Score Evolution: loop-p2-r3

┏━━━━━━━┳━━━━━━━┳━━━━━━━━━━━┳━━━━━━┳━━━━━━━━┳━━━━━━━━━━━━┳━━━━━━━━━━━┓
┃ Round ┃ Total ┃ Avg Score ┃ PASS ┃ REVISE ┃ FAIL/PIVOT ┃ Kill Rate ┃
┡━━━━━━━╇━━━━━━━╇━━━━━━━━━━━╇━━━━━━╇━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━━━━━━┩
│ 1     │    14 │       6.5 │    4 │      4 │          0 │       30% │
│ 2     │    13 │       7.2 │   13 │      0 │          0 │         — │
│ final │    13 │       6.9 │   12 │      0 │          0 │         — │

Score trend: 6.5 → 6.9 (+0.4 over 3 rounds)
```

### 两种格式兼容

**Format 1（旧版，loop-p2-r3）:**
- Score: `**Score: 8/10**`（整数）
- 有 Executive Summary 表：`| **PASS** | **4** (29%) |`

**Format 2（新版，kv-routing-v1）:**
- Score: `**Score:** 6.8/10`（小数）
- 无 Executive Summary 表；从每方法 `**Verdict:** REVISE` 推断

解析器用双 regex 合并两种 score 格式，Verdict fallback 用 per-method 统计。

---

## 实现细节

- `_parse_critic_review(text)` — 返回 `{total, avg_score, pass_, revise, fail, kill_rate, score_count}`
- 找所有 `critic-*.md` 文件，按文件名排序（1, 2, ..., final）
- 分数趋势：first round → last round delta，只有 ≥2 轮才显示

---

## 验证

```bash
uv run python -m EvoScientist runs critic kv-routing-v1
# Round 1: 5 methods, avg 5.7, FAIL/PIVOT=2
# Round 2: 5 methods, avg 6.2, all REVISE
# Trend: +0.5 ✓

uv run python -m EvoScientist runs critic loop-p2-r3
# Round 1: 14 methods, avg 6.5, kill=30%
# Round 2: 13 methods, avg 7.2 (post-revision)
# Trend: +0.4 ✓
```

---

## 下一轮方向 (V19)

候选：
- `evoscientist runs open <name>` — macOS `open` 打开 run 目录（一行实现）
- Phase 3 Expert D DUPLICATE 趋势：如果 D 高频 flag，说明领域选错了 → pipeline 预警
- 优化 `--help` 文本，把所有新命令（runs stats, runs critic）整合到顶层 help 里
- Loop 总结：V1-V18 回顾文档 + 未来优化方向
