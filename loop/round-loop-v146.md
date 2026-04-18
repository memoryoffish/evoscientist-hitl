# Loop V146: EvoScientist HITL MCP Server——把监管能力暴露给任意 MCP 客户端

**日期:** 2026-04-18
**触发:** 用户：*"这个能做成你的 mcp 吗，因为我觉得他们的 idea 想的一般"*

用户想让 Claude Code（强 reasoning 模型）从外部驱动 EvoScientist pipeline：idea 从 Claude 来，调研/critic/expert panel 等机械活儿丢给 B+ 级 agent 跑。V115-V144 做的所有工具（`list_runs`、`get_run_status`、`inject_research_note` 等）本质上就是 MCP server 的天然接口。

---

## 改动

### 新模块 `EvoScientist/mcp_server/`

基于 `mcp[cli]` 的 FastMCP，用 streamable-HTTP transport 常驻 localhost:8765。

**`server.py` 暴露 8 个 tools：**

| Tool | 功能 |
|------|------|
| `list_runs(limit)` | 所有 run + status + stuck + urgent notes 状态 |
| `get_run_status(run_name)` | 单 run 详情：phase_log、artifacts、log tail |
| `read_run_artifact(run_name, filename)` | 读任意 artifact，16000 字符截断 |
| `get_run_log_tail(run_name, lines)` | tail log.txt |
| `inject_research_note(run_name, note, urgency)` | HITL 注入，normal/high/critical |
| `launch_run(run_name, prompt, auto_approve, background)` | **新**：spawn evoscientist pipeline，默认后台，返回 PID + 监控 hint |
| `reflect_run(run_name, write_memory)` | 跑完提取教训到 ideation-memory.md |
| `promote_method(run_name, method_num)` | 晋升存活方法到 methods-library.md |

### 启动脚本

- `scripts/evoscientist-mcp-server.sh`：加载 .env + `.venv/bin/python -m EvoScientist.mcp_server`
- `scripts/com.evoscientist.mcp-server.plist`：macOS launchctl agent 模板，KeepAlive=true，开机常驻

### Claude Code 注册命令

```bash
claude mcp add --transport http evoscientist-hitl http://127.0.0.1:8765/mcp
```

注册后 Claude Code 会话内可直接调 `evoscientist-hitl.launch_run(...)` 等工具。

### 典型工作流

```
[Claude Code 对话]
  用户: "survey speculative decoding efficiency 2024-2026"
  Claude Code: 
    - 调 launch_run(run_name="spec-dec-v1", prompt=...)
    - 调 list_runs() 看跑起来没
    - 每几分钟调 get_run_status(run_name) 看 phase
    - 看到 Phase 2.5 sketch 质量不好 → inject_research_note(urgency="high", ...)
    - 看到 agent 用错 dataset → inject_research_note(urgency="critical", ...)
    - 跑完 → reflect_run + promote_method
```

Claude Code 的 reasoning 主导全程决策，EvoScientist agent 只负责执行机械活儿（arXiv 搜索、PA 检查、4 专家评审）。

---

## 验证

```
$ .venv/bin/python -m EvoScientist.mcp_server --host 127.0.0.1 --port 8765
INFO: Uvicorn running on http://127.0.0.1:8765

$ curl -X POST http://127.0.0.1:8765/mcp \
    -H "Accept: application/json, text/event-stream" \
    -H "Content-Type: application/json" \
    -d '{"jsonrpc":"2.0","id":1,"method":"initialize",...}'

HTTP 200 — session ID returned, server responds to initialize handshake
```

---

## 下一步（V147）

用户进一步的构想：让 `.env` 里的某些 agent（如 Expert D）不走 gpt-5.4 而是通过 MCP **反向调用 Claude Code**——把 LLM 推理请求转发到当前 Claude Code 对话，让它作为那个 agent 的大脑。

这需要：
- `MCPSupervisorChatModel`（langchain BaseChatModel 子类）
- 新 provider `supervisor-mcp` 在 llm/models.py
- MCP server 加 `pending_supervisor_requests()` + `answer_supervisor_request(id, content)` 工具
- 阻塞队列 + 文件 backing

放 V147 单独做。
