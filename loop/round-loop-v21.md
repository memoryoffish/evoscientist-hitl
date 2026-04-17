# Loop V21: Strengthen Expert Panel Re-Review Enforcement

**日期:** 2026-04-18
**触发:** V20 发现 5/5 历史 run 均违反 expert panel re-review 要求，需要加强提示

---

## 问题

V20 的合规检查证明：re-review 步骤在 100% 的历史 run 中被跳过。
SKILL.md 的 MANDATORY 文本不够显眼，agent 容易在繁忙的长 Phase 中忽略它。

---

## 实现

### 1. SKILL.md Phase 3.5 → 步骤5 添加视觉警告框

在 re-review 步骤周围加上 ASCII 边框，让 agent 无法忽略：

```
╔══════════════════════════════════════════════════════════════════════╗
║  RE-REVIEW IS MANDATORY — DO NOT PROCEED TO PHASE 4 WITHOUT IT     ║
║                                                                      ║
║  CHECKLIST before Phase 4:                                          ║
║  [ ] expert-panel-review.md written (initial review)               ║
║  [ ] expert-panel-review-revised.md written (re-review) ← REQUIRED ║
║  [ ] Only ideas with re-review PASS go to Phase 4                  ║
║                                                                      ║
║  Skipping = compliance violation (detectable via runs stats)        ║
╚══════════════════════════════════════════════════════════════════════╝
```

### 2. prompts.py Phase 3.5 描述添加 RE-REVIEW MANDATORY 提醒

在系统 prompt 的 Phase 3.5 描述末尾加了一行：
```
**RE-REVIEW MANDATORY:** For any REVISE verdict, rewrite + re-run all 4 experts → save to
expert-panel-review-revised.md BEFORE Phase 4. Skipping = compliance violation.
```

---

## 为什么是 ASCII 边框

Agent 在处理长 SKILL.md 时，容易跳过正常的 bullet point 描述。
明显的视觉异常（边框 + 全大写警告）更容易被注意到。
"Skipping = compliance violation (detectable via runs stats)" 让 agent 知道有外部工具会检查。

---

## 修改文件

- `EvoScientist/skills/deep-survey/SKILL.md` — Phase 3.5 步骤5 添加警告框
- `EvoScientist/prompts.py` — Phase 3.5 末尾添加 RE-REVIEW MANDATORY 提醒

---

## 下一步 (V22 候选)

- 验证新的 SKILL.md 是否让下次 run 真正执行 re-review（需要跑一次完整 run 才能验证）
- 改进 `runs critic` 命令：显示 kill rate 趋势 + 分数直方图
- 在 supervisor-note protocol 里加入：如果 agent 跳过 re-review，supervisor 可以注入提醒
- 或者：整体 V21 总结 — 到此为止，V1-V21 完整功能清单
