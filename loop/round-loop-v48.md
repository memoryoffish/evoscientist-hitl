# Loop V48: `runs topics` — 按研究方向分组概览

**日期:** 2026-04-18
**触发:** 32 个 run 覆盖多个研究方向，缺少领域级别的汇总视角

---

## 改动: 新命令 `evoscientist runs topics`

### 功能

根据 artifact 目录名关键词推断研究主题，将所有 run 分组，显示每个主题的统计数据。

### 关键词映射（9 个主题）

| 关键词 | 主题标签 |
|--------|---------|
| `kv.cache\|kvcache` | KV Cache Compression |
| `kv.routing` | KV Routing |
| `speculative.decoding` | Speculative Decoding |
| `ssm\|mamba\|hybrid` | SSM / Mamba |
| `peft\|lora\|fine.tun` | PEFT / Fine-Tuning |
| `attention\|long.context` | Efficient Attention / Long Context |
| `long.video\|video.generation` | Long Video |
| `multimodal\|vlm` | Multimodal |
| `explainer\|explain` | Explainer / Testing |

### 输出

```
Research Topics Overview

 Topic                                Runs   Methods   PASS   PASS%  Run Names
 KV Cache Compression                   15        13      4     30%  explainer-kv_1 loop-test-r1 loop-test-r1-v2 … +12 more
 PEFT / Fine-Tuning                      4         —      —       —  loop-p2-r2 loop-p2-r2_1 loop-p2-r2b … +1 more
 SSM / Mamba                             2         —      —       —  loop-p2-r1 loop-p2-r1_1
 Long Video                              2         —      —       —  val-longvideo val-longvideo-r2
 KV Routing                              1         4      2     50%  kv-routing-v1
 Speculative Decoding                    1         —      —       —  loop-p2-r0
 Efficient Attention / Long Context      1        13      0      0%  loop-p2-r3

7 topic(s), 26 run(s) total.
```

### 历史洞察

- **KV Cache** 压倒性主力：15 run / 7 主题中最多
- **PEFT** 有 4 个 run，但无专家面板数据（pipeline 未完成）
- **Efficient Attention** 唯一一个 run（loop-p2-r3）：0% PASS（10 REVISE, 1 REJECT）

---

## 下一轮方向 (V49)

候选（已 48 轮）：
- 终止 loop，等用户回来
- CHANGELOG + RETROSPECTIVE 更新至 V48
- `runs topics` 改进：添加 `--list` 选项显示每 topic 完整 run 列表
