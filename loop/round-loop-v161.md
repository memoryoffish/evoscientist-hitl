# Loop V161: fix v160 Critic findings — finalize vendor-resolution + codex-can't-do-prose remap

**日期:** 2026-06-25
**状态:** Coder done; full-run validation pending
**触发:** v160 Critic backlog (#1 finalize broken, model-suitability) + 用户 "continue, 修复下问题"。

---

## Coder 改动

### 1. ✅ finalize.py vendor 解析修好 (+ SDK 迁移地基)
- 新增 `EvoScientist/llm/models.resolve_endpoint(model, provider)` → 把 alias (evo-code)
  解析成 native-SDK 参数 `(model_id, sdk_family, base_url, api_key, reasoning)`，
  复用 vendor 表 (`_OPENAI/_ANTHROPIC_ROUTED_PROVIDERS` + `ZIPLAB_*/AKC_*` key)。
- `finalize._resolve_mode_model` 改用它：之前传 alias 当 model_id + 读已删的 per-agent key
  → APIConnectionError；现在解析出真 model_id + vendor key/url。
- 这是 **SDK 迁移的第一块地基**（native-SDK 调用统一从这里拿连接参数，不再读 per-agent .env）。

### 2. ✅ 模型分工纠正 — codex 只能写代码，不能单轮写散文
- **发现**：finalize 单轮调 evo-code(gpt-5.5) 写 summary-plain.md →
  gpt-5.5-codex 当成 agent，输出 `<update_plan THOOK>` + "I can't complete the file
  write because the tool interface isn't available" 拒答。**codex 是 agent/coding 模型，
  单轮 prose 会拒。** 这正对齐用户 "codex 用来写代码工作"。
- 试 evo-mini(minimax/akc) 单轮 prose → `PermissionDeniedError: blocked` (akc 直接 block)。
- 试 evo-strong(claude) → 能写，但 +xhigh reasoning 长生成触发 Cloudflare 524 origin timeout。
- **结论 + remap**：
  - `evo-code` = **仅写代码工作**: code / debug / data-analysis / vision / worker。
  - `method-crystallizer / writing / explainer` → `evo-strong` (claude — 唯一能稳写散文+质量合成的)。
  - `evo-mini` 维持: research / questioner / critic / expert-panel / translator。
- 全链路 resolve 复验通过。

### 3. ✅ reasoning depth 不进 finalize
- finalize 是单轮 prose，xhigh/thinking 只会拖慢→网关超时，对写作无增益。
- `_invoke_writing_agent` 里 `reasoning={}`；reasoning 深度只给 pipeline 推理 agent (get_chat_model 路径)。

## ⚠ 未解 (记成 finding，非核心产物)
- **summary-plain.md 仍难产**：单轮 explain 三家网关都不稳 (codex 拒 / minimax block /
  claude Cloudflare 524 长生成超时+SDK retry)。run 内 Phase 4.5 也没产出过它。
  → 后续选项：缩短 explain 输出 / 在 agentic run 内产 (有 tool 时 codex OK) / SDK 层调 timeout+retry。
- **corrected mapping 还没跑全流程验证** → 下一步 full run (claude 现在做 crystallizer/writing,
  应提升合成质量；但 claude 用量上升、长生成偏慢要盯 Cloudflare)。

## Quality trend
- 修复 > 退化：解决了 v160 暴露的 finalize 崩溃 + codex-写作误配。映射现在符合 "codex=代码, claude=规划+合成, minimax=讨论"。
- 待 full run 复跑后由 Output Judge 评。
