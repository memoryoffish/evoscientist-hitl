# Loop V52: `runs method-patterns` — ML方法类型存活率分析

**日期:** 2026-04-18
**触发:** 想了解哪种 ML 方法类型在 critic 评审中存活率最高

---

## 改动: 新命令 `evoscientist runs method-patterns`

### 功能

从所有 run 的 `crystallized-methods.md` 提取方法，按 ML 方法类型分类，显示各类别的存活率（通过 critic kill 轮的比例）。

### 方法类别（11 个）

| 类别 | 关键词模式 |
|------|-----------|
| Quantization | quantiz, quant, precision, int8, fp8, n-bit |
| KV Eviction / Offload | evict, offload, swap, budget kv, token drop |
| Sparse Attention | sparse, window attn, local attn |
| Speculative Decoding | specul, draft, predict token |
| Knowledge Distillation | distill, teacher, student |
| Routing / Selection | routing, head select, adaptive select |
| Hierarchical | hierarch, pyramid, multi-level |
| Retrieval-Augmented | retriev, rag, lookup, index kv |
| KV Sharing / Prefix | prefix, kv shar, cross layer |
| Compression / Pruning | compress, prune, low-rank, svd |
| Token Merging / Pooling | merge, token merge, pool |

### 实际输出（历史 44 个方法）

```
Category                       Total   Surv   Kill   Surv%  Bar
Quantization                      17     14      3     82%  ████████████████░░░
Sparse Attention                   6      6      0    100%  ███████████████████
KV Eviction / Offload              4      2      2     50%  ██████████░░░░░░░░░
Routing / Selection                3      2      1     67%  █████████████░░░░░░
Compression / Pruning              3      2      1     67%  █████████████░░░░░░
Knowledge Distillation             1      1      0    100%  ███████████████████
Hierarchical                       1      0      1      0%  ░░░░░░░░░░░░░░░░░░░
Retrieval-Augmented                1      0      1      0%  ░░░░░░░░░░░░░░░░░░░
(other)                            8      4      4     50%  ██████████░░░░░░░░░
TOTAL                             44     31     13     70%
```

### 关键洞察

- **Sparse Attention** 和 **Knowledge Distillation**：100% 存活（但样本小）
- **Quantization**：样本最多（17），存活率 82%，质量稳定
- **KV Eviction / Offload** 和 **(other)**：50% 存活，风险较高
- **Hierarchical** 和 **Retrieval-Augmented**：0% 存活，可能不适合当前 pipeline

---

## 下一轮方向 (V53)

loop 已有 16 个子命令，建议收尾：
- CHANGELOG + RETROSPECTIVE 更新至 V52
- 终止 loop，等用户回来
