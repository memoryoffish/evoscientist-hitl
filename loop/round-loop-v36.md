# Loop V36: `runs stats --all` 汇总行

**日期:** 2026-04-18
**触发:** V35 完成后，`runs stats --all` 缺少跨 run 汇总统计

---

## 改动

在 `runs stats --all` 表格下方加一行汇总：

```
Totals across 6 runs: 30 methods  —  6 PASS / 22 REVISE / 2 REJECT  — avg critic rounds: 3.0
```

### 关键数据（历史 6 runs with expert panel data）

- 总方法数：30 个
- 通过率：6/30 = 20%（PASS）
- REVISE 率：22/30 = 73%（高，符合预期：pipeline 设计为严格筛选）
- REJECT 率：2/30 = 7%
- 平均 critic 轮数：3.0

---

## 历史洞察

| 指标 | 值 | 意义 |
|------|----|------|
| PASS 率 20% | 5 个 run 未能把 REVISE 升至 PASS | expert panel 之后 re-review 缺失 |
| REVISE 率 73% | 大多数方法需要改进 | 研究质量需进一步迭代 |
| 平均 3.0 critic 轮 | critic 阶段相对简短 | timeline 数据显示 Critic avg 23min |

---

## 下一轮方向 (V37)

候选：
- 终止 loop，等用户回来（已 36 轮）
- 跨 run 关键词相似度分析（TF-IDF）
- CHANGELOG 更新到 V36
- `RETROSPECTIVE.md` 更新到 V36
