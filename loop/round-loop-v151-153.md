# Loop V151-V153: PhaseGate 收紧 + subagent 合并 17→13

**日期:** 2026-04-18
**触发:** 用户看了 instruction.md 说"先做能做的"；v3 pipeline 跑完但 Claude 没被当 questioner（PhaseGate regex 太窄被绕开）

---

## V151: PhaseGate 从文件级到目录级

**问题**：V150 用 `.*/questions\.md$`。主 agent 把产出重命名成 `iterations/questioner-output.md` 就绕开了。

**修复**：6 条 regex 按目录/家族匹配：
- questions | questioner | questioner-output | method-sketches | ideas
- crystallized-methods | crystallized-output | method-crystals
- critic-reviews/ 任何文件 | critic-*.md
- expert-reviews/ 任何文件 | expert-(a|b|c|d|panel)*.md
- summary-plain | explainer-output | plain-summary（Phase 4.5）
- summary | report | experiment-report（Phase 4，summary-plain 必须先匹配）

**新增 `_AGENT_ALIASES`**：expert-reviews 接受任何 expert-*-agent，错误消息显示接受列表。

10/10 unit test 通过。

---

## V152: code + debug + data-analysis → code-agent(MODE=)

三者原本 `tools: [think_tool]` 同质，system_prompt 结构一致。

合并后：
```
description 第一行：MODE: implement | debug | analyze
```

system_prompt 先讲通用守则（不改 /skills/、输出到 /artifacts/、preflight GPU），再按 MODE 分支。

---

## V153: writing + explainer + translator → writing-agent(MODE=)

同上。MODE: report | explain | translate。

- **report**：7 节论文级 markdown
- **explain**：TriAttention 五段论 + Mermaid + ASCII（给 ML 同行，禁外行类比）
- **translate**：EN→ZH 学术翻译（保留术语/代码/数字/arXiv ID）

system_prompt 变长（~180 行）但没有丢任何硬规则。

---

## 副作用清理

批量更新 SKILL.md + prompts.py 里的老 agent 名：
- `debug-agent` → `code-agent (MODE: debug)`
- `data-analysis-agent` → `code-agent (MODE: analyze)`
- `explainer-agent` → `writing-agent (MODE: explain)`
- `translator-agent` → `writing-agent (MODE: translate)`

SKILL §4.5 Phase 4.5 伪代码改用实际 `task(subagent_type=..., description="MODE: explain\n...")` 格式（原先的 `delegate_to()` 是伪函数不存在）。

---

## 净结果

| 指标 | Before | After |
|------|--------|-------|
| subagents | 17 | **13** |
| PhaseGate rules | 6 (文件级) | 6 (目录级，更严) |
| 老 agent 引用 in code | 多处 | 全部清理 |

保留的 13 个：planner / research / critic / questioner / method-crystallizer / expert-a/b/c/d / expert-panel / supervisor / code / writing

**没合并 expert-a/b/c/d**：保留 per-expert `.env` 配置能力（让 Claude 只当 expert-d 等用例需要）。
