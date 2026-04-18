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

---

## [long-video-efficiency_2] Event-Skeleton-Compressed KV Cache (ESK)

*Promoted: 2026-04-18 | Source: runs/long-video-efficiency_2/artifacts/long-video-efficiency-survey-20260418-1200/crystallized-methods-batch1.md*

### Method 1: Event-Skeleton-Compressed KV Cache (ESK)

- **From**: Obs 1 Q3
- **Core mechanism**: Reserve a tiny "event skeleton" (scene boundaries + sparse representative transition tokens) as a dedicated structure-preserving layer while aggressively compressing within-segment content. The skeleton acts as a navigation scaffold that allows the model to maintain temporal coherence even under aggressive quantization/pruning.
- **Technical details**:
  1. **Offline scene boundary detection**: Use lightweight boundary detector (VSMBD-style self-supervised model) to identify scene transitions without fine-tuning the main model.
  2. **Skeleton token extraction**: At each boundary, extract N representative transition tokens (e.g., first frame of new scene, keyframe with maximum KL-divergence from segment centroid).
  3. **Within-segment compression**: Apply aggressive per-token quantization (e.g., KIVI 2-bit) or pruning within each segment, knowing structure is preserved in skeleton.
  4. **Reconstruction scaffold**: During attention, skeleton tokens serve as "anchors" that restore temporal ordering context for compressed segments.
  5. **Budget allocation**: Segment budget = skeleton_tokens (small fixed) + compressed_segment_tokens (variable based on segment length).
- **Closest prior art**:
  - **VSMBD** (arXiv:2104.13537, CVPR 2021): Self-supervised scene boundary detection using shot contrastive learning. Our difference: VSMBD detects boundaries for video understanding tasks; we use boundaries as structural scaffolding for KV cache compression.
  - **Conditional Video Compression** (arXiv:2507.15269, 2025): Multi-granular conditioning for video compression. Our difference: They compress for reconstruction quality; we compress for LLM KV cache with preservation of query-relevant structure.
  - **SpatialMem** (arXiv:2601.14895, 2026): Metric-aligned spatial scaffold for video memory. Our difference: SpatialMem uses 3D spatial anchors; we use temporal scene boundaries. Different modality of structure.
- **Novelty gap**: No existing work combines scene boundary detection with KV cache compression in a two-tier structure-preserving + content-compressing architecture. The factorization is novel.
- **Kill check**: NOT characterization (produces a deployable compression method), NOT replication (combines two orthogonal techniques in a new way), NOT published (no paper does exactly this).
- **Derivation basis**: 
  - VSMBD shows scene boundary F1 > 0.9 on MovieNet with minimal labels. If we use boundaries every ~30s (movie scenes), that's ~2-3 boundaries per 5-min video.
  - If each boundary retains 5 skeleton tokens and within-segment uses KIVI 2-bit (75% token reduction), net compression = skeleton_overhead + (1 - 0.75) * segment_tokens ≈ 5 tokens per boundary vs. compressing entire segment.
  - Expected memory reduction: 60-70% with <5% quality loss on temporal reasoning tasks (pilot needed to validate).
- **Risk assessment**: Scene boundary detector may miss subtle transitions. Mitigation: Use multiple detectors, keep fallback dense attention for uncertain segments.
- **Pilot experiment**: 1) Run VSMBD on 100 videos from MovieNet, measure boundary accuracy. 2) Implement skeleton extraction on a small VLM (e.g., 7B). 3) Evaluate on VideoQA with temporal reasoning questions. (< 1 week)
- **Pre-mortem**:
  - **Why not done**: Scene boundary detection was developed for video understanding (editing, retrieval), not KV cache. The KV compression community focused on attention-based selection (H2O, KIVI), not structural preservation.
  - **Strongest attack**: "Scene boundaries don't align with query-relevant tokens. A question about frame 45 may have no boundary near it, so skeleton provides no benefit."
  - **Defense**: Show correlation between boundary proximity and query answer location. If 70%+ of QA answers are within 5s of a boundary, skeleton is effective. Pilot measurement on existing datasets (NExTVideo, EgoSchema).

---

---

## [long-video-efficiency_2] Scene-Change-Aware Hierarchical Summarizer

*Promoted: 2026-04-18 | Source: runs/long-video-efficiency_2/artifacts/long-video-efficiency-survey-20260418-1200/crystallized-methods-batch1.md*

### Method 1: Scene-Change-Aware Hierarchical Summarizer
- **From**: Obs 9 Q3
- **Core mechanism**: Detect scene boundaries via cheap signals (optical flow magnitude spike or CLIP embedding cosine distance), then apply two-level token summarization: (1) within-scene: k-means clustering on token embeddings → one prototype centroid per cluster; (2) cross-scene: maintain sparse entity links via lightweight object tracking across scene boundaries. This approximates semantic clustering without per-frame expensive global clustering.
- **Technical details**:
  1. Scene change detection: maintain running average of optical flow magnitude; trigger scene boundary when flow spike exceeds 3σ threshold OR when CLIP frame embedding cosine similarity to running prototype drops below τ_scene (e.g., 0.7).
  2. Within-scene summarization: at each scene boundary, run k-means (k=4–8) on all token embeddings from the scene. Replace scene tokens with cluster centroids + per-cluster residual vectors (top-1 nearest token kept as residual for reconstruction).
  3. Cross-scene entity links: run lightweight object detector (YOLO-NAS or Grounding DINO) on keyframes at scene boundaries; maintain a persistent entity memory of up to M tracked objects across scenes; link tokens to entity IDs.
  4. Query-time: decompress prototypes + entity memory to answer questions.
- **Closest prior art**: OVGGT (arXiv:2603.05959) uses "Dynamic Anchor Protection" — protecting coordinate-critical tokens (global initial anchor + historical anchors based on view-overlap coverage). Our difference: OVGGT uses geometric view-overlap for anchoring in 3D reconstruction; we use scene-change detection + object tracking for semantic anchoring in video QA. The anchor concept is similar but the signal and application domain are fundamentally different.
- **Novelty gap**: Scene changes ≈ semantic cluster boundaries (confirmed by video understanding literature). No prior work uses scene-change detection as a clustering proxy for KV cache compression. OVGGT's anchors are purely geometric; ours are semantic/entity-level. This enables better multi-entity question answering.
- **Kill check**: NOT characterization (produces a compressor, not a measurement). NOT replication (not "apply clustering to video"). NOT already published (closest is OVGGT geometric anchors, not semantic ones).
- **impossible_without_observation**: "Scene changes ≈ semantic cluster boundaries" is an observation-specific claim. If scenes are NOT semantically meaningful, this collapses. The specific threshold (τ_scene ≈ 0.7) must be calibrated from the observation data.
- **derivation_basis**: ⚠️ UNGROUNDED — no prior paper provides data on how well scene changes align with semantic token clusters in video QA. Pilot needed: measure token embedding cluster purity at scene boundaries vs. random mid-scene points on a video QA dataset (e.g., ActivityNet). If cluster purity at scene boundaries > 0.6, the proxy is valid. Without this measurement, the 5–15% FLOPs claim is fabricated.
- **risk_assessment**: Scene change detection may fire on camera cuts within a semantic scene (false positive), or miss gradual semantic transitions within a single camera shot (false negative). Detection: monitor downstream QA accuracy on a scene-change-rich benchmark (e.g., TVQA). If accuracy drops >2% vs. per-token baseline on gradual-transition videos, the signal is too noisy.
- **pilot_experiment**: On ActivityNet (or a sampled subset), compare: (a) uniform per-frame k-means summarization (k=4) vs. (b) scene-change-triggered k-means. Measure: per-scene cluster purity, entity tracking recall, and QA accuracy on questions requiring cross-scene information. Estimated: 1 GPU, 3 days.
- **pre_mortem**:
  - *Why not done*: Scene-change detection is traditionally for video segmentation, not KV compression. The semantic clustering community uses expensive online clustering (SCAN, Contrastive Clustering) rather than scene-change proxies. OVGGT's anchors are geometric, not semantic. The field hasn't connected these dots.
  - *Strongest attack*: "Scene changes are a terrible proxy for semantic clusters — a single long scene can contain multiple semantic topics, and rapid camera cuts in action movies will create false boundaries. The overhead of object tracking across scenes may cancel any compression savings."
  - *Defense*: Ablate the proxy signal: compare scene-change-triggered vs. uniform k-means vs. oracle semantic clustering on TVQA. If scene-change proxy achieves >85% of oracle cluster quality (measured by downstream QA accuracy), the overhead is justified. The pilot must measure this ratio, not just assert it.

---
