# Loop V12: Phase Tracking — Agent Reports Actual Phase to `.run-status.json`

**日期:** 2026-04-18
**触发:** V11 之后 — Phase 推断依赖 artifact 文件名，有延迟且不精确

---

## 问题背景

V9/V10 的 `get_run_status()` 通过扫描 `artifacts/` 文件名推断当前 Phase：
- 如果存在 `critic-1.md` → 推断 "Phase 3"
- 如果存在 `summary.md` → 推断 "Phase 4"

问题：
1. **延迟**：只有在 Phase 完成并生成 artifact 后才能推断
2. **不精确**：在 Phase 内部（比如正在搜索论文时），Phase 显示为上一个 Phase
3. **无法推断子阶段**：Phase 3.5 有 4 个独立专家调用，无法知道当前进行到哪个专家

---

## 实现方案

### 新工具: `tools.run_inspector.report_phase(phase)`

```python
@tool
def report_phase(phase: str) -> str:
    """Call this at the start of each Phase to update .run-status.json."""
    status_path = _active_workspace / ".run-status.json"
    data = json.loads(status_path.read_text()) if status_path.exists() else {}
    data["current_phase"] = phase
    data["phase_updated_at"] = now
    status_path.write_text(json.dumps(data, indent=2))
    return f"Phase reported: {phase}"
```

使用 `paths._active_workspace`（由 `create_cli_agent()` 的 `set_active_workspace()` 设置），不需要参数。

### 注册到主 agent

在 `EvoScientist.py` 的 `_build_base_kwargs()` 和 `load_mcp_and_build_kwargs()` 中：

```python
base_tools = [think_tool, skill_manager, report_phase]
```

### 指令更新

在 `skills/deep-survey/SKILL.md` 的 Supervisor Note Protocol 章节（每个 Phase 之前检查的地方）：
```
1. Call report_phase("Phase N") — updates .run-status.json with current phase
2. Read supervisor-note.md ...
```

在 `prompts.py` 的 Supervisor Note Protocol 章节同样更新。

### `get_run_status()` 优先级

```python
explicit_phase = run_status_json.get("current_phase", "")
phase = explicit_phase or _infer_phase([a["path"] for a in artifact_files])
```

显式 `current_phase`（由 agent 报告）优先于 artifact 推断。

---

## 效果

运行中的 run 状态：
```json
{
  "status": "running",
  "run_name": "kv-cache-v3",
  "started_at": "2026-04-18 12:00:00",
  "pid": 12345,
  "current_phase": "Phase 3.5",
  "phase_updated_at": "2026-04-18 13:45:22"
}
```

`evoscientist supervise kv-cache-v3` 现在显示：
```
Run: kv-cache-v3  ● RUNNING  started 2026-04-18 12:00:00
Phase: Phase 3.5  (reported at 13:45:22)
```

而不是根据 artifact 推断的 "Phase 3"（可能比实际落后一个阶段）。

---

## 下一轮方向 (V13)

考虑以下方向：
- `evoscientist runs diff <run1> <run2>` — 对比两个 run 的 idea list / summary
- 改进 `runs report` — 添加 table of contents，按话题/状态分组
- expert panel 投票结果可视化 — 统计各专家的 ACCEPT/MINOR_REVISE/REVISE/REJECT 分布
