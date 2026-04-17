# Loop V20: Expert Panel Re-Review Compliance Checker

**日期:** 2026-04-18
**触发:** V19 完成后，发现 expert panel re-review 步骤（SKILL.md §3.5 强制）经常被跳过

---

## 问题

SKILL.md Phase 3.5 明确规定：
> **MANDATORY: Re-run the full 4-expert + aggregator flow on the revised idea (1 round only)**
> If re-review returns REVISE again → REJECT (no infinite loops)
> IMPORTANT: Do NOT skip the re-review step.

但实测显示：所有 5 个有 REVISE verdict 的历史 run，没有一个产出了 `expert-panel-review-revised.md`。
这意味着 REVISE 状态的 idea 未经 re-review 就直接进入 Phase 4，violation 率 100%。

---

## 实现

扩展 `evoscientist runs stats` 命令，增加合规检查：

### 单 run 详细模式（runs stats <run>）

在 expert 关注数统计表下方，增加 re-review 合规状态：

```
✓ Re-review file found: expert-panel-review-revised.md
```
或：
```
⚠ COMPLIANCE FAIL: 12 REVISE verdict(s) but no expert-panel-review-revised.md found.
  The mandatory re-review step (SKILL.md §3.5) was skipped.
```

### 跨 run 表（runs stats --all）

新增 "Re-Review" 列：
- `✓` — REVISE verdicts exist AND re-review file exists
- `✗` — REVISE verdicts exist but NO re-review file (compliance failure)
- `n/a` — 0 REVISE verdicts (no re-review needed)

```
                Expert Panel Statistics — All Runs                      
┃ Run            ┃ ... ┃ Re-Review ┃
│ kv-routing-v1  │ ... │     ✗     │  ← compliance fail
│ loop-p2-r3     │ ... │     ✗     │  ← 12 REVISE, no re-review
```

底部汇总：所有违规 run 的名称 + REVISE 数量。

---

## 验证

```bash
uv run python -m EvoScientist runs stats --all
# ⚠ 5 run(s) missing mandatory re-review (所有测试 run 都违规 — 真实结果)

uv run python -m EvoScientist runs stats loop-p2-r3
# ⚠ COMPLIANCE FAIL: 12 REVISE verdict(s) but no expert-panel-review-revised.md ✓
```

实测结果：5/5 历史 run 均违规（REVISE 存在 但无 re-review）。
这是真实的 pipeline 执行 gap，不是解析错误。

---

## 影响

发现了一个系统性执行 gap：expert panel re-review 步骤几乎从未执行。
所有通过 expert panel 的 idea 都是 "REVISE 但未 re-review" 就进入 Phase 4。

后续可以在 SKILL.md 里加强这个步骤的提醒，或者在 supervisor note 里要求下一次 run 必须执行 re-review。

---

## 下一轮方向 (V21)

- **强化 SKILL.md re-review 提示** — 在 Phase 3.5 第5步加警告框，让 agent 更难跳过
- **supervisor auto-inject** — 如果 `runs stats` 检测到 re-review 缺失，可以自动向 running run 注入 supervisor note 提醒补充 re-review
- 或者：回顾 V1-V20 全流程，写 V21 作为终止轮 + 总结报告
