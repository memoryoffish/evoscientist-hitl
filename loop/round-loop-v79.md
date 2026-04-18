# Loop V79: `runs prep-note` — Quality Feedback from Historical Runs

**日期:** 2026-04-18
**触发:** prep-note 注入了 portfolio context（topics/methods），但没有 quality feedback —— agent 不知道哪些因素导致了高 PASS 率

---

## 改动

### `runs prep-note` 新增 Quality Feedback 章节

supervisor-note.md 现在包含第 5 个章节（在 Guidance for This Run 之前）：

```markdown
## Quality Feedback from Historical Runs

**Best run so far:** `kv-routing-v1` — 50% PASS (3/6), critic avg 6.0/10
**Weakest run:** `val-kvcache` — 0% PASS (0/5), critic avg 3.8/10, ⚠ re-review skipped
**Pattern:** Runs with PASS rate ≥ 40% had avg critic score 5.9/10. Aim for critic scores above this threshold.
```

### 实现细节

- 遍历所有历史 run，计算 composite score（PASS率×40 + critic avg×3 + re-review合规×10）
- 找出 best 和 worst run（基于 composite score）
- 提取"成功模式"：PASS率≥40%的 run 的平均 critic score
- 仅当历史 run 有 expert panel 数据时才添加此章节（跳过无数据的 run）
- ⚠ 标注 re-review 违规的 run

### 完整 supervisor-note.md 结构（V79）

1. Already Explored Topics
2. Method Categories Already Tried
3. Underexplored Method Categories (PRIORITIZE)
4. Specific Methods Already in Portfolio (DO NOT REPRODUCE)  ← V67
5. High-Value Research Gaps
6. **Quality Feedback from Historical Runs**  ← V79 新增
7. Guidance for This Run

### 背景

这关闭了 analytics → agent 的反馈回路：
- V69 `runs grade` 给 run 打分
- V79 `runs prep-note` 把 grade insights 注入 agent 的 supervisor note
- Agent 知道"上次 B- 的 run 是因为 re-review 违规"，可以避免同样的错误
