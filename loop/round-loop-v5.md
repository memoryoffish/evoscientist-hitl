# Loop V5: `evoscientist supervise` CLI 命令

**日期:** 2026-04-18
**触发:** R4 — 实现独立 CLI 命令，让用户不需要进入 chat 模式就能监控和注入引导

---

## 改动

### 新命令: `evoscientist supervise [run_name]`

在 `EvoScientist/cli/commands.py` 中新增 `@app.command()` 装饰器的 `supervise()` 函数。

### 使用方式

```bash
# 列出所有 runs（Phase、年龄、artifact 数、是否有 supervisor note）
evoscientist supervise

# 查看指定 run 的详细状态（Phase、artifact 文件列表、日志末尾、supervisor note）
evoscientist supervise kv-cache-v2

# 注入引导并退出
evoscientist supervise kv-cache-v2 --inject "Focus on quantization only, skip eviction"

# 持续监控（每 30 秒刷新）
evoscientist supervise kv-cache-v2 --watch
```

### 功能细节

| 选项 | 效果 |
|------|------|
| 无 run_name | 显示所有 runs 的 Phase 概览表 |
| `run_name` | 显示该 run 的 Phase、最近 10 个 artifact、supervisor note、日志末尾 |
| `--inject "..."` | 追加带时间戳 header 的 note 到 supervisor-note.md，主 agent 下次看到 |
| `--watch` | 每 30 秒刷新显示，Ctrl+C 退出 |
| `--workdir /path` | 覆盖 workspace root（默认当前目录）|

---

## 验证

```
$ uv run evoscientist supervise
# → 显示 16 个 run 的表格，包括 Phase 4.5、Phase 4、Phase 3 等

$ uv run evoscientist supervise kv-routing-v1
# → 显示 Phase 4.5，17 个 artifact 文件，日志末尾

$ uv run evoscientist supervise kv-routing-v1 --inject "Test note"
# → Note injected to .../supervisor-note.md

$ uv run evoscientist supervise kv-routing-v1
# → 显示 Supervisor Note: Test note from supervise CLI
```

---

## 完整 Supervisor 生态链（V3-V5 总结）

```
用户输入引导
    │
    ▼
evoscientist supervise <run> --inject "..."
    │ (写入 {run_dir}/supervisor-note.md)
    │
    ▼
主 agent 在下次 Phase 开始前检查 supervisor-note.md
    │ (看到 "📋 Supervisor note found:" 后改变方向)
    │
    ▼
研究方向修正，注入的引导生效
```

---

## 迭代汇总（本次 loop 全部完成）

| 轮次 | 改动 | 效果 |
|------|------|------|
| V1 (R1) | Per-run session DB 隔离 | 并发 run 不再共享 sessions.db |
| V2 | Expert panel 真独立 | 4 expert agents + aggregator，零锚定偏差 |
| V3 (R2) | Supervisor agent 工具层 | `run_inspector.py` + `supervisor-agent` subagent |
| V4 (R3) | Supervisor note 协议 | 主 agent 在每个 Phase 边界读 supervisor-note.md |
| V5 (R4) | `supervise` CLI 命令 | 用户无需进入 chat 模式即可监控和注入 |
