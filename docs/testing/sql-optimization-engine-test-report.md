# SQL 优化引擎测试报告

验证日期：2026-11-04

## 已通过

- Python 模型服务：`python -m unittest discover -s tests -v`，4/4 通过。
- Java 编排降级链路：`PerformanceOptimizationExecutionOrchestratorTest` 通过，确认 Qwen 不可用时仍保存规则报告并完成执行。
- BentoML CLI：`python -m bentoml serve --help` 可用，源码服务入口为 `service:TimeSeriesAnomalyService`。
- 现有 Java 后端全量测试：已通过。
- 前端构建：已通过。

## 覆盖范围

- 保留 `/predict` 时间序列接口契约。
- `/api/v1/sql/optimize` 请求字段映射、请求 ID 和规则证据透传。
- SQLGlot 只读校验和写候选拒绝。
- MySQL EXPLAIN JSON 解析和规则证据生成。
- 采集快照、规则报告和模型失败降级。
- 前端报告详情展示执行计划、证据和模型状态。

## 当前限制

- 第一版样本采集来自 `opt_sql_sample`，未连接外部业务 MySQL。
- 本机未加载 Qwen 权重，因此未执行真实 GPU 推理；模型服务默认关闭，启用后需在有权重的环境验证延迟和显存。
- 候选 SQL 不自动执行，人工确认后仍需由运维流程在变更窗口实施。
