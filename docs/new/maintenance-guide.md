# EvoScientist v7 — 维护指南

> 改 prompt / 加 Phase / 调 agent / 跑后验证 / 加新 channel。

---

## 1. 三个核心配置文件

| 文件 | 作用 | 改完要做什么 |
|------|------|------------|
| [EvoScientist/skills/deep-survey/SKILL.md](../../EvoScientist/skills/deep-survey/SKILL.md) | pipeline phase 定义 + prompt 模板 | 重启 serve / 下次 run 生效 |
| [EvoScientist/subagent.yaml](../../EvoScientist/subagent.yaml) | 每个 agent 的 system_prompt + toolset | 重启 serve |
| [EvoScientist/config/settings.py](../../EvoScientist/config/settings.py) | channel / LLM / workspace 配置 schema | 改字段后重新 onboard 或改 .env |

⚠️ `EvoScientist/skills/` 在 `.gitignore` 里 — 改 SKILL.md 不会被 git 追踪。想让改动可提交：要么移到仓库追踪的位置，要么改 `.gitignore`。

---

## 2. 调 Phase 3 Critic Loop 严格度

在 `SKILL.md` 的 Phase 3 section：

| 参数 | 默认 | 放松 | 收紧 |
|------|-----|------|------|
| Max iterations | 5 | 7 | 3 |
| Kill rate per round | ≥ 30% | 20% | 40% |
| Method Count Cap | 8 | 12 | 5 |
| Early Kill Protocol | on | off | on |
| Combination Synergy Gate | on | off | on |

收紧后典型效果：存活 idea 更少但更硬。放松后产出更多但含水 idea。

---

## 3. 加一个新 Phase

以新增 Phase 2.75「Related Work Competitor Scan」为例：

### 3.1 在 SKILL.md 加 section

```markdown
## Phase 2.75: Competitor Scan (after gap map, before questioning)

Goal: 找到 1-2 个最像的 prior work，提取它们"没做什么"。

Steps:
1. 读 gap-map.md 的每个 ❌ cell
2. 用 research-agent 搜 3-5 篇最近的 prior work
3. 产出 competitors.md：每个 prior work 一段，what it did / what it missed

Output: competitors.md
```

### 3.2 更新 Architecture 图

改 `SKILL.md` 顶部的 ASCII 图，把新 Phase 插到正确位置。

### 3.3 加 archive checklist

Phase 6 的校验列表加 `competitors.md`。

### 3.4 可选：专用 agent

需要的话在 `subagent.yaml` 定义：

```yaml
competitor-scan-agent:
  description: "对每个 gap cell 找 top 3-5 prior work，分析它们 miss 了什么"
  tools: [arxiv_search, semantic_scholar_search, tavily_search, parse_paper_pdf, think_tool]
  system_prompt: |
    ...
```

不需要的话，让 research-agent 兼任（大多数新 phase 这样就够）。

---

## 4. 调 Phase 4.5 Explainer

改 `explainer-agent` 的 `system_prompt`（在 `subagent.yaml` line ~908）。

常见调整：
| 想要 | 改哪 |
|------|------|
| 更短的 summary-plain.md | 在 output 模板里把"不超过 3 行"改成"不超过 2 行" |
| 禁用 ASCII fallback | 去掉输出模板的 ASCII 备份段 |
| 强制画 sequence diagram | 在规则里加"每个 idea 第二张图必须是 Mermaid sequenceDiagram" |
| 加"给同行的一句话 pitch" | output 模板加 `### 一句话 pitch` |

⚠️ 不要给 explainer 加 web 搜索工具 — 会污染产出（加新内容）。

---

## 5. 常见问题

**Q: Kill rate 太低 (<40%)**
A: 检查 `subagent.yaml` 里 critic-agent 的 prompt 是否启用：
- "demand specifics"
- "check arxiv for prior art"
- "reject characterization"
如果都在，试着把 `Method Count Cap` 从 8 调到 5。

**Q: 0 个 METHOD idea 存活**
A: 查 `killed-ideas.md`：
- prior art 太密集 → 换主题方向
- idea 太浅 → 加强 Phase 2 deep-analysis 的要求（比如强制"反直觉发现 + 矛盾 ≥ 3 个"）

**Q: Expert panel 全 REVISE 二轮还 REVISE**
A: 结构性问题。看 REVISE 原因是否有共性（都在说"too incremental"或"no derivation"），然后针对性调 crystallizer prompt。

**Q: `summary-plain.md` 没产出**
A:
1. 检查 `explainer-agent` 在 `subagent.yaml` 里存在
2. 检查 `SKILL.md` 里 Phase 4.5 section 存在
3. prompt 里显式要求 `**必须跑 Phase 4.5 Explainer**`
4. 如果 agent 定义缺失，orchestrator 会跳过；手动写也行，但要符合模板

**Q: `summary-plain.md` 质量差（没类比 / 没图 / 添加了新内容）**
A: 三件事：
- 在 explainer-agent prompt 的「核心原则」加「禁止评判 idea 好坏」
- Phase 4.5 output validation 脚本要校验 Mermaid 存在
- 过一轮 critic review（但不要 critic-agent — 用 writing-agent 做 readability review）

**Q: uv 启动说包没装**
A:
```bash
uv sync             # 装齐所有依赖
uv pip install -e . # editable 安装本地包
```

**Q: 飞书 / Telegram 收不到消息**
A: 见 [backend-deployment.md](backend-deployment.md#11-故障排查)。

---

## 6. 跑后验证 Checklist

V24+ 引入了 `runs check`，V69 引入了 `runs grade`，推荐用 CLI 验证：

```bash
# 完整度检查（16 项 checklist）
evoscientist runs check <run-name>

# 质量评级（A+ 到 F）
evoscientist runs grade <run-name>

# Expert Panel + crystallizer kill rate
evoscientist runs stats <run-name>

# Phase 时间线（看哪个 Phase 最耗时）
evoscientist runs timeline <run-name>
```

手动验证（补充）：

```bash
# Phase 4.5 痕迹（summary-plain.md 必须含 Mermaid）
TOPIC_DIR=runs/<run-name>/artifacts/<topic>
grep -c "\`\`\`mermaid" "$TOPIC_DIR/summary-plain.md"  # 应该 ≥ ideas 数
```

**关键指标目标：**

| 指标 | 目标 | 命令 |
|------|------|------|
| Grade | B+ 或以上 | `runs grade <run>` |
| PASS 率 | ≥ 40% | `runs stats <run>` |
| Critic 均分 | ≥ 6.0 | `runs critic <run>` |
| Kill rate | ≥ 30% | `runs stats <run>` |
| Re-review 合规 | ✓（有 REVISE → 必须有 revised.md） | `runs check <run>` |

---

## 7. 加一个新 IM Channel

以加 "Matrix" 为例：

### 7.1 建目录 + 实现

```
EvoScientist/channels/matrix/
├── __init__.py       # register_channel("matrix", create_from_config)
├── channel.py        # MatrixChannel + MatrixConfig
└── probe.py          # 发消息 / 收消息 / 测连接
```

照抄 `EvoScientist/channels/telegram/` 或 `feishu/` 的结构。

### 7.2 在 `config/settings.py` 加字段

```python
# Matrix Settings
matrix_homeserver: str = "https://matrix.org"
matrix_user_id: str = ""
matrix_access_token: str = ""
matrix_allowed_senders: str = ""
```

### 7.3 在 `config/onboard.py` 加向导步骤

搜 `feishu_app_id` 参考 — 有两处（配置提问 + 最终摘要）。

### 7.4 测试

```bash
uv run python -m EvoScientist channel test matrix
```

---

## 8. 调 LLM provider

`.env`：
```bash
# 默认 Anthropic API
ANTHROPIC_API_KEY=sk-ant-...
ANTHROPIC_MODEL=claude-opus-4-7

# 或 OpenAI
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o

# 或 ccproxy (OAuth)
ANTHROPIC_AUTH_MODE=oauth
```

每个 agent 的模型也可以在 `subagent.yaml` 里单独指定（覆盖默认）：

```yaml
critic-agent:
  model: claude-opus-4-7   # 最严需要最强模型
  ...

translator-agent:
  model: claude-haiku-4-5  # 翻译用小模型省钱
  ...
```

---

## 9. 导航

- 主流程和 Phase 定义 → [EvoScientist/skills/deep-survey/SKILL.md](../../EvoScientist/skills/deep-survey/SKILL.md)
- 12 个 agent → [EvoScientist/subagent.yaml](../../EvoScientist/subagent.yaml)
- Channel 源码 → [EvoScientist/channels/](../../EvoScientist/channels/)
- 历史产出 → [../../artifacts/](../../artifacts/)
- 跨跑次 idea 汇总 → [../../artifacts/TOP_IDEAS.md](../../artifacts/TOP_IDEAS.md)
- Loop 记录（V1-V82 改进历史）→ [../../loop/RETROSPECTIVE.md](../../loop/RETROSPECTIVE.md)
- 完整 CHANGELOG → [../../CHANGELOG.md](../../CHANGELOG.md)
