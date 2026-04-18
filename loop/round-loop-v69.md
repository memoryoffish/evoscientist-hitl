# Loop V69: `runs grade` — 自动化质量评级

**日期:** 2026-04-18
**触发:** 用户在 loop validation 轮次中手动给 run 打分（A/B+/B 等），需要自动化这个过程

---

## 改动

### `evoscientist runs grade <run-name>`

对完成 Phase 3.5（有 expert panel review）的 run 给出字母等级：

```bash
evoscientist runs grade kv-routing-v1
evoscientist runs grade           # 最近一次 run
evoscientist runs grade --all     # 所有已完成 run，按分数排序
```

### 评分维度（加权）

| 维度 | 权重 | 评分逻辑 |
|------|------|---------|
| Expert Panel PASS 率 | 40% | PASS/total × 100 |
| Critic 平均分 | 30% | 取所有 critic 文件的平均分 × 100 |
| Artifact 完整度 | 20% | 必要文件存在率 |
| Re-review 合规性 | 10% | 有 REVISE 但无 revised.md → 0分 |

### 字母等级映射（针对研究评估重新校准）

| 分数 | 等级 |
|------|------|
| ≥78 | A+ |
| ≥74 | A  |
| ≥70 | A- |
| ≥65 | B+ |
| ≥60 | B  |
| ≥55 | B- |
| ≥50 | C+ |
| ≥44 | C  |
| ≥37 | C- |
| ≥28 | D  |
| <28 | F  |

校准说明：50% PASS 率 + 6.0 critic + 全满 artifact + re-review 合规 ≈ B+。

### 实际示例（6 个已完成 run）

```
                Run Quality Grades (6 completed runs)
┌────────────────┬───────┬───────┬───────┬────────┬───────────┬────────┐
│ Run            │ Grade │ Score │ Panel │ Critic │ Artifacts │ Re-Rev │
├────────────────┼───────┼───────┼───────┼────────┼───────────┼────────┤
│ kv-routing-v1  │  B-   │  58   │  50%  │   6.0  │    9/9    │   ✗   │
│ val-kvcache-v3 │  B-   │  57   │  33%  │   5.2  │    8/9    │   ✓   │
│ loop-test-r2_3 │  C-   │  42   │  40%  │   4.2  │    6/9    │   ✗   │
│ loop-p2-r3     │  C-   │  38   │   0%  │   6.9  │    8/9    │   ✗   │
│ loop-test-r4   │   D   │  31   │  33%  │    —   │    8/9    │   ✗   │
│ val-kvcache    │   D   │  29   │   0%  │   3.8  │    8/9    │   ✗   │
└────────────────┴───────┴───────┴───────┴────────┴───────────┴────────┘
```

关键洞察：`kv-routing-v1`（portfolio 最强 run）因为 re-review 违规从 B+ 降到 B-。
这是预期行为 — 违规本应影响等级。V65 的 Phase 4 gate 目的是防止未来 run 发生同样问题。
