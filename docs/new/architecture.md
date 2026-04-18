# EvoScientist v7 — Architecture

> 12 个专家 agent 的职责分工、输入/输出契约、文件产出矩阵。

---

## 1. Agent Roster

定义在 `EvoScientist/subagent.yaml`。每个 agent 独立 system prompt + 受限 toolset。

| Agent | 职责 | 主要工具 | 何时调用 |
|-------|------|---------|---------|
| **planner** | 写实验计划（stages / success signals / deps） | `think_tool` | Full Mode 才用 |
| **research** | 广搜 + 精读 + 图表提取 + citation 追踪 | arxiv / s2 / tavily / pdf / fig | Phase 1, 1.5, 2 |
| **critic** | 审 novelty / depth / actionability，返 PASS/FAIL | arxiv / s2 / tavily / pdf | Phase 3 每轮 |
| **questioner** | 生成 15-20 method sketches (WHY + HOW hint) | `think_tool` | Phase 2.5 |
| **method-crystallizer** | 把 sketches 凝成 spec，kill ≥ 30% | `think_tool` | Phase 3 每轮 |
| **expert-panel** | 4 专家 (A/B/C/D) 独立评审 | `think_tool` | Phase 3.5 |
| **code** | 跑 pilot experiment (<50 lines, <10 min) | bash / python | Phase 3 (Full Mode) |
| **debug** | 解构 stack trace / 排查失败 | bash / python | Phase 3 失败时 |
| **data-analysis** | 读实验 log，画图，写 metric | python / matplotlib | Phase 3 后 |
| **writing** | 合成 summary.md / report.md / killed-ideas.md | `think_tool` | Phase 4 |
| **explainer** ⭐ | **说人话版** summary-plain.md + Mermaid + 类比 | `think_tool` | **Phase 4.5**（NEW） |
| **translator** | EN → ZH，保留技术词 | `think_tool` | Phase 5 |

---

## 2. Phase → Agent → Artifact 矩阵

| Phase | Agent(s) | 输入 | 输出文件 | 硬约束 |
|-------|----------|------|---------|-------|
| 1 | research | topic | `landscape.md` | ≥ 30 篇，分 taxonomy |
| 1.5 | research | landscape | 追加 trend 到 `landscape.md` | ≥ 50% 近 12 个月 |
| 2 | research | landscape | `deep-analysis.md`, `figures/` | 15-20 篇精读 |
| 2.25 | research | deep-analysis | `gap-map.md` | 覆盖矩阵有 ❌ cell |
| 2.5 | questioner | gap-map + deep-analysis | `questions.md` | 15-20 sketches, 每个有 WHY |
| 3 | crystallizer + critic | questions | `crystallized-methods.md`, `iterations/iteration-N.md`, `critic-reviews/critic-N.md`, `killed-ideas.md` | Kill rate ≥ 30%/轮, max 5 轮 |
| 3.5 | expert-panel | crystallized | `expert-panel-review.md` | 4 专家独立打分 |
| 4 | writing | 全部上游 | `summary.md`, `report.md`, `killed-ideas.md` (最终版) | METHOD 不是 characterization |
| **4.5** | **explainer** | `summary.md` + `crystallized-methods.md` | **`summary-plain.md`** | 每 idea 1 个类比 + Mermaid + ASCII |
| 5 | translator | 所有 EN md | `zh/summary.zh.md`, `zh/summary-plain.zh.md`, `zh/report.zh.md`, `zh/killed-ideas.zh.md` | 技术词保留英文 |
| 6 | orchestrator | 所有产出 | `artifacts/<topic>/` | 归档 checklist 完整 |

---

## 3. 数据流

```
topic (user prompt)
    │
    ▼
┌──────────────────── Phase 1-2 (research-agent × 4次) ──────────────────┐
│  landscape.md ──▶ deep-analysis.md ──▶ gap-map.md                      │
│        ▲                                                                │
│        └─ 1.5 trend scout (追加)                                        │
└─────────────────────────────────────────────────────────────────────────┘
    │
    ▼
┌──────────────────── Phase 2.5 (questioner-agent) ──────────────────────┐
│  questions.md  (15-20 sketches with WHY)                                │
└─────────────────────────────────────────────────────────────────────────┘
    │
    ▼
┌──────────────────── Phase 3 (critic loop, 2-5轮) ──────────────────────┐
│                                                                         │
│   questions ──▶ [crystallizer] ──▶ ideas_N ──▶ [critic] ──▶ PASS/FAIL  │
│                      ▲                               │                  │
│                      │             FAIL / PIVOT ◀───┘                   │
│                      └──────────────┘                                    │
│                                                                         │
│  产出：crystallized-methods.md, iterations/*.md, critic-reviews/*.md   │
└─────────────────────────────────────────────────────────────────────────┘
    │
    ▼
┌──────────────────── Phase 3.5 (expert-panel × 4) ──────────────────────┐
│  Expert A (systems) ┐                                                   │
│  Expert B (theory)  ├──▶ expert-panel-review.md (PASS / REVISE / REJECT)│
│  Expert C (clarity) │                                                   │
│  Expert D (prior)   ┘                                                   │
└─────────────────────────────────────────────────────────────────────────┘
    │
    ▼
┌──────────────────── Phase 4 (writing-agent) ───────────────────────────┐
│  summary.md  (投稿级, dense)                                             │
│  report.md   (完整详细)                                                  │
│  killed-ideas.md  (最终版)                                               │
└─────────────────────────────────────────────────────────────────────────┘
    │
    ▼
┌──────────────────── Phase 4.5 (explainer-agent) ⭐ NEW ─────────────────┐
│  summary-plain.md  (非专家可懂)                                          │
│    - 每 idea 1 个日常类比                                                 │
│    - Mermaid flowchart                                                  │
│    - ASCII fallback                                                     │
│    - 原始数字保留不简化                                                   │
│    - 不加新 insight                                                      │
└─────────────────────────────────────────────────────────────────────────┘
    │
    ▼
┌──────────────────── Phase 5 (translator-agent) ────────────────────────┐
│  zh/summary.zh.md                                                       │
│  zh/summary-plain.zh.md                                                 │
│  zh/report.zh.md                                                        │
│  zh/killed-ideas.zh.md                                                  │
└─────────────────────────────────────────────────────────────────────────┘
    │
    ▼
┌──────────────────── Phase 6 (orchestrator, cp) ────────────────────────┐
│  runs/<name>/artifacts/<topic>/  ──▶  artifacts/<topic>/  (归档副本)    │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 4. 关键设计决策

### 4.1 为什么 Phase 4.5 必须在 Phase 4 之后

- **避免污染 idea 生成**：explainer 只能翻译，不能创作。放前面会把"好懂"当成 idea 筛选标准。
- **summary.md 必须先定稿**：explainer 读 `summary.md` + `crystallized-methods.md` 作为 single source of truth。
- **可选但强制**：Phase 4.5 虽然非核心贡献，但 SKILL.md 标记为 `MANDATORY`，archive checklist 会校验 `summary-plain.md` 存在。

### 4.2 为什么 explainer tool 只有 `think_tool`

- **禁止 web 搜索**：防止 explainer 看到新论文后添加"这个方法和 XXX 比"之类的新内容。
- **禁止代码执行**：防止生成数据。所有数字必须 1:1 抄自上游。
- **只能思考**：结构化重写已有内容 = explainer 的全部能力。

### 4.3 Phase 4.5 → Phase 5 顺序

- translator 必须翻译 `summary-plain.md`，所以 4.5 → 5。
- 如果 4.5 失败，5 依然必须跑（翻译 summary.md 等），但会缺 `summary-plain.zh.md`。
- Phase 6 archive checklist 两个都校验。

---

## 5. 文件产出 Checklist（Phase 6 归档前校验）

**必须存在：**
- [x] `landscape.md`, `deep-analysis.md`, `gap-map.md`, `questions.md`
- [x] `crystallized-methods.md`, `killed-ideas.md`
- [x] `critic-reviews/critic-*.md` (至少 2 个)
- [x] `iterations/iteration-*.md` (至少 2 个)
- [x] `expert-panel-review.md`
- [x] `summary.md`, `report.md`
- [x] **`summary-plain.md`** ⭐
- [x] `zh/summary.zh.md`, `zh/killed-ideas.zh.md`
- [x] **`zh/summary-plain.zh.md`** ⭐

**可选存在（Full Mode）：**
- `pilot-results/` (code-agent 跑的 pilot 实验)
- `data-analysis/` (data-analysis-agent 的图表)

---

## 6. Fail-safe 与 Skip 规则

| 情况 | 行为 |
|------|------|
| research-agent PDF 下载失败 | 继续（只用 abstract + 元数据） |
| critic-agent 连续 3 轮 FAIL | 自动 PIVOT（换 idea 方向） |
| expert-panel 全 REVISE | 自动 re-review cycle（最多 1 次） |
| explainer-agent 失败 | `summary-plain.md` 由 orchestrator 写最简版 |
| translator-agent 失败 | `zh/` 空，但不阻塞 Phase 6 |
| Phase 6 校验失败 | 报告缺失文件，但归档还是执行 |
