# Loop V22: `evoscientist status` + CHANGELOG update

**日期:** 2026-04-18
**触发:** V21 完成后，CHANGELOG 停在 V13，用户回来时需要快速看最近 run 状态

---

## 实现

### 1. `evoscientist status` — 顶层快速仪表板

不需要任何子命令，直接显示最近修改的 run（或指定 run）：

```bash
evoscientist status              # 最近 run 的快速状态
evoscientist status kv-cache-v2  # 指定 run
evoscientist status -n 15        # 显示最后 15 行 log
```

输出内容：
```
kv-routing-v1  COMPLETED
  Phase:     Phase 4.5
  Started:   2026-04-17T19:28:00
  Ended:     2026-04-17T21:43:00
  Artifacts: 17 files  (325.6KB)

── log tail (log.txt) ──
[dim]Phase 4.5: Explainer complete...[/dim]
```

对没有 `.run-status.json` 的老 run（V9 之前创建），状态显示为 UNKNOWN（正常）。

### 2. CHANGELOG.md 更新

补充 V14-V22 所有变更记录（之前只有 V1-V13）。

---

## 设计决策

- **顶层命令而非 runs 子命令** — 用户打完终端回来，第一个命令就应该能用。`evoscientist status` 比 `evoscientist runs list` 更直观
- **默认最近修改** — `max(run_dirs, key=lambda d: d.stat().st_mtime)` 按文件系统 mtime 排序，不需要 `.run-status.json`
- **Log tail 默认 8 行** — 足以判断 run 在哪里

---

## 验证

```bash
uv run python -m EvoScientist status
# → kv-routing-v1  UNKNOWN (mtime 最新的 run)
# → Artifacts: 17 files  (325.6KB) ✓

uv run python -m EvoScientist --help | grep status
# → status     Quick dashboard for the most recently active run. ✓
```

---

## V1-V22 功能全景

### 核心隔离（原始需求 #2）
- V1: per-run session.db
- V6: per-run .skills/ snapshot
- V8: per-run log.txt (tee stream)
- V9: per-run .run-status.json
- V10: PID crash detection

### 实时监控 + HITL（原始需求 #1）
- V3: supervisor-agent + 5 tools
- V4: supervisor-note protocol
- V5: evoscientist supervise CLI
- V12: report_phase() real-time tracking
- V22: evoscientist status (quick dashboard)

### Run 管理 CLI
- V7: runs list/delete/cleanup
- V11: runs report
- V13: runs diff
- V19: runs open

### Analytics
- V17: runs stats (expert panel verdicts + compliance)
- V18: runs critic (critic score evolution)
- V20: re-review compliance checker (✓/✗ column)

### Pipeline 质量
- V2: expert panel independence (5 separate agents)
- V21: re-review enforcement (SKILL.md box + prompts.py reminder)

### Docs
- V15/V16: usage-guide Sections 10-11 + CHANGELOG
- V22: CHANGELOG updated to V22

---

## 下一轮方向 (V23)

- 长期：真实跑一次含 supervisor 监控的 run，验证 V4/V12/V21 improvements
- `evoscientist runs stats --watch` — 实时刷新合规状态
- 或者：终止 loop，写总结报告
