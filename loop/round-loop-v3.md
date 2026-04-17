# Loop V3: Supervisor Agent — 实时监控与注入引导

**日期:** 2026-04-18
**触发:** R2 计划 — 让用户可以在另一个终端实时查看 run 进度并注入引导

---

## 问题背景

原有框架完全无法在 run 进行中与用户交互：
- 没有办法实时查看 run 在哪个 Phase
- 没有办法向正在运行的 research session 注入引导
- 用户必须等 run 跑完才能看到结果

---

## 实现方案

### 新文件: `EvoScientist/tools/run_inspector.py`

5 个工具，提供 read-mostly 的 run 可见性：

| 工具 | 功能 |
|------|------|
| `list_runs()` | 列出所有 runs，按修改时间排序，显示当前 Phase |
| `get_run_status(run_name)` | 详细状态：Phase 推断、artifact 文件列表、日志末尾 |
| `read_run_artifact(run_name, filename)` | 读取指定 artifact 文件内容（最多 8000 字）|
| `inject_research_note(run_name, note)` | 写 supervisor-note.md 到 run workspace |
| `get_run_log_tail(run_name, lines=50)` | 读取 run 日志最后 N 行 |

**Phase 推断逻辑:** 根据 artifact 文件名关键词自动推断当前 Phase：
- `translation` → Phase 5
- `summary-plain` / `explainer` → Phase 4.5
- `summary.md` / `report.md` → Phase 4
- `expert-panel-review` → Phase 3.5
- `critic-` / `crystalliz` → Phase 3
- 以此类推

**Supervisor Note 机制:**
- `inject_research_note()` 以追加模式写入 `{run_dir}/supervisor-note.md`
- 每次注入带时间戳 header
- 主 agent 在下次读 workspace context 时会看到这个文件
- 主 agent 不会看到历史轮次的 supervisor notes（已过时的文件不影响当前决策）

### 新 subagent: `supervisor-agent`

加入 `subagent.yaml`，携带所有 5 个 run_inspector 工具。
设计为在**另一个终端**启动，监控正在进行的 run：

```bash
# 终端 1: 跑 research
evoscientist run kv-cache-v2

# 终端 2: 监控
evoscientist chat
# 然后: 让 supervisor-agent 列出 runs 并查看进度
```

或者直接：
```bash
evoscientist run --name supervisor-session
# 在交互模式中: "用 supervisor-agent 看一下 kv-cache-v2 现在在哪个 Phase"
```

---

## 验证

```
$ uv run python -c "from EvoScientist.tools import list_runs; ..."
tools import OK

$ uv run python -c "... asyncio.run(list_runs.ainvoke({}))"
[{'run_name': 'kv-routing-v1', 'phase': 'Phase 4.5', ...}, ...]
```

---

## 局限性（记录在案）

- supervisor-note.md 只有在主 agent 下次读 workspace context 时才能看到（不是真正实时的）
- 主 agent 没有显式的"轮询 supervisor notes"机制，需要工作流本身支持
- 目前还没有 `evoscientist supervise <run-name>` 专属 CLI 命令（下一轮实现）

---

## 下一轮方向 (V4)

R3: 给 supervisor-note.md 添加显式支持：
- 在 SKILL.md 中添加"check for supervisor notes before each phase"指令
- 在 prompts.py 系统 prompt 中加入 supervisor note 检测逻辑
- 或者: `evoscientist supervise` CLI 命令，自动启动 supervisor-agent 并绑定到指定 run
