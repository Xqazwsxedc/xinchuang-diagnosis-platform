# AT 演示链路验证记录（2026-11-27）

## 实现范围

- 真实 MySQL schema 和平台资源统一为 `分布式数据库`；样本表 `at_timeseries_sample` 保存 1000×38 输入、样本索引和原始标签，推理请求不带标签。旧库保留。
- 复用资源 `1900000000000009001`、模型 `1900000000000009002`、任务 `1900000000000009003`；模型编码 `anomaly-transformer-smd`，任务编码 `AT-DEMO-38D-001`。初始化重复执行不会覆盖样本、历史或计数，冲突明确失败。
- 独立 AT BentoML 3001，保留 3000 Z-Score／SQL；Spring Boot 按模型路由。AT 只允许指定资源、`AT_38D`、手动触发。
- 普通指标与定时控件保持显示且置灰，无额外说明；持续跟踪每个执行到终态，支持多次执行、查询错误重试和详情恢复。
- 每次成功保存一份平台报告，包含 1000 点分数、阈值、全部异常点、版本、峰值；零异常也保存完整报告。失败不生成成功报告，重复完成及迟到完成受保护。AT 超过 10 分钟失败。
- 详情使用模拟时间，风险“未评估”，置信度“未提供（模型输出为异常分数）”。默认本批 99.5 百分位阈值不代表校准概率或预测能力。

## 自动检查与实际运行

| 检查 | 结果 | 边界 |
| --- | --- | --- |
| 后端 Maven `verify` | 136 项，0 失败/错误；Jar 已生成 | 含输入、响应、幂等保存、迟到失败、AT 配置/触发校验 |
| Python unittest | 33 项通过（tests 目录 32 + test_service 1） | 含特征校验、精度、模型异常响应、资产与样本冲突 |
| 前端类型检查和生产构建 | 通过 | 存在既有 bundle 大小、Sass/Rollup 提示 |
| Vue 实际 setup + 虚拟时钟 | 3 项通过 | 超过三分钟、查询失败恢复、多任务/多执行、详情恢复、卸载清理、草稿及固定 payload；不等于浏览器视觉验收 |
| 交付资产校验 | 通过 | `scripts/verify_at_assets.py`，包含检查点、scaler、样本、代码和许可摘要 |
| 本地 SMD 原始切片核对 | 1000×38、连续位置 15649–16648、有限值一致 | 原标签 546 个阳性，只供验收，不传模型 |
| 真实 MySQL 建库及重复初始化 | 通过 | 恰好 1000 行、索引 0–999；旧库与历史保留 |
| AT 3001 `/predict` | 返回完整 1000 分数和阈值 | HTTP 真实调用 |
| AT 非法 37 维请求 | HTTP 400 拒绝 | `smoke_predict.py --invalid-dimension` |
| Z-Score 3000 `/predict` | 5 点输入、1 个异常，原响应身份与契约保留 | 不代表 SQL 模型本轮全回归 |
| MySQL → Spring 后台 worker → AT → 平台报告 | SUCCESS，1 份报告，输入未变 | 使用命名明确的手动验收记录；不覆盖登录接口 |
| 8080 `/api/health`、3000/3001 `/readyz`、前端 5173 | 重启后均 HTTP 200 | 本机运行证据 |

真实后台验收记录：

```json
{
  "executionId": "1795771872752956400",
  "reportCode": "AI-1795771872752956400-AT",
  "status": "SUCCESS",
  "reportCount": 1,
  "scoreCount": 1000,
  "modelVersion": "anomaly-transformer-smd-1.0.0",
  "peak": 118.32092210126385,
  "threshold": 0.16664579993118053,
  "anomalyIndices": [226, 319, 320, 389, 446],
  "samplesUnchanged": true,
  "setupIdempotent": true
}
```

异常位置是演示样本的零基索引。检测出 5 点不能解释为准确率；阈值来自本批分数，不是独立训练得到的生产阈值。上述执行 ID 可用于平台记录核对。

## 复验入口

从项目根目录运行，模型 Python 环境需安装 requirements：

```powershell
.\apps\model-server\.venv\Scripts\python.exe .\scripts\verify_at_assets.py
.\apps\model-server\.venv\Scripts\python.exe .\scripts\setup_at_demo.py
.\apps\model-server\.venv\Scripts\python.exe .\apps\model-server\smoke_predict.py
.\apps\model-server\.venv\Scripts\python.exe .\apps\model-server\smoke_predict.py --invalid-dimension
node .\scripts\test-at-task-ui.mjs
```

模型单测从 `apps/model-server` 执行 `.venv\Scripts\python.exe -m unittest discover -s tests` 和 `.venv\Scripts\python.exe -m unittest test_service`。后端从 `apps/api-server` 执行 Maven `verify`，前端使用 `scripts/build-web.ps1`。

真实后台复验：`scripts/verify_at_worker.py`，会新增一条验收执行和报告，不删改样本。真实登录态接口复验：`scripts/verify_at_demo.py --credentials <本地JSON>`。不要提交账号密码；失败验收可在明确提供的故障环境使用 `--expect FAILED`，脚本不自动破坏真实样本。

## 尚待人工验收

旧本地验收凭据登录失败，未重置密码或改动用户权限。用户已选择“稍后自行登录页面验收”，因此登录态 API、三角色权限黑盒与浏览器视觉验收本轮未完成。Windows 浏览器自动化因不能可靠判定当前 URL 被工具停止，未绕过该限制。本轮也未运行 SonarQube，不声称通过相应质量门禁。

用户可打开 `http://localhost:5173` 登录后：

1. 在故障预测任务页找到“分布式数据库 38维异常检测演示”，编辑确认普通指标和定时控件可见、置灰，且无固定 38 维说明。
2. 点击“立即执行”，确认详情持续刷新至终态；查看执行记录和关联报告。
3. 打开报告，核对模型版本、峰值、阈值、1000 点曲线、异常样本位置、模拟时间、“未评估”和完整置信度文本。
4. 如需失败路径界面验收，在隔离环境关闭 AT 或提供不完整样本后执行，确认 FAILED 且无成功报告；不要删除本机已交付样本以制造故障。

操作和交付许可说明见 [AT_DEMO.md](../../apps/model-server/AT_DEMO.md)。
