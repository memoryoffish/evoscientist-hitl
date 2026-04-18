# Loop V54: `runs suggest` — 研究组合缺口推荐

**日期:** 2026-04-18
**触发:** 用户需要知道"下一个 run 应该研究什么"

---

## 改动: 新命令 `evoscientist runs suggest`

### 功能

基于历史 run 组合，从四个维度分析研究缺口，推荐下一个 run 方向：

1. **未充分探索的研究主题** — run 数量少（≤1）的 topic
2. **低 PASS 率主题** — ≥2 runs 但 PASS% < 25% 的 topic（建议换角度）
3. **少实验的方法类别** — `_METHOD_CATEGORIES` 中未探索或只有 1-2 个的类别
4. **跨 run 高频 gap** — 多个 run 的 gap-map.md 中反复出现的研究空白

### 实际输出

```
Research Portfolio Suggestions

1. Underexplored Topics
   • KV Routing — only 1 run so far
   • Speculative Decoding — only 1 run so far
   • Efficient Attention / Long Context — only 1 run so far

3. Method Categories with Few Experiments
   • Speculative Decoding — never tried yet
   • Knowledge Distillation — never tried yet
   • Routing / Selection — never tried yet

4. High-Value Gaps from gap-map.md (cross-run)
   • Channel-level × Math Reasoning  (mentioned in 1 run)
   • Layer-level × Math Reasoning  (mentioned in 1 run)
   ...

─────────────────────────────────────────────────────
Recommended next run prompt focus:
  → Try Speculative Decoding methods (never explored in this portfolio)
```

### 技术修复

- `_TOPIC_KEYWORDS` 提升为模块级变量（原在 `runs_topics()` 局部作用域），供 `runs suggest` 共用
- `_METHOD_CATEGORIES` 元组格式为 `(pattern, label)`，修复了原来错误的 `(label, _)` 解构

---

## 下一轮方向 (V55)

- CHANGELOG + RETROSPECTIVE 更新至 V54
- 考虑停止 loop
