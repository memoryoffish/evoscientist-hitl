# Loop V107: Prior Art Vicinity check — 3rd search + false-negative mitigation

**日期:** 2026-04-18
**触发:** V89 的 Prior Art Vicinity check 只有 2 个搜索模板（exact mechanism + combination query）。arXiv 论文标题常用与方法命名不同的词汇，单纯搜索自己取的名字容易漏掉已有工作。增加第 3 个搜索（semantic alias / synonym）和明确的 false-negative 缓解指引。

---

## 改动

### `EvoScientist/skills/deep-survey/SKILL.md` — Phase 2.5 Step 4

**2 → 3 个搜索模板：**

```
1. Exact mechanism query: "[core mechanism name]" arXiv 2024 2025
2. Combination query: "[technique A] + [technique B]" arXiv [topic domain]
3. Semantic alias query: [synonym or related term for mechanism] [model family] efficiency
   (arXiv titles rarely use the exact name you coined — search the underlying idea, not just the name)
```

**新增 false-negative mitigation 注意事项：**
```
- False-negative mitigation: if search results contain papers with different names but
  identical mechanisms (e.g., "adaptive sparsity" vs "dynamic pruning"), treat as prior art.
  Check the method section of the top 3 results, not just titles.
```

### `EvoScientist/prompts.py` — Phase 2.5 description

更新为 3 次搜索 + 检查 method sections 而非只看标题：

```
run 3 arXiv searches: (1) exact mechanism name, (2) technique combination, (3)
semantic alias/synonym. Check method sections of top results, not just titles.
```

---

## 背景

**已知失败模式：** 搜索 "per-head KV routing" 不会找到叫 "head-specific KV management" 的论文，尽管它们是同一个想法。第 3 次搜索（semantic alias）以及检查 method section 而非只看标题，可以缓解这个问题。

**目标：** 同样的 ≥30% kill rate 目标，但通过更彻底的搜索减少 false negatives（在 Phase 3 中才被 Crystallizer 发现已有工作，浪费更多轮次）。
