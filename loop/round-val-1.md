# Validation Round 1: KV Cache Regression + Long Video New Domain

**改动文件:** `subagent.yaml`
**验证版本:** val-kvcache, val-longvideo

## 验证结果

| 维度 | val-kvcache | val-longvideo | v12 (baseline) |
|------|-------------|---------------|----------------|
| Grade | B | B+ | A- |
| METHOD ideas | 2 (OAQR, SCQ) | 2 (ConsistencySink, HybridCAM-KV) | 12 |
| Kill rate | 89% (18→2) | 75-92% (24→8→2) | 40% |
| zh/ | ✅ | ✅ | ✅ |
| Critic score | 7.3 | ~7 | 7.3 |

## 诊断

### KV Cache (回归测试)
- v9 (旧pipeline): 1 METHOD, 93% kill → v12 pipeline: 2 METHOD, 89% kill
- **进步是真实的** (1→2 METHOD), 但 kill rate 几乎没变
- **根因:** KV cache 领域饱和 — 18 sketches 里大部分都有 prior art
- **结论:** Pipeline 改进有效但无法克服领域饱和

### Long Video (新领域)
- 24 sketches → 8 crystallized → expert panel: 2 PASS + 5 REVISE + 1 REJECT
- **5 个 REVISE 中有 3 个是 Expert D 单独 REVISE 而其他 3 experts 都 PASS**
- 按规则 (3/4 majority → PASS) 应该通过，但 panel agent 把 Expert D 的 REVISE 当成了 blocking
- **根因:** Expert D REVISE 的优先级规则混淆

## 修复

1. **subagent.yaml expert-panel-agent（更新）** — Expert D minor REVISE 不再 blocking
   - 如果 Expert D 说 REVISE (不是 DUPLICATE/INCREMENTAL) 且其他 3 experts 都 PASS
   - → 视为 PASS-with-conditions，不是 blocking REVISE
   - 预期：long video 的 3 个 borderline ideas 变成 PASS → 5 METHOD, kill rate 降至 ~58%

## 预期

- Long Video 重跑后: ~5 METHOD, ~58% kill rate → 退出条件 (b) 达标
- KV Cache: 领域饱和无法通过 pipeline 改进解决，接受 2 METHOD 的结果
