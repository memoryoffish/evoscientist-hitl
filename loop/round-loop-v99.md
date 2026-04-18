# Loop V99: killed-ideas.md mandatory + runs funnel --all cross-run mode

**日期:** 2026-04-18
**触发:** V93 让 killed-ideas.md 成为完整的 kill audit trail，但 runs check 中还是 optional；runs funnel 只支持单个 run，缺少跨 run 的漏斗对比视图。

---

## 改动

### `EvoScientist/cli/commands.py`

**改动 1: `killed-ideas.md` 升为 mandatory in `runs check`**

```python
# Before
("killed-ideas.md",  False,  (topic_dir / "killed-ideas.md").exists()),

# After  
("killed-ideas.md",  True,   (topic_dir / "killed-ideas.md").exists()),
```

`runs check` 现在将缺失的 killed-ideas.md 视为 compliance violation，与 SKILL.md 中"Do NOT skip this step"的要求一致。

**改动 2: `runs funnel --all` 跨 run 聚合视图**

新增 `--all` flag，展示所有 runs 的漏斗对比表：

```
                     Idea Lifecycle Funnel — All Runs                        
┏━━━━━━━━━━━━━━━━━━━━━━┳━━━━━┳━━━━━┳━━━━━┳━━━━━┳━━━━━━┳━━━━━┳━━━━━━┓
┃ Run                  ┃ Sk… ┃ PA  ┃ P3  ┃ Cryst K ┃ Surv ┃ PASS ┃ Rate ┃
┡━━━━━━━━━━━━━━━━━━━━━━╇━━━━━╇━━━━━╇━━━━━╇━━━━━━━━━╇━━━━━━╇━━━━━━┩
│ kv-routing-v1        │  30 │   — │  11 │       3 │    5 │    2 │  17% │
│ ...                  │ ... │     │     │         │      │      │      │
├──────────────────────┼─────┼─────┼─────┼─────────┼──────┼──────┤
│ TOTAL                │  51 │   0 │  50 │      22 │   14 │    3 │  27% │
```

数据来源与单 run 模式相同（_collect_funnel 提取为共享 helper）。
对于没有 questions.md 的旧 run，sketches 列显示 "—" 但仍显示 Phase 3 数据。

### 实测（26 个 runs 中 5 个有 artifacts）

```bash
evoscientist runs funnel --all
# Portfolio: 51 sketches → 27% survival rate; 14 Phase 3 survivors; 3 Final PASS
```

关键发现：
- Crystallizer kill rate: 22/50 = 44% (超过 ≥30% 目标 ✅)
- Critic kill rate: 14/50 = 28%
- Total Phase 3 kill rate: 36/50 = 72%
- Final PASS rate: 3/14 Phase 3 survivors = 21%

---

## 说明

- `runs funnel --all` 中只包含有 artifacts 目录的 run（26 个中 5 个）
- 没有 questions.md 的 run（早期 runs）sketches=0 但仍统计 killed-ideas.md 数据
- 总计行 (TOTAL) 便于一眼看清 portfolio-level 的漏斗效率
