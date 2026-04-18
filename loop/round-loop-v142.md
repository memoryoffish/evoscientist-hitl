# Loop V142: inject_research_note urgency levels——从 guidance 升级到 critical override

**日期:** 2026-04-18
**触发:** V139 的 `report_phase` pickup 机制对"建议性 guidance"足够，但 supervisor 真正想阻止 agent 继续做错事时（比如"你在用错的 dataset"、"M1 是重复工作"），需要更强的信号。同一个通道承载 "也许看看 X" 和 "STOP everything"，agent 没法区分优先级。

---

## 改动

### 1. `inject_research_note(run_name, note, urgency="normal")` 新增 urgency 参数

```python
urgency = "normal"    # default
         | "high"     # 标记 [URGENCY: HIGH]，agent 被要求调整计划
         | "critical" # 标记 [URGENCY: CRITICAL]，清空 seen_at → 重新 surface，agent 被要求 halt
```

### 2. note 时间戳升级到秒精度

```python
ts = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
```

修 V139 的一个潜在 bug：原先分钟精度的 timestamp 在快速连续 inject 时（同一分钟内）会被 `dt.timestamp() > last_seen_ts` 的严格比较判为"已看过"而漏 surface。`_extract_new_notes` 同时保持对旧分钟格式的兼容。

### 3. `report_phase` 按 urgency 切换 banner + 指令语言

```
normal   →  ── ⚠ NEW SUPERVISOR NOTES (read carefully before continuing) ──
            "Incorporate the guidance ... do not treat it as optional."

HIGH     →  ⚠ ⚠ ⚠  HIGH-URGENCY SUPERVISOR NOTES  ⚠ ⚠ ⚠
            "Adjust your plan accordingly and acknowledge in your reasoning."

CRITICAL →  🚨 🚨 🚨  CRITICAL SUPERVISOR NOTES — STOP AND READ  🚨 🚨 🚨
            "CRITICAL notes OVERRIDE the current phase plan. Before proceeding
             with any tool call, revise your approach. If the guidance conflicts
             with current work, the supervisor's instruction wins."
```

### 4. CRITICAL 重新 surface 所有 pending notes

`inject_research_note(urgency="critical")` 把 `supervisor_note_seen_at` 设为 0.0，让下次 `report_phase` 把所有未完成处理的 note 一次性重新暴露给 agent。这保证了 "从 normal 到 critical 的升级路径"——比如先 inject 3 条 normal note，agent 都"看过"了但没好好处理，第 4 条 critical 把前面 3 条连带自己全部重新 surface。

### 5. `list_runs` 新增 urgent_pending + urgent_highest 字段

```python
{
    ...
    "urgent_pending": 2,           # 未处理的 high/critical 数量
    "urgent_highest": "critical",  # 最高级别
}
```

### 6. `runs list` 表格用不同图标

| `urgent_highest` | 图标 |
|------|------|
| `critical` | 🚨 |
| `high` | ⚠ |
| 无 urgent 但有 note | 📋 |
| 无 note | (空) |

---

## 验证

```
--- Phase 2 (after inject normal) ---
── ⚠ NEW SUPERVISOR NOTES ──
Consider X
──
Incorporate the guidance ...

--- Phase 3 (after inject HIGH) ---
⚠ ⚠ ⚠  HIGH-URGENCY SUPERVISOR NOTES  ⚠ ⚠ ⚠
[URGENCY: HIGH] Drop M1 duplicate
──
Adjust your plan accordingly ...

--- Phase 4 (after inject CRITICAL) ---
🚨 🚨 🚨  CRITICAL SUPERVISOR NOTES — STOP AND READ  🚨 🚨 🚨
[all 3 notes re-surfaced — normal, HIGH, CRITICAL]
──
CRITICAL notes OVERRIDE ...
```

`runs list` 图标：
```
┃ fake-urgent… ┃ running   ┃ Phase 0  ┃ just now ┃  0  ┃  181B  ┃ 🚨  ┃
┃ long-video…  ┃ completed ┃ Phase 4  ┃ 18m ago  ┃ 22  ┃ 228MB  ┃ 📋  ┃
```

---

## 意义

V139-V142 四轮迭代后的 HITL 通道能力矩阵：

| 能力 | 实现 |
|------|------|
| supervisor 能看所有 run | `list_runs` (V115 + V141 stuck + V142 urgent) |
| supervisor 能看 run 细节 | `get_run_status` + `read_run_artifact` + `get_run_log_tail` |
| supervisor 能注入 guidance | `inject_research_note` (V115) |
| agent 能及时收到 guidance | `report_phase` 每 phase boundary 自动 surface (V139) |
| guidance 有优先级区分 | urgency normal/high/critical (V142) |
| CRITICAL 能 override 当前工作 | watermark clear + "STOP AND READ" banner (V142) |
| 不用 LLM 也能监控 | `runs watch` live dashboard (V140) |
| 卡死的 run 能被识别 | stuck detection via composite mtime (V141) |
| crash 的 run 能被识别 | `_pid_alive` check (pre-V139) |

一个完整的 harness 监管回路已经就绪。
