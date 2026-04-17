# Loop V38: `runs similar` — 跨 Run 方法相似度分析

**日期:** 2026-04-18
**触发:** RETROSPECTIVE 指出"跨 run 创意去重"为 Remaining Gap

---

## 改动: 新命令 `evoscientist runs similar`

### 功能

读取所有 run 的 `crystallized-methods.md`，提取方法名 + 描述，用 TF-IDF 余弦相似度检测跨 run 重复创意。

### 格式支持

| 格式 | 示例 | 适用 run |
|------|------|---------|
| Format A (V3+) | `### ✅ METHOD 3: SAB` | loop-p2-r3, loop-p2-r1 |
| Format B (早期) | `### Idea 2: GBAE` + `**Status:** ✅ **SURVIVED**` | loop-test-r3_2 |

### 输出

```
Cross-Run Method Similarity  (18 survived methods across 3 runs, threshold=0.35)

No pairs above threshold 0.35.  (Try --threshold 0.2 for a wider net)
```

```
$ runs similar --threshold 0.2
  Sim  Run A       Method A              Run B           Method B
 0.24  loop-p2-r3  Dual-Quantization KV  loop-test-r3_2  HybridKV — Per-channel Keys...
 0.21  loop-p2-r3  Eviction-Aware...     loop-test-r3_2  GBAE — Graph-Betweenness...
```

### 配色规则

- 红色 ≥ 0.65：极可能重复
- 黄色 ≥ 0.50：高度相关
- 白色 ≥ threshold：相似

### 参数

```bash
evoscientist runs similar                     # threshold 0.35（默认）
evoscientist runs similar --threshold 0.5    # 更严格
evoscientist runs similar --all-methods       # 包括 killed ideas
evoscientist runs similar --top 50            # 显示更多对
```

---

## 历史数据洞察

- 当前 18 个存活方法来自 3 个 run（loop-p2-r3、loop-p2-r1、loop-test-r3_2）
- 阈值 0.35 下无重复对：各 run 方向差异较大（SSM/长上下文 vs KV 压缩）
- 阈值 0.2 下发现 2 对：DQKV ↔ HybridKV（量化相关），EAPT ↔ GBAE（eviction 相关）
- 其余 run 的 crystallized-methods.md 格式不同（未被解析）或方法数量极少

---

## 下一轮方向 (V39)

候选：
- 终止 loop，等用户回来（已 38 轮）
- 更新 `runs --help` 列出 `similar` 命令（V19 添加了命令列表）
- 扩展 Format B 支持：检测更多早期 run 格式
- RETROSPECTIVE + CHANGELOG 更新到 V38
