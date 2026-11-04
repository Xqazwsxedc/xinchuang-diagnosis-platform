# MySQL 性能优化执行引擎实施计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 在保留现有性能优化 CRUD 的前提下，为项目接入真实 SQL 样本采集、MySQL 规则诊断和本地 Qwen2.5-Coder 建议生成链路。

**Architecture:** 复用 `sql-generation-optimization-mvp` 中已经验证的 Qwen2.5-Coder 3B 本地推理、4-bit 懒加载、`sqlglot` 只读校验、候选排序和上下文裁剪能力，但将其迁移为 `apps/model-server` 的 SQL 优化 API。保留现有 BentoML Z-Score `/predict` 服务，在同一模型服务中增加 SQL 优化 endpoint。Spring Boot 负责任务状态、样本快照、MySQL 执行计划解析、规则诊断、报告落库和权限；Qwen 只负责根据结构化证据生成候选 SQL 和自然语言建议。

**Tech Stack:** Spring Boot 3.3.5、Java 17、MyBatis-Plus 3.5.9、MySQL 8.x、BentoML 1.4+、Python 3.12、PyTorch/Transformers、Qwen2.5-Coder-3B-Instruct、SQLGlot、Vue 3、TypeScript。

## Global Constraints

- 复用现有 `ai_task`、`task_exec_record`、`opt_report`、`ai_model` 和性能优化页面，不新增平行任务 CRUD。
- 第一版采集源为 `opt_sql_sample` 中的 `SEEDED` 样本，采集过程必须生成不可变 `opt_sql_capture_record` 快照。
- 第一版只支持 `DB_RESOURCE` 目标；`BUSINESS_SYSTEM` 不进入真实执行链路。
- 规则引擎判定事实，Qwen 只生成说明和候选 SQL；模型不可改变规则证据或任务状态。
- 任何模型生成的 SQL 只保存和展示，不连接目标业务库执行，不执行 `ALTER`、`DROP`、`UPDATE`、`DELETE`、`INSERT`。
- Qwen 服务不可用时，规则诊断仍必须生成 `opt_report`；模型失败不能让已完成采集的数据丢失。
- 保留现有 BentoML `/predict` 时序异常检测接口，不破坏故障预测模块。
- 每个任务完成一个可运行、可测试的增量，并单独提交 Git commit。

---

## 复用评估结论

`C:\Users\85405\Desktop\sql-generation-optimization-mvp` 中以下能力可直接迁移后复用：

- `backend/sql_engine/model_manager.py`：真实 Qwen2.5-Coder-3B-Instruct 加载、4-bit 量化、懒加载、GPU 锁和 CPU fallback。
- `backend/sql_engine/validators.py`：Markdown 清洗、只读 SQL 检查和危险关键字检测。
- `backend/sql_engine/candidate_ranker.py`：`sqlglot` 解析、单语句校验、候选去重、结构保持和静态排序。
- `backend/sql_engine/context_builder.py`：Schema、索引、EXPLAIN 的有界上下文拼装。
- `backend/sql_engine/engine.py`：优化提示词、候选重试和 SQL 差异说明的实现思路。
- `backend/bentoml_service.py`：BentoML API 组织方式和模型错误契约。
- `backend/tests/`：作为 Python SQL 引擎迁移后的回归测试来源；当前 MVP 已验证 100 个测试通过。

不能直接复制的部分：

- MVP 的 `/api/v1/sql/optimize` 请求是交互式单 SQL 输入，不包含平台任务、采集快照、诊断规则和报告 ID。
- MVP 的 `plan` 只是候选 SQL 的展示摘要，不能替代 MySQL `EXPLAIN FORMAT=JSON`。
- MVP 的 FastAPI/BentoML 双入口不应替换目标平台现有 `/predict` 服务。
- MVP 的通用 `SqlResponse` 需要改造成性能优化报告所需的结构化模型输出契约。
- MVP 的 DuckDB 语义和性能验证只能作为离线测试，不能被写成 MySQL 真实性能结论。

---

### Task 1: 建立目标项目基线和模型服务迁移骨架

**Files:**
- Create: `apps/model-server/sql_engine/__init__.py`
- Create: `apps/model-server/sql_engine/model_manager.py`
- Create: `apps/model-server/sql_engine/contracts.py`
- Create: `apps/model-server/sql_engine/validators.py`
- Create: `apps/model-server/sql_engine/candidate_ranker.py`
- Create: `apps/model-server/sql_engine/context_builder.py`
- Modify: `apps/model-server/requirements.txt`
- Modify: `apps/model-server/README.md`
- Test: `apps/model-server/tests/test_sql_engine_migration.py`

**Interfaces:**
- `QwenSqlOptimizationEngine.optimize(request: SqlOptimizationRequest) -> SqlOptimizationResponse`
- `SqlOptimizationRequest` 字段：`request_id`、`model_code`、`contract_version`、`dialect`、`schema_ddl`、`indexes`、`sql`、`explain`、`evidence`、`constraints`、`max_tokens`。
- `SqlOptimizationResponse` 字段：`contract_version`、`request_id`、`model_code`、`model_version`、`summary`、`candidate_sql`、`index_suggestion`、`risk`、`reasoning`、`confidence`、`validation`、`model_status`。

- [ ] **Step 1: 记录基线状态**

运行：

```powershell
Set-Location D:\xinchuang-diagnosis-platform
Get-ChildItem apps\model-server
Set-Location apps\api-server
$env:JAVA_HOME='C:\Program Files\Eclipse Adoptium\jdk-17.0.19.10-hotspot'
& C:\Users\85405\tools\apache-maven-3.9.9\bin\mvn.cmd test -q
```

预期：现有 Java 测试通过；`apps/model-server/service.py` 仍只包含 Z-Score 服务。

- [ ] **Step 2: 为迁移后的纯 Python 引擎写失败测试**

测试必须覆盖：请求 ID 和契约版本原样回传、模型输出为写语句时拒绝、模型不可用时返回结构化错误、EXPLAIN 和证据进入 prompt。测试使用 fake model manager，不下载模型。

- [ ] **Step 3: 从 MVP 迁移纯 Python 核心并改名**

迁移 `model_manager.py`、`validators.py`、`candidate_ranker.py`、`context_builder.py` 的已验证逻辑；移除生成 SQL 的代码路径，只保留优化路径；所有公共错误信息和新类的字段名统一为 snake_case Python 内部字段，BentoML JSON 使用 camelCase。

- [ ] **Step 4: 增加依赖并保留可选 GPU 依赖**

`requirements.txt` 保留 `bentoml>=1.4,<2`、`pydantic>=2.10,<3`，增加 `sqlglot>=26,<31`；将 `torch`、`transformers`、`accelerate`、`bitsandbytes` 作为模型运行环境依赖说明，Windows 无法安装 `bitsandbytes` 时沿用 MVP 的 half precision fallback。

- [ ] **Step 5: 运行迁移单元测试并提交**

运行：

```powershell
Set-Location D:\xinchuang-diagnosis-platform\apps\model-server
python -m unittest discover -s tests -v
```

预期：迁移测试通过，且不需要加载真实模型。

提交：

```powershell
git add apps/model-server
 git commit -m "feat: migrate qwen sql optimization core"
```

---

### Task 2: 扩展 BentoML 服务并保持现有 `/predict`

**Files:**
- Modify: `apps/model-server/service.py`
- Modify: `apps/model-server/requirements.txt`
- Modify: `apps/model-server/README.md`
- Test: `apps/model-server/tests/test_service_contract.py`

**Interfaces:**
- 保留现有 `POST /predict` 的 `TimeSeriesRequest -> TimeSeriesResponse`。
- 增加 `POST /api/v1/sql/optimize`：`SqlOptimizationRequest -> SqlOptimizationResponse`。
- 失败响应至少包含 `requestId`、`errorCode`、`errorStage`、`modelRequired`，不能返回模板 SQL。

- [ ] **Step 1: 写服务契约测试**

使用 BentoML 服务类的直接方法或测试 client，验证：

1. 时序 `/predict` 的请求/响应字段不变。
2. SQL 优化请求能把结构化证据传给优化引擎。
3. 写操作候选 SQL 被拒绝。
4. Qwen 未启用或加载失败时不会返回伪造优化结果。

- [ ] **Step 2: 在现有服务类中增加 SQL API**

保留 `TimeSeriesAnomalyService` 类和 `@bentoml.api`，新增 SQL 优化服务 API；不删除或重命名 `/predict`。SQL API 使用独立的 Pydantic 请求/响应模型，并将 MVP `SqlEngine.optimize` 的结果映射为新响应契约。

- [ ] **Step 3: 增加 BentoML 路由和错误映射**

路由固定为 `/api/v1/sql/optimize`。模型不可用、候选校验失败、超时分别映射到 `model_unavailable`、`candidate_rejected`、`model_inference_failed`；响应中保留 `requestId` 以便 Java 端防止串单。

- [ ] **Step 4: 本地契约测试和提交**

运行：

```powershell
Set-Location D:\xinchuang-diagnosis-platform\apps\model-server
python -m unittest discover -s tests -v
```

预期：时序服务和 SQL 服务契约测试全部通过。

提交：

```powershell
git add apps/model-server
 git commit -m "feat: expose qwen sql optimization bento api"
```

---

### Task 3: 增加 SQL 样本源和执行快照表

**Files:**
- Modify: `apps/api-server/src/main/resources/schema.sql`
- Modify: `apps/api-server/src/main/resources/data.sql`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/entity/OptimizationSqlSample.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/entity/OptimizationSqlCaptureRecord.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/mapper/OptimizationSqlSampleMapper.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/mapper/OptimizationSqlCaptureRecordMapper.java`
- Test: `apps/api-server/src/test/java/com/xinchuang/diagnosis/ai/optimization/OptimizationSqlSchemaContractTest.java`

**Interfaces:**
- `OptimizationSqlSampleMapper.selectEnabledByTarget(String targetType, Long targetId, LocalDateTime start, LocalDateTime end)`。
- `OptimizationSqlCaptureRecordMapper.findByExecutionAndSample(Long executionId, Long sampleId)`。
- 快照唯一键：`(execution_id, sample_id)`。

- [ ] **Step 1: 写表结构契约测试**

测试读取 `schema.sql`，断言包含 `opt_sql_sample`、`opt_sql_capture_record`、目标索引、逻辑删除字段和快照唯一键；测试 `data.sql` 至少包含全表扫描、索引未命中、文件排序和正常索引样本。

- [ ] **Step 2: 写 MySQL DDL 和种子数据**

样本表保存 `sql_text`、`sql_fingerprint`、`avg_query_time_ms`、`max_query_time_ms`、`rows_examined`、`rows_sent`、`exec_count`、`explain_json`、`schema_context_json`、`source_type`、窗口时间和 `enabled`。快照表保存执行 ID、任务 ID、样本 ID、完整输入快照、采集状态、时间和失败原因。

- [ ] **Step 3: 实现 Entity/Mapper**

沿用 `BaseEntity`、MyBatis-Plus 逻辑删除和现有命名映射；Mapper 只负责样本筛选、快照查询和幂等检查，不在 Mapper 中实现诊断逻辑。

- [ ] **Step 4: 运行后端定向测试并提交**

运行：

```powershell
Set-Location D:\xinchuang-diagnosis-platform\apps\api-server
$env:JAVA_HOME='C:\Program Files\Eclipse Adoptium\jdk-17.0.19.10-hotspot'
& C:\Users\85405\tools\apache-maven-3.9.9\bin\mvn.cmd test -q -Dtest=OptimizationSqlSchemaContractTest
```

提交：

```powershell
git add apps/api-server/src/main/resources apps/api-server/src/main/java/com/xinchuang/diagnosis/ai
 git commit -m "feat: add sql optimization sample snapshots"
```

---

### Task 4: 实现 MySQL 采集快照、EXPLAIN 解析和规则诊断

**Files:**
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/SqlCaptureProvider.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/SeededSqlCaptureProvider.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/MysqlExplainParser.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/MysqlRuleDiagnosticEngine.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/OptimizationEvidence.java`
- Test: `apps/api-server/src/test/java/com/xinchuang/diagnosis/ai/optimization/MysqlExplainParserTest.java`
- Test: `apps/api-server/src/test/java/com/xinchuang/diagnosis/ai/optimization/MysqlRuleDiagnosticEngineTest.java`

**Interfaces:**
- `List<OptimizationSqlCaptureRecord> SqlCaptureProvider.capture(AiTask task, TaskExecRecord execution)`。
- `MysqlExplainSummary MysqlExplainParser.parse(String explainJson)`。
- `List<OptimizationEvidence> MysqlRuleDiagnosticEngine.diagnose(OptimizationSqlCaptureRecord capture, MysqlExplainSummary plan, OptimizationThresholds thresholds)`。

- [ ] **Step 1: 为每条规则写失败测试**

测试输入使用固定 JSON，分别覆盖 `FULL_SCAN`、`INDEX_NOT_USED`、`SCAN_AMPLIFICATION`、`TEMP_TABLE`、`FILESORT`、`SELECT_STAR`、`DEEP_PAGINATION`、`FUNCTION_ON_INDEX_COLUMN`、`SLOW_QUERY`，并增加正常走索引的反例。

- [ ] **Step 2: 实现 EXPLAIN JSON 解析**

只提取规则需要的字段：访问类型、表名、估算扫描行数、实际返回行数、`possible_keys`、`key`、`using_temporary`、`using_filesort` 和嵌套子查询节点。缺失字段返回空值并记录解析警告，不抛出未脱敏的原始 SQL。

- [ ] **Step 3: 实现 Seeded provider**

按 `DB_RESOURCE`、目标 ID、启用状态和任务窗口筛选样本；每次执行插入快照前检查 `(execution_id, sample_id)` 是否存在。无样本时返回明确的 `NO_SQL_SAMPLE` 错误；单条样本异常只标记该快照失败。

- [ ] **Step 4: 实现规则诊断**

规则输出固定诊断编码、等级、证据路径、证据值、建议方向和版本；规则输出序列化为 `evidence_json`，供报告和 Qwen prompt 同时使用。

- [ ] **Step 5: 运行规则测试并提交**

运行：

```powershell
Set-Location D:\xinchuang-diagnosis-platform\apps\api-server
$env:JAVA_HOME='C:\Program Files\Eclipse Adoptium\jdk-17.0.19.10-hotspot'
& C:\Users\85405\tools\apache-maven-3.9.9\bin\mvn.cmd test -q -Dtest=MysqlExplainParserTest,MysqlRuleDiagnosticEngineTest
```

提交：

```powershell
git add apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization apps/api-server/src/test/java/com/xinchuang/diagnosis/ai/optimization
 git commit -m "feat: add mysql explain rules and capture provider"
```

---

### Task 5: 扩展 `opt_report` 并实现 Qwen Java 客户端

**Files:**
- Modify: `apps/api-server/src/main/resources/schema.sql`
- Modify: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/entity/OptimizationReport.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/OptimizationModelClient.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/QwenOptimizationModelClient.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/SqlOptimizationModelRequest.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/SqlOptimizationModelResponse.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/SqlModelProperties.java`
- Test: `apps/api-server/src/test/java/com/xinchuang/diagnosis/ai/optimization/QwenOptimizationModelClientTest.java`

**Interfaces:**
- `SqlOptimizationModelResponse OptimizationModelClient.generate(SqlOptimizationModelRequest request)`。
- 请求路径：`POST /api/v1/sql/optimize`。
- 默认模型服务地址：`AI_ENGINE_SQL_OPTIMIZATION_BASE_URL=http://127.0.0.1:3000`。

- [ ] **Step 1: 写客户端契约测试**

Mock `RestClient` 或使用本地 HTTP stub，验证请求 ID、契约版本、SQL、执行计划、规则证据被发送；验证合法 JSON、超时、503、非法 JSON、候选写语句和置信度越界均得到明确错误。

- [ ] **Step 2: 扩展报告字段**

新增 `capture_record_id`、`diagnosis_code`、`evidence_json`、`candidate_sql`、`index_suggestion`、`model_name_snapshot`、`model_version_snapshot`、`model_status`、`model_output_json`、`verification_status`，全部允许历史记录为空。

- [ ] **Step 3: 实现 HTTP 客户端**

沿用现有 `RestClient` 超时配置，要求响应 `requestId` 和请求一致；只接受 `SELECT`/`WITH` 单语句候选，使用迁移后的 Java 侧安全检查再次拒绝写操作和多语句；数据库密码和原始敏感字面量不发送给模型。

- [ ] **Step 4: 增加模型配置和降级结果**

将连接超时、读取超时、最大输入长度、最大输出长度和模型服务地址放入 `application.yml` 环境变量；模型服务不可用时返回 `model_status=FAILED`，调用方继续保存规则报告。

- [ ] **Step 5: 运行客户端测试并提交**

运行：

```powershell
Set-Location D:\xinchuang-diagnosis-platform\apps\api-server
$env:JAVA_HOME='C:\Program Files\Eclipse Adoptium\jdk-17.0.19.10-hotspot'
& C:\Users\85405\tools\apache-maven-3.9.9\bin\mvn.cmd test -q -Dtest=QwenOptimizationModelClientTest
```

提交：

```powershell
git add apps/api-server/src/main/resources apps/api-server/src/main/java/com/xinchuang/diagnosis/ai
 git commit -m "feat: add qwen sql optimization client"
```

---

### Task 6: 接入性能优化异步执行器和幂等报告落库

**Files:**
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/PerformanceOptimizationExecutionStateService.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/PerformanceOptimizationExecutionOrchestrator.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/PerformanceOptimizationExecutionDispatcher.java`
- Create: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/optimization/PerformanceOptimizationPendingExecutionScheduler.java`
- Modify: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/service/impl/AiManagementServiceImpl.java`
- Modify: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/mapper/OptimizationReportMapper.java`
- Test: `apps/api-server/src/test/java/com/xinchuang/diagnosis/ai/optimization/PerformanceOptimizationExecutionOrchestratorTest.java`
- Test: `apps/api-server/src/test/java/com/xinchuang/diagnosis/ai/service/impl/AiManagementServiceImplOptimizationExecutionTest.java`

**Interfaces:**
- `void PerformanceOptimizationExecutionOrchestrator.execute(Long executionId)`。
- `ExecutionContext PerformanceOptimizationExecutionStateService.claim(Long executionId)`。
- `void PerformanceOptimizationExecutionStateService.complete(Long executionId, int resultCount)`。
- `void PerformanceOptimizationExecutionStateService.fail(Long executionId, String safeMessage)`。

- [ ] **Step 1: 写执行器失败测试**

覆盖：PENDING 只能被一个 worker 领取；无样本置 `FAILED`；模型失败仍写规则报告并置 `SUCCESS`；同一快照重复执行不会重复生成报告；成功报告包含 execution、capture、diagnosis 和 model 状态。

- [ ] **Step 2: 增加性能优化任务事件/调度入口**

在现有通用 `executeTask` 创建 `PERFORMANCE_OPTIMIZATION` 执行记录后发布性能优化执行请求；保持故障预测专用事件不变。事件监听器在事务提交后提交 `performanceOptimizationExecutor`，恢复扫描器只扫描性能优化类型的 PENDING/超时 RUNNING 记录。

- [ ] **Step 3: 实现原子领取和失败恢复**

使用条件更新将 `PENDING` 改为 `RUNNING`，条件包含执行 ID、任务类型和当前状态；超时 RUNNING 重新排队；失败消息只保存安全摘要，不保存密码或未脱敏 SQL。

- [ ] **Step 4: 串联采集、规则、Qwen 和报告**

每条采集快照先写入数据库，再解析计划和运行规则；规则证据即使模型失败也生成 `opt_report`；模型成功时填充候选 SQL和模型字段；按 `execution_id + capture_record_id + diagnosis_code` 幂等写入。

- [ ] **Step 5: 验证异步链路并提交**

运行：

```powershell
Set-Location D:\xinchuang-diagnosis-platform\apps\api-server
$env:JAVA_HOME='C:\Program Files\Eclipse Adoptium\jdk-17.0.19.10-hotspot'
& C:\Users\85405\tools\apache-maven-3.9.9\bin\mvn.cmd test -q -Dtest=PerformanceOptimizationExecutionOrchestratorTest,AiManagementServiceImplOptimizationExecutionTest
```

提交：

```powershell
git add apps/api-server/src/main/java/com/xinchuang/diagnosis/ai
 git commit -m "feat: run performance optimization tasks asynchronously"
```

---

### Task 7: 增强现有建议详情的证据展示

**Files:**
- Modify: `apps/api-server/src/main/java/com/xinchuang/diagnosis/ai/entity/OptimizationReport.java`
- Modify: `apps/admin-web/src/api/modules/ai.ts`
- Modify: `apps/admin-web/src/views/ai/OptimizationSuggestionView.vue`
- Test: `apps/admin-web/src/api.test.js` 或现有前端测试入口

**Interfaces:**
- 现有 `GET /ai/optimization-reports/{id}` 路径不变，只增加可选字段。
- 前端详情只读展示 `evidenceJson`、`candidateSql`、`indexSuggestion`、`modelStatus`、`verificationStatus` 和采集指标。

- [ ] **Step 1: 写前端接口映射测试**

验证详情响应含新字段时不会破坏旧字段；缺失新字段的历史演示报告仍能显示原有详情并使用 `-` 占位。

- [ ] **Step 2: 扩展 TypeScript 类型**

为 `OptimizationReportItem` 增加可选字段和安全 JSON 解析类型；不把 JSON 字符串直接渲染为 HTML。

- [ ] **Step 3: 增加详情证据区**

在现有 SQL、问题和优化内容区域后增加采集指标、执行计划、规则证据、模型建议和安全提示；模型失败时展示“规则诊断已完成，模型建议不可用”，不伪造候选 SQL。

- [ ] **Step 4: 构建前端并提交**

运行：

```powershell
Set-Location D:\xinchuang-diagnosis-platform
powershell -ExecutionPolicy Bypass -File .\scripts\build-web.ps1
```

预期：TypeScript 检查和 Vite 构建通过。

提交：

```powershell
git add apps/admin-web
 git commit -m "feat: show sql optimization evidence"
```

---

### Task 8: 完成端到端回归、模型服务文档和交付检查

**Files:**
- Modify: `apps/model-server/README.md`
- Modify: `deploy/windows/README.md`
- Create: `docs/modules/ai-performance-optimization/mysql-execution-engine.md`
- Create: `docs/testing/sql-optimization-engine-test-report.md`
- Test: `docs/testing/` 中新增执行记录

- [ ] **Step 1: 添加本地模型启动说明**

明确 Qwen2.5-Coder-3B-Instruct 权重、`SQL_ENGINE_USE_LOCAL_MODEL=1`、Windows 下 `SQL_ENGINE_DISABLE_TORCHVISION=1`、4GB 显存顺序加载约束和 BentoML 启动命令；同时说明 `/predict` 与 `/api/v1/sql/optimize` 共存。

- [ ] **Step 2: 添加 Spring Boot 环境变量说明**

记录 `AI_ENGINE_SQL_OPTIMIZATION_BASE_URL`、连接/读取超时和模型启用状态；说明平台不向模型服务发送数据库密码，不自动执行候选 SQL。

- [ ] **Step 3: 运行全量验证**

运行：

```powershell
Set-Location D:\xinchuang-diagnosis-platform\apps\api-server
$env:JAVA_HOME='C:\Program Files\Eclipse Adoptium\jdk-17.0.19.10-hotspot'
& C:\Users\85405\tools\apache-maven-3.9.9\bin\mvn.cmd verify -q
Set-Location D:\xinchuang-diagnosis-platform
powershell -ExecutionPolicy Bypass -File .\scripts\build-web.ps1
Set-Location apps\model-server
python -m unittest discover -s tests -v
```

预期：Java 后端、前端和 Python 模型服务测试全部通过。

- [ ] **Step 4: 端到端验收**

启动 MySQL、Spring Boot 和 BentoML；登录平台后执行一条 `PERFORMANCE_OPTIMIZATION` 任务，确认：

1. 执行记录由 PENDING 变为 RUNNING 再变为 SUCCESS 或 FAILED。
2. 采集快照和报告关联同一个 execution ID。
3. 报告有规则证据；Qwen 可用时有候选 SQL，不可用时有明确降级状态。
4. 现有建议详情、确认/误报、CSV 导出和权限边界保持可用。
5. 目标业务库没有任何写操作。

- [ ] **Step 5: 写测试报告并提交**

记录命令、测试数量、模型是否实际加载、模型服务地址、端到端执行 ID 和未完成项；不把未连接真实目标库写成性能提升证明。

提交：

```powershell
git add apps/model-server deploy/windows docs/modules/ai-performance-optimization docs/testing
 git commit -m "docs: document mysql optimization engine delivery"
```

## 交付后的明确能力

完成本计划后，现有性能优化页面仍负责任务和建议 CRUD；点击立即执行会触发真实的样本采集、快照、MySQL 规则诊断和 Qwen 建议生成。系统可以审计每条建议的输入、规则证据和模型输出，但不会把候选 SQL 自动执行到任何业务数据库。

后续接入实时 MySQL 时，只需新增 `MySqlPerformanceSchemaProvider` 或慢查询日志 Provider，并复用 `SqlCaptureProvider`、`MysqlRuleDiagnosticEngine`、`QwenOptimizationModelClient` 和现有报告链路。
