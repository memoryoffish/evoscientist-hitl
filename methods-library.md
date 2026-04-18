# Methods Library

*Curated surviving methods from EvoScientist runs.*

---

## [kv-routing-v1] Attention-Weighted Output Sensitivity Router for Values

*Promoted: 2026-04-18 | Source: runs/kv-routing-v1/artifacts/kv-routing-test/crystallized-methods.md*

### Method 1: Attention-Weighted Output Sensitivity Router for Values

**From Observation:** Obs1 / Q1
**Contribution Type:** METHOD
**Gap target:** Gap 5 — [Quantization × Head × Layer × Observation-based × Lightweight finetune]
**Core mechanism:** Measure per-(layer, head) attention-weighted output error (not raw V-MSE) during prefill, then route value precision: insensitive heads get 2-3 bit per-token, sensitive heads get 4-8 bit/FP16.

**Prior art search results:**
- **Query:** "attention-weighted output sensitivity value quantization KV cache"
- **Found:** KVTuner (arXiv:2502.04420) — layer-wise mixed precision via multi-objective optimization; QAQ (arXiv:2403.04643) — theoretical proof of K/V asymmetry; AsymKV (arXiv:2410.13212) — 1-bit asymmetric K/V; SQuat (arXiv:2503.24358) — subspace-orthogonal key quantization; KVmix (arXiv:2506.08018) — gradient-based layer importance. **None specifically measure attention-weighted output error as a routing signal for value precision.**
- **Verdict:** Signal is novel. No prior art routes value precision using per-head attention-weighted output sensitivity.

**Novelty claim:** All prior routing/precision methods (KVTuner, QAQ, KVmix) use reconstruction error or gradient magnitude as the sensitivity signal. This method proposes a fundamentally different signal: the error after attention-weighted aggregation (`||softmax(QK^T)V - softmax(QK^T)V_q||`). KIVI Table (deep-analysis §1) shows V-per-channel gives LOWER raw reconstruction error (3.73 vs 4.57) yet catastrophic quality drop (TruthfulQA 0.74 vs 28.60), proving raw MSE is misleading for values. Attention-weighted output error directly captures the mechanism of failure.

**Derivation basis:** ⚠️ PARTIALLY GROUNDED
- **Grounded:** KIVI Table (deep-analysis §1): K-per-channel/V-per-token baseline TruthfulQA = 28.60, CoQA = 63.53. K-per-channel/V-per-channel TruthfulQA = 0.74, CoQA = 2.88. Error reduction gap = 27.86 (TruthfulQA), 60.65 (CoQA).
- **Speculative:** Sketch claims "recover 30-50% of damage" — this 30-50% recovery rate is assumed, not derived. The true recovery fraction depends on (a) what fraction of heads are V-sensitive, and (b) whether per-head per-token vs per-channel routing at equal bits preserves attention geometry. The 30-50% range should be treated as a hypothesis requiring pilot validation.
- **Grounded ceiling:** If routing lets 30% of heads (the truly V-sensitive ones) use per-channel while others use per-token at same average bits, the benefit is bounded by the quality gap (27.86 TruthfulQA points). Expected TruthfulQA range: 28.60 to 56.46 at most (full recovery is unrealistic). Realistic pilot target: ≥5 point TruthfulQA improvement over KIVI baseline.
- **Note:** No prior paper provides data on what fraction of heads are V-sensitive. Pilot experiment is mandatory.

**Expected improvement:** Pilot target: ≥5 TruthfulQA points above KIVI baseline (28.60 → ≥33.6) at equal KV bytes; confirm CoQA stability (≥60). Full method target: match or exceed KIVI's safe K-per-channel/V-per-token at ≤1.1× its KV bytes.

**Key risk:** The hypothesis that attention-weighted output error explains V-per-channel's catastrophic failure may be wrong. If raw MSE is actually the right signal (and the KIVI anomaly is explained by some other artifact), this routing produces no improvement.

**Pilot experiment (1 GPU-day):**
1. On Llama-3.1-8B-Instruct, run prefill on CoQA calibration set
2. For each of 32 layers × 8 heads, compute both raw V-MSE and attention-weighted output error
3. Correlate both signals with downstream CoQA accuracy when that head's values are quantized
4. Evaluate: does weighted-output error predict quality better than raw MSE? If yes, method validated.

---
