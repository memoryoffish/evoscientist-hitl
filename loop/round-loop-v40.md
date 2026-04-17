# Loop V40: `runs search` — 跨 Run artifacts 全文搜索

**日期:** 2026-04-18
**触发:** 32 个 run 含大量 artifacts，需要快速检索特定方法/概念

---

## 改动: 新命令 `evoscientist runs search`

### 功能

在 `runs/*/artifacts/` 目录下所有 `.md` 文件中进行全文搜索（正则支持）。
按 run → 文件 → 匹配行显示结果，支持上下文行和关键词高亮。

### 用法

```bash
evoscientist runs search "attention sink"               # 所有 run
evoscientist runs search "DQKV" loop-p2-r3              # 单 run
evoscientist runs search "quantiz" --file critic-*.md   # 只搜 critic 文件
evoscientist runs search "KV.*eviction" --case          # 大小写敏感正则
evoscientist runs search "outlier" --context 2 --max 100
```

### 特性

| 特性 | 实现 |
|------|------|
| 正则支持 | `re.compile(keyword, flags)` |
| 关键词高亮 | `pattern.sub(lambda m: [bold yellow]...[/bold yellow], ...)` |
| 上下文行 | `--context / -C`（默认 1 行） |
| 文件过滤 | `--file` glob（默认 `*.md`） |
| 单 run 模式 | 第二位置参数 `run` |
| 结果封顶 | `--max`（默认 50） |
| 每文件最多 5 个匹配展示 + "… N more" 提示 |

### 验证

```
$ runs search "DQKV" loop-p2-r3
loop-p2-r3
  efficient-attention.../critic-reviews/critic-1.md
  106 ### ✅ DQKV — Dual-Quantization KV Cache
  ...

52 match(es) found.
Results capped at 50.
```

---

## `runs --help` 更新

Analytics 部分新增：
```
search    Full-text search across run artifacts
```

---

## 下一轮方向 (V41)

候选：
- 终止 loop，等用户回来（已 40 轮）
- `runs export <run>` 将 run 元数据 + 核心 artifacts 导出为 JSON/CSV
- `runs search` 改进：并行读取提速、支持 `--type` 按 artifact 类型过滤
- CHANGELOG + RETROSPECTIVE 更新至 V40
