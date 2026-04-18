# Loop V131: `runs suggest --generate-prompt` — update workflow to use `runs new`

**日期:** 2026-04-18
**触发:** V123 引入了 `runs new` 命令（合并 mkdir + runs prep-note），但 `runs suggest --generate-prompt` 的 Launch workflow 仍然显示的是旧的 3 步流程（Step 1: save prompt, Step 2: runs prep-note, Step 3: launch）。应该更新为使用 `runs new`。

---

## 改动

### `EvoScientist/cli/commands.py` — `runs_suggest` generate-prompt 输出

**Before (3 steps):**
```
Launch workflow:
  # Step 1: save prompt
  cat > prompt.txt << 'EOF'
  Survey the research landscape...
  EOF
  # Step 2: pre-inject portfolio context
  evoscientist runs prep-note kv-routing-20260418-1234
  # Step 3: launch
  uv run python -m EvoScientist -m run -n kv-routing-20260418-1234 ...
```

**After (2 steps + post-run):**
```
Launch workflow:
  # Step 1: create run + inject portfolio context
  evoscientist runs new kv-routing-20260418-1234
  # Step 2: launch
  uv run python -m EvoScientist -m run -n kv-routing-20260418-1234 ...
  # (after run completes)
  evoscientist runs reflect kv-routing-20260418-1234   # extract lessons → ideation-memory.md
```

---

## 意义

完整的 run 生命周期现在只需 3 个命令：

```
evoscientist runs new <name>      # setup
(launch the run)
evoscientist runs reflect <name>  # post-run
```

`runs suggest --generate-prompt` 现在展示整个生命周期，包括 V117 runs reflect 步骤。
