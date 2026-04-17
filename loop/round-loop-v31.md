# Loop V31: `runs timeline --all` — 跨 run Phase 平均耗时

**日期:** 2026-04-18
**触发:** V28-V29 timeline 只支持单 run，缺少跨 run 基准数据

---

## 实现

`evoscientist runs timeline` 加入 `--all` 参数，对所有 run 统计各 Phase 平均/最短/最长耗时：

```
Phase Duration Averages — 22 runs
┏━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━┳━━━━━━━━┳━━━━━━━━━┳━━━━━━┓
┃ Phase                  ┃     Avg ┃    Min ┃     Max ┃ Runs ┃
┡━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━╇━━━━━━━━╇━━━━━━━━━╇━━━━━━┩
│ Phase 1  Landscape     │   7m 1s │     0s │  37m 4s │   22 │
│ Phase 2  Deep Analysis │  4m 20s │    42s │  13m 9s │   21 │
│ Phase 2.25 Gap Map     │  6m 49s │    37s │  19m 3s │   12 │
│ Phase 2.5 Sketches     │  8m 11s │  4m 1s │ 14m 48s │   21 │
│ Phase 3  Crystallized  │ 10m 26s │ 1m 47s │ 41m 36s │   19 │
│ Phase 3  Critic        │ 23m 25s │ 1m 37s │ 54m 19s │   18 │
│ Phase 3.5 Expert Panel │  6m 25s │ 1m 22s │ 20m 54s │   16 │
│ Phase 4  Summary       │  5m 43s │  2m 7s │ 11m 23s │    9 │
│ Phase 4.5 Plain        │  4m 13s │ 4m 13s │  4m 13s │    1 │
└────────────────────────┴─────────┴────────┴─────────┴──────┘

  Average total run time: 58m 8s  (over 22 runs)
(durations inferred from artifact modification times)
```

### 关键发现

- **最慢 Phase**: Phase 3 Critic，平均 23m，最长 54m（LLM 循环密集）
- **最快 Phase**: Phase 4.5 Plain summary，仅 1 个 run 样本（4m）
- **整体 run 时间**: 平均 58 分钟
- **高方差**: Landscape 0s~37m（有些 run 直接 skip），Critic 1.5m~54m（轮数差异）

---

## 实现细节

- 对每个 run 用 V29 的 mtime 推断方式取 10 个关键 artifact 时间戳
- 过滤掉少于 3 个时间戳的 run（数据不完整）
- 每个 Phase 的耗时 = 下一个 Phase 的 mtime - 当前 Phase 的 mtime
- 跨 run 统计 avg/min/max

---

## 下一轮方向 (V32)

候选：
- `CHANGELOG.md` 更新到 V31
- 终止 loop，等用户回来
- 关键词相似度分析（TF-IDF）
- 在 `runs stats` 里加入平均 critic 轮数统计
