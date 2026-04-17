# Loop V9: Run Lifecycle Status Tracking

**日期:** 2026-04-18
**触发:** V8 之后 — `runs list` 无法区分正在运行的 run 和已完成的 run

---

## 问题背景

V7 的 `runs list` 和 V5 的 `supervise` 都只能从 artifact 文件名推断阶段，无法知道 run 的生命周期状态：

- 是否正在运行（进程存活）？
- 是否正常完成？
- 是否因错误失败？

这对 supervisor agent 尤其重要——它需要知道是否需要干预（failed），是否可以结束监控（completed）。

---

## 实现方案

### `cli/agent.write_run_status(workspace_dir, status, **extra)`

```python
def write_run_status(workspace_dir: str, status: str, **extra) -> None:
    # 写入 {workspace_dir}/.run-status.json
    # status ∈ {"running", "completed", "failed"}
    # 首次写入（running）包含 started_at + pid
    # 后续写入（completed/failed）保留原字段并添加 ended_at
```

示例文件内容（运行中）：
```json
{"status": "running", "run_name": "kv-cache-v3", "started_at": "2026-04-18 12:00:00", "pid": 12345}
```

示例文件内容（完成后）：
```json
{"status": "completed", "run_name": "kv-cache-v3", "started_at": "2026-04-18 12:00:00", "pid": 12345, "ended_at": "2026-04-18 14:22:11"}
```

### 集成到 `setup_run_log_file()` / `teardown_run_log_file()`

```python
# setup_run_log_file() 末尾：
write_run_status(workspace_dir, "running", run_name=run_name)

# teardown_run_log_file(workspace_dir, failed=False):
write_run_status(workspace_dir, "failed" if failed else "completed")
```

`teardown_run_log_file` 现在接收 `workspace_dir` 和 `failed` 参数。

`commands.py` 的 `finally` 块：
```python
_run_failed = False
try:
    ...
except Exception:
    _run_failed = True
    raise
finally:
    if effective_mode == "run":
        teardown_run_log_file(workspace_dir=workspace_dir, failed=_run_failed)
```

### `tools/run_inspector.py` 更新

- `_read_run_status_json(run_dir)` — 读取 `.run-status.json`，失败返回 `{}`
- `list_runs()` — 新增 `run_status`, `started_at`, `ended_at` 字段
- `get_run_status()` — 新增 `run_status`, `started_at`, `ended_at`, `pid` 字段

### `commands.py` — `runs list` 新增 Status 列

```
┃ Run    ┃ Status    ┃ Phase      ┃ Age  ┃ ...
┡━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━╇━━━━━━
│ kv-v3  │ running   │ Phase 3.5  │ 2m ago
│ kv-v2  │ completed │ Phase 4.5  │ 3h ago
│ kv-v1  │ failed    │ Phase 2    │ 1d ago
```

颜色：running=green, completed=cyan, failed=red, unknown=dim

### `commands.py` — `supervise --watch` 改进

1. 修复 `time.sleep(30)` → `await asyncio.sleep(10)`（轮询间隔从 30s 降到 10s）
2. 自动停止：当 run_status 变为 `completed` 或 `failed` 时退出 watch 循环
3. 状态显示增加颜色徽标和时间戳：

```
Run: kv-cache-v3  ● RUNNING  started 2026-04-18 12:00:00
Phase: Phase 3.5
```

---

## 结果

```
runs/X/
├── artifacts/
├── session.db
├── .skills/
├── log.txt             ← V8
└── .run-status.json    ← V9 新增
    {"status": "completed", "run_name": "...", "started_at": "...", "ended_at": "..."}
```

supervisor agent 现在可以精确判断：
- `run_status == "running"` → run 正在进行中，可能需要干预
- `run_status == "completed"` → run 正常结束，任务完成
- `run_status == "failed"` → run 异常退出，需要查看 log.txt
- `run_status == "unknown"` → 旧 run（V9 之前创建），从 artifacts 推断

---

## 下一轮方向 (V10)

- `pid` 活跃性检查：`run_status == "running"` 但 `pid` 进程不存在 → 推断为 `crashed`
- `evoscientist runs report` — 跨 run 汇总所有 summary.md 生成研究概览
