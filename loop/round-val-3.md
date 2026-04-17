# Validation Round 3: Combination Synergy Gate + Method Count Cap

**改动文件:** `SKILL.md`, `subagent.yaml`
**日期:** 2026-04-14

## 用户反馈

"Critic 的 6.0 阈值对'组合两个好方法'类想法太宽松，那你想办法严格一点呗"

## 问题诊断

val-kvcache-v2 的 17 个 method sketch 几乎都是 "把 Paper A 和 Paper B 组合"：
- Crystallizer: 17/17 通过 (0% kill)
- Critic: 15/17 通过 (12% kill)
- Expert Panel: 14/15 通过 (7% kill)
- 总 kill rate: 18% — 远低于 longvideo-r2 的 87%

根本原因：任何两个已发表方法都可以组合，而 6.0 阈值对这种组合方法太宽松。

## 改动总结

### 1. Combination Synergy Gate (SKILL.md + subagent.yaml)

新增 C2 检查项：每个 "A + B" 组合方法必须证明 synergy：

1. **Multiplicative benefit**: A 和 B 在正交轴上压缩（如驱逐 × 量化）
2. **Mutual weakness fix**: A 的弱点被 B 修复（或反之）
3. **Emergent capability**: 组合产生单独方法无法实现的新能力

评分调整：
- 有证明的 synergy: 正常阈值 (6.0)
- 声称但未验证的 synergy: 阈值提高到 **6.5**
- 无 synergy 论证: 分数封顶 **5.5** (auto-REVISE)

### 2. Method Count Cap (SKILL.md)

- Critic iteration 1 后如果 >8 个 PASS → 启动 TRIAGE
- 按分数排名，保留 top 8
- NOVEL 标签的方法如果分数 ≥ 5.5 可以例外保留
- 防止 14+ 方法涌入 expert panel 稀释审查质量

### 3. Early Kill Protocol 提前 (SKILL.md)

- 标签时间: iteration 2 → iteration 1
- Auto-kill 时间: iteration 3 → iteration 2
- 更早杀死 INCREMENTAL 方法，节省 token

## 预期效果

以 val-kvcache-v2 为例，预期变化：
- 17 methods → Synergy Gate 可能把 ~5 个无 synergy 论证的打回 REVISE
- Method Count Cap 把 >8 个 PASS 裁剪到 top 8
- 最终送到 expert panel: ~8 个方法（而非 15 个）
- 总 kill rate: 预计 50-60%（而非 18%）
