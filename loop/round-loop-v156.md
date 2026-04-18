# Loop V156: subagent.yaml 系统性加固——清理矛盾/双否定/词汇分裂

**日期:** 2026-04-19
**触发:** 用户 "好多不够鲁棒而且会反面意思，影响理解的"

---

## 发现的 10 个具体问题

### critic-agent（最严重）

1. **EN/ZH 直接矛盾**：L199-201 中文"禁止 iter-5 PASS" vs L350 英文"PASS with caveats at iter 5"
2. **Fast-PASS vs 总是 REVISE**：iter 1 score 8.5 → 两条规则互相打脸
3. **Score cap 歧义**：`capped at 5.5 (auto-REVISE)` 是强制 cap 数字还是强制 verdict？
4. **双重否定**：`Novel means: no paper has done this EXACT combination, not just "no paper with this exact title"` — 两个 no + 一个 not

### questioner-agent

5. **矛盾指令**：`should include an optional method hint, but this is NOT required` — "应该 include" 和 "NOT required" 并存

### method-crystallizer

6. **强制 30% kill**：`Kill at least 30% of incoming ideas. If you're not killing enough, your bar is too low.` — 5 个 idea 都是真金时怎么办？
7. **Step 编号**：3 → 3.25 → 3.5 → 3.75 → 4（小数台阶）

### 4 个 Expert

8. **verdict 词汇分裂**：A 用 CLEAR/NEEDS_WORK/CONFUSED，B 用 SOUND/SHAKY/BROKEN，C 用 CRYSTAL_CLEAR/MOSTLY_CLEAR/CONFUSING，D 用 NOVEL/INCREMENTAL/DUPLICATE。每个 expert 不知道自己的 verdict 会被映射到 PASS/REVISE/REJECT 哪一档
9. **字数要求**：`at least 150 words per idea` — LLM 不会数字数，只会堆字

### supervisor-agent

10. **V143 前过时描述**：`The main agent reads this on its next context load` — 实际 V143 之后每次 LLM call 前就能看到

---

## 修复（按 agent）

### critic-agent
- L81 "Novel" 定义重写为正向定义（三元组 mechanism × axis × target）
- L144-147 combination scoring：不再"cap"分数；改为"set combo_no_synergy=true + verdict=REVISE"，分数照实报
- L185-201 fast-pass + convergence + dig_deeper + iter-5 四块合并成一致的规则，EN/ZH 统一（全英文），加 UNRESOLVED verdict（score<6.0 at iter 5 不 PASS 而是人工决定）
- Rules 重写为 R1-R7，按优先级排：verdict scale → iter-1 default → iter-3+ leniency → dig_deeper → PIVOT → conference calibration → 禁止人为调分

### questioner-agent
- Rules 重写：`MAY include method_hint if obvious` 替换 `should include ... but NOT required`
- 新增 `observation_rejected` 机制：观察太大套时返回结构化拒绝而不是自己硬编

### method-crystallizer-agent
- "Kill at least 30%" 改为"历史基线 30%；低于时自查；无真 kill-worthy 时报 `kill_rate_override:true`，不造假 kill"
- "Apply X to Y" 规则改为正向：必须 state 具体 breakage + specific fix
- `closest_prior_art = "none found"` 时必须列 queries

### 4 个 Expert（共同改造）
- 删掉"≥150 words"字数要求
- 每个 expert 自己的 `system_prompt` 里直接写"verdict X → contributes toward PASS/REVISE/REJECT at panel"——expert 能自我校准
- `analysis` 字段从"写 150+ 词"改为"必须包含这 3 类具体内容"（quote + 源 + 反论证）

### expert-c 特别修正
- MOSTLY_CLEAR 明确不是 REVISE 触发器（只有 CONFUSING 是）。原 prompt 含糊

### supervisor-agent
- 重写 Injecting Guidance 一节：加入 urgency 三档语义（normal/high/critical）
- 删掉"next context load"陈旧描述，换成"report_phase boundary" + "SupervisorNoteMiddleware（critical 秒级）"

---

## 尺寸变化

| agent | Before | After |
|-------|--------|-------|
| critic-agent | ~296 lines | 319 lines（更结构化但 +8%）|
| questioner-agent | 126 | 129 |
| method-crystallizer | 193 | 197 |
| expert-a/b/c/d | 各 ~40 | 48/50/50/64 |
| supervisor-agent | 40 | 53（加了 urgency 说明）|

总行数：1195 → ~1290（+8%）。prompt 不是越短越好——明确比简短重要。

---

## 下一步

1. 跑一次 pipeline 验证修后的 critic 和 experts 还能正确输出 JSON（格式没动，只清理了语义）
2. expert panel 的 aggregator 映射规则（L869-915）依赖 expert 的 verdict 名——没动 verdict 名所以 panel 不用改
3. 如果 API 稳定，再跑 Claude-as-questioner 一次走通整个 flow

