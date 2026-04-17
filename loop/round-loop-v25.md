# Loop V25: RETROSPECTIVE.md — V1-V24 全景总结

**日期:** 2026-04-18
**触发:** V24 完成后，V1-V24 已形成完整体系，需要一份导航文档

---

## 实现

新建 `loop/RETROSPECTIVE.md`，包含：

1. **为什么做这些改动** — 用户的两个核心问题（HITL + 隔离性）
2. **五大主题** — 隔离性、HITL监控、Run管理CLI、Analytics、Pipeline质量
3. **版本速查表** — 每个 V 做了什么，一行描述
4. **完整 run 目录结构** — 最终形态
5. **常用命令参考** — copy-paste 直接用
6. **剩余 gap** — 未解决的问题

---

## V1-V24 体量

- **代码行新增**: ~1500 行（cli/commands.py 从 ~800 行扩展到 ~2300+ 行）
- **新 CLI 命令**: 9 个（status, runs list/delete/cleanup/open/check/report/diff/stats/critic）
- **新工具/agent**: 6 个（supervisor-agent + 5 tools, report_phase tool）
- **新文件**: loop/round-loop-v1~v25.md, CHANGELOG.md, RETROSPECTIVE.md, docs/new/usage-guide.md sections 10-11
- **修改文件**: prompts.py, SKILL.md, subagent.yaml, cli/commands.py, cli/agent.py, tools/run_inspector.py, tools/__init__.py, EvoScientist.py

---

## 总结

用户两个问题全部解决：

### 问题1: 实时用户交互模型
✅ V2: 独立专家 agents
✅ V3: supervisor-agent + tools
✅ V4: supervisor-note protocol
✅ V5: supervise CLI
✅ V12: report_phase 实时 Phase 追踪
✅ V22: evoscientist status 快速仪表板

### 问题2: 隔离性不足
✅ V1: per-run session.db
✅ V6: per-run .skills/ snapshot
✅ V8: per-run log.txt
✅ V9: per-run .run-status.json
✅ V10: PID crash detection

**额外发现并修复:**
- Expert panel re-review 100% 违规率 → V20 检测 + V21 加强 SKILL.md
- 无法判断 run 跑了哪些 Phase → V23-V24 runs check
- 无法跨 run 分析 expert panel/critic 趋势 → V17-V18 analytics
