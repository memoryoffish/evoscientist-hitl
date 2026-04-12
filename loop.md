# EvoScientist 框架改进 Loop

## 目标

给定一个研究方向，框架在 2-4 小时内产出 **2-5 个方法级 idea**，每个带完整的：
- 观察链（跨论文矛盾/反直觉现象 → WHY → 假说）
- 方法描述（具体的技术方案，不是"测量 X"）
- 最近 prior art 对比（closest paper + 本质区别）
- 实验方案（数据集、baseline、指标、预期数字）
- [Full Mode] pilot 验证（<50 行代码验证核心假设）

其中至少 1 个经过 pilot 验证核心假设成立。用户拿到后判断哪个值得投入，去跑完整实验。

## 改进前 vs 改进后对比

| 维度 | 改进前 | 改进后 |
|------|--------|--------|
| Idea 类型 | characterization（测 variance、验 PCA） | METHOD 类型，带具体技术方案 |
| Prior art | 搜标题判断 | 读论文方法章节判断 |
| 停止条件 | critic 打分 ≥7（主观） | checklist gate（必须有 METHOD 类 idea） |
| 死方向处理 | 在同一方向空转 5 轮 | PIVOT 机制，第 2 轮无 METHOD 就换方向 |
| 验证 | 纯文本辩论 | [Full Mode] code-agent 跑 pilot 实验 |
| method 转化 | Phase 2.75 容易被跳过 | crystallizer 并入 critic loop，每轮强制执行 |

## 改进 Loop 架构

```
┌──────────────────────────────────────────────────────────────┐
│                      改进 Loop（含产出验证）                    │
│                                                              │
│  ┌──────────────┐                                            │
│  │  挑剔专家     │  读当前代码 + Output Judge 反馈，           │
│  │  (Critic)    │  从"怎么逼出更好 METHOD idea"角度挑毛病      │
│  └──────┬───────┘                                            │
│         │ 产出：具体问题清单 + 改进建议                         │
│         ▼                                                    │
│  ┌──────────────┐                                            │
│  │  方案专家     │  审视批评：哪些可行？哪些过度设计？           │
│  │  (Architect) │  产出：结构化改动方案                        │
│  └──────┬───────┘                                            │
│         │ 产出：具体的 edit plan                               │
│         ▼                                                    │
│  ┌──────────────┐                                            │
│  │  代码专家     │  按方案执行改动                              │
│  │  (Coder)     │  修改 subagent.yaml / SKILL.md /            │
│  │              │  prompts.py 等文件                           │
│  └──────┬───────┘                                            │
│         │ 产出：实际代码改动 → git commit                      │
│         ▼                                                    │
│  ┌──────────────┐                                            │
│  │  跑框架       │  用改后的代码跑一次 deep-survey              │
│  │  (Run Test)  │  产出 artifacts/{topic}-survey/             │
│  └──────┬───────┘                                            │
│         │ 等待产出完成（summary.md 生成）                       │
│         ▼                                                    │
│  ┌──────────────┐                                            │
│  │  产出评判专家  │  读实际产出，从论文审稿人视角苛刻评判        │
│  │ (Output Judge)│  同时指出亮点和不足，带具体例子              │
│  └──────┬───────┘                                            │
│         │ 产出：评判报告（grade + critique + positives）        │
│         ▼                                                    │
│  ┌──────────────┐                                            │
│  │  评估专家     │  综合 Output Judge 报告判断：                │
│  │  (Evaluator) │  - 产出质量是否达标？                        │
│  │              │  - 改动是否有实际效果？                       │
│  │              │  - 是否需要继续优化？                         │
│  └──────┬───────┘                                            │
│         │                                                    │
│         ├── CONTINUE → 回到挑剔专家（带 Output Judge 反馈）    │
│         └── STOP → loop 结束                                  │
│                                                              │
│  每轮结束后：git commit + 更新 loop.md                         │
└──────────────────────────────────────────────────────────────┘
```

## 角色定义

| 角色 | 核心问题 | 不负责 |
|------|---------|--------|
| **挑剔专家** | 当前 prompt/流程的什么设计，导致模型偷懒不深度思考？哪里让模型走捷径产出 characterization 而非 method？ | 不写代码、不做取舍 |
| **方案专家** | 这些批评里哪些改了真的能逼出更好 idea？哪些是过度工程？给出具体改动方案 | 不做代码实施 |
| **代码专家** | 按方案改文件，保证 YAML/Markdown 格式正确 | 不做设计判断 |
| **产出评判专家** | 实际产出的 idea 质量如何？从论文审稿人角度苛刻批评，同时指出亮点 | 不看代码，只看产出 |
| **评估专家** | 综合 Output Judge 报告，**默认不放行**。必须证明"用户拿到 idea 能投稿"才允许 STOP。检测质量下降时触发回调 | 不提新改进建议，但负责对比相邻轮次质量趋势 |

## 退出条件（从严）

评估专家**默认立场是 CONTINUE**。退出是例外，不是默认。
评估专家必须回答："如果我现在放行，用户拿到这些 idea 能投稿吗？" 如果答案不是明确的"能"，就不放行。

**CONTINUE 条件（任一满足就必须继续）：**
1. Output Judge 评级 < B 且给出了可操作建议
2. METHOD idea 数 < 2
3. 有明确的结构性缺陷尚未修复
4. 产出的 idea 质量不足以通过 B 会审稿（评估专家自己判断，不依赖 Output Judge 分数）

**STOP 条件（全部满足才允许退出）：**
1. Output Judge 评级 >= B（产出质量合格）
2. METHOD idea 数 >= 2，且至少 1 个能通过"如果明天投稿会怎样"测试
3. 挑剔专家连续两轮问题 >50% 重复（代码层面饱和）
4. 改动边际递减
5. 评估专家写一段"放行理由"，解释为什么用户可以停止优化了

## 质量下降检测与回调机制

**质量下降检测：**
评估专家必须对比相邻两轮 Output Judge 的评判：
- Round N 的 grade 比 Round N-1 低？
- Round N 的 METHOD idea 数比 Round N-1 少？
- Round N 新出现了 Round N-1 没有的问题？

**下降分级处理：**

| 下降程度 | 判断标准 | 处理方式 |
|---------|---------|---------|
| **轻微** | grade 不变但某个维度退步，或 METHOD 数不变但某个 idea 质量下降 | **不回调**。记录即可。可能是探索更好方向的正常代价，不值得为此打断节奏。只要大方向在进步就行 |
| **明显** | grade 下降一级（如 B→C），或 METHOD 数减少 | **必须回调**：(1) 定位是哪个 Round N 改动导致的 (2) revert 该改动 (3) 重新让方案专家定方向 |
| **严重** | grade 下降两级以上，或 METHOD 数归零 | **紧急回调**：(1) git revert 到上一个 PASS 状态 (2) 挑剔专家重新审查，从头分析出了什么问题 (3) 方案专家制定全新方向 |

**回调流程：**
```
检测到质量下降（明显/严重）
  → 评估专家标记 REGRESSION
  → 对比 Round N vs Round N-1 的 diff，定位可疑改动
  → 方案专家分析：是改动本身有问题，还是改动暴露了更深层问题？
  → 如果改动有问题：revert + 换方案
  → 如果暴露深层问题：保留改动 + 针对深层问题新开修复
  → git commit 记录回调原因
```

**质量趋势记录：**
每轮 loop.md 记录中必须包含：
```
**质量趋势：** ↑/→/↓ (与上一轮对比)
- Grade: C → B (↑) 或 B → B (→) 或 B → C (↓ 需要回调分析)
- METHOD 数: 0 → 2 (↑) 或 2 → 1 (↓ 关注)
```

## Git 工作流

- 分支：`loop/improve-deep-survey`
- 每轮 loop 结束后 commit，消息格式：`loop(round-N): 一句话总结改动`
- Output Judge 评判后如果有额外修改也要 commit
- loop 完全结束后可以 PR 回 main

## Session 容灾（Cron Job）

设置 1 小时一次的 cron job 检查 loop 状态：
- 检查后台 EvoScientist 进程是否还在跑
- 检查 artifacts 目录是否有新产出
- 如果 session 中断，读取 loop.md 当前状态继续执行
- 确保不会因 session limit 丢失进度

## 框架能力边界

### 能做到的
- 系统化从论文中挖掘跨论文矛盾/反直觉现象
- 把观察推到方法层面（crystallizer + critic 多轮逼迫）
- 基础 prior art check（搜 arXiv/S2 + 读论文方法章节）
- 生成可执行实验方案（数据集、baseline、指标、预期数字）
- [Full Mode] 用 pilot code 快速杀掉不靠谱假设

### 需要人的
- 选题方向的判断（框架是执行者不是决策者）
- 领域直觉（breakthrough idea 需要对硬件/系统的深刻理解）
- 最终 idea 取舍（哪个方向值得 all-in）
- 大规模实验执行和监控
- 论文写作和打磨

### 定位
```
研究过程:  选题 → 调研 → 想idea → 验证idea → 跑实验 → 写论文
                 ├─────────────────┤
                 框架覆盖的范围

人的角色:  选题 ←─────────────────→ 审idea → 跑实验 → 写论文
          (输入)    (框架自动跑)     (判断)   (执行)   (打磨)
```

---

## 每轮记录模板

每轮改进必须记录以下内容：

```
### Round N: 标题（状态）

**挑剔专家发现：** N 个问题（列出关键问题）
**方案专家选出：** Top K 个改动（含优先级）
**代码专家执行：** 改动文件列表
**评估专家判断：** CONTINUE / STOP + 理由

**总结：**
- 本轮核心改进：一句话说清楚
- 不足 + 例子：具体指出什么还不够好，引用实际产出
- 亮点 + 例子：什么做得好，引用实际产出

**Output Judge 评判：**（如果有产出数据）
- 等级：A/B/C/D/F
- METHOD idea 数：N
- 关键批评：...
- 亮点：...
```

---

## Loop 执行记录

### Round 0: 初始改动（已完成）

**改动内容：**
1. critic-agent / method-crystallizer / expert-panel 加 `parse_paper_pdf` 工具
2. method-crystallizer 从独立 Phase 2.75 并入 critic loop 内部
3. 加 Lite/Full 两种模式（是否跑 pilot code）
4. 停止条件从 score≥7 改为 checklist gate
5. critic 加 PIVOT verdict
6. questioner 和 crystallizer 分工优化
7. 加多样化范例（MAE/SparseViT、vLLM/PagedAttention）
8. 加 killed-ideas.md 失败记忆机制

**改动文件：**
- `EvoScientist/subagent.yaml`
- `EvoScientist/skills/deep-survey/SKILL.md`

**总结：**
- 核心改进：建立了从"纯分析"到"方法论"的转化机制（crystallizer + checklist gate + PIVOT）
- 不足：orchestrator 伪代码没有调用 crystallizer，导致整套机制在实际运行时被跳过。KV cache survey 产出 5 个 idea 全是 characterization 类型，0 个 METHOD
- 不足例子：`artifacts/kv-video-survey/summary.md` 中 "跨模态量化不对称" — 只是测量现象，不是方法
- 亮点：critic 多轮逼迫确实让 research-agent 每轮都挖更深了（iteration-1 到 iteration-3 明显进步）

---

### Round 1: 结构性改动（代码已完成，等待产出验证）

**挑剔专家发现：** 8 个问题
1. orchestrator 伪代码没调用 crystallizer，导致整个 Phase 2.75 被跳过
2. research-agent 不知道已被 kill 的 idea，重复提出死方向
3. method-crystallizer 没有 pre-mortem 步骤，无法提前发现致命缺陷
4. research-agent 缺乏"exploitation thinking"引导，停在观察层面不往 method 推
5. questioner 和 crystallizer 的 JSON 格式不完全对齐
6. expert-panel 缺少 methodology novelty 专家角色
7. 停止条件 checklist 缺少"至少 1 个经过 pre-mortem 的 METHOD"
8. pilot code 模式没有具体指导（跑什么、怎么判断成功）

**方案专家选出：** Top 3 改动

| 优先级 | 问题 | 改动 |
|--------|------|------|
| P0 | orchestrator 没调用 crystallizer | 重写 SKILL.md 伪代码：crystallizer 在 critic 之前运行，累积 killed_ideas_log，传给 research-agent |
| P1 | research-agent 缺 exploitation thinking | prompts.py 加 4 个思维镜头：Combine, Invert, Transfer, Exploit the Gap |
| P1 | crystallizer 缺 pre-mortem | subagent.yaml 加 Step 4: Pre-Mortem（why_not_done, strongest_attack, defense） |

**代码专家执行：** 3 个文件
- `EvoScientist/skills/deep-survey/SKILL.md` — 伪代码块完全重写，crystallizer→critic→PIVOT/research 三步流程
- `EvoScientist/prompts.py` — research-agent 加 "Exploitation Thinking" 段，含 4 个镜头 + 示例
- `EvoScientist/subagent.yaml` — method-crystallizer-agent 加 Step 4 Pre-Mortem + pre_mortem JSON 字段

**评估专家判断：** 等待 Output Judge

**总结：**
- 本轮核心改进：把 Round 0 建立但实际被跳过的机制真正接通了（orchestrator 显式调用 crystallizer + exploitation thinking 引导 + pre-mortem 把关）
- 不足：尚无实际产出数据验证改动效果。Round 1 剩余 5 个未实施的问题（JSON 对齐、Expert E、checklist 补充等）属于 polish 级别
- 亮点：3 个改动形成闭环 — research-agent 被引导想 METHOD（exploitation thinking）→ crystallizer 强制转化并 pre-mortem 检验 → orchestrator 保证 crystallizer 一定被调用

**v1 部分产出（API 断连崩溃，跑到 Phase 3 iteration-2）：**
- `crystallized-methods.md` 存在！crystallizer 确实在工作
- LAHC（Layer-Adaptive Hybrid Compression）被 crystallize 为 METHOD：learned MLP vs ARKV 的 static formula
- RHKC（RL-Guided Hybrid KV Compression）被正确 KILL："apply RL to HqeKV" 无 mechanism insight
- Kill rate 50%（2 个进 1 个活）— 合理
- Critic 很严厉：5+ blocking issues，dig_deeper 都很具体
- Pre-mortem 在工作：LAHC 识别了 ARKV 为竞争论文，说清了差异
- 崩溃原因：`RemoteProtocolError: peer closed connection`（API 超时，非代码问题）

**结论：Round 0+1 的代码改动确实生效了。** crystallizer 不再被跳过，prior art 在读论文方法章节，pre-mortem 在做。

**Output Judge 评判：** ✅ 已完成（见下方）

**Output Judge 结果 (v2 完整产出)：**

```json
{
  "overall_grade": "B-",
  "grade_reasoning": "3个METHOD idea（vs Round 0的0个）是巨大进步，SpectralHead-Φ 4/4 expert PASS有投稿潜力，但3个idea中只有1个publication-ready，预期数字全缺推导，reject后reframing未重审",
  "method_ideas_count": 3,
  "characterization_ideas_count": 0,
  "per_idea_review": [
    {
      "idea_name": "SpectralHead-Φ",
      "type": "METHOD",
      "aaai_survival": "BORDERLINE-PASS",
      "fatal_flaw": "ρ_h与axis quality的相关性未实测；threshold ρ>0.6/ρ<0.3无empirical或theoretical justification",
      "strength": "核心insight极清晰：'所有先前工作路由HOW MUCH，我们路由WHICH AXIS'。Prior art表精确区分5篇论文。4/4 expert PASS。"
    },
    {
      "idea_name": "GenPhase-KV",
      "type": "METHOD",
      "aaai_survival": "BORDERLINE-REJECT",
      "fatal_flaw": "PyramidInfer cliff在prefill测量，方法在generation运行。核心前提未验证。Pilot列为'defense'而非Experiment 0。",
      "strength": "3篇独立论文(PyramidInfer+StreamingLLM+KIVI)串联为一个系统。ThinKV对比表精准(structural vs heuristic routing)。"
    },
    {
      "idea_name": "ModalityCalibrate-KV",
      "type": "METHOD",
      "aaai_survival": "REJECT",
      "fatal_flaw": "被2/4 expert REJECT后reframing，reframed version未经expert panel重审。Cross-modal数据集(Audio QA, Protein QA)可用性未调研。",
      "strength": "Expert D的pivot建议被良好吸收，从per-modality finding转为cross-modal transfer problem方向正确。"
    }
  ],
  "harsh_critique": [
    "【预期数字】3个idea的预期数字全无推导依据。'0.3-0.5 PPL improvement'、'0.2 PPL on LongBench'、'WER delta < 5%' — 全是assertion without evidence",
    "【核心假设】crystallized-methods-final.md标题'READY FOR IMPLEMENTATION'，但GenPhase-KV和SpectralHead-Φ都是'if pilot validates'状态。这是'ready for pilot'不是'ready for implementation'",
    "【Reframing未重审】ModalityCalibrate-KV被reject后直接reframe进final output，等于考试改答案就算对。必须重过panel",
    "【questions.md方法丢失】questions.md生成了4个method sketches(Channel-Aware Quant, Adaptive Layer Threshold, DPDC, Uncertainty-Aware Calibration)在后续crystallization中消失，未记录kill原因"
  ],
  "positives": [
    "【Crystallizer有效】killed-ideas.md记录7个kill，每个有完整kill chain+arXiv ID。Kill rate 70%合理。Iteration 1的5/5全kill by prior art说明crystallizer在认真搜索",
    "【Critic质量极高】critic-review-iter2.md 307行实质审稿：捉到SpectralHead '5-15%'计算错误(实际0.19%)，重新设计pilot覆盖多layer",
    "【迭代进步明显】Iter1 PIVOT(5/5 killed) → Iter2 REVISE(有novelty但未验证) → Iter3 SpectralHead-Φ 4/4 PASS，清晰上升轨迹",
    "【Prior art全面】12+篇论文引用含arXiv ID，区分精确如'KVSculpt routes BUDGET per head, not AXIS'",
    "【Expert panel有分化】Expert D直接kill SemanticCoherence-KV并给建设性pivot方向，不是rubber stamp"
  ],
  "process_review": {
    "critic_quality": "严厉 — 307行实质审稿，捉到计算错误，重新设计pilot",
    "iteration_progress": "有进步 — PIVOT→REVISE→PARTIAL PASS",
    "crystallizer_worked": true,
    "prior_art_search_quality": "充分 — 12+论文引用，arXiv ID可验证"
  },
  "actionable_suggestions": [
    "【prompt改动】research-agent exploitation thinking加一条Quantify: 任何预期改进必须有back-of-envelope calculation推导过程",
    "【流程改动】REJECT后reframing必须重过expert panel，不能直接进final output。SKILL.md加规则",
    "【流程改动】crystallized-methods-final.md区分'READY FOR PILOT'和'READY FOR FULL EXPERIMENT'两种状态标签",
    "【范例改动】给method-crystallizer加好的预期数字推导范例，如基于KIVI error-PPL映射推算routing带来的PPL改进"
  ],
  "verdict": "FAIL",
  "verdict_detail": "SpectralHead-Φ有潜力但pilot未跑；GenPhase-KV核心假设未验证；ModalityCalibrate-KV reject后reframing未重审。用户拿到不能直接投稿。"
}
```

**评估专家判断：CONTINUE**
- 理由：Output Judge B-（< B），只有1/3 idea能通过"明天投稿"测试，reframing未重审等结构性缺陷
- 质量趋势：↑↑（强烈上升）— Round 0 无产出 → Round 1 v2 三个METHOD idea + 严格critic
- Round 2 重点：(1) 预期数字推导 (2) reject→reframe重过panel (3) 状态标签区分 pilot vs full

---

### Round 2: 预期数字推导 + Reframe重审 + 状态标签（代码已完成，等待产出验证）

**挑剔专家发现：** 5 个问题（基于 Output Judge 反馈 + 代码审查）
1. 预期数字全无推导 — exploitation thinking 缺 Quantify lens，模型不知道如何做 back-of-envelope calculation
2. REJECT→reframe 不重过 panel — SKILL.md Phase 3.5 只写了 "DROP entirely"，没有 reframe 重审路径
3. Crystallizer JSON 缺 derivation 字段 — expected_improvement 没有要求推导依据
4. questioner Q3 method sketches 丢失 — orchestrator 不把 questioner 的 method hints 喂入 crystallizer
5. crystallized-methods-final.md 标签误导 — 不区分 pilot-validated vs pilot-pending

**方案专家选出：** 全部 5 个改动（P0: 1,2 | P1: 3,4,5）

| 优先级 | 问题 | 改动 |
|--------|------|------|
| P0 | 缺 Quantify lens | prompts.py exploitation thinking 加第 5 lens + 好/坏范例 |
| P0 | Reframe 不重审 | SKILL.md Phase 3.5 加 reframe-then-resubmit 路径 |
| P1 | 缺 derivation 字段 | subagent.yaml crystallizer JSON 加 derivation_basis + 范例 |
| P1 | Questioner methods 丢失 | SKILL.md orchestrator 初始化时喂入 questioner Q3 sketches |
| P1 | 状态标签误导 | SKILL.md summary template 加 Readiness 三级标签 |

**代码专家执行：** 3 个文件
- `EvoScientist/prompts.py` — 加第 5 lens "Quantify" 含 good/bad 范例
- `EvoScientist/subagent.yaml` — crystallizer JSON 加 `derivation_basis` 字段 + 好/坏推导范例
- `EvoScientist/skills/deep-survey/SKILL.md` — Phase 3.5 reframe 重审规则 + orchestrator 喂入 questioner methods + summary template Readiness 标签

**评估专家判断：** 等待 Output Judge

**总结：**
- 本轮核心改进：强制预期数字有推导依据（Quantify lens + derivation_basis）+ 堵住 reject→reframe 绕过审查的漏洞 + 不遗漏 questioner 产出的 method sketches
- 不足：尚无实际产出验证。这些改动是否真的让模型产出有推导的预期数字，需要跑一次 deep-survey 验证
- 亮点：5 个改动形成闭环 — Quantify 要求推导 → derivation_basis 字段承接 → Readiness 标签显示验证状态 → reframe 重审防止低质量 idea 混入

**Output Judge 评判：** ⏳ 等待 EvoScientist v3 运行完成

---

## 产出评判专家（Output Judge）

### 角色定义

产出评判专家是改进 Loop 的**实证验证环节**。它不看代码，只看 EvoScientist 的实际产出文件
（summary.md、questions.md、critic-reviews/ 等），从**论文审稿人**和**研究者**的双重视角评判。

**核心原则：苛刻挑毛病 + 同时认可亮点。**

### 为什么需要这个角色

前四个角色（挑剔/方案/代码/评估）改的是代码和 prompt，但无法判断改动是否真正改善了
最终产出。只有读实际 output 才能知道：
- 改了 prompt 后，模型真的产出 METHOD 类 idea 了吗？
- prior art check 是真的搜了还是编了？
- 实验方案是否具体到可以直接跑？

### 评判维度（苛刻模式）

**论文质量审查（像 Area Chair 一样苛刻）：**

| 维度 | 扣分标准（必须逐条检查） | 加分标准（主动发现亮点） |
|------|-------------------------|------------------------|
| **Idea 类型** | 纯 characterization（"测量 X"、"分析 Y 的分布"）→ 直接标记为不合格 | 有具体 METHOD：算法步骤、系统设计、或理论推导转算法 |
| **论文级别** | 像课程作业而非会议论文。问自己："这个 idea 投 AAAI 会不会被 desk reject？" | 有 clear contribution statement，能用 1 句话说清"我们做了什么新东西" |
| **Prior art** | (a) 没搜索证据 (b) 搜了但只看标题 (c) closest paper 找错了 (d) "区别"是换了个数据集 | 找到真正的 closest paper，读了方法章节，说清本质区别（不是应用场景区别） |
| **实验设计** | (a) 没有 baseline (b) baseline 太弱/太旧 (c) 没有具体指标 (d) 预期数字是瞎编的 | 有完整方案：数据集+baseline+指标+合理的预期数字（有推导依据） |
| **观察链** | 只复述单篇论文的结论，没有跨论文 insight | 连接 2+ 篇论文：发现矛盾、互补、或未被利用的 gap |
| **预期数字** | "会更好"、"显著提升" — 没有具体数字 | 有具体预期："PPL degradation <0.5, compression ratio 8-10x vs baseline 5x" + 推导 |
| **新颖性** | 2024 年已有直接竞争工作但产出中没有提到 | 明确搜索后确认无竞争论文，或找到竞争论文并说清差异 |

**产出过程审查：**

| 维度 | 检查内容 |
|------|---------|
| **Critic 真实性** | critic-reviews/ 中的批评是否有实质内容？还是只说"Good, but dig deeper"然后给过？ |
| **迭代进步** | iterations/ 从第 1 轮到最后一轮，idea 质量有没有真的变好？还是在原地打转？ |
| **Crystallizer 工作** | crystallized-methods.md 是否存在？如果存在，kill 了多少 idea？存活的是真 METHOD 吗？ |
| **Prior art 搜索** | 有没有搜索的痕迹？搜的关键词对不对？ |

### 评判流程

```
1. 读 artifacts/{topic}-survey/summary.md — 逐个 idea 评判
   对每个 idea 回答：
   - 这是 METHOD 还是 CHARACTERIZATION？
   - 如果投 AAAI/IJCAI，reviewer 会问什么致命问题？
   - prior art 搜索是否充分？closest paper 找对了吗？
   - 实验方案能直接跑吗？

2. 读 artifacts/{topic}-survey/questions.md — 评判观察链
   - 问题是否有深度（不是"X 有什么特点"这种表面问题）？
   - 假说是否有创意（不是论文原文的复述）？

3. 读 artifacts/{topic}-survey/critic-reviews/ — 评判 critic 质量
   - critic 有没有真的在逼迫？还是走过场？
   - dig_deeper 建议是否具体有用？

4. 读 artifacts/{topic}-survey/iterations/ — 评判进步幅度
   - 从 iteration-1 到最后一轮，质量提升了多少？
   - 是否有原地打转的迹象？

5. [如有] 读 crystallized-methods.md / killed-ideas.md
   - crystallizer 工作了吗？kill rate 合理吗？
```

### 产出格式

```json
{
  "overall_grade": "A/B/C/D/F",
  "grade_reasoning": "一句话说清为什么给这个分",
  "method_ideas_count": 0,
  "characterization_ideas_count": 0,
  "per_idea_review": [
    {
      "idea_name": "...",
      "type": "METHOD | CHARACTERIZATION | HYBRID",
      "aaai_survival": "PASS | BORDERLINE | REJECT",
      "fatal_flaw": "reviewer 会问的致命问题（如果有）",
      "strength": "这个 idea 做得好的地方（必须写，即使整体不行）"
    }
  ],
  "harsh_critique": [
    "【论文质量】引用 summary.md 原文 → 说明为什么不合格",
    "【Prior art】搜索证据不足 → 具体哪个 idea 的 closest paper 有问题",
    "【实验设计】缺 baseline → 具体指出哪里缺"
  ],
  "positives": [
    "【观察链】引用具体观察 → 说明为什么这个 insight 有价值",
    "【迭代进步】iteration-1 vs iteration-3 的具体对比 → 证明 critic 在起作用",
    "【新颖性】某个 idea 确实没有找到直接竞争论文"
  ],
  "process_review": {
    "critic_quality": "严厉/走过场/中等 + 证据",
    "iteration_progress": "有进步/原地打转 + 证据",
    "crystallizer_worked": true/false,
    "prior_art_search_quality": "充分/不足 + 证据"
  },
  "actionable_suggestions": [
    "【prompt 改动】具体哪个 agent 的 prompt 应该怎么改",
    "【流程改动】哪个步骤应该加/减/改",
    "【范例改动】应该加什么样的好/坏例子"
  ],
  "verdict": "PASS | FAIL",
  "verdict_detail": "PASS: 产出已达 B 会可投水平 | FAIL: 具体说明差在哪"
}
```

### 触发条件

- 每次 EvoScientist 完成一次完整 deep-survey 后触发
- 产出 summary.md 是**必要条件**（没有 summary.md 则等待）
- 评判结果反馈给改进 Loop 的挑剔专家作为下一轮输入
- 评判结果同时写入 loop.md 的对应 Round 记录中
