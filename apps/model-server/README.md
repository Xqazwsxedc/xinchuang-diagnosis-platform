# BentoML 模型服务

本目录提供两个接口：

- `POST /predict`：保留的时间序列 Z-Score 故障预测通信验证接口。
- `POST /api/v1/sql/optimize`：Qwen2.5-Coder SQL 优化建议接口。

以上服务保留在 3000 端口。另有独立的 3001 端口 AT `/predict` 服务，用于 SMD 38 维样本异常检测；数据初始化、检查点、许可和验收见 [AT 演示说明](AT_DEMO.md)。

## 启动

```powershell
cd D:\xinchuang-diagnosis-platform\apps\model-server
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m bentoml serve service:TimeSeriesAnomalyService --host 127.0.0.1 --port 3000 --timeout 300
```

BentoML 会按源码导入 `service:TimeSeriesAnomalyService`，无需先构建 Bento。启动命令使用 `python -m bentoml serve --help` 已验证。

平台先调用本地 Qwen，要求模型返回中文分析、中文建议和候选 SQL。通过只读、单语句和解析校验的候选会直接返回；业务语义问题写入 `warnings`。只有模型服务不可用、加载或推理失败，或候选违反安全校验时，才保存规则诊断并降级。启动模型前设置：

```powershell
$env:SQL_ENGINE_USE_LOCAL_MODEL = "1"
$env:SQL_ENGINE_DISABLE_TORCHVISION = "1" # Windows 文本模型环境建议设置
```

首次调用 SQL 接口会懒加载 `Qwen/Qwen2.5-Coder-3B-Instruct`。GPU 环境使用 NF4 4-bit 量化、双重量化、float16 计算与 eager attention；无法使用量化时回退到 half precision，CPU 环境使用 float32。生成时不对重复 token 施加惩罚，避免 SQL 中的重复数字受到影响。权重需要提前由 Hugging Face 缓存或配置可访问的模型仓库。

## SQL 接口约束

请求字段包括 `requestId`、`sql`、`explain`、`schemaDdl`、`indexes`、`evidence` 和 `constraints`。返回候选 SQL、风险、理由、置信度和校验结果。服务只接受 `SELECT`/`WITH` 候选语句，并使用 SQLGlot 做解析和只读校验；多语句、写操作和危险关键字会被拒绝。

Qwen 只生成建议，不执行候选 SQL，也不会修改目标数据库。Spring Boot 会保存原始输入、规则证据和模型输出，以便人工确认。

当前阶段允许 SQL 保持不变，由 Qwen 分析采集样本并提出建议；保留原 SQL 不能被解释为完成了性能优化。`SUCCESS_NO_CHANGE` 表示模型建议已生成、SQL 保持不变。没有真实数据库时，执行计划及耗时均为预置样本，不能据此声称取得了实测提速。

提示词统一把输入整理为 `task`（目标、方言、允许动作和约束）、`query`（原 SQL 及业务条件）、`schema`（DDL 和已有索引）、`evidence`（EXPLAIN、规则、采集指标和已确认事实）。未提供的信息保留为空，不把预置的期望 SQL 当作答案传给模型。

JSON 格式的 EXPLAIN 会解码为对象再交给模型，已有索引优先从完整 DDL 提取，允许动作统一名称。输入另列出已解析的索引名称，以及计划访问方式和实际命中索引，帮助模型区分已有索引、候选索引与实际命中索引。输出要求放在输入之后，仅提供空字段结构，不放置“证据不足、保留查询”等带结论的默认答案，减少模型照抄模板；证据要求使用中文短句，不复制规则对象。未线上实测的限制由模型说明，不应直接等同于无法提出候选建议。

模型优先返回三个核心 JSON 字段：`analysis`、`recommendation`、`artifacts`；验证、风险和假设等附加字段仅在有具体新信息时补充，不要求重复填充。索引任务提示名称占用及列顺序检查，游标分页任务提示下一页的 ASC/DESC 严格比较及多列字典序，投影任务提示保留全部业务列及描述实际减少的成本。这些都是给模型的通用指引，不是输出后的硬校验或自动改写。

`artifacts.candidateSql` 只放完整只读 SQL，`indexDdls` 只放完整 CREATE INDEX 数组，无需索引则为空数组，`requiredParameters` 列出新增参数名。可选的验证方法、预期信号、风险和假设仍合并到现有 `reasoning` 展示，DDL 保存到 `indexSuggestion`，无需新增数据库字段。兼容此前完整 JSON、代码围栏、camelCase/snake_case 字段及旧 `ANALYSIS:`、`RECOMMENDATION:`、`ACTION:`、`INDEX:`、`SQL:` 文本格式。

两个调用路径的生成上限均为 768 token。只读、单语句和解析校验仍拦截不安全候选；分析不完整、事实冲突或业务语义差异仅记录为 `warnings`，不会为此重试或替换模型候选。模型自报置信度仅供参考；提示词、解析测试通过不代表已经证明真实查询提速。

## 直接验证

```powershell
$body = @{
  requestId = "sql-direct-test"
  sql = "SELECT * FROM orders WHERE tenant_id = ? ORDER BY created_at DESC LIMIT 50"
  explain = '{"access_type":"ALL","rows_examined_per_scan":100000,"rows_sent":50}'
  schemaDdl = 'CREATE TABLE orders (id BIGINT, tenant_id BIGINT, created_at DATETIME, PRIMARY KEY (id));'
  evidence = @(@{diagnosisCode="FULL_SCAN";level="HIGH"})
  constraints = @("只读 SQL；不得执行任何变更")
}
$body = @{ request = $body } | ConvertTo-Json -Depth 8
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:3000/api/v1/sql/optimize -ContentType application/json -Body $body
```

模型服务不可用时，响应中的 `errorCode` 为 `model_disabled`，平台会记录明确的降级状态并保留规则诊断证据。单次推理超时设为 300 秒，适配低显存设备的首次加载与生成。
