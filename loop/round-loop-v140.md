# Loop V140: runs watch —— live dashboard CLI，无需 LLM roundtrip 就能监控

**日期:** 2026-04-18
**触发:** V138 的"用户问主 agent 要状态"路径每次要花 LLM 调用 + $0.0X。对"只想刷新看看哪里慢"这种高频操作，开销完全不成比例。而且 watch 用户不一定是主 agent 的用户（可能是 ops / 助理在另一个 terminal 盯着）。

---

## 改动

`EvoScientist/cli/commands.py` 新增 `runs_watch()` 命令。

```
$ evoscientist runs watch                           # 最近一个 running run
$ evoscientist runs watch kv-routing-v1             # 指定 run
$ evoscientist runs watch --interval 1 --tail 30    # 快速刷新 + 更多 log
```

单屏显示：
1. **Header**: run 名、status（running/completed/crashed）、current phase、heartbeat 年龄、stuck 警告
2. **Artifacts**: 22 个文件按 mtime 倒序，显示 age + size
3. **Supervisor Notes**: 所有 `## Supervisor Note — YYYY-MM-DD HH:MM UTC` 节（过滤 preamble 和 top-level header）
4. **log.txt tail**: 最后 15 行，phase 转换/error/pass 分别上色

不调 LLM——纯文件系统轮询。加载 `.run-status.json` + glob artifacts + tail log.txt。

### 智能自动选择 run
默认 run 选择策略：优先 `status=running` 的 run；否则按 mtime 最新的。让 `watch` 无参数最常见的用法就是"给我看现在在跑的那个"。

### 完成即退出
每次刷新后检查 `.run-status.json.status`，若 `completed/failed/crashed` 再渲染一次最终状态就退出。

### stuck detection 起手
若 `status=running` 且 `last_heartbeat` 年龄 > 15 min，header 显示 `⚠ stuck for Xm`（V141 会强化这个）。

### Highlight 规则
log.txt 每行按 regex 着色：`cyan`（phase 转换）、`red`（error/exception/crash）、`green`（pass/✓/completed）、`dim`（其他）。

---

## 验证

```
$ evoscientist runs watch long-video-efficiency_2 --tail 3

long-video-efficiency_2  ● completed  Phase 4
started 2026-04-18 13:13:35  •  ended 2026-04-18 14:19:05  •  ...
refresh every 3.0s  —  Ctrl+C to stop
────────────────────────────────────────────────────────────────────────
Artifacts (22 total, newest first)
   42m ago    6.2KB  .../killed-ideas.md
   44m ago   36.7KB  .../report.md
   46m ago   15.1KB  .../summary.md
   50m ago   11.8KB  .../expert-panel/expert-panel-review-revised.md
   ...+12 older

Supervisor Notes (2 section(s))
  ## Supervisor Note — 2026-04-18 06:50 UTC
     TEST NOTE from supervisor: check out arXiv:2604.15237 ...
  ## Supervisor Note — 2026-04-18 06:53 UTC
     Re-review priority: SESC needs a concrete specification ...

log.txt (last 3 of 1911 lines)
────────────────────────────────────────────────────────────────────────
httpx.RemoteProtocolError: peer closed connection ...

Run finished with status: completed
```

---

## 意义

三个监控路径现在并存：

| 路径 | 成本 | 适合 |
|------|------|------|
| `evoscientist runs watch` | 纯文件 IO（~ms） | 高频刷新、被动监控、大屏幕 |
| `evoscientist runs check`/`brief` | 一次性查询 | 快速拉个状态 |
| supervisor-agent 对话 | LLM 调用 | 复杂查询、多步分析、注入 note |

V138 解决"能不能交互"，V140 解决"要不要每次都通过 LLM 交互"。后者的 "No!" 让整个 harness 在日常使用上成本断崖式下降。
