# Loop V27: `runs check --all` 紧凑格式重设计

**日期:** 2026-04-18
**触发:** V24 的矩阵输出在窄终端严重截断（列头显示为 `…`，数据对齐错误）

---

## 问题

原来的 18 列宽表格在标准终端宽度（80-120 列）下严重不可读：
- 16 个检查列 + Run + Pass = 18 列
- Rich 将列标题压缩为 `…`
- 列之间出现空白分隔符，数据行看起来有误

---

## 实现

将 `runs check --all` 从 **18 列矩阵** 改为 **3 列紧凑表**：

```
                    Pipeline Completeness — 26 runs
┏━━━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Run              ┃  Pass ┃ Missing mandatory items                   ┃
┡━━━━━━━━━━━━━━━━━━╇━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ kv-routing-v1    │ 15/16 │ expert-panel-review-revised.md            │
│ val-kvcache-v3   │ 14/16 │ summary-plain.md ⭐                       │
│ val-longvideo-r2 │ 13/16 │ critic-reviews/, summary-plain.md ⭐      │
│ loop-p2-r3       │ 13/16 │ expert-panel-review-revised.md, ...       │
│ loop-p2-r2b      │  3/16 │ questions.md, crystallized-methods.md,... │
```

### 列语义变化

| 旧 (18 列) | 新 (3 列) |
|-----------|----------|
| 每列一个检查项（✓/✗/·） | Run + Pass + Missing |
| 看"有什么" | 看"缺什么" |
| 终端宽度要求 >200 列 | 任意终端宽度 |

### 颜色逻辑（同 V24）

- 0 mandatory fails → `[green]` + "✓ all mandatory passed"
- 1-2 mandatory fails → `[yellow]` + 列出缺失文件
- 3+ mandatory fails → `[red]` + 列出缺失文件

---

## 验证

```
$ evoscientist runs check --all
                    Pipeline Completeness — 26 runs
┏━━━━━━━━━━━━━━━━━━┳━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
...
# 完整输出 26 行，3 列，任意终端宽度正常显示
```

旧 `--matrix` 行为已被淘汰（新格式更优）。

---

## 下一轮方向 (V28)

候选：
- 跨 run idea 去重（embedding 或关键词）
- Phase 时间线（`.run-status.json` per-phase 时间戳）
- Welcome screen：启动 EvoScientist 时自动 status
- 修复 `val-kvcache-v3` summary-plain.md 检测问题（14/16 vs 期望的 15/16）
