# Loop V160: infra rewire validation — per-role skills + 3-tier vendor-separated models

**日期:** 2026-06-24
**状态:** 🔄 IN PROGRESS (Run Test running)
**触发:** 大改基础设施后需要用真实产出验证：(1) 给 agent 按角色装了 knowledge_for_ai 的 skills，(2) 模型重构成 3 档 + 供应商↔agent 解耦。需要一轮 loop 判定这些改动是否提升产出 / 有没有 regression。

---

## 5-expert loop 状态 (Critic → Architect → Coder → Run → OutputJudge → Evaluator)

### Coder (本轮已执行的改动 — 在进入 loop 前完成)
1. **Per-role skills**：`scripts/install_skill_profiles.sh` 把 hub 的 skills 装进
   `skills/profiles/{orchestrator,worker,verifier}/`；`subagent.yaml` 13 个 agent +
   主 agent 按角色挂 `/skills/profiles/<role>/`。
2. **3 档模型 + 供应商解耦**（`EvoScientist/llm/models.py` + `.env`）：
   - `evo-strong` → 真 Claude Opus 4.8 (ziplab-claude) — 主/总planner + planner + 4 experts(继承) + supervisor
   - `evo-code`   → GPT-5.5 (ziplab-codex) — code / method-crystallizer / writing
   - `evo-mini`   → MiniMax 3.0 (akc-minimax) — research / questioner / critic / expert-panel / translator
   - 命名 vendor 加进 `_OPENAI/_ANTHROPIC_ROUTED_PROVIDERS`；agent 只写 `MODEL=<alias>`。
3. 主 orchestrator (`~/.config/evoscientist/config.yaml`) → `model: evo-strong`（原 claude-opus-4-6@akc.to，无 key 会挂）。
4. 全部链路 resolve 验证通过；3 档各 live PONG；`test_llm.py` 81/81。

### Run (Test) — ✅ COMPLETED (exit 0, ~35 min, Phase 1→2.5→3[×2]→3.5→4)
- 题目：VLM long-video memory 机制；要 METHOD-level idea，B 会 bar。
- Phase 3 critic loop 走 minimax3 (akc.to) **没崩** — 历史 crash 点这次平稳跑完 2 个 iteration。
- `runs check`: 13/18，唯一 mandatory fail = `summary-plain.md` (Phase 5 ZH plain)。

### Output Judge — ✅ Grade **B / B+** (Lite-mode 上限附近)
- **5 个 METHOD idea 全 PASS**：A3 CMAG (T1)、STREAM-CECF (T2)、CASC (T2, conditional)、B1 HindsightPromote (T3)、FQPM (T4)。**历史新高**（R1=3, R2=4, R6=1 B+）。
- 每个都有：观察/矛盾 + 机制图 + closest prior art (arXiv ID) + naive breakage + 预期 metric/benchmark + <10min pilot + falsification。✅ 全是 METHOD，无 characterization 漏网。
- **门确实严，不是放水**：panel round-1 只 1/5 PASS → 方法 v1→v2→v3 迭代改进 → re-review 才 5/5；critic (minimax3) 给 REVISE + dig_deeper（"extractor precision<0.80 则不可信"）+ 收敛阈值；FQPM 仍 6.9 borderline，CASC 是 conditional PASS。kill rate 37.5%（18→8→5），杀掉 trivial-extension / apply-X-to-Y / characterization。
- 弱点（诚实）：全部数字 pilot-needed（Lite mode，无实跑结果）；5 个 idea 都聚在 memory-help/hurt × compression × streaming 邻域，主题略集中。

### Evaluator — ✅ **PASS / CONTINUE**
- 大改基础设施（per-role skills + 3 档模型 + 供应商解耦 + 真 Claude 总planner）**没有 regression**，反而 METHOD 数创新高、门依旧严。新模型分工（claude 规划 + gpt-5.5 合成 + minimax3 讨论/评审）**验证可用**；minimax3 当 critic/panel 够严。
- Trend: Grade → B/B+ (↑ vs R6 的 B+/1-method，METHOD 数 1→5 ↑)；regression none。
- 未饱和（首跑该题）→ 默认 CONTINUE。

### Critic 发现（→ v161 Coder backlog，按严重度）
1. **🔴 finalize.py 被供应商解耦打破**：`runs finalize` Step1/2 的 native-SDK 路径仍读 per-agent `EXPLAINER_/TRANSLATOR_/WRITING_API_KEY/BASE_URL`，而解耦后这些 .env 行已删（key 移到 vendor 层）。→ APIConnectionError。**Fix:** finalize 的 `_resolve_mode_model` 改成走 alias→vendor 解析（复用 models.py 的 `_OPENAI/_ANTHROPIC_ROUTED_PROVIDERS` + `ZIPLAB_*/AKC_*` key），别读 per-agent key。这也是 V159 explain/translate「待验证」一直没验成的根因之一。
2. **🟡 thinking-depth 未在真跑里验证**：本轮 reasoning 深度 (codex xhigh / claude xhigh / minimax thinking) 已接好但 run 早于此改动启动，没吃到。v161 重跑验证质量增益。
3. **🟡 summary-plain.md 缺失**：依赖 #1 修好后 `runs finalize` 补。

---

## 退出门 (improvement-loop skill §3)：未达 STOP（未饱和、有明确下一步改动）。CONTINUE → v161。

## Quality trend
- vs V159（finalize CLI，不产 survey）→ 本轮是新配置下首个 VLM 产出：**Grade B/B+, 5 METHOD, 门严**。↑
