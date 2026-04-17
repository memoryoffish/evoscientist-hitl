# Validation Round 2: Trend Scout + Deep Reading Overhaul + Critic Rigor

**改动文件:** `SKILL.md`, `subagent.yaml`, `prompts.py`, `paper_reader.py`
**日期:** 2026-04-14

## 用户反馈（两轮）

### 第一轮：缺最新论文 + 社区信号
- 想法主要建立在 2024-2025 旧论文上（KIVI、KVQuant、ChunkKV）
- 2026 最新工作（IsoQuant、Don't Waste Bits!、ForkKV）没被用来生成 ideas
- 完全没有 GitHub/HuggingFace 社区信号
- 用户提议："专门弄个最新论文猎头"

### 第二轮：精读结构 + critic 严格度
- Broad search 20-30 太少 → 改为 30-50
- 精读 ~18 篇可以，但要结构化：每个知识区块 3 篇，idea 方向 5 篇
- 不要每篇都提图 → 只在有反直觉发现时才提
- Phase 2 迭代逻辑不对 → 不是"发现新论文就读"，而是"子方向覆盖不全就补"
- Critic loop 到上限不能凑数 PASS → 需要清晰的正例反例
- Critic 应该搜 OpenReview 学习真实 reviewer 的攻击方式

## 改动总结

### 1. Phase 1 Broad Search: 20-30 → 30-50
- 每个子方向至少 5-8 篇，确保子方向覆盖完整

### 2. Phase 1.5: Trend Scout（新增）
- Very recent arxiv sweep (90 天)
- GitHub trending repos (tavily_search site:github.com)
- HuggingFace trending (tavily_search site:huggingface.co)
- PapersWithCode SOTA check

### 3. Phase 2: 结构化精读
- 改为"知识区块 × 最低篇数"结构
- 背景知识区块: 每块 3 篇（经典 + 最新 + 不同角度）
- Idea 方向: 每块 5 篇（必须读全该方向所有主要方法）
- 总量 15-20 篇精读
- Figure 提取改为选择性：只提有反直觉发现/跨方法对比/架构图/异常消融的图
- 迭代逻辑改为子方向覆盖度：如 layerwise/headwise/channelwise 都要有代表论文

### 4. Phase 3 Critic: 严格度大幅提升
- **Conference Review Calibration**: critic 必须用 tavily_search 搜 OpenReview 上类似方法的 review comments
- **Iteration 上限行为**: 明确禁止到第 5 轮时降低标准强行 PASS
- **正例反例**: 加了 4 个详细例子说明什么该 PASS / REVISE / REJECT
  - 正例: 跨论文 insight + 方法直接推出 + 无 prior art + 实验清晰 → PASS
  - 反例1: Score 5.5 到了第 5 轮就 PASS → 错误
  - 反例2: 细节不够就 PIVOT → 应该 REVISE
  - 反例3: REPLICATION 消耗 5 轮迭代 → 应该 iteration 1 就 REJECT

### 5. Recency Boost
- Questioner: 30% method sketches 必须建立在最近 6 个月论文上
- Crystallizer: 同等质量优先选择近期工作

### 6. Artifact Path Fix (paper_reader.py)
- os.getcwd() → resolve_virtual_path() 统一路径解析

### 7. prompts.py 系统提示
- 新增 community signals + very recent work

## val-longvideo-r2 进度

- PID 26504, 运行中
- Phase 3 critic loop 进行中
