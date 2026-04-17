# Loop V14: End-to-End Lifecycle Validation (V8–V13)

**日期:** 2026-04-18
**触发:** 多轮迭代后需要验证所有新功能的集成正确性

---

## 测试范围

对 V8–V13 新增的所有功能进行端到端集成测试：

| 功能 | 版本 | 测试内容 |
|------|------|---------|
| Auto log file | V8 | setup_run_log_file 创建 log.txt + Rich console tee |
| Run status JSON | V9 | write_run_status 写入 running/completed |
| PID crash detect | V10 | 死 PID → crashed 自动检测 |
| runs report | V11 | 多 run summary 聚合 (独立集成测试) |
| report_phase | V12 | agent 调用 report_phase 写入 current_phase |
| get_run_status phase priority | V12 | JSON current_phase 优先于 artifact 推断 |
| list_runs status | V9 | run_status 字段出现在 list 结果中 |
| runs diff | V13 | 两 run 对比 (独立通过 CLI 测试) |

## 测试结果（全通过）

```
=== V8-V13 Lifecycle Validation ===

[Test 1] Run lifecycle
  ✓ running status, pid=77956
  ✓ completed, ended_at=2026-04-18 05:18:28
  ✓ log.txt: 200 bytes

[Test 2] get_run_status — phase priority
  ✓ phase=Phase 3.5 (JSON priority over artifact inference)
  ✓ log_tail present: 199 chars

[Test 3] Crash detection
  ✓ dead PID → crashed

[Test 4] list_runs
  ✓ list_runs status: completed

=== ALL TESTS PASSED ===
```

---

## 关键集成行为验证

1. **setup_run_log_file → teardown**: 正确写入 header/footer，.run-status.json 完整保存 started_at + pid + ended_at
2. **report_phase → get_run_status**: current_phase 写入后能通过 get_run_status 读取，且优先于 artifact 文件名推断（即使 artifacts/ 下只有 summary.md 会推断 Phase 4，但 report_phase("Phase 3.5") 能正确覆盖）
3. **PID 死亡检测**: 9999999 这个不存在的 PID 导致 status 从 "running" 自动改写为 "crashed"，且持久化到文件
4. **list_runs 字段**: 新增的 run_status/started_at/ended_at 字段出现在 list 结果中

---

## 发现的 Bug（已修复于此轮）

无。所有测试首次运行即通过（除了测试脚本本身的一个 assertion key name 错误 `st['current_phase']` → `st['phase']`，与框架代码无关）。

---

## 下一轮方向 (V15)

现在核心隔离和监控功能已完整，考虑改善研究质量方面：
- expert panel verdict 可视化 / 统计
- idea 跨 run 追踪 — 同一 idea 在多个 run 中的演变
- 或者：EvoScientist 的 README / 用户文档更新以反映 V1-V13 新功能
