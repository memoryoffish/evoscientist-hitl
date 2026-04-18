# Loop V77: `runs log` — View Run Log with Filtering

**日期:** 2026-04-18
**触发:** log.txt 是每个 run 的原始 LLM 输出，但没有任何命令能查看或搜索它

---

## 改动

### `evoscientist runs log <run-name>`

新命令：查看 run 的 `log.txt`，支持 tail、grep、phase 过滤。

```bash
evoscientist runs log                          # 最近 run 最后 80 行
evoscientist runs log kv-routing-v1 --tail 200 # 最后 200 行
evoscientist runs log kv-routing-v1 --grep "REVISE"   # 过滤含 REVISE 的行
evoscientist runs log kv-routing-v1 --phase "Phase 3" # 过滤 Phase 3 相关行
```

### 功能

- 默认：最后 80 行（`--tail N` 调整）
- `--grep PATTERN`：大小写不敏感过滤
- `--phase PATTERN`：等效于 grep，但语义更清晰
- 语法高亮：
  - Phase 转换（"Phase N..."）→ bold cyan
  - PASS → green，REVISE → yellow，REJECT → red
  - Score 行 → bold
  - ERROR/Exception/Traceback → bold red
  - 普通行 → dim（减少噪音）
- 无 log.txt 时给出有用的错误信息（V8 以前的 run 没有 log.txt）

### 更新 `runs --help`

`runs_callback` 的 help 文本新增：
- `log` — View/search a run's log.txt
- `grade` — Letter grade for completed runs
- `prep-note` — Pre-inject portfolio context

### 背景

`log.txt` 是 V8 引入的全文控制台输出（ANSI stripped）。包含 agent 的所有决策、
LLM 输出、阶段转换、错误信息。这是 debug 运行问题的第一手资料，
但之前没有任何 CLI 命令能访问它。

22 个 `runs` 子命令，现在包含：
list, delete, cleanup, report, diff, open, check, timeline, log, stats, critic,
similar, search, export, topics, leaderboard, method-patterns, suggest,
dashboard, prep-note, grade, [+3 --all 变体]
