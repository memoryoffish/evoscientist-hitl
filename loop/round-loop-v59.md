# Loop V59: `runs suggest --generate-prompt` — 直接生成可用 run prompt

**日期:** 2026-04-18
**触发:** 用户反馈 `runs suggest` 只给方向建议，不能直接使用；需要输出可粘贴的 run prompt

---

## 改动

### `runs suggest` 新增 `--generate-prompt` / `-g` 标志

根据分析结果（未探索的 method 类别 + 未充分覆盖的 topic + gap-map 中的高频 gap），
直接合成一个完整的 run prompt，包含：

1. **研究主题** — 从 `sparse_topics` 或 `untried_cats` 推断
2. **优先方向** — 未探索的 method 类别（如 Speculative Decoding）
3. **高价值 gap** — 来自 gap-map.md 的跨 run 高频 gap（top 3）
4. **建议 run 名称** — `{topic-slug}-{timestamp}` 格式
5. **启动命令** — 直接可复制的 `evoscientist run` 命令

### 实际输出示例

```
Survey the research landscape for: KV Routing

Focus: Identify genuinely novel METHOD-level contributions that have NOT been published.
Avoid characterization studies — every idea must propose an algorithm or system.

Prioritize Speculative Decoding methods (underexplored in current portfolio).

High-value gaps to address:
- Channel-level × Math Reasoning
- Layer-level × Math Reasoning
- Head-level × Math Reasoning

Suggested run name: kv-routing-20260418-1057
Mode: Lite (no GPU required)
```

---

## 使用方式

```bash
evoscientist runs suggest --generate-prompt   # 显示分析 + 生成 prompt
evoscientist runs suggest -g                  # 简写
```
