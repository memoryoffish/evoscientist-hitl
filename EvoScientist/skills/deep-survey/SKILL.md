---
name: deep-survey
description: "Iterative research paradigm with critic loop: research → critique → dig deeper → repeat until genuinely novel insights and actionable ideas emerge. Stops only when the critic-agent approves."
---

## Survey Modes

Before starting, the orchestrator MUST select a survey mode:

### Lite Mode (Default — no GPU required)
- All phases run as text-based analysis
- No code-agent involvement
- Critic loop is pure text critique
- Suitable for: initial exploration, literature review, idea brainstorming
- Output: survey report + idea list (unvalidated)

### Full Mode (requires GPU/compute)
- Phase 3 includes **pilot code validation** for borderline ideas
- code-agent writes minimal experiments (<50 lines, <10 min) to test core assumptions
- Ideas that fail pilot validation are killed with empirical evidence
- Suitable for: serious research planning, pre-experiment validation
- Output: survey report + validated idea list + pilot experiment results

The user selects mode at the start. If not specified, default to **Lite**.

# Deep Survey — Iterative Research with Critic Loop

A multi-phase literature survey with **mandatory critic evaluation** that forces
iterative deepening. The research-agent produces findings; the critic-agent
rejects shallow work and demands specifics. The loop continues until the
checklist gate passes or 5 iterations are reached.

## When to Use This Skill

- User asks to survey, investigate, or research a topic area
- User wants genuinely novel insights, not a surface-level summary
- User wants experiment ideas that haven't been published yet

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           ORCHESTRATOR                                   │
│                                                                          │
│  Phase 1─1.5─2   Phase 2.25    Phase 2.5        Phase 3 (critic loop)  │
│  ┌──────────┐   ┌──────────┐ ┌────────────┐ ┌───────────────────────┐  │
│  │ research- │──▶│ gap-map  │─▶│ questioner │─▶│ ┌───────────┐ ┌────┐│  │
│  │ +trend    │   │ (覆盖矩阵)│ │(WHY?+gap)  │ │ │crystallizer│→│crit││  │
│  │ scout 🔥  │   └──────────┘ │            │ │ │(SO WHAT?)  │ │eval ││  │
│  └──────────┘                 └────────────┘ │ │kills ≥30%  │ │PASS ││  │
│                                    │  └─────────────┘ │/FAIL/PIVOT│  │  │
│                                    │    kills ≥30%     └─────┬────┘  │  │
│                                    │    characterization  │    │     │  │
│                                    │                      ▼    │     │  │
│                                    │               ┌──────────┐│     │  │
│                                    │               │ research ││     │  │
│                                    │               │ (deeper) │┘     │  │
│                                    │               └──────────┘      │  │
│                                    └─────────────────────────────────┘  │
│  Phase 3.5                                                              │
│  ┌──────────────┐                                                       │
│  │ expert-panel  │◀──── (after critic PASS / checklist gate)            │
│  │ (4 experts:   │                                                       │
│  │  A=systems    │   Phase 4                                            │
│  │  B=theory     │   ┌──────────────────────────────────────────┐       │
│  │  C=clarity    │   │ /artifacts/{topic}-survey/               │       │
│  │  D=prior art) │──▶│   ├── iterations/iteration-N.md           │       │
│  └──────────────┘   │   ├── critic-reviews/critic-N.md          │       │
│                      │   ├── crystallized-methods.md             │       │
│                      │   ├── killed-ideas.md                     │       │
│                      │   ├── pilot-results/ [Full Mode]          │       │
│                      │   ├── figures/{paper}/fig_N_pP.png        │       │
│                      │   ├── landscape.md   (knowledge base)     │       │
│                      │   ├── deep-analysis.md                    │       │
│                      │   ├── summary.md  ← PRIMARY DELIVERABLE   │       │
│                      │   ├── report.md   (detailed)              │       │
│                      │   └── gap-map.md  (coverage matrix)       │       │
│                      └──────────────────────────────────────────┘       │
│  Phase 4.5                                                              │
│  ┌──────────────┐                                                       │
│  │ explainer     │◀──── (after Phase 4 complete)                        │
│  │ (mechanism    │   ┌──────────────────────────────────────────┐       │
│  │  TriAttn 5段  │──▶│ /artifacts/{topic}-survey/                │       │
│  │  + Mermaid)   │   │   └── summary-plain.md  (ML researcher)  │       │
│  └──────────────┘   └──────────────────────────────────────────┘       │
│  Phase 5                                                                │
│  ┌──────────────┐                                                       │
│  │ translator    │◀──── (after Phase 4.5 complete)                      │
│  │ (EN→ZH)      │   ┌──────────────────────────────────────────┐       │
│  │ tech terms    │──▶│ /artifacts/{topic}-survey/zh/             │       │
│  │ preserved     │   │   ├── summary.zh.md                      │       │
│  │               │   │   ├── summary-plain.zh.md                │       │
│  └──────────────┘   │   └── report.zh.md                        │       │
│                      └──────────────────────────────────────────┘       │
│  Phase 6                                                                │
│  ┌──────────────┐                                                       │
│  │ archive       │◀──── (after Phase 5 complete)                        │
│  │ (cp to root)  │   ┌──────────────────────────────────────────┐       │
│  │ merge if      │──▶│ /project-root/artifacts/{topic}-survey/   │       │
│  │ exists        │   │   (complete copy for cross-run browsing)  │       │
│  └──────────────┘   └──────────────────────────────────────────┘       │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## ⚠️ MANDATORY SUBAGENT DISPATCH (code-enforced by PhaseGateMiddleware)

**Key artifacts in this pipeline are code-protected**. You (the main/orchestrator agent) **CANNOT write them directly** — any `write_file`/`edit_file` call targeting these paths will be **rejected** by `PhaseGateMiddleware` with an error. You MUST delegate to the designated subagent via the `task` tool. The subagent then writes the artifact using ITS OWN model — which may be overridden (e.g. `supervisor-mcp` routing the LLM call to a human supervisor via Claude Code).

| Phase | Protected artifact | Required subagent | Required tool call |
|-------|-------------------|-------------------|-------------------|
| 2.5 | `*/questions.md` | `questioner-agent` | `task(subagent_type="questioner-agent", description=...)` |
| 3 | `*/crystallized-methods*.md` | `method-crystallizer-agent` | `task(subagent_type="method-crystallizer-agent", ...)` |
| 3 | `*/critic-reviews/critic-*.md` | `critic-agent` | `task(subagent_type="critic-agent", ...)` |
| 3.5 | `*/expert-panel-review*.md` | `expert-panel-agent` | `task(subagent_type="expert-panel-agent", ...)` |
| 4 | `*/summary.md` | `writing-agent` | `task(subagent_type="writing-agent", ...)` |
| 4.5 | `*/summary-plain.md` | `writing-agent` (MODE: explain) | `task(subagent_type="writing-agent", description="MODE: explain\n...")` |

**Dispatch pattern (copy-paste):**

```python
# At the start of Phase 2.5 — do NOT write questions.md yourself
task(
    subagent_type="questioner-agent",
    description="""
    Phase 2.5 for topic: <topic>.

    Deep-analysis observations (copy key excerpts from deep-analysis.md):
    <paste observations here>

    Gap-map summary (copy the ❌ and 🟡 cells):
    <paste gap-map excerpts here>

    Prior-art vicinity output (if any):
    <paste PA check results>

    Generate 15-20 method sketches using the TriAttention pattern
    (Observation → Hypothesis → Experiment Design → Mechanism).
    Save to questions.md in the topic workspace.
    """
)
```

**Why this enforcement exists:** `.env` lets operators assign different models to each agent (e.g. `EVOSCIENTIST_AGENT_QUESTIONER_PROVIDER=supervisor-mcp` makes the idea-proposing subagent answered by a human via MCP queue). If the main agent writes `questions.md` inline using its own model, that configuration is silently ignored. PhaseGate closes this loophole at code level.

**What the subagent does:** receives the `task` description, runs with its configured model, has full write access to protected artifacts (it's not subject to PhaseGate). When the subagent finishes, control returns to the main agent with the output.

---

## Supervisor Note Protocol (apply at every Phase transition)

Before starting each Phase, check for a supervisor note AND report your current phase:
```
1. Call report_phase("Phase N") — this updates the run status so the supervisor
   can see real-time progress without needing to infer from artifact filenames.
2. Read {workspace_root}/supervisor-note.md (if it exists)
3. If non-empty: announce "📋 Supervisor note:" + content
4. Treat as HIGH-PRIORITY guidance — overrides the default plan
5. Act on it before proceeding with the Phase
6. Do NOT delete the note after reading — keep it for audit
```
The supervisor note is written by a human in another terminal using the supervisor-agent.
It may say "focus on X only", "check arXiv:2501.XXXXX", "skip Phase 4.5", etc.

---

## Phase 1: Initial Broad Search (1 iteration)

**Goal:** Build a foundation — taxonomy, key papers, key people.

### Recency Requirement ⭐ CRITICAL

**至少 50% 的论文必须来自最近 12 个月。** 调研不是考古——如果 paper list 里大部分
是 2+ 年前的老论文，gap map 会漏掉近期工作，导致 questioner 瞄准假空白。
在 Phase 1 结束时检查：如果近 12 个月论文占比 < 50%，必须补搜直到达标。

### Steps (research-agent)

1. **Broad search** with `semantic_scholar_search`:
   - Query the field with `year_range` set to recent 2-3 years
   - Find **30-50** representative papers across sub-areas — 不缺 token，宁多勿少
   - **Per-subtopic completeness:** 识别出领域的所有子方向后，每个子方向至少搜 5-8 篇。
     例如 KV cache 领域有 quantization / eviction / merging / system-level 四个子方向，
     每个子方向至少 5 篇 → 至少 20 篇。如果某个子方向只找到 2-3 篇，说明搜索不充分，
     换关键词继续搜直到找全。
   - **Recency check:** At least 50% of these must be from the last 12 months

2. **Latest work** with `arxiv_search(sort_by='relevance')`:
   - Search each sub-area with specific `ti:` queries
   - Also do a `sort_by='submitted_date'` sweep for very recent work
   - **Prioritize 2025-2026 papers** — these are most likely to fill gap map cells

3. **Category mapping** with `think_tool`:
   - Group into paradigms. Identify rising vs declining approaches.

4. **Key researchers** with `semantic_scholar_author`:
   - Look up 3-5 most prolific authors from the papers found
   - Note their h-index, latest work, trajectory

5. **Save initial landscape** to `/artifacts/{topic}-survey/landscape.md`

### Phase 1 Output
This is the foundation. It does NOT need critic review — it's just the starting material.

---

## Phase 1.5: Trend Scout (after landscape, before deep reading) ⭐ NEW

**Goal:** 捕获最新 90 天内的社区热点——论文、GitHub 开源项目、HuggingFace 模型/空间。
让后续 idea 优先建立在最前沿的工作上，而不是 1-2 年前的经典论文。

### Why This Phase Exists

Phase 1 靠 arxiv_search 和 semantic_scholar 搜论文，但这两个来源有盲区：
- 刚放上 arxiv 但还没被引用的论文（Semantic Scholar 搜不到）
- 有代码实现但还没写论文的工作（GitHub 上的 repo）
- 社区关注度高但学术引用还没跟上的工作（HuggingFace trending）
- PapersWithCode 上刷了 SOTA 但还没被综述收录的工作

这些恰恰是 gap map 最容易漏掉的——也是最容易产出 novel idea 的方向。

### Steps (research-agent)

1. **Very recent arxiv sweep** with `arxiv_search`:
   - Search the topic with `sort_by='submitted_date'` to get the latest submissions
   - Focus on papers from the **last 90 days** (3 months)
   - Run 3-5 different query variations (e.g., for KV cache:
     "KV cache compression", "key value quantization LLM", "attention memory efficient")
   - **Target: find at least 5 papers not already in landscape.md**

2. **GitHub trending repos** with `tavily_search`:
   - Query: `"{topic keywords}" site:github.com stars` (find popular repos)
   - Query: `"{topic keywords}" github implementation 2026` (find recent implementations)
   - Query: `"{topic keywords}" github awesome list` (find curated collections)
   - For each repo found with >50 stars: note the approach, whether it has a paper,
     and what makes it popular (speed? simplicity? SOTA results?)
   - **Look for repos WITHOUT papers** — these are ideas the community is exploring
     but academia hasn't formalized yet

3. **HuggingFace trending** with `tavily_search`:
   - Query: `"{topic keywords}" site:huggingface.co` (models, spaces, papers)
   - Query: `"{topic keywords}" huggingface trending model` (community attention)
   - Note: HuggingFace papers page (huggingface.co/papers) shows daily trending papers
   - **Look for models/spaces that implement novel techniques** — high download count
     or likes = community validation of the approach

4. **PapersWithCode SOTA check** with `tavily_search`:
   - Query: `"{topic keywords}" site:paperswithcode.com`
   - Check if any SOTA benchmarks were recently updated
   - New SOTA entries = active competition = promising research direction

5. **Synthesize trend report** with `think_tool`:
   - Classify discoveries into:
     - 🔥 **Hot papers** (last 90 days, high community attention)
     - 🛠️ **Active repos** (GitHub, with code, no paper yet)
     - 📈 **Rising trends** (new SOTA, HuggingFace trending)
     - 💡 **Contrarian signals** (community excited but academia skeptical, or vice versa)

6. **Update landscape.md**:
   - Add a `## Trend Scout Findings` section at the bottom of landscape.md
   - Mark each entry with source: [arxiv-new], [github], [huggingface], [paperswithcode]
   - These entries get **priority for deep reading in Phase 2**

### Key Rules

- Trend scout findings that overlap with existing landscape entries → skip, not duplicate
- GitHub repos without papers: note as "implementation-only, no formal publication"
  — these are still valid for gap map (they fill a ❌ cell even without a paper)
- **Phase 2 deep reading MUST include at least 2 papers from trend scout findings**
  — this ensures the latest work influences idea generation
- If trend scout finds ≥3 papers that landscape.md missed: re-run Phase 1 recency
  check (50% from last 12 months rule)

### Phase 1.5 Output

Additions to landscape.md (trend scout section). No separate file needed.
This feeds directly into Phase 2 paper selection.

---

## Phase 2: Deep Reading (iterative — read until diminishing returns)

**Goal:** Read the actual papers, not just abstracts. Extract real data.
Separate what goes into KNOWLEDGE BASE vs what goes into DEEP ANALYSIS.
**We are NOT token-constrained.** Read as many papers as the landscape provides.

### Two distinct outputs:

**landscape.md (知识库)** — 大家都知道的现象，作为背景知识存放：
- "注意力稀疏度在深层更高" ← 这是常识，放知识库
- "KV cache 可以压缩到 2-bit" ← 这是已知结论，放知识库
- 方法分类、性能对比表、人物关系 ← 都是知识库

**deep-analysis.md (真正的深度分析)** — 只放这些内容：
- 论文中有意思的猜想和未验证假设
- 消融实验中反直觉的数据点
- 跨论文对比时发现的矛盾或异常
- 数学原理的推导和直觉解释
- "为什么这个数字是这样？" 类型的提问
- 对这些提问设计的验证实验

**判断标准：如果一个 finding 不能引出一个 "为什么？" 的问题，它就是知识库内容，不是 deep analysis。**

### Reading Strategy: Structured by Knowledge Area

**不是"挑几篇精读"，而是按知识区块系统性地读。**

精读采用 **知识区块 × 最低篇数** 的结构：
- **每个知识区块（子方向）：至少精读 3 篇**——1 篇经典 + 1 篇最新 + 1 篇不同角度
- **Idea 方向（你想提 idea 的子方向）：至少精读 5 篇**——必须把这个方向的 landscape 读全，
  否则 crystallizer 阶段才发现 prior art 就太晚了
- **总量目标：15-20 篇精读**，视领域大小浮动

例如 KV cache 领域：
| 知识区块 | 精读篇数 | 说明 |
|----------|----------|------|
| Eviction policies | 3 篇 | StreamingLLM + ChunkKV + PrHS |
| Quantization | 5 篇 ← idea 方向 | KIVI + KVQuant + MILLION + IsoQuant + Don't Waste Bits! |
| Hybrid approaches | 5 篇 ← idea 方向 | ZSMerge + KVzip + Cocktail + KV-CAR + MixKVQ |
| System-level | 3 篇 | vLLM + ForkKV + TokenDance |
| Attention sink | 3 篇 | StreamingLLM + Softpick + Secondary Sinks |

### Steps (research-agent)

1. **Identify knowledge areas** from landscape.md with `think_tool`:
   - 将 landscape 中的论文按子方向分组
   - 标记哪些子方向是 **idea 方向**（你打算在这里提新方法的）→ 精读 5 篇
   - 其余子方向是 **背景知识** → 精读 3 篇
   - 如果某个子方向论文数 < 要求的精读数，**说明 Phase 1 搜索不充分**，
     先补搜到足够再开始精读

2. **Parse each paper** with `parse_paper_pdf(mode='sections')`:
   - Focus on Experiments, Results, Ablation, Conclusion sections
   - Extract ALL tables verbatim — these contain the real data

3. **Analyze figures** with `analyze_paper_figures`:
   - For each paper, analyze up to 5 key figures
   - Set `analysis_focus` to what you're investigating
   - Extract EXACT numbers from charts, not vague trends

4. **Extract figures SELECTIVELY** with `extract_paper_figures`:
   - **不要每篇都提图。** 只在以下情况提取 figure 到 `/artifacts/{topic}-survey/figures/`：
     - 图中包含 **反直觉的数据点**（deep-analysis 级别的发现）
     - 图中包含 **跨方法对比** 且数据支撑你的 idea 方向
     - 图是 **架构图** 且你要基于它提方法
     - 图中有 **消融实验结果** 且某个维度表现异常
   - 如果一篇论文的图都是常规内容（训练曲线、loss 下降等），**跳过提图**
   - ⭐ **MANDATORY**: Set `analysis_focus` to the research topic — DO NOT leave empty.
     Without `analysis_focus`, the vision model will NOT analyze figures, producing empty index.md.
     Example: `analysis_focus="LoRA initialization methods and rank allocation strategies"`
   - **Quality check:** After extraction, verify that `index.md` files contain
     actual analysis content (not just metadata). If a paper's main results table
     or architecture figure is missing, re-run with a more specific `analysis_focus`.

5. **Follow citation chains** with `semantic_scholar_citations`:
   - For each of the top 8-10 papers, get forward citations (who built on this?)
   - Look for very recent papers citing the classics — these are the frontier
   - Follow at least 2 hops: Paper A → cited by B → cited by C
   - Any new paper discovered here that's from the last 6 months → add to landscape

6. **Extract and CLASSIFY findings** with `think_tool`:

   #### → Goes to landscape.md (知识库):
   | Type | Example |
   |------|---------|
   | Known fact | "StreamingLLM: 4 sink tokens sufficient across models" |
   | Performance number | "H2O achieves 5× compression, 29× speedup" |
   | Method description | "KIVI uses asymmetric 2-bit quantization" |

   #### → Goes to deep-analysis.md (真正的分析):
   | Type | Example |
   |------|---------|
   | Surprising ablation | "Removing X drops BLEU 34.2→31.8 (-7%), but ONLY on seq >4K — on shorter seqs, removing X IMPROVES by 1.2%. WHY?" |
   | Unexplained asymmetry | "2-bit Key quant loses 0.3 PPL, 2-bit Value loses 8.7 PPL — 29× difference. No paper explains the mechanism. Is it because Key encodes position (RoPE) while Value encodes content?" |
   | Cross-paper contradiction | "H2O says greedy ≈ optimal, but StreamingLLM shows positional sinks dominate. If both are true, greedy should select sinks, but H2O's greedy is content-based. HOW does it still work?" |
   | Interesting hypothesis from paper | "KVSculpt mentions 'curvature landscape' but doesn't connect it to lottery ticket hypothesis. Is there a KV lottery ticket — a small subset of heads that carry all the information?" |
   | Mathematical insight | "CLLA's cross-layer sharing works because adjacent layers have cosine similarity >0.95 on KV. This means the KV manifold is low-rank. Can we derive a theoretical bound on compressibility from the rank?" |

7. **Save SEPARATELY:**
   - Knowledge base additions → update `/artifacts/{topic}-survey/landscape.md`
   - Deep analysis → `/artifacts/{topic}-survey/deep-analysis.md`
   - Extracted figures → `/artifacts/{topic}-survey/figures/` (already saved by step 4)

8. **Iterate by sub-topic completeness** (repeat steps 1-7 for gaps):
   - 迭代条件不是"发现新论文"，而是 **子方向覆盖度不够**
   - 检查每个 idea 方向：这个方向的所有主要方法都读了吗？
     例如 KV cache quantization 有 layer-wise / head-wise / channel-wise / token-wise
     四种粒度，如果你只读了 layer-wise 的论文，必须把 head-wise 等也搜全读完
   - **具体操作：** 对每个 idea 方向，列出该方向的所有子分支 → 检查每个子分支是否
     至少有 1 篇代表论文 → 缺的子分支用 arxiv_search + semantic_scholar 补搜 → 精读
   - **Stop when**: 所有 idea 方向的子分支都至少有 1 篇代表论文被精读，
     且背景知识区块都达到 3 篇最低线
   - Each iteration updates landscape.md and deep-analysis.md incrementally

---

## Phase 2.25: Gap Map (after deep reading, before questioning) ⭐ NEW

**Goal:** 在提 idea 之前，先画清楚"哪些已经做了、哪些没人做"。
让 Phase 2.5 的 method sketches 精准对准空白区域，而不是盲目提再被 kill。

### Why This Phase Exists

Phase 1 的 8 轮 loop 暴露：10 个 method sketches 有 7-8 个死在 prior art 面前。
根因是 questioner 不知道 coverage 情况，盲目从观察推 idea。
Gap map 把"已覆盖"和"空白"可视化，让后续每个 idea 有明确的"填空"目标。

### Step 0: Prior Art Sweep (MANDATORY before building gap map) ⭐ CRITICAL

**问题背景：** v9 测试中 gap map 初始版本漏了 5 篇 2025 近期论文（ReSpec, RASD, SAGE,
ASDT, CAS-Spec），导致 questioner 瞄准"假空白"，前 2 轮 iteration 全部浪费。

**做法：** 在构建覆盖矩阵之前，research-agent 必须执行一轮全面的补充文献搜索：
1. **搜索最近 12 个月的论文**（用 arXiv, Semantic Scholar, Google Scholar）
   - 查询策略：用 landscape.md 中已知方法的关键词交叉搜索
   - 例如：如果领域是 speculative decoding，搜 "speculative decoding 2025"、
     "draft model verification tree"、"retrieval augmented speculative" 等
   - **Recency enforcement:** 确认 landscape.md 中近 12 个月论文占比 ≥ 50%，
     不达标则继续补搜直到达标
2. **每个 gap map 轴至少搜 3 个不同查询**，确保覆盖不同命名习惯
3. **记录搜索查询和结果数**到 landscape.md 底部的 "Prior Art Sweep Log" section
4. **如果发现 landscape.md 遗漏的论文（≥3 篇），必须先更新 landscape.md 再构建 gap map**

**判断标准：** 如果 sweep 找到的论文让 landscape.md 增加 >20% 新 entry，
说明 Phase 1-2 的搜索不充分。此时 gap map 应在更新后的 landscape 基础上构建。

### Steps (research-agent + think_tool)

1. **从 landscape.md 提取 method 维度**，建立 2-3 个正交轴：
   - 轴的选择取决于领域。例如：
     - KV cache: 压缩方式(quantization/eviction/sharing) × 粒度(token/channel/head/layer) × 模态(text/video/multimodal)
     - SSM: 架构类型(pure SSM/hybrid/attention) × 任务(language/vision/multimodal) × 优化目标(speed/quality/memory)
   - 每个轴 3-5 个值，总组合数 30-100 格

2. **填表**：对每个组合格子，标记：
   - ✅ **已覆盖** — 有论文直接做了（标注 paper name + arXiv ID）
   - 🟡 **部分覆盖** — 有论文间接涉及但非主要贡献
   - ❌ **空白** — 无论文覆盖
   - ⚠️ **理论上不可行** — 有原因说明为什么这个组合没意义

3. **识别高价值空白**：从 ❌ 格子中筛选：
   - 相邻格子有 ✅（说明技术路线可行，只是没人做这个组合）
   - 有应用需求（不是纯学术好奇）
   - 不是 ⚠️ 理论不可行的变体

4. **保存 gap map** 到 `/artifacts/{topic}-survey/gap-map.md`：
   ```
   # Prior Art Coverage Map
   > {topic} | Generated: {date}

   ## 维度定义
   - 轴 1: ...（3-5 values）
   - 轴 2: ...（3-5 values）
   - 轴 3: ...（如适用）

   ## Coverage Matrix
   |  | 轴2-val1 | 轴2-val2 | 轴2-val3 |
   |--|----------|----------|----------|
   | 轴1-val1 | ✅ Paper A [arXiv] | ❌ | 🟡 Paper B |
   | 轴1-val2 | ❌ | ✅ Paper C | ❌ |

   ## 高价值空白（排序）
   1. [轴1-val2 × 轴2-val1]: 空白原因分析 + 可行性判断
   2. [轴1-val1 × 轴2-val2]: ...

   ## 理论不可行区域
   - [组合]: 原因
   ```

### Key Rules

- Gap map 必须基于 Phase 2 读过的论文，不能凭空想象 coverage
- 标记 ✅ 时必须给出 paper name + arXiv ID（可验证）
- 高价值空白数量控制在 3-8 个（太多说明轴选得太细）
- **Gap map 传递给 Phase 2.5 questioner**——questioner 的 method sketches 必须对准空白格子

---

## Phase 2.5: Questioning (after deep reading + gap map, before critic loop) ⭐ KEY PHASE

**Goal:** Turn raw observations into probing questions, testable hypotheses,
and experiment designs. This is where ideas are BORN — not from brainstorming,
but from asking "WHY?" about specific empirical patterns.

### The TriAttention Pattern (研究的正确姿势)

```
具体的反直觉观察 (e.g., "RoPE前bigram内聚")
    ↓ WHY?
假设 (e.g., "相邻token共享位置编码子空间")
    ↓ IF TRUE, THEN...
可验证预测 (e.g., "把bigram当单元不会丢失语义")
    ↓ EXPLOIT IT
方法 (e.g., TriAttention — 三元注意力)
```

**Bad pattern (大套):** "注意力稀疏" → "所以可以压缩" (everyone knows this)
**Good pattern:** "Layer 25+ head 3,7,12 稀疏度 >98% 但 head 5 只有 31%，
且 head 5 对应的 attention sink 恰好在句子边界" → "句子边界 token 是不是
deep layer 的必要锚点？消融：只保留句子边界 token 在 deep layer 的 KV"

### Steps

1. **Collect observations** from Phase 2 deep analysis — ONLY keep observations
   that are specific enough (have WHERE, WHEN, HOW MUCH, WHY SURPRISING)

2. **Load gap-map.md** from Phase 2.25. Questioner MUST read the coverage matrix
   before generating method sketches. The ❌ (gap) and 🟡 (partial) cells are
   the priority targets — method sketches that land on ✅ (covered) cells will
   be killed immediately. Think of the gap map as a "no-fly zone" overlay:
   any sketch that duplicates a ✅ cell is wasted effort.

3. **Send to questioner-agent** — *MANDATORY SUBAGENT CALL*, not inline work.
   Use the `Task` tool:
   ```
   Task(
     subagent_type="questioner-agent",
     description="Phase 2.5 sketching for {topic}",
     prompt="<full context: observations + gap-map + PA-vicinity output>"
   )
   ```
   Do NOT write `questions.md` yourself — the questioner-agent has its own
   model (possibly overridden via `EVOSCIENTIST_AGENT_QUESTIONER_*` env vars
   including `supervisor-mcp` routing to a human supervisor / Claude Code).
   Bypassing the subagent call means the main agent's model is used, which
   defeats the whole point of per-agent model configuration.

   For each observation, questioner generates:
   - 3+ probing questions (each with hypothesis + experiment design)
   - At least 2 questions that lead to method sketches (from DIFFERENT angles —
     e.g., one signal-based method and one architecture-based method, not two
     variations of the same mechanism). More initial method sketches = more
     material for the crystallizer to work with. Aim for **15-20** total method
     sketches across all observations. More initial sketches = higher chance
     of 4+ surviving the full pipeline. Historical kill rates:
     v9: 10 sketches → 1 METHOD; v10: 8 → 1; v11: 12 → 2.
     At ~80% total kill rate, you need 15-20 to get 3-4 survivors.
   - **METHOD-orientation requirement:** At least 80% of generated question
     chains MUST include a concrete method sketch (architecture, algorithm,
     training procedure). Pure characterization questions ("how does X
     behave?") without a METHOD proposal do NOT count toward the 15-20 target.
   - **Gap targeting requirement:** Each method sketch MUST cite which gap-map
     cell(s) it addresses (e.g., "targets ❌ at [Axis1=X, Axis2=Y]"). Sketches
     that cannot point to a specific gap cell should be deprioritized or dropped.
   - **Paradigm diversity requirement:** Method sketches MUST span at least 3
     different paradigms (e.g., quantization, eviction, architecture, training,
     system/pipeline). If all sketches are variants of the same paradigm
     (e.g., 4 different quantization routing strategies), force at least 2
     sketches from orthogonal paradigms before proceeding.
   - **Portfolio saturation constraint:** Read supervisor-note.md section
     "Method Categories Already Tried" before generating sketches. For any
     paradigm with ≥5 prior portfolio methods, cap NEW sketches in that
     paradigm at 2 maximum. Redirect the remaining sketch budget to
     paradigms listed under "Underexplored Method Categories". This prevents
     re-saturating already-crowded paradigm buckets across runs.
   - **Recency boost requirement:** At least 30% of method sketches MUST build
     on papers from the **last 6 months** (not just cite them — the method should
     extend, combine, or challenge a recent paper's core contribution). Ideas
     that build on 1-2 year old papers are more likely to have prior art.
     Prefer building on Trend Scout findings (Phase 1.5) — these are the
     freshest signals with the least competition.
   - Falsification criteria (what would disprove the hypothesis)

4. **Prior Art Vicinity check (NEW — MANDATORY)** — before finalizing each Q3 method sketch:
   - Run **3** targeted arXiv searches for the proposed method using `arxiv_search` or `tavily_search`:
     1. Exact mechanism query: `"[core mechanism name]" arXiv 2024 2025`
     2. Combination query: `"[technique A] + [technique B]" arXiv [topic domain]`
     3. Semantic alias query: `[synonym or related term for mechanism] [model family] efficiency`
        *(arXiv titles rarely use the exact name you coined — search the underlying idea, not just the name)*
   - **False-negative mitigation**: if search results contain papers with different names but
     identical mechanisms (e.g., "adaptive sparsity" vs "dynamic pruning"), treat as prior art.
     Check the method section of the top 3 results, not just titles.
   - Record search results inline in questions.md as `Prior Art Vicinity:` field
   - **If a search returns a paper that fully implements the proposed method: DROP the sketch immediately.**
     Mark the sketch as `**STATUS: DROPPED — Prior Art**` in questions.md.
     **Log the drop to killed-ideas.md under `## Prior Art Vicinity Drops (Phase 2.5)` section.**
   - If closest prior art only partially overlaps: keep the sketch and note the novelty delta
     in a `Novelty Delta:` field (e.g., "KIVI does 2-bit quantization but not per-head routing")
   - This eliminates obvious duplicates at Phase 2.5, saving multiple Phase 3 iterations
   - Target: ≥ 30% of initial sketches killed here (pre-Phase-3 kill rate)

5. **Filter questions** — keep only questions where:
   - The experiment is doable in 2-4 weeks
   - The hypothesis is falsifiable
   - The method sketch follows DIRECTLY from the observation (not forced)
   - The method sketch targets a gap-map ❌ or 🟡 cell (not a ✅ cell)
   - The Prior Art Vicinity check did NOT find a full duplicate

7. **Save questions** to `/artifacts/{topic}-survey/questions.md`

8. These questions become the SEED for critic loop Phase 3 — they replace
   the old "brainstorm ideas" approach. Ideas must be BORN from questions,
   not invented from thin air.

### Example Output from Questioner

```markdown
## Observation: KVSculpt同层内head MSE差异467×

**Why surprising:** 同一层的head共享相同输入，为什么压缩敏感性差这么多？
预期差异应该在10×以内。

### Q1: 高敏感head和低敏感head在功能上有什么区别？
- **假设**: 高敏感head是"检索头"（负责long-range retrieval），
  低敏感head是"局部头"（只看nearby tokens）
- **实验**: 对LLaMA-2-7B逐head分析attention pattern，
  计算每个head的平均attention距离，与MSE敏感性做相关分析
- **如果成立**: r > 0.7 → 检索头确实更敏感
- **如果不成立**: r < 0.3 → 敏感性由其他因素决定（值得继续追问）
- **成本**: 1 GPU, 2天

### Q2: 如果只保护高敏感head（前10%），其余激进压缩，会怎样？
- **假设**: 保护467×中的"头部"head就够了，长尾可以激进压缩
- **实验**: Top-10% head保持FP16，其余2-bit量化；比较uniform 2-bit
- **如果成立**: PPL差 < 0.5 → 确认head-aware压缩有效
- **如果不成立**: PPL差 > 2.0 → 敏感性不是二元的，需要更细的分级
- **成本**: 1 GPU, 3天

### Q3 (方法): Head-Sensitivity-Routed Compression
- **方法**: 用pilot batch的MSE作为routing signal，给每个head分配不同精度
  高敏感→FP16，中→4bit，低→2bit，extreme低→直接evict
- **为什么直接推出**: 467×差异意味着uniform策略浪费了大量bit在不需要的head上
- **与KVSculpt区别**: KVSculpt用蒸馏优化权重，这里用sensitivity做routing不需要训练
- **Prior Art Vicinity** (arXiv pre-check):
  - Query 1: `"head-wise KV cache quantization routing" arXiv 2024 2025` → Found: KIVI (2-bit per-group, no head-level routing), Don't Waste Bits! (token-level not head-level)
  - Query 2: `"sensitivity-based precision assignment KV cache" arXiv` → No direct match
  - **Novelty Delta**: KIVI and similar work use uniform precision per group; no prior work uses MSE sensitivity as a per-head routing signal. PROCEED.
- **Gap Map target**: ❌ at [Compression Strategy=Adaptive, Granularity=Head-level]
```

---

## Phase 3: Critic Loop (2-5 iterations, MUST NOT rubber-stamp at max) ⭐ THE CORE

╔══════════════════════════════════════════════════════════════════════╗
║  ⛔ PHASE 3 GATE — PRE-TRIAGE BEFORE FIRST CRITIC ITERATION        ║
║                                                                      ║
║  STEP 1: Count all method sketches from Phase 2.5 questions.md     ║
║  STEP 2: Subtract any Prior Art Vicinity drops (DROPPED sketches)  ║
║  STEP 3:                                                             ║
║    IF remaining ideas > 8:                                          ║
║      → Rank ALL by: mechanism_specificity × insight × feasibility  ║
║      → Keep top 8 only (or fewer if some are clearly weak)        ║
║      → Kill the rest: log to killed-ideas.md ## Pre-Triage Kills  ║
║      → ONLY THEN begin iteration 1                                  ║
║    IF ideas ≤ 8: proceed to iteration 1 directly                   ║
║                                                                      ║
║  Skipping pre-triage = method flooding = diluted expert panel       ║
║  (detectable via runs funnel and runs stats)                        ║
╚══════════════════════════════════════════════════════════════════════╝

**THIS IS THE MOST IMPORTANT PHASE.** The critic-agent evaluates what
research-agent produced and sends it back with specific demands.

**⚠️ 到达迭代上限 ≠ 自动 PASS。** 如果第 5 轮迭代结束时 idea 仍然质量不够，
必须输出 WARNING 而不是假装 PASS。达到上限只是说明"时间到了"，不是说明"质量够了"。

**IMPORTANT:** In Phase 3, method-crystallizer-agent runs at the START of every
critic loop iteration (not as a separate phase). The critic evaluates:
- The observation→question→hypothesis→method chain is logically tight
- The method DIRECTLY follows from the observation (not forced)
- The **contribution type** is METHOD or THEORY→ALGO (pure characterization = auto-REJECT)
- The **method novelty** — closest prior art is identified and difference is fundamental
- The experiments are well-designed with clear falsification criteria

### Loop Protocol

```
for iteration in 1..5:
    1. Send research findings + proposed ideas to **method-crystallizer-agent** FIRST
       - Crystallizer classifies each idea: METHOD / THEORY→ALGO / CHARACTERIZATION / REPLICATION
       - CHARACTERIZATION and REPLICATION ideas are killed or transformed
       - Only surviving ideas proceed to critic
       - Save crystallizer output to `/artifacts/{topic}-survey/crystallized-methods.md`
       - **⚠️ Log crystallizer kills (MANDATORY):** For every idea killed or
         transformed by the crystallizer, add an entry to killed-ideas.md under
         `## Crystallizer Kills (Phase 3)` section. Format:
         `| Idea name | Original type | Reason for kill |`
         This ensures `runs funnel` can track crystallizer stage accurately and
         the audit trail is complete. Do NOT skip logging — even "transformed" ideas
         should be logged if the original was CHARACTERIZATION/REPLICATION type.
    
    2. Send crystallized ideas to **critic-agent**
       - Critic evaluates: novelty, depth, method novelty, actionability, cross-insight
       - Critic can now READ papers via parse_paper_pdf to verify prior art claims
       - **Derivation check (before PASS):** For each idea's expected_improvement,
         verify that a derivation chain exists WITH a concrete first step. The critic
         must check: (a) Does the derivation cite a specific paper table/figure?
         (b) Does it show the arithmetic from that baseline to the expected number?
         Example of ACCEPTABLE derivation: "R-KV achieves 105% at 16% cache (Table 1).
         Our method adds textual signals → if textual captures 20% of cases geometric
         misses (estimated from reasoning loop frequency in MATH-500), then
         105% × 1.02-1.05 ≈ 107-110%."
         Example of UNACCEPTABLE derivation: "+3-5% over StreamingLLM" (no source table,
         no arithmetic, no reasoning for the range).
         If derivation is missing but derivable (prior art data exists), mandate REVISE
         with specific demand: "Derive from [Paper X Table Y] using [calculation]."
         "Magnitude unknown — pilot needed" is ONLY acceptable when NO cited paper
         provides relevant baseline data to extrapolate from.
       - Critic returns JSON verdict: PASS / REVISE / FAIL / PIVOT
    
    3. Verdict handling:
       - **PASS** (checklist gate — see below): break → go to Phase 3.5
       - **REVISE**: research-agent must address ALL items in "dig_deeper"
         **⚠️ REVISE cap (NEW — prevents zombie ideas):** Track REVISE count per idea.
         If the same idea has received REVISE verdict in ≥ 2 consecutive iterations
         WITHOUT a score increase: auto-kill the idea. Log it to killed-ideas.md under
         `## Critic Kills (Phase 3)` with note `[REVISE-capped — no score improvement
         after 2 REVISE cycles]`. Do NOT continue to loop a stalled idea.
       - **FAIL**: research-agent must redo entire section
       - **PIVOT**: research direction is fundamentally unable to produce methods.
         Orchestrator must change angle — different paper set, different research question,
         or switch from theory to systems. Reset iteration counter.
    
    4. [Full Mode Only] **Pilot Validation** for borderline ideas (critic score 5-7):
       - Delegate to code-agent: write minimal experiment (<50 lines, <10 min)
       - If pilot succeeds: idea survives with empirical backing
       - If pilot fails: idea killed with evidence ("assumption X is false because Y")
       - Save pilot results to `/artifacts/{topic}-survey/pilot-results/`
    
    Key: critic's "dig_deeper" list becomes research-agent's TODO for next iteration
    Key: method-crystallizer runs EVERY iteration, not as a separate phase
    
    **⚡ Fast-PASS shortcut (NEW — reduces average Phase 3 time by ~40%):**
    - If iteration 1 overall score ≥ 8.0 AND checklist gate passes AND ≥ 2 METHOD
      ideas survived crystallizer → SKIP remaining iterations, go directly to Phase 3.5.
    - Rationale: If the ideas are already excellent after one pass, additional
      iterations add marginal value while costing 10-20 extra minutes.
    - Exception: If Expert D finds prior art at Phase 3.5, loop back to Phase 3.
    
    **🔴 dig_deeper item cap (NEW — prevents revision scope creep):**
    - Critic's `dig_deeper` list MUST contain ≤ 3 items per idea.
    - Force the critic to identify the 3 most critical blockers only. Long lists
      cause research-agent to write 3000+ words per revision, consuming 15+ minutes.
    - If there are >3 issues, rank by severity and drop the least critical.
    - Orchestrator MUST reject any critic output with >3 dig_deeper items per idea.
    
    **📉 Convergence Kill (NEW — exits stalled iterations early):**
    - After each iteration, compute: score_delta = score(N) − score(N−1).
    - If score_delta < 0.3 for a REVISE idea across 2 consecutive iterations →
      that idea is STALLED. Kill it. Log: "killed — score did not improve after
      2 iterations of revision (stalled at X.X → X.X → X.X)."
    - Rationale: If an idea can't improve 0.3 points across 2 attempts, another
      attempt is unlikely to help. Invest tokens in other ideas instead.
    
    **Early Kill Protocol (avoid wasting iterations on thin-novelty ideas):**
    - After iteration 1, critic MUST tag each idea as NOVEL, INCREMENTAL, or THIN.
      Tag based on: Does the idea have a mechanism insight, or is it "combine A+B
      with learned weights"? INCREMENTAL = valid but thin novelty.
    - After iteration 2: any idea still tagged INCREMENTAL → auto-kill. Log to
      killed-ideas with reason "novelty did not improve after 2 iterations."
      Rationale: HIM-style ideas consume 5+ iterations of revision only to be
      rejected at expert panel. Kill early, invest tokens in new ideas instead.
    - Exception: If the INCREMENTAL idea has a validated pilot (Full Mode), keep it.
    
    **Method Count Cap (prevent method flooding):**
    - **PRE-TRIAGE (before Phase 3 begins):** If Phase 2.5 questioner produces >8 ideas,
      orchestrator MUST rank and cut to top 8 before the first critic iteration.
      Use this quick heuristic: mechanism_specificity × cross_paper_insight × feasibility.
      Kill the bottom ideas with reason "pre-triage cut — reduced to 8 before Phase 3."
      **Log all pre-triage kills to killed-ideas.md under `## Pre-Triage Kills` section.**
    - After critic iteration 1, if >8 ideas have PASS status, apply TRIAGE:
      1. Rank all PASS ideas by critic score
      2. Keep top 8 (or fewer if there are NOVEL-tagged ideas below the cut)
      3. Auto-kill the rest with reason "below triage cut after method count cap"
      4. Exception: any NOVEL-tagged idea below the cut survives if score ≥ 5.5
    - Rationale: 14+ methods flooding the expert panel dilutes review quality.
      Better to deeply review 8 strong methods than shallowly review 15.
    
    **Combination Synergy Enforcement (see C2 in checklist):**
    - Critic MUST apply the Combination Synergy Gate to every "A + B" method.
    - Methods without proven synergy use threshold  7.5 (not 6.0).
    - Methods with no synergy argument at all: capped at 5.5 (auto-REVISE).
    
    **Panel Funnel Rule (send more ideas to expert panel):**
    - The checklist gate (score ≥ 6) determines when the critic loop STOPS.
    - But which ideas go to expert panel is separate: send ALL ideas that are
      METHOD type AND survived crystallizer AND critic score ≥ 5.0 (not 6.0),
      subject to the Method Count Cap above (max 8 to panel).
    - Minimum: send at least the top 3 surviving ideas to expert panel, even if
      only 1-2 meet the full checklist gate.
    
    5. **MANDATORY: Save iteration snapshot** after EACH iteration completes:
       - Save to `/artifacts/{topic}-survey/iterations/iteration-{N}.md`
       - Include: ideas entering this iteration, crystallizer verdicts, critic verdict,
         score, and dig_deeper items
       - This creates an audit trail showing how ideas evolved across iterations
       - Do NOT skip this step — iteration files are needed for progress tracking
```

### Checklist Gate (replaces score ≥ 7 as stopping condition)

The critic loop stops (PASS) when ALL of the following are true:

- [ ] At least 1 idea has contribution_type = METHOD or THEORY_TO_ALGO
- [ ] At least 1 idea has passed method-crystallizer (not killed as CHARACTERIZATION)
- [ ] At least 1 idea has closest_prior_art identified and novelty justified
- [ ] [Full Mode] At least 1 idea's core assumption validated by pilot code
- [ ] Critic overall score ≥ 6 (lowered from 7 because checklist is the real gate)
- [ ] No CRITICAL rejections remain unaddressed

**⚠️ 达到迭代上限（5 轮）时的处理——这一点必须严格：**

到第 5 轮还没 PASS，意味着 idea 质量确实不够。此时 **禁止降低标准强行 PASS**。
正确做法：
1. 输出 **WARNING: checklist gate not fully satisfied** flag in summary.md
2. 把所有 idea 按当前状态输出（标注哪些是 REVISE 状态、哪些 PASS）
3. 在 summary.md 顶部明确写出："本轮未达到 PASS 标准，以下 idea 需要进一步改进"
4. 让用户决定是否手动继续

**绝对禁止的反模式：**
- ❌ 第 5 轮自动把 score 5.5 的 idea 标为 PASS（凑数）
- ❌ 把"经过 5 轮迭代"当作质量证明（迭代次数 ≠ 质量）
- ❌ 把 REVISE 状态的 idea 重新标记为 PASS 只因为到了上限

### Conference Review Calibration ⭐ NEW

**Critic 的审稿标准应该对齐真实学术会议。** 在评审每个 idea 时，critic-agent 应该：

1. **搜索相关会议的 review comments** with `tavily_search`:
   - 查询: `"{method keywords}" site:openreview.net` (ICLR, NeurIPS reviews)
   - 查询: `"{method keywords}" reviewer comments rejection reason`
   - 目的：学习真实 reviewer 会从哪些角度攻击这类 idea
   - 例如：如果 idea 是 "per-head quantization routing"，搜索 OpenReview 上类似
     方法被 reviewer 批评的点（"marginal improvement"、"limited novelty over X"、
     "missing comparison with Y"）

2. **用搜到的 reviewer 攻击模式来检验自己的 idea：**
   - 如果 reviewer 经常说 "this is incremental over X" → 检查我们的 idea 是否也是
   - 如果 reviewer 经常说 "missing ablation on Y" → 确保我们的实验设计包含了 Y
   - 如果 reviewer 经常说 "the baseline comparison is unfair" → 确保 baselines 公平

3. **在 critic review 中引用具体的 conference feedback：**
   - 好的 critic review: "OpenReview 上对 MixKVQ 的 review 指出 'query-aware routing
     adds inference latency that negates compression benefits.' 我们的 OAQR 是 offline
     routing 所以不受此影响——但需要在 pilot 中验证 offline routing table 的 cache miss。"
   - 差的 critic review: "This idea is novel." (没有引用任何 external evidence)

### What the Critic Evaluates

#### A. Novelty of Findings
- Are the "findings" just restating paper abstracts? → REJECT
- Are there cross-paper patterns visible ONLY from comparing multiple papers? → REQUIRED
- Did research-agent find contradictions between papers? → BONUS

#### B. Depth of Analysis
- Every number must be exact (not "significant" but "3.2%")
- Ablation tables must be reproduced from the paper, not summarized
- Failure modes must be specific conditions, not vague disclaimers

#### C. Novelty of Ideas
- Critic MUST search arXiv/S2 for each proposed idea
- If a paper already does it → REJECT that idea with the conflicting paper ID
- Ideas must explain WHY the combination would work, not just WHAT to combine

#### C2. Combination Synergy Gate ⭐ NEW

Many method sketches are "combine Paper A's technique with Paper B's technique."
These are valid research contributions but must demonstrate **synergy** — the
combination must be more than the sum of parts. Without this gate, 90%+ of
sketches pass because any 2 published methods can be combined.

**For every "A + B" combination method, critic MUST verify ONE of these:**

1. **Multiplicative benefit**: A and B compress orthogonal axes (e.g., A evicts
   tokens, B quantizes remaining → compression multiplies). Critic must verify
   the axes are truly orthogonal with arithmetic.

2. **Mutual weakness fix**: A has weakness W₁ that B specifically addresses, OR
   B has weakness W₂ that A specifically addresses. Critic must name the specific
   weakness and how the other method fixes it.

3. **Emergent capability**: The combination enables something NEITHER method can
   do alone (not just "both benefits together"). Example: per-head quantization
   precision enables safety-aware compression that uniform quantization cannot.

**If none of the 3 synergy criteria is met → score capped at 5.5 (auto-REVISE).**
Rationale: "A is good, B is good, so A+B should be better" is not a research
contribution. The critic must demand WHY A+B > A + B individually.

**Scoring adjustment for combination methods:**
- Combination with proven synergy (1 of 3 above): normal scoring (threshold 6.0)
- Combination with claimed but unverified synergy: threshold raised to **7.5**
- Combination with no synergy argument: capped at 5.5 (auto-REVISE)

#### D. Cross-Paper Insights
- What patterns emerge ONLY when you compare papers A, B, C together?
- What does Paper A's failure mode + Paper B's success suggest?
- What gap does NO paper address?

### PIVOT Protocol

When the critic issues a PIVOT verdict (typically after 2+ REVISE rounds with
zero METHOD-type ideas), the orchestrator must:

1. **Save current progress** — don't discard the landscape.md and deep-analysis.md
2. **Diagnose why**: Is the problem space too well-explored? Are all methods taken?
   Is the research angle wrong (analysis vs systems)?
3. **Choose a new angle** from critic's pivot_suggestions, or ask the user
4. **Reset Phase 2.5**: questioner-agent generates NEW questions from a different angle
   on the SAME knowledge base (don't redo Phase 1-2)
5. **Resume Phase 3** with fresh ideas, iteration counter resets to 0

PIVOT is NOT failure — it's a strategic redirection. The landscape knowledge is preserved.

### Iteration Examples — 正例 vs 反例

**理解这些例子很重要——它们定义了 critic 的严格程度。**

#### 正例：应该 PASS 的 idea

**Iteration 3 → PASS (Score 8/10):**
```
Idea: Layer-adaptive hybrid (evict in deep layers, quantize in shallow layers)

Critic 的判断过程：
1. ✅ 观察来自跨论文对比: PyramidInfer layer-27 cliff + KIVI per-layer sensitivity
   → 两个独立论文的数据指向同一个 pattern
2. ✅ 方法直接从观察推出: layer-27 之后注意力几乎全在 sink token →
   那些层 evict 非 sink 就够了，不需要量化保留精度
3. ✅ Prior art 搜索: 搜了 "layer-wise hybrid compression" / "adaptive eviction quantization"
   → 没找到。EVICPRESS 和 ZipCache 都是在同一层内 hybrid，不是跨层分工
4. ✅ OpenReview 校验: 搜到 KIVI 的 review 说 "per-layer sensitivity varies 10x but
   the method uses uniform bit-width" → 这正是我们要解决的 gap
5. ✅ 实验设计: LLaMA-2-7B/13B, GSM8K + MATH + LongBench, 对比 uniform 2-bit

→ PASS. 跨论文 insight + 方法直接推出 + 无 prior art + 实验清晰。
```

#### 反例 1：应该 REVISE 但被误判为 PASS

**Iteration 5 → 错误的 PASS (Score 5.5/10):**
```
Idea: Adaptive precision allocation based on token importance

Critic 不应该 PASS 的原因：
1. ❌ "token importance" 没有具体定义（attention score? gradient? activation norm?）
2. ❌ Prior art 搜索不充分: 没搜到 QAQ (arXiv:2403.04643) 已经做了 quality-adaptive quantization
3. ❌ 没有搜 OpenReview: 如果搜了，会发现 QAQ 的 review 说
   "adaptive precision is well-studied in weight quantization, the extension to KV is straightforward"
4. ❌ 实验设计缺 baseline: 没有和 QAQ 比
5. ❌ 到了第 5 轮只是因为"时间到了"，不是因为质量够了

→ 应该是 WARNING + REVISE，不是 PASS。5 轮迭代不是质量背书。
```

#### 反例 2：应该继续 REVISE 而不是 PIVOT

**Iteration 3 → 错误的 PIVOT:**
```
Idea: Semantic chunk + per-channel quantization (SCQ)

Critic 不应该 PIVOT 的原因：
1. 核心 insight 是对的: ChunkKV 的语义分块 + KIVI 的 per-channel 确实没人组合过
2. 问题只是 chunk boundary detection 没写清楚 → 这是 REVISE 不是 PIVOT
3. PIVOT 是给"整个方向走不通"的情况的，不是给"细节不够"的情况的

→ 应该 REVISE，要求具体写出 chunk boundary detection 算法。
```

#### 反例 3：应该 REJECT 但被当成 REVISE 一直迭代

**Iteration 1-5 → 浪费 5 轮在一个注定失败的 idea 上:**
```
Idea: Apply attention sink to diffusion models (ChunkDiffuse)

Critic 应该在 iteration 1 就 REJECT：
1. ❌ "Apply X to Y" 模式：没有解释把 LongLive 的 frame sink 用到 diffusion 时会 BREAK 什么
2. ❌ LongLive (frame sink) 已经存在，这是 REPLICATION 不是 METHOD
3. ❌ 5 轮迭代只是在不断修饰同一个 REPLICATION idea 的包装

→ 应该在 iteration 1 就 REJECT，然后 pivot 到不同方向。
   不要让 REPLICATION idea 消耗 5 轮迭代——这是最大的 token 浪费。
```

### Orchestrator Instructions for the Critic Loop

```
iteration = 0
killed_ideas_log = []

# IMPORTANT: Seed current_ideas with method sketches from Phase 2.5 questioner.
# The questioner generates Q3 method hints for each observation — these must NOT
# be discarded. Feed them as initial ideas into the first crystallizer iteration.
current_ideas = questioner_output.method_sketches  # Q3 entries from questions.md

while iteration < 5:
    iteration += 1
    
    # Step 1: Crystallizer FIRST — force ideas toward METHOD before critic sees them
    crystallized = delegate_to(method-crystallizer-agent, {
        "task": "Crystallize iteration {iteration} ideas into methods",
        "content": current_findings + current_ideas,
        "killed_ideas_so_far": killed_ideas_log,
        "instructions": "Transform every observation chain into a concrete METHOD. "
                       "Kill pure characterization. Search prior art on the METHOD. "
                       "Return crystallized_methods + killed_ideas."
    })
    
    # Accumulate killed ideas for memory
    killed_ideas_log.extend(crystallized.killed_ideas)
    current_ideas = crystallized.crystallized_methods
    
    # Step 2: Critic evaluates CRYSTALLIZED ideas (not raw observations)
    # IMPORTANT: Critic MUST cross-reference killed_ideas_log before giving PASS.
    # If a revised idea shares the SAME CORE MECHANISM as a killed idea
    # (e.g., "R-KV with different λ" is still R-KV), the critic must REJECT it
    # UNLESS the revision introduces a FUNDAMENTALLY DIFFERENT mechanism
    # (not just: new domain, new hyperparameter, new dataset).
    # This prevents ideas killed by crystallizer from being revived by critic.
    critique = delegate_to(critic-agent, {
        "task": "Evaluate crystallized methods for iteration {iteration}",
        "content": current_findings + current_ideas,
        "previous_feedback": previous_critique if iteration > 1 else None,
        "killed_ideas_log": killed_ideas_log,
        "instructions_addendum": "Before giving any idea PASS, check killed_ideas_log. "
                                "If this idea's core mechanism matches a killed idea, "
                                "you MUST explain what FUNDAMENTALLY changed. "
                                "'Different domain' or 'different hyperparameter' is NOT enough."
    })
    
    if critique.verdict == "PASS":
        break
    
    if critique.verdict == "PIVOT":
        # Save killed ideas, diagnose, switch research angle
        save_to(f"/artifacts/{topic}-survey/killed-ideas.md", killed_ideas_log)
        # Reset to Phase 2.5 with pivot_suggestions as new direction
        break
    
    # Step 3: Research-agent addresses feedback, aware of dead ends
    refined = delegate_to(research-agent, {
        "task": "Address critic feedback for iteration {iteration}",
        "feedback": critique,
        "killed_ideas": killed_ideas_log,
        "instructions": "You MUST address every item in 'dig_deeper'. "
                       "You MUST replace every item in 'rejections'. "
                       "Search for NEW papers if needed. Read MORE paper sections. "
                       "Do NOT just rephrase — go actually find new data. "
                       "AVOID directions already in killed_ideas — they are dead ends."
    })
    
    current_findings = refined.findings
    current_ideas = refined.ideas
    
    # Save iteration progress
    save_to(f"/artifacts/{topic}-survey/iterations/iteration-{iteration}.md", refined)
    save_to(f"/artifacts/{topic}-survey/critic-reviews/critic-{iteration}.md", critique)

# After loop ends, save killed ideas for cross-survey memory
save_to(f"/artifacts/{topic}-survey/killed-ideas.md", killed_ideas_log)

# ─── Phase 3.5 → Phase 4 → Phase 4.5 → Phase 5 follow after this loop ───
# See sections below for expert panel, synthesis, plain-language explainer, and translation.
# IMPORTANT: Phase 4.5 (explainer) and Phase 5 (translation) are MANDATORY — do NOT skip.
# The orchestrator MUST call writing-agent with MODE: explain then MODE: translate
# after summary.md is written (V153 merged explainer + translator into writing-agent).
```

### Phase 4.5 Orchestrator Pseudocode (MANDATORY — runs after Phase 4)

```
# Phase 4.5: Plain-language explainer — MUST run after summary.md exists
plain_inputs = {
    "summary":          read(f"/artifacts/{topic}-survey/summary.md"),
    "crystallized":     read(f"/artifacts/{topic}-survey/crystallized-methods.md"),
    "killed":           read_if_exists(f"/artifacts/{topic}-survey/killed-ideas.md"),
}

plain = task(subagent_type="writing-agent", description=f"""MODE: explain

Produce the mechanism-level (TriAttention 五段论) plain explanation of summary.md
for ML-peer audience (NOT outsiders — no library/notebook analogies).
Every METHOD needs 5-part chain + Mermaid dataflow + mechanism ASCII.

Inputs:
- summary.md: {plain_inputs['summary']}
- crystallized-methods.md: {plain_inputs['crystallized']}
- killed-ideas.md (optional): {plain_inputs.get('killed','<none>')}

Save to /artifacts/{topic}-survey/summary-plain.md
""")
save_to(f"/artifacts/{topic}-survey/summary-plain.md", plain)

# Sanity checks on the plain-language output
plain_text = read(f"/artifacts/{topic}-survey/summary-plain.md")
assert "```mermaid" in plain_text, "Phase 4.5 FAILED: no Mermaid diagrams produced"
assert count_occurrences(plain_text, "## Idea") >= count_method_ideas(summary), \
    "Phase 4.5 FAILED: not every METHOD idea has a plain-language section"
```

### Phase 5 Orchestrator Pseudocode (MANDATORY — runs after Phase 4.5)

```
# Phase 5: Translation — MUST run after summary.md, summary-plain.md and killed-ideas.md exist
files_to_translate = [
    f"/artifacts/{topic}-survey/summary.md",
    f"/artifacts/{topic}-survey/summary-plain.md",
    f"/artifacts/{topic}-survey/killed-ideas.md",
]

for file_path in files_to_translate:
    if file_exists(file_path):
        translated = task(subagent_type="writing-agent", description=f"""MODE: translate

Translate the following file to Chinese. Keep technical terms in English
(with Chinese annotation in parentheses on first occurrence). Do NOT modify
content — only translate. Preserve code blocks, arXiv IDs, table values,
method names as-is.

File path: {file_path}
Content:
{read(file_path)}
""")
        zh_path = file_path.replace(f"/artifacts/{topic}-survey/",
                                     f"/artifacts/{topic}-survey/zh/")
        save_to(zh_path, translated)

# Verify zh/ directory is non-empty
assert len(list_files(f"/artifacts/{topic}-survey/zh/")) > 0, \
    "Phase 5 FAILED: zh/ directory is empty. Translation did not run."
```

---

## Phase 3.5: Expert Panel Review (after critic PASS, before final synthesis)

**Goal:** Have 3 independent experts stress-test every approved idea for clarity,
feasibility, and logical soundness. Ideas that confuse experts get rewritten.

### Why This Phase Exists

The critic-agent checks novelty and depth. But a novel, deep idea can still be:
- Impossible to implement in practice (Expert A catches this)
- Logically shaky under scrutiny (Expert B catches this)
- Incomprehensible to anyone outside the sub-field (Expert C catches this)

### Protocol

**Architecture: Experts A/B/C/D run in separate independent subagent contexts.**
Each expert sees ONLY the idea list, never other experts' reviews. The aggregator
(expert-panel-agent) combines the 4 independent verdicts after all experts finish.
This guarantees zero anchoring bias between experts.

```
# After critic PASS:
1. Collect all critic-approved ideas (with tier, diagram, metrics)
2. FILTER: Remove any idea whose core mechanism matches an entry in
   killed_ideas_log. Only ideas that survived BOTH crystallizer AND
   critic should reach the expert panel. If the critic approved an idea
   that the crystallizer killed (flow leak), drop it here and log the
   inconsistency to killed-ideas.md.

3. INDEPENDENT EXPERT REVIEWS (4 separate subagent calls, each sees only the idea list):
   a. Call expert-a-agent with ONLY the filtered idea list → get expert_a JSON
   b. Call expert-b-agent with ONLY the filtered idea list → get expert_b JSON
   c. Call expert-c-agent with ONLY the filtered idea list → get expert_c JSON
   d. Call expert-d-agent with ONLY the filtered idea list → get expert_d JSON
   ⚠ Do NOT pass one expert's result to another expert. Independence is mandatory.

4. AGGREGATE: Call expert-panel-agent with all 4 expert JSONs combined.
   expert-panel-agent applies verdict rules and returns per-idea panel_verdict.
   Save full combined result (all 4 expert reviews + aggregated verdicts) to
   /artifacts/{topic}-survey/expert-panel-review.md

5. For ideas with panel verdict = REVISE:
   - Send revision_demands back to research-agent
   - Research-agent rewrites the idea (clearer explanation, fix logic gaps, add missing steps)

   ╔══════════════════════════════════════════════════════════════════════╗
   ║  RE-REVIEW IS MANDATORY — DO NOT PROCEED TO PHASE 4 WITHOUT IT     ║
   ║                                                                      ║
   ║  After revising, re-run all 4 experts + aggregator on revised idea. ║
   ║  Save result to:                                                     ║
   ║    /artifacts/{topic}-survey/expert-panel-review-revised.md        ║
   ║                                                                      ║
   ║  CHECKLIST before Phase 4:                                          ║
   ║  [ ] expert-panel-review.md written (initial review)               ║
   ║  [ ] expert-panel-review-revised.md written (re-review) ← REQUIRED ║
   ║  [ ] Only ideas with re-review PASS go to Phase 4                  ║
   ║                                                                      ║
   ║  Re-review REVISE again → REJECT (no infinite loops)                ║
   ║  Skipping = compliance violation (detectable via runs stats)        ║
   ╚══════════════════════════════════════════════════════════════════════╝

6. For ideas with panel verdict = REJECT:
   - Research-agent MAY propose a reframed version (pivot the contribution angle)
   - If reframed: the reframed idea MUST go back through the critic loop (Phase 3)
     from iteration 1, then re-enter the full expert panel if it passes the critic.
     A reframed idea is a NEW idea — it does NOT inherit the original's approval.
   - If no viable reframe: DROP the idea entirely and log to killed-ideas.md.
   - IMPORTANT: Reframed ideas NEVER go directly into final output without
     passing both the critic loop AND expert panel review.

7. (Already done in step 4.) expert-panel-review.md is written after aggregation.
```

### What Gets Checked

| Expert | Agent | Kills ideas that are... | Example demand |
|--------|-------|-------------------------|----------------|
| **A (Systems)** | `expert-a-agent` | Unbuildable, missing pipeline steps | "Your diagram skips the frame-pair detection step — HOW do you identify causal frames?" |
| **B (Theory)** | `expert-b-agent` | Logically unsound, metrics from thin air | "You claim 15% improvement but cite no basis — R-KV's 10%→100% is for text reasoning, not video" |
| **C (Clarity)** | `expert-c-agent` | Confusing, jargon-heavy, unclear motivation | "I read this 3 times and still don't know what 'causal frame head' means — define it with an example" |
| **D (Prior Art)** | `expert-d-agent` | Duplicate of existing published method | "This is EVICPRESS (arXiv:2412.XXXXX) with a different dataset — not novel" |

### Key Rules

**If Expert C says CONFUSING, the idea MUST be rewritten** — no exceptions.
An idea that only its author can understand is not publishable.

**If Expert D says DUPLICATE (with paper ID), the idea is auto-REJECTED.**
A contribution that already exists in the literature cannot be published.

**All 4 experts review independently — zero cross-contamination.**
Each expert (A/B/C/D) is a separate subagent invocation that sees ONLY the ideas.

---

## Phase 4: Final Synthesis (after expert panel PASS)

```
╔══════════════════════════════════════════════════════════════════════╗
║  ⛔ PHASE 4 GATE — VERIFY BEFORE READING FURTHER                    ║
║                                                                      ║
║  STEP 1: Open expert-panel-review.md                                ║
║  STEP 2: Count any idea with panel verdict = REVISE                 ║
║  STEP 3:                                                             ║
║    IF REVISE count > 0 AND expert-panel-review-revised.md MISSING:  ║
║      → DO NOT CONTINUE TO PHASE 4                                   ║
║      → call report_phase("Phase 3.5-rerev")                        ║
║      → rewrite REVISE ideas, re-run all 4 experts                   ║
║      → save result to expert-panel-review-revised.md               ║
║      → THEN return to this Phase 4 section                          ║
║    IF re-review exists: use its verdicts (not original panel)        ║
║    IF no REVISE verdicts: proceed normally                           ║
║                                                                      ║
║  Re-review REVISE again → REJECT (no infinite loops)                ║
╚══════════════════════════════════════════════════════════════════════╝
```

**Goal:** Produce TWO deliverables — a concise summary.md (the primary read) and a detailed report.md (for deep dives).

### Steps

1. **Build comparison table** with `compare_papers`:
   - Include ALL papers read deeply, with exact metrics
   - Axes: method, compression_ratio, accuracy_delta, speed, failure_mode

2. **Compile summary.md FIRST** — to `/artifacts/{topic}-survey/summary.md`:
   This is the PRIMARY deliverable. The user reads ONLY this file unless they want details.
   ```
   # {Topic} — Research Summary
   > Critic Score: X/10 | Iterations: N | Date: {date}

   ## 核心发现 (3-5 bullet points, each with exact numbers)

   ## 关键图表 → Idea 映射
   Reference actual extracted figures from `/artifacts/{topic}-survey/figures/`.
   Each row links to the saved image file:
   | 图表 | 来源论文 | 图表洞察 | 对应 Idea | Tier |
   |------|----------|----------|-----------|------|
   | ![fig](figures/{paper}/fig_1_p3.png) | Paper Name | What this figure reveals | Idea X | T1 |

   ## Experiment Ideas (按 Tier 分组)

   **Readiness Legend (auto-assigned from expert panel verdict — do NOT override manually):**
   - 🟢 **PILOT_VALIDATED**: Core assumption verified by pilot experiment [Full Mode only]
   - 🟡 **PANEL_APPROVED**: Expert panel PASS (all 4 experts approve or re-review PASS)
   - 🟠 **PANEL_REVISE**: Expert panel REVISE and revision done but NOT re-reviewed
   - 🔴 **HYPOTHESIS_ONLY**: Observation chain exists but no expert panel approval yet
   
   IMPORTANT: Readiness is determined by expert panel verdict, not by critic score.
   An idea that received REVISE from the panel and was revised but NOT re-reviewed
   gets 🟠 (not 🟡). Only ideas with explicit PASS from panel (or PASS on re-review)
   get 🟡. Never mark an idea 🟢 unless a pilot experiment was actually run.

   ### T1: 肯定能行 (Guaranteed — 有历史先例/数学保证)

   #### Idea X: [name]
   > one-line summary
   > **贡献类型**: METHOD | **最近相关工作**: [paper] | **本质区别**: [1-2句]
   > **Readiness**: 🟢/🟡/🔴

   **观察→方法 逻辑链:**
   观察: [specific empirical fact] → WHY? → 假设: [...] → 方法: [...]

   **Architecture / Pipeline:**
   ```
   [ASCII diagram showing the method pipeline, data flow, or model architecture]
   e.g.:
   Input Video → Scene Detector → Redundancy Map
                                      ↓
                    KV Cache ← Adaptive Compression ← Per-layer MSE Signal
                       ↓
                  LLM Decoder → Output
   ```
   - **依据**: [具体历史先例或理论推导，引用论文+数据]
   - **数据集**: ... | **Baseline**: ... | **预期指标**: ... (含推导)
   - **预期指标推导**: [MANDATORY — back-of-envelope calculation showing HOW you arrived at the number. Reference specific paper tables/figures as basis.]
   - **Pilot 实验**: [最小验证实验，< 1周 1 GPU]

   ### T2: 值得一试 (Worth Trying — 逻辑完整，无直接先例)
   #### Idea Y: [name]
   > one-line summary
   > **贡献类型**: METHOD | **最近相关工作**: [paper] | **本质区别**: [1-2句]
   > **Readiness**: 🟢/🟡/🔴

   **观察→方法 逻辑链:**
   观察: [...] → WHY? → 假设: [...] → 方法: [...]

   **Architecture / Pipeline:**
   ```
   [ASCII diagram]
   ```
   - **依据**: [跨论文洞察链]
   - **数据集**: ... | **Baseline**: ... | **预期指标**: ...
   - **预期指标推导**: [MANDATORY]
   - **Pilot 实验**: [最小验证实验]

   ### T3: 别有创新 (Creative Breakthrough — 高风险高回报)
   #### Idea Z: [name]
   > one-line summary
   > **贡献类型**: METHOD | **最近相关工作**: [paper] | **本质区别**: [1-2句]
   > **Readiness**: 🟢/🟡/🔴

   **Architecture / Pipeline:**
   ```
   [ASCII diagram]
   ```
   - **依据**: [创新点 + 风险分析]
   - **数据集**: ... | **Baseline**: ... | **预期指标**: ...
   - **预期指标推导**: [MANDATORY]

   ### T4: 正常有机会 (Has Chance — 需 pilot 验证)
   #### Idea W: [name]
   > one-line summary
   > **Readiness**: 🔴

   **Architecture / Pipeline:**
   ```
   [ASCII diagram]
   ```
   - **依据**: [待验证假设]
   - **数据集**: ... | **Baseline**: ... | **预期指标**: ...
   - **预期指标推导**: [MANDATORY — even for T4, estimate magnitude or say "unknown — pilot needed"]

   ## 推荐研究路线 (Phase 1 → 2 → 3 timeline)

   ## 详细内容索引
   - 完整报告: [report.md](report.md)
   - 方法结晶 (含被杀死的 idea): [crystallized-methods.md](crystallized-methods.md)
   - 迭代过程: [iterations/](iterations/)
   - Critic 评审: [critic-reviews/](critic-reviews/)
   - 论文关键图表: [figures/](figures/)
   ```

3. **Generate killed-ideas.md** — to `/artifacts/{topic}-survey/killed-ideas.md`:
   Compile ALL killed ideas from every stage into one standalone file:
   ```
   # Killed Ideas Log
   
   ## Prior Art Vicinity Drops (Phase 2.5)
   | Sketch | Full Duplicate Paper | arXiv ID |
   
   ## Pre-Triage Kills (before Phase 3)
   | Idea | Kill Reason | Rank (N/M) |
   
   ## Crystallizer Kills (Phase 3)
   | Idea | Kill Reason | Prior Art (if applicable) | Iteration |
   
   ## Critic Kills (Phase 3 iterations)
   | Idea | Kill Reason | Final Score | Iterations Survived |
   
   ## Early Kills (INCREMENTAL tag, iteration 3+)
   | Idea | Reason | Novelty Tag History |
   
   ## Expert Panel Rejects (Phase 3.5)
   | Idea | Panel Verdict | Key Expert Concern |
   
   ## Lessons Learned
   - [pattern]: Why these ideas failed — what to avoid in future surveys
   ```
   This file is essential for audit trail and for the user to understand WHY
   ideas were removed. Do NOT skip this step.
   Log kills from EVERY stage — Prior Art drops, pre-triage, crystallizer, critic, expert panel.

4. **Compile detailed report.md** — to `/artifacts/{topic}-survey/report.md`:
   ```
   # {Topic} Deep Survey Report
   > Generated: {date}
   > Critic Score: X/10 (passed after N iterations)

   ## Executive Summary
   ## 1. Field Landscape & Taxonomy
   ## 2. Key Researchers & Trajectories
   ## 3. Deep Analysis (critic-approved findings only)
      ### 3.1 Cross-Paper Empirical Patterns (with exact numbers)
      ### 3.2 Ablation Insights (reproduced tables)
      ### 3.3 Failure Modes & Contradictions
      ### 3.4 Genuinely Surprising Findings
   ## 4. Experiment Ideas (crystallized + critic-verified + expert-panel-approved)
      - Each idea: contribution_type (METHOD or THEORY→ALGO — no pure characterization)
      - Each idea: tier, method, dataset, baseline, expected metric, WHY it works
      - Each idea: tier_justification with specific evidence
      - Each idea: closest_prior_art + why_not_duplicate
      - Each idea: confirmed NOT published via arXiv/S2 search by critic + Expert D
   ## 5. Key Paper Figures & What They Suggest
      (MUST reference actual extracted figures from figures/ directory)
      For each important figure:
      - Embed: `![description](figures/{paper}/fig_N_pP.png)`
      - Analysis: what the figure shows, exact numbers, and what it implies
      - Connection: which idea(s) this figure motivates or supports
   ## 6. Open Questions & Future Directions
   ## 7. Recommended Reading (top 10)
   ## Appendix: Full Paper List + Iteration History
   ```

4. **Include iteration history** — show how findings evolved across iterations.
   This demonstrates the depth of the research process.

5. **Save killed ideas** to `/artifacts/{topic}-survey/killed-ideas.md`:
   - Every idea killed by method-crystallizer, critic, or expert panel
   - Reason for killing (CHARACTERIZATION / ALREADY_EXISTS / DUPLICATE / etc.)
   - Conflicting paper (if applicable)
   - This file is read by research-agent at the START of future surveys on the same
     topic to avoid proposing the same dead ideas again.
   
   Also save a copy to `/memory/killed-ideas-{topic}.md` for cross-survey memory.

---

## Phase 4.5: Mechanism-Level Explainer (after Phase 4 complete)

**Goal:** 把 summary.md 的密集技术描述展开为机制级讲解。读者是**懂 transformer/attention 但不在本子领域做过研究的 ML 研究者**，不是非专业读者。产出要让他们能在组会上用专业术语复述每个 method 的机制。**这不是中文翻译**（那是 Phase 5），也**不是外行版**——是 TriAttention 风格的 observation → hypothesis → prediction → algorithm → why-sound 展开。

**重要：Phase 4.5 在 Phase 4 全部完成后、Phase 5 之前运行。不参与 idea 生成/评审流程。**

### Why This Phase Exists

summary.md 是投稿级密集文档：一句话就要求读者熟悉 `per-head quant × attention entropy × RoPE phase` 整个 stack。跨子领域的 ML 同行（做 vision、RL、training infra 的研究者）读不懂，但他们有能力也有动机理解机制——他们要的不是图书馆比喻，而是"observation 是什么、假设是什么、算法为什么这样设计、为什么不破坏 softmax 语义"。Phase 4.5 把这条推理链显式铺开。

### Steps (orchestrator)

1. 将以下文件发送给 **writing-agent (MODE: explain)**：
   - `summary.md`（必须）
   - `crystallized-methods.md`（必须，含每个 idea 的完整规格）
   - `killed-ideas.md`（可选，用于"边界"部分）
   - `expert-panel-review.md`（可选，用于"reviewer 会问什么"部分）

2. 输出 `summary-plain.md` 到 `/artifacts/{topic}-survey/summary-plain.md`

3. 产出结构要求（writing-agent 的 MODE: explain 内置，orchestrator 不需要指定）：
   - **背景段** — 2-4 段专业术语描述：问题定义（给符号 + scaling 公式）、SOTA 方法族、共同 bottleneck。不要日常类比开头。
   - **一句话导览** — 每个 METHOD 一行（名字 + tier + grade + 一句机制概括）
   - **每个 METHOD 独立 section，TriAttention 五段论**：
     1. 具体观察（带数字/位置/条件）
     2. 假设（机制性事实）
     3. 可验证预测（measurable proxy）
     4. 算法（伪代码 5-15 行）
     5. 为什么 sound（串起上面四段）
   - **两张图** per METHOD：数据流 Mermaid + 机制核心 Mermaid/ASCII（label 用专业术语原文）
   - **关键数字 + 失败 mode + reviewer 会问什么**
   - **被杀 idea 的边界** — 不是"从失败学什么"，而是"本子领域哪条方向已饱和、别再做"

4. 验证产出：
   - summary-plain.md 存在
   - 至少一个 ` ```mermaid ` 代码块
   - 每个 summary.md 中的 METHOD idea 都有对应的 `## Method N` section

### Key Rules

- **不做中文翻译**——产出中英混排（技术术语保留英文，推理用中文）。Phase 5 后续翻译全文
- **不加新内容**——不提新 idea、不评 grade、不补 insight
- **必须有图**——Mermaid 首选，ASCII 备份。占位图/TBD 不允许
- **禁止日常类比**——图书馆、笔记本、做菜、行李、档案柜等不能出现。读者是 ML 研究者，不需要外行比喻
- **术语不降档**——`attention sink`、`heavy-hitter`、`per-channel quant`、`RoPE` 等原文出现
- **数字完整保留**——PPL、压缩比、arXiv ID、table 编号不改写不近似

### Output Validation

```
plain = f"/artifacts/{topic}-survey/summary-plain.md"
assert file_exists(plain)
assert "```mermaid" in read(plain), "Phase 4.5 FAILED: no Mermaid diagram"
method_idea_count = count_method_ideas(summary.md)
assert count_occurrences(read(plain), "## Method") >= method_idea_count, \
    "Phase 4.5 FAILED: missing mechanism-level section for some METHOD idea"
# Anti-analogy check (soft): 如果文本中出现 "图书馆|笔记本|做菜|行李|档案柜|想象一下|就像一个"，
# warn 但不 fail（explainer 应已避开，此处是 safety net）。
```

---

## Phase 5: Translation (after Phase 4.5 complete)

**Goal:** 将所有产出翻译为中文，方便阅读。

**重要：Phase 5 在 Phase 4.5 全部完成后才运行。不参与 idea 生成/评审流程。**

### Steps

1. 将以下文件发送给 **writing-agent (MODE: translate)** 翻译：
   - `summary.md`（必须）
   - `summary-plain.md`（必须）
   - `killed-ideas.md`（必须）
   - `report.md`（如果存在）

2. 翻译结果保存到 `/artifacts/{topic}-survey/zh/` 目录：
   - `/artifacts/{topic}-survey/zh/summary.md`
   - `/artifacts/{topic}-survey/zh/summary-plain.md`
   - `/artifacts/{topic}-survey/zh/killed-ideas.md`
   - `/artifacts/{topic}-survey/zh/report.md`

3. 翻译规则（writing-agent 的 MODE: translate 内置，orchestrator 不需要额外指定）：
   - 专业术语保留英文，首次出现括号标注中文
   - 代码块、公式、arXiv ID、表格数值不翻译
   - 不修改内容，只翻译

---

## Phase 6: Archive to Project Root (after Phase 5 complete)

**Goal:** 将本次 run 的完整产出复制到项目根目录 `artifacts/`，方便跨 run 浏览。

### ⚡ Shortcut: Deterministic Finalizer (Phase 4.5 + 5 + 6 in one command)

If you are the orchestrator and it is already late in the run, you MAY
shortcut Phase 4.5 + 5 + 6 with a single deterministic CLI command:

```bash
evoscientist runs finalize <run-name>
```

This command (V159):
  1. Produces `summary-plain.md` via `writing-agent(MODE=explain)` if missing.
  2. Produces every `zh/*.zh.md` via `writing-agent(MODE=translate)` if missing.
  3. Copies the topic artifact directory to top-level `/artifacts/` (Phase 6).

Each step is idempotent (skips outputs that already exist). Use this when:
  - The orchestrator ran out of turns before Phase 4.5/5/6 could finish.
  - An API hiccup broke Phase 4.5/5 mid-run.
  - You prefer deterministic finalization over agent prompt obedience.

Per-step skip flags: `--skip-explain`, `--skip-translate`, `--skip-archive`.

The finalizer reads the same `writing-agent` prompt from `subagent.yaml`, so
the output quality matches in-pipeline Phase 4.5/5 — only the dispatch
mechanism differs (programmatic vs `task()` delegation).


### Why This Phase Exists

`EvoSci -m run` 在 `runs/<session>/artifacts/` 下写产出，与项目根目录的 `artifacts/`
是隔离的。跑完后如果不归档，用户必须到 `runs/<session>/artifacts/<topic>/` 深层路径
才能找到结果，不方便日后查阅和跨 run 对比。

### Steps (orchestrator 直接执行)

1. **复制整个 survey 目录到项目根目录：**
   ```bash
   cp -r /artifacts/{topic}-survey/ /project-root/artifacts/{topic}-survey-{date}/
   ```
   其中 `/project-root/` 是 git repo 的根目录（即 `EvoScientist/` 所在位置）。
   如果根目录已存在同名目录（如之前跑的 figures/），**合并而非覆盖**：
   ```bash
   cp -rn /artifacts/{topic}-survey/* /project-root/artifacts/{topic}-survey-{date}/
   ```

2. **验证归档完整性：**
   - 检查以下文件存在于归档目录中：
     - `summary.md`（必须）
     - `summary-plain.md`（必须，Phase 4.5 产出）
     - `report.md`（必须）
     - `killed-ideas.md`（必须）
     - `zh/summary.zh.md` 或 `zh/summary.md`（必须）
     - `zh/summary-plain.md`（必须）
   - 如果缺失，从 run 目录补复制

3. **输出归档路径：**
   在最终 summary 中告知用户：
   ```
   归档位置: artifacts/{topic}-survey-{date}/
   原始 run: runs/<session>/artifacts/{topic}-survey-{date}/
   ```

### Key Rules

- Phase 6 在 Phase 5（翻译）完成后执行，是 pipeline 的最后一步
- 如果 `cp` 失败（权限、路径不存在等），输出 WARNING 但不中断——结果仍在 run 目录中
- 不删除 run 目录中的原始文件（保留完整的 run 记录）
- 如果不在 `-m run` 模式（即直接在根目录跑），这一步是 no-op（产出已经在根目录）

---

## Tips for the Orchestrator

- **Mode check:** At the start of the survey, confirm Lite or Full mode with the user.
  In Full mode, ensure GPU/compute is available before Phase 3 pilot validation.
- **Phase 1-2:** Use research-agent only. Fast, one pass.
- **Phase 2.5:** Use questioner-agent. One pass, generates question chains.
- **Phase 3 (critic loop):** Alternate between method-crystallizer-agent, research-agent,
  and critic-agent. This is where 80% of the time should be spent. DO NOT RUSH THIS.
  **Critic now checks contribution type + method novelty** — even good observations
  get rejected if the method is trivial or already exists.
- **Crystallizer is NOT optional:** Method-crystallizer runs at the START of every
  critic loop iteration, not as a separate phase. If you skip it, the loop will
  produce characterization papers that can't be published.
- **Phase 3.5:** Expert panel with **4 experts** (systems, theory, clarity, prior art).
  Expert D specifically searches for whether the METHOD has prior art — not just the observation.
- **Phase 4:** Use writing-agent for final report, code-agent (MODE: analyze) for tables.
- **Phase 5 (MANDATORY):** After Phase 4 completes (summary.md + report.md written),
  delegate to **writing-agent (MODE: translate)** to translate summary.md and killed-ideas.md into Chinese.
  Save to `/artifacts/{topic}-survey/zh/summary.md` and `/artifacts/{topic}-survey/zh/killed-ideas.md`.
  DO NOT SKIP THIS STEP — the user reads Chinese, not English.
- **Phase 6 (MANDATORY if `-m run`):** After Phase 5 completes, copy the entire survey
  output directory to `/project-root/artifacts/{topic}-survey-{date}/`. This ensures
  results are browsable from the project root, not buried in `runs/<session>/`.
- **Save after every iteration** — `/artifacts/{topic}-survey/iterations/iteration-N.md` + `/artifacts/{topic}-survey/critic-reviews/critic-N.md`
- **The critic's "dig_deeper" list is sacred** — research-agent MUST address every item.
- **If critic keeps rejecting the same idea**, DROP that idea entirely and find a new one.
  Don't iterate on a dead horse.
- **If method-crystallizer kills an idea**, it stays dead. Don't resurrect it in later iterations
  unless new evidence fundamentally changes the picture.

## Tool Quick Reference

| Tool | When to Use |
|------|-------------|
| `arxiv_search` | Find latest preprints (use `sort_by='relevance'` + `ti:` syntax) |
| `semantic_scholar_search` | Find papers with citation counts and TL;DR |
| `semantic_scholar_citations` | Follow citation chains (forward/backward) |
| `semantic_scholar_author` | Look up researcher profile, h-index, top papers |
| `parse_paper_pdf` | Read paper text and tables (use `mode='sections'`) |
| `analyze_paper_figures` | Vision model interprets charts/diagrams |
| `extract_paper_figures` | Download meaningful figures from PDFs (filters out logos/decorations via vision model) |
| `compare_papers` | Generate cross-paper comparison table |
| `tavily_search` | Web search for conference activity, blog posts |
| `think_tool` | Reason through findings, plan next steps |

## Quality Bar Examples

### Finding that PASSES critic:
> "KIVI Table 2 shows Key quantization error is 13.67% with per-token grouping
> but drops to 4.55% with per-channel grouping. However, for Values, per-channel
> grouping INCREASES error to 22.3% vs 5.12% per-token. This Key/Value asymmetry
> is confirmed by KVQuant (Table 4) and ZipCache (Section 4.2), suggesting it's
> a fundamental property of transformer attention, not an artifact of any specific
> quantization method. No paper has systematically studied WHY this asymmetry exists."

### Finding that FAILS critic:
> "KIVI achieves 2-bit quantization with minimal accuracy loss. The key insight
> is that different quantization strategies work for keys vs values."

### Idea that PASSES critic:
> "**Layer-Adaptive Hybrid Compression:** PyramidInfer shows layers 25+ have 95%
> redundancy (Table 3), while KIVI shows layers 0-8 are quantization-sensitive
> (Figure 4). Proposal: evict 80% of KV in deep layers (where redundancy is high),
> but quantize to 2-bit in shallow layers (where eviction hurts but quantization
> doesn't). Expected: 10x compression vs 5x for eviction-only, with <0.5 PPL
> degradation. Dataset: LongBench, baseline: H2O+KIVI applied uniformly.
> NOT published: searched arXiv for 'layer adaptive hybrid KV compression' — 0 results."

### Idea that FAILS critic:
> "Apply KV cache compression to video models for efficiency."
