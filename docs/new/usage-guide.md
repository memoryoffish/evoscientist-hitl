# EvoScientist Deep-Survey v7 — 使用指南

> 从零到跑出一份研究报告 + 人话版解释 的完整流程。

---

## 0. 前置条件

| 要求 | 命令检查 |
|------|---------|
| Python 3.11+ | `uv run python --version` |
| uv 已安装 | `uv --version` |
| Anthropic / OpenAI key | 检查 `.env` 或 `~/.claude/` |
| `TAVILY_API_KEY` | `echo $TAVILY_API_KEY`（web search 用） |

项目环境统一用 **uv** 启动。不要用 `pip install` 或系统 Python。

---

## 1. 启动一次 Deep-Survey

### 1.1 隔离模式（推荐）

每次 run 有独立目录 `runs/<name>/`，互不干扰。

```bash
uv run python -m EvoScientist -m run -n <run-name> --auto-approve --ui cli \
  -p "$(cat your-prompt.txt)"
```

参数：
- `-m run` — 隔离 workspace 模式
- `-n <name>` — run 目录名（冲突会自动加 `_1`、`_2`）
- `--auto-approve` — 所有工具调用自动批准（长时间无人值守必需）
- `--ui cli` — 纯命令行输出（无 TUI，方便 `nohup` + log 文件）
- `-p "..."` — 一次性 prompt（跑完就退）

### 1.2 后台跑（> 30 分钟的 job）

```bash
nohup uv run python -m EvoScientist -m run -n my-topic --auto-approve --ui cli \
  -p "$(cat prompt.txt)" > runs/my-topic-log.txt 2>&1 &
echo "PID: $!"
```

### 1.3 交互模式（调试 / 试探）

```bash
uv run python -m EvoScientist
```

进入后粘贴 prompt。遇到 tool 批准时回复 `3`（Approve all）。

---

## 2. Prompt 模板

```
请使用 deep-survey skill 对以下方向做一次完整的文献调研+方法生成：

主题: <你的主题>
模式: Lite（纯文本分析，不跑代码）  # 或 Full（要 GPU）
预期产出: 3-5 个 novel method ideas，每个有实验设计
目标会议: AAAI/ACL/NeurIPS (B+ 及以上)

关键约束:
- 至少 50% 论文来自近 12 个月
- 方法必须是 METHOD 类型，不要 characterization
- 每个 idea 必须有 derivation basis（数字来源可追溯）
- **必须跑 Phase 4.5 Explainer**，产出 summary-plain.md（说人话版本，含 Mermaid 图+类比）

输出到 artifacts/<topic>/
```

三个硬约束（务必保留）：
1. **Recency ≥ 50%** — 强制跑 Phase 1.5 Trend Scout
2. **METHOD not characterization** — 防止出"analysis 论文"
3. **Phase 4.5 mandatory** — 强制产出 summary-plain.md

---

## 3. Pipeline 执行流程

| 阶段 | Agent | 做什么 | 产出 |
|------|-------|--------|------|
| 1 | research | 广搜 30-50 篇论文，建 taxonomy | `landscape.md` |
| 1.5 | research | Trend Scout — 90 天内热点 | 追加到 `landscape.md` |
| 2 | research | 精读 15-20 篇 + figure extraction | `deep-analysis.md`, `figures/` |
| 2.25 | research | Gap Map 覆盖矩阵 | `gap-map.md` |
| 2.5 | questioner | 15-20 个 method sketches + WHY | `questions.md` |
| 3 | crystallizer + critic | 2-5 轮淘汰循环，kill ≥ 30% | `crystallized-methods.md`, `critic-reviews/`, `iterations/` |
| 3.5 | expert-panel | 4 专家评审 (A=systems, B=theory, C=clarity, D=prior art) | `expert-panel-review.md` |
| 4 | writing | 合成 final summary + report | `summary.md`, `report.md`, `killed-ideas.md` |
| **4.5** ⭐ | **explainer** | **说人话 + Mermaid + 类比** | **`summary-plain.md`** |
| 5 | translator | EN → ZH | `zh/summary.zh.md`, `zh/summary-plain.zh.md` |
| 6 | orchestrator | 归档到项目根目录 | `artifacts/<topic>/` 完整副本 |

**典型运行时间：** Lite Mode 30-60 min（Phase 3 critic loop 是耗时大头）。

---

## 4. 在哪里看结果

### 4.1 路径

`-m run -n my-topic` 模式会写到两个地方：

| 路径 | 说明 |
|------|------|
| `runs/my-topic/artifacts/<topic>/` | 原始产出，完整保留 |
| `artifacts/<topic>/` | Phase 6 归档副本（推荐看这里） |

### 4.2 目录结构

```
artifacts/<topic>/
├── landscape.md              # 知识库（论文分类 + key people）
├── deep-analysis.md          # 反直觉发现 + 矛盾
├── gap-map.md                # 覆盖矩阵（❌=空白=机会）
├── questions.md              # 所有 method sketches
├── crystallized-methods.md   # 存活方法完整规格
├── critic-reviews/           # 每轮 critic 评审
├── iterations/               # 每轮 idea 状态
├── expert-panel-review.md    # 4 专家评审
├── killed-ideas.md           # 被杀 idea + 原因
├── summary.md                # 技术版（投稿用）
├── summary-plain.md          # ⭐ 人话版（v7 新）
├── report.md                 # 完整详细报告
├── figures/                  # 论文图提取
└── zh/
    ├── summary.zh.md
    ├── summary-plain.zh.md   # ⭐ 人话版中文
    ├── killed-ideas.zh.md
    └── report.zh.md
```

### 4.3 推荐阅读顺序

**初次看：**
1. `summary-plain.md` — 3 分钟懂这一轮在干什么
2. `summary.md` — 技术细节
3. `killed-ideas.md` — prior art 分布（避免走老路）

**深入判断：**
4. `expert-panel-review.md` — 专家评审
5. `gap-map.md` — 还有哪些空白
6. `crystallized-methods.md` — 完整 spec

---

## 5. 评估产出质量

| 指标 | 优秀 | 合格 | 差 |
|------|------|------|-----|
| Kill Rate | >70% | 40-70% | <40%（审查太松） |
| Critic 平均分 | >7.0 | 5.5-7.0 | <5.5 |
| 存活 METHOD | 3-5 | 1-2 | 0 |
| Expert Panel 结论 | 全 PASS | 有 REVISE | 全 REJECT |
| `summary-plain.md` | 非专家读完能复述 idea | 大致能懂 | 还是看不懂 |

**`summary-plain.md` 的验收标准**（Phase 4.5 核心验证）：
- [ ] 每个 idea 有 ≥ 1 个日常类比
- [ ] 每个 idea 有 Mermaid 图 + ASCII fallback
- [ ] PPL / kill rate / arXiv ID 等原始数字全部保留
- [ ] 不添加新 insight（只翻译，不创作）
- [ ] 非专家读完能说出"这方法在干什么、为什么重要"

---

## 6. 常见问题

**Q: Kill rate 太低 (<40%)？**
A: 检查 `subagent.yaml` 的 Combination Synergy Gate / Method Count Cap / Early Kill Protocol 是否启用。

**Q: 0 个 METHOD idea 存活？**
A: 看 `killed-ideas.md`：
- prior art 太密集 → 换方向
- idea 太浅 → 加强 `deep-analysis.md`

**Q: Expert Panel 全 REVISE？**
A: Pipeline 会自动 revision + re-review。如果二轮后仍 REVISE，结构性问题，换 idea。

**Q: `summary-plain.md` 没产出？**
A: Phase 4.5 是新阶段，可能 orchestrator 跳过了。检查：
1. `SKILL.md` 里 Phase 4.5 section 是否存在
2. `subagent.yaml` 里 `explainer-agent` 是否定义
3. 手动触发：重新跑时加一句 `**必须跑 Phase 4.5 Explainer**`

---

## 7. 跑不同主题

只换 prompt 的"主题"行：

```
主题: State Space Models and Attention Hybrid Architectures
主题: Speculative Decoding for LLM Inference Acceleration
主题: Long Video Generation and Interactive Editing
```

Gap map 轴会自动适配每个领域。

---

## 8. Full Mode（有 GPU 时）

```
模式: Full（需要 GPU，会跑 pilot experiment）
```

Phase 3 额外步骤：
- Critic score 5-7 的边缘 idea → code-agent 跑 <50 行 pilot
- 失败 → kill (带实验证据)
- 成功 → empirical backing

---

## 9. 历史跑次参考

```bash
ls runs/         # 所有历史 run（含中间状态）
ls artifacts/    # 归档产出（方便浏览）
cat artifacts/TOP_IDEAS.md   # 跨跑次 idea 汇总
cat artifacts/RESULTS.md     # 结果导航
```

---

## 10. 实时监控（Supervisor 功能）

V1-V13 新增的监控生态，适用于后台长时间 run。

### 10.1 查看所有 runs

```bash
evoscientist runs list           # 列出最近 20 个 run（含状态/Phase/大小）
evoscientist runs list --all     # 列出全部
```

输出示例：
```
┃ Run          ┃ Status    ┃ Phase      ┃ Age     ┃ Artifacts ┃ Size   ┃
│ kv-cache-v2  │ running   │ Phase 3.5  │ 2m ago  │         8 │ 95KB   │
│ kv-cache-v1  │ completed │ Phase 4.5  │ 3h ago  │        17 │ 325KB  │
│ kv-cache-v0  │ crashed   │ Phase 2    │ 1d ago  │         3 │ 22KB   │
```

Status 颜色：**green=running, cyan=completed, red=failed/crashed, dim=unknown（旧 run）**

### 10.2 查看单个 run 状态

```bash
evoscientist supervise kv-cache-v2
```

显示：run_status、当前 Phase、最近 artifact 列表、supervisor note（如有）、log 末尾。

### 10.3 实时跟踪

```bash
evoscientist supervise kv-cache-v2 --watch
```

每 10 秒刷新。当 run 变为 completed/failed/crashed 时自动停止。

### 10.4 向运行中的 run 注入指令

```bash
evoscientist supervise kv-cache-v2 --inject "只保留 quantization 方向，跳过 eviction 类方法"
```

注入到 `runs/kv-cache-v2/supervisor-note.md`，agent 在下一个 Phase 开始时读取并执行。

### 10.5 跨 run 汇总报告

```bash
evoscientist runs report                         # → RESULTS.md（所有 completed run 的 summary）
evoscientist runs report --all --output ALL.md   # 包含所有状态
```

### 10.6 对比两个 run

```bash
evoscientist runs diff kv-cache-v1 kv-cache-v2
```

显示：metadata 对比表、新增/删除 artifact 文件、summary 文本 diff（unified，前 60 行）。

### 10.7 清理旧 run

```bash
evoscientist runs cleanup --older-than 14          # 查看将被删除的（dry run）
evoscientist runs cleanup --older-than 14 --yes    # 实际删除
evoscientist runs delete kv-cache-v0               # 删除单个 run
```

---

## 11. Run 目录结构（V1-V13 完整版）

```
runs/<name>/
├── artifacts/              ← 研究产出
│   └── <topic>/
│       ├── landscape.md
│       ├── summary.md
│       ├── summary-plain.md  ← ⭐ 说人话版
│       └── ...
├── session.db              ← LangGraph checkpoint（支持断点续跑）
├── .skills/                ← run 启动时 skills 的快照（不受后续修改影响）
├── .run-status.json        ← 生命周期状态 {status, started_at, pid, current_phase, ended_at}
├── log.txt                 ← 完整输出日志（纯文本，无 ANSI）
└── supervisor-note.md      ← 人工注入的指令（如有）
```

**`.run-status.json` 字段：**

| 字段 | 说明 |
|------|------|
| `status` | `running` / `completed` / `failed` / `crashed` |
| `started_at` | 启动时间戳 |
| `pid` | 进程 ID（用于 crash 检测） |
| `current_phase` | agent 主动报告的当前 Phase（实时，非 artifact 推断） |
| `phase_updated_at` | `current_phase` 最后更新时间 |
| `ended_at` | 结束时间戳 |
