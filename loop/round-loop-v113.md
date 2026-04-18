# Loop V113: runs funnel — health warnings for sketch count and Phase 3 entry cap

**日期:** 2026-04-18
**触发:** `runs funnel` 展示数据但不解读。关键阈值（Phase 2.5 sketch 目标 15-20，Phase 3 entry cap ≤8）在数据中可见但用户需要自己记住规则。V113 在 funnel 输出底部添加可操作的 warning 行。

---

## 改动

### `EvoScientist/cli/commands.py` — `runs_funnel` 单 run 输出

在 overall survival rate 和 PA pre-filter 之后（`console.print()` 之前）新增三个条件 warning：

```python
# V113: Funnel health warnings
if total_sketches > 0 and total_sketches < 10:
    print("⚠ Only N sketches — target is 15-20 (V85). Too few to reach ≥30% kill rate with meaningful survivors.")
if phase3_in > 8:
    print("⚠ Phase 3 entry = N ideas (> 8 cap). V95 Phase 3 GATE may not have been applied.")
if total_sketches >= 10 and pa_k == 0 and total_sketches > 5:
    print("Tip: Run V89 Prior Art Vicinity check to filter duplicates before Phase 3.")
```

| Condition | Warning |
|-----------|---------|
| `sketches < 10` | Too few sketches for meaningful kill rate (V85 target: 15-20) |
| `phase3_in > 8` | Phase 3 GATE (V95) may not have been applied |
| `pa_k == 0` and `sketches > 5` | Prior Art Vicinity check (V89) not recorded |

---

## 效果

前两个 warning 使用 `[yellow]⚠[/yellow]`（可操作问题）。
第三个使用 `[dim]Tip:[/dim]`（建议，不是错误）。

这些 warning 让 `runs funnel` 从纯数据展示升级为带诊断建议的工具，与 `runs suggest` Pipeline Health 章节形成层次互补：
- `runs funnel` → 单 run 即时警告  
- `runs suggest §5` → portfolio 级聚合诊断
