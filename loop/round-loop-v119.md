# Loop V119: runs prep-note — inject ideation-memory.md lessons

**日期:** 2026-04-18
**触发:** V117 实现了 `runs reflect` 来写入 `ideation-memory.md`，但 `runs prep-note` 从未读取它。Learn loop 的消费侧未闭合：lessons 被写入但 agent 看不到。

---

## 改动

### `EvoScientist/cli/commands.py` — `runs_prep_note` 增加 ideation-memory 注入

**新增读取逻辑（函数开头）：**

```python
# Read ideation-memory.md lessons — populated by `runs reflect`
from ..paths import MEMORY_DIR as _MEM_DIR_PN
_mem_path_pn = Path(_MEM_DIR_PN) / "ideation-memory.md"
ideation_sections: list[str] = []
if _mem_path_pn.exists():
    _raw_secs = re.split(r"(?=^## \d{4}-\d{2}-\d{2})", _mem_text, flags=re.MULTILINE)
    ideation_sections = [last 3 dated sections]
```

**新增 note 内容块（在 gaps 和 quality feedback 之间）：**

```markdown
## Lessons from Past Runs (ideation-memory.md)
*Automatically extracted by `runs reflect` — use these to guide ideation:*

## 2026-04-18 — kv-routing-v1
- Most ideas killed at: Prior Art Vicinity Drops (Phase 2.5) (2 ideas)
- Survivors (2): Dynamic Sink Threshold..., Per-Layer Quantization...
- Expert Panel pass rate: 1/2 = 50%
- Do explore: Dynamic Sink Threshold via Gradient Proxies
```

**更新 console 输出：**

```
✓ Written: runs/kv-routing-v3/supervisor-note.md
  Portfolio context: 3 topics, 12 methods, 5 gaps, 2 lesson blocks
  The agent will read this at every Phase transition.
```

若 `ideation-memory.md` 不存在，额外提示：
```
  Tip: run `evoscientist runs reflect` after each run to populate ideation-memory.md
```

---

## Learn Loop 闭合状态

```
runs reflect (post-run)
  → ideation-memory.md (persistent lessons)
    → runs prep-note (pre-run injection)  ← V119 closes this gap
      → supervisor-note.md (agent reads at Phase transitions)
        → planner-agent ideates with lesson context
          → better method quality
            → runs reflect captures new lessons
```

V119 后，整个 learn loop 从写入侧到消费侧全部自动化。
