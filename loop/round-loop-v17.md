# Loop V17: `evoscientist runs stats` — Expert Panel Statistics

**日期:** 2026-04-18
**触发:** V16 完成后，专家评审结果缺乏跨 run 可见性

---

## 问题

Expert panel review 存储在各 run 的 `expert-panel-review.md` 里，但没有跨 run 汇总视图。
无法快速判断：
- 哪些 run 的 REJECT 率高？
- Expert B（Theory）vs Expert D（Prior Art）分别在哪些 run 卡得最严？
- 整体 pipeline 的 Expert 审查质量在改善吗？

---

## 实现

新增 `evoscientist runs stats` 命令（`EvoScientist/cli/commands.py`）。

### 功能

```bash
evoscientist runs stats              # 所有 run 的跨表
evoscientist runs stats <run-name>   # 单 run 详细分解
evoscientist runs stats --all        # 包含非 completed 的 run
```

### 格式解析器（两种格式兼容）

Format 1（新版，逐方法 header）:
```
### Panel Verdict: ✅ PASS / ⚠️ REVISE / ❌ REJECT
### Expert A (Systems): ✅ PASS / ⚠️ REVISE
```

Format 2（旧版，Summary Table）:
```
| Method | A (Systems) | B (Theory) | C (Clarity) | D (Prior Art) | Overall |
| RFA    | PASS        | PASS       | PASS        | **CONCERN**   | REVISE  |
```

**解析坑：** 原始 regex `[\w\s()-]*` 跨行匹配导致后几行错位（Method 列吃掉了整个前续行）。
修复：改用 `line.split("|")` 逐行解析，`concern_keywords` 正向匹配（CONCERN/CONFUSING/DUPLICATE/REVISE/REJECT）。

### 输出（跨 run 表）

```
              Expert Panel Statistics — All Runs               
┏━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━┳━━━━━━━━┳━━━━━━━━┳━━━━━┳━━━━━┓
┃ Run            ┃ Total ┃ PASS ┃ REVISE ┃ REJECT ┃  B% ┃  D% ┃
┡━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━╇━━━━━━━━╇━━━━━━━━╇━━━━━╇━━━━━┩
│ kv-routing-v1  │     4 │    2 │      2 │      0 │ 50% │  0% │
│ loop-p2-r3     │    13 │    0 │     12 │      1 │ 84% │ 38% │
└────────────────┴───────┴──────┴────────┴────────┴─────┴─────┘
B% = Expert B (Theory) concern rate  |  D% = Expert D (Prior Art) concern rate
```

### 输出（单 run 详细）

```
Expert Panel Stats: loop-p2-r3

         Verdicts
┏━━━━━━━━━┳━━━━━━━┳━━━━━━┓
│ PASS    │     0 │   0% │
│ REVISE  │    12 │  92% │
│ REJECT  │     1 │   7% │
│ TOTAL   │    13 │      │

Expert Concerns (non-PASS verdicts)
│ A — Systems   │  3 │  23% │
│ B — Theory    │ 11 │  84% │
│ C — Clarity   │  2 │  15% │
│ D — Prior Art │  5 │  38% │
```

---

## 设计决策

- **B% 和 D% 重点展示**：Expert B（Theory/grounding）和 D（Prior Art/novelty）是最频繁的杀手，在跨 run 表里单独列出
- **--all flag**：默认只显示 completed/running，`--all` 才包含 crashed/failed
- **正向匹配**：concern 判断用 `CONCERN|CONFUSING|DUPLICATE|REVISE|REJECT` 关键词匹配，而非排除 PASS

---

## 验证

```bash
uv run python -m EvoScientist runs stats --all
# loop-p2-r3: A=3(FALA,CRA,MAR), B=11, C=2(FALA,DQKV), D=5(SAB+RFA+TSLA+LGAF+MRAC) ✓

uv run python -m EvoScientist runs stats loop-p2-r3
# Verdicts: PASS=0, REVISE=12, REJECT=1 ✓（SAB was killed by Expert D DUPLICATE）
```

---

## 下一轮方向 (V18)

候选：
- `evoscientist runs open <name>` — 在系统文件管理器打开 run 目录（`open` on macOS）
- 专家评审后自动生成 revision 检查清单（parse Expert B/D concerns → actionable TODO list）
- Phase timeline 可视化（从 `.run-status.json` 的 phase_updated_at 重建各 Phase 耗时）
