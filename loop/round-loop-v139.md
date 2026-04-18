# Loop V139: report_phase 自动回传新 supervisor notes——HITL guidance 从"下次读 context"升级为"下次 phase boundary"

**日期:** 2026-04-18
**触发:** V138 验证 supervisor-agent 能 inject note，但 note 要"主 agent 下次读 context"才看得到——而主 agent 在一个 phase 内部可能连续运行几分钟到几十分钟，完全不刷新 workspace context。`inject_research_note` 的写入成功了，guidance 却迟迟不起效。

---

## 改动

### `EvoScientist/tools/run_inspector.py`

`report_phase(phase)` 现在除了写 `.run-status.json` 之外，还会：
1. 检查 `supervisor-note.md` 的 mtime vs 上次 "seen_at"
2. 若有新内容，用 `_extract_new_notes()` 抽出 `## Supervisor Note — YYYY-MM-DD HH:MM UTC` 格式的时间戳后的章节
3. 把新章节附在返回值里，用 `── ⚠ NEW SUPERVISOR NOTES ──` 分隔
4. 更新 `supervisor_note_seen_at = now` 防止重复 surface

```python
msg = f"Phase reported: {phase}"
if note_surfaced:
    msg += (
        "\n\n── ⚠ NEW SUPERVISOR NOTES (read carefully before continuing) ──\n"
        f"{note_surfaced}\n"
        "── end of supervisor notes ──\n\n"
        "These notes were injected by a human supervisor while this run was active. "
        "Incorporate the guidance into the current phase — do not treat it as optional."
    )
```

### `_extract_new_notes(raw, last_seen_ts)` 新辅助函数
- 用 lookahead split `(?m)^(?=## Supervisor Note)` 把文件拆分成独立的 note sections
- 过滤掉文件顶部的 preamble（`# notes`、portfolio context 等非-note 内容）
- 按时间戳 > last_seen_ts 过滤，只返回新的
- 时间戳不可解析时保守返回（避免遗漏 urgent guidance）

---

## 验证

```python
# T=0: 还没有 supervisor note
report_phase("Phase 1") → "Phase reported: Phase 1"

# T=1: supervisor 注入两条 note（跨 30 分钟）
supervisor-note.md = [preamble] + [Note A @ 12:00] + [Note B @ 12:30]

# T=2: 下次 phase boundary 自动 surface 两条 note
report_phase("Phase 2") →
  Phase reported: Phase 2
  
  ── ⚠ NEW SUPERVISOR NOTES (read carefully before continuing) ──
  ## Supervisor Note — 2099-01-01 12:00 UTC
  Focus on method X — skip method Y entirely.
  
  ---
  
  ## Supervisor Note — 2099-01-01 12:30 UTC
  Also check arXiv:2501.XXXX — directly relevant to Phase 2.5
  ── end of supervisor notes ──
  
  These notes were injected by a human supervisor ...

# T=3: 没有新 note，不重复 surface
report_phase("Phase 3") → "Phase reported: Phase 3"
```

preamble（`# notes header (junk)`）被正确过滤，只保留带时间戳的 note sections。

---

## 意义

V138 的 HITL 交互"能跑通"是在对话层面的成功，但运行中 session 的 guidance 延迟是隐患：

- **Before V139**: supervisor 在 Phase 2.5 开始时 inject 一条 "focus on X"，主 agent 可能等到 Phase 3 开始才读到（workspace context reload 不频繁）
- **After V139**: 主 agent 每次调 `report_phase` 都自动拿到新 note，最迟延迟 = 一个 phase 时长

由于 `report_phase` 是 phase 切换的强制动作（pipeline 约定），guidance 现在有确定的 delivery SLA。

顺便：`report_phase` 同步更新 `last_heartbeat`（V141 的前置，供 supervisor 检测 stuck/crashed）。
