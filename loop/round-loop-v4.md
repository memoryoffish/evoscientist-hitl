# Loop V4: Supervisor Note 协议 — 主 agent 主动感知注入引导

**日期:** 2026-04-18
**触发:** R3 — 让 supervisor-note.md 真正被主 agent 感知和使用

---

## 问题背景

V3 实现了 `inject_research_note()` 工具，能写 supervisor-note.md 到 run 目录。
但主 agent 没有任何协议去主动读这个文件。写了也没用。

---

## 改动

### prompts.py — 在系统 prompt 中加入"Supervisor Note Protocol"

在"Step 1: Intake & Scope"之前，新增以下段落：

```
## Supervisor Note Protocol
At the START of each Phase transition, check for a supervisor note:
- Read supervisor-note.md in the workspace root (if it exists)
- If the file exists and is non-empty: announce "📋 Supervisor note found:" + its content
- Treat supervisor notes as HIGH-PRIORITY guidance that overrides the default plan
- After acting on a note, do NOT delete it — keep it for audit purposes
```

同时把 supervisor note 检查加入"Step 1: Intake & Scope"的第一步。

### SKILL.md — 在 Phase 1 之前新增 Supervisor Note Protocol 段落

明确说明："在每个 Phase 开始之前，检查 supervisor-note.md，把内容作为最高优先级引导，
在进行当前 Phase 之前先处理 supervisor note。"

---

## 实际效果

用户流程：
1. `evoscientist run kv-cache-v2` — 在终端 1 跑 research
2. `evoscientist` (chat) — 在终端 2 启动 supervisor-agent
3. 用户说："告诉主 agent 把重点放在 quantization 而不是 eviction"
4. supervisor-agent 调用 `inject_research_note("kv-cache-v2", "Focus on quantization methods only. Skip eviction-based approaches.")`
5. 主 agent 在下次 Phase 开始时读到 supervisor-note.md，看到引导，改变方向

---

## 局限性

- 主 agent 必须 **在 Phase 边界** 才能看到 supervisor note
  （Phase 内部不会轮询，只在进入新 Phase 时检查）
- 如果主 agent 已经在 Phase 3 中途，note 要等到 Phase 3.5 才会被看到
- 更实时的机制需要 LangGraph interrupt/websocket，属于更大的工程改动

---

## 下一轮方向 (V5)

R4: `evoscientist supervise <run-name>` CLI 命令
- 自动把当前 session 绑定到指定 run
- 显示当前 Phase、最新 artifact、日志末尾
- 提供交互模式：用户输入引导，自动调用 inject_research_note()
- 可作为独立 CLI 子命令，不需要启动完整的交互 agent
