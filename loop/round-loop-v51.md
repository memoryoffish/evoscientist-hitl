# Loop V51: CHANGELOG + RETROSPECTIVE 更新至 V50

**日期:** 2026-04-18
**触发:** V50 添加 `runs leaderboard` 后，文档未同步

---

## 改动

### CHANGELOG.md 更新至 V50

补充 V50（`runs leaderboard`）和 V51（文档更新）两个版本条目。

### RETROSPECTIVE.md 更新至 V51

- 标题更新为 V1-V51
- Theme 4 Analytics 表中加入 `runs leaderboard` (V50) 行
- Theme 7 Documentation 中加入 V51 条目
- Useful Commands Reference 加入 `runs leaderboard` 示例

---

## `runs` 子命令完整列表（15 个）

```bash
evoscientist runs list                              # 列出 run
evoscientist runs delete <run>                      # 删除 run
evoscientist runs cleanup                           # 批量清理
evoscientist runs open <run>                        # Finder 打开
evoscientist runs report                            # RESULTS.md
evoscientist runs diff <a> <b>                      # 对比两 run
evoscientist runs check [<run>] [--all]             # 完整性检查
evoscientist runs stats [<run>] [--all]             # 专家面板统计
evoscientist runs critic <run>                      # Critic 分数演化
evoscientist runs timeline [<run>] [--all]          # 阶段耗时
evoscientist runs similar                           # TF-IDF 方法去重
evoscientist runs search <kw> [--type]              # 全文搜索
evoscientist runs export [<run>]                    # JSON 导出
evoscientist runs topics                            # 按研究方向分组
evoscientist runs leaderboard [--sort] [--top]      # 多维质量排行榜
```

---

## 下一轮方向 (V52)

loop 已到达相当完备的状态（15 个子命令），考虑：
- 终止 loop，等用户回来决定下一步方向
- 或者：实现一个 `runs compare-methods` 命令（跨 run 方法成功率对比）
