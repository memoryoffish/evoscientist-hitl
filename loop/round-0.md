# Round 0: 初始 deep-survey pipeline

**Commit:** `876d89e`
**改动文件:** `subagent.yaml`, `SKILL.md`

## 改了什么

1. critic/crystallizer/expert-panel 加 `parse_paper_pdf` 工具（读论文方法章节验证 prior art）
2. method-crystallizer 从独立 Phase 2.75 并入 critic loop 内部
3. 加 Lite/Full 两种模式（是否跑 pilot code）
4. 停止条件从 score≥7 改为 checklist gate（必须有 METHOD 类 idea）
5. critic 加 PIVOT verdict（方向不行就换）
6. 加多样化范例（MAE/SparseViT、vLLM/PagedAttention）
7. 加 killed-ideas.md 失败记忆机制

## 为什么改

外部审稿人反馈 v3 pipeline 产出全是 characterization（"测 variance"、"验 PCA"），0 个 METHOD。需要从根本上建立"观察→方法"的转化机制。

## 效果

机制建立了但没生效——orchestrator 伪代码没调用 crystallizer，实际运行时整套机制被跳过。KV cache survey 产出 5 个 idea 全是 characterization。
