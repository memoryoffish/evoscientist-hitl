# Loop V41: CHANGELOG + RETROSPECTIVE 更新至 V40

**日期:** 2026-04-18
**触发:** V40 添加 `runs search`，文档未同步

---

## 改动

### CHANGELOG.md 更新至 V40

补充 V40、V41 两个版本条目。

### RETROSPECTIVE.md 更新至 V41

- 标题更新为 V1-V41
- Theme 4 表中加入 `runs search` (V40)
- Theme 7 中加入 V41 文档更新记录
- Remaining Gaps 更新：cross-run deduplication 现在可通过 `runs search` 关键词补充

---

## 循环状态（41 轮）

### 已实现的 runs 子命令（11 个）

| 命令 | 版本 | 功能 |
|------|------|------|
| `list` | V7 | 列出所有 run（状态/阶段/大小/年龄） |
| `delete` | V7 | 删除单个 run |
| `cleanup` | V7 | 批量清理旧 run |
| `open` | V19 | 在 Finder 打开 run 目录 |
| `report` | V11 | 汇总生成 RESULTS.md |
| `diff` | V13 | 对比两个 run |
| `check` | V23-V24 | 流程完整性检查 |
| `stats` | V17 | 专家面板统计 |
| `critic` | V18 | Critic 分数演化 |
| `timeline` | V28-V31 | 各阶段耗时分析 |
| `similar` | V38 | TF-IDF 跨 run 方法去重 |
| `search` | V40 | 全文搜索 artifacts |

---

## 下一轮方向 (V42)

候选（剩余价值较低，loop 接近收尾）：
- 终止 loop，等用户回来（已 41 轮，主要 gap 已覆盖）
- `runs export <run>` 将核心 artifacts 导出为 JSON
- `runs stats` 添加 avg PASS rate per phase（按 Method 类型统计）
- 小修：`runs search` 支持 `--type` 按 artifact 类型（critic/expert/summary）过滤
