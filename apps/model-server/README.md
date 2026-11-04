# BentoML 模型服务

本目录提供两个接口：

- `POST /predict`：保留的时间序列 Z-Score 故障预测通信验证接口。
- `POST /api/v1/sql/optimize`：Qwen2.5-Coder SQL 优化建议接口。

## 启动

```powershell
cd D:\xinchuang-diagnosis-platform\apps\model-server
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m bentoml serve service:TimeSeriesAnomalyService --port 3000
```

BentoML 会按源码导入 `service:TimeSeriesAnomalyService`，无需先构建 Bento。启动命令使用 `python -m bentoml serve --help` 已验证。

默认情况下 SQL 模型不会加载，调用 SQL 接口会返回 `model_disabled`，这允许平台在没有 GPU 或模型权重时仍运行规则诊断。启用本地 Qwen 前设置：

```powershell
$env:SQL_ENGINE_USE_LOCAL_MODEL = "1"
$env:SQL_ENGINE_DISABLE_TORCHVISION = "1" # Windows 文本模型环境建议设置
```

首次调用 SQL 接口会懒加载 `Qwen/Qwen2.5-Coder-3B-Instruct`。GPU 环境优先使用 4-bit `bitsandbytes`；无法使用量化时回退到 half precision，CPU 环境使用 float32。权重需要提前由 Hugging Face 缓存或配置可访问的模型仓库。

## SQL 接口约束

请求字段包括 `requestId`、`sql`、`explain`、`schemaDdl`、`indexes`、`evidence` 和 `constraints`。返回候选 SQL、风险、理由、置信度和校验结果。服务只接受 `SELECT`/`WITH` 候选语句，并使用 SQLGlot 做解析和只读校验；多语句、写操作和危险关键字会被拒绝。

Qwen 只生成建议，不执行候选 SQL，也不会修改目标数据库。Spring Boot 会保存原始输入、规则证据和模型输出，以便人工确认。

## 直接验证

```powershell
$body = @{
  requestId = "sql-direct-test"
  sql = "SELECT * FROM orders WHERE tenant_id = ? ORDER BY created_at DESC LIMIT 50"
  explain = '{"access_type":"ALL","rows_examined_per_scan":100000,"rows_sent":50}'
  schemaDdl = 'CREATE TABLE orders (id BIGINT, tenant_id BIGINT, created_at DATETIME, PRIMARY KEY (id));'
  evidence = @(@{diagnosisCode="FULL_SCAN";level="HIGH"})
  constraints = @("只读 SQL；不得执行任何变更")
} | ConvertTo-Json -Depth 8
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:3000/api/v1/sql/optimize -ContentType application/json -Body $body
```

没有启用模型时，响应中的 `errorCode` 为 `model_disabled`，这是预期降级行为。
