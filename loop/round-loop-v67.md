# Loop V67: `runs prep-note` 新增具体 Method 名单

**日期:** 2026-04-18
**触发:** V63 的 supervisor note 只列 Method 类别，未列具体方法名，agent 仍可能重复提出已有方法

---

## 改动

### `runs prep-note` 新增 "Specific Methods Already in Portfolio" 节

Supervisor note 现在包含完整的已有 Method 名单（最多 30 个），格式：

```markdown
## Specific Methods Already in Portfolio (DO NOT REPRODUCE)
These method names are already explored — do not re-propose them or close variants:
- CRAQ — Channel-Redundancy Aware Quantization
- MAQR — Modality-Aware Quantization Router
- CCP — Cascade Compression Pipeline
...（最多 30 个，超出部分注明"see crystallized-methods.md"）
```

同时更新了 "Guidance for This Run" 节：
- 原："Avoid re-proposing methods already present in this portfolio"
- 现："The 'Specific Methods' list above is off-limits — avoid reproposing them"（更明确）

## 效果对比

| V63 | V67 |
|-----|-----|
| "Quantization: 6 methods（避免）" | 列出所有 6 个具体 method 名 |
| 类别级去重 | 方法名级去重（更精确）|
| agent 仍可能提出同名变体 | agent 明确知道哪些名字 off-limits |

## 完整 prep-note 内容（26 runs 时）

- 7 个已探索 Topic（含 PASS 率）
- 8 个已尝试 Method 类别（含计数）
- 5 个未尝试 Method 类别（PRIORITIZE）
- 44 个具体 Method 名单（明确禁止重复）
- 5 个高频 research gap
- 行动指令
