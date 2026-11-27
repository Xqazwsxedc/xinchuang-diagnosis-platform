# AI引擎对接

### AI引擎选择

> **BentoML 是一个通用 AI 模型服务框架，用来把 Python 模型包装、部署并对外提供稳定的 HTTP/gRPC 推理服务。**

在这个项目中，充当Spring Boot 平台和时序异常检测模型之间的通信层。

- BentoML 可以加载你们训练好的模型。
- BentoML 可以完成输入校验、预处理、推理、后处理和 API 暴露。
- Spring Boot 可以像调用普通 HTTP 服务一样调用它。

## BentoML

假设算法同事交给你一个 Python 模型：

```
model.predict(data)
```

这还不能直接给 Spring Boot 使用，因为还缺少：

- 模型文件加载
- Python 环境和依赖管理
- HTTP 接口
- JSON 数据解析
- 输入字段校验
- 时序窗口切分
- 缺失值处理
- 数据归一化
- 异常阈值判断
- 异常结果格式化
- 并发请求处理
- 健康检查
- 日志与监控
- Docker 化部署
- 模型版本管理

BentoML 就是把这些东西组织成一个可以部署的模型服务。

它在你们系统中的位置大致是：

```
Spring Boot 平台
    │
    │ HTTP 请求
    ▼
BentoML 模型服务
    ├── API 参数校验
    ├── 数据预处理
    ├── 时序窗口构造
    ├── 加载模型
    ├── 调用 PyTorch/ONNX/Sklearn
    ├── 异常阈值判断
    └── 返回标准结果
```

BentoML 面向更广泛的 Python 模型，可以封装：

- PyTorch
- TensorFlow
- ONNX Runtime
- Scikit-learn
- XGBoost
- LightGBM
- 自定义 NumPy 算法
- Hugging Face 模型
- 调用其他推理运行时的代码

## 一次完整调用怎么发生

以你们项目的“立即执行”为例。

### 1. 平台创建任务

用户点击立即执行后，Spring Boot 创建：

```
task_exec_record
execution_status = PENDING
```

你们现在已经实现到了这里。

### 2. 平台获取指标

Spring Boot 根据任务配置确定：

- 数据库资源
- 指标集合
- 输入时间范围
- Prometheus selector
- PromQL
- 采样步长

然后通过 Prometheus `query_range` 获取时序数据。

### 3. 平台调用 BentoML

Spring Boot 将数据转换成稳定的模型契约：

```
{
  "requestId": "exec-10001",
  "modelCode": "database-anomaly",
  "modelVersion": "1.0.0",
  "timestamps": [
    1787788800,
    1787788860,
    1787788920
  ],
  "features": {
    "cpu_usage": [45.2, 47.1, 92.4],
    "memory_usage": [65.1, 65.3, 78.9],
    "current_connections": [80, 85, 460]
  }
}
```

### 4. BentoML 执行模型

BentoML 服务内部执行：

```
校验指标
  ↓
按时间戳对齐
  ↓
填补缺失值
  ↓
标准化
  ↓
切分滑动窗口
  ↓
调用时序模型
  ↓
得到 anomaly score
  ↓
根据阈值生成异常区间
```

### 5. 返回结果

```
{
  "requestId": "exec-10001",
  "modelCode": "database-anomaly",
  "modelVersion": "1.0.0",
  "status": "SUCCESS",
  "anomalies": [
    {
      "metricCode": "current_connections",
      "startTime": "2026-08-27T07:50:00+08:00",
      "endTime": "2026-08-27T08:00:00+08:00",
      "score": 0.93,
      "threshold": 0.80,
      "riskLevel": "HIGH",
      "faultType": "CONNECTION_SURGE"
    }
  ]
}
```

### 6. 平台落库

Spring Boot 负责：

- 写入 `fault_report`
- 更新 `task_exec_record=SUCCESS`
- 更新 `result_count`
- 失败时写入 `FAILED`
- 展示到故障智能预警页面

也就是说：

> BentoML 负责算，Spring Boot 负责管。

这个边界非常重要。

## BentoML 的主要能力

### 1. API 服务化

它可以把 Python 推理函数发布为 HTTP API。Spring Boot 不需要理解 PyTorch、NumPy 或模型文件，只需要理解 JSON 接口。

### 2. 模型和依赖打包

模型通常依赖特定版本：

```
Python 3.x
PyTorch
NumPy
Pandas
Scikit-learn
ONNX Runtime
自定义预处理代码
```

BentoML 可以把服务代码、依赖和模型组织成可部署单元，减少“开发机可以运行，服务器不能运行”的情况。

### 3. 多种运行时兼容

BentoML 本身不限定推理后端。模型可以直接用 PyTorch，也可以用 ONNX Runtime。

例如：

```
BentoML
   └── ONNX Runtime
         └── 时序异常检测模型
```

这里：

- BentoML 负责服务
- ONNX Runtime 负责计算
- 时序模型负责算法

### 6. 可观测性

模型服务可以暴露健康状态、请求耗时、错误情况等信息。然后再由 Prometheus 采集。

最终可能形成：

```
业务 Prometheus
    └── 提供数据库时序指标

模型服务 Prometheus 指标
    └── 监控 BentoML 请求量、耗时和失败率
```

二者是不同的数据用途。

## BentoML 和 Spring Boot 怎么通信

第一版建议使用同步 HTTP。

```
Spring Boot
    │ POST /predict
    ▼
BentoML
    │ JSON
    ▼
Spring Boot
```

优点：

- 开发简单
- 容易联调
- 容易使用 Postman/curl 测试
- 不需要同时引入消息队列
- 适合单次几百到几万数据点的推理

Spring Boot 侧建议定义统一接口：

```
public interface FaultPredictionEngine {
    PredictionResult predict(PredictionRequest request);
}
```

再提供 BentoML 实现：

```
@Component
public class BentoMlFaultPredictionEngine
        implements FaultPredictionEngine {

    @Override
    public PredictionResult predict(PredictionRequest request) {
        // HTTP 调用 BentoML
    }
}
```

## 数据获取

### 方案 ：Spring Boot 获取 Prometheus 数据

```
Spring Boot -> Prometheus
Spring Boot -> BentoML
```

- 你们已经有 Prometheus 客户端
- 资源权限和 selector 归平台管理
- BentoML 不需要知道数据库资源配置
- 模型服务不需要持有 Prometheus 凭据
- 数据访问审计集中在平台
- 模型服务容易独立测试

技术方案

> 本项目采用独立模型服务架构。BentoML 作为通用 AI 推理服务框架，负责加载时序异常检测模型，执行数据预处理、模型推理和结果后处理，并通过版本化 REST API 与 Spring Boot 平台通信。Spring Boot 负责预测任务编排、Prometheus 时序数据获取、执行状态管理、预测结果落库、权限控制与审计。BentoML 不承担模型训练及平台业务管理职责。