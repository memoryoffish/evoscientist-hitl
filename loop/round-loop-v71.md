# Loop V71: `runs suggest --generate-prompt` 集成 prep-note 步骤

**日期:** 2026-04-18
**触发:** V59 生成的 launch 命令缺少 V63 引入的 prep-note 步骤

---

## 改动

### `runs suggest --generate-prompt` 输出优化

原输出（单行）：
```
To launch: evoscientist run -n kv-cache-20260418-1057 --auto-approve --ui cli -p "$(cat prompt.txt)"
```

新输出（3步工作流）：
```
Launch workflow:
  # Step 1: save prompt
  cat > prompt.txt << 'EOF'
  Survey the research landscape for: ...
  EOF
  # Step 2: pre-inject portfolio context
  evoscientist runs prep-note kv-cache-20260418-1057
  # Step 3: launch
  uv run python -m EvoScientist -m run -n kv-cache-20260418-1057 --auto-approve --ui cli -p "$(cat prompt.txt)"
```

### 背景

- V59: `runs suggest --generate-prompt` 生成 run prompt + launch 命令
- V63: `runs prep-note` 实现预注入 portfolio context（让 agent 知道已探索的 topics 和方法）
- V67: prep-note 增强，列出最多 30 个已有方法名（DO NOT REPRODUCE）
- V71: 将 prep-note 集成到 generate-prompt 的建议工作流中

### 完整的 Portfolio-Aware 工作流

```
runs suggest --generate-prompt    →  生成 prompt + 推荐 run name
runs prep-note <name>             →  注入 portfolio context (topics/methods/gaps)
evoscientist run -n <name> ...    →  启动，agent 看到 supervisor-note.md 中的 portfolio 上下文
```

三步现在作为一个整体呈现，用户无需手动记住中间步骤。
