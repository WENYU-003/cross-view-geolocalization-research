# GeoBridge × MMLandmarks 多模态监督交叉证据问题

> 状态：候选研究问题与 Baseline 验证计划。不是已确认 Limitation，不包含新方法设计。

## 1. 跨论文证据

### GeoBridge

现有 GeoBridge 精读记录将其 Table 8 标为**论文报告证据、未本地复现**：联合图像—图像与文本—图像对齐相较 Image-only 和 Text-only，在六个图像检索方向的 Recall@1 均最高。该证据支持“在 GeoBridge 的论文协议下，文本训练监督整体有用”，不证明每个文本事实都适合每个视觉分支，也不证明该收益可迁移到 MMLandmarks。

本文件不重新审查或修改 GeoBridge 的 NO-GO 决策，不把 GeoBridge 结果当作本项目复现结果。

### MMLandmarks

arXiv v2 Table 6 已重新核查：

| 训练模态 | S→G mAP@1k | G→S mAP@1k | 相对 G+S |
| --- | ---: | ---: | --- |
| G+S | 17.59 | 25.59 | 基线 |
| G+S+T（随机句） | 17.29 | 26.16 | −0.30 / +0.57 pp |
| G+S+C | 16.19 | 22.96 | −1.40 / −2.63 pp |
| G+S+T+C（随机句） | 16.93 | 24.94 | −0.66 / −0.65 pp |

这些是论文报告的单次表格结果。它们显示不同方向和不同辅助模态下的性能变化并不一致，但没有误差条、重复种子或因果隔离。因此不能写成“文本/GPS 已被证明产生负迁移”。

## 2. 候选研究问题

> 不同辅助模态监督为什么可能产生不同程度的正迁移或负迁移？多模态联合监督是否存在可避免的跨视角视觉检索性能损失？

这是跨模型、跨任务层面的研究问题候选。只有在 MMLandmarks Baseline 可重复、差异跨种子稳定，并且评价协议与样本完全一致后，才进入机制研究。

## 3. 当前竞争假设

### H1：视觉对齐目标的相对权重下降

Complete loss 对所有模态对等权平均。GS 只有一个无向 pair；GSC 有 GS、GC、SC 三个 pair；GSTC 有六个 pair。增加模态会降低 GS 在形式目标中的相对份额。该算术事实不等于它已经造成性能下降。

### H2：监督目标存在有害梯度交互

视觉、文本和坐标目标可能在共享 encoder/projector 参数上产生方向不同的更新。但当前没有保存梯度或受控实验，不能把 Table 6 差异直接解释为 gradient conflict。

### H3：地理关系与实例判别关系不一致

GPS 监督强调空间邻近/位置结构，图像检索强调具体 landmark identity。两种关系可能并非完全一致，但 MMLandmarks 的坐标对比 Loss 仍以同一 landmark batch 对角线为正样本，不能仅凭概念差异断言冲突。

### 竞争解释

- 训练随机性；
- 文本句子采样差异；
- 卫星年份采样；
- indoor/outdoor 数据组成；
- Loss 项数和显式权重同时变化；
- checkpoint 选择与 validation loss 的多任务偏好；
- 官方实现或依赖版本差异。

## 4. 首轮 Baseline 实验边界

### 实验 A：G+S 官方基线恢复

- **Research question：** 公共代码和数据能否在官方协议下恢复 G+S 的 S→G/G→S 指标？
- **Hypothesis：** 若 release 与论文协议足够一致，结果应接近 Table 6 的 17.59/25.59，但不预设容差。
- **Baseline：** 官方代码 Commit `9c167ac...`，配置 `table6_gs.yaml`。
- **Changed variable：** 无；先验证基线。
- **Dataset/split：** 官方 train/query/index；样本数必须由检查脚本确认。
- **Metrics：** S→G 与 G→S mAP@1k，辅以 medR 和 R@1/5/10。
- **Result：** 未运行。
- **Next decision：** 只有环境、样本数、命令、配置、日志和 per-query 输出齐全后才进入实验 B。

### 实验 B：加入坐标监督 G+S+C

- **Research question：** 在其余协议固定时，加入 C 后的图像检索差异是否稳定重现？
- **Hypothesis：** 论文表格提示 S→G/G→S 可能下降，但方向和幅度必须重新估计。
- **Baseline：** 同一代码/数据/训练预算下的 G+S。
- **Changed variable：** `modalities: GS` → `GSC`；complete loss 随之新增 GC/SC pair。这不是单纯 Loss weight 隔离实验。
- **Metrics：** 主指标为双向 mAP@1k；同时保存 Recall、medR、validation loss、样本数和 run 级配置。
- **Result：** 未运行。
- **Interpretation boundary：** 即使下降稳定，也只能确认“联合配置效应”，不能区分 H1/H2/H3。

### 保留对照

G+S+T 与 G+S+T+C 配置已经准备，但在 G+S 和 G+S+C 尚未通过协议恢复前不启动。当前不实施梯度分析、Loss Weight Sweep、PCGrad 或新模块。

## 5. Go / No-Go 门槛

继续到机制验证需要同时满足：

1. released checkpoint 的官方评估入口可运行，sample count 与方向定义正确；
2. G+S 与 G+S+C 至少多种子运行，差异方向具有稳定性；
3. 训练预算、数据采样、checkpoint 选择和评价流程一致；
4. 保存 per-query 结果，能够判断变化是否集中在特定 landmark/subgroup；
5. 明确区分“增加模态的联合配置效应”和具体机制。

若基线无法恢复、差异不稳定、或简单随机波动即可解释，则暂停机制研究，不设计方法。
