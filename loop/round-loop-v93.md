# Loop V93: Complete Kill Audit Trail — Pre-Triage + Prior Art in killed-ideas.md

**日期:** 2026-04-18
**触发:** `runs funnel` 显示 30 sketches → 5 survivors，但中间 18 个 idea 的去向不明（pre-triage cut 没有日志）。需要让 killed-ideas.md 成为 ALL stages 的完整墓地。

---

## 改动

### `EvoScientist/skills/deep-survey/SKILL.md`

**改动 1: Pre-Triage kills 必须记录到 killed-ideas.md**

Phase 3 Method Count Cap 中，pre-triage 指令新增：
```
**Log all pre-triage kills to killed-ideas.md under `## Pre-Triage Kills` section.**
```

**改动 2: Prior Art Vicinity drops 必须记录到 killed-ideas.md**

Phase 2.5 Step 4 Prior Art Vicinity check 中，DROP 指令新增：
```
Mark the sketch as `**STATUS: DROPPED — Prior Art**` in questions.md.
**Log the drop to killed-ideas.md under `## Prior Art Vicinity Drops (Phase 2.5)` section.**
```

**改动 3: killed-ideas.md 模板新增两个 section**

```markdown
## Prior Art Vicinity Drops (Phase 2.5)
| Sketch | Full Duplicate Paper | arXiv ID |

## Pre-Triage Kills (before Phase 3)
| Idea | Kill Reason | Rank (N/M) |
```

同时更新末尾说明：
```
Log kills from EVERY stage — Prior Art drops, pre-triage, crystallizer, critic, expert panel.
```

### `EvoScientist/cli/commands.py` — `runs funnel` 升级

- 解析 `killed-ideas.md` 中新增的两个 section（Prior Art Vicinity Drops, Pre-Triage Kills）
- 新增 `pretriage_kill_log` 变量
- 对于 PA drops，优先使用 killed-ideas.md 中的数据（V93+），回退到 questions.md inline annotations（V89）
- 漏斗新增 "Pre-triage cuts (V93)" 行（有数据时显示）
- Phase 3 entry 计算: sketches - PA drops - pre-triage cuts

---

## 效果

**V93 之前的 run（kv-routing-v1）：**
```
Phase 2.5 sketches: 30 → Phase 3 entry: 30 (18 unaccounted)
```

**V93 之后的 run：**
```
Phase 2.5 sketches: 20 → Prior Art drops: 7 → Pre-triage: 5 → Phase 3 entry: 8
```

killed-ideas.md 现在是完整的 kill audit trail，覆盖整个 pipeline 的所有 stages。
