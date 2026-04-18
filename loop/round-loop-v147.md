# Loop V147: supervisor-mcp provider——让 Claude Code 通过 MCP 成为 EvoScientist 的 agent

**日期:** 2026-04-18
**触发:** 用户："让 `.env` 里面的各个专家都可能通过 MCP 成为你，然后这样子我们不就可以真正实现你也进去了吗"

V146 暴露的是"从 Claude Code 外部操作 pipeline"的接口。用户想要的是更深一层——**让 pipeline 内部某个 agent（比如 Expert D）的 LLM 推理直接由 Claude Code 生成**，不只是 supervise。

---

## 架构

```
pipeline agent (provider=supervisor-mcp)
  → MCPSupervisorChatModel._generate(messages)
  → supervisor_queue.push_request() [blocks on threading.Event]
  ← answer_supervisor_request(id, content) [from MCP client]
  ← AIMessage(content)
```

---

## 改动

1. `EvoScientist/mcp_server/supervisor_queue.py`（新）— threading queue，file backing
2. `EvoScientist/llm/mcp_supervisor_chat.py`（新）— `MCPSupervisorChatModel(BaseChatModel)`
3. `EvoScientist/llm/models.py` — `provider="supervisor-mcp"` 短路直接返回 MCPSupervisorChatModel
4. `EvoScientist/mcp_server/server.py` — 4 个新 MCP 工具（pending/get/answer/cancel）
5. `.env.example` — 配置示例

---

## 端到端验证（in-process）

```python
model = build_supervisor_mcp_chat_model(agent_name='expert-d', timeout_sec=15)
# pipeline 侧线程里 invoke → 阻塞
# supervisor 侧 list_pending → get_request → answer_request
# pipeline 拿到 AIMessage(content=supervisor 的回答)
```

✅ 闭环完整。watermark + event 机制正确。

---

## V148 后续

当前 in-process only。跨进程 HTTP bridge 留给 V148。

---

## 用法

```bash
# .env
EVOSCIENTIST_AGENT_EXPERT_D_MODEL=claude
EVOSCIENTIST_AGENT_EXPERT_D_PROVIDER=supervisor-mcp

# Claude Code
claude mcp add --transport http evoscientist-hitl http://127.0.0.1:8765/mcp
# 然后在对话里调 pending_supervisor_requests / get_supervisor_request / answer_supervisor_request
```
