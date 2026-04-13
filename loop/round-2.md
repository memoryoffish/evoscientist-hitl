# Round 2: Quantify Lens + Reframe 重审 + Derivation Basis

**Commit:** `7d5fc13`
**改动文件:** `prompts.py`, `subagent.yaml`, `SKILL.md`
**产出版本:** v3 (loop-test-r2_3) → Grade B，4 个 METHOD idea

## 改了什么

1. **prompts.py** — exploitation thinking 加第 5 lens "Quantify"：任何预期改进必须有 back-of-envelope calculation
2. **subagent.yaml** — crystallizer JSON 加 `derivation_basis` 字段 + 好/坏推导范例
3. **SKILL.md** — Phase 3.5 加 reframe-then-resubmit 规则（reject 后重写必须重过 panel）
4. **SKILL.md** — orchestrator 初始化时喂入 questioner Q3 method sketches（防丢失）
5. **SKILL.md** — summary template 加 Readiness 三级标签（🟢 Validated / 🟡 Approved / 🔴 Hypothesis）

## 为什么改

v2 的 3 个 idea 预期数字全是 assertion（"+0.3-0.5 PPL" 无来源），reviewer 会直接 reject。ModalityCalibrate-KV 被 expert reject 后直接 reframe 进 final output，绕过了审查。

## 效果

- **4 个 METHOD idea**（LHEV, CRFT, LAE, DPCE），比 v2 多 1 个
- LHEV derivation_basis 完整：引用 PyramidInfer Layer 2=52% PPL loss vs Layer 27=0.09%，推导出 shallow 层用 quantization 可从 52% 恢复到 <5%——v2 完全没有的推导质量
- 2 个 PASS（LHEV, CRFT）
- **问题**：LAE 的 derivation 写 "Magnitude unknown — pilot needed"（Quantify 执行不均）；进程卡死未生成 summary.md
