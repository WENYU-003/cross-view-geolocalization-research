# MMLandmarks Ground Outdoor Subset 完整性验证修复

## 1. 问题与证据边界

2026-12-09，NSCC已报告：

- Query 15/15、Index 200/200、Train 281/281；
- completion marker 496/496，partial transfer 0，download-state verification通过；
- 官方checkpoint下载完成；
- CLIP模型和Tokenizer下载及加载成功，输出`CLIP_DOWNLOAD_OK`。

旧版`check_dataset_layout.py`随后报告：

```text
DATASET CHECK FAILED
- train/mml_train_ground_subset.csv: rows 17362 != 17557
```

进一步的NSCC检查结果为：

| 检查项 | 结果 |
| --- | ---: |
| Full rows / unique landmarks | 17,557 / 17,557 |
| Subset rows / unique landmarks | 17,362 / 17,362 |
| Removed / unexpected landmarks | 195 / 0 |
| Subset IDs属于Full IDs | True |
| Empty subset image rows | 0 |
| Full Ground references | 310,661 |
| Subset Ground references | 259,451 |

以上是本任务收到的NSCC运行证据。原始完整验证日志尚未归档，且修复后的`--verify-files`尚未
在NSCC重跑，因此不能写成“完整文件验证通过”。

## 2. 官方源码语义

审查对象：

- 训练代码固定提交：`9c167ac4d2daf977cb2f0b38870071c62d1aa939`；
- 数据工具固定提交：`25c3ba99f7507942b563338b615560591c354d0d`。

官方数据README把`mml_train_ground_subset.csv`定义为经过VLM过滤的outdoor-only Ground
子集，没有声明它必须保留全部17,557个landmark。训练代码README也只说明
`outdoor_only=true`会使用过滤后的Ground子集。

固定训练代码`mmlandmarks/data/train_dataset.py`的真实调用关系是：

1. 第69–70行根据`outdoor_only`选择完整或subset Ground CSV；
2. 第74–85行分别以`landmark_id`为键建立Ground、Satellite和Text字典；
3. 第87行用Ground字典的键生成`all_ids`；
4. 第92–99行只在这些Ground ID中划分train/validation；
5. 第130–145行再用同一个`landmark_id`查询Ground、Satellite、Text和坐标。

因此，outdoor过滤后没有任何Ground图像的195个landmark不出现在Ground subset字典，也不会
进入`self.ids`，不会发生按CSV行号错位。默认`n_val=1024`时，17,362个有效ID会划分为
16,338个训练ID和1,024个验证ID。

但是以下异常会导致真实运行风险：

- subset包含完整Ground中不存在的landmark；
- subset的landmark缺少Satellite、Text或坐标记录，`__getitem__`会发生字典查询错误；
- subset某行Ground图像列表为空，`random.choice`会失败；
- subset为某landmark引用了完整Ground列表中不属于该landmark的图像。

## 3. 旧验证器误报原因

旧验证器把完整Ground和outdoor subset都设为固定17,557行。这个假设检查的是“两个CSV行数
相等”，而不是官方Dataset真正依赖的ID和图像引用关系。17,362不是被写成新的硬编码行数；
修复后subset行数由其内容和关系验证决定，已有259,451条引用总数检查继续保留。

## 4. 修复规则

新版验证器保留原有Metadata行数、引用数量和`--verify-files`检查，并新增：

- 所有带`landmark_id`的CSV检查ID非空与唯一；
- 完整Train的Metadata、Ground、Satellite和Text检查ID集合相等；
- outdoor subset的ID必须是完整Ground ID的子集；
- subset每行必须至少包含一个Ground图像ID；
- subset的每个图像ID必须属于完整Ground中同一landmark；
- subset ID必须同时存在于Metadata、Satellite和Text；
- 过短的文件ID在路径索引前明确报错，避免验证器自身异常退出；
- 实际文件检查继续使用官方三级ID目录结构。

## 5. 本地模拟测试

执行：

```bash
python3 reproductions/mmlandmarks/tests/test_check_dataset_layout.py
```

已通过以下小型场景：

1. subset合法省略一个完整Ground landmark，并通过实际文件存在性检查；
2. subset包含非法landmark ID；
3. subset包含重复landmark ID；
4. subset引用同landmark完整Ground列表之外的图像ID；
5. subset图像列表为空；
6. 原有`--verify-files`缺失文件检查仍能失败。

这只验证规则与控制流，不代表NSCC完整文件已经验证。

## 6. 下一项NSCC检查

部署新脚本后先运行Metadata关系检查：

```bash
python "$PAPER4_ROOT/scripts/check_dataset_layout.py" --data-root "$DATA_ROOT"
```

只有它通过后才运行全量文件存在性检查：

```bash
python "$PAPER4_ROOT/scripts/check_dataset_layout.py" \
  --data-root "$DATA_ROOT" \
  --verify-files
```

两条命令的完整stdout/stderr和退出状态都应保存。第二条成功之前，项目状态仍是“下载状态完成，
完整文件验证待完成”，不是数据复现链路完全通过。
