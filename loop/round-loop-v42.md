# Loop V42: `runs search --type` artifact 类型过滤

**日期:** 2026-04-18
**触发:** V40 `runs search` 无法按 artifact 类型过滤，结果噪音大

---

## 改动: `runs search` 新增 `--type / -t` 参数

### 10 种预定义类型

| 类型 | 覆盖文件 |
|------|---------|
| `critic` | `critic-reviews/critic-*.md` |
| `expert` | `expert-panel-review*.md` |
| `summary` | `summary*.md` |
| `methods` | `crystallized-methods*.md` |
| `landscape` | `landscape.md`, `deep-analysis.md` |
| `gap` | `gap-map.md` |
| `questions` | `questions.md` |
| `iterations` | `iterations/iteration-*.md` |
| `killed` | `killed-ideas.md` |
| `report` | `report.md` |

### 用法

```bash
evoscientist runs search "outlier" --type critic              # 只搜 critic 文件
evoscientist runs search "PASS" --type expert loop-p2-r3     # 单 run + expert 类型
evoscientist runs search "eviction" --type methods            # 只搜方法文件
```

### 错误处理

```
$ runs search "x" --type unknown
Unknown type 'unknown'. Known: critic, expert, gap, iterations, killed, landscape, methods, questions, report, summary
```

---

## 验证

```
$ runs search "eviction" --type critic --max 10
# 只返回 critic-reviews/*.md 中的匹配，无 landscape/methods 文件干扰 ✓

$ runs search "PASS" --type expert loop-p2-r3 --max 5
# 只返回 expert-panel-review.md 中的匹配 ✓
```

---

## 下一轮方向 (V43)

候选（loop 接近收尾）：
- 终止 loop，等用户回来（已 42 轮）
- `runs export <run>` 将 run 元数据导出为 JSON
- 更新 `runs --help` docstring 中 search 用法（加 `--type` 示例）
- CHANGELOG + RETROSPECTIVE 更新至 V42
