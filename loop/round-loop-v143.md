# Loop V143: SupervisorNoteMiddleware——urgent guidance 从"phase 级"到"LLM-call 级"延迟

**日期:** 2026-04-18
**触发:** 用户在实测中问：*"一定只能 phase 切换的时候才行吗，哎，能实时给出做到哪了吗"*

V139 的 `report_phase` pickup 机制对 "phase 间切换" 足够，但一个 phase 内部可能跑 15+ 分钟（Phase 3 Critic Loop、Phase 2.5 Sketch generation）。这段时间里 CRITICAL 级别的 guidance 根本没意义——等 agent 切到下一 phase 时可能已经做完错事了。

"做到哪了"是另一件事：log.txt 本来就实时流式写入，`runs watch` 能实时刷新，这个没问题。

---

## 改动

### 新文件 `EvoScientist/middleware/supervisor_note.py`

`SupervisorNoteMiddleware` 挂载 `before_model` 钩子——每次 LLM call 前被调用（包括 async 版本 `abefore_model`）。

核心逻辑：
```python
def _check_and_inject(state):
    # 1. 读 active_workspace/supervisor-note.md 的 mtime
    # 2. vs .run-status.json["supervisor_note_seen_at"] 水印
    # 3. 若 mtime > 水印，_extract_new_notes() 找新 section
    # 4. 按 urgency 选 banner（CRITICAL 🚨🚨🚨 / HIGH ⚠⚠⚠ / normal ⚠）
    # 5. 注入 SystemMessage 到 state.messages
    # 6. 水印推进到 mtime（防止重复 fire）
    return {"messages": messages + [SystemMessage(content=...)]}
```

### 注册到 middleware 链

`EvoScientist.py` `_get_default_middleware()` 列表末尾加入 `SupervisorNoteMiddleware()`（memory extraction 之后）。

---

## 延迟对比

| 机制 | 最大延迟 | 适用场景 |
|------|---------|---------|
| V115 纯文件 | 依赖 "context load"（不确定） | 基础实现 |
| V139 `report_phase` pickup | 一个 phase 时长（5-30 分钟） | 建议性 guidance |
| **V143 middleware** | 一次 LLM call 间隔（秒级） | **CRITICAL 级别干预** |

V143 不替换 V139——两者共存。`report_phase` 仍然会把 note 放进它的返回值（这个是同步、可见的），middleware 是"无论 phase 怎么走，都会在 LLM 下次看消息前注入"的兜底。

---

## 验证

单元测试（`_check_and_inject` 直接调用）：

```
1) no note yet → None (不注入)
2) CRITICAL 注入 → SystemMessage with 🚨 banner
3) 第二次调用同一 note → None (watermark 生效，不重复)
4) 新 HIGH note 追加 → 只 surface 新的那一条 (notes in block: 1)
```

Watermark 推进基于 `note_path.stat().st_mtime`（文件级）+ `_extract_new_notes` 内部的 section 级 timestamp 过滤——两层防重。

---

## 意义

harness 现在对 HITL guidance 有了分层 SLA：

- **normal urgency**: 可接受 phase 级延迟，`report_phase` 传达
- **HIGH/CRITICAL urgency**: 要求秒级响应，middleware 每次 LLM call 前兜底

这完成了"实时交互"的最后一公里。supervisor 现在可以：
1. `runs watch` 实时看 agent 做到哪了（纯文件 IO）
2. `inject_research_note(urgency="critical")` 让 agent 在下一次 tool call 之前就看到"STOP"指令

整个监管回路从分钟级延迟降到秒级。
