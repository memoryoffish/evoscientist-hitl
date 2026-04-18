# Loop V129: `runs promote` — curate surviving methods into methods-library.md

**日期:** 2026-04-18
**触发:** 每次 run 的 surviving methods 只存在于 `runs/<name>/artifacts/<topic>/crystallized-methods.md`，没有 portfolio 级别的整合视图。研究者无法看到"所有历史 run 中 PASS 了哪些方法"——只有 method 名字（via `runs prep-note`），没有完整的方法内容。需要一个 "curated library" 命令。

---

## 改动

### `EvoScientist/cli/commands.py` — 新增 `runs promote` 命令

```bash
evoscientist runs promote kv-routing-v1          # 列出可用 methods
evoscientist runs promote kv-routing-v1 2        # 将 Method 2 promote 到 methods-library.md
evoscientist runs promote kv-routing-v1 2 --library top-methods.md  # 自定义文件名
```

**列表模式（无 method-num）：**

```
Methods in kv-routing-v1  (crystallized-methods.md)

  1  Dynamic Sink Threshold via Gradient Proxies  ★ PASS
  2  Per-Layer Quantization Budget via Attention Entropy
  3  Head-Sensitivity-Routed Compression  ★ PASS

Run: evoscientist runs promote kv-routing-v1 <number>
```

**Promote 模式（指定 method-num）：**

```
✓ Promoted: Dynamic Sink Threshold via Gradient Proxies
  Run: kv-routing-v1  →  /workspace/methods-library.md
  Library now has 3 method(s): methods-library.md
```

**`methods-library.md` 格式：**

```markdown
# Methods Library

*Curated surviving methods from EvoScientist runs.*

---

## [kv-routing-v1] Dynamic Sink Threshold via Gradient Proxies

*Promoted: 2026-04-18 | Source: runs/kv-routing-v1/artifacts/...*

### ✅ METHOD 1: Dynamic Sink Threshold via Gradient Proxies
...（原始 crystallized-methods.md 内容）...
```

**实现细节：**
- Regex 解析 crystallized-methods.md 的 3 种格式：`### ✅ METHOD N:` / `### Idea N:` / `### MN:`
- 提取完整 section（从该 `###` 到下一个 `###`）
- Expert panel PASS 状态检测：在 expert-panel-review.md 中搜索方法名前后的 PASS 标记
- Library 路径：`WORKSPACE_ROOT/methods-library.md`（不在 runs/ 目录内）
- 自动创建 methods-library.md（若不存在）

---

## 意义

完成 method 生命周期管理：

```
Phase 3.5 PASS → crystallized-methods.md (per-run)
  → runs promote → methods-library.md (cross-run curated library)
    → 研究者可以用 methods-library.md 撰写综述 / 选择下一步实验方向
```

`runs prep-note` 的 "DO NOT REPRODUCE" 列表用 method 名；  
`methods-library.md` 存 method 完整内容——两者互补。
