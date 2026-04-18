# EvoScientist Pipeline 维护指南

> 如何理解、调优、扩展 deep-survey pipeline。

---

## 架构概览

Pipeline 由三类文件控制：

| 文件 | 作用 | 改什么时候动 |
|------|------|-------------|
| `EvoScientist/skills/deep-survey/SKILL.md` | Pipeline 主流程 — 所有阶段定义、规则、prompt 模板 | 加阶段、改流程、调规则 |
| `EvoScientist/subagent.yaml` | Agent 定义 — 每个 agent 的工具、system prompt、行为规则 | 改 agent 行为、加新 agent |
| `EvoScientist/prompts.py` | Prompt 常量 — 如 RESEARCHER_INSTRUCTIONS | 改 agent 的详细 prompt |

**修改优先级：** SKILL.md > subagent.yaml > prompts.py。大部分调优只需改 SKILL.md。

---

## Pipeline 阶段详解

```
Phase 1     → 广搜论文（30-50 篇）
Phase 1.5   → Trend Scout（90 天热点）
Phase 2     → 精读（15-20 篇，按知识区块）
Phase 2.25  → Gap Map（覆盖矩阵）
Phase 2.5   → Questioner（15-20 个 method sketches）
Phase 3     → Critic Loop（2-5 轮，核心淘汰机制）
Phase 3.5   → Expert Panel（4 experts 独立评审）
Phase 4     → Final Synthesis（summary + report）
Phase 5     → 中文翻译
Phase 6     → 归档到项目根 artifacts/（cp from runs/）
```

### 每个阶段的 Agent 分工

| 阶段 | 执行 Agent | 关键工具 |
|------|-----------|---------|
| 1, 1.5, 2 | research-agent | arxiv_search, semantic_scholar_search, parse_paper_pdf, analyze_paper_figures |
| 2.25 | research-agent + think_tool | 无外部搜索，纯分析 |
| 2.5 | questioner-agent | think_tool（从观察→假设→方法） |
| 3 (crystallizer) | method-crystallizer-agent | think_tool（分类+kill characterization） |
| 3 (critic) | critic-agent | arxiv_search, semantic_scholar_search, parse_paper_pdf（验证 prior art） |
| 3.5 | expert-panel（4 角色） | think_tool |
| 4 | orchestrator 直接执行 | — |
| 5 | translator-agent | think_tool |

---

## 关键阈值 & 可调参数

### SKILL.md 中的阈值

| 参数 | 当前值 | 位置 | 作用 |
|------|--------|------|------|
| Recency requirement | ≥50% 近 12 个月 | Phase 1 | 确保论文新鲜度 |
| 精读最低篇数 | Idea 方向 5 篇，背景 3 篇 | Phase 2 | 防止漏 prior art |
| Method sketch 数量 | 15-20 个 | Phase 2.5 | 漏斗入口大小 |
| Paradigm 多样性 | ≥3 种不同 paradigm | Phase 2.5 | 防止 idea 同质化 |
| Critic 迭代上限 | 5 轮 | Phase 3 | 防止无限循环 |
| Method Count Cap | ≤8 个送 expert panel | Phase 3 | 防止 panel 审查稀释 |
| Early Kill | iter-1 标记，iter-2 杀 INCREMENTAL | Phase 3 | 早期淘汰弱 novelty |
| Synergy Gate (proven) | threshold 6.0 | Phase 3 | A+B 方法需证明协同 |
| Synergy Gate (unverified) | threshold 6.5 | Phase 3 | 未验证协同更严 |
| Synergy Gate (no argument) | capped at 5.5 | Phase 3 | 无协同论证 auto-REVISE |
| Expert panel pass | ≥3/4 PASS | Phase 3.5 | 多数通过 |
| Kill rate 目标 | >70% | 全局 | 产出质量指标 |

### subagent.yaml 中的规则

```yaml
critic-agent:
  system_prompt: |
    # 关键规则在这里
    # Combination Synergy Gate
    # Derivation check
    # INCREMENTAL tag protocol
```

---

## 常见调优场景

### 场景 1: Kill Rate 太低（<40%）

**症状：** 太多弱 idea 混过 critic，expert panel 负担重。

**检查清单：**
1. `SKILL.md` Phase 3 — Combination Synergy Gate 是否写入？
2. `SKILL.md` Phase 3 — Method Count Cap ≤8？
3. `SKILL.md` Phase 3 — Early Kill Protocol 是否启用？
4. `subagent.yaml` critic-agent — Synergy Gate 规则是否在 system_prompt 中？

**修复：** 参考 `loop/round-val-3.md`（v2→v3 的修复记录）。

### 场景 2: Kill Rate 太高（>90%）

**症状：** Idea 全被杀，0 个存活。

**检查清单：**
1. Phase 2.5 sketch 数量是否够（≥15）？
2. Gap map 是否有足够的 ❌ 格子？
3. Critic threshold 是否设得太严？

**修复：** 增加 Phase 2.5 的 sketch 数量目标，或放宽 Synergy Gate 的 "no argument" cap。

### 场景 3: 全是 Characterization 论文

**症状：** Crystallizer 之后 idea 都是"分析某现象"而非"提出方法"。

**修复：**
1. `SKILL.md` Phase 2.5 — 确认 METHOD-orientation requirement（≥80% 必须有方法 sketch）
2. `subagent.yaml` method-crystallizer-agent — 确认 CHARACTERIZATION auto-kill 规则
3. 检查 `prompts.py` RESEARCHER_INSTRUCTIONS 是否强调 METHOD 导向

### 场景 4: Prior Art 频繁漏杀

**症状：** Idea 到 expert panel 才被发现有 prior art。

**修复：**
1. `SKILL.md` Phase 2.25 — 增强 Prior Art Sweep（增加搜索查询数）
2. `SKILL.md` Phase 1 — 提高 per-subtopic 最低论文数
3. `subagent.yaml` critic-agent — 确认 critic 有 arxiv_search 和 semantic_scholar_search 工具

---

## 如何添加新阶段

1. 在 `SKILL.md` 中定义新阶段（放在合适的位置）：
   ```markdown
   ## Phase X.X: Your New Phase (after Y, before Z)
   
   **Goal:** ...
   
   ### Steps
   1. ...
   
   ### Output
   保存到 `/artifacts/{topic}-survey/your-output.md`
   ```

2. 如果需要新 agent，在 `subagent.yaml` 中添加：
   ```yaml
   your-new-agent:
     description: "..."
     tools: [think_tool, ...]
     system_prompt: |
       ...
   ```

3. 更新 `SKILL.md` 的架构图（ASCII 图）。

---

## 如何改进 Agent Prompt

1. 定位要改的 agent（在 `subagent.yaml` 中找到）
2. 如果 prompt 很短，直接改 `system_prompt` 字段
3. 如果 prompt 很长，提取到 `prompts.py` 并用 `system_prompt_ref` 引用
4. 改完后做验证跑（见下方"验证方法论"）

---

## 验证方法论

每次改 pipeline 后，需要验证改进有效：

### Step 1: 选验证主题

选一个之前跑过且有基线数据的主题（如 KV Cache）。

### Step 2: 跑一次完整 pipeline

```bash
EvoSci -m run --auto-approve
# prompt: 用 deep-survey skill 调研 KV Cache Compression...
```

### Step 3: 对比指标

| 指标 | 基线（改之前） | 新跑 | 判断 |
|------|-------------|------|------|
| Kill Rate | e.g., 18% | e.g., 86% | 改善 |
| Critic Score | e.g., 6.0 | e.g., 8.0 | 改善 |
| PASS Methods | e.g., 7 | e.g., 3 | 质量>数量 |
| Prior Art 漏杀 | e.g., 5 篇 | e.g., 0 篇 | 改善 |

### Step 4: 记录改进

在 `loop/` 目录下创建 `round-<name>.md`，记录：
- 改了什么
- 为什么改
- 验证结果
- 下一步

---

## 目录结构说明

```
EvoScientist/
├── EvoScientist/                     # 源代码（Pipeline 定义在这里）
│   ├── skills/deep-survey/SKILL.md   #   Pipeline 主文件（阶段、规则、prompt 模板）
│   ├── subagent.yaml                 #   Agent 定义（工具、system prompt）
│   ├── prompts.py                    #   Prompt 常量（RESEARCHER_INSTRUCTIONS 等）
│   └── tools/                        #   自定义工具
│       └── paper_reader.py           #     PDF 解析、figure 提取
├── artifacts/                        # 研究产出归档（Phase 6 从 runs/ 复制过来）
│   ├── TOP_IDEAS.md                  #   所有跑次 Top Ideas 汇总
│   ├── RESULTS.md                    #   结果导航（按跑次）
│   └── <topic>-survey-<date>/        #   各跑次产出副本（summary.md 等全部文件）
├── runs/                             # 所有跑次原始输出（EvoSci -m run 的隔离 workspace）
│   ├── val-kvcache-v3/               #   每个 run 有独立的 artifacts/ 子目录
│   │   └── artifacts/<topic>/        #     Pipeline 直接写到这里
│   └── ...                           #
├── loop/                             # Pipeline 改进记录
│   ├── README.md                     #   改进总览（14 轮）
│   └── round-*.md                    #   每轮改进详情
├── docs/                             # 文档
│   ├── usage-guide.md                #   使用指南
│   ├── maintenance-guide.md          #   维护指南（本文件）
│   └── recipes/                      #   部署方案
└── research/                         # 论文收集（手动整理的 JSON）
```

**关键路径关系：**
- Pipeline 写产出到 `runs/<session>/artifacts/<topic>/`（agent 的工作目录）
- Phase 6 自动 `cp -r` 到 `artifacts/<topic>/`（项目根目录，方便浏览）
- 两份内容相同，`runs/` 是原始记录，`artifacts/` 是归档副本

---

## 改进历史参考

Pipeline 经过 14 轮改进，从产出 0 个 METHOD 到稳定 A- 级别：

| 阶段 | 关键改进 | 效果 |
|------|---------|------|
| Phase 1 (R0-R7) | Crystallizer + Critic Loop + Expert Panel | 0 → 3 METHOD |
| Phase 2 (R0-R3) | Translator + Gap Map + Trend Scout | Prior art 命中率提高 |
| Validation (v1-v3) | Synergy Gate + Method Count Cap + Early Kill | Kill rate 18% → 86% |

详见 `loop/README.md` 和各 `loop/round-*.md`。
