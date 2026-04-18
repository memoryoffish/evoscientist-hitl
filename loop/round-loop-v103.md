# Loop V103: runs suggest — Pipeline Health section

**日期:** 2026-04-18
**触发:** `runs suggest` 只分析 topic/method/gap，但没有利用 V91-V101 新增的漏斗数据。将 `_collect_funnel` 的 portfolio 聚合分析接入 `runs suggest`，形成 "Pipeline Health" 诊断板块。

---

## 改动

### `EvoScientist/cli/commands.py` — `runs_suggest`

新增 **Section 5: Pipeline Health** 紧接在 gap-map 分析之后（Summary recommendation 之前）：

```
5. Pipeline Health
   ⚠  Crystallizer kill rate is 18% (target ≥30%) — Prior Art Vicinity check may be skipped
   ✓  Prior Art drops 12% of sketches ✓
   ✓  Phase 3 entry ≤8 per run ✓ (V95 GATE respected)
   ⚠  2 run(s) missing killed-ideas.md — kill audit trail incomplete (required by V93)
```

检测逻辑：

| Check | 触发条件 | 警告内容 |
|-------|----------|----------|
| Crystallizer kill rate | < 30% | 提醒检查 Prior Art Vicinity check (V89) |
| PA drop rate | = 0 且 sketches > 5 | 提醒执行 V89 arXiv 搜索 |
| Phase 3 entry > 8 | 任何 run | V95 GATE 未执行 |
| killed-ideas.md missing | 任何 run | V93 要求的 kill audit trail 缺失 |

数据来源：`_collect_funnel(art_dir)` 聚合所有有 artifacts 的 runs，与 `runs funnel --all` 使用相同数据。

---

## 效果

```bash
evoscientist runs suggest
```

现在同时提供：
1. **Underexplored Topics** (topic coverage gaps)
2. **Low PASS Rate Topics** (quality gaps)
3. **Method Category Gaps** (method diversity)
4. **High-Value Gaps** (gap-map.md cross-run mentions)
5. **Pipeline Health** (funnel diagnostics — 新增)

关闭了 analytics → action 的闭环：`runs trend` 和 `runs funnel --all` 揭示问题，`runs suggest` 现在同时给出方向建议和流程改进建议。
