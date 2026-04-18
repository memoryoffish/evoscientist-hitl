# Loop V133: crystallizer kill logging — mandatory killed-ideas.md §Crystallizer Kills

**日期:** 2026-04-18
**触发:** Phase 3 crystallizer 杀掉 CHARACTERIZATION 和 REPLICATION 类型的 idea，但没有显式要求把这些 kills 记录到 `killed-ideas.md` 的 `## Crystallizer Kills (Phase 3)` 节。`_collect_funnel()` 尝试从 `crystallized-methods.md` 的 ❌ 符号推断 crystallizer kill count，但这不准确——很多 kills 根本没有 ❌ 标记。结果：`runs funnel` 的 crystallizer 阶段数字是低估的。

---

## 改动

### `EvoScientist/skills/deep-survey/SKILL.md` — Phase 3 Loop 步骤 1

在 "Save crystallizer output to crystallized-methods.md" 之后增加：

```markdown
- **⚠️ Log crystallizer kills (MANDATORY):** For every idea killed or
  transformed by the crystallizer, add an entry to killed-ideas.md under
  `## Crystallizer Kills (Phase 3)` section. Format:
  `| Idea name | Original type | Reason for kill |`
  This ensures `runs funnel` can track crystallizer stage accurately and
  the audit trail is complete. Do NOT skip logging — even "transformed" ideas
  should be logged if the original was CHARACTERIZATION/REPLICATION type.
```

### `EvoScientist/prompts.py` — Phase 3 crystallizer 段落

在 crystallizer 说明之后增加：

```
**⚠️ Log crystallizer kills (MANDATORY):** Every killed or CHARACTERIZATION/REPLICATION
idea must be logged to killed-ideas.md `## Crystallizer Kills (Phase 3)` section
(table format: idea name | original type | kill reason). Enables `runs funnel` accuracy.
```

---

## 意义

修复 `runs funnel` 的 crystallizer stage 精度：

```
Before: _collect_funnel 通过 ❌ 符号推断 → 低估 crystallizer kills
After:  kills 显式记录到 killed-ideas.md → _collect_funnel 精确计数

runs funnel (per-run)
  Crystallizer kills: 3  ← 现在准确反映所有 CHARACTERIZATION/REPLICATION kills
  (而不是之前的 0 或 1)
```

与 V105（killed-ideas.md §PA-drops 强制检查）和 V93（§Pre-Triage Kills）共同构成完整的 kill audit trail。
