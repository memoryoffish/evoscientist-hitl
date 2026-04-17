# Loop V1: 框架隔离 + Supervisor Agent — 审计与方案

**日期:** 2026-04-18
**触发:** 用户指出两个结构性问题 + 自主迭代 loop

---

## 问题诊断

### 问题 1: 隔离性不足（只有 skill 级别，没有 run 级别）

**现状分析：**

| 组件 | 隔离状态 | 风险 |
|------|---------|------|
| Workspace/artifacts | ✅ 每个 `--mode run --name X` → `runs/X/` | 无问题 |
| Sessions DB | ❌ **全局** `~/.config/evoscientist/sessions.db` | 并发写冲突；所有 run 的 conversation history 堆在同一个 SQLite 文件 |
| Skills | ❌ 单一 `USER_SKILLS_DIR`，所有 run 共享 | SKILL.md 修改会影响正在跑的 run |
| Config globals | ⚠️ `_config`, `_chat_model` 模块级全局变量 | 同进程多 session 重用；一般不是问题 |
| MCP tools cache | ⚠️ 全局 `_MCP_TOOLS_CACHE_*` | 同进程配置变更不能生效 |

**最严重的问题：`sessions.db` 是全局的。**

代码路径：
```python
# sessions.py line 42-46
def get_db_path() -> Path:
    db_dir = Path.home() / ".config" / "evoscientist"
    db_dir.mkdir(parents=True, exist_ok=True)
    return db_dir / "sessions.db"
```

当两个 `evoscientist --mode run` 并发执行时，它们共享同一个 SQLite WAL 文件。SQLite WAL 模式下并发读没问题，但并发写（两个 agent 同时写 checkpoints）会导致锁等待，严重时写失败。

**Skills 共享的风险：** 如果用户在 run A 进行时修改了 `SKILL.md`，run B（刚好要用到该 skill）会读到修改后的版本——这不是预期的行为。应该在 run 启动时 snapshot skills。

### 问题 2: 缺少 Supervisor/Interaction Agent

**现状：**
- `ask_user` 中间件存在，但是单向的（agent → 用户问问题）
- 没有办法让用户主动 push 消息到正在运行的 research session
- 没有办法实时监控 run 进度并注入反馈

**用户想要的功能：**
1. 实时查看 run 进度（当前在哪个 Phase、已产出什么文件）
2. 向正在运行的 research 注入中间引导（"方向偏了，聚焦 X"）
3. 有工具层面的 access（不只是看，能真正操作）

---

## 本轮改动方案

### R1（当前轮）: Per-Run Session DB 隔离

**改动文件：** `EvoScientist/sessions.py`, `EvoScientist/cli/commands.py`

**方案：**
- `get_db_path(workspace_dir=None)` — 新增 workspace_dir 参数
- 当 workspace_dir 非空时，使用 `{workspace_dir}/session.db`（run 级别隔离）
- 当 workspace_dir 为空时，保持原有 `~/.config/evoscientist/sessions.db`（daemon 模式兼容）
- `get_checkpointer(workspace_dir=None)` 同样透传
- `commands.py` 在 `--mode run` 时将 `workspace_dir` 传给 checkpointer

### R2（下一轮）: Supervisor Agent 工具层

**新文件：** `EvoScientist/tools/run_inspector.py`

工具清单：
- `list_runs()` — 列出所有 runs，按修改时间排序
- `get_run_status(run_name)` — 读取 run 目录结构，推断当前 Phase
- `read_run_artifact(run_name, filename)` — 读取指定 artifact 文件内容
- `inject_research_note(run_name, note)` — 写 `supervisor-note.md` 到 run workspace，agent 下次读 context 时能看到
- `get_run_log_tail(run_name, lines=50)` — 读取 run log 最后 N 行

新 subagent.yaml 条目：`supervisor-agent` — 有以上工具，可以在另一个终端启动来监控正在进行的 run。

### R3（再下一轮）: Skill Snapshot 隔离

每个 `--mode run` 启动时，将当前 `USER_SKILLS_DIR` 的内容 snapshot 到 `runs/X/.skills/`，并将 `USER_SKILLS_DIR` 临时指向该 snapshot。这样 run 中途的 skill 修改不会影响当前 run。

---

## 当前轮实施记录

见下方 git commit。
