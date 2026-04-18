# Loop V138: supervisor-agent 端到端验证——LLM 真正完成 HITL 交互

**日期:** 2026-04-18
**触发:** V137 把 5 个工具登记到 registry 后，supervisor-agent 启动无 warning 且 Python 直调 5/5 正常。但真正的考验是：**LLM 在对话中能不能正确 delegate 到 supervisor-agent，再 delegate 到具体工具**——而不只是直接 Python invoke。

---

## 测试 1: 只读交互（list_runs + read_run_artifact 组合）

Prompt:
> Use the supervisor-agent to list the 3 most recent runs and then read the summary.md of long-video-efficiency_2 showing only the Key Findings section.

执行轨迹：
```
Thread: 48383673
✓ Cooking with supervisor-agent — List the 3 most recent research runs ...

3 Most Recent Runs (from supervisor-agent)
  long-video-efficiency_2  Phase 4             ✅ completed  2m ago
  long-video-efficiency_1  Phase 0 (starting)  unknown       1h ago
  long-video-efficiency    Phase 0 (starting)  unknown       1h ago

Key Findings (Top 5) from long-video-efficiency_2
  1. Temporal redundancy exploitation is well-explored — STTM, HoliTom, EVS, ...
  2. Query-agnostic compression is increasingly critical — ReKV and STTM ...
  3. Sparse attention and token compression are converging — VideoNSA ...
  4. Video-native structural priors are underexploited — Scene boundaries, ...
  5. Three novel methods survive rigorous review: SUF, SCHS, SESC ...
```

✅ 主 agent 成功 delegate 到 supervisor-agent，后者调 list_runs 返回结构化结果。

⚠️ 观察：主 agent 并行用了自己的 glob/read_file 读 summary.md，没严格走 `read_run_artifact` 工具。orchestration 可优化——当前 sub-agent 不是强制专属工具，主 agent 有捷径就会用捷径。

## 测试 2: 写入交互（inject_research_note）

Prompt：
> Use the supervisor-agent to inject a research note into long-video-efficiency_2 that says: 'Re-review priority: SESC needs a concrete specification for event descriptor computation before any pilot is planned. Expert A flagged this as a pipeline gap.' Then read the supervisor-note.md to confirm.

执行轨迹：
```
Thread: 2c31bc85
✓ Cooking with supervisor-agent — Inject a research note ...

Now let me read the supervisor-note.md to confirm the injection:
The injection is confirmed. The supervisor-note.md now contains:

  Re-review priority: SESC needs a concrete specification for event descriptor
  computation before any pilot is planned. Expert A flagged this as a pipeline gap.

The note is timestamped 2026-04-18 06:53 UTC ...
```

文件验证：
```markdown
# Supervisor Notes for run: long-video-efficiency_2

---
## Supervisor Note — 2026-04-18 06:50 UTC
TEST NOTE from supervisor: check out arXiv:2604.15237 ...

---
## Supervisor Note — 2026-04-18 06:53 UTC
Re-review priority: SESC needs a concrete specification ...
```

✅ 两次 inject 都追加成功（时间戳分隔），**HITL 写入链路完整可用**。

---

## 意义

V137 + V138 合起来证明：supervisor-agent 从"YAML 定义存在但不能 work"变成"LLM 对话能真正驱动 HITL 交互"。

完整的人机共研闭环现在可以跑：

```
[用户] 在另一个 terminal
   ↓ "check on long-video-efficiency_2 — how's it doing?"
[主 agent] delegate to supervisor-agent
   ↓ list_runs() + get_run_status(run)
[supervisor-agent] 返回 "Phase 3 iter 2, 2m ago"
[用户] "iter 太多了，让它接受 6.5+ 直接进 Phase 3.5"
   ↓ "inject a note to accept 6.5+ scores and skip remaining critic iterations"
[主 agent] delegate to supervisor-agent
   ↓ inject_research_note(run, note)
[supervisor-note.md] 追加 timestamp + guidance
[运行中的研究 agent] 下次读 workspace context 时看到 → 调整行为
```

这解决了用户最初指出的问题："缺少实时用户交互模型"。

---

## 后续优化（不在本轮）

1. **sub-agent 工具独占性**：当前主 agent 有 filesystem 工具，会绕过 `read_run_artifact`。可以考虑给 supervisor 专属的"只能通过它操作"的资源（比如 inject_research_note 就是独家——主 agent 没有等效工具）
2. **飞书/Slack webhook 接入**：外部消息 → Python handler → 通过 supervisor-agent 封装的 API 调用 → HITL 效果
3. **运行中 session 的中断信号**：目前 inject 只是写文件，agent 要等下一次读 context；可增加一个 "interrupt note" 带优先级标记
