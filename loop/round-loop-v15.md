# Loop V15: User-Facing Docs Update

**日期:** 2026-04-18
**触发:** V14 验证完成后，文档未反映 V1-V13 的新功能

---

## 更新内容

`docs/new/usage-guide.md` 新增两个 Section：

### Section 10: 实时监控（Supervisor 功能）

覆盖所有新监控命令：
- `evoscientist runs list` — 含 Status 列（V9）
- `evoscientist supervise <run>` — 状态查看（V5）
- `evoscientist supervise <run> --watch` — 实时跟踪，自动停止（V9/V5）
- `evoscientist supervise <run> --inject` — 向运行中 run 注入指令（V4/V5）
- `evoscientist runs report` — 跨 run 汇总（V11）
- `evoscientist runs diff <run1> <run2>` — 对比（V13）
- `evoscientist runs cleanup` / `runs delete` — 清理（V7）

### Section 11: Run 目录结构（完整版）

更新了 `runs/<name>/` 目录树，包含：
- `session.db` ← V2 新增
- `.skills/` ← V6 新增
- `.run-status.json` ← V9 新增，字段说明表
- `log.txt` ← V8 新增
- `supervisor-note.md` ← V4 新增

---

## 未更新（理由）

- `docs/new/architecture.md` — 架构文档讲实现细节，需要更大篇幅重写，留待后续
- `docs/new/maintenance-guide.md` — 维护指南不需要改（面向框架开发者，V8-V13 都是内部实现）
- `README.md`（项目根）— 留待 V16

---

## 下一轮方向 (V16)

考虑：
- README.md 更新 — 首页快速导引到新功能
- `evoscientist --help` 输出质量改善 — 确保所有子命令有清晰 description
- 或者：对 expert panel 投票机制做一次质量改进
