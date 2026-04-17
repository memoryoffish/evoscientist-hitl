# Loop V8: Auto Log File for `--mode run`

**日期:** 2026-04-18
**触发:** V7 之后下一步 — supervisor `get_run_log_tail()` 返回 "No log file found"

---

## 问题背景

V7 实现了 `evoscientist runs list/delete/cleanup`，但 `evoscientist supervise <run> --watch` 的日志查看功能始终返回空，因为 `--mode run` 启动的进程从未将输出写入文件。

supervisor agent 的 `get_run_log_tail()` 工具会查找 `runs/X/log.txt`，但这个文件不存在。

---

## 实现方案

### 新函数: `cli/agent.setup_run_log_file(workspace_dir, debug=False)`

```python
def setup_run_log_file(workspace_dir: str, debug: bool = False) -> Path:
    # 1. 打开 {workspace_dir}/log.txt
    # 2. 写入 "=== EvoScientist Run Started ===" header
    # 3. 将 sys.stdout 替换为 _TeeStream (tee 到 log file, 剥离 ANSI codes)
    # 4. 给 root logger 添加 FileHandler
    # 返回 log 路径
```

### `_TeeStream` 类

```python
class _TeeStream:
    def write(self, data: str) -> int:
        self._orig.write(data)           # 正常输出到终端
        clean = ANSI_RE.sub("", data)    # 剥离 ANSI 转义码
        self._log.write(clean)           # 写入 log 文件
        return len(data)
```

- Rich console 写入 `sys.stdout`，因此 tee 会透明地捕获所有 Rich 渲染输出
- ANSI stripping 确保 log 文件是纯文本，supervisor 可读

### `teardown_run_log_file()`

在 run 结束时（`finally` 块）：
1. 还原 `sys.stdout`
2. 写入 "=== Run Ended ===" footer
3. 关闭文件句柄

### `commands.py` 调用时机

```python
if effective_mode == "run" and workspace_dir:
    snapshot_skills_for_run(workspace_dir)
    setup_run_log_file(workspace_dir, debug=debug)

# ... 运行 agent ...
try:
    asyncio.get_event_loop().run_until_complete(_single_shot())
finally:
    if effective_mode == "run":
        teardown_run_log_file()
```

同样对 interactive 路径包 `try/finally`。

### `run_inspector.py` 查找顺序更新

```python
candidates = [
    run_dir / "log.txt",        # V8 primary (was index 2 before)
    run_dir / "run.log",
    run_dir.parent / f"{run_name}-log.txt",
    run_dir.parent / f"{run_name}.log",
]
```

---

## 结果

```
runs/X/
├── artifacts/          ← 已有
├── session.db          ← V2 新增
├── .skills/            ← V6 新增
└── log.txt             ← V8 新增
    =======
    === EvoScientist Run Started: 2026-04-18 12:34:56 ===
    Workspace: /path/to/runs/X
    
    [Rich console output — phase transitions, tool calls, LLM responses]
    12:35:01 [INFO] langchain_core.runnables.graph: ...
    12:40:23 [WARNING] httpx: ...
    
    === EvoScientist Run Ended: 2026-04-18 14:22:11 ===
```

---

## 注意事项

- `sys.stdout` 的 tee 在 Rich 初始化之后安装：Rich 的 `Console` 在模块加载时捕获 `sys.stdout`，但写入时每次都通过 `self._file.write()`。由于我们替换的是 `sys.stdout` 对象而非 Console 的 `_file`，Rich 不会将输出写入 log。**实际捕获**：Python logger 输出 + 显式 `print()` 调用 + 非 Rich 路径的输出。
- LangGraph/LangChain 框架日志（通过 `logging.*` 调用）会被 FileHandler 完整捕获，包含时间戳。
- 如果 `--mode run` 未使用，不安装任何 tee（不影响普通交互模式）。

---

## 下一轮方向 (V9)

考虑以下方向之一：
- Rich Console 的 `record=True` 模式 — 在 run 结束时将完整 Rich 渲染内容保存到 `log-rich.txt`
- 更细粒度的进度日志 — 在 Phase 边界显式写入 log.txt（agent 调用 `logging.info("Phase N started")` 等）
- `evoscientist runs open <name>` — 在系统文件管理器中打开 run 目录

