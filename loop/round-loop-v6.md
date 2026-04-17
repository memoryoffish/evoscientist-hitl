# Loop V6: Skill Snapshot Isolation — 每个 run 独立 skills 副本

**日期:** 2026-04-18
**触发:** V1 审计中识别的 R3 — skills 共享风险

---

## 问题背景

当多个 `evoscientist --mode run` 并发执行时：
- 所有 run 共享同一个 `WORKSPACE_ROOT/skills/` 目录（用户可修改的 skills）
- 如果用户在 run A 进行中修改了某个 SKILL.md，run B 下次读该 skill 会看到修改后的版本
- 这不是预期行为——每个 run 应该在自己启动时冻结 skills 状态

---

## 实现方案

### 新函数: `paths.set_user_skills_dir(path)`

```python
# EvoScientist/paths.py
def set_user_skills_dir(path: str | Path) -> None:
    global USER_SKILLS_DIR
    USER_SKILLS_DIR = Path(path)
```

只更新进程内全局变量，不影响 env var override。

### 新函数: `cli/agent.snapshot_skills_for_run(workspace_dir)`

```python
def snapshot_skills_for_run(workspace_dir: str) -> str | None:
    src = Path(USER_SKILLS_DIR)
    if not src.exists() or not any(src.iterdir()):
        return None
    dst = Path(workspace_dir) / ".skills"
    shutil.copytree(str(src), str(dst))
    set_user_skills_dir(dst)
    return str(dst)
```

将当前 `USER_SKILLS_DIR` 完整复制到 `runs/X/.skills/`，然后把 `USER_SKILLS_DIR` 全局变量指向该副本。

只影响当前进程（run A 的进程），不影响其他并发进程。

### `commands.py` 调用时机

在 workspace_dir 确定后、agent 首次加载前：

```python
if effective_mode == "run" and workspace_dir:
    snapshot_skills_for_run(workspace_dir)
```

### 结果

```
runs/X/
├── artifacts/          ← 已有
├── session.db          ← V1 新增
└── .skills/            ← V6 新增 (用户 skills 的快照)
    ├── deep-survey/
    │   └── SKILL.md    ← run 启动时的版本，不受后续修改影响
    └── ...
```

---

## 注意事项

- 只快照 USER_SKILLS_DIR（用户可修改 skills），不快照 EvoScientist 内置 skills（只读）
- 如果 USER_SKILLS_DIR 为空或不存在，跳过快照（不报错）
- 快照在 run 结束后保留在 run 目录中，方便事后审查（"这个 run 用的是哪个版本的 SKILL？"）

---

## 下一轮方向 (V7)

`evoscientist runs` 命令：列出/清理旧 runs。
