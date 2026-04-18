# Loop V125: `runs check` — REVISE compliance guidance block

**日期:** 2026-04-18
**触发:** `runs check` 已能检测 `expert-panel-review-revised.md` 缺失（mandatory check），但缺失时只显示 ✗。研究者不知道哪些具体 idea 需要 re-review，action path 不明确。5/5 历史 run 跳过了 REVISE re-review。

---

## 改动

### `EvoScientist/cli/commands.py` — single-run `runs check` 输出

当 `expert-panel-review.md` 存在、有 REVISE 判定、且 `expert-panel-review-revised.md` 缺失时，在 check 输出末尾追加一个 compliance block：

```
⚠ COMPLIANCE: Unresolved REVISE verdicts require re-review
  · Dynamic Sink Threshold via Gradient Proxies
  · Per-Layer Quantization Budget via Attention Entropy
  Action: rewrite → re-run 4 experts → save to:
    runs/kv-cache-v1/artifacts/kv-cache-survey/expert-panel-review-revised.md
```

**实现细节：**
- 用 `_parse_expert_panel()` 检测 revise > 0
- regex 从 expert-panel-review.md 提取 REVISE 的方法名（`### Method N:` 行 + REVISE 匹配）
- 有 fallback：扫 REVISE 行前的 `##` 标题行
- 最多显示 5 个 REVISE'd 方法

---

## 意义

让 "mandatory check 失败" → "知道要做什么" 之间的 gap 消失：

```
runs check kv-cache-v1
  ✗  Phase 3.5 — Re-Review ⚠  expert-panel-review-revised.md (mandatory)  
  ...
  ⚠ COMPLIANCE: Unresolved REVISE verdicts require re-review
    · Method A: (method name)
    · Method B: (method name)
    Action: rewrite → re-run 4 experts → save to: ...
```

研究者看到 ✗ 后立刻知道具体是哪个 idea 需要 re-review，以及文件保存位置。
