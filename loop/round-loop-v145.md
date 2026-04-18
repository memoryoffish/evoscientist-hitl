# Loop V145: 文档更新——V115-V144 HITL 能力完整使用说明

**日期:** 2026-04-18
**触发:** 用户说："ok，更新文档说明怎么使用吧"

V115-V144 一共 10 轮 HITL 迭代，但 `docs/new/usage-guide.md §10 实时监控` 还停留在 V13 时代（只讲 `runs list` / `supervise --watch` / `supervise --inject`）。README Features 段也没提 supervisor 能力。

---

## 改动

### `docs/new/usage-guide.md` §10 完全重写

原先 8 个小节（10.1-10.8）扩展为 11 个小节，按"三条监控路径"重组：

- **10.0 引言** — 三条路径对比表：runs watch（文件 IO，毫秒）vs runs list/check（即时）vs supervisor-agent 对话（LLM 调用）
- **10.1 `runs list`** — 新增 stuck/crashed 语义说明、V142 urgency 图标表（🚨/⚠/📋）
- **10.2 `runs watch`** — V140 live dashboard 详解 + 完整输出示例
- **10.3 `runs check`** — V135/V136 的 batched crystallized-methods + 嵌套 expert-panel 兼容说明
- **10.4 两条 guidance 注入方式** — CLI（Python 直调）vs supervisor-agent 对话
- **10.5 Urgency 分级** — normal/high/critical 三档 + 双层 delivery（V139 report_phase pickup + V143 middleware）+ 实战样板（3 个 terminal 配合）
- **10.6 `runs reflect`** — V135 新支持的 killed-ideas sections 列表
- **10.7 `runs promote`** — V136 batched 支持
- **10.8-10.11** — report / diff / cleanup / log（原有）

### §11 Run 目录结构升级

- 新增 `crystallized-methods-batch1/2.md` 布局 + `expert-panel/` 子目录
- `.run-status.json` 字段表补齐：`last_heartbeat`、`phase_log`、`supervisor_note_seen_at`
- 新增 **supervisor-note.md 格式示例**（三种 urgency 的 timestamped section）
- 新增 **stuck 检测算法说明**（复合 mtime + `EVOSCIENTIST_STUCK_THRESHOLD`）

### `README.md`

- **Features 段** 新增一行：
  > **🎛️ HITL Supervisor** — Watch running research in real time, detect stuck/crashed sessions, inject guidance mid-run with 3 urgency levels (normal / high / critical → seconds to override).
- **Quick Start** 段新增可折叠 `<details>` 块 "HITL Supervisor — monitor & intervene in running research"，3 个 terminal 的实战样板 + 延迟表 + 指向 §10 的链接。

---

## 可读性检查

section hierarchy 没有 orphaned 编号：
```
10, 10.1-10.11, 11, 12, 13 ...
```

代码块都有语言标注（bash/python/markdown），表格对齐。

---

## 意义

V115-V144 做了 10 轮 harness 改进但用户不会读 git log——文档是这些能力的**唯一门户**。V145 让"supervisor 能干什么、怎么用"在 README 和 usage-guide 里 3 分钟就能找到：

- 进入项目 → README Features 段看到 🎛️ HITL
- 想快速上手 → Quick Start 的 HITL details 块有 3-terminal 实战
- 想深入细节 → usage-guide §10 的 11 个子节 + §11 数据结构

harness 完工。
