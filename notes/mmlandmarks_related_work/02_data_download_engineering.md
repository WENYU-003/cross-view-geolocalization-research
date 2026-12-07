# MMLandmarks 数据下载工程审查与兼容实现

## 1. 范围与证据边界

本记录只涉及数据下载工程，不修改 MMCLIP 模型架构、Loss、训练逻辑或评价指标。
官方参考是 `Oshkr/mmlandmarks` 提交
`25c3ba99f7507942b563338b615560591c354d0d` 中未修改的
`mml-download.sh`。本地测试只使用临时生成的小型 TAR 和 MD5，没有下载真实数据、权重，
没有连接 NSCC，也没有运行 GPU。

## 2. 官方分片定义

兼容脚本逐项保留官方定义：

| Split | Ground | Satellite | Text | 合计 |
| --- | ---: | ---: | ---: | ---: |
| Query | 4 | 10 | 1 | 15 |
| Index | 80 | 120 | — | 200 |
| Train | 80 | 200 | 1 | 281 |
| 总计 | 164 | 330 | 2 | 496 |

默认准备顺序是 Query → Index → Train，以便先完成较小的评估集合，再进入最大训练集合。

## 3. 官方脚本的工程缺陷

以下均为固定提交的源代码审查结论：

1. 第 27 行使用已失效的 `/downloads/public/projects/MMLandmarks`；已确认可用入口是
   `/files/public/projects/MMLandmarks`。
2. 第 106、110 行使用一次性 `curl -fsSL -o`，没有断点续传、有限重试、连接超时或
   低速停滞检测。
3. 第 120 行执行 `tar -xf` 后没有检查退出状态；第 121 行会继续删除 TAR 与 MD5，
   因而解压失败时可能丢失诊断和恢复所需的压缩包。
4. 第 147–154 行启动后台 worker 后只调用一次 `wait`，没有逐个收集所有 PID 的退出状态；
   第 156 行仍可能打印 `Done`，不能可靠代表整组成功。
5. 没有独立 completion marker。成功解压并删除 TAR 后，再次运行无法区分“已完成”与
   “从未下载”，会重复下载。
6. MD5 不匹配后保留的文件没有明确恢复策略；下次运行仍会从头覆盖，无法安全利用部分下载。
7. 目标目录取决于当前工作目录，不适合明确约束所有大文件只能进入 Scratch 的部署规范。

## 4. 独立兼容实现

`download_shards.sh` 不依赖已删除的服务器 worktree，也不改动
`official/mmlandmarks/mml-download.sh`。关键设计如下：

- 强制 `DATA_ROOT` 为绝对路径；数据、临时 TAR、状态和日志全部位于该目录。
- 默认归档入口为已验证的 `/files/public/...`，允许用 `MML_BASE_URL` 进行本地测试。
- 每个 TAR 下载到 `.part`，`curl --continue-at -` 断点续传，并设置有限重试、连接超时与
  低速停滞超时。
- 每次获取最新官方 MD5；只有计算值一致才进入 `tar -tf` 和 `tar -xf`。
- MD5 不匹配时删除损坏的 `.part`，在有限 shard attempt 内从零重新下载，避免在坏前缀上
  继续追加。
- TAR 结构检查或解压失败时保留压缩包，不写 marker，并返回非零状态。
- 成功解压后原子写入每个分片的 `.complete` marker；之后才按默认策略删除已验证 TAR。
- 每批显式等待并检查每个 worker PID；任何 worker 失败都会使 modality、split 和作业整体失败。
- 日志写入 `$DATA_ROOT/.mml-download/logs/`；marker 和下载缓存分别写入同一状态目录下。
- `download_dataset.sh all` 固定按 Query、Index、Train 调用。
- 正式并发默认值已在性能测试模块加入后调整为保守的curl三分片；只有NSCC测速报告支持时
  才提升到六分片或切换到aria2。

marker 表示“该 TAR 在此 DATA_ROOT 上通过官方 MD5 且解压命令成功”，不等价于对每个
CSV 引用文件的逐一验证。完整下载后还必须依次运行：

```bash
python scripts/verify_dataset_download.py --data-root "$DATA_ROOT" --plan all
python scripts/check_dataset_layout.py --data-root "$DATA_ROOT" --verify-files
```

## 5. 失败恢复语义

| 中断/失败位置 | 保留状态 | 重跑行为 |
| --- | --- | --- |
| TAR 下载中断 | `.part` | 从现有字节位置续传 |
| MD5 不匹配 | 日志与 MD5；坏 `.part` 删除 | 下一次 attempt 从零下载 |
| TAR 无法读取 | 已校验 `.part` 与 MD5 | 整体失败，保留现场，不写 marker |
| 解压失败 | 已校验 `.part` 与 MD5 | 整体失败，保留现场，不写 marker |
| 解压成功、marker 前被终止 | 可能已有部分/全部展开文件 | 重跑再次校验并覆盖解压，之后写 marker |
| marker 已存在 | marker | 直接跳过该分片 |
| PBS walltime 到期 | 已完成 marker 和未完成 `.part` | 重新提交相同作业即可恢复 |

## 6. 本地模拟测试

2026-12-07（SGT）执行：

```bash
bash reproductions/mmlandmarks/tests/test_download_shards.sh
```

测试全部通过：

1. 小型有效 TAR 完成下载、官方格式 MD5 校验、解压和 marker 写入。
2. 重新运行跳过已完成分片。
3. 已完整传输但尚未来得及校验的 `.part` 可直接复用，不会产生无效 Range 请求。
4. 使用本地伪aria2传输后，仍必须经过相同MD5、解压和marker门控。
5. 人工损坏的 `.part` 触发 MD5 不匹配，清理后第二次 attempt 成功。
6. 内容不是 TAR 但 MD5 匹配的文件被拒绝；不写 marker，并保留压缩包。
7. 两个并行 worker 中一个下载失败时，成功 shard 可提交 marker，但整体命令正确返回非零。
8. 构造完整的 15 个 Query marker 后，官方 manifest 与 marker 字段校验通过。

此外已通过 Bash 语法检查、Python 编译检查和 `git diff --check`。这些结果只验证下载器控制流，
不代表真实 DTU 网络传输、NSCC Scratch 性能、完整 496 分片或数据内容已经验证。

## 7. NSCC 目录映射

```text
科研记录：  ~/CVPR2027/cross-view-geolocalization-research/
运行目录：  ~/CVPR2027/paper4_MMLandmarks/
数据目录：  ~/scratch/datasets/MMLandmarks/
```

维护脚本由研究仓库显式部署到 `paper4_MMLandmarks/scripts/`。官方源码继续位于
`paper4_MMLandmarks/official/`，数据只进入 `DATA_ROOT`，不会在 Scratch 创建模型源码副本。

## 8. 尚待 NSCC 验证

- 新 URL 对所有 496 个 TAR 和 MD5 文件持续可用，而不只是已检查的 metadata/checkpoint。
- NSCC curl 版本是否支持 `--retry-all-errors`。
- 三路与六路并发对归档服务器和 Scratch 的实际吞吐差异；必须先执行小流量测速再选择。
- PBS 站点要求的 account/project、queue 和资源语法；模板故意不猜测这些值。
- 完整 marker 检查及 CSV 到文件的全量一致性检查。
