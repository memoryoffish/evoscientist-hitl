# Loop V29: 两项 Timeline 增强

**日期:** 2026-04-18
**触发:** V28 timeline 只支持新 run；status 命令没有显示当前 Phase 已耗时

---

## 改动 1: `status` 显示 Phase 已耗时

当 run 处于 `running` 状态时，在 Phase 行末尾显示当前 Phase 已耗时：

```
  Phase:     Phase 3  (23m elapsed)
```

使用 `phase_updated_at` 字段计算，精度 1 分钟。仅在 run 为 running 状态时显示（completed run 不需要）。

---

## 改动 2: `runs timeline` 对历史 run 推断 Phase 时间

原来 `runs timeline` 在无 `.run-status.json` 时直接返回错误。
现在添加 **fallback：从 artifact 文件修改时间推断**：

```
Phase Timeline — val-kvcache-v3  (inferred from artifact timestamps)
┏━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━┓
┃ # ┃ Phase                    ┃ Started at          ┃ Duration ┃
┡━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━┩
│ 1 │ Phase 2  — Deep Analysis │ 2026-04-14 13:15:41 │      46s │
│ 2 │ Phase 1  — Landscape     │ 2026-04-14 13:16:27 │   3m 12s │
│ 3 │ Phase 2.25 — Gap Map     │ 2026-04-14 13:19:39 │   8m 49s │
│ 4 │ Phase 2.5 — Sketches     │ 2026-04-14 13:28:28 │  11m 12s │
│ 5 │ Phase 3  — Critic        │ 2026-04-14 13:39:40 │  47m 11s │
│ 6 │ Phase 3.5 — Expert Panel │ 2026-04-14 14:26:51 │    5m 5s │
│ 7 │ Phase 3  — Crystallized  │ 2026-04-14 14:31:56 │  12m 12s │
│ 8 │ Phase 4  — Summary       │ 2026-04-14 14:44:08 │   8m 11s │
│ 9 │ Phase 5  — Translation   │ 2026-04-14 14:52:19 │       0s │
└───┴──────────────────────────┴─────────────────────┴──────────┘

  Total run time: 1h 36m
```

### 推断逻辑

对 10 个关键 artifact 文件取最早的修改时间：
- landscape.md → Phase 1
- deep-analysis.md → Phase 2
- gap-map.md → Phase 2.25
- questions.md → Phase 2.5
- crystallized-methods.md → Phase 3
- critic-reviews/critic-*.md (第一个) → Phase 3 Critic
- expert-panel-review.md → Phase 3.5
- summary.md → Phase 4
- summary-plain.md → Phase 4.5
- zh/summary.zh.md → Phase 5

按时间排序后，显示每个 Phase 到下一个 Phase 的耗时。

### 准确性注意

- mtime 是"最后修改时间"，不是"创建时间"。对于大文件（多次追加），mtime 可能晚于实际 Phase 开始
- 由于 macOS HFS+ 精度为 1 秒，相邻 Phase 时间误差约 ±1 分钟
- 表头注明 `inferred from artifact timestamps` 以提示近似性

---

## 数据优先级

| 情况 | `runs timeline` 数据源 |
|------|----------------------|
| `.run-status.json` 有 `phase_log` (V28+) | 精确 |
| `.run-status.json` 存在但无 `phase_log` | 推断 |
| 无 `.run-status.json` | 推断 |
| 无 artifacts | 错误 |

---

## 下一轮方向 (V30)

候选：
- RETROSPECTIVE.md 更新（加入 V26-V29）
- 跨 run 关键词相似度分析（不需要 embedding，用 TF-IDF 或关键词提取）
- `runs timeline --all` 跨 run 汇总（各 Phase 平均耗时）
- 终止本 loop，等用户回来后再决定方向
