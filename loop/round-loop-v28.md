# Loop V28: Phase Timeline — Instrumentation + `runs timeline` Command

**日期:** 2026-04-18
**触发:** RETROSPECTIVE.md 剩余 gap — 无法追踪各 Phase 耗时

---

## 问题

`.run-status.json` 有 `current_phase` 和 `phase_updated_at`，但每次调用 `report_phase()` 都会覆盖，没有历史记录。
用户无法知道：Phase 3 花了多少时间？哪个 Phase 最慢？

---

## 实现

### 1. `tools/run_inspector.py` — report_phase 积累 phase_log

```python
log: list = data.get("phase_log", [])
log.append({"phase": phase, "started_at": now_str})
data["phase_log"] = log
```

每次 `report_phase("Phase 3")` 不再覆盖，而是追加到数组。

产出的 `.run-status.json` 格式：
```json
{
  "status": "completed",
  "current_phase": "Phase 5",
  "phase_log": [
    {"phase": "Phase 1", "started_at": "2026-04-18 10:00:00"},
    {"phase": "Phase 2", "started_at": "2026-04-18 10:12:00"},
    {"phase": "Phase 3", "started_at": "2026-04-18 10:28:00"},
    ...
  ]
}
```

### 2. `cli/commands.py` — `evoscientist runs timeline <run>`

```
$ evoscientist runs timeline my-run

Phase Timeline — my-run
┏━━┳━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━┓
┃# ┃ Phase                 ┃ Started at            ┃ Duration ┃
┡━━╇━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━┩
│ 1│ Phase 1               │ 2026-04-18 10:00:00   │ 12m 0s   │
│ 2│ Phase 2               │ 2026-04-18 10:12:00   │ 16m 0s   │
│ 3│ Phase 3               │ 2026-04-18 10:28:00   │ 45m 0s   │
│ 4│ Phase 3.5             │ 2026-04-18 11:13:00   │ 8m 0s    │
│ 5│ Phase 4               │ 2026-04-18 11:21:00   │ 5m 0s    │
│ 6│ Phase 5               │ 2026-04-18 11:26:00   │ 4m 0s    │

  Total run time: 1h 30m 0s
```

Duration = 下一个 Phase 开始时间 - 当前 Phase 开始时间（最后一个 Phase 用 `ended_at`）。

---

## 向后兼容

- 旧 run（无 `.run-status.json`）：`runs timeline` 显示 "requires a run started after V28"
- 现有 `report_phase` 行为：`current_phase` 和 `phase_updated_at` 照常写入，`phase_log` 是新增字段

---

## 验证

```bash
$ evoscientist runs timeline kv-routing-v1
No .run-status.json for kv-routing-v1.
Phase timeline requires a run started after V28.
# 正确：该 run 在 V28 之前创建
```

下一个新 run 将自动积累 `phase_log`。

---

## 下一轮方向 (V29)

候选：
- 跨 run idea 去重（embedding 或关键词相似度）
- `evoscientist init` 初始化向导改进
- 在 `supervise --watch` 里展示 timeline（实时 Phase 进度条）
- 改进 `status` 命令：显示 Phase 已耗时 (`phase_updated_at` → 距今多少分钟)
