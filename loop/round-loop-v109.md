# Loop V109: REVISE cap — no zombie ideas after 2 stalled REVISE cycles

**日期:** 2026-04-18
**触发:** Phase 3 critic loop 没有 per-idea REVISE 上限。一个分数不涨的 idea 可能被 REVISE 3-5 次，消耗大量 Phase 3 iteration budget，却永远不会 PASS（zombie idea）。

---

## 改动

### `EvoScientist/skills/deep-survey/SKILL.md` — Phase 3 Verdict Handling

在 REVISE 处理逻辑中新增 **REVISE cap**：

```
⚠️ REVISE cap (NEW — prevents zombie ideas): Track REVISE count per idea.
If the same idea has received REVISE verdict in ≥ 2 consecutive iterations
WITHOUT a score increase: auto-kill the idea. Log it to killed-ideas.md under
## Critic Kills (Phase 3) with note [REVISE-capped — no score improvement
after 2 REVISE cycles]. Do NOT continue to loop a stalled idea.
```

触发条件：同一 idea 连续 2 次 REVISE 且分数未提升（`score(iter N+1) <= score(iter N)`）。

### `EvoScientist/prompts.py` — Phase 3 Critic Verdict section

在 orchestrator 主 prompt 的 critic 评分说明中新增一行：

```
⚠️ REVISE cap: If an idea receives REVISE in ≥2 consecutive iterations with no
score increase: auto-kill it, log to killed-ideas.md ## Critic Kills. No zombie ideas.
```

---

## 背景

**问题模式：** 一个 idea 第 1 轮 REVISE，research-agent 补充了材料，critic 给出 4.5 分；第 2 轮 REVISE 又补充了材料，critic 给出 4.3 分（略降）。没有任何机制阻止第 3、4、5 轮继续循环这个 idea——直到 iteration limit 耗尽。

**解决方式：** REVISE cap = 2 consecutive iterations with no score increase → auto-kill。
- 连续性要求（consecutive）允许 idea 在一轮分数下降后还有一次机会
- 分数上升条件（no score increase）区分"真的在改善"和"在原地踏步"
- auto-kill + log 保证 kill audit trail 完整（killed-ideas.md `## Critic Kills` section）

**预期效果：** zombie ideas 在最多 2 次 REVISE 后结束。每次避免 zombie 可节省 ~1 次完整 Phase 3 iteration（通常 10-20 分钟）。
