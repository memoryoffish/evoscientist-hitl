# Loop V32: CHANGELOG.md 更新到 V31

**日期:** 2026-04-18
**触发:** CHANGELOG.md 停留在 V22，V23-V31 改动未记录

---

## 改动

在 `CHANGELOG.md` 顶部添加 V23-V31 的 9 个版本记录：

| 版本 | 一行描述 |
|------|----------|
| V23 | `runs check <run>` — 16 点 pipeline 检查清单 |
| V24 | `runs check --all` — 跨 run 合规矩阵 |
| V25 | RETROSPECTIVE.md — V1-V24 全景总结 |
| V26 | `status` 命令内嵌 pipeline check 摘要 |
| V27 | `runs check --all` 紧凑 3 列格式 |
| V28 | phase_log 积累 + `runs timeline` 命令 |
| V29 | Timeline mtime 推断 + status Phase 已耗时 |
| V30 | RETROSPECTIVE.md 更新 |
| V31 | `runs timeline --all` 跨 run 平均耗时 |

---

## 下一轮方向 (V33)

候选：
- 终止 loop，等用户回来
- 关键词相似度：从 summary.md 提取关键词，跨 run 比较重复 idea
- `runs stats` 里加入平均 critic 轮数统计
- 在 `runs timeline --all` 里标记 bottleneck phase（最慢的 Phase 红色）
