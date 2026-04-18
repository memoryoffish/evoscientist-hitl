<h1 align="center">🧬 EvoScientist — Deep-Survey Pipeline (v7)</h1>

<p align="center">
<b>6-phase iterative research framework · 12 specialized agents · ruthless critic loop · plain-language output</b>
</p>

---

## What This Framework Does

Takes a one-line research topic → produces 3-5 novel METHOD ideas with experiment designs,
grounded in 25-50 recent papers, vetted by a 4-expert panel, and **explained in plain language**
so a non-specialist can understand what you built and why.

```
Phase 1   → Phase 1.5   → Phase 2    → Phase 2.25  → Phase 2.5   → Phase 3
广搜        趋势扫描      精读          覆盖矩阵       提问            挑剔循环
30-50       Trend Scout   15-20 deep    Gap Map       Questioner     Critic ×2-5
papers      (90d hot)     analysis      ❌=机会       WHY + sketches  kill ≥30%

Phase 3.5        → Phase 4      → Phase 4.5 ⭐       → Phase 5      → Phase 6
Expert Panel        Synthesis       Explainer             Translate       Archive
4 reviewers         summary.md      summary-plain.md      EN→ZH           → artifacts/
A=systems           report.md       + Mermaid             zh/*.md         project root
B=theory            killed.md       + ASCII fallback
C=clarity                           + 日常类比
D=prior art                         (NEW in v7)
```

---

## What's New in v7

| 变化 | 说明 |
|------|------|
| **Phase 4.5 Explainer (NEW)** | 每个 idea 产出"说人话"版：日常类比 + Mermaid 图 + ASCII fallback。读者：懂 ML 但不懂本领域细节。 |
| **summary-plain.md 强制产出** | Phase 6 archive checklist 要求 `summary-plain.md` + `zh/summary-plain.md` 同时存在 |
| **Post-pipeline only** | Explainer 只在 Phase 4 完成后跑，绝不参与 idea 生成或评审（避免影响产出质量） |
| **12 → 12 agent roster** | 新增 `explainer-agent`（tool: think_tool only，无 web 搜索，防止加内容） |

---

## Docs

| 文档 | 说明 |
|------|------|
| [Usage Guide](usage-guide.md) | 从零跑完整 pipeline — prompt、启动、读结果 |
| [Architecture](architecture.md) | 12 个 agent 的职责分工、输入输出契约、文件产出矩阵 |
| [Backend Deployment](backend-deployment.md) | 后台 serve 模式 + 飞书/Telegram/Slack/钉钉等 IM 接入 |
| [Maintenance Guide](maintenance-guide.md) | 调参、加 Phase、常见问题、跑后验证 |

历史文档见 [../origin/](../origin/)（v6，不含 Phase 4.5）。

---

## Quick Start

```bash
# 环境：uv + Python 3.11+
uv run python -m EvoScientist -m run -n my-topic --auto-approve --ui cli \
  -p "$(cat prompts/kvcache.txt)"
```

结果落盘：
- `runs/<name>/artifacts/<topic>/` — 原始产出
- `artifacts/<topic>/` — Phase 6 归档副本（推荐看这里）

**先看什么：**
1. `summary-plain.md` — 说人话版（新）
2. `summary.md` — 技术版
3. `killed-ideas.md` — 学 prior art

---

## Project Status

- v7：14 轮 improvement loop 完成，峰值 B+ 产出，Lite Mode 天花板已达
- 下一步：`summary-plain.md` 质量判定（本轮 KV-cache 验证中）
- 目标会议：AAAI / ACL / NeurIPS (B+ 及以上)
