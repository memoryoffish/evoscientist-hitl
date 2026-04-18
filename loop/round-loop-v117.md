# Loop V117: runs reflect — post-run reflection + ideation-memory.md update

**日期:** 2026-04-18
**触发:** `runs prep-note` 在跑之前注入 portfolio context。但没有 post-run 机制：跑完之后，"哪类 idea 被杀了"和"哪些 idea 活下来了"的模式没有被提取为未来 run 的参考知识。`subagent.yaml` 中 planner-agent 和 code-agent 都声称会读 `/memory/ideation-memory.md`，但这个文件从来没有被自动填充过。

---

## 改动

### `EvoScientist/cli/commands.py` — 新增 `runs reflect` 命令

```bash
evoscientist runs reflect                    # 最新 run，写入 memory
evoscientist runs reflect kv-routing-v1      # 指定 run
evoscientist runs reflect --no-write-memory  # 只打印，不写 memory
```

**输出格式：**

```
Post-Run Reflection: kv-routing-v1

Ideas killed by stage:
  Prior Art Vicinity Drops (Phase 2.5) (2 killed)
    – head-aware KV routing with MSE reweighting
    – semantic sink detection via gradient...
  Crystallizer Kills (Phase 3) (3 killed)
    – diffusion model attention sink adaptation
  Critic Kills (Phase 3 iterations) (2 killed)
    – ...

Surviving methods (2):
  ✓ Dynamic Sink Threshold via Gradient Proxies
  ✓ Per-Layer Quantization Budget via Attention Entropy

Expert Panel: 1/2 PASS (50%),  1 REVISE,  0 REJECT

✓ Lessons appended to: /workspace/memory/ideation-memory.md
  (Future runs via planner-agent and runs prep-note will read this.)
```

**`ideation-memory.md` 追加格式（`--write-memory`，default True）：**

```
## 2026-04-18 — kv-routing-v1
- Most ideas killed at: Prior Art Vicinity Drops (Phase 2.5) (2 ideas)
- Survivors (2): Dynamic Sink Threshold..., Per-Layer Quantization...
- Expert Panel pass rate: 1/2 = 50%
- Killed at Prior Art Vicinity Drops: head-aware KV routing..., semantic sink...
- Do explore: Dynamic Sink Threshold via Gradient Proxies
- Total killed: 7,  survivors: 2,  final PASS: 1
```

**实现细节：**
- 使用 `MEMORY_DIR` from `..paths` (与 planner-agent 的 `/memory/` 路径一致)
- 不依赖 LLM — 纯文本解析 killed-ideas.md + crystallized-methods.md + expert-panel-review.md
- `--no-write-memory` flag 允许只预览不写入

---

## 意义

closes the **learn loop**：
```
runs prep-note (pre-inject context) 
  → run executes 
    → runs reflect (post-extract lessons) 
      → ideation-memory.md (persistent knowledge)
        → planner-agent reads at next run start
          → runs prep-note uses memory for next run
```

`ideation-memory.md` 现在会被自动填充，不再是空文件。
