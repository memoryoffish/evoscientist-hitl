# EvoScientist Subagent 合并方案：17 → 9

> 日期：2026-04-18
> 状态：提案（待实施）

## 背景

当前 `EvoScientist/subagent.yaml` 定义了 17 个 agent，其中大量 agent：
- tools 完全相同（只有 `think_tool`）
- 职责高度重叠（4 个 expert 各自独立但结构一致）
- 可通过参数化 mode/role 合并而不损失功能

## 合并总览

| 变更类型 | 原 Agent | → 合并为 |
|----------|----------|----------|
| 保留 | planner-agent | planner-agent |
| 保留 | research-agent | research-agent |
| 保留 | questioner-agent | questioner-agent |
| 保留 | method-crystallizer-agent | method-crystallizer-agent |
| 保留 | critic-agent | critic-agent |
| 合并 5→1 | expert-a/b/c/d + expert-panel | **expert-panel-agent**（role 参数化） |
| 保留 | supervisor-agent | supervisor-agent |
| 合并 3→1 | code + debug + data-analysis | **code-agent**（mode 参数化） |
| 合并 3→1 | writing + explainer + translator | **writing-agent**（mode 参数化） |

净减少：17 → 9（-8 个定义，0 功能损失）

---

## 9 个 Agent 详细规格

### 1. planner-agent

- **Tools**: `think_tool`
- **Skills**: `/skills/`
- **职责**: 实验计划与反思迭代
- **模式**: `PLAN` / `REFLECTION`（已有）
- **改动**: 无

### 2. research-agent

- **Tools**: `arxiv_search`, `semantic_scholar_search`, `semantic_scholar_citations`, `semantic_scholar_author`, `tavily_search`, `parse_paper_pdf`, `analyze_paper_figures`, `extract_paper_figures`, `compare_papers`, `think_tool`（共 10 个）
- **Skills**: `/skills/`
- **职责**: 文献深度搜索、PDF 解析、图表提取分析、引用链追踪
- **改动**: 无

### 3. questioner-agent

- **Tools**: `arxiv_search`, `semantic_scholar_search`, `think_tool`
- **Skills**: `/skills/`
- **职责**: 将实证观察转化为可证伪假设链 + 具体实验设计（观察→WHY→假设→消融实验→可选方法线索）；拒绝过于笼统的观察，要求具体到层/head/数值拐点
- **改动**: 无

### 4. method-crystallizer-agent

- **Tools**: `arxiv_search`, `semantic_scholar_search`, `parse_paper_pdf`, `think_tool`
- **Skills**: `/skills/`
- **职责**: 问题链→具体 METHOD 结晶；Prior Art 刺杀；Source Check Gate；Pre-mortem；杀 ≥30%
- **改动**: 无

### 5. critic-agent

- **Tools**: `arxiv_search`, `semantic_scholar_search`, `tavily_search`, `parse_paper_pdf`, `think_tool`
- **Skills**: `/skills/`
- **职责**: 严格 novelty/depth/contribution-type 审查；TriAttention 标准评分；PASS/FAIL 判决
- **改动**: 无

### 6. expert-panel-agent ← 合并 expert-a/b/c/d + aggregator

- **Tools**: `arxiv_search`, `semantic_scholar_search`, `parse_paper_pdf`, `think_tool`（取 4 个 expert 的并集）
- **Skills**: `/skills/`
- **职责**: 4 视角独立评审 + 聚合判决

#### role 参数设计

调用时传入 `role` 参数，切换不同评审视角：

| `role` | 原 Agent | 评审焦点 | 专属 tools |
|--------|----------|----------|-----------|
| `systems` | expert-a-agent | 工程可行性、pipeline 完整性、GPU/时间估算 | `think_tool` |
| `theory` | expert-b-agent | 逻辑健全性、metric 是否 grounded、反驳论证 | `think_tool` |
| `clarity` | expert-c-agent | 表述清晰度、术语定义、diagram 可读性 | `think_tool` |
| `prior-art` | expert-d-agent | 新颖性检查、Prior Art 搜索、NOVEL/INCREMENTAL/DUPLICATE 判定 | + `arxiv_search` `semantic_scholar_search` `parse_paper_pdf` |
| `aggregate` | expert-panel-agent | 机械应用判决规则，不重审 | `think_tool` |

**调用流程**（不变）：
1. 并行调用 `role=systems`, `role=theory`, `role=clarity`, `role=prior-art`
2. 收集 4 份独立评审
3. 调用 `role=aggregate` 传入 4 份评审，输出最终判决

**system_prompt 实现**：合并 5 个 agent 的 prompt 为 1 个，开头根据 `role` 参数选择对应段落。每个 role 的输出 JSON schema 保持不变。

### 7. supervisor-agent

- **Tools**: `list_runs`, `get_run_status`, `read_run_artifact`, `inject_research_note`, `get_run_log_tail`, `think_tool`
- **Skills**: `/skills/`
- **职责**: HITL 实时监控运行中 session；注入指导 note
- **改动**: 无

### 8. code-agent ← 合并 code + debug + data-analysis

- **Tools**: `think_tool`
- **Skills**: `/skills/`
- **职责**: 实验代码编写 + 运行时 debug + 数据分析

#### mode 参数设计

| `mode` | 原 Agent | 行为 | 输出要求 |
|--------|----------|------|----------|
| `implement` | code-agent | 写实验代码，记录命令/路径 | files changed, commands, output paths, next steps |
| `debug` | debug-agent | 复现故障、定位根因、最小补丁 | root cause, fix summary, repro steps, verification |
| `analyze` | data-analysis-agent | 计算指标、绘图、总结 insights | metrics, figures/tables paths, interpretation, next experiments |

**共同约束**：
- 输出写入 `/artifacts/`
- 不修改 `/skills/`
- 执行前检查 GPU/CUDA/VRAM
- 查阅 `/memory/experiment-memory.md`

### 9. writing-agent ← 合并 writing + explainer + translator

- **Tools**: `think_tool`
- **Skills**: `/skills/`
- **职责**: 报告撰写 + 机制讲解 + 翻译

#### mode 参数设计

| `mode` | 原 Agent | 行为 | 输出文件 |
|--------|----------|------|----------|
| `report` | writing-agent | 论文级 Markdown 实验报告（7 节结构） | experiment-report.md |
| `explain` | explainer-agent | TriAttention 五段论机制讲解（观察→假设→预测→算法→why-sound），Mermaid + ASCII 图 | summary-plain.md |
| `translate` | translator-agent | EN→ZH 学术翻译，保留术语/代码/数字/arXiv ID | *-zh.md |

**explain 模式核心规则**：
- 目标读者：懂 transformer/attention 但不在本子领域的 ML 研究者
- 禁止外行类比（图书馆/笔记本/考试等）
- 每个 METHOD 必须走完五段论 + 2 张图（数据流 Mermaid + 机制核心 ASCII）
- 保留所有数字，不近似

**translate 模式核心规则**：
- 专业术语保留英文，首次出现括号标注中文
- 代码块、公式、arXiv ID、表格数值不翻译
- 不修改内容，不评判质量

---

## Tool 清单（14 个，无变化）

| Tool | 源文件 | 使用 Agent |
|------|--------|-----------|
| `think_tool` | `tools/think.py` | 全部 9 个 |
| `arxiv_search` | `tools/arxiv_search.py` | research, questioner, crystallizer, critic, expert-panel |
| `semantic_scholar_search` | `tools/semantic_scholar.py` | research, questioner, crystallizer, critic, expert-panel |
| `semantic_scholar_citations` | `tools/semantic_scholar.py` | research |
| `semantic_scholar_author` | `tools/semantic_scholar.py` | research |
| `tavily_search` | `tools/search.py` | research, critic |
| `parse_paper_pdf` | `tools/paper_reader.py` | research, crystallizer, critic, expert-panel |
| `analyze_paper_figures` | `tools/paper_reader.py` | research |
| `extract_paper_figures` | `tools/paper_reader.py` | research |
| `compare_papers` | `tools/paper_reader.py` | research |
| `list_runs` | `tools/run_inspector.py` | supervisor |
| `get_run_status` | `tools/run_inspector.py` | supervisor |
| `read_run_artifact` | `tools/run_inspector.py` | supervisor |
| `inject_research_note` | `tools/run_inspector.py` | supervisor |
| `get_run_log_tail` | `tools/run_inspector.py` | supervisor |

## Skill 目录（3 个，无变化）

| Skill | 路径 | 用途 |
|-------|------|------|
| `deep-survey` | `skills/deep-survey/` | 6 阶段主 pipeline |
| `find-skills` | `skills/find-skills/` | 发现可用 skill |
| `skill-creator` | `skills/skill-creator/` | 创建新 skill |

---

## 实施步骤

### Phase 1: subagent.yaml 改造

1. **expert-panel-agent**：合并 expert-a/b/c/d + expert-panel 5 个定义为 1 个，system_prompt 按 `role` 分支
2. **code-agent**：合并 debug-agent + data-analysis-agent 的 prompt 进来，按 `mode` 分支
3. **writing-agent**：合并 explainer-agent + translator-agent 的 prompt 进来，按 `mode` 分支
4. 删除被合并的 8 个独立 agent 定义

### Phase 2: PhaseGateMiddleware 适配

- `middleware/phase_gate.py` 的 dispatch 逻辑需要识别 `role` / `mode` 参数
- expert panel 阶段：dispatch `expert-panel-agent` 5 次（4 role + 1 aggregate），而非 dispatch 5 个不同 agent
- code/debug/analyze 阶段：dispatch `code-agent` 带不同 `mode`
- writing/explain/translate 阶段：dispatch `writing-agent` 带不同 `mode`

### Phase 3: 验证

- 跑一次完整 deep-survey pipeline，确认 9 agent 产出与 17 agent 等价
- 检查 `runs/` 输出的 artifact 文件名和格式不变
- supervisor-agent 的 HITL 功能不受影响
