# MySQL SQL 性能优化执行引擎

## 第一版范围

平台沿用现有性能优化任务、建议 CRUD 和页面，仅把“立即执行”接入真实的异步执行链路：

```text
PENDING -> RUNNING -> SUCCESS / FAILED
```

第一版目标数据库为 MySQL，采集源是平台自己的 `opt_sql_sample` 种子样本。每次执行会从样本表读取启用记录，复制到 `opt_sql_capture_record` 形成不可变采集快照，再解析 MySQL `EXPLAIN` JSON、运行规则诊断并生成 `opt_report`。当前不会连接业务数据库，也不会执行采集 SQL。

## 诊断链路

1. `SeededSqlCaptureProvider` 按 `DB_RESOURCE` 和目标 ID 读取启用样本，确保同一执行不会重复采集。
2. `MysqlExplainParser` 提取 `access_type`、扫描行数、返回行数、候选索引、命中索引、临时表和文件排序等字段。
3. `MysqlRuleDiagnosticEngine` 生成固定版本的证据：`FULL_SCAN`、`INDEX_NOT_USED`、`SCAN_AMPLIFICATION`、`TEMP_TABLE`、`FILESORT`、`SELECT_STAR`、`DEEP_PAGINATION`、`FUNCTION_ON_INDEX_COLUMN`、`SLOW_QUERY`。
4. `QwenOptimizationModelClient` 将 SQL、执行计划、DDL 和规则证据发送到 BentoML `/api/v1/sql/optimize`。模型只生成候选 SQL、索引方向和说明。
5. 模型不可用时仍写入规则诊断报告，`model_status=FAILED` 或 `SKIPPED`，不会伪造候选 SQL。
6. 前端详情页展示 SQL 指纹、执行计划、慢 SQL 指标、规则证据、候选 SQL、索引建议和模型状态。

## 数据表

- `opt_sql_sample`：可重复使用的样本输入，`data.sql` 已预置全表扫描、组合索引命中、深分页三条 MySQL 样本。
- `opt_sql_capture_record`：每次任务执行的采集快照，保存指标、执行计划、DDL、采集状态和时间。
- `opt_report`：现有建议表，新增采集记录 ID、诊断编码、证据 JSON、候选 SQL、模型状态和校验状态。

## 安全边界

规则引擎负责事实判断，模型不能改写规则证据或任务状态。Java 和 Python 两端都会拒绝 `ALTER`、`DROP`、`UPDATE`、`DELETE`、`INSERT` 等写操作以及多语句候选。候选 SQL 只供人工确认，系统不会自动执行任何 `ALTER TABLE`、`DROP`、`UPDATE`、`DELETE` 或 `INSERT`。

## 配置

```yaml
ai:
  engine:
    sql-optimization:
      enabled: false
      base-url: http://127.0.0.1:3000
      connect-timeout: 3s
      read-timeout: 30s
      model-code: Qwen/Qwen2.5-Coder-3B-Instruct
```

`enabled=false` 时仍可运行采集和规则诊断。启用 Qwen 时，同时启动模型服务并设置 `enabled=true`。生产环境应将 BentoML 放在受控网络中，并按显存容量安排串行加载。

## 后续接入真实 MySQL

新增实现 `SqlCaptureProvider`，从 `performance_schema`、慢查询日志或受控只读账号读取 SQL 和 `EXPLAIN FORMAT=JSON`，复用现有快照、规则、模型和报告链路即可。接入前需增加脱敏、采样窗口、账号权限、超时和限流配置。
