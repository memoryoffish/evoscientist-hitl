# Loop V61: `runs dashboard --watch` — 双模式 Dashboard

**日期:** 2026-04-18
**触发:** 用户要求 dashboard 像 openclaw 一样支持两种模式：一个可以 on-dashboard（live watch），一个可以 CLI（一次性输出）

---

## 改动

### `runs dashboard` 新增 `--watch` / `--interval` 标志

重构 `runs dashboard` 为双模式：

| 模式 | 命令 | 行为 |
|------|------|------|
| CLI（默认） | `evoscientist runs dashboard` | 一次性输出所有面板，返回 shell |
| Watch 模式 | `evoscientist runs dashboard --watch` | Rich Live 全屏自动刷新 |

### 实现细节

1. **`_build_dashboard_renderables(runs_root, top)`** — 提取为独立 helper
   - 返回 `(list[Panel], timestamp_str)` 元组
   - 包含：Top N 排行榜、Topic 分布、Method Survival、Next Run 建议
   - CLI 和 Watch 模式共用同一份渲染逻辑

2. **CLI 模式**（默认，`not watch`）
   - 调用 `_build_dashboard_renderables()`，依次 `console.print()` 每个 Panel
   - 与其他 `runs` 子命令行为一致，输出后返回 shell

3. **Watch 模式**（`--watch`）
   - `rich.live.Live(screen=True)` 全屏接管
   - 每 `--interval`（默认 30s）秒调用 `live.update(_render())`
   - `KeyboardInterrupt` (Ctrl+C) 干净退出

### 使用方式

```bash
evoscientist runs dashboard               # CLI 一次性输出
evoscientist runs dashboard --watch       # Live 全屏 30s 刷新
evoscientist runs dashboard --watch -i 10 # Live 全屏 10s 刷新
evoscientist runs dashboard --top 10      # 显示 Top 10
```

---

## 验证

CLI 模式输出示例：
```
EvoScientist Portfolio Dashboard  (26 runs)
┌─ Top 5 Runs ─┐  ┌─ Topics ─┐  ┌─ Method Survival ─┐  ┌─ Next Run ─┐
```

全部 4 个 Panel 正确渲染，数据与 `runs leaderboard` / `runs topics` / `runs method-patterns` / `runs suggest` 一致。
