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
│  Phase 1-2       Phase 2.25    Phase 2.5        Phase 3 (critic loop)    │
│  ┌──────────┐   ┌──────────┐ ┌────────────┐ ┌───────────────────────┐  │
│  │ research- │──▶│ gap-map  │─▶│ questioner │─▶│ ┌───────────┐ ┌────┐│  │
│  │ agent     │   │ (覆盖矩阵)│ │(WHY?+gap)  │ │ │crystallizer│→│crit││  │
│  │ (读论文)  │   └──────────┘ │            │ │ │(SO WHAT?)  │ │eval ││  │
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
│  Phase 5                                                                │
│  ┌──────────────┐                                                       │
│  │ translator    │◀──── (after Phase 4 complete)                        │
│  │ (EN→ZH)      │   ┌──────────────────────────────────────────┐       │
│  │ tech terms    │──▶│ /artifacts/{topic}-survey/zh/             │       │
│  │ preserved     │   │   ├── summary.zh.md                      │       │
│  └──────────────┘   │   └── report.zh.md                        │       │
│                      └──────────────────────────────────────────┘       │
└─────────────────────────────────────────────────────────────────────────┘
```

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
   - Find 10-15 representative papers across sub-areas
   - **Recency check:** At least 7-8 of these must be from the last 12 months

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

## Phase 2: Deep Reading (1 iteration)

**Goal:** Read the actual papers, not just abstracts. Extract real data.
Separate what goes into KNOWLEDGE BASE vs what goes into DEEP ANALYSIS.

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

### Steps (research-agent)

1. **Select 5-8 most important papers** — prioritize by:
   (a) highest citation impact, (b) most novel approach, (c) most recent

2. **Parse each paper** with `parse_paper_pdf(mode='sections')`:
   - Focus on Experiments, Results, Ablation, Conclusion sections
   - Extract ALL tables verbatim — these contain the real data

3. **Analyze figures** with `analyze_paper_figures`:
   - For each paper, analyze up to 5 key figures
   - Set `analysis_focus` to what you're investigating
   - Extract EXACT numbers from charts, not vague trends

4. **Extract meaningful figures** with `extract_paper_figures`:
   - For each of the 5-8 key papers, extract figures to `/artifacts/{topic}-survey/figures/`
   - ⭐ **MANDATORY**: Set `analysis_focus` to the research topic — DO NOT leave empty.
     Without `analysis_focus`, the vision model will NOT analyze figures, producing empty index.md.
     Example: `analysis_focus="LoRA initialization methods and rank allocation strategies"`
   - The tool uses a vision model to filter: only saves meaningful charts, plots,
     architecture diagrams, and ablation tables — skips logos, author photos, decorative elements
   - Each paper gets a subfolder: `figures/{paper_name}/fig_N_pP.png` + `index.md`
   - The `index.md` will contain per-figure analysis including:
     key data, trends, surprises, and **research gaps / inspirational insights**
   - These figures are REFERENCED in summary.md and report.md — not just described in text
   - **Quality check:** After extraction, verify that `index.md` files contain
     actual analysis content (not just metadata). If a paper's main results table
     or architecture figure is missing, re-run with a more specific `analysis_focus`.

5. **Follow citation chains** with `semantic_scholar_citations`:
   - For each top paper, get forward citations (who built on this?)
   - Look for very recent papers citing the classics — these are the frontier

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

3. **Send to questioner-agent** — for each observation, questioner generates:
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
   - Falsification criteria (what would disprove the hypothesis)

4. **Filter questions** — keep only questions where:
   - The experiment is doable in 2-4 weeks
   - The hypothesis is falsifiable
   - The method sketch follows DIRECTLY from the observation (not forced)
   - The method sketch targets a gap-map ❌ or 🟡 cell (not a ✅ cell)

5. **Save questions** to `/artifacts/{topic}-survey/questions.md`

6. These questions become the SEED for critic loop Phase 3 — they replace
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
```

---

## Phase 3: Critic Loop (2-5 iterations) ⭐ THE CORE

**THIS IS THE MOST IMPORTANT PHASE.** The critic-agent evaluates what
research-agent produced and sends it back with specific demands.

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
    
    **Early Kill Protocol (avoid wasting iterations on thin-novelty ideas):**
    - After iteration 2, critic MUST tag each idea as NOVEL, INCREMENTAL, or THIN.
      Tag based on: Does the idea have a mechanism insight, or is it "combine A+B
      with learned weights"? INCREMENTAL = valid but thin novelty.
    - After iteration 3: any idea still tagged INCREMENTAL → auto-kill. Log to
      killed-ideas with reason "novelty did not improve after 3 iterations."
      Rationale: HIM-style ideas consume 5+ iterations of revision only to be
      rejected at expert panel. Kill early, invest tokens in new ideas instead.
    - Exception: If the INCREMENTAL idea has a validated pilot (Full Mode), keep it.
    
    **Panel Funnel Rule (send more ideas to expert panel):**
    - The checklist gate (score ≥ 6) determines when the critic loop STOPS.
    - But which ideas go to expert panel is separate: send ALL ideas that are
      METHOD type AND survived crystallizer AND have critic score ≥ 5.0 (not 6.0).
    - Minimum: send at least the top 3 surviving ideas to expert panel, even if
      only 1-2 meet the full checklist gate. More ideas in panel = more chances
      for a PASS. The panel itself is the quality filter, not the critic score.
    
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

If iteration 5 is reached without passing the gate, the survey outputs with a
**WARNING: checklist gate not fully satisfied** flag in summary.md. The user
decides whether to continue manually or accept the partial results.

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

### Iteration Examples

**Iteration 1 (typical):**
- Critic: "REVISE. Score 4/10. Your 'findings' are just abstracts rewritten.
  Dig deeper: (1) Read PyramidInfer Table 3 — what happens at layer 27 specifically?
  (2) Compare H2O's sparsity numbers with StreamingLLM's — do they agree?
  (3) Your Idea #2 is literally FastGen (2312.00746). Replace it."

**Iteration 2:**
- Research-agent reads PyramidInfer more carefully, finds the layer-27 cliff
- Compares H2O and StreamingLLM sparsity → discovers they measure differently
- Proposes a new idea based on the discrepancy
- Critic: "REVISE. Score 6/10. Better. But Idea #3 needs a specific dataset and
  expected metric. Also: you found the layer-27 cliff but didn't check if KIVI
  shows the same pattern. Dig deeper on cross-method layer analysis."

**Iteration 3:**
- Research-agent reads KIVI's per-layer analysis, discovers layer-wise quantization
  sensitivity follows the SAME pattern as eviction redundancy
- This cross-paper insight is genuinely new
- Proposes: "Layer-adaptive hybrid: evict in deep layers, quantize in shallow layers"
- Critic: "PASS. Score 8/10. The layer-adaptive hybrid insight is novel — no paper
  combines eviction and quantization using layer-wise sensitivity as the selector."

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

# ─── Phase 3.5 → Phase 4 → Phase 5 follow after this loop ───
# See sections below for expert panel, synthesis, and translation.
# IMPORTANT: Phase 5 (translation) is MANDATORY — do NOT skip it.
# The orchestrator MUST call translator-agent after summary.md is written.
# If translator-agent is unavailable, write a minimal Chinese summary manually.
```

### Phase 5 Orchestrator Pseudocode (MANDATORY — runs after Phase 4)

```
# Phase 5: Translation — MUST run after summary.md and killed-ideas.md exist
files_to_translate = [
    f"/artifacts/{topic}-survey/summary.md",
    f"/artifacts/{topic}-survey/killed-ideas.md",
]

for file_path in files_to_translate:
    if file_exists(file_path):
        translated = delegate_to(translator-agent, {
            "task": f"Translate {file_path} to Chinese",
            "content": read(file_path),
            "instructions": "Translate to Chinese. Keep technical terms in English "
                           "with Chinese annotation in parentheses on first occurrence. "
                           "Do NOT modify content — only translate."
        })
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

```
# After critic PASS:
1. Collect all critic-approved ideas (with tier, diagram, metrics)
2. FILTER: Remove any idea whose core mechanism matches an entry in
   killed_ideas_log. Only ideas that survived BOTH crystallizer AND
   critic should reach the expert panel. If the critic approved an idea
   that the crystallizer killed (flow leak), drop it here and log the
   inconsistency to killed-ideas.md.
3. Send FILTERED ideas to expert-panel-agent as a batch
4. Expert panel returns per-idea verdicts

5. For ideas with panel verdict = REVISE:
   - Send revision_demands back to research-agent
   - Research-agent rewrites the idea (clearer explanation, fix logic gaps, add missing steps)
   - MANDATORY: Re-submit revised idea to expert-panel-agent for re-review (1 round only)
   - Save re-review to /artifacts/{topic}-survey/expert-panel-review-revised.md
   - Only ideas that receive PASS on re-review proceed to Phase 4
   - If re-review returns REVISE again → REJECT (no infinite loops)
   - IMPORTANT: Do NOT skip the re-review step. A revised idea without re-review
     is NOT approved. The summary.md must reflect the re-review verdict, not the
     original revision status.

6. For ideas with panel verdict = REJECT:
   - Research-agent MAY propose a reframed version (pivot the contribution angle)
   - If reframed: the reframed idea MUST go back through the critic loop (Phase 3)
     from iteration 1, then re-enter the expert panel if it passes the critic.
     A reframed idea is a NEW idea — it does NOT inherit the original's approval.
   - If no viable reframe: DROP the idea entirely and log to killed-ideas.md.
   - IMPORTANT: Reframed ideas NEVER go directly into final output without
     passing both the critic loop AND expert panel review.

7. Save panel review to /artifacts/{topic}-survey/expert-panel-review.md
```

### What Gets Checked

| Expert | Kills ideas that are... | Example demand |
|--------|-------------------------|----------------|
| **A (Systems)** | Unbuildable, missing pipeline steps | "Your diagram skips the frame-pair detection step — HOW do you identify causal frames?" |
| **B (Theory)** | Logically unsound, metrics from thin air | "You claim 15% improvement but cite no basis — R-KV's 10%→100% is for text reasoning, not video" |
| **C (Clarity)** | Confusing, jargon-heavy, unclear motivation | "I read this 3 times and still don't know what 'causal frame head' means — define it with an example" |

### Key Rule

**If Expert C says CONFUSING, the idea MUST be rewritten** — no exceptions.
An idea that only its author can understand is not publishable.

---

## Phase 4: Final Synthesis (after expert panel PASS)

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

## Phase 5: Translation (after Phase 4 complete)

**Goal:** 将所有产出翻译为中文，方便阅读。

**重要：Phase 5 在 Phase 4 全部完成后才运行。不参与 idea 生成/评审流程。**

### Steps

1. 将以下文件发送给 **translator-agent** 翻译：
   - `summary.md`（必须）
   - `killed-ideas.md`（必须）
   - `report.md`（如果存在）

2. 翻译结果保存到 `/artifacts/{topic}-survey/zh/` 目录：
   - `/artifacts/{topic}-survey/zh/summary.md`
   - `/artifacts/{topic}-survey/zh/killed-ideas.md`
   - `/artifacts/{topic}-survey/zh/report.md`

3. 翻译规则（translator-agent 内置，orchestrator 不需要额外指定）：
   - 专业术语保留英文，首次出现括号标注中文
   - 代码块、公式、arXiv ID、表格数值不翻译
   - 不修改内容，只翻译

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
- **Phase 4:** Use writing-agent for final report, data-analysis-agent for tables.
- **Phase 5 (MANDATORY):** After Phase 4 completes (summary.md + report.md written),
  delegate to **translator-agent** to translate summary.md and killed-ideas.md into Chinese.
  Save to `/artifacts/{topic}-survey/zh/summary.md` and `/artifacts/{topic}-survey/zh/killed-ideas.md`.
  DO NOT SKIP THIS STEP — the user reads Chinese, not English.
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
