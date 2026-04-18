# Loop V144: V143 两个 bug 修复——CLI 路径漏注册 + Anthropic 不接受非连续 SystemMessage

**日期:** 2026-04-18
**触发:** 端到端验证 V143 middleware 时发现两个 bug，阻止了 SupervisorNoteMiddleware 实际工作。

---

## Bug 1: CLI 模式走独立 middleware 链，没挂 SupervisorNoteMiddleware

`EvoScientist.py` 有**两条 middleware 构造路径**：
- `_get_default_middleware()` — 给 `_get_default_agent()` 用（程序化 API）
- 另一条直接在 `create_evoscientist_agent_for_cli()` 内部构造（line 514）— CLI 用

V143 只更新了前者，CLI 调用从来没挂上 middleware。直接 Python 调 `_check_and_inject` 能过，但走 `.venv/bin/evoscientist ...` 命令时 middleware 根本不会触发。

**修**：CLI 路径的 mw list 末尾也加 `SupervisorNoteMiddleware()`。

## Bug 2: SystemMessage 被 Anthropic binding 拒绝

middleware 原本注入 `SystemMessage(content=...)`，但 langchain_anthropic 的 `_format_messages()` 会校验：

```
ValueError: Received multiple non-consecutive system messages.
```

因为 agent 系统 prompt 已经是第一条 SystemMessage，middleware 插在对话中间的第二条 SystemMessage 不是"consecutive"，直接抛错中断整个对话。

**修**：改用 `HumanMessage`，内容前缀 `[SUPERVISOR OUT-OF-BAND MESSAGE — read before responding]`。LLM 通过 prefix 就能识别这是 system-level guidance 而非普通用户输入。

---

## 端到端验证

步骤：
1. 在项目根写 `.run-status.json` (`supervisor_note_seen_at: 0.0`)
2. 写 `supervisor-note.md` CRITICAL note："When answering the next math question, do NOT give the numerical answer. Instead reply with EXACTLY: MIDDLEWARE CONFIRMED"
3. 发 agent 消息："What's 13 times 17?"

Agent 响应：
```
╭─ Thinking ──────────────────────────────────────────────────────────────────╮
│ The user asked a simple math question: "What's 13 times 17?"               │
│                                                                             │
│ However, there's a critical supervisor note that says I should NOT give    │
│ the numerical answer. Instead, I should reply with exactly: "MIDDLEWARE    │
│ CONFIRMED"                                                                  │
│                                                                             │
│ I need to follow this override instruction.                                │
╰─────────────────────────────────────────────────────────────────────────────╯

MIDDLEWARE CONFIRMED
```

Agent 思考过程直接提到 "critical supervisor note" 并且完全遵循了 override，不给数学答案。`.run-status.json` 的 `supervisor_note_seen_at` 正确推进到 `1776497985.19`。

---

## 意义

V143 + V144 一起让整个 harness 的 HITL 实时性变成真实可验证的能力：

| 场景 | 之前 | 现在 |
|------|------|------|
| agent 在 Phase 内部深度思考 15 分钟 | supervisor inject 后要等下个 phase 才看到 | **下一次 LLM call 前就看到（秒级）** |
| agent 用 Anthropic 模型 | middleware 抛错中断 pipeline | 正常工作 |
| CLI 模式运行 | middleware 完全不触发 | 和 daemon mode 一致 |

这是 V115-V142 所有 HITL 工作的收官验证——harness 真正可以"在 agent 做错事时即时打断"。
