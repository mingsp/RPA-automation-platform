# 服务器控制端 + 本机 Worker 部署说明

## 1. 目标

自动化平台生产形态采用两层架构：

- 服务器控制端：负责平台页面、任务目录、调度、队列、运行记录、证据归档和 Worker 派发。
- 本机/同事电脑 Worker：负责真实执行 Playwright 或 Python 任务，复用本机浏览器登录态、本机数据库/钉钉配置，并把结果回传服务器。

这样可以同时满足：

- 平台统一管理和调度。
- 执行过程仍发生在同事电脑，方便观察页面动作和排查登录态问题。
- 服务器不需要保存商家后台登录态，也不需要直接运行真实采集。

## 2. 当前部署状态

当前服务器控制端部署在服务器私有目录：

```text
/home/user/span_workspace/spanai-automation/
```

目录职责：

```text
spanai-automation/
  automation-platform -> releases/<release>/automation-platform
  playwright-automations -> releases/<release>/playwright-automations
  control.env
  data/
  logs/
  python-packages/
  releases/
  uploads/
```

当前控制端端口：

```text
2810
```

控制端运行模式：

```text
SPANAI_CONTROL_ONLY=1
SPANAI_START_SCHEDULER=1
```

含义：

- 页面点击“运行”只会在服务器创建排队任务。
- 服务器不会直接执行 Playwright。
- 本机 Worker 轮询服务器，领取任务后在本机执行。
- 调度器只会对 registry 中 `enabled: true` 的任务生效。

## 3. 当前接入任务

服务器控制端当前读取全量财务迁移任务 registry，共 6 个任务：

| 任务 ID | 任务名称 | 当前启用状态 | 调度类型 |
| --- | --- | --- | --- |
| `finance-weekly-export` | 财务周数据导出 | 已启用 | 每周一 |
| `finance-taobao-eleme-invoice` | 淘宝饿了么财务开发票 | 未启用 | 每月 15 日 |
| `finance-delivery-fee-export` | 配送费导出 | 未启用 | 手动 |
| `finance-cost-price-export` | 成本价导出 | 未启用 | 手动 |
| `finance-profit-loss-by-channel-ingest` | 牵牛花盈亏分析分渠道数据入库 | 未启用 | 每天 |
| `finance-profit-loss-all-channel-ingest` | 牵牛花盈亏分析全渠道数据入库 | 未启用 | 每天 |

未启用任务会在平台目录中展示，但不会被调度，也不能从页面直接派发。上线前需要明确：

- 是否允许生产执行。
- 具体执行时间。
- 生产配置是否已切换。
- 目标钉钉群或目标数据库是否已确认。

## 4. 服务器控制端环境

服务器私有配置文件：

```text
/home/user/span_workspace/spanai-automation/control.env
```

必须包含：

```bash
export PYTHONPATH="/home/user/span_workspace/spanai-automation/python-packages"
export SPANAI_SCRIPT_REPO="/home/user/span_workspace/spanai-automation/playwright-automations"
export SPANAI_PLATFORM_DATA_DIR="/home/user/span_workspace/spanai-automation/data"
export SPANAI_CONTROL_ONLY="1"
export SPANAI_START_SCHEDULER="1"
export SPANAI_MAX_PARALLEL_RUNS="4"
export SPANAI_TIMEZONE="Asia/Shanghai"
export SPANAI_WORKER_TOKEN="<server-private-token>"
```

禁止提交到 GitHub：

- `SPANAI_WORKER_TOKEN`
- 数据库密码
- 钉钉密钥
- 商家后台 cookie/token
- 本机磁盘路径

## 5. 本机 Worker 环境

每台执行电脑都需要在本地 `.env.local.ps1` 中配置：

```powershell
$env:SPANAI_WORKER_SERVER_URL = "http://<control-server-host>:2810"
$env:SPANAI_WORKER_ID = "<stable-worker-name>"
$env:SPANAI_WORKER_TOKEN = "<server-private-token>"
$env:SPANAI_SCRIPT_REPO = "<local-playwright-automations-full-repo>"
$env:SPANAI_PLATFORM_DATA_DIR = "<local-worker-data-dir>"
```

本机 Worker 的关键要求：

- `SPANAI_SCRIPT_REPO` 必须指向包含全量任务 registry 的本地任务仓库。
- Playwright 页面自动化任务必须在这台电脑上保留可复用浏览器登录态。
- 真实钉钉、数据库、cookie 等执行配置只放本机 ignored 配置文件。
- 多台电脑接入时，每台电脑使用不同 `SPANAI_WORKER_ID`。

启动 Worker：

```powershell
.\scripts\run_worker.ps1
```

只领取一次任务并退出：

```powershell
.\scripts\run_worker.ps1 -Once
```

## 6. 部署升级流程

推荐使用 release 方式升级，避免覆盖旧版本：

1. 在本地完成测试和前端构建。
2. 打包 `automation-platform`，排除 `.git`、`node_modules`、`data`。
3. 打包全量 `playwright-automations`，排除 `.git`、`outputs`、缓存目录。
4. 上传到服务器 `uploads/`。
5. 解压到 `releases/<release>/`。
6. 在新 release 上校验 registry 是否能读取全部任务。
7. 切换软链接：

```bash
ln -sfn /home/user/span_workspace/spanai-automation/releases/<release>/automation-platform \
  /home/user/span_workspace/spanai-automation/automation-platform

ln -sfn /home/user/span_workspace/spanai-automation/releases/<release>/playwright-automations \
  /home/user/span_workspace/spanai-automation/playwright-automations
```

8. 只重启 2810 控制端进程。
9. 验证 `/api/jobs`、`/api/modules`、`/api/external-schedules`。
10. 本机 Worker 执行 `-Once` 空队列测试。

## 7. 验收标准

服务器迁移完成后至少满足：

- 平台页面可通过服务器端口访问。
- `/api/jobs` 能返回 6 个财务迁移任务。
- 所有任务 `control_only=true`。
- 服务器只创建排队任务，不直接运行 Playwright。
- 本机 Worker 能通过 token 访问服务器并领取任务。
- 未启用任务不会被生产调度误触发。
- 服务器 `data/` 目录保留历史运行记录和文件。

## 8. 后续改进

后续需要继续完善：

- 将控制端改为 systemd 用户服务，避免手工 nohup 管理。
- 在平台中增加 Worker 心跳和在线状态，而不是只从任务归属推断。
- 接入影刀 MySQL 定时任务表，完成原定时和平台计划对照。
- 逐个任务补齐生产启用开关、上线确认和调度时间。
- 支持多台 Worker 的任务标签匹配和资源调度。
