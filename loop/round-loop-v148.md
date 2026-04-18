# Loop V148: cross-process supervisor-mcp——HTTP bridge 让 pipeline 和 MCP server 分进程部署

**日期:** 2026-04-18
**触发:** V147 只验证了 in-process queue（pipeline 和 MCP server 同一 Python 进程）。真实部署是 MCP server 常驻 launchctl + pipeline 按需 spawn，需要跨进程桥接。

---

## 改动

### 1. `EvoScientist/mcp_server/server.py` — 3 个 Starlette 自定义路由

用 `@mcp.custom_route` 挂载在 FastMCP 自己的 app 上（端口共用）：

- `POST /queue/push` — pipeline 侧把 request 入队，返回 `{request_id}`
- `GET /queue/poll?request_id=X&wait_ms=5000` — 长轮询，200=已答 / 202=pending / 404=未知
- `GET /queue/health` — 心跳 `{ok, pending_requests, pending_responses}`

这些 REST 端点操作的是 V147 的同一 `_pending` dict，所以 MCP 工具（`pending_supervisor_requests`、`answer_supervisor_request`）和 REST `/queue/push`、`/queue/poll` 在**同一进程内共享状态**。

### 2. `EvoScientist/llm/mcp_supervisor_chat.py` — HTTP 分支

`MCPSupervisorChatModel._generate` / `_agenerate` 判断 `EVOSCIENTIST_SUPERVISOR_MCP_URL` env var：
- **有 URL**：走 `_http_push_and_wait(url, ...)` — httpx POST `/queue/push` 拿 rid，然后循环长轮询 `/queue/poll?wait_ms=5000` 直到 200 或 timeout
- **无 URL**：走 V147 的 in-process `supervisor_queue.push_request`

超时逻辑保持一致——`timeout_sec` 过后返回 fallback AIMessage。

### 3. 部署模式对比

| 模式 | 配置 | 场景 |
|------|------|------|
| In-process | 默认，不设 SUPERVISOR_MCP_URL | pipeline 启动时 embedded MCP server 在同进程，轻量测试 |
| Cross-process | `EVOSCIENTIST_SUPERVISOR_MCP_URL=http://127.0.0.1:8765` | MCP server 常驻 launchctl，pipeline 独立 spawn |

---

## 端到端验证（跨进程）

3 个 Python 进程配合：

- **进程 A**（MCP server 常驻）：`python -m EvoScientist.mcp_server --port 8765`
- **进程 B**（pipeline，PROVIDER=supervisor-mcp）：`model.invoke()` → HTTP POST `/queue/push` → 长轮询
- **进程 C**（模拟 Claude Code）：MCP JSON-RPC 调 `pending_supervisor_requests` → `answer_supervisor_request`

实测输出：
```
[CLAUDE] pending: 1 request(s)
  → id=09ebc91c-4ff agent=expert-d msgs=2
[CLAUDE] answered: None
[PIPE] got: CONFIRMED_NOVEL — no prior art for event-skeleton KV cache in 2024-2026 papers.
```

跨 Python 进程完整闭环 ✅。

---

## 完整架构（V146-V148）

```
Claude Code (或任意 MCP 客户端)
  · 监控: list_runs / get_run_status / read_run_artifact / get_run_log_tail
  · 干预: inject_research_note(urgency=normal|high|critical)
  · 生命: launch_run / reflect_run / promote_method
  · 扮演: pending_supervisor_requests / answer_supervisor_request
         │
         │  MCP HTTP JSON-RPC  /  REST bridge (port 8765)
         ▼
EvoScientist HITL MCP Server (FastMCP + Starlette)
  · in-memory supervisor_queue._pending dict
  · thread-safe push/answer/cancel
  · file-backed runs/supervisor-queue.json
         ▲                                    ▲
         │                                    │
  MCPSupervisorChatModel              MCPSupervisorChatModel
  (in-process, 默认)                  (HTTP bridge, V148)
         │                                    │
         ▼                                    ▼
  EvoScientist pipeline               EvoScientist pipeline
  (same process)                      (different process)
```

任何 agent 的 `PROVIDER=supervisor-mcp`，LLM 推理走上图链路——最终由 MCP 客户端（Claude Code）生成 response。
