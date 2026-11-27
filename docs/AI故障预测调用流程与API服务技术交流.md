# AI 故障预测调用流程与 API 服务技术交流

## 1. AI 故障预测调用流程与功能模块

### 1.1 模块划分

| 模块 | 页面/接口职责 | 核心数据 |
| --- | --- | --- |
| 故障知识库管理 | 管理故障案例、附件、知识内容，支撑未来模型知识增强 | `kb_instance`、`kb_attachment` |
| 故障预测任务配置 | 维护预测对象、AI 模型、22 项指标和定时规则 | `ai_model`、`ai_task` |
| 任务执行记录 | 记录人工或后续定时触发的受理、执行结果与失败信息 | `task_exec_record` |
| 故障智能预警 | 展示模型未来产生的预警，并完成确认、误报标记和关闭 | `fault_report`、`result_status_log` |
| 权限与审计 | 控制角色访问范围，记录新增、修改、删除和执行操作 | 权限菜单、审计日志 |

其中，`ai_task.task_type` 固定为 `FAULT_PREDICTION`，实现与缺陷检测、性能优化任务的统一存储和分类隔离。

![image-20260821155601225](C:\Users\ASUS\AppData\Roaming\Typora\typora-user-images\image-20260821155601225.png)

流程：平台从ai_task读取模型信息，预测对象，指标编码，时间范围，知识库引用等参数，然后向AI模型发送任务，然后AI模型开始处理，推理成功后回传，平台更新相关的字段，将预测结果写入fault_report。

##### 通信方式：目前正在进行的是http/https + json + 异步任务回调

后续可进一步：消息队列发布任务，ai模型消费任务，ai模型发布结果，平台消费结果。例如使用RabbitMQ，Kafka等。

- 预测对象类型只允许 `BUSINESS_SYSTEM` 与 `DB_RESOURCE`，并由后端校验目标存在。
- 每个任务至少选择一项、最多选择 22 项预测指标；后端拒绝空白和重复指标。
- 定时规则仅允许 `daily` 或 `weekly`；时间格式为 `HH:mm`；每周规则必须指定星期；预测窗口为 `1/2/4/12/24` 小时。
- 专用新增接口由服务端生成任务编码；编辑时服务端保留旧编码，前端无需传递内部编码。
- 执行状态的 `PENDING` 表示“平台已受理，等待 AI 引擎处理”，不代表模型已运行成功。
- 预警处置必须遵守状态机，非法跳转和缺失处理备注会被拒绝。

## 3. API 服务、接口设计及核心代码示例

### 3.1 分层设计

```mermaid
flowchart LR
    A[Vue 视图] --> B[Axios 请求封装]
    B --> C[JWT 鉴权]
    C --> D[Controller]
    D --> E[Service]
    E --> F[Mapper]
    F --> G[(MySQL)]
```

- **前端层**：页面负责表单交互、字段回显和错误提示；不承担权限判断和核心数据校验。
- **Controller 层**：定义 REST 路由、接收 DTO、触发 Bean Validation，并返回统一 `ApiResponse`。
- **Service 层**：承载事务、领域校验、状态机、审计与跨表编排。
- **Mapper 层**：通过 MyBatis-Plus 执行数据访问，不暴露业务规则。
- **数据层**：任务、执行记录、预警结果和处理日志使用关联主键形成链路。

统一响应结构如下，`traceId` 可用于定位日志和异常：

```json
{
  "code": 200,
  "message": "success",
  "data": {},
  "traceId": "0a4dc64f-9d4f-4ee6-8e7c-cf147a9f451f",
  "timestamp": "2026-08-21T08:00:00Z"
}
```

### 3.2 关键接口

基础路径为 `/api`，下表省略该前缀。

| 方法 | 地址 | 权限 | 用途 |
| --- | --- | --- | --- |
| `GET` | `/ai/fault-prediction/tasks` | `ai:task:view` | 分页查询故障预测任务 |
| `GET` | `/ai/fault-prediction/tasks/{id}` | `ai:task:view` | 查询任务详情、执行记录摘要和关联预警 |
| `POST` | `/ai/fault-prediction/tasks` | `ai:task:create` | 新增任务，由服务端生成任务编码 |
| `PUT` | `/ai/fault-prediction/tasks/{id}` | `ai:task:update` | 更新任务配置，保持原任务编码 |
| `DELETE` | `/ai/fault-prediction/tasks/{id}` | `ai:task:delete` | 删除任务 |
| `POST` | `/ai/fault-prediction/tasks/{id}/execute` | `ai:task:execute` | 创建待引擎处理的执行记录 |
| `GET` | `/ai/fault-prediction/alerts` | `ai:fault:view` | 分页查询故障预警 |
| `GET` | `/ai/fault-prediction/alerts/{id}` | `ai:fault:view` | 查询预警及处理历史 |
| `PATCH` | `/ai/fault-prediction/alerts/{id}/handle` | `ai:fault:handle` | 人工确认、标记误报或关闭预警 |
