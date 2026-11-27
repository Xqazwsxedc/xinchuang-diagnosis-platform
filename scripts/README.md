# Project Scripts

本目录保存项目级启动、构建和验证脚本。所有脚本都应从项目根目录调用。

## Commands

一键启动后端和前端：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\dev-all.ps1
```

也可以直接双击项目根目录 `start-all.bat`。
此脚本会同时启动 3000 端口的 Z-Score／SQL 服务和 3001 端口的 AT 服务。只启动 API 与页面时可加 `-NoModels`。AT 数据初始化和许可说明见 `apps/model-server/AT_DEMO.md`。

启动后端：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\dev-api.ps1
```

构建后端：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build-api.ps1
```

启动前端：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\dev-web.ps1
```

构建前端：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\build-web.ps1
```

全量验证：

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\verify-all.ps1
```

## Script Responsibilities

### AT 演示（2026-11-27）

物理库和平台资源统一为“分布式数据库”。从项目根目录使用模型服务 Python 环境执行：

```powershell
.\apps\model-server\.venv\Scripts\python.exe .\scripts\verify_at_assets.py
.\apps\model-server\.venv\Scripts\python.exe .\scripts\setup_at_demo.py
.\apps\model-server\.venv\Scripts\python.exe .\apps\model-server\smoke_predict.py
node .\scripts\test-at-task-ui.mjs
```

- `verify_at_assets.py`：离线验证代码、检查点、标准化参数、样本和许可摘要。
- `setup_at_demo.py`：创建独立样本库，补缺失数据；冲突即失败，不覆盖已有值。复用平台演示对象，保留历史。
- `restart-at-demo.ps1`：先完成 Maven `verify` 生成 Jar，再重启 API 8080 与 AT 3001；保留 3000 和前端。执行前验证端口进程身份及交付资产。
- `verify_at_worker.py`：新增一条命名明确的手动验收执行，检查真实后台→AT→平台报告，以及样本未变与初始化幂等性；不覆盖登录态 API 验收。
- `verify_at_demo.py --credentials <本地JSON>`：真实登录态接口验收，JSON 字段 `username`、`password`；也支持 `AT_VERIFY_USERNAME` / `AT_VERIFY_PASSWORD`。`--expect FAILED` 只验证已有故障条件，不自动删样本或停服务。
- `test-at-task-ui.mjs`：通过 Vue 实际 setup 和虚拟时钟验证长轮询、并行执行及模型切换草稿；不替代浏览器视觉验收。

完整操作说明见 `apps/model-server/AT_DEMO.md`，本轮证据见 `docs/testing/at-demo-verification-2026-11-27.md`。

- `_common.ps1`：统一解析项目根目录、后端目录、前端目录、JDK/Maven、Node/pnpm。
- `dev-all.ps1`：分别打开后端和前端 PowerShell 窗口，适合本地一键启动。
- `dev-api.ps1`：进入 `apps/api-server/` 并执行 `mvn spring-boot:run`。
- `build-api.ps1`：进入 `apps/api-server/` 并执行 `mvn -DskipTests compile`。
- `dev-web.ps1`：进入 `apps/admin-web/` 并执行 `pnpm dev`。
- `build-web.ps1`：进入 `apps/admin-web/` 并执行 `pnpm build`。
- `verify-all.ps1`：依次执行后端构建和前端构建。

## Environment Notes

- 后端脚本会在 `JAVA_HOME` 或 `MAVEN_HOME` 为空或无效时，优先使用本机已知路径。
- 前端脚本会优先使用 Codex 内置 Node/pnpm，并设置 `COREPACK_ENABLE_PROJECT_SPEC=0`、`npm_config_manage_package_manager_versions=false`。
- 如果本机已经正确配置全局 Java、Maven、Node、pnpm，也可以直接执行对应原生命令。
- `dev-api.ps1` 在未设置 `JWT_SECRET` 时仅为当前开发进程生成随机密钥；生产或长期部署必须显式设置至少 32 位随机 `JWT_SECRET`。
- 新数据库如需创建管理员，显式设置 `BOOTSTRAP_ADMIN_ENABLED=true` 和 `BOOTSTRAP_ADMIN_PASSWORD`。初始化仅在账号不存在时执行，绝不重置或重新启用已有管理员账号。
