# Loop V19: `evoscientist runs open` + CLI help improvement

**日期:** 2026-04-18
**触发:** V18 完成后，runs 子命令功能齐全但缺少快捷打开 + help 没展示新分析命令

---

## 实现

### 1. `evoscientist runs open <name>` 命令

跨平台打开 run 目录到系统文件管理器（Finder/Nautilus/Explorer）。

```bash
evoscientist runs open kv-cache-v2              # 打开 run 根目录
evoscientist runs open kv-cache-v2 --artifacts  # 直接打开 artifacts/ 子目录
```

实现：`subprocess.run(["open"/"xdg-open"/"explorer", str(target)])` — 根据 `sys.platform` 选择命令。

### 2. `runs` 顶层 help 改进

更新 `runs_callback` docstring，在 Commands 表上方展示 Management / Analytics 分组说明：

```
Manage and analyze research run directories.

Management:
  list      List runs with status/phase/size
  delete    Delete a single run
  cleanup   Delete runs older than N days
  open      Open run directory in file manager
  report    Aggregate summaries into RESULTS.md
  diff      Compare two runs (artifacts + summary)

Analytics:
  stats     Expert panel verdict statistics across runs
  critic    Critic score evolution across Phase 3 rounds
```

---

## 验证

```bash
uv run python -m EvoScientist runs --help
# ✓ 所有 8 个子命令列出（list/delete/cleanup/open/report/diff/critic/stats）

uv run python -m EvoScientist runs open kv-routing-v1
# → Opened: /.../.../runs/kv-routing-v1 ✓
```

---

## V1-V19 功能回顾

### 隔离性（原始需求 #2）
- V1: per-run session.db
- V6: per-run .skills/ snapshot
- V8: per-run log.txt
- V9: per-run .run-status.json

### 实时监控（原始需求 #1，HITL 部分）
- V3: supervisor-agent + 5 tools
- V4: supervisor-note protocol
- V5: evoscientist supervise CLI
- V10: PID crash detection
- V12: report_phase() real-time phase tracking

### Run 管理
- V7: runs list/delete/cleanup
- V11: runs report (RESULTS.md)
- V13: runs diff
- V19: runs open

### 分析工具
- V17: runs stats (expert panel)
- V18: runs critic (score evolution)

### 质量改进
- V2: expert panel independence (5 separate agents)
- V14: end-to-end validation
- V15/V16: docs + CHANGELOG

---

## 下一轮方向 (V20)

考虑真正的闭环：
- **V20: Loop 自动验证** — 在 loop 迭代结束后，用 `runs stats`/`runs critic` 的结果作为量化反馈，自动决定是否继续（而不是仅靠主观判断）
- 或者：改进 expert panel 投票规则，让 D(Prior Art) 的 DUPLICATE 成为 instant kill 而非 REVISE
- 或者：supervisor inject 后的效果追踪（注入了什么 → 哪个 Phase 的行为改变了）
