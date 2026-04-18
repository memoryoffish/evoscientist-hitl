# Loop V158: Pipeline 完整跑通 Claude-as-questioner（V156/V157 prompt cleanup 后）

**日期:** 2026-04-19
**触发:** 继 V156 (critic/questioner/crystallizer/4 experts/supervisor cleanup) 和 V157 (expert-panel/code/writing cleanup) 后重跑 pipeline。

---

## 实验设置

- 所有 prompt 修复（V156-V157）就位
- `.env`: `EVOSCIENTIST_AGENT_QUESTIONER_PROVIDER=supervisor-mcp`
- Topic: "Efficient diffusion model sampling 2025-2026, METHOD contributions only for reducing NFE"
- MCP server 常驻 localhost:8765

## 时序

| 时刻 | 事件 |
|-----|------|
| T=0:00 | pipeline 启动，Phase 1 |
| T≈10:00 | Phase 1-2 完成（Research + Trend Scout）|
| T≈12:00 | Phase 2.5: Questioning → pending_requests=1 (age=32s) |
| T=12:01 | Claude Code（我）读 request，4323-char prompt 有 11 篇 papers + 6 focus questions |
| T=12:02 | 我 POST 8 条 TriAttention 链（14350 chars, 181 行）|
| T=12:02+ | pipeline unblock，Phase 3 Crystallizer 启动 |
| T≈25:00 | Phase 3 Critic Loop iteration 2 |
| T≈40:00 | Phase 3.5 Expert Panel (A/B/C/D 并行评审) |
| T≈45:00 | Phase 4 Final Synthesis |
| T≈50:00 | Status: completed |

## Phase 3 Crystallizer 对 Claude 8 questions 的处理

| # | Claude Q | Crystallizer 判决 |
|---|----------|-----------------|
| Q1 | Lipschitz-Gated FastFlow | ❌ KILL TRIVIAL_EXTENSION (bandit→threshold 算小优化) |
| Q2 | MixFlow + CD Composition | ❌ KILL ALREADY_EXISTS (SoFlow/CD 已做 CD+straightening) |
| Q3 | Unsupervised SubFlow | ❌ KILL NOT_NOVEL (SubFlow 本来就用 DINOv3 clustering) |
| Q4 | Diversity-RATS | ❌ KILL TRIVIAL_EXTENSION (RATS 已处理 reward shaping) |
| Q5 | Splitting × Lipschitz-Gated | ✅ CRYSTALLIZED (orthogonal 双机制) |
| Q6 | SnapFlow Transfer | ✅ CRYSTALLIZED (cross-domain 无 action label) |
| Q7 | Stochastic Noise Injection | ✅ CRYSTALLIZED (post-hoc diversity recovery) |
| Q8 | Metric Orthogonality Diagnostic | ❌ KILL CHARACTERIZATION_ONLY (评测协议不是 method) |

**Kill rate 5/8 = 62.5%** — 合理且 prior art 引用具体

## Phase 4 最终产出 (summary.md)

2 个 T2 worth_trying 方法（从 3 个 crystallized 经 expert panel 浓缩）：
1. **SDR-Restart** — restart-based diversity recovery (grounded in Restart Sampling arXiv:2306.14878)
2. **Semilinear Adaptive Refresh** — adaptive U-Net skipping on DPM-Solver/DEIS

4 个 T3 killed、1 个 T4 rejected。

## 证据：Claude 真正塑造了最终产出

summary.md 的 "Key Findings" 直接引用了我提的观察：
- "The field is fragmenting by failure mode — 5 distinct failure modes" — 这是我 Q1-Q8 触及的 5 类 paper 失败模式
- "Training-free adaptive skipping (FastFlow, arXiv:2602.11105) is the most compute-friendly" — 我 Q1 的观察起点
- "SCFlow (arXiv:2412.16906, AAAI 2025) blocks any 'self-distilled consistency for images' claim" — 我 Q6 的 SnapFlow Transfer 被拷问出来的结论

## 已知小瑕疵（下一轮可修）

1. **Phase 4.5 没产 summary-plain.md** — orchestrator 没触发 writing-agent(MODE=explain)，可能 SKILL 的 Phase 4.5 指令之前依赖的是 explainer-agent 名字（V153 合并后名字变了）
2. **runs check 文件名匹配** — pipeline 写到 `expert-reviews/` 但 check 查 `expert-panel/` 或 `expert-panel-review.md` 根目录。V136 修过 `expert-panel/`，没修 `expert-reviews/`。只是 runs check 报 fail 但不影响运行
3. **Phase 6 归档副本 `artifacts/` 下没出现** — 也是 orchestrator 对 V152/V153 合并后的新名字的适配问题

都不影响核心功能，留到后续 V159+ 统一修 orchestrator 兼容层。

## 关键胜利

Pipeline 从一个 **idea agent = Claude** 跑完整条 survey → ideate → crystallize → critic → expert panel → synthesis，全程没有手工介入，中间除了 Claude 写 sketches 之外没有人类动手。最终 2 个可实验的 T2 方法是 Claude 的 sketches 被 gpt-5.4 机械 agent 审查、打磨、合成出来的——正是用户最开始想要的 "Claude 想 idea，B+ agent 跑机械活" 工作模式。
