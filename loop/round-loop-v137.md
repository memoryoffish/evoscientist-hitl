# Loop V137: supervisor-agent 工具注册——HITL 交互从配置到能跑

**日期:** 2026-04-18
**触发:** V135/V136 修完工具端隔阂后，真正的大问题浮出：每次启动 pipeline 都有 5 条 warning：

```
⚠️ Warning: Subagent 'supervisor-agent': tool 'list_runs' not in registry, skipping
⚠️ Warning: Subagent 'supervisor-agent': tool 'get_run_status' not in registry, skipping
⚠️ Warning: Subagent 'supervisor-agent': tool 'read_run_artifact' not in registry, skipping
⚠️ Warning: Subagent 'supervisor-agent': tool 'inject_research_note' not in registry, skipping
⚠️ Warning: Subagent 'supervisor-agent': tool 'get_run_log_tail' not in registry, skipping
```

5 个工具在 `subagent.yaml:919` 里声明、在 `run_inspector.py` 里实现、在 `tools/__init__.py` 里 re-export，但 `EvoScientist.py` 的 `tool_registry` dict **没加它们**——load_subagents 按 key 查找时全部报 "not in registry, skipping"，supervisor-agent 启动后手无寸铁（只有 `think_tool`）。

这解释了为什么 V115 设计了 supervisor-agent 但"缺少实时用户交互模型"的问题一直没解决：交互 agent 根本不能交互。

---

## 改动（`EvoScientist/EvoScientist.py`）

两处 `tool_registry`（`_build_base_kwargs` + `load_mcp_and_build_kwargs`）都加上 5 个工具：

```python
from .tools import (
    ...
    get_run_log_tail,
    get_run_status,
    inject_research_note,
    list_runs,
    read_run_artifact,
    ...
)

tool_registry = {
    ...
    # Run inspector tools — used by supervisor-agent for HITL visibility
    "list_runs": list_runs,
    "get_run_status": get_run_status,
    "read_run_artifact": read_run_artifact,
    "inject_research_note": inject_research_note,
    "get_run_log_tail": get_run_log_tail,
}
```

---

## 验证

### 启动时 warning 消失
```
Before V137:  5 条 "tool ... not in registry, skipping"
After V137:   Loading agent... Thread: ... Workspace: ... (无 warning)
```

### Python 直调工具——5/5 全部正常
```python
>>> list_runs.invoke({'limit': 3})
[{'run_name': 'long-video-efficiency_2', 'phase': 'Phase 4', 'run_status': 'completed', ...}, ...]

>>> get_run_status.invoke({'run_name': 'long-video-efficiency_2'})
{'run_status': 'completed', 'phase': 'Phase 4', 'artifact_files': [22 files], ...}

>>> read_run_artifact.invoke({'run_name': 'long-video-efficiency_2', 'filename': 'summary.md'})
"# Long Video Understanding Efficiency — Survey Summary\n\n**Date**: 2026-04-18..."

>>> get_run_log_tail.invoke({'run_name': 'long-video-efficiency_2', 'lines': 5})
"Log: .../log.txt\n---\n..."

>>> inject_research_note.invoke({'run_name': 'long-video-efficiency_2', 'note': 'Check arXiv:2604.15237'})
"Note injected to .../supervisor-note.md. The research agent will see it on next context load."
```

Note 追加到 supervisor-note.md（时间戳分隔符）：
```markdown
# Supervisor Notes for run: long-video-efficiency_2

---
## Supervisor Note — 2026-04-18 06:50 UTC

Check out arXiv:2604.15237 (StreamCacheVGGT) for a closer prior-art match for SESC. ...
```

---

## 意义

三个修复（V135 reflect parser + V136 runs check/promote + V137 supervisor 工具注册）合起来完成了 HITL loop 的闭环：

1. **主 agent 跑 research pipeline** 产出 killed-ideas.md `## Crystallizer Kills` 节（V133）
2. **runs reflect** 读完所有 kill section，写入 ideation-memory.md（V135）
3. **runs promote** 晋升存活方法到 methods-library.md（V136）
4. **supervisor-agent** 用 list_runs/get_run_status 监控进度、用 read_run_artifact 读中间产物、用 inject_research_note 把人类建议注入到 supervisor-note.md——主 agent 下次读 context 时看到（V137）

V137 只是把工具登记到 registry，但意义在于整个 HITL 设计从"config 存在但不 work"变成了"能真正 work"。

下一轮要验证：实际启动 supervisor-agent 让 LLM 调这些工具完成一次交互（不只是直接 Python 调）。
