# Anomaly Transformer SMD 演示

本目录包含 AT 推理代码、`checkpoints/SMD_checkpoint.pth`（29.6 MB）、`anomaly_transformer_scaler.json` 和 `demo/at_smd_1000.csv.gz`。演示数据是 SMD 测试集第 15649–16648 行的连续 1000 条 38 维样本，`sample_index` 为 0–999，`source_index` 记录原始位置，`original_label` 仅供验收。推理请求只发送 `f01`–`f38`，不发送标签。完整 SMD 测试集不属于交付文件。

推理代码移植自 [THUML/Anomaly-Transformer](https://github.com/thuml/Anomaly-Transformer)，其 MIT 许可见 `ANOMALY_TRANSFORMER_LICENSE.txt`。本项目移除了原实现的硬编码 CUDA 调用，以支持本机 CPU 推理；检查点和标准化参数与 SMD 38 维配置配套使用。演示阈值取本次 1000 个分数的 99.5 百分位，因此结果只用于展示异常检测，不是故障概率、实时监控或未来预测。

在项目根目录运行：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\dev-model-server.ps1 -Service at
```

默认监听 `127.0.0.1:3001`。`scripts/dev-all.ps1` 会在本地启动 3000 端口的 Z-Score／SQL 服务和 3001 端口的 AT 服务；已有服务端口会保留。首次使用前，需要在 `apps/model-server/.venv` 安装 `requirements.txt`，并运行：

```powershell
.\apps\model-server\.venv\Scripts\python.exe .\scripts\setup_at_demo.py
.\apps\model-server\.venv\Scripts\python.exe .\apps\model-server\smoke_predict.py
```

建库脚本从 `deploy/windows/.env` 读取 MySQL 连接配置，创建物理库 `分布式数据库` 和 `at_timeseries_sample` 表，并在平台登记同名资源、`anomaly-transformer-smd` 模型和“分布式数据库 38维异常检测演示”任务（`AT-DEMO-38D-001`）。复用已有 ID，定向更新演示资源名称，保留历史执行、报告与计数。旧 `AT数据库` 保留。重复运行只补缺失样本；已有值与交付文件冲突即失败，不覆盖。报告存在平台库 `fault_report`，输入库不保存结果。

## 资产与许可

检查点为 29,578,490 字节，压缩样本为 108,612 字节，均随项目交付；完整 107 MB 测试集仍被忽略。`demo/assets.json` 记录样本来源与资产 SHA-256，文本摘要统一按 LF 计算。SMD 来源许可见 `SMD_LICENSE.txt`，AT 代码许可见 `ANOMALY_TRANSFORMER_LICENSE.txt`。检查点和标准化参数沿用本机项目已有文件，已验证加载和推理；未独立复现训练，也未取得额外的权重来源或授权证明，代码许可不能替代该证明。

```powershell
.\apps\model-server\.venv\Scripts\python.exe .\scripts\verify_at_assets.py
```

## 页面与执行

登录故障预测任务配置，点击已有演示任务的“立即执行”。选择 AT 时只允许资源“分布式数据库”，固定指标 `AT_38D`，仅手动执行。普通指标和定时控件保持显示并置灰，不增加说明；切回普通模型时保留草稿。页面持续查询各执行 ID 至成功或失败，无三分钟截止，并支持多个执行并行刷新。

后端按 `sample_index` 顺序验证恰好 1000×38、索引连续、数值有限，再发送特征；不查询原始标签。`/predict` 增加完整 `scores` 与 `scoreThreshold` 字段，保留原 Z-Score 响应兼容性。AT 服务不可用、样本缺失或响应不一致时记录失败，不生成成功报告。AT 执行超过 10 分钟会失败，迟到完成不能改回成功。

每次成功执行在平台保存一份报告，包括零异常情形；报告关联执行记录并保存版本、最高分数、阈值、全部异常点与完整分数走势。重复完成不会增加报告。异常条件为分数 ≥ 阈值，默认阈值是本批 99.5 百分位（`AT_ANOMALY_RATIO=0.005`）。检测点数不能作为准确率。

详情展示分数曲线、阈值、异常样本位置和模拟时间轴。风险为“未评估”；置信度显示“未提供（模型输出为异常分数）”，数值字段保持 null。

## 运行和验证

构建后端 Jar 后，可运行 `scripts/restart-at-demo.ps1` 重启 API 8080 和 AT 3001，保留 3000 和前端进程，日志写入 `.runtime-logs/`。

```powershell
.\apps\model-server\.venv\Scripts\python.exe .\apps\model-server\smoke_predict.py --invalid-dimension
node .\scripts\test-at-task-ui.mjs
```

`scripts/verify_at_worker.py` 验证真实后台执行与落库，每次新增一条明确命名的人工验收执行和报告，不修改输入样本。登录态接口可用 `scripts/verify_at_demo.py --credentials <本地凭据JSON>` 验收；JSON 字段为 `username`、`password`，不要提交凭据。后台脚本不替代登录态接口和页面验收。证据和待验收项见 [2026-11-27 验证记录](../../docs/testing/at-demo-verification-2026-11-27.md)。
