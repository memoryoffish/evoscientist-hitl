# Loop V83: `runs leaderboard` 新增 Grade 列 + `_score_to_grade` 模块级提取

**日期:** 2026-04-18
**触发:** leaderboard 显示复合分数但没有字母等级，用户需要同时跑 `runs grade --all` 才能看到等级

---

## 改动

### `runs leaderboard` 新增 Grade 列

表格第 3 列（Score 之前）新增字母等级：

```
Runs Leaderboard  (sorted by score, top 6)

 # │ Run              │ Grade │ Score │ Critic │ PASS │ ...
─────────────────────────────────────────────────────
 1 │ kv-routing-v1    │  B-   │  12.6 │   6.0  │   3  │ ...
 2 │ val-kvcache-v3   │  B-   │  10.3 │   5.2  │   2  │ ...
 3 │ loop-test-r2_3   │  C-   │   8.7 │   4.2  │   2  │ ...
```

颜色：A/A+/A- = green，B+/B/B- = cyan，C+/C/C- = yellow，D/F = red。
无 expert panel 数据的 run 显示 `—`。

### `_score_to_grade` 提取为模块级函数

原来是 `runs_grade` 内部的嵌套函数，现在提取为模块级 `_score_to_grade(score: float) -> str`。
- `runs_grade` 中的重复定义已删除（使用模块级版本）
- `runs_leaderboard` 现在也可以直接调用

### Grade 计算（leaderboard 内）

在 leaderboard loop 中内联计算等级分：
```
grade_composite = pass_pct × 0.40 + critic_avg × 10 × 0.30 + artifact_score × 0.20
```
（无 re-review 合规项，因为 leaderboard 不读 runs_grade 的详细逻辑）

这与 `runs grade` 的等级基本一致（差异在 re-review 10%），足以给出直觉性等级判断。
