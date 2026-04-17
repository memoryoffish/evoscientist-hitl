# Loop V13: `evoscientist runs diff` — Compare Two Research Runs

**日期:** 2026-04-18
**触发:** V12 之后 — 用户需要快速了解两个 run 的差异

---

## 问题背景

多轮迭代研究（比如 kv-cache-v1 → v2 → v3）的一个常见需求是：
- 两个 run 有哪些新 artifact 被添加？哪些被删除？
- 研究摘要（summary）有什么变化？
- 运行状态和时间戳如何比较？

没有 diff 工具时，用户需要手动打开两个目录分别比较。

---

## 实现方案

### 新命令: `evoscientist runs diff <run_a> <run_b>`

```bash
evoscientist runs diff kv-cache-v1 kv-cache-v2
```

### 输出格式

**1. Run Metadata 表格**

```
┏━━━━━━━━━━━━━━━┳━━━━━━━━━━━━━┳━━━━━━━━━━━━━┓
┃ Field         ┃ kv-v1       ┃ kv-v2       ┃
┡━━━━━━━━━━━━━━━╇━━━━━━━━━━━━━╇━━━━━━━━━━━━━┩
│ run_status    │ completed   │ completed   │
│ started_at    │ ...         │ ...         │
│ ended_at      │ ...         │ ...         │
│ current_phase │ Phase 4.5   │ Phase 5     │
│ artifacts     │ 17          │ 22          │
│ size          │ 325KB       │ 480KB       │
```

**2. Artifact 差异**

```
Files added in kv-v2 (6):
  +  kv-routing-test/zh/summary-plain.zh.md
  +  kv-routing-test/iterations/iteration-3.md
  ...

Files removed from kv-v1 (1):
  -  kv-routing-test/test.txt
```

**3. Summary 文本 diff**（unified diff，最多 60 行）

```
--- kv-v1/summary
+++ kv-v2/summary
@@ -1,3 +1,3 @@
-# Old Title
+# New Title
```

### 实现细节

- 使用 Python `difflib.unified_diff` 生成 summary diff
- Green for additions, Red for removals, Dim for context
- Reads `.run-status.json` for metadata via `_read_run_status_json()`
- Summarizes files found via rglob on `artifacts/` directory

---

## 效果

```bash
$ evoscientist runs diff kv-routing-v1 explainer-kv_1
Diff: kv-routing-v1  →  explainer-kv_1

[Run Metadata table]
Files added in explainer-kv_1 (14): ...
Files removed from kv-routing-v1 (17): ...
Summary diff (first 60 lines): ...
```

---

## 下一轮方向 (V14)

考虑：
- `evoscientist runs open <name>` — 用 `open` / `xdg-open` 打开 run 目录
- 改进 expert panel 流程 — 让每个 expert agent 在 SKILL.md 中有更清晰的 verdict 表格
- 或者进行一次 end-to-end 测试验证整个 V8-V13 的生命周期正确性
