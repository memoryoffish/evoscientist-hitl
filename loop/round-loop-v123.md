# Loop V123: `runs new` — one-command run setup

**日期:** 2026-04-18
**触发:** 启动新 run 需要 3 步：`mkdir runs/<name>`（或让 prep-note 做）→ `runs prep-note <name>` → 手动复制 launch command。这三步可以合并成一个命令。

---

## 改动

### `EvoScientist/cli/commands.py` — 新增 `runs new` 命令

```bash
evoscientist runs new kv-routing-v3
evoscientist runs new kv-routing-v3 --workdir /path/to/workspace
```

**输出：**

```
✓ Created: /workspace/runs/kv-routing-v3
✓ Written: /workspace/runs/kv-routing-v3/supervisor-note.md
  Portfolio context: 3 topics, 12 methods, 5 gaps, 2 lesson blocks
  The agent will read this at every Phase transition.

Ready to launch:
  evoscientist run kv-routing-v3
  # or open a new agent session pointed at: /workspace/runs/kv-routing-v3
```

**实现：**
- 检查 `runs/<name>/` 不存在（已存在则 error with hint to use `prep-note --force`）
- 创建目录
- 直接调用 `runs_prep_note(run_name, workdir, force=False)` 函数（同 runs prep-note 逻辑）
- 打印 launch command

**callback help text 更新：**
添加 `new` 到命令矩阵（在 `prep-note` 之前）。

---

## 意义

将新 run 工作流从 3 个命令合并为 1 个：

```
# Before
mkdir runs/kv-routing-v3/   # or rely on prep-note side effect
evoscientist runs prep-note kv-routing-v3
# manually note the launch command

# After  
evoscientist runs new kv-routing-v3
# → creates dir, generates supervisor-note, shows launch command
```
