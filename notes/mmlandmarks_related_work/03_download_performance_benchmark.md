# MMLandmarks NSCC 数据下载性能测试协议

## 1. 目的与边界

已观察到 NSCC 从 DTU 下载官方 checkpoint 的平均速度约为 685 KB/s。该数值是一次实际传输的
运行观察，不自动等价于 TAR 分片速度，也不足以决定正式并发数。本模块仅比较下载工程配置，
不修改官方模型、Loss、训练或评估代码。

实际 DTU 测速只在 NSCC CPU PBS 作业中执行。本地只使用回环 HTTP 服务和小型伪造内容检查
统计与文件清理逻辑。

## 2. 默认测试矩阵

| 模式 | 远端对象 | 默认流量上限 | 目的 |
| --- | --- | ---: | --- |
| curl 单连接 | Query/Satellite shard 000 | 8 MiB Range | 单连接基线 |
| curl 3分片并行 | shard 001–003 | 3 × 8 MiB | 温和并发吞吐 |
| curl 6分片并行 | shard 004–009 | 6 × 8 MiB | 较高并发的边际收益与失败率 |
| aria2 4连接 | Query/Text shard 000 | 完整小分片，官方约7 MiB | 单分片多连接能力 |

curl 使用 `Range: bytes=0-(N-1)`、`--max-filesize N` 和超时三重边界。HTTP 206、精确
`Content-Range` 及实际字节数必须同时成立。这样服务器若忽略 Range 并返回完整大文件，curl
会因 Content-Length 超限而停止。
三个curl模式使用不同shard，避免为了测速重复拉取同一字节区间。

aria2 不对大型 Satellite TAR 做有风险的“部分多连接”测试。脚本先对官方 Query/Text 小分片
执行1字节 Range探测，从 `Content-Range` 获取完整大小；只有 Range 有效且总大小不超过64 MiB
才允许aria2下载一次完整小分片。所有临时样本只写入
`$DATA_ROOT/.mml-download/benchmark-samples/`，完成后删除；paper4的`OUTPUT_ROOT`只保留日志和指标。

## 3. 记录指标

每次传输写入 `transfers.csv`：

- backend、连接数、URL和返回码；
- HTTP状态与Range支持；
- 实收字节、耗时、单传输速度；
- 成功状态与错误信息。

`report.json` 进一步记录每种模式的总吞吐、失败数、失败率以及按447 GiB粗略外推的天数。
该天数只用于工程规划，不能替代完整下载观测。

## 4. 配置选择规则

选择规则优先稳定性，不默认采用最大并发：

1. 只有零失败且确认Range的模式可以入选。
2. 三分片curl必须比单连接至少快15%。
3. 六分片curl必须比稳定的三分片至少快20%，否则保留三分片。
4. aria2必须比最佳稳定curl至少快20%；若入选，正式下载采用一个shard配多个连接，避免
   `并行shard数 × 每shard连接数` 放大服务器负载。
5. 没有稳定模式时输出 `manual_review`，不得依据不完整测试直接开始447 GB下载。

生成的 `recommended.env` 只包含：

```text
MML_TRANSFER_BACKEND
MML_PARALLEL
MML_ARIA2_CONNECTIONS
```

正式下载器对curl shard并发设为最多6，对aria2总连接数设为最多8。无测速结果时使用保守的
curl三分片，而不是六分片。

## 5. NSCC命令

```bash
cd "$HOME/CVPR2027/paper4_MMLandmarks"
export PAPER4_ROOT="$PWD"
export OUTPUT_ROOT="$PAPER4_ROOT/outputs"

export DATA_ROOT="$HOME/scratch/datasets/MMLandmarks"

qsub -v PAPER4_ROOT="$PAPER4_ROOT",OUTPUT_ROOT="$OUTPUT_ROOT",DATA_ROOT="$DATA_ROOT",MML_BENCH_SAMPLE_BYTES=8388608,MML_BENCH_ARIA2_CONNECTIONS=4 \
  scripts/benchmark_mmlandmarks_download.pbs
```

不要同时提交多份测速作业。先检查 `report.json` 和错误日志，再决定是否载入
`recommended.env`。如果NSCC没有aria2，脚本会将该模式记录为不可用，curl三种模式仍可完成。

## 6. 尚待验证

- DTU对Query/Satellite和Query/Text对象的Range实际响应。
- NSCC计算节点到DTU的速度是否与登录节点或checkpoint传输一致。
- aria2是否在DTU端真正建立预期连接数，以及多连接是否产生稳定收益。
- 不同时段的带宽波动。必要时可在不同时间重复一次，但不应高频运行或提高连接上限。

## 7. 本地轻量验证

2026-12-07（SGT）使用仅监听 `127.0.0.1` 的临时HTTP Range服务完成测试：

```bash
python3 reproductions/mmlandmarks/tests/test_download_benchmark.py
```

已验证单连接、三并发、六并发的字节数、HTTP 206、Content-Range、失败率、聚合吞吐、
JSON/CSV输出、推荐配置生成以及样本清理；另用故意忽略Range的本地端点确认curl会拒绝该响应，
不会把它误记为成功样本。aria2正式网络行为没有在本地伪装成已验证；本地下载器
测试只用伪aria2确认它仍经过MD5、TAR和marker门控，真实多连接效果留给NSCC。

aria2参数语义以[官方aria2c手册](https://aria2.github.io/manual/en/html/aria2c.html)为准；其中
`--split`控制连接数，`--max-connection-per-server`限制单服务器连接，`--min-split-size`决定
是否实际拆分小文件。
