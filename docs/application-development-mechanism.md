# 自动化应用开发机制

本文定义 SpanAI 自动化平台后续新增任务的开发、接入、测试、发布和运维机制。目标是让每个新迁移任务都像一个可管理的“自动化应用”，而不是散落在本机的脚本。

如果开发同事需要按步骤完成影刀业务迁移，请优先阅读 `docs/yingdao-app-migration-development-guide.md`。本文更偏平台机制，迁移操作文档更偏实际协作流程和 Codex 指令。

迁移开发必须配合 `RPA-playwright-automations/docs/migration-skill-package-collection.md` 使用。该文档说明在迁移前、影刀包分析、真实运行失败、平台页面改造、Skill 更新和 GitHub 提交时应该让 Codex 使用哪些 Skill。

## 1. 背景

影刀承担的是“脚本编排 + 运行管理 + 可视化操作 + 定时执行 + 同事协作”的一体化平台角色。迁移到 Playwright 后，如果只留下单个脚本，就会丢失业务同事真正需要的管理能力。

因此自动化平台必须承担三件事：

1. 让业务任务可见：同事能按业务目录看到有哪些任务、属于哪个业务域、交付到哪里。
2. 让任务可控：能手动运行、定时运行、查看记录、下载文件、复盘异常。
3. 让开发可复制：新任务迁移时遵循统一流程、统一配置、统一验证标准。

当前平台采用两层架构：

- 服务器控制台：负责目录、运行记录、任务派发、文件回传和团队查看。
- 本机执行器：负责真实打开已登录 Chrome、执行 Playwright、下载文件、推送钉钉。

这种方式避免把商家后台登录态迁移到服务器，也让同事能在执行电脑上看到真实浏览器动作。

## 2. 自动化应用的组成

一个完整自动化应用至少包含以下内容：

| 组成 | 存放位置 | 作用 |
| --- | --- | --- |
| 业务脚本包 | `playwright-automations/packages/<domain>-processing` | Playwright 操作、文件处理、业务校验 |
| 任务注册文件 | `playwright-automations/registry/<domain>/<folder>/<task-id>.yaml` | 告诉平台任务名称、目录、运行命令、资源锁和交付目标 |
| 平台展示 | `automation-platform` 自动读取 registry | 生成自动化目录、任务详情、执行记录、文件交付 |
| 本地配置 | `.env.local.ps1` 或系统环境变量 | 保存本机路径、钉钉密钥、群聊 ID、账号环境等敏感配置 |
| 测试与验证 | package tests + platform tests | 确认脚本、平台接入和交付链路可靠 |
| 迁移文档 | `docs/` | 记录业务流程、影刀金标准、踩坑和验收结论 |

平台页面不应该展示选择器、CDP 端口、具体本地路径、密钥、群聊 ID 等技术或敏感信息。页面只展示业务同事能理解的信息：任务名称、业务目录、运行结果、文件数量、交付方式和异常摘要。

## 3. 开发生命周期

### 3.1 需求进入

每个新任务先建立业务卡片，至少明确：

- 业务域：财务、实时、T-1、门店、商品、报表等。
- 任务名称：业务同事能看懂的名称。
- 运行频率：手动、每日、每周、定时。
- 输入范围：日期、门店、账号、平台、城市、活动等。
- 输出结果：文件、数据库表、字段、钉钉消息或下游接口。
- 交付目标：哪个群、哪个数据库、哪个系统。
- 验收标准：文件数量、sheet、字段、日期范围、行数、业务口径。

如果是影刀迁移，必须优先拿完整影刀包，尤其是 `.dev/*.flow.json` 和影刀内嵌 Python 代码；视频只作为辅助确认。

迁移前必须使用 `xbot-playwright-migration` skill 的分层文档完成前置排坑，尤其是：

- `migration-preflight.md`：确认源材料、业务范围、敏感配置、验收句。
- `xbot-flow-analysis.md`：解析 `.flow.json` 和内嵌 Python，生成中立流程图。
- `pitfall-ledger.md`：对照历史踩坑，提前加防护。
- `implementation-playbook.md`：选择 Playwright 实现模式。
- `validation-checklist.md`：收尾验收。

如果运行中出现问题，必须先读取长期问题库 `RPA-playwright-automations/docs/rpa-migration-pitfalls-and-solutions.md`，判断是否命中历史问题。只有历史方案不匹配时，才进入新的根因分析和调试。

### 3.2 分支开发

为了不影响已跑通的财务任务，新任务必须在独立分支开发。

推荐分支命名：

```text
feature/<business-domain>-<task-name>
fix/<business-domain>-<problem>
docs/<topic>
```

示例：

```text
feature/finance-meituan-weekly-billing
feature/realtime-store-order-monitor
fix/finance-taobao-download-polling
docs/xbot-migration-skill
```

开发前先同步远端主分支，再创建新分支。开发中不要把多个无关任务混在一个分支里。

### 3.3 影刀金标准分析

影刀包是已有业务迁移的金标准。迁移前必须把影刀流程拆成中立业务模型：

- 入口页面。
- 登录态要求。
- 筛选项。
- 查询按钮。
- 导出按钮。
- 下载中心或导出记录页。
- 刷新策略。
- 弹窗处理。
- 内嵌 Python 代码的作用。
- 网络监听提取的字段。
- 文件保存和后处理规则。

不能只凭“看起来差不多”去试。财务迁移已经证明，盲目尝试会导致重复刷新、重复导出、错误日期、错误门店、错误下载目录和交付失败。

### 3.4 脚本实现

脚本结构建议保持一致：

```text
packages/<domain>-processing/
  <package_name>/
    common/
    tasks/
      <task_name>/
        runner.py
        platforms/
        processors/
  scripts/
    run_<task_name>.py
  tests/
    <task_name>/
```

实现要求：

- 页面操作必须围绕业务状态，不围绕固定 sleep。
- 日期、门店、账号等关键筛选必须有二次读取确认。
- 导出请求最好加网络护栏，确保提交的日期和范围正确。
- 大文件导出采用“提交任务”和“轮询下载”两阶段。
- 多平台任务要先提交独立平台的导出，再统一轮询，避免一个慢平台阻塞其他平台。
- 每个平台产出必须写入 manifest，失败也要写清楚平台、阶段和原因。

### 3.5 平台接入

新增任务通过 registry 接入平台，不需要改页面。

registry 文件按业务域和业务目录分层，例如：

```text
playwright-automations/registry/finance/weekly-billing/finance-weekly-export.yaml
playwright-automations/registry/finance/invoice/finance-taobao-eleme-invoice.yaml
```

关键字段：

```yaml
id: finance-weekly-export
name: 财务周数据导出
category: finance
folder: weekly-billing
description: 每周采集三端上一周账单，并完成文件交付。
delivery_target: finance-test-dingtalk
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
resources:
  - chrome-profile:default
  - account:taobao
```

`delivery_target` 只写非敏感目标 ID。真实钉钉密钥、群聊 ID、openConversationId、数据库账号、Webhook 等必须放在本机忽略配置或服务器安全配置里。

### 3.6 两层部署

生产形态建议：

1. 服务器部署控制台。
2. 服务器只派发任务，不跑 Playwright。
3. 本机或执行电脑启动 Worker。
4. Worker 使用本机已登录 Chrome 执行任务。
5. Worker 上传日志、manifest、最终文件到服务器。
6. Worker 或平台按配置完成钉钉/数据库交付。

当前已验证路径：

- 本机 Worker 能领取服务器任务。
- 本机 Chrome 登录态可复用。
- 财务三端文件可真实采集。
- 最终三端文件可推送到钉钉测试群。

Windows 执行器后续可以逐步做成可安装包。推荐先做启动器 exe，再做标准安装包，最后做企业级自动更新。详细方案见 `docs/windows-exe-packaging.md`。

## 4. 配置机制

配置分三类：

| 类型 | 示例 | 是否进 Git |
| --- | --- | --- |
| 业务注册 | 任务 ID、任务名、业务目录、命令、资源锁 | 可以 |
| 非敏感默认值 | 周一运行、业务目录、文件命名规则 | 可以 |
| 敏感/机器相关 | 本地路径、账号、密钥、群 ID、Token、Chrome Profile | 禁止 |

钉钉文件推送当前以 `chatId + media_id` 为已验证路径。企业机器人 `openConversationId + RobotCode` 只有在机器人编码和目标群绑定确认后再启用。出现 `invalid.openConversationId` 或 `robot 不存在` 时，不要继续猜测参数，先确认该应用机器人是否真实加入目标群，以及 `RobotCode` 是否来自应用机器人配置页。

## 5. 验收机制

新应用必须通过四层验收：

1. 单元测试：日期、选择器、下载轮询、文件处理、平台注册。
2. 真实浏览器运行：确认登录态、页面动作、文件下载。
3. 平台运行：从平台点击运行，产生执行记录和文件。
4. 交付验证：钉钉群或数据库真实收到结果。

不能只看脚本退出码。最终验收以业务输出为准。

## 6. 运行记录和复盘

运行记录不只是日志，而是业务复盘依据。每次迁移收尾至少记录：

- 已接入的业务能力。
- 实际产出的文件或数据。
- 关键卡点。
- 最终修复策略。
- 后续同类任务可复用的经验。

每完成一个完整业务，提交 GitHub 前必须补齐沉淀：

1. 当前业务迁移文档：记录影刀金标准、迁移设计、真实运行验收和剩余风险。
2. 长期问题库：把开发中遇到的问题、根因、最终解决方案、验证方式和复用条件写入 `RPA-playwright-automations/docs/rpa-migration-pitfalls-and-solutions.md`。
3. Skill 精简坑表：如果问题有通用价值，同步更新 `xbot-playwright-migration/references/pitfall-ledger.md`。
4. Prompt 模板：如果出现可复用的 Codex 指令，同步更新 `xbot-playwright-migration/references/prompt-templates.md`。

如果本次业务没有新增通用问题，也要在业务迁移文档中明确写出“本次没有新增通用坑”。这样 Codex 在提交前可以检查，而不是靠口头记忆。

失败记录不要随手删除。只有在用户明确要求清空演示记录时，才通过系统管理清空记录。

## 7. 新任务开发清单

- [ ] 已拿到完整影刀包或完整业务流程说明。
- [ ] 已分析 `.flow.json` 和内嵌 Python。
- [ ] 已建立业务模型和验收标准。
- [ ] 已创建独立分支。
- [ ] 已实现脚本、manifest、测试。
- [ ] 普通迁移同事已提供非敏感 registry 草案；平台负责人已按需接入 registry。
- [ ] 已配置资源锁和交付目标。
- [ ] 已从平台触发运行。
- [ ] 已验证文件或数据。
- [ ] 已验证钉钉/数据库交付。
- [ ] 已更新业务迁移文档。
- [ ] 已检查长期问题库并记录本次问题和解决方案。
- [ ] 如有通用经验，已更新 Skill 或 Prompt 模板。
- [ ] 已完成 Git 检查，确认无本地路径和密钥泄漏。
