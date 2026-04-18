# Loop V75: `runs report` — Portfolio Analytics Header

**日期:** 2026-04-18
**触发:** `runs report` 只输出各 run 的摘要文本，没有 portfolio 级别的聚合统计

---

## 改动

### `runs report` 输出新增 Portfolio Analytics 表格

RESULTS.md 现在在各 run 摘要之前包含一个 Portfolio Analytics 表格：

```markdown
## Portfolio Analytics

| Metric | Value |
|--------|-------|
| Runs with summaries | 6 |
| Expert panel verdicts | 12 PASS / 8 REVISE / 5 REJECT  (48% PASS rate) |
| Critic avg score | 5.4/10  (18 critic files) |
| Top research topics | kv-cache (3), attention (2), other (1) |
```

### 实现细节

- 遍历 `runs/` 下所有目录（不只有当次过滤后的 `found` 列表）
- 聚合 expert panel 统计（`_parse_expert_panel`）
- 聚合 critic 平均分（`_parse_critic_review`）
- 使用 `_TOPIC_KEYWORDS` 对 run name 进行 topic 分类
- 统计 `_METHOD_CATEGORIES` 在 crystallized-methods.md 中出现频率

### 背景

V11 的 `runs report` 只是把各 run 的 summary.md 拼接成一个文件。
经过 V17-V73 的 analytics 积累，RESULTS.md 应当是 portfolio 的完整快照：
- 看一眼就知道整体 PASS 率
- 看一眼就知道研究覆盖了哪些主题
- 不需要单独运行 `runs stats --all` + `runs topics`
