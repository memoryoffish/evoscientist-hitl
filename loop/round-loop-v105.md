# Loop V105: killed-ideas.md content validation in runs check + status

**日期:** 2026-04-18
**触发:** V99 把 `killed-ideas.md` 升为 mandatory，但只检查文件是否存在。文件存在但为空/缺少必要 section 的情况无法被发现。V93 规定的两个强制 section（`## Prior Art Vicinity Drops` 和 `## Pre-Triage Kills`）现在需要内容级别的检查。

---

## 改动

### `EvoScientist/cli/commands.py`

**改动 1: `_build_checks` (runs check — ~line 1190)**

在 `("killed-ideas.md", True, ...)` 之后新增两个 optional 检查项：

```python
# Content-level killed-ideas.md section checks (V105)
ki_path = topic_dir / "killed-ideas.md"
ki_text = ki_path.read_text(errors="replace") if ki_path.exists() else ""
ki_has_pa_section = bool(_re.search(r"^## Prior Art Vicinity", ki_text, _re.MULTILINE))
ki_has_pretriage_section = bool(_re.search(r"^## Pre-Triage", ki_text, _re.MULTILINE))

("killed-ideas.md §PA-drops",   False, ki_has_pa_section),
("killed-ideas.md §pre-triage", False, ki_has_pretriage_section),
```

**改动 2: `_checks` list in `status` command (~line 694)**

同样新增两个 optional 内容检查项（`## Prior Art Vicinity Drops` 和 `## Pre-Triage Kills`）。

---

## 效果

`runs check <name>` 输出现在会显示：

```
✓  killed-ideas.md          (mandatory)
⚠  killed-ideas.md §PA-drops     (optional — ## Prior Art Vicinity Drops section missing)
⚠  killed-ideas.md §pre-triage   (optional — ## Pre-Triage Kills section missing)
```

- 对于使用 V93 之前的旧 run：两个 section 都会显示为 optional 缺失（⚠），不影响 compliance pass/fail
- 对于使用 V93+ 工作流的 run：两个 section 都应该存在（✓）
- 检查逻辑：正则匹配 `^## Prior Art Vicinity` 和 `^## Pre-Triage` 行首（MULTILINE）

---

## 说明

- Optional checks 不影响 mandatory pass/fail 计数，但在详细显示中可见
- 与 `runs suggest` Pipeline Health 章节形成互补：前者是 portfolio-level 聚合预警，后者是 per-run 详细诊断
- 两个 section 命名以 `§` 前缀与文件存在检查区分
