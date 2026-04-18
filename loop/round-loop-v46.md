# Loop V46: `runs similar` Format C 支持 (Lite Mode 方法提取)

**日期:** 2026-04-18
**触发:** `runs similar` 只解析 3 个 run 的 18 个方法，loop-test-r6 的 Format C 未被支持

---

## 问题

`loop-test-r6` 使用 **Format C** (Lite Mode 输出)：
```
### M1: CRAQ — Channel-Redundancy Aware Quantization
- **Classification:** ✅ METHOD
- **Survive:** ✅
```

与 Format A（`### ✅ METHOD 1: Name`）和 Format B（`### Idea N: Name`）格式均不同。

---

## 改动: `_extract_methods` 新增 Format C

### 解析策略

1. **Executive Summary 预扫描**：从文档开头的 Executive Summary 表格中提取被 KILLED 的方法编号（M3, M4, M6...），构建 `killed_m_nums` 集合
2. **逐行匹配 `### M\d+: Name`**：Format C 正则 `_FMT_C`
3. **状态判断优先级**：
   - 先查 executive summary（最可靠）
   - 再扫描方法 body 中的 `Survive: ✅` / `Kill: ✅` / `Classification.*✅ METHOD`

---

## 验证

```
$ runs similar --threshold 0.2
Cross-Run Method Similarity  (31 survived methods across 5 runs, threshold=0.20)

 Sim  Run A      Method A            Run B          Method B
0.26  loop-p2-r3 Sink-Aware Heavy-.. loop-test-r6   VidSink — Video Sink-Aware Eviction
0.22  loop-p2-r3 Dual-Quantization.. loop-test-r6   CRAQ — Channel-Redundancy Aware Quantization
...
```

Format C 之前：18 方法 / 3 run → 之后：**31 方法 / 5 run**

### 关键发现

```
$ runs similar --all-methods --threshold 0.25
 Sim  Method A                    Method B
0.35  HybridKV (loop-test-r3_2)   CRAQ (loop-test-r6)  ← 高度重复！
```

`HybridKV` 和 `CRAQ` 都是 per-channel/per-token 量化方法，0.35 相似度是真正的重复信号。

---

## 下一轮方向 (V47)

候选：
- 终止 loop，等用户回来（已 46 轮）
- CHANGELOG + RETROSPECTIVE 更新至 V46
- 扩展 Format D（loop-test-r5 风格，目前解析较难）
- `runs similar` 添加 `--show-killed` 选项显示被 kill 的重复
