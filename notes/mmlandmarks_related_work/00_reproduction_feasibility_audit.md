# MMLandmarks 官方资源与复现可行性审查

> 审查日期：2026-12-01<br>
> 结论：**CONDITIONAL GO**<br>
> 范围：官方资源、代码—论文—协议映射、NSCC Baseline 部署准备。未下载数据、模型或 checkpoint，未运行 GPU，未声称复现论文结果。

## 1. 审查对象

| 资源 | 官方地址 | 本次使用的身份 |
| --- | --- | --- |
| 论文 | <https://arxiv.org/abs/2512.17492v2> | arXiv v2，2026-04-28 |
| 项目页 | <https://mmlandmarks.compute.dtu.dk/> | 2026-12-01 在线审查 |
| 训练/评估代码 | <https://github.com/Oshkr/mml-codebase> | Commit `9c167ac4d2daf977cb2f0b38870071c62d1aa939` |
| 数据说明/下载工具 | <https://github.com/Oshkr/mmlandmarks> | Commit `25c3ba99f7507942b563338b615560591c354d0d` |
| 数据与 checkpoint | <https://archive.compute.dtu.dk/files/public/projects/MMLandmarks/> | 2026-12-01 目录清单 |

代码仓库为 MIT License。数据归档声明 annotation 为 CC BY-SA 4.0；Ground 图像按各自 Creative Commons/Public Domain 条款使用；NAIP 航空影像为 public domain，官方要求使用或分发时致谢 USDA FPAC Geospatial Enterprise Operations。数据工具仓库未发现仓库级软件 License 文件，因此本项目不复制其中脚本，只在外部固定 Commit 后调用。

## 2. 总体结论

不是 BLOCKED，原因是：

1. 训练、图像检索、地理定位和文本检索入口均公开；
2. 模型、Dataset、DataLoader、Projection Head、GPS encoder、Loss 和指标代码均存在；
3. 四模态训练数据、query/index、CSV、TAR shard 与 shard MD5 均公开；
4. 官方提供一个可下载 checkpoint；
5. 公开配置接口足以表达 Table 6 的主要模态、采样、过滤和对齐目标变量。

不是无条件 GO，原因是：

1. 尚未在 NSCC 安装依赖、加载真实数据、执行 forward 或评估；
2. Table 6 没有逐行原始配置快照、日志、checkpoint 和重复种子；
3. checkpoint 与 metadata CSV 没有官方 checksum；
4. 官方依赖未锁定，且 `requirements.txt` 漏列代码实际导入的 PyYAML；
5. 发布 checkpoint 的 README 指标与论文中最接近的配置行存在小幅差异；
6. 具体 NSCC GPU、CUDA、存储、调度器和配额仍未知。

因此当前结论是：**允许进入 NSCC 环境与 Baseline 验证，但不得把“代码公开”写成“论文已复现”。**

## 3. 代码完整性审查

### 3.1 入口与职责

| 能力 | 官方代码 | 审查状态 |
| --- | --- | --- |
| Baseline 训练 | `train.py` | 已通过源码确认 |
| G→S / S→G | `evaluate_retrieval.py` | 已通过源码确认 |
| G→C / S→C | `evaluate_geolocalization.py` | 已通过源码确认 |
| T→G / T→S / T→C | `evaluate_text.py` | 已通过源码确认 |
| 训练 Dataset / Collator | `mmlandmarks/data/train_dataset.py` | 已通过源码确认 |
| Query / Index / Text Dataset | `mmlandmarks/data/eval_dataset.py` | 已通过源码确认 |
| 图像/文本 Encoder | `mmlandmarks/models/encoders.py` | 已通过源码确认 |
| GPS Encoder | `mmlandmarks/models/location_encoder.py` | 已通过源码确认 |
| MMCLIP 与 Projection Head | `mmlandmarks/models/mml_clip.py` | 已通过源码确认 |
| Complete / Ground-centric Loss | `mmlandmarks/losses.py` | 已通过源码确认 |
| Retrieval / Geo metrics | `metrics.py`, `geoutils.py` | 已通过源码确认 |

### 3.2 数据流

```text
Ground image ---- frozen CLIP image encoder ---- Ground projector --┐
Satellite image - frozen CLIP image encoder - Satellite projector --┤
Text ------------ frozen CLIP text encoder ------- Text projector --┼→ 512-D shared space
GPS ---------------- hierarchical RFF location encoder -------------┘
                              ↓
            complete all-pairs or Ground-centric InfoNCE
```

Ground 与 Satellite 共用同一个 `image_encoder` 对象，但使用不同两层 MLP projector。Text 使用另一个 CLIPModel 实例中的 text branch。GPS encoder 由三个尺度的 Random Fourier Feature capsule 组成并输出 512 维。Loss 内部对 embedding 做 L2 normalization。

### 3.3 模态和目标支持

`modalities` 字符串能够表达 `GS`、`GST`、`GSC` 和 `GSTC`。`complete` 对所有存在的模态两两计算双向 InfoNCE；`imagebind` 只计算第 0 个存在模态与其余模态的双向 InfoNCE。

这里有两个重要限制：

- `ImageBindLoss` 把第 0 个非空 feature 当作 Ground。Table 6 的配置都含 G，兼容；不能据此声称任意不含 Ground 的组合也安全。
- `MMLDataset.__getitem__` 不依据 `modalities` 跳过输入，始终读取 G、S、T、C，然后在训练循环中把未启用模态设为 `None`。因此 `GS` 实验仍需要 Text 文件与坐标 metadata。这会增加数据准备需求，但不改变公开 Loss 数学定义。
- 对 `GS/GSC` 而言，Text 不参与 Loss，但代码仍要求 `text_sampling`。若设为 `random`，文本采样会消耗 worker 内的 Python 随机数状态，理论上可能改变后续样本的图像选择序列。论文表格把 Text 写为不适用，未提供原始 run manifest，因此这一非活跃参数无法精确恢复。

## 4. 数据资源审查

### 4.1 公开划分

| Split | Landmarks | Ground | Satellite | Text / GPS |
| --- | ---: | ---: | ---: | ---: |
| Train | 17,557 | 310,661 | 186,574 | 各 17,557 |
| Query | 1,000 | 18,688 | 10,631 全部航空图；论文检索用最新 1,000 张 | 各 1,000 |
| Ground index | — | 714,554 | — | — |
| Satellite index | — | — | 99,539 | 99,539 GPS |

官方归档提供训练、query 和 index CSV。Train Ground 为 80 个约 800 MB shard；Train Satellite 为 200 个约 850 MB shard；Index Ground 为 80 个约 1 GB shard；Index Satellite 为 120 个约 1 GB shard；Query 仍约 13 GB。按官方描述粗算，压缩归档总量约 450 GB，解压、缓存、checkpoint 和输出需要额外空间。开始前应核查 NSCC 配额和 scratch 清理政策，不能把该估算当作精确磁盘清单。

### 4.2 完整性

- 图像/文本 TAR shard：官方提供逐 shard MD5，下载脚本会下载后校验再解压。
- CSV metadata：审查时未找到官方 checksum。
- checkpoint：审查时未找到官方 checksum。
- 本项目提供 metadata 行数、展开 item 数和文件路径检查；它不能替代作者签名或官方 checksum。

### 4.3 许可边界

annotation 的 CC BY-SA 4.0 不会自动覆盖每张 Ground 图像。使用或再分发时需读取 `mml_train_licenses.csv` 与 `mml_query_licenses.csv`，并遵守逐图许可。NSCC 下载仅用于获准的学术研究环境；本 Git 仓库不存放或再分发图像、权重或数据包。

## 5. Checkpoint 审查

公开文件：

```text
pretrained_model/
└── 125849_GSTC_textfirst_losscomplete_bs512_lr0.0001_ep20/
    └── weights_best.pth    # archive listing: 3.2 GB
```

官方 README 声明其配置为：

- Modalities：GSTC；
- Outdoor only：false；
- Text sampling：first；
- Latest satellite only：false；
- Loss：complete；
- Batch：512；Learning rate：1e-4；Epoch：20。

该 checkpoint 对应“GSTC + first + random satellite + full ground + all-to-all”配置族，但不能直接标为论文 Table 6 的精确原始 checkpoint。官方 README 对它报告的 S→G/G→S mAP 为 16.86/24.88；论文 Table 6 相近行是 17.39/25.05。差异可能来自 run、代码版本、随机性或发布选择，但目前没有足够 provenance 判定原因。

## 6. Table 6 重新核查

论文 Table 6 的列为：Objective、Modalities、Text（F/R）、Satellite（R/L）、Subset，以及 S→G/G→S mAP@1k 和 G/S→GPS 1 km。

用户指定的四组数值与 arXiv v2 原表一致：

| 配置 | Objective | Text | Sat | Subset | S→G mAP@1k | G→S mAP@1k |
| --- | --- | --- | --- | --- | ---: | ---: |
| G+S | all↔all | 不适用 | R | 否 | 17.59 | 25.59 |
| G+S+T | all↔all | R | R | 否 | 17.29 | 26.16 |
| G+S+C | all↔all | 不适用 | R | 否 | 16.19 | 22.96 |
| G+S+T+C | all↔all | R | R | 否 | 16.93 | 24.94 |

证据只支持“论文表格报告了这些差异”。由于没有重复种子与方差，不能断言差异显著；由于加入模态也改变 Loss 项数和相对权重，不能把变化直接归因于梯度冲突。

公共参数足以表达表格中的主要开关：modalities、complete/imagebind、random/first text、random/latest satellite、full/outdoor subset。公共代码还给出 batch、epoch、LR、weight decay、validation size 与默认 seeds。但缺少原始 run manifest，因此当前配置属于可审计的 reconstruction template，不是原始配置的逐字节恢复。

## 7. 依赖和运行风险

1. 官方声明 Python `>=3.9`、PyTorch `>=2.0`，其余依赖也大多只设下限，不能保证未来最新版组合可用。
2. `train.py`/evaluation 导入 `yaml`，但官方 requirements 未包含 PyYAML；本项目单独补充依赖，不修改官方源码。
3. MMCLIP 内部实例化两个完整 CLIPModel 对象；released checkpoint 也达到 3.2 GB。全量 batch 512 的显存需求必须实测。
4. 论文写明单张 NVIDIA H100；这不代表任意 NSCC GPU 都可直接使用 batch 512。
5. 训练输出路径包含时分秒 run ID，不是全局唯一；并发或同一分钟复现实验需额外记录命令和外层作业 ID。
6. evaluator 通过目录名前缀寻找 checkpoint；多个目录共享前缀时可能选错。部署时必须使用完整、唯一的 run ID，并核对加载路径。
7. 官方 checkpoint 使用 `strict=False` 加载；Smoke Test 必须显式检查 missing/unexpected keys 均为空，不能只看程序未报错。

## 8. 本地轻量检查

已完成：

- 两个官方仓库固定 Commit 和 clean status；
- 官方 Python 文件 `compileall` 语法检查；
- 官方 downloader 的 `bash -n`；
- 模型、Dataset、Loss、入口和配置字段的静态映射；
- 本项目脚本与配置的静态检查（见提交前验证记录）。

未完成：

- ML 依赖 import；
- Hugging Face backbone 下载；
- 真实 Dataset/DataLoader；
- 模型初始化、forward、Loss 数值；
- checkpoint 下载和 state-dict key；
- 任意官方指标复算；
- GPU 训练。

## 9. 是否存在决定性阻塞

当前没有发现“无法开始 Baseline 验证”的决定性阻塞。公开资源支持进入 NSCC 的环境、数据、forward 和 checkpoint evaluation 阶段。

但若出现以下任一情况，应暂停全量训练：

- 数据 shard MD5 或完整路径检查失败；
- checkpoint missing/unexpected keys 非空；
- 官方评估入口无法在未修改评价协议的情况下运行；
- batch 512 在可用 GPU 上不可行，且没有预先定义的协议等价方案；
- 公开代码无法生成论文定义的 S→G/G→S mAP@1k；
- Table 6 对照需要依赖未公开的 split/config/preprocessing。

## 10. 结论

MMLandmarks 是比当前 GeoBridge 更可执行的候选实验平台，但“更可执行”不等于已经复现。下一步应先完成固定 checkpoint 的最小 forward 和 G→S/S→G 官方评估，再决定是否投入 G+S 与 G+S+C 的完整训练。方法设计、梯度分析和 Loss 重加权均不属于当前阶段。
