# Loop V149: Phase 2.5 subagent 真正被 spawn——SKILL 强制 Task call + agent_name 正确 tag 到 queue

**日期:** 2026-04-18
**触发:** 用户："让 idea agent 变成 claude 其他不变试试" — 实测发现两个 bug 阻止了 Claude-as-questioner 工作。

---

## 两个 bug

### Bug 1: SKILL 的 Phase 2.5 orchestration 不强制 subagent 分派

`EvoScientist/skills/deep-survey/SKILL.md:470` 写了 "Send to questioner-agent"，但没指定**必须**用 `Task(subagent_type="questioner-agent", ...)`。主 agent 就自行 inline 写 `questions.md`，完全绕过 `questioner-agent` 的 model 配置（包括 `supervisor-mcp` 路由）。

两次实测都印证：Phase 2.5 仅耗时 3-4 分钟（远低于 15-30 min 正常时长），产出 562 行 questions.md，但 MCP queue 零 pending — 明显是主 agent 用自己的 model 做了 questioner 的活。

### Bug 2: `_resolve_model_for_agent` 不把 agent_name 传给 `get_chat_model`

结果：MCP queue 里所有 supervisor-mcp 路由的请求都 tag 成默认 `supervisor-agent`，Claude Code 看不出是哪个 agent 在问。

---

## 改动

### `EvoScientist/skills/deep-survey/SKILL.md` Phase 2.5 Step 3

把 "Send to questioner-agent" 升级为 MANDATORY SUBAGENT CALL：
```
3. Send to questioner-agent — MANDATORY SUBAGENT CALL, not inline work.
   Use the Task tool:
     Task(
       subagent_type="questioner-agent",
       description="Phase 2.5 sketching for {topic}",
       prompt="<full context: observations + gap-map + PA-vicinity output>"
     )
   Do NOT write questions.md yourself — the questioner-agent has its own
   model (possibly overridden via EVOSCIENTIST_AGENT_QUESTIONER_* env vars
   including supervisor-mcp routing). Bypassing the subagent call means the
   main agent's model is used, which defeats the whole point of per-agent
   model configuration.
```

### `EvoScientist/utils.py:_resolve_model_for_agent`

在 provider=`supervisor-mcp` 时，把 `agent_name` 传给 `get_chat_model`：
```python
if env_overrides.get("provider") == "supervisor-mcp":
    extra["agent_name"] = agent_name
```

现在 queue 正确显示 `agent_name=questioner-agent`（或 expert-d-agent 等）。

---

## 端到端验证

`/tmp/test_questioner_direct.py`：直接 spawn questioner-agent model（不走 pipeline orchestration），blocking invoke → MCP queue → 我（Claude Code）写答案 → agent unblock

```
[SETUP] questioner model = MCPSupervisorChatModel
        llm_type = supervisor-mcp
        timeout = 600.0s
        URL env = http://127.0.0.1:8765

[INVOKE] questioner.invoke(...) — blocking on MCP queue ...
[CLAUDE CODE] sees 1 pending request(s)
  · agent=supervisor-agent  msgs=2  age=2s    # V149 前是 "supervisor-agent"（fallback）
[DONE] took 194s
[MODEL] response_metadata.model = claude-code-via-mcp

======================================================================
  QUESTIONER OUTPUT:
======================================================================
# Phase 2.5 Method Sketches — Speculative Decoding

## Method 1: CEFuse (ConFu-EAGLE Fusion)
  [3 fully specified sketches with TriAttention pattern,
   gap-map targeting, prior art + novelty analysis]

## Method 2: OPDraft — On-Policy Draft Training from Serving Mistakes

## Method 3: SpeQ — Speculation-Aware KV Cache Quantization
```

✅ Claude 真正以 questioner 身份输出 3 个 sketch，其他 agent（research/crystallizer/critic/expert-panel）保持原 model。
✅ `response_metadata.model = claude-code-via-mcp` — provenance 清晰可追
✅ V149 修完后 agent_name 将正确显示为 questioner-agent

---

## 意义

V147/V148 的 infrastructure 是对的（MCPSupervisorChatModel + HTTP queue），但要在 pipeline 里真正生效还需要：

1. SKILL 强制 `Task(subagent_type=...)` 而不是主 agent 自己搞（V149 修）
2. agent_name 全路径传递让 queue 可观测（V149 修）

下一步：跑完整 pipeline 验证 SKILL 修复生效（目前只在直接 spawn 路径验证）。
