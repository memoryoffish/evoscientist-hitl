# Loop V24: `evoscientist runs check --all` — Cross-Run Compliance Matrix

**日期:** 2026-04-18
**触发:** V23 只支持单 run 检查，需要批量查看所有 run 的合规矩阵

---

## 实现

扩展 `evoscientist runs check`，增加 `--all`（无 run 参数时自动触发）：

```bash
evoscientist runs check --all     # 跨 run 矩阵
evoscientist runs check           # 同上（无参数默认批量）
```

### 输出矩阵

```
                    Pipeline Completeness — All Runs
┃ Run              ┃ Pass ┃ L1 ┃ T ┃ L2 ┃ Gap ┃ Sk ┃ Xtal ┃ Crit ┃ ... ┃
│ kv-routing-v1   │ 15/16 │ ✓ │ ✓ │ ✓  │ ✓   │ ✓  │ ✓    │ ✓    │ ... │
│ loop-p2-r3      │ 13/16 │ ✓ │ ✓ │ ✓  │ ✓   │ ✓  │ ✓    │ ✓    │ ... │
```

列: L1(landscape) T(trend) L2(deep-analysis) Gap(gap-map) Sk(sketches) Xtal(crystallized)
     Crit(critic) Iter(iterations) Kill(killed-ideas) Panel(expert-panel)
     ReRv(re-review) Sum(summary) Rep(report) Plain(summary-plain⭐) ZH ZHpl

图例：✓ = 存在，✗ = 缺失(mandatory)，· = 可选但缺失，空白 = optional N/A

---

## 重构

将 `_build_checks(topic_dir)` 提取为内部函数，同时被单 run 和批量模式调用。
避免代码重复；两个模式共享相同的检查逻辑。

---

## 验证结果（26 个历史 run 扫描）

关键发现：
- `loop-p2-r3`: 13/16 — 缺 re-review + summary-plain.md
- `kv-routing-v1`: 15/16 — 只缺 re-review
- `val-kvcache-v3`: 15+/16 — 最完整的 run（有 re-review）
- `loop-p2-r2b`, `loop-test-r3_1`: 多项缺失（早期失败的 run）
- `explainer-kv_1`: 有 summary-plain.md 但缺 crystallized（explainer 测试 run，非完整流程）

系统性规律：
- 所有测试 val-* run 完整度最高（专门用于验证）
- 早期 loop-test-* run 普遍缺 re-review（Phase 3.5 re-review 是后加的）
- summary-plain.md 从 v7 版本后才稳定出现

---

## 下一轮方向 (V25)

- 终止 loop，写 V25 总结报告（V1-V24 全景回顾）
- 或者：`evoscientist runs check` 集成到 `status` 命令（显示 pass/fail 摘要）
- 或者：改进 matrix 表格格式（当前终端宽度不够，列头被截断）
