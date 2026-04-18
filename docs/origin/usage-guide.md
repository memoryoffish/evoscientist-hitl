# EvoScientist Deep-Survey 使用指南

> 从零到跑出一份研究报告的完整流程。

---

## 前置条件

1. Python 3.11+ 已安装
2. 已配置 LLM provider key（`EvoSci onboard` 或环境变量）
3. 已配置 `TAVILY_API_KEY`（web search 用）

```bash
# 快速检查
EvoSci -h          # 确认 CLI 可用
echo $TAVILY_API_KEY  # 确认 search key 存在
```

---

## 1. 启动一次 Deep-Survey

```bash
# 隔离工作空间模式（推荐 — 每次 run 有独立目录）
EvoSci -m run

# 或交互模式
EvoSci
```

进入后，给 prompt：

```
用 deep-survey skill 调研 <你的主题>。
Lite Mode。
输出到 artifacts/<topic>-survey-<date>/
```

**Prompt 模板：**

```
请使用 deep-survey skill 对以下方向做一次完整的文献调研+方法生成：

主题: KV Cache Compression for LLM Inference
模式: Lite（纯文本分析，不跑代码）
预期产出: 3-5 个 novel method ideas，每个有实验设计
目标会议: AAAI/ACL/NeurIPS (B+ 及以上)

关键约束:
- 至少 50% 论文来自近 12 个月
- 方法必须是 METHOD 类型，不要 characterization
- 每个 idea 必须有 derivation basis（数字来源可追溯）
```

### Auto-Approve（长时间无人值守）

```bash
EvoSci -m run --auto-approve
```

或在 session 内回复 `3`（Approve all）。

---

## 2. Pipeline 执行流程

Pipeline 自动按以下阶段执行（无需干预）：

| 阶段 | 做什么 | 产出文件 |
|------|--------|---------|
| Phase 1 | 广搜 30-50 篇论文，建 taxonomy | `landscape.md` |
| Phase 1.5 | Trend Scout — 90 天内热点 | 追加到 `landscape.md` |
| Phase 2 | 精读 15-20 篇，提取 deep analysis | `deep-analysis.md` |
| Phase 2.25 | Gap Map — 覆盖矩阵 | `gap-map.md` |
| Phase 2.5 | Questioner — 15-20 个 method sketches | `questions.md` |
| Phase 3 | Critic Loop (2-5 轮) — 淘汰弱 idea | `crystallized-methods.md`, `critic-reviews/critic-N.md`, `iterations/iteration-N.md` |
| Phase 3.5 | Expert Panel (4 experts) | `expert-panel-review.md` |
| Phase 4 | Final Synthesis | `summary.md`, `report.md`, `killed-ideas.md` |
| Phase 5 | 中文翻译 | `zh/summary.zh.md` |
| Phase 6 | 归档到项目根目录 | 复制到 `artifacts/<topic>-survey-<date>/` |

**典型运行时间：** Lite Mode 30-60 分钟（取决于 LLM 速度和搜索量）。

---

## 3. 在哪里看结果

### 结果存放位置

`EvoSci -m run` 使用隔离 workspace，产出会写到两个地方：

| 位置 | 说明 |
|------|------|
| `artifacts/<topic>-survey-<date>/` | **推荐看这里** — Phase 6 归档到项目根目录的副本 |
| `runs/<session>/artifacts/<topic>-survey-<date>/` | 原始 run 目录（完整保留） |

> **注意：** 如果你用的是早期版本（Phase 6 归档还没上线），结果只在 `runs/` 下。
> 可以手动复制：`cp -r runs/<session>/artifacts/<topic>/ artifacts/`

### 目录结构

```
artifacts/kvcache-compression-survey-20260414-1430/
├── landscape.md              # 知识库（论文分类、key people）
├── deep-analysis.md          # 深度分析（反直觉发现、矛盾）
├── gap-map.md                # 覆盖矩阵（❌=空白=机会）
├── questions.md              # 所有 method sketches
├── crystallized-methods.md   # 存活的方法详细规格
├── critic-reviews/           # 每轮 critic 评审
│   ├── critic-1.md
│   ├── critic-2.md
│   └── ...
├── iterations/               # 每轮迭代的 idea 状态
├── expert-panel-review.md    # 专家评审（4 experts）
├── killed-ideas.md           # 被杀掉的想法 + 原因
├── summary.md                # ← 先看这个
├── report.md                 # 完整报告
├── figures/                  # 论文图表提取
└── zh/                       # 中文翻译
    ├── summary.zh.md
    └── killed-ideas.zh.md
```

**推荐阅读顺序：**
1. `summary.md` — 核心发现 + 方法概要 + 实验设计
2. `killed-ideas.md` — 了解 prior art 分布（避免走老路）
3. `expert-panel-review.md` — 专家评审意见
4. `gap-map.md` — 还有哪些空白可以探索
5. `crystallized-methods.md` — 方法的完整技术规格

---

## 4. 评估产出质量

### 关键指标

| 指标 | 好 | 一般 | 差 |
|------|-----|------|-----|
| Kill Rate | >70% | 40-70% | <40%（审查太松） |
| Critic Score | >7.0 | 5.5-7.0 | <5.5 |
| PASS Methods | 3-5 个 | 1-2 个 | 0 个 |
| Expert Panel | 全票 PASS | 有 REVISE | 全 REJECT |

### 常见问题

**Q: Kill rate 太低（<40%）怎么办？**
A: 说明 critic 不够严格或 idea 来源太窄。检查：
- Combination Synergy Gate 是否启用（`SKILL.md` 和 `subagent.yaml`）
- Method Count Cap 是否设为 8
- Early Kill Protocol 是否启用

**Q: 0 个 METHOD idea 存活？**
A: 检查 `killed-ideas.md`，看是 prior art 太密集（换方向）还是 idea 太浅（需要更好的 deep analysis）。

**Q: Expert Panel 全给 REVISE？**
A: Pipeline 会自动执行 revision + re-review cycle。如果 re-review 后仍然 REVISE，说明 idea 本身有结构性问题。

---

## 5. 跑不同主题

只需更换 prompt 中的主题：

```
# 例 1: SSM/Mamba 混合架构
主题: State Space Models and Attention Hybrid Architectures

# 例 2: 推测解码
主题: Speculative Decoding for LLM Inference Acceleration

# 例 3: 长视频生成
主题: Long Video Generation and Interactive Editing
```

**注意：** 不同主题的 gap map 轴完全不同，pipeline 会自动适配。

---

## 6. 从历史跑次中学习

所有跑次的原始输出在 `runs/` 目录，归档副本在 `artifacts/`：

```bash
# 原始 run 目录（完整，含 agent 中间状态）
ls runs/
# val-kvcache-v3/    ← 最新验证跑（86% kill rate, A-）
# val-longvideo-r2/  ← 长视频方向（87% kill rate, A-）
# loop-p2-r3/        ← 最多方法产出（12 个 PASS）

# 归档到根目录的产出（方便浏览）
ls artifacts/
# kvcache-compression-survey-20260414-1430/
# efficient-attention-long-context-survey-20260413-1700/
```

跨跑次的 idea 汇总见 `artifacts/TOP_IDEAS.md`，结果导航见 `artifacts/RESULTS.md`。

---

## 7. Full Mode（有 GPU 时）

在 prompt 中指定：

```
模式: Full（需要 GPU，会跑 pilot experiment）
```

Full Mode 额外步骤：
- Critic score 5-7 的边缘 idea 会用 code-agent 跑 <50 行的 pilot experiment
- Pilot 失败 → idea 被杀（附带实验证据）
- Pilot 成功 → idea 获得 empirical backing
- 结果保存在 `pilot-results/`
