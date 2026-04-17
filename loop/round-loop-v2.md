# Loop V2: Expert Panel True Independence — 审计与改动

**日期:** 2026-04-18
**触发:** 用户明确指出"多专家之间不能产生对应干扰"

---

## 问题诊断

### 核心问题: Expert Panel 结构性污染

原有设计：单一 `expert-panel-agent` 在同一 LLM context 内顺序模拟 4 个专家角色。

**问题:** LLM 生成 token 时是顺序的 (Expert A → B → C → D)。当 Expert B 的 review 被生成时，
Expert A 的 review 已经在 generation context 中，LLM 不可避免地会被 A 的判断所锚定。
YAML 里写的"independently"只是指令，不是架构保证。

**后果:**
- Expert B 看到 Expert A 已标记某 idea 为 "NEEDS_WORK"，B 的审查会受影响（锚定偏差）
- Expert C 看到 A+B 都说某 idea 有问题，C 的表达审查会提前偏向负面
- Expert D（先行研究刺客）看到 A/B/C 都觉得某 idea 很好，可能倾向于搜不够严格

这违反了独立专家评审的基本前提。

---

## 改动方案

### 架构变更: 1 agent → 5 agents

**新结构:**
```
filtered_ideas
    │
    ├──► expert-a-agent (独立 subagent 调用) → expert_a JSON
    ├──► expert-b-agent (独立 subagent 调用) → expert_b JSON
    ├──► expert-c-agent (独立 subagent 调用) → expert_c JSON
    └──► expert-d-agent (独立 subagent 调用) → expert_d JSON
              │
              ▼
    expert-panel-agent (AGGREGATOR only)
              │
              ▼
    final panel_verdict per idea
```

每个 expert-X-agent:
- 只接收 idea list，不接收其他专家的 review
- 在自己的 LLM context window 中运行，完全独立
- 只输出自己专家角色的字段 (expert_a / expert_b / expert_c / expert_d)

expert-panel-agent:
- 不再做任何 review
- 只接收 4 个独立 JSON，机械地应用 verdict 规则（3/4 majority, Expert C 否决权, Expert D DUPLICATE 直接拒绝等）
- 输出 consolidated panel_verdict

### 修改的文件

| 文件 | 改动 |
|------|------|
| `EvoScientist/subagent.yaml` | 删除旧 expert-panel-agent (1500+ 字 system prompt)；新增 expert-a/b/c/d-agent 4 个独立 agent；expert-panel-agent 改为纯 aggregator |
| `EvoScientist/skills/deep-survey/SKILL.md` | Phase 3.5 Protocol 改为 4 separate subagent calls + 1 aggregation call；更新 "What Gets Checked" 表格 |
| `EvoScientist/prompts.py` | 更新 Phase 3.5 描述，说明每个 expert 用独立 subagent |

---

## 验证点

1. `yaml.safe_load(subagent.yaml)` — YAML 语法正确 ✅
2. 5 个 expert agent 键名存在: `expert-a-agent`, `expert-b-agent`, `expert-c-agent`, `expert-d-agent`, `expert-panel-agent` ✅
3. `expert-panel-agent` description 明确写 "Does NOT re-review ideas" ✅
4. SKILL.md Phase 3.5 明确写 "⚠ Do NOT pass one expert's result to another expert. Independence is mandatory." ✅

---

## 下一轮方向 (V3)

Supervisor Agent (R2): 允许用户在另一个终端查看正在运行的 run 进度并注入引导。
需要: `EvoScientist/tools/run_inspector.py` + `supervisor-agent` subagent + 可能的 CLI command。
