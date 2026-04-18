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

## 10. 实时监控 + HITL 交互（Supervisor 体系）

V115-V144 迭代完成的 human-in-the-loop 监管回路。目标：在另一个 terminal / 另一次对话里盯着运行中的 research session，看进度、识别卡死、注入 guidance、必要时紧急打断。

三条监控路径按成本和延迟排：

| 路径 | 成本 | 延迟 | 适合 |
|------|------|------|------|
| `runs watch` | 纯文件 IO | 实时 | 高频刷新、被动盯进度 |
| `runs list` / `runs check` | 文件一次读取 | 即时 | 快速拉状态 |
| supervisor-agent 对话 | LLM 调用 | 秒-十秒 | 复杂查询、多步分析、注入 note |

### 10.1 `runs list` — 所有 run 一览

```bash
evoscientist runs list              # 最近 20 个
evoscientist runs list --all        # 全部
```

输出：
```
┃ Run          ┃ Status           ┃ Phase      ┃ Age     ┃ Artifacts ┃ Size   ┃ Note ┃
│ kv-cache-v3  │ running          │ Phase 3.5  │ 2m ago  │         8 │ 95KB   │      │
│ kv-cache-v2  │ running ⚠ stuck  │ Phase 3    │ 22m ago │         5 │ 60KB   │ 🚨   │
│ kv-cache-v1  │ completed        │ Phase 4.5  │ 3h ago  │        17 │ 325KB  │ 📋   │
│ kv-cache-v0  │ crashed          │ Phase 2    │ 1d ago  │         3 │ 22KB   │      │
```

**Status 语义**（V141 复合信号判定）：
- `running` — status=running 且 15 min 内有文件活动
- `running ⚠ stuck`（红） — status=running 但 `last_activity_age_s > 900` （默认 15 min）。阈值通过 `EVOSCIENTIST_STUCK_THRESHOLD` env var 覆盖
- `completed` — 正常结束
- `crashed`（红） — 进程死但 status 没更新；由 `_pid_alive` 检测
- `failed`（红） — 显式报错

**Note 图标**（V142 urgency）：
- 🚨 — 存在 CRITICAL urgency 的未处理 note
- ⚠ — 存在 HIGH urgency 的未处理 note
- 📋 — 有 supervisor note 但全是 normal urgency 或已处理
- (空) — 无 note

### 10.2 `runs watch` — live dashboard（推荐默认工具）

```bash
evoscientist runs watch                      # 自动选 running run
evoscientist runs watch kv-cache-v2          # 指定
evoscientist runs watch --interval 1 --tail 30
```

单屏刷新显示：

```
kv-cache-v2  ● running  Phase 3 (critic loop iter 2)
started 2026-04-18 15:16  •  phase updated 2026-04-18 15:27  •  last activity 18s ago
refresh every 3.0s  —  Ctrl+C to stop
────────────────────────────────────────────────────────────────────────
Artifacts (12 total, newest first)
    18s ago   24.5KB  kv-cache-survey/critic-reviews/critic-2.md
     2m ago   36.7KB  kv-cache-survey/crystallized-methods-batch2.md
     5m ago   31.4KB  kv-cache-survey/crystallized-methods-batch1.md
     ...+9 older

Supervisor Notes (1 section(s))
  ## Supervisor Note — 2026-04-18 15:25:12 UTC [URGENCY: HIGH]
     Skip eviction-based methods — already covered in prior portfolio

log.txt (last 15 of 842 lines)
────────────────────────────────────────────────────────────────────────
[cyan] Phase 3 iter 2 starting...
[green] ✓ Method M1 critic score 7.2 → PASS
...
```

特性：
- Header 显示 phase 和 last activity；running 但 stuck 会显示红色 `⚠ stuck for Xm`
- Artifacts 按 mtime 倒序（最新最上）
- Supervisor Notes 只显示带时间戳的 `## Supervisor Note — ...` 节（自动过滤 preamble）
- log.txt 着色：cyan=phase 转换、green=PASS/completed、red=error/exception、dim=其他
- Run 结束（completed/failed/crashed）时最后刷一次然后退出

### 10.3 `runs check` — 完整度检查 + 修正提示

```bash
evoscientist runs check                  # 最近一个 run
evoscientist runs check kv-cache-v2      # 指定
evoscientist runs check --all            # 所有 run 一览表
```

单 run 输出：
```
Pipeline Check: kv-cache-v2
  ✓  Phase 1  — Landscape         landscape.md (mandatory)
  ✓  Phase 2  — Deep Analysis     deep-analysis.md (mandatory)
  ...
  ✗  Phase 4  — Report            expert-panel-review-revised.md (mandatory)

⚠ COMPLIANCE: Unresolved REVISE verdicts require re-review
  Action: rewrite → re-run 4 experts → save to:
    runs/kv-cache-v2/artifacts/.../expert-panel-review-revised.md
```

V135-V136 后：支持 batched `crystallized-methods-batch*.md` 和嵌套 `expert-panel/` 子目录布局，不再误报缺失。

### 10.4 两条 guidance 注入方式

#### 方式 A：CLI（精确、脚本化）— 直接调 Python 工具

```bash
python3 -c "
from EvoScientist.tools.run_inspector import inject_research_note
inject_research_note.invoke({
    'run_name': 'kv-cache-v2',
    'note': 'Skip eviction-based methods — already covered in prior portfolio',
    'urgency': 'high',
})"
```

#### 方式 B：supervisor-agent 对话（自然语言）— 推荐

在另一个 terminal 打开一个新 evoscientist 对话，让它走 supervisor-agent：

```bash
evoscientist --auto-approve --ui cli -p "Use supervisor-agent to check on kv-cache-v2 — what phase, any errors? Then inject a HIGH-urgency note telling it to skip eviction methods since we already covered those."
```

supervisor-agent 会自动调 `list_runs` / `get_run_status` / `read_run_artifact` / `inject_research_note` 等工具链，输出结构化的 status 表 + 确认 note 写入。

### 10.5 Urgency 分级（V142）

```python
inject_research_note.invoke({
    'run_name': 'kv-cache-v2',
    'note': '...',
    'urgency': 'normal' | 'high' | 'critical',
})
```

| urgency | 最大延迟 | agent 收到时的 banner | 语义 |
|---------|---------|----------------------|------|
| `normal`（默认） | 一个 phase（5-30 min） | `── ⚠ NEW SUPERVISOR NOTES ──` | 建议性 guidance，"incorporate the guidance" |
| `high` | **秒级**（V143 middleware） | `⚠ ⚠ ⚠ HIGH-URGENCY SUPERVISOR NOTES` | 要求调整计划，"acknowledge in your reasoning" |
| `critical` | **秒级** + 重新 surface 所有 pending notes | `🚨 🚨 🚨 CRITICAL SUPERVISOR NOTES — STOP AND READ` | OVERRIDE 当前工作，"supervisor's instruction wins" |

两层 delivery 机制：
1. **V139 `report_phase` pickup** — agent 每次 phase 切换调 `report_phase()` 时，返回值自带新 note 内容。同步、可见、但延迟 = 一个 phase 时长。
2. **V143 `SupervisorNoteMiddleware`** — 挂在 `before_model` hook，每次 LLM call 前检查 supervisor-note.md mtime vs `.run-status.json:supervisor_note_seen_at` watermark。有新内容立即注入为 `HumanMessage`（Anthropic binding 不接受非连续 SystemMessage，用 `[SUPERVISOR OUT-OF-BAND MESSAGE]` prefix 让 LLM 识别）。

CRITICAL 会清空 `supervisor_note_seen_at` 水印，让之前被忽略的 normal/high note 一并重新暴露——方便"从 normal 升级到 critical"的路径。

#### HITL 操作实战样板

```bash
# Terminal 1: 启动 research
evoscientist -m run -n kv-cache-v3 --auto-approve \
  -p "Survey KV cache compression methods 2024-2026..."

# Terminal 2: 盯进度
evoscientist runs watch kv-cache-v3

# Terminal 3: 发现 agent 在 Phase 2.5 迭代太多，注入 HIGH note
python3 -c "
from EvoScientist.tools.run_inspector import inject_research_note
inject_research_note.invoke({
    'run_name': 'kv-cache-v3',
    'note': 'Cap sketches at 8 ideas total. Skip Q1/Q2 variants, keep only Q3.',
    'urgency': 'high',
})"

# Terminal 3: 后来发现数据集用错了，CRITICAL 紧急制止
python3 -c "
from EvoScientist.tools.run_inspector import inject_research_note
inject_research_note.invoke({
    'run_name': 'kv-cache-v3',
    'note': 'STOP — benchmark should be LongBench-E, not LongBench. Switch immediately.',
    'urgency': 'critical',
})"
```

Agent 会在下次 LLM call 前（通常 < 10s）看到 note，thinking 块会明确 ack。

### 10.6 `runs reflect` — 跑完后提取教训（V117+）

```bash
evoscientist runs reflect kv-cache-v2             # 打印 + 追加到 ideation-memory.md
evoscientist runs reflect kv-cache-v2 --no-write-memory  # 只打印
```

V135 修正：现在正确解析 `killed-ideas.md` 的全部节——`## Crystallizer Kills`、`## Convergence Auto-Kill`、`## Pre-Triage Kills`、`## Prior Art Discovered During Survey`，不再漏掉 V133 强制写入的 `## Crystallizer Kills (Phase 3)` 节。

Expert panel 解析支持 4 种格式（含 `**Final Verdict: REVISE**` 内联加粗）。

### 10.7 `runs promote` — 晋升方法到 portfolio library（V129+）

```bash
evoscientist runs promote kv-cache-v2                # 列出所有方法（★ PASS 标记）
evoscientist runs promote kv-cache-v2 3              # 晋升 Method 3 到 methods-library.md
```

V136 修正：支持 `crystallized-methods-batch1/2.md` 多文件（方法编号跨 batch 全局编号）+ `expert-panel/` 嵌套目录。

### 10.8 跨 run 汇总报告

```bash
evoscientist runs report                         # → RESULTS.md（所有 completed run）
evoscientist runs report --all --output ALL.md   # 包含所有状态
```

### 10.9 对比两个 run

```bash
evoscientist runs diff kv-cache-v1 kv-cache-v2
```

metadata 表、Quality Metrics（PASS 率 + critic avg + Δ）、artifact 新增/删除、summary 文本 diff。

### 10.10 清理旧 run

```bash
evoscientist runs cleanup --older-than 14          # dry run
evoscientist runs cleanup --older-than 14 --yes    # 实际删除
evoscientist runs delete kv-cache-v0               # 单个删除
```

### 10.11 `runs log` — 按条件过滤日志

```bash
evoscientist runs log                          # 最近 run 最后 80 行
evoscientist runs log kv-cache-v1 --tail 200
evoscientist runs log kv-cache-v1 --grep "REVISE"
evoscientist runs log kv-cache-v1 --phase "Phase 3"
```

高亮：Phase 转换（cyan）、PASS/REVISE/REJECT（green/yellow/red）、ERROR/Exception（red）。

---

## 11. Run 目录结构

```
runs/<name>/
├── artifacts/                     ← 研究产出
│   └── <topic>/
│       ├── landscape.md
│       ├── deep-analysis.md
│       ├── questions.md
│       ├── crystallized-methods.md              ← 单文件 OR
│       ├── crystallized-methods-batch1.md       ← V115+ batched 产出
│       ├── crystallized-methods-batch2.md
│       ├── critic-reviews/
│       ├── iterations/
│       ├── killed-ideas.md        ← V93/V105/V133 完整 kill audit
│       ├── expert-panel-review.md 或 expert-panel/    ← V135+ 兼容两种布局
│       │   ├── expert-panel-review.md
│       │   └── expert-panel-review-revised.md
│       ├── summary.md
│       ├── summary-plain.md  ← ⭐ 说人话版
│       └── report.md
├── session.db                     ← LangGraph checkpoint（支持断点续跑）
├── .skills/                       ← run 启动时 skills 的快照
├── .run-status.json               ← 生命周期状态（详见下表）
├── log.txt                        ← 完整输出日志（纯文本，无 ANSI）
└── supervisor-note.md             ← 人工注入的指令
```

**`.run-status.json` 字段：**

| 字段 | 说明 |
|------|------|
| `status` | `running` / `completed` / `failed` / `crashed` |
| `started_at` | 启动时间戳 |
| `pid` | 进程 ID（用于 crash 检测） |
| `current_phase` | agent 主动报告的当前 Phase |
| `phase_updated_at` | `current_phase` 最后更新时间 |
| `last_heartbeat` | V141：每次 phase 边界或 report_phase 时更新 |
| `phase_log` | 所有 phase 的启动时间戳列表 |
| `supervisor_note_seen_at` | V139/V142/V143：watermark 时间戳，防止 supervisor note 重复注入。CRITICAL urgency 注入时会被清零 |
| `ended_at` | 结束时间戳 |

**`supervisor-note.md` 格式：**

```markdown
# Supervisor Notes for run: <name>

---
## Supervisor Note — 2026-04-18 15:25:12 UTC

Routine guidance, surfaced at next phase boundary.

---
## Supervisor Note — 2026-04-18 15:27:45 UTC [URGENCY: HIGH]

High urgency — adjust plan accordingly. Surfaced within seconds.

---
## Supervisor Note — 2026-04-18 15:30:18 UTC [URGENCY: CRITICAL]

Critical override — stop current work. Surfaced within seconds.
```

**stuck 检测**：`list_runs` / `runs watch` 用 `_compute_last_activity()` 计算复合 heartbeat = `max(phase_updated_at, artifact mtimes, log.txt mtime)`。`status=running` 且 age > `EVOSCIENTIST_STUCK_THRESHOLD`（默认 900s）即为 stuck。

---

## 12. Analytics — 分析完成的 run

> V17-V82 新增。对完成 Phase 3.5（有 expert panel）的 run 特别有用。

### 12.1 质量评级

```bash
evoscientist runs grade kv-cache-v1    # 单 run 字母等级 (A+ 到 F)
evoscientist runs grade --all          # 所有已完成 run，按分数排序
```

4 维度加权：Expert Panel PASS 率 (40%) + Critic 均分 (30%) + Artifact 完整度 (20%) + Re-review 合规性 (10%)。

### 12.2 Expert Panel 统计

```bash
evoscientist runs stats               # 跨 run 汇总（PASS/REVISE/REJECT + 合规状态）
evoscientist runs stats kv-cache-v1   # 单 run 详情（专家关注点 + crystallizer kill rate）
```

`runs stats <run>` 还显示 crystallizer kill rate（✅/❌ 计数，绿色 ≥30% = 目标达标）。

### 12.3 Critic 分数走势

```bash
evoscientist runs critic kv-cache-v1  # Phase 3 每轮评分 + ASCII sparkline
```

### 12.4 Pipeline 完整度检查

```bash
evoscientist runs check kv-cache-v1   # 16 项 checklist（必需 + 可选）
evoscientist runs check --all         # 跨 run 缺失项矩阵
```

### 12.5 Phase 时间线

```bash
evoscientist runs timeline kv-cache-v1   # 各 Phase 开始时间 + 耗时
evoscientist runs timeline --all         # 跨 run 平均耗时（⚠ 标注瓶颈 Phase）
```

### 12.6 Portfolio 概览

```bash
evoscientist runs dashboard              # 单屏：排行榜 + 主题分布 + 方法类别 + 推荐
evoscientist runs dashboard --watch      # Rich Live 全屏自动刷新（默认 30s）
```

### 12.7 方法去重 / 搜索

```bash
evoscientist runs similar               # TF-IDF 跨 run 相似方法检测
evoscientist runs search "KV cache"     # 全文搜索所有 artifacts
evoscientist runs search "REVISE" --type expert  # 按 artifact 类型过滤
```

### 12.8 排行榜 / 主题 / 方法类别

```bash
evoscientist runs leaderboard           # 按质量分综合排名
evoscientist runs leaderboard --sort pass   # 按 PASS 数排序
evoscientist runs topics                # 按研究领域分组（9 个类别）
evoscientist runs method-patterns       # 方法类别分布 + 存活率
```

### 12.9 导出

```bash
evoscientist runs export kv-cache-v1    # JSON：元数据 + expert panel + critic scores + artifact 列表
```

---

## 13. Portfolio-Aware 新 Run 工作流

> V59-V82 完整的 portfolio 感知启动流程。避免重复探索，瞄准未覆盖的方向。

### Step 0: 查看 portfolio 现状

```bash
evoscientist runs dashboard          # 快速总览
evoscientist runs grade --all        # 已有 run 的质量分布
```

### Step 1: 生成推荐 prompt

```bash
evoscientist runs suggest --generate-prompt
```

输出：
- 推荐主题 + 方法类别（基于当前 portfolio 的空白）
- 完整 run prompt（直接粘贴用）
- **3 步启动工作流**：

```
Launch workflow:
  # Step 1: save prompt
  cat > prompt.txt << 'EOF'
  Survey the research landscape for: ...
  EOF
  # Step 2: pre-inject portfolio context
  evoscientist runs prep-note <suggested-run-name>
  # Step 3: launch
  uv run python -m EvoScientist -m run -n <name> --auto-approve --ui cli -p "$(cat prompt.txt)"
```

### Step 2: Pre-inject portfolio context

```bash
evoscientist runs prep-note <run-name>
```

在 `runs/<name>/supervisor-note.md` 中注入：
- Already Explored Topics（避免重复）
- Method Categories Already Tried
- **Underexplored Categories（PRIORITIZE）**
- Specific Methods Already in Portfolio（DO NOT REPRODUCE，最多 30 个）
- High-Value Research Gaps
- **Quality Feedback from Historical Runs**（best/worst run + 成功模式 threshold）

Agent 在每个 Phase 转换时读取此文件，视为 high-priority guidance。

### Step 3: 启动 run

```bash
uv run python -m EvoScientist -m run -n <name> --auto-approve --ui cli -p "$(cat prompt.txt)"
```

### Step 4: 跑完后评级

```bash
evoscientist runs grade <name>
evoscientist runs stats <name>     # 查看 crystallizer kill rate
```

---

## 13. MCP Server — 让 Claude Code 驱动或扮演 pipeline

V146-V148 提供的 MCP 接口，注册到 Claude Code（或任意 MCP 客户端）后：
- **驱动**：Claude Code 直接调 `launch_run(run_name, prompt)` 启动 pipeline，调 `list_runs` / `inject_research_note` 全程监督
- **扮演**：`.env` 里某个 agent `PROVIDER=supervisor-mcp`，pipeline 每次调它的 LLM 就把请求推给 Claude Code，Claude Code 的回答就是那个 agent 的输出

### 13.1 启动 MCP server

```bash
# 一次性
./scripts/evoscientist-mcp-server.sh

# macOS launchctl 常驻
sed "s|__PROJECT_ROOT__|$(pwd)|g" scripts/com.evoscientist.mcp-server.plist \
  > ~/Library/LaunchAgents/com.evoscientist.mcp-server.plist
launchctl load ~/Library/LaunchAgents/com.evoscientist.mcp-server.plist
```

默认 `http://127.0.0.1:8765`，环境变量覆盖 `EVOSCIENTIST_MCP_HOST` / `EVOSCIENTIST_MCP_PORT`。

### 13.2 注册到 Claude Code

```bash
claude mcp add --transport http evoscientist-hitl http://127.0.0.1:8765/mcp
```

### 13.3 驱动模式 — Claude Code 从外部操作 pipeline

在 Claude Code 会话里：
> "Use evoscientist-hitl MCP to launch a research run on 'speculative decoding efficiency 2024-2026'. Monitor it and inject CRITICAL guidance if Phase 2.5 sketches look duplicated with our portfolio."

Claude Code 依次调 `launch_run` → `list_runs` → `get_run_status` → `inject_research_note(urgency='critical')` → `reflect_run` → `promote_method`。

### 13.4 扮演模式 — Claude Code 成为 pipeline 的某个 agent

```bash
# .env
EVOSCIENTIST_AGENT_EXPERT_D_MODEL=claude
EVOSCIENTIST_AGENT_EXPERT_D_PROVIDER=supervisor-mcp

# 若 pipeline 与 MCP server 不在同进程，加这条：
EVOSCIENTIST_SUPERVISOR_MCP_URL=http://127.0.0.1:8765
```

跑 `evoscientist -m run -n ... -p "..."`，每次 Expert D 要评方法，请求会 queue 到 MCP server。Claude Code 对话里调 `pending_supervisor_requests` → `get_supervisor_request(id)` 看上下文 → 思考 → `answer_supervisor_request(id, ...)` 写答案。pipeline 立即 unblock，Expert D 的输出就是 Claude Code 的回答。

多 agent 可同时走这条路——比如把 `QUESTIONER` 和 `EXPERT_D` 都设 `supervisor-mcp`，Phase 2.5 sketch 和 Phase 3.5 prior-art 评审都由 Claude Code 完成。

### 13.5 超时 fallback

```
EVOSCIENTIST_SUPERVISOR_MCP_TIMEOUT=600   # 默认 10 分钟
```

若 supervisor 10 分钟没答，agent 收到 `[MCP supervisor timeout — proceeding with empty output]`，pipeline 继续跑（避免卡死）。

### 13.6 所有 MCP 工具速查

| 类别 | 工具 | 用途 |
|------|------|------|
| 只读 | `list_runs(limit)` | 所有 run + stuck/urgent 状态 |
| 只读 | `get_run_status(run_name)` | 单 run 详情 |
| 只读 | `read_run_artifact(run_name, filename)` | 读 artifact |
| 只读 | `get_run_log_tail(run_name, lines)` | log tail |
| 干预 | `inject_research_note(run_name, note, urgency)` | 注入 guidance |
| 生命周期 | `launch_run(run_name, prompt, auto_approve, background)` | 启动 pipeline |
| 生命周期 | `reflect_run(run_name, write_memory)` | 提取教训 |
| 生命周期 | `promote_method(run_name, method_num)` | 晋升方法 |
| 扮演 | `pending_supervisor_requests()` | 列待办 |
| 扮演 | `get_supervisor_request(id)` | 读完整 messages |
| 扮演 | `answer_supervisor_request(id, content)` | 写答案 |
| 扮演 | `cancel_supervisor_request(id)` | 取消（返空给 agent）|
