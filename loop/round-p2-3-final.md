# Phase 2 Round 3 FINAL: All Exit Conditions Met

**产出版本:** v12 (loop-p2-r3)
**主题:** Efficient Attention for Long-Context LLMs
**产出路径:** `runs/loop-p2-r3/artifacts/efficient-attention-long-context-survey-20260413-1700/`

## v12 Output Judge

| 维度 | 结果 |
|------|------|
| Grade | **A-** |
| METHOD ideas | **12** (3 T1 + 7 T2 + 2 T3) |
| Kill rate | **40%** (20 sketches → 8 killed → 12 survived) |
| zh/ | summary.zh.md + killed-ideas.zh.md |
| Critic iterations | 3 + critic-final |
| Expert panel | PASS |
| Critic Score | 7.3/10 |

## 退出条件

| 条件 | 要求 | 结果 | 状态 |
|------|------|------|------|
| (a) Grade >= B + >= 2 METHOD | B + 2 | A- + 12 METHOD | **PASS** |
| (b) Kill rate < 70% | < 70% | 40% | **PASS** |
| (c) zh/ non-empty | non-empty | 2 files | **PASS** |

**ALL EXIT CONDITIONS MET. Phase 2 loop terminates.**

## T1 Methods (guaranteed tier)

1. **DQKV** — Dual-Quantization KV Cache (asymmetric K per-tensor + V per-channel)
2. **GSHA** — Gated Streaming Hierarchical Attention (single-phase hybrid training)
3. **FALA** — Frequency-Aware Linear Attention

## Round 3 改动的效果

| 改动 | 预期 | 实际 |
|------|------|------|
| Funnel 15-20 sketches | 更多 METHOD 存活 | 20 sketches → 12 survived |
| METHOD-orientation 80% | 更高 method 占比 | 47 question chains → 20 method sketches (43%) |
| Borderline rehabilitation | 救回 1-2 个 | crystallizer kill 从 67%→35% |
| Figure analysis prompt | 启发性分析 | 未验证 (v12 无 figures/) |

## Phase 2 Loop 全历程

| Round | Version | Topic | Grade | METHODs | Kill Rate | zh/ | Exit |
|-------|---------|-------|-------|---------|-----------|-----|------|
| R0 | v9 | KV-Cache | B- | 1 | 93% | empty | FAIL |
| R1 | v10 | SSM/Mamba | B- | 1 | 75% | empty | FAIL |
| R2 | v11 | PEFT/LoRA | B+ | 2 | 83% | yes | FAIL (b) |
| **R3** | **v12** | **Efficient Attention** | **A-** | **12** | **40%** | **yes** | **PASS** |

## 累计改动 (Phase 2, 4 rounds)

1. Gap Map (Phase 2.25) — prior art coverage matrix
2. Gap targeting — questioner targets ❌/🟡 cells
3. Prior Art Sweep (Step 0) — mandatory literature search before gap map
4. Source Check Gate (Step 3.5) — fabricated number detection
5. Published Paper Filter (Step 3.25) — existing papers not counted as ideas
6. Translator pseudocode (Phase 5) — explicit orchestrator instructions
7. Recency requirement — >=50% papers from last 12 months
8. Wider funnel — 15-20 method sketches (was 6-10)
9. METHOD-orientation — 80% of question chains must include method
10. Borderline rehabilitation (Step 3.75) — rescue attempt before killing
11. Figure analysis — research gap / inspiration in vision prompt
12. Artifact timestamp — `{topic}-survey-{YYYYMMDD-HHMM}/` naming
