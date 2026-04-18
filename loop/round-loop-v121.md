# Loop V121: questioner portfolio saturation constraint

**日期:** 2026-04-18
**触发:** Phase 2.5 questioner 有 Paradigm diversity requirement（至少 3 个不同 paradigm），但不知道哪些 paradigm 在整个 portfolio 中已经饱和。结果：一个 run 里有 15 个 sketches 但 10 个都是 quantization variants，因为 questioner 看不到 portfolio 已有 12 个 quantization methods。

---

## 改动

### `EvoScientist/skills/deep-survey/SKILL.md` — Phase 2.5 Step 3

在 "Paradigm diversity requirement" 之后增加：

```markdown
- **Portfolio saturation constraint:** Read supervisor-note.md section
  "Method Categories Already Tried" before generating sketches. For any
  paradigm with ≥5 prior portfolio methods, cap NEW sketches in that
  paradigm at 2 maximum. Redirect the remaining sketch budget to
  paradigms listed under "Underexplored Method Categories". This prevents
  re-saturating already-crowded paradigm buckets across runs.
```

### `EvoScientist/prompts.py` — Phase 2.5 questioner

在 Prior Art Vicinity check 段落之后增加：

```
**⚠️ Portfolio saturation constraint:** Before generating sketches, read supervisor-note.md
section "Method Categories Already Tried". For any paradigm with ≥5 prior portfolio
methods: cap new sketches in that paradigm at 2 max. Redirect the remaining budget to
paradigms listed under "Underexplored Method Categories" in supervisor-note.md.
```

---

## 意义

closes the **portfolio-aware ideation loop**：

```
runs prep-note → supervisor-note.md (has "Method Categories Already Tried")
  → questioner reads supervisor-note at Phase start (existing Supervisor Note Protocol)
    → portfolio saturation constraint: cap ≥5-method paradigms at 2 sketches max ← V121
      → sketch budget redirected to underexplored paradigms
        → higher novelty sketch pool entering Phase 3
```

V119 注入了 ideation-memory.md lessons 到 supervisor-note。  
V121 让 questioner 实际使用 supervisor-note 的 portfolio 信息来约束 paradigm 分配。
