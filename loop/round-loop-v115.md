# Loop V115: runs compare — side-by-side metrics comparison of two runs

**日期:** 2026-04-18
**触发:** `runs diff` 做文本 diff，`runs trend` 做时序趋势，但没有 1-vs-1 的结构化指标比较。研究者需要对比两次运行的漏斗效率（"kv-cache-v1 和 kv-routing-v1 哪个 Prior Art kill rate 更高？"），需要新的命令。

---

## 改动

### `EvoScientist/cli/commands.py` — 新增 `runs compare` 命令

```bash
evoscientist runs compare kv-cache-v1 kv-routing-v1
```

输出格式：

```
               Run Comparison: kv-cache-v1  vs  kv-routing-v1               
┏━━━━━━━━━━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┳━━━━━━━━━━━━━━┓
┃ Metric                 ┃ kv-cache-v1  ┃ kv-routing-v1┃
┡━━━━━━━━━━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━╇━━━━━━━━━━━━━━┩
│ Grade                  │ B+           │ A-           │
│ PASS%                  │ 33%          │ 55%          │
│ Critic avg             │ 6.8          │ 7.8          │
│ Sketches               │ 14           │ 12           │
│ Prior Art drops        │ 4            │ 0            │
│ Pre-triage cuts        │ 2            │ 6            │
│ Crystallizer kills     │ 3            │ 2            │
│ Critic kills           │ 3            │ 2            │
│ Phase 3 survivors      │ 5            │ 2            │
│ Expert Panel total     │ 5            │ 2            │
│ Final PASS             │ 2            │ 1            │
│ Kill%                  │ 43%          │ 83%          │
│ Survival%              │ 36%          │ 17%          │
└────────────────────────┴──────────────┴──────────────┘
```

**实现细节：**
- 共享 helper: `_collect_funnel`, `_parse_expert_panel`, `_parse_critic_review`, `_score_to_grade`
- Grade 颜色复用 `_GRADE_COLORS`
- 绿色高亮: PASS%≥40%, Critic≥7.0, Kill%≥30%, Surv≥3, Final PASS≥1
- 插入位置: `runs brief` 之前

---

## 效果

用例：
1. **A/B 比较**：同一 topic 两次运行，对比 prompt 改动效果
2. **Topic 比较**：不同研究方向的漏斗效率对比
3. **配置验证**：新 GATE/check 规则生效前后对比

补全命令矩阵：`runs diff`（文本 diff）+ `runs compare`（指标比较）+ `runs trend`（时序曲线）+ `runs funnel --all`（portfolio 聚合）
