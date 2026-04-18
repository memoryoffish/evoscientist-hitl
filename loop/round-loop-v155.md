# Loop V155: Claude-as-questioner 端到端成功（唯一失败是外部 Anthropic 503）

**日期:** 2026-04-18

---

## 实验设置

- `.env`：`EVOSCIENTIST_AGENT_QUESTIONER_PROVIDER=supervisor-mcp`（其余 agent 保持 gpt-5.4 / custom-anthropic）
- `EVOSCIENTIST_SUPERVISOR_MCP_URL=http://127.0.0.1:8765`（HTTP bridge）
- `EVOSCIENTIST_SUPERVISOR_MCP_TIMEOUT=1800`
- 启动 `claude-questioner-v5`，话题：efficient diffusion sampling 2025-2026
- MCP server 常驻 `localhost:8765`

## 时序观察

| 时刻 | 事件 | 证据 |
|-----|------|-----|
| T=0:00 | pipeline 启动，Phase 1 | status=running |
| T≈10:00 | Phase 1 完成，landscape.md + landscape_v2.md 产出 | 2 个文件落盘 |
| T≈11:00 | Phase 2.5 开始 → 主 agent 调 task(subagent_type="questioner-agent") | phase 切到 "Phase 2.5" |
| T≈12:00 | questioner-agent subagent 初始化，第一次 LLM call → 路由到 MCPSupervisorChatModel → push 到 MCP queue | `pending_requests=1`, age=65s |
| T=12:05 | Claude Code（我）读 request，看到 11 篇 paper 的 observations + prior-art 约束 | `get_supervisor_request` 返回 4323-char user prompt |
| T=12:08 | 我写 8 个 TriAttention 问题链（12408 chars, 185 行），POST via `answer_supervisor_request` | `{'request_id': 'cb6b50fc-c7a', 'status': 'answered'}` |
| T=12:08+ | pipeline unblock，subagent 拿到 AIMessage(content=我的答案, model="claude-code-via-mcp") | heartbeat 更新 |
| T≈15:00 | Phase 3 Iteration 1 开始 | phase 切到 "Phase 3 — Iteration 1" |
| T≈17:00 | method-crystallizer-agent LLM call 失败 | `anthropic.InternalServerError: no available server` |
| T≈17:09 | pipeline status=failed | .run-status.json |

## 验证 Claude 的答案进入 pipeline

`session.db` 里搜索我写的 unique phrase：

```bash
$ strings runs/claude-questioner-v5/session.db | grep -c "MeanFlow's r"
18
$ strings runs/claude-questioner-v5/session.db | grep -A1 "MeanFlow's r" | head -3
### Q1: MeanFlow's r
t ratio
```

我的 Q1（MeanFlow r≠t ratio 问题）出现在 checkpoint DB 18 次——证明 Phase 2.5 subagent 的返回值被主 agent 接收，进入 langgraph 状态，又传给 Phase 3 crystallizer。

## 系统组件全绿

| 组件 | 状态 | 备注 |
|-----|------|-----|
| PhaseGate V151 | ✅ | 主 agent 没绕开，产出干净 |
| bind_tools V154 | ✅ | subagent dispatch 不再 NotImplementedError |
| supervisor-mcp provider | ✅ | LLM 路由正确 |
| MCP HTTP queue | ✅ | push + poll + answer 正常 |
| Phase 2.5 subagent dispatch | ✅ | 主 agent 正确 task() 调度 |
| Claude 作为 questioner | ✅ | 12KB 答案进入 pipeline 状态 |
| Phase 3 使用 Claude 答案 | ✅ | session.db 验证 |
| Phase 3 crystallizer API call | ❌ | Anthropic 503 外部故障 |

## 结论

**Claude-as-questioner 的完整链路已经打通。** 剩下的只是 API 稳定性问题（可以加重试/fallback，但那是另一个工程主题）。

下次 API 不宕机时，pipeline 应该能走完整条 Phase 1→6，并且所有 Phase 2.5 产出都是 Claude 质量的 idea。
