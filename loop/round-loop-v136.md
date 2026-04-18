# Loop V136: runs check / runs promote 批量 crystallized-methods 支持 + 嵌套 expert-panel 目录

**日期:** 2026-04-18
**触发:** 承接 V135，继续修 long-video-efficiency 跑出来暴露的问题。`runs check` 报告 `crystallized-methods.md` 缺失（实际是 `batch1/batch2` 分开），`expert-panel-review.md` 缺失（实际在 `expert-panel/` 子目录）。`runs promote` 误把 `## Recommendations for Critic` 章节里的 `### Method 1 (ESK) - HIGH PRIORITY` 当成独立方法。

---

## 改动（`EvoScientist/cli/commands.py`）

### Fix 1: 新增 3 个统一 helper
```python
def _find_crystallized_methods(topic_dir) -> list[Path]:
    """单文件 crystallized-methods.md 优先；否则返回所有 batch* 文件"""

def _has_crystallized_methods(topic_dir) -> bool

def _read_crystallized_methods(topic_dir) -> str:
    """拼接所有 batch 的内容"""
```

### Fix 2: `runs check` 使用 helper
- `(topic_dir / "crystallized-methods.md").exists()` → `_has_crystallized_methods(topic_dir)`
- `expert-panel-review.md` 检测：扁平路径 OR `expert-panel/` 嵌套路径

### Fix 3: `runs promote` 跨 batch 方法枚举
- 按 topic 收集所有 crystallized-methods 文件（单或多）
- 方法编号在所有 batch 间全局递增
- Expert panel PASS icon 检测：同时读取扁平 + 嵌套两种布局

### Fix 4: 方法头正则严格化
- `_METHOD_HDR` 的 `[:\.]?` 改为 `[:\.]`（mandatory 冒号/句号）
- 新增 `_STOP_SECTIONS`：遇到 `## Killed Ideas`、`## Summary`、`## Recommendations`、`## Key Prior Art`、`## Notes`、`## Legend` 停止方法解析，避免 "Method 1 (ESK) - HIGH PRIORITY" 误匹配

---

## 验证

long-video-efficiency_2 run（含 batched methods + nested panel）测试：

```
Before (V135):
  runs check     → 4 items FAIL (crystallized-methods.md, expert-panel-review.md 等)
  runs promote   → 6 "methods" (2 真 + 4 误匹配 Recommendations 里的 Method/Priority)

After (V136):
  runs check     → 14/18 passed（真实缺失项只剩 landscape/deep-analysis/questions 未产出）
  runs promote   → 4 真方法：ESK, RPBA, SCAHS, DCKC
  runs promote 1 → 成功写入 methods-library.md
  runs promote 3 → 成功写入 methods-library.md
```

工具端完全适配 V115+ 的 batched crystallizer 和 nested expert-panel 目录结构。
