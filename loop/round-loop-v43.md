# Loop V43: CHANGELOG + RETROSPECTIVE 更新至 V42

**日期:** 2026-04-18
**触发:** V42 添加 `--type` 后，文档未同步

---

## 改动

### CHANGELOG.md 更新至 V42

补充 V42、V43 两个版本条目。

### RETROSPECTIVE.md 更新至 V43

- 标题更新为 V1-V43
- Theme 4 表中加入 `runs search --type` (V42) 行
- Theme 7 中加入 V43 文档更新记录

---

## 当前 runs 子命令（完整列表）

```bash
evoscientist runs list                          # 列出所有 run
evoscientist runs delete <run>                  # 删除 run
evoscientist runs cleanup --older-than N        # 批量清理
evoscientist runs open <run>                    # 在 Finder 打开
evoscientist runs report                        # 汇总 → RESULTS.md
evoscientist runs diff <a> <b>                  # 对比两个 run
evoscientist runs check <run>                   # 流程完整性检查
evoscientist runs stats [<run>] [--all]         # 专家面板统计
evoscientist runs critic <run>                  # Critic 分数演化 + sparkline
evoscientist runs timeline [<run>] [--all]      # 阶段耗时分析
evoscientist runs similar [--threshold N]       # TF-IDF 跨 run 方法去重
evoscientist runs search <kw> [<run>] [--type]  # 全文搜索 artifacts
```

---

## 下一轮方向 (V44)

候选（loop 接近收尾，主要功能已完备）：
- 终止 loop，等用户回来（已 43 轮，12 个子命令）
- `runs export <run>` 将核心元数据导出为 JSON
- `evoscientist status --compact` 单行 dashboard
- 添加 `runs summary-table` 输出一张整合 stats+check+timeline 的综合表
