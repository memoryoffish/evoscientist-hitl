# Loop V135: runs reflect bug fixes — killed-ideas 章节全解析 + expert panel 新格式 + 批量 crystallized-methods

**日期:** 2026-04-18
**触发:** 用户要求模拟用户真实跑一个 `long-video-efficiency` 研究 run。跑完后发现 3 个工具端 bug——`runs reflect` 漏读 `## Crystallizer Kills (Phase 3)` 和 `## Convergence Auto-Kill`；`_parse_expert_panel` 不认 `**Final Verdict: REVISE**` 内联格式；surviving methods 只读单文件 `crystallized-methods.md`，不支持 pipeline 实际产出的 `crystallized-methods-batch1.md` + `batch2.md`。

---

## 问题根源

V133 在产出端强制 crystallizer kill 写入 `## Crystallizer Kills (Phase 3)`，但读取端 `runs_reflect` 的 table 正则 `^\|\s*([^|–-][^|]{3,}?)\s*\|` 无法匹配 `| # | idea |` 格式（第一列是数字 `1`、`2`），导致整节被跳过。

pipeline 实际产出的 `expert-panel-review.md` 使用 `**Final Verdict: REVISE**` 格式，而 parser 只认 `### Panel Verdict:` / `### FINAL VERDICT:` / `**Overall:**` 三种，第 4 种新格式漏匹配。

Crystallizer 真实产出 `crystallized-methods-batch1.md` + `crystallized-methods-batch2.md`（分批写入），但 reflect 和 promote 都只读单文件 `crystallized-methods.md`，导致 0 个存活方法/无法晋升。

---

## 改动（`EvoScientist/cli/commands.py`）

### Fix 1: `runs_reflect` 的 killed-ideas 章节解析器
- 新增数字索引列识别：若首列是 `1`、`2`、`**1**`，使用第二列作为 idea name
- 新增非-kill 章节黑名单：`Summary Statistics`、`Key Prior Art References`、`Statistics`、`Legend`、`Notes`、`Glossary`
- 子标题过滤：`### Iteration 1 (all → REVISE, no kills)` 这类"no kills"说明文不计入
- bullet list fallback 兜底

### Fix 2: `_parse_expert_panel` 新增 Format 2.5
- 识别 `**Final Verdict: REVISE**` 内联加粗格式
- 新增 pass-like 白名单：`CONFIRMED_NOVEL`、`MOSTLY_CLEAR`、`NOVEL`（避免误报 concern）

### Fix 3: 批量 crystallized-methods 支持
- `runs_reflect` 读取 `crystallized-methods.md` 或 `crystallized-methods-batch*.md`（glob 并发）
- 存活方法 regex 扩展：支持 `### Method N: Name`、`### M1: Name`、`### Idea N: Name`
- expert panel 兼容扁平 `{td}/expert-panel-review*.md` 和嵌套 `{td}/expert-panel/*.md` 两种目录结构

---

## 验证

在 `long-video-efficiency_2` run 上测试：

```
Before (V134):
  Critic Kills (Phase 3 iterations) (2 killed)
  Prior Art Discovered ... (10 killed)
  Summary Statistics (10 killed)  ← FALSE POSITIVE
  Expert Panel: [missing — 0/0]

After (V135):
  Crystallizer Kills (Phase 3) (8 killed)  ← NEW
  Convergence Auto-Kill (1 killed)          ← NEW
  Prior Art Discovered ... (10 killed)
  Surviving methods (4): ESK, RPBA, SCAHS, DCKC
  Expert Panel: 0/3 PASS (0%), 3 REVISE, 0 REJECT
```

V133 的 kill logging 现在可以被 reflect 真正消费——learn loop 闭环。
