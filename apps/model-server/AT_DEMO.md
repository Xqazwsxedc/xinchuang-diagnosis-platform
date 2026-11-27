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

建库脚本从 `deploy/windows/.env` 读取现有 MySQL 连接配置，创建物理库 `AT数据库` 和样本表，并在平台登记同名资源、AT 模型和可立即执行的任务。重复运行只补齐缺失行，不替换已有样本或执行结果。预警报告存在平台库 `fault_report`，AT 库只存输入样本。
