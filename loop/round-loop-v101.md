# Loop V101: runs trend + _collect_funnel module-level extraction

**日期:** 2026-04-18
**触发:** V99 的 `_collect_funnel` 是 `runs_funnel` 内的嵌套函数；新增 `runs trend` 命令时出现 `NameError: name '_collect_funnel' is not defined`，需要将其提取到 module level。

---

## 改动

### `EvoScientist/cli/commands.py`

**改动 1: `_collect_funnel` 提取为 module-level helper（~line 3201）**

从 `runs_funnel` 内部的嵌套 `def` 提取到 module level，紧接在 `_score_to_grade` 之后：

```python
# Before: nested inside runs_funnel()
@runs_app.command("funnel")
def runs_funnel(...):
    ...
    def _collect_funnel(art_dir: Path) -> dict:
        ...

# After: module-level (near _score_to_grade)
def _score_to_grade(score: float) -> str:
    ...

def _collect_funnel(art_dir: Path) -> dict:
    """Extract funnel counts from one run's artifacts directory."""
    ...
```

使用 `re` 模块（已在 line 6 全局导入）替代局部 `import re as _re`，`runs_funnel` 的单 run 路径保留自己的 `import re as _re`。

**改动 2: 新增 `runs trend` 命令**

```bash
evoscientist runs trend          # 最新 20 个 runs 的质量趋势表
evoscientist runs trend --top 5  # 只显示最近 5 个
```

输出格式：

```
                Quality Trend — All Runs (oldest → newest)                
┏━━━┳━━━━━━━━━━━━━━━━━┳━━━━━━━━┳━━━━━━━━┳━━━━━━━━┳━━━━━━━━┳━━━━━━━━┓
┃ # ┃ Run             ┃ Grade  ┃ PASS%  ┃ Critic ┃ Kill%  ┃ Surv%  ┃
┡━━━╇━━━━━━━━━━━━━━━━━╇━━━━━━━━╇━━━━━━━━╇━━━━━━━━╇━━━━━━━━╇━━━━━━━━┩
│ 1 │ kv-cache-v1     │ B+     │  40%   │  7.2   │  36%   │  24%   │
│ 2 │ kv-routing-v1   │ A-     │  55%   │  7.8   │  44%   │  17%   │
```

列含义：
- **Grade**: composite score → letter grade (`_score_to_grade`)
- **PASS%**: expert panel pass rate
- **Critic**: avg critic score × 10
- **Kill%**: all idea kills / all sketches (≥30% 标绿)
- **Surv%**: Phase 3 survivors / sketches

---

## 测试验证

```bash
python3 -m py_compile EvoScientist/cli/commands.py  # SYNTAX OK
evoscientist runs trend  # NameError 已消除
```

---

## 说明

- `_collect_funnel` 现在与 `_score_to_grade` 并列为 module-level analytics helper
- `runs trend` 为 portfolio-level 质量曲线提供了纵向视图，补充 `runs funnel --all` 的横向漏斗视图
- Grade 计算: 40% PASS% + 30% Critic + 20% Artifacts completeness
