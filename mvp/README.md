# Model Platform MVP

这是一个独立于原有数据库平台的最小可执行样本：Vue 3 前端通过 BentoML 访问可热插拔的时序模型。当前内置模型包括基于 SMD 38 通道数据训练的 Anomaly Transformer（AT）和五维 TCN AutoEncoder。MVP 不使用数据库、不需要登录，适合本地演示模型输入、推理和结果展示。

## 能做什么

- 在浏览器中选择已注册模型；
- 自动生成模型所需的演示数据，可选择注入异常；每次刷新都会生成一组新的随机序列；
- 在 JSON 编辑器中修改输入；
- 上传 JSON 或 CSV 文件；
- 调用 BentoML 执行模型推理；
- 展示完整异常分数曲线、异常点表格和原始响应 JSON；
- 新增模型时只增加模型目录、配置和适配器，前端自动通过 `/api/models` 发现模型。

## 目录结构

```text
mvp/
├─ backend/
│  ├─ app.py                         # BentoML 服务和统一 API
│  ├─ model_registry.py              # 扫描 models/*/model.yaml
│  ├─ model_core.py                  # AT 网络和 scorer
│  ├─ anomaly_transformer_adapter.py # AT 适配器
│  ├─ tcn_model.py                   # TCN 网络定义
│  ├─ tcn_autoencoder_adapter.py     # TCN 适配器
│  ├─ requirements.txt
│  └─ models/
│     ├─ anomaly-transformer-smd/
│     └─ tcn-autoencoder-synthetic-5d/
│        ├─ model.yaml
│        ├─ checkpoint.pth
│        ├─ scaler.json
│        └─ training_config.json
├─ frontend/
│  ├─ src/App.vue                    # 模型选择、输入和结果界面
│  ├─ src/style.css
│  ├─ package.json
│  └─ vite.config.js
├─ training/
│  ├─ generate_synthetic_data.py     # 生成五维正常训练数据
│  └─ data/                          # 生成后的数据，不提交大文件
├─ scripts/
│  ├─ start.ps1                      # Windows 一键启动
│  ├─ start-backend.ps1
│  └─ start-frontend.ps1
└─ README.md
```

## 环境要求

- Windows PowerShell；
- Python 3.11 或更高版本；
- Node.js 18 或更高版本；
- Python 3.13（MVP venv 使用该版本，CUDA PyTorch 的 Windows wheel 兼容性更好）；
- 首次安装 Python 和 npm 依赖需要网络。

如果 PowerShell 报 `npm.ps1` 被禁止运行，可直接使用 `npm.cmd`；MVP 启动脚本已经显式使用 `npm.cmd`，不需要修改系统级执行策略。

## 启动

首次使用时，先在 `mvp` 目录手动安装后端依赖。普通依赖使用清华源，PyTorch CUDA wheel 使用 PyTorch 官方 CUDA 索引（国内镜像通常不镜像这些带 CUDA runtime 的大 wheel）：

```powershell
cd "E:\vibe work\springboot work\mvp\backend"
& ".\.venv\Scripts\python.exe" -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
& ".\.venv\Scripts\python.exe" -m pip install -r requirements-torch-cuda.txt --index-url https://download.pytorch.org/whl/cu128 --extra-index-url https://pypi.tuna.tsinghua.edu.cn/simple
& ".\.venv\Scripts\python.exe" -c "import torch; print(torch.__version__); print(torch.version.cuda); print(torch.cuda.is_available()); print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'CUDA unavailable')"
```

预期最后三行类似：

```text
2.10.0+cu128
12.8
True
NVIDIA GeForce RTX 3060 Laptop GPU
```

然后在 `mvp` 目录执行：

```powershell
.\scripts\start.ps1
```

如果 PowerShell 禁止运行脚本，使用：

```powershell
powershell.exe -ExecutionPolicy Bypass -File ".\scripts\start.ps1"
```

脚本会创建 `backend/.venv`、安装依赖，并打开两个 PowerShell 窗口：

- BentoML：`http://127.0.0.1:3001`
- Vue：`http://127.0.0.1:5173`

打开 `http://127.0.0.1:5173` 即可使用界面。

也可以分别启动：

```powershell
.\scripts\start-backend.ps1
.\scripts\start-frontend.ps1
```

## 模型热插拔设计

模型由目录中的 `model.yaml` 注册。BentoML 服务启动或每次访问模型列表时都会扫描 `backend/models/*/model.yaml`。前端不维护模型名称、维度或窗口长度，全部来自 `/api/models`。

### 注册配置

```yaml
modelCode: anomaly-transformer-smd
name: Anomaly Transformer (SMD 38-channel)
version: 1.0.0
adapter: anomaly_transformer_adapter:AnomalyTransformerAdapter
featureCount: 38
windowSize: 100
inputType: multivariate-timeseries
description: SMD checkpoint for multivariate time-series anomaly scoring.
demo:
  points: 180
  intervalSeconds: 60
```

`adapter` 是 Python 导入路径，格式为 `module:Class`。新增模型时：

1. 在 `backend/models/<model-code>/` 创建 `model.yaml` 和模型文件；
2. 在 `backend/` 或可导入的 Python 包中实现 adapter；
3. 让 adapter 提供 `validate()`、`predict()`、`generate_demo()`；
4. 重启 BentoML 服务；
5. 刷新页面，模型会自动出现在选择框中。

适配器统一约定：

```python
class NewModelAdapter:
    def __init__(self, metadata: dict): ...
    def validate(self, features, timestamps): ...
    def predict(self, timestamps, features) -> dict:
        return {"scores": [...], "anomalies": [...], "cutoff": 0.0}
    def generate_demo(self, points, seed, inject_anomaly) -> dict:
        return {"timestamps": [...], "features": {...}}
```

因此后续模型可以拥有不同的特征数量、窗口长度和预处理逻辑，但前端仍使用同一套模型选择和结果展示组件。

## API

### `POST /models`

返回已注册模型及其元数据。

### `POST /demo`

页面每次点击“刷新演示数据”都会生成新的随机 seed，并请求后端生成新序列。刷新会替换 JSON 编辑器中的内容并清除旧推理结果，但不会自动执行模型推理；“注入演示异常”开关会应用到下一次刷新的数据。

```json
{
  "modelCode": "anomaly-transformer-smd",
  "points": 180,
  "seed": 7,
  "injectAnomaly": true
}
```

### `POST /predict`

```json
{
  "requestId": "demo-001",
  "modelCode": "anomaly-transformer-smd",
  "timestamps": [1710000000, 1710000060, 1710000120],
  "features": {
    "metric_00": [0.1, 0.2, 0.3],
    "metric_01": [0.2, 0.1, 0.4]
  }
}
```

AT 当前要求恰好 38 个 feature，每个 feature 的数组长度必须等于 timestamps 长度。输入少于 100 点时，AT scorer 会用最后一个点补齐窗口；演示数据默认生成 180 点。

响应统一包含：

```json
{
  "contractVersion": "1.0",
  "requestId": "demo-001",
  "engine": "BentoML",
  "modelCode": "anomaly-transformer-smd",
  "modelVersion": "1.0.0",
  "pointCount": 180,
  "durationMs": 42.1,
  "cutoff": 0.74,
  "scores": [{"index": 0, "timestamp": 1710000000, "score": 0.12}],
  "anomalies": [{"metricCode": "combined", "index": 91, "timestamp": 1710005460, "value": 2.1, "score": 0.91}]
}
```

`scores` 用于绘制全量分数曲线，`anomalies` 是超过 cutoff 的点。AT 当前的 `metricCode` 是 `combined`，表示综合异常，不代表具体某个数据库指标。

## JSON 和 CSV 文件

JSON 文件使用 `/predict` 的 `timestamps` 和 `features` 结构。CSV 使用宽表格式，第一列必须是 `timestamp`，后续列为指标：

```csv
timestamp,metric_00,metric_01,metric_02
1710000000,0.10,0.20,0.30
1710000060,0.12,0.18,0.31
```

上传后页面会把 CSV 转换成 JSON，仍由当前选中的模型完成维度校验。对于 AT，CSV 必须包含 38 个指标列。

## 当前 AT 模型边界

当前 checkpoint 来自 SMD 的 38 通道机器数据。它是可运行的实验模型，不是当前数据库平台 5 个业务指标的生产模型。不能把 5 个指标简单补零成 38 维；如果接入真实数据库指标，需要基于真实指标重新训练并替换 checkpoint、scaler 和模型配置。

## 常见问题

**页面提示无法连接 BentoML**：确认后端窗口仍在运行，并访问 `http://127.0.0.1:3001/models` 检查服务。

**启动脚本提示后端依赖缺失**：先执行上面的两条 pip 安装命令。`requirements.txt` 特意不再包含 `torch`，防止普通 PyPI/清华镜像把 CUDA 版覆盖成 CPU 版。

**提示 feature 数量错误**：查看当前模型的 `featureCount`。AT 必须为 38 个指标。

**CSV 解析失败**：确认第一列名称为 `timestamp`，每一行列数一致，所有值都是数字。

**新增模型后页面没有出现**：确认 `model.yaml` 位于 `backend/models/<code>/model.yaml`，`adapter` 路径可被 Python 导入，然后重启 BentoML。

## 五维合成正常数据

`training/generate_synthetic_data.py` 生成 TCN AutoEncoder 使用的五维正常数据。它输出 `train`、`validation`、`test` 三个 split，每个 split 都是 `[时间点, 5]` 的 `float32` NumPy 数组，并额外输出时间戳和 `metadata.json`。训练数据不包含人工异常；异常注入应留在独立评估或前端演示阶段。

在服务器的 `tcn` 环境中执行：

```bash
cd /path/to/mvp
python training/generate_synthetic_data.py --output-dir training/data/synthetic-5d
```

默认生成 50,000 个训练点、10,000 个验证点和 10,000 个测试点。服务器磁盘较紧张时可以缩小规模：

```bash
python training/generate_synthetic_data.py \
  --train-points 20000 --val-points 4000 --test-points 4000 \
  --output-dir training/data/synthetic-5d
```

数据由共享周期、局部周期、缓慢趋势、跨指标相关性和小幅噪声组成，适合先验证模型训练和 BentoML 接入链路；它不代表真实数据库指标分布。

### 训练 TCN AutoEncoder

训练脚本只使用正常训练集拟合重构模型，验证集用于早停，最后在测试集上报告重构误差。脚本会自动使用 CUDA（服务器有可用 GPU 时），也可以通过 `--device cpu` 强制使用 CPU：

```bash
cd /usr/work/mvp
conda activate tcn
python training/train_tcn_autoencoder.py \
  --data-dir /usr/work/synthetic-5d \
  --output-dir /usr/work/tcn-autoencoder
```

常用参数包括 `--window-size 64`、`--hidden-channels 32`、`--epochs 40`、`--batch-size 256` 和 `--patience 6`。首次验证链路可以缩短训练：

```bash
python training/train_tcn_autoencoder.py \
  --data-dir /usr/work/synthetic-5d \
  --output-dir /usr/work/tcn-autoencoder \
  --epochs 5 --patience 2
```

输出目录包含 `checkpoint.pth`、`scaler.json`、`training_config.json` 和 `metrics.json`。checkpoint 的输入格式是 `[batch, time, 5]`，后续接入 BentoML 时将以每个时间点的重构 MSE 作为异常分数。

## 验证命令

后端语法检查：

```powershell
& .\backend\.venv\Scripts\python.exe -m py_compile .\backend\app.py .\backend\model_registry.py .\backend\anomaly_transformer_adapter.py .\backend\model_core.py
```

前端生产构建：

```powershell
cd frontend
npm run build
```

本工作区已验证 Python 语法、BentoML 导入、模型注册和 AT CPU 推理；前端构建需在安装 Node.js/npm 后执行。

