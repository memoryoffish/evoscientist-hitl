# Loop V159: runs finalize —— 代码规范 Phase 4.5 / 5 / 6

**日期:** 2026-04-19
**触发:** V158 跑完流水线后发现 Phase 4.5 (summary-plain.md)、Phase 5 (zh/*.zh.md) 和 Phase 6 (archive) 依赖主 agent 听话；有时会被跳过。用户："用代码框架规范我们的流程"。

---

## 设计

新增 CLI 命令 `evoscientist runs finalize <run-name>`：
- Pipeline 完成后或中断后跑一次，把三个后期 phase 产出补齐
- 100% 代码触发——不依赖 agent prompt obedience
- 每步幂等：已有产出直接 skip

## 实现（`EvoScientist/cli/finalize.py`）

```python
# 三步，每步可独立 skip
runs_finalize(run_name):
    1. summary-plain.md   ← writing-agent(MODE=explain) via chat_model.invoke()
    2. zh/*.zh.md         ← writing-agent(MODE=translate) per source file
    3. archive copy       ← shutil.copytree 到 /artifacts/
```

**Step 1 + 2 的 LLM 调用机制：**
- 从 `subagent.yaml` 读 `writing-agent` 的 system_prompt
- 读 `.env` 里对应 MODE 的模型配置（EXPLAINER_* / TRANSLATOR_* / 退化到 WRITING_*）
- 直接 `chat_model.invoke([SystemMessage, HumanMessage(MODE + context)])`
- 不走 deepagents 的 task 分派路径，不经过主 agent

**为什么这比 SKILL 提示更可靠：**
- SKILL 只是文字指令，主 agent 可以跳过（V158 就跳过了 Phase 4.5）
- finalize 是 Python 代码，CLI 调了必然跑
- 可以加到 pipeline 末尾 auto-call，也可以失败后手动重跑

---

## 顺便修的兼容性 bug

**`runs check` 升级了 3 处 helper：**
1. `_expert_panel_present()` — 原先只认扁平 `expert-panel-review.md` 或 `expert-panel/` 子目录；现在也认 `expert-reviews/` 子目录下 ≥ 3 个 `expert-*.md` 为 "panel 跑过了"
2. `_expert_panel_revised_present()` — 同上加 revised 识别
3. `_find_crystallized_methods()` — 增加 `iterations/crystallized-methods.md` 路径

V6 跑完后 `runs check` 从 5/18 通过 → 7/18 通过（真缺失剩 landscape/deep-analysis/questions/summary-plain）。

---

## SKILL.md Phase 6 段加了 finalize shortcut 说明

在 `## Phase 6` 开头加了 **⚡ Shortcut: Deterministic Finalizer** 段，明示 orchestrator 可以用一条命令跑完 Phase 4.5 + 5 + 6。给出使用场景：
- orchestrator 回合耗尽
- 中途 API 抖
- 偏好确定性而非 prompt 依从

---

## 实测

**Step 3 (archive) ✓ 验证通过**：
```
$ evoscientist runs finalize claude-questioner-v6 --skip-explain --skip-translate

Step 3. Archive to top-level /artifacts/
  ✓ archived to artifacts/efficient-diffusion-sampling-survey-20260419-1200
```
256K 目录完整复制到项目根。

**Step 1 + 2 (explain + translate) 待验证**：
测试时 Anthropic 代理 SSL CERTIFICATE_VERIFY_FAILED + OpenAI 代理 ReadTimeout，两个 proxy 同时宕。代码编译通过、CLI 注册成功、load_dotenv 路径正确。API 恢复后手动跑一次 `runs finalize claude-questioner-v6` 即可补齐 summary-plain.md + 4 个 zh 翻译。

---

## 文件变化

- 新增 `EvoScientist/cli/finalize.py`（247 行，含注释）
- 修改 `EvoScientist/cli/__init__.py`（注册 finalize 子模块）
- 修改 `EvoScientist/cli/commands.py`（3 个 helper 增强）
- 修改 `EvoScientist/skills/deep-survey/SKILL.md`（Phase 6 shortcut 段）

全部 `py_compile` OK，CLI help 验证正常。
