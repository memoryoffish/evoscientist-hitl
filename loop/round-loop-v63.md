# Loop V63: `runs prep-note` — Portfolio Context Auto-Injection

**日期:** 2026-04-18
**触发:** 闭环"分析→行动"的最后一步：agent 运行时应自动感知当前 portfolio 状态

---

## 问题

V59 的 `runs suggest --generate-prompt` 帮助用户选择下一次 run 的主题，但 agent 本身仍然对 portfolio 状态一无所知。每次新 run 都从零出发，可能重新提出已经探索过的方法。

## 改动

### `evoscientist runs prep-note <run-name>`

新的 `runs` 子命令，在启动 run 之前向其目录注入 portfolio 上下文：

```bash
evoscientist runs prep-note kv-routing-v3
# Creates runs/kv-routing-v3/supervisor-note.md

# Then start the run — agent reads the note at each Phase transition:
evoscientist run -m run -n kv-routing-v3 --auto-approve --ui cli -p "..."
```

### 生成的 supervisor-note.md 内容

1. **已探索 Topic** — 列出所有已有 run 的 topic + PASS 率（避免重复探索相同角度）
2. **已尝试 Method 类别** — 按数量排序（避免重复）
3. **未探索 Method 类别** — 加粗标注（优先考虑）
4. **跨 run 高频 gap** — 来自 gap-map.md 分析（直接值得攻克）
5. **行动指令** — 明确的 "PRIORITIZE / AVOID" 规则

### 实际输出示例（26 runs 时）

```
## Already Explored Topics
- KV Cache Compression — 15 runs, 4/13 PASS
- PEFT / Fine-Tuning — 4 runs

## Underexplored Method Categories (PRIORITIZE)
- Speculative Decoding — never tried
- Knowledge Distillation — never tried
- Routing / Selection — never tried

## High-Value Research Gaps
- Channel-level × Math Reasoning
- Layer-level × Math Reasoning
```

## 完整工作流（V59 + V63）

```bash
# 1. 分析 portfolio，生成下一次 run 的 prompt
evoscientist runs suggest --generate-prompt

# 2. 预注入 portfolio 上下文到 run 目录
evoscientist runs prep-note kv-routing-v3

# 3. 启动 run — agent 自动感知 portfolio 状态
evoscientist run -m run -n kv-routing-v3 --auto-approve --ui cli -p "..."
```

## 意义

- **V59** 帮助用户选择下一个 run 的方向（人类决策辅助）
- **V63** 将这个方向知识注入 agent 本身（agent 行为改变）
- 两者合力：每个新 run 都在明确知道"已经探索了什么、应该避免什么"的情况下运行
