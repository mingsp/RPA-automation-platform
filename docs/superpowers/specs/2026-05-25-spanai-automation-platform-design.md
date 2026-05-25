# SpanAI-Automation 自动化平台与 Playwright 脚本仓库设计

日期：2026-05-25

## 1. 背景

当前目标是把影刀 RPA 中已经验证过的业务采集流程迁移为 Playwright 自动化脚本。第一阶段只做财务数据，不做实时数据和 T-1 数据。

财务数据的三个来源已经确认：

- 淘宝闪购：导出上周一至上周日的数据，下载后的 xlsx 文件只保留指定 5 个 sheet。
- 京东秒送：导出同一周范围的数据，下载 zip 后解压，保留原始 Excel，不做额外 sheet 处理。
- 抖音来客：导出同一周范围的数据，保留原始下载文件。

当前本地输出目标是：

`F:\work\SpanAI-work\WorkSpace\playwright\business-data-processing\finance-processing`

后续本地确认无误后，再接入钉钉推送。

## 2. 已确认决策

- GitHub 组织使用 `SpanAI-Automation`。
- 采用两个核心仓库：
  - `automation-platform`
  - `playwright-automations`
- 自动化管理系统第一版先在本机 Windows 运行。
- 本机版本跑通后，再迁移到公司内网服务器。
- Playwright 脚本使用已有的 `qnh-playwright` conda 环境。
- 当前浏览器使用 Google Chrome，三端后台账号已在本机登录。
- 第一阶段只接入财务脚本，实时数据和 T-1 数据先保留目录与设计位置，不进入实现。

## 3. 总体目标

把分散的 Playwright 脚本变成可管理的自动化系统，能力接近影刀的使用体验：

- 可视化查看脚本列表。
- 可视化查看脚本所属业务、负责人、运行状态、最近执行时间和下次执行时间。
- 支持手动执行脚本。
- 支持定时执行脚本。
- 保存每次运行的日志、结果、错误信息和产物文件。
- 同事可以通过页面查看任务和结果，不需要手动找脚本、切环境、跑命令。
- 后续可以逐步接入钉钉推送、权限管理、服务器部署和更多业务脚本。

## 4. 仓库设计

### 4.1 `automation-platform`

职责：自动化任务管理平台。

该仓库不直接包含具体网页采集逻辑，而是负责：

- 管理脚本注册信息。
- 展示脚本列表和任务状态。
- 提供手动执行入口。
- 管理定时任务。
- 调用脚本仓库中的标准命令。
- 记录运行历史。
- 收集日志、截图、manifest 和产物文件路径。
- 后续提供用户权限、钉钉推送和服务器部署能力。

建议技术栈：

- 后端：FastAPI
- 本地数据库：SQLite
- 定时任务：APScheduler
- 前端：React 或 FastAPI 模板页面。第一版可以先用简单但完整的管理界面，不做复杂前端工程。
- 执行方式：Python subprocess 调用标准脚本命令。

第一版页面至少包含：

- 脚本列表页
- 脚本详情页
- 运行历史页
- 单次运行日志页
- 产物文件查看/打开入口
- 定时配置入口

### 4.2 `playwright-automations`

职责：业务 Playwright 自动化脚本集合。

该仓库只负责具体业务自动化，不负责平台 UI、用户管理和调度系统。

建议目录：

```text
playwright-automations/
  README.md
  docs/
  scripts/
  packages/
    finance-processing/
      README.md
      pyproject.toml
      finance_automation/
      scripts/
      tests/
    realtime-processing/
      README.md
    t1-processing/
      README.md
  registry/
    finance-weekly-export.yaml
```

其中：

- `finance-processing`：财务三端采集与本地聚合。
- `realtime-processing`：实时数据，暂不实现。
- `t1-processing`：T-1 数据，暂不实现。
- `registry`：给平台读取的脚本注册配置。

## 5. 脚本注册模型

平台不应该硬编码某个脚本怎么跑，而是读取脚本仓库中的注册文件。

示例：

```yaml
id: finance-weekly-export
name: 财务周数据导出
category: finance
owner: 财务自动化
enabled: true
schedule:
  type: weekly
  day_of_week: monday
  time: "09:00"
runtime:
  type: conda
  env: qnh-playwright
working_directory: packages/finance-processing
command:
  - python
  - scripts/run_weekly_finance_exports.py
outputs:
  artifact_root: F:\work\SpanAI-work\WorkSpace\playwright\business-data-processing\finance-processing
retry:
  max_attempts: 1
  retry_interval_seconds: 300
```

第一版可以只支持固定字段，后续再扩展参数化运行、不同环境、不同账号和多机器执行。

## 6. 财务任务数据流

```mermaid
flowchart TD
  A["平台定时或人工触发"] --> B["读取 finance-weekly-export 注册配置"]
  B --> C["进入 qnh-playwright 环境"]
  C --> D["连接本机 Chrome 登录态"]
  D --> E["执行淘宝闪购导出"]
  D --> F["执行京东秒送导出"]
  D --> G["执行抖音来客导出"]
  E --> H["淘宝 xlsx 只保留 5 个 sheet"]
  F --> I["京东 zip 解压并保留 Excel"]
  G --> J["抖音保留原始下载文件"]
  H --> K["生成本地三端产物"]
  I --> K
  J --> K
  K --> L["写入 manifest 与运行日志"]
  L --> M["平台展示运行结果"]
```

## 7. 运行产物规范

每次运行生成一个独立目录，建议格式：

```text
finance-processing/
  exports/
    2026-05-18_2026-05-24/
      taobao/
      jd/
      douyin/
      logs/
      screenshots/
      manifest.json
```

最终财务任务成功时，必须能明确看到 3 个最终文件：

- 淘宝闪购文件：只保留 5 个指定 sheet。
- 京东秒送文件：从 zip 解压得到的 Excel。
- 抖音来客文件：下载得到的原始文件。

`manifest.json` 至少记录：

- 运行时间
- 业务周范围
- 三端执行状态
- 原始下载文件路径
- 最终产物文件路径
- 错误信息
- 截图路径
- 操作日志路径

## 8. 错误处理

第一版需要覆盖以下错误：

- Chrome CDP 未启动或端口不可连接。
- 三端后台登录态失效。
- 页面结构变化导致按钮或输入框定位失败。
- 下载超时。
- 下载文件格式不符合预期。
- 淘宝 sheet 名称缺失。
- 京东 zip 解压失败。
- 本地输出目录不可写。

平台侧处理方式：

- 单次任务失败时标记为 `failed`。
- 保存完整日志和截图。
- 页面展示失败阶段和错误摘要。
- 不自动覆盖上一次成功产物。
- 第一版默认不做复杂重试，只保留一次手动重跑入口。

## 9. 本机部署设计

第一版在本机 Windows 上运行：

- 继续使用现有 Chrome 登录态。
- 继续使用 `qnh-playwright` conda 环境。
- 平台服务由本机启动，例如 `http://127.0.0.1:8000`。
- SQLite 数据库保存在平台仓库本地 data 目录。
- 运行产物继续保存在当前业务目录。

本机部署的目的不是最终形态，而是尽快形成闭环：

1. 脚本注册进平台。
2. 页面能看到脚本。
3. 页面能手动运行。
4. 平台能记录日志和产物。
5. 平台能按周一定时运行。

## 10. 服务器迁移方向

后续迁移服务器时，需要重点处理：

- Chrome 登录态从个人本机迁移到稳定服务账号环境。
- 下载目录和产物目录迁移到服务器统一路径。
- SQLite 可升级为 PostgreSQL 或 MySQL。
- 本机定时任务迁移为服务器后台服务。
- 同事访问从 `127.0.0.1` 变为内网地址。
- 用户权限从简单本地用户升级为公司账号或钉钉集成。
- 产物从本地目录进一步推送到钉钉或对象存储。

因此第一版的脚本注册、运行记录、产物 manifest 需要保持标准化，避免服务器迁移时重写核心逻辑。

## 11. 临时仓库处理

当前已经存在临时私有仓库：

`https://github.com/202010917129/span-business-automation`

该仓库可以作为迁移源，不作为最终组织结构。

后续步骤：

1. 在 `SpanAI-Automation` 下创建 `automation-platform`。
2. 在 `SpanAI-Automation` 下创建 `playwright-automations`。
3. 将临时仓库中的财务脚本整理迁移到 `playwright-automations/packages/finance-processing`。
4. 将平台设计和调度逻辑放入 `automation-platform`。
5. 迁移完成并验证后，再由用户决定是否归档或删除临时仓库。

## 12. 非目标

第一阶段不做：

- 实时数据采集。
- T-1 数据采集。
- 钉钉正式推送。
- 多租户权限系统。
- 云端部署。
- 自动验证码处理。
- 替代三端后台账号管理。
- 完整低代码 RPA 编辑器。

这些能力可以在财务自动化闭环稳定后逐步加入。

## 13. 验收标准

第一阶段完成时，应满足：

- `SpanAI-Automation` 下存在两个私有仓库：
  - `automation-platform`
  - `playwright-automations`
- 财务 Playwright 脚本在 `playwright-automations` 中结构清晰。
- 平台能读取财务脚本注册配置。
- 平台页面能展示财务脚本。
- 平台页面能手动触发财务脚本。
- 平台能记录每次运行状态、日志和产物路径。
- 财务任务能生成三端最终文件。
- 淘宝最终文件只保留指定 5 个 sheet。
- 京东和抖音文件保持业务要求的原始/解压结果。
- 每周一自动运行能力可配置并可验证。

## 14. 推荐实施顺序

1. 创建 `SpanAI-Automation/automation-platform` 私有仓库。
2. 创建 `SpanAI-Automation/playwright-automations` 私有仓库。
3. 迁移并整理现有财务脚本到 `playwright-automations`。
4. 为财务脚本补齐 registry 配置。
5. 在 `automation-platform` 中实现最小可用平台：
   - 脚本列表
   - 手动运行
   - 运行历史
   - 日志查看
   - 产物路径展示
6. 接入 APScheduler，实现每周一定时执行。
7. 本机完整跑通财务任务。
8. 再规划钉钉推送和服务器迁移。

