# Loop V44: `runs export` — Run 元数据 JSON 导出

**日期:** 2026-04-18
**触发:** 32 个 run 缺少机器可读的汇总格式，需要支持程序化分析

---

## 改动: 新命令 `evoscientist runs export`

### 功能

将 run 元数据和分析结果导出为 JSON，支持：
- 单 run 或全部 run
- 标准输出或文件输出（`--output`）
- 美化（默认）或压缩（`--compact`）

### 输出字段

| 字段 | 来源 |
|------|------|
| `name` | 目录名 |
| `status`, `current_phase`, `started_at`, `ended_at` | `.run-status.json` |
| `phase_count` | `phase_log` 数组长度 |
| `artifact_count` | `artifacts/` 下 `*.md` 数量 |
| `artifact_files` | 所有 artifacts 相对路径列表 |
| `expert_panel` | `{pass, revise, reject, total}` |
| `critic_rounds` | critic-*.md 文件数 |
| `critic_avg_score` | 各 critic 文件平均分 |
| `log_bytes` | `log.txt` 文件大小 |

### 用法

```bash
evoscientist runs export                          # 全部 run → stdout
evoscientist runs export loop-p2-r3               # 单 run
evoscientist runs export --output runs.json       # 写入文件
evoscientist runs export loop-p2-r3 --compact     # 压缩 JSON
```

### 验证

```
$ runs export loop-p2-r3 --compact
{"name": "loop-p2-r3", "artifact_count": 18, "expert_panel": {"pass": 0, "revise": 12, "reject": 1, "total": 13}, "critic_rounds": 3, "critic_avg_score": 6.87}

$ runs export --output runs.json
Exported 30 run(s) → /tmp/runs.json
```

---

## 下一轮方向 (V45)

候选（loop 已完成 44 轮，功能已相当完备）：
- 终止 loop，等用户回来
- CHANGELOG + RETROSPECTIVE 更新至 V44
- `runs export` 新增 `--no-files` 选项（跳过 artifact_files 列表，减小输出）
