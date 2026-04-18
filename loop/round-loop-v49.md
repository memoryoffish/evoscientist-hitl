# Loop V49: CHANGELOG + RETROSPECTIVE 更新至 V48

**日期:** 2026-04-18
**触发:** V48 添加 `runs topics` 后，文档未同步

---

## 改动

### CHANGELOG.md 更新至 V48

补充 V48、V49 两个版本条目。

### RETROSPECTIVE.md 更新至 V49

- 标题更新为 V1-V49
- Theme 4 表中加入 `runs topics` (V48) 行
- Theme 7 中加入 V49 文档更新记录

---

## `runs` 子命令完整列表（14 个）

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
```

---

## 建议停止（V50 前评估）

49 轮后，runs CLI 已有 14 个子命令，覆盖所有主要分析需求。
主要剩余差距（需要新的 run 才能验证）已无法通过代码改进解决。
建议等用户回来后决定下一步方向。
