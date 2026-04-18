# Loop V87: `runs export` 新增 Grade + Crystallizer Kill Rate

**日期:** 2026-04-18
**触发:** export JSON 是外部工具的数据来源，但缺少最重要的质量指标

---

## 改动

### `runs export` JSON 新增字段

```json
{
  "name": "kv-routing-v1",
  "status": "completed",
  "expert_panel": { "pass": 3, "revise": 2, "reject": 1, "total": 6 },
  "critic_avg_score": 6.02,
  "crystallizer": {
    "survived": 6,
    "killed": 4,
    "total": 10,
    "kill_rate_pct": 40.0,
    "target_met": true
  },
  "grade": {
    "letter": "B-",
    "composite_score": 57.8,
    "pass_rate_pct": 50.0,
    "critic_avg": 6.02,
    "artifact_completeness_pct": 100.0
  },
  "log_bytes": 245678
}
```

### 新字段详情

**crystallizer**:
- `survived`: ✅/🔄 方法数（存活）
- `killed`: ❌ 方法数（被 kill）
- `total`: 总方法数
- `kill_rate_pct`: kill rate 百分比
- `target_met`: 是否达到 ≥30% 目标

**grade**:
- `letter`: 字母等级（A+ 到 F）
- `composite_score`: 加权综合分（0-100）
- `pass_rate_pct`: Expert Panel PASS 率
- `critic_avg`: Critic 平均分（原始 0-10 尺度）
- `artifact_completeness_pct`: 9 项必需 artifact 存在率

### 背景

`runs export` 是 V44 引入的 JSON 导出命令，供外部工具（脚本、数据库、分析）使用。
V69 的 grade 和 V81 的 kill rate 是重要的质量信号，应当包含在 export 输出中，
这样外部工具不需要重新计算这些指标。
