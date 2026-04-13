# Round 1: Crystallizer 接通 + Exploitation Thinking + Pre-mortem

**Commit:** `876d89e`
**改动文件:** `SKILL.md`, `prompts.py`, `subagent.yaml`
**产出版本:** v2 (loop-test-r1-v2) → Grade B-，3 个 METHOD idea

## 改了什么

1. **SKILL.md** — 重写 orchestrator 伪代码，crystallizer 在 critic 之前运行，累积 killed_ideas_log 传给 research-agent
2. **prompts.py** — research-agent 加 "Exploitation Thinking" 4 个思维镜头：Combine, Invert, Transfer, Exploit the Gap
3. **subagent.yaml** — method-crystallizer-agent 加 Step 4 Pre-Mortem（why_not_done, strongest_attack, defense）

## 为什么改

Round 0 建的机制实际运行时被跳过。orchestrator 没显式调用 crystallizer → 整个 method 转化链条断裂。research-agent 没有引导往 METHOD 方向想 → 停在观察层面。

## 效果

- **从 0 到 3**：v2 产出 3 个 METHOD idea（SpectralHead-Φ、GenPhase-KV、ModalityCalibrate-KV），vs Round 0 的 0 个
- SpectralHead-Φ 获 4/4 expert PASS
- crystallizer 在工作：kill rate 50%（2 进 1 出）
- pre-mortem 识别了竞争论文（ARKV）
- **问题**：预期数字全无推导（"+0.3-0.5 PPL" 无 evidence）；reject 后 reframe 没重过 panel
