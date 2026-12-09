# MMLandmarks 相关研究索引

当前阶段是官方资源审查与 Baseline 部署准备，不是方法设计或机制结论阶段。

## 当前决策

- 复现可行性：**CONDITIONAL GO**。
- 官方代码、数据归档和 checkpoint 已公开。
- 本地已完成静态审查、下载器和Metadata关系规则的轻量检查。
- NSCC已报告496/496分片、零partial、checkpoint完成及`CLIP_DOWNLOAD_OK`；完整CSV到文件验证仍待用修复后的脚本重跑。
- DataLoader、MMCLIP forward、checkpoint评估和训练仍需在NSCC验证。
- GeoBridge × MMLandmarks 的监督迁移问题仍是候选研究问题，不是已确认 Limitation。

## 文档

- [`00_reproduction_feasibility_audit.md`](00_reproduction_feasibility_audit.md)：官方论文、代码、数据、许可证、checkpoint、Table 6 和阻塞项审查。
- [`01_cross_paper_supervision_question.md`](01_cross_paper_supervision_question.md)：跨论文证据、竞争假设、首轮 Baseline 实验边界与停止条件。
- [`02_data_download_engineering.md`](02_data_download_engineering.md)：官方分片下载脚本缺陷、兼容实现、恢复语义、PBS 模板与本地模拟测试。
- [`03_download_performance_benchmark.md`](03_download_performance_benchmark.md)：NSCC 小流量测速协议、指标、并发保护和正式下载配置选择规则。
- [`04_outdoor_subset_validation.md`](04_outdoor_subset_validation.md)：Ground outdoor子集的官方代码语义、NSCC实际证据、验证器误报原因与修复边界。
- [`../../reproductions/mmlandmarks/README.md`](../../reproductions/mmlandmarks/README.md)：NSCC 部署、下载、检查、Smoke Test、评估和训练入口。

## 证据边界

本文档中的论文数值均标为论文报告证据。只有在 NSCC 保存命令、环境、配置、checkpoint 身份、样本数、日志和结果后，才能提升为本项目复现证据。
