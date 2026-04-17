# Loop V10: PID Liveness Check — Detect Crashed Runs

**日期:** 2026-04-18
**触发:** V9 之后 — `run_status == "running"` 但进程已死亡时状态永久卡住

---

## 问题背景

V9 写入 `.run-status.json` 中的 `pid` 字段，但 `teardown_run_log_file()` 依赖进程正常退出才会写入 `completed`/`failed`。如果进程被 `kill -9` 杀死、OOM 终止、或系统崩溃，状态永远是 `"running"`。

supervisor 看到 `run_status == "running"` 会以为 run 还在进行，实际上 run 已经死亡。

---

## 实现方案

### `tools/run_inspector._pid_alive(pid)`

```python
def _pid_alive(pid: int | None) -> bool:
    if pid is None:
        return False
    try:
        os.kill(pid, 0)  # signal 0 = probe only
        return True
    except (OSError, PermissionError):
        return False
```

### `_read_run_status_json()` 自动修复

每次读取 `.run-status.json` 时：

```python
if data.get("status") == "running" and not _pid_alive(data.get("pid")):
    data["status"] = "crashed"
    data["ended_at"] = now
    # 回写文件（幂等）
    status_path.write_text(json.dumps(data, indent=2))
```

- 只在 `status == "running"` 且 PID 不存活时触发
- 回写文件，后续读取直接看到 `crashed`（幂等）
- `os.kill(pid, 0)` 在 macOS/Linux 均有效；Windows 不支持但 `PermissionError` 被 catch

### `commands.py` 状态颜色更新

- `crashed` → red（与 `failed` 相同颜色）
- `supervise --watch` 在 `crashed` 时自动停止（与 `completed`/`failed` 一起）

---

## 状态机

```
           start
             │
             ▼
         [running]  ←── 进程启动时写入
             │
    ┌────────┴────────┐
    │                 │
正常退出          进程死亡
    │            (kill/OOM/crash)
    ▼                 │
[completed]       下次读取 .run-status.json
[failed]          _pid_alive() → False
                       │
                       ▼
                  [crashed]
```

---

## 局限性

- 跨机器：如果 run 在另一台机器上运行，PID 检查无意义（返回 False → 误判为 crashed）
- 进程 reuse：极罕见情况下，同一 PID 被新进程复用，导致误判为仍在运行
- 两种情况在单机单用户场景下概率极低，可接受

---

## 下一轮方向 (V11)

- `evoscientist runs report` — 跨 run 汇总研究结果（所有 summary.md）生成 RESULTS.md
- 或：`evoscientist runs open <name>` — 打开 run 目录（`open` / `xdg-open`）
