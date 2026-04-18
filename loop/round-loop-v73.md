# Loop V73: `runs diff` — Quality Metrics Comparison

**日期:** 2026-04-18
**触发:** `runs diff` 只比较文件数量和摘要文本，无法直接判断哪个 run 质量更好

---

## 改动

### `runs diff` 新增 Quality Metrics 表格

在原有 Run Metadata 表格之后，新增 Quality Metrics 对比表：

```
                   Quality Metrics
┌──────────────┬─────────────────────┬─────────────────────┬────────┐
│ Metric       │ kv-cache-v1         │ kv-cache-v2         │   Δ    │
├──────────────┼─────────────────────┼─────────────────────┼────────┤
│ Expert Panel │ 2P/1R/2X  (40% PASS)│ 3P/1R/1X  (60% PASS)│ +20%  │
│ Critic avg   │ 5.8/10  (3 rounds)  │ 6.4/10  (4 rounds)  │ +0.6  │
└──────────────┴─────────────────────┴─────────────────────┴────────┘
```

- **Expert Panel 行**: PASS/REVISE(R)/REJECT(X) 计数 + PASS 百分比 + Δ（正绿负红）
- **Critic avg 行**: 平均分 + 轮次数 + Δ（正绿负红）
- 若某 run 无 expert panel 数据则显示 `—`

### 背景

原 `runs diff` 输出：
- Run Metadata 表（status/dates/artifact count/size）
- 文件增删列表
- summary 文本 unified diff

新增 Quality Metrics 后，用户可立即判断：
- 新 run 的 PASS 率是否提高
- Critic 评分是否上升
- 不需要单独运行 `runs stats` 和 `runs critic`

这对于对比不同 prompting 策略、不同 topic 配置的 run 效果特别有价值。
