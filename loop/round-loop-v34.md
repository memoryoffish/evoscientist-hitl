# Loop V34: `_parse_expert_panel` Format 3 — `### FINAL VERDICT:` 支持

**日期:** 2026-04-18
**触发:** `val-kvcache-v3` runs stats 返回 "Could not parse any verdicts"

---

## 问题

`val-kvcache-v3` 的 expert-panel-review.md 使用了不同的格式：
- 每个方法用 `### FINAL VERDICT: REVISE` / `### FINAL VERDICT: PASS`（不是 `Panel Verdict:`）
- 每位专家用 `### Expert A (Systems/Feasibility): NEEDS_WORK`（非标准 verdict 词汇）
- 专家 verdict 词汇：NEEDS_WORK, SHAKY, MOSTLY_CLEAR, INCREMENTAL（而非 PASS/REVISE/REJECT）

---

## 实现

在 `_parse_expert_panel` 中加入 **Format 3**（在 Format 2 之前）：

```python
# Format 3: "### FINAL VERDICT: REVISE"
final_verdicts = re.findall(r"###\s+FINAL VERDICT:\s*(PASS|REVISE|REJECT)", text)
if final_verdicts:
    # count verdicts
    # expert concerns: non-standard vocab → map to concern
    _pass_like = {"PASS", "CLEAR", "CRYSTAL_CLEAR", "SOUND", "APPROVED", "OK", ...}
    for label, key in [("A", "a"), ("B", "b"), ("C", "c"), ("D", "d")]:
        hits = re.findall(rf"###\s+Expert {label}[^:]*:\s+(\w+)", text)
        concern[key] = sum(1 for h in hits if h.upper() not in _pass_like)
```

非标准 PASS-equivalent 词汇：CLEAR, CRYSTAL_CLEAR, SOUND, APPROVED, OK, PASS_CONDITIONAL

---

## 验证

```
$ evoscientist runs stats val-kvcache-v3
Expert Panel Stats: val-kvcache-v3

         Verdicts
 PASS    │  1 │  33%
 REVISE  │  2 │  66%
 REJECT  │  0 │   0%
 TOTAL   │  3

Expert Concerns (non-PASS verdicts)
 A — Systems   │  2 │  66%
 B — Theory    │  2 │  66%
 C — Clarity   │  2 │  66%
 D — Prior Art │  3 │ 100%

✓ Re-review file found: expert-panel-review-revised.md
  Critic rounds: 4  (critic-1.md, critic-2.md, critic-3.md, critic-4.md)
```

3 methods: 2 REVISE + 1 PASS，re-review 存在（正确！val-kvcache-v3 是唯一合规的 run）

---

## 下一轮方向 (V35)

候选：
- 终止 loop，等用户回来（已经 34 轮了）
- `runs stats --all` 中，val-kvcache-v3 现在可以出现了，需要重新验证输出
- ASCII sparkline for critic score trend in `runs critic <run>`
- CHANGELOG 更新到 V34
