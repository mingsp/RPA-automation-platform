# 影刀应用迁移开发机制

本文面向熟悉影刀业务采集流程、但不熟悉 Codex 迁移开发和 GitHub 协作的开发同事。目标是让同事能基于影刀完整包、视频、已有 Skill、已完成的财务试点代码，独立完成新的业务迁移，并交付给平台负责人统一接入 SpanAI 自动化平台。

本文不讲 Codex 基础操作，而是讲业务迁移怎么推进、怎么给 Codex 指令、怎么组织目录、怎么验证、怎么让 Codex 协助提交代码。

开发同事正式开工前，应先阅读脚本仓库中的两份入口文档：

```text
RPA-playwright-automations/docs/development-preparation.md
RPA-playwright-automations/docs/repository-architecture.md
RPA-playwright-automations/docs/coworker-development-mechanism.md
```

其中 `development-preparation.md` 负责环境、Python、Chrome、登录态、影刀材料和 Skill 准备；`repository-architecture.md` 负责业务域、任务目录、registry 和文档分层；`coworker-development-mechanism.md` 是同事侧完整迁移流程。本文保留为平台仓库中的机制说明和平台接入边界说明。

## 1. 背景和目标

我们正在把影刀上的业务采集任务迁移为 Playwright 脚本，并统一接入 SpanAI 自动化平台。

影刀原来承担了四类能力：

1. 业务流程编排。
2. 自动运行和定时执行。
3. 可视化运行和异常排查。
4. 同事之间的任务管理和交接。

迁移后不能只留下散落的脚本。每个新业务都应该先形成一个完整、可本地运行、可验收、可交接的迁移项目，再由平台负责人统一接入平台，形成可管理的“自动化应用”。

## 2. GitHub 项目

当前迁移开发涉及两个 GitHub 仓库：

| 仓库 | 作用 |
| --- | --- |
| `codewith1024/RPA-playwright-automations` | 存放 Playwright 自动化脚本、业务包、任务 registry、迁移 Skill、业务迁移文档。 |
| `codewith1024/RPA-automation-platform` | 存放自动化平台前后端、任务目录、运行记录、Worker 通信、文件回传、交付配置和平台文档。 |

一般情况下：

- 只写新采集脚本、文件处理、业务测试：主要改 `RPA-playwright-automations`。
- 新任务要出现在平台页面、需要 Worker 调度、运行记录、文件中心、交付状态：由平台负责人在 `RPA-automation-platform` 统一处理。
- 普通迁移开发同事不直接改造 `RPA-automation-platform`，除非平台负责人明确授权。

## 3. 分支规则

每个同事都应该在 Codex 设置里把分支前缀设置成自己的名字缩写加斜杠。

示例：

```text
yilei/
shuxin/
```

新业务分支建议：

```text
姓名缩写/业务域-任务名
```

示例：

```text
yilei/finance-invoice-migration
shuxin/realtime-store-sales
yilei/t1-platform-report
```

不要直接在主分支上开发。一个分支只做一个完整业务迁移或一个明确问题修复，避免把多个业务混在一起。

## 4. 目录分级原则

同一个完整业务要放在一个清晰目录里，避免后续财务、实时、T-1 的任务互相污染。

推荐分层：

```text
RPA-playwright-automations/
  packages/
    finance-processing/
      finance_automation/
        common/
        tasks/
          weekly_export/
          invoice/
      scripts/
        run_weekly_finance_exports.py
        run_finance_invoice.py
      tests/
        weekly_export/
        invoice/

    realtime-processing/
      realtime_automation/
        tasks/
          store_sales/
          order_monitor/

    t1-processing/
      t1_automation/
        tasks/
          daily_report/

  registry/
    finance/
      weekly-billing/
        finance-weekly-export.yaml
      invoice/
        finance-taobao-eleme-invoice.yaml
    realtime/
      store-sales/
        realtime-store-sales.yaml
    t1/
      daily-report/
        t1-daily-report.yaml

  docs/
    tasks/
      finance/
        invoice/
          finance-taobao-eleme-invoice-migration.md
      realtime/
        store-sales/
          realtime-store-sales-migration.md
```

说明：

- `common` 放跨任务可复用的日期、下载、文件、浏览器、manifest 等能力。
- `tasks/<task>` 放某个完整业务自己的流程和平台逻辑。
- `scripts/run_<task>.py` 是平台和人工运行的入口。
- `tests/<task>` 放对应业务测试。
- `registry/<domain>/<folder>/<task-id>.yaml` 是平台任务注册文件。
- `docs/tasks/<domain>/<folder>/<task-id>-migration.md` 记录影刀金标准、迁移设计、验收、踩坑和复盘。

已有财务周数据导出是第一个试点，可以作为参考，但后续新任务不要无脑复制它的业务流程。应该复用公共方法和迁移方法论，而不是复用不属于当前业务的点击顺序。

## 5. 迁移前要准备的材料

开始前，把这些材料准备好，并告诉 Codex 对应的仓库相对路径或文件位置。不要把某台电脑的本机磁盘路径写进代码、文档或 GitHub。

注意：影刀完整包中可能包含真实的测试群、数据库、账号或密钥等敏感信息，开发时要明确告知 Codex 严禁使用影刀完整包中的敏感信息，而是使用自己本地的测试环境或被明确授权的测试配置。

| 材料 | 必要性 | 说明 |
| --- | --- | --- |
| 影刀完整包 | 强烈必要 | 最重要，尤其是 `.dev/*.flow.json` 和内嵌 Python。 |
| 影刀操作视频 | 推荐 | 用来确认页面动作、弹窗、等待、异常状态。 |
| 业务说明 | 必要 | 说明这个任务采集什么、什么时候采、采哪些平台、交付到哪里。 |
| 输出样例 | 推荐 | Excel、zip、截图、接口字段、数据库表结构等。 |
| 登录环境 | 必要 | 哪台电脑已登录、使用哪个 Chrome Profile、是否需要手动确认登录。 |
| 交付配置 | 视任务而定 | 钉钉群、数据库、接口等；真实密钥只能放本地配置，不能进 GitHub。 |
| 验收标准 | 必要 | 文件数量、日期范围、字段、行数、推送成功、平台记录等。 |

如果只有视频，没有影刀完整包，迁移会慢很多，也更容易踩坑。已有影刀包时，必须先看包，不要先看视频猜流程。

## 6. Skill 包集合使用规则

开发同事不需要自己记住所有 Skill 的细节，但要知道什么时候让 Codex 使用哪一类能力。完整索引见 `RPA-playwright-automations/docs/migration-skill-package-collection.md`。

| 开发阶段 | 让 Codex 使用 | 目的 |
| --- | --- | --- |
| 新业务迁移开始前 | `xbot-playwright-migration` | 读取影刀包、理解业务流程、输出金标准和待确认问题。 |
| 远端导出、下载中心、大文件、重复提交 | `xbot-playwright-migration` | 使用异步导出和幂等规则，避免重复点击和误下载。 |
| 真实运行失败 | `superpowers:systematic-debugging` + `xbot-playwright-migration` | 先查历史坑库，再做根因分析，禁止盲目重跑。 |
| 准备交付给平台负责人 | `xbot-playwright-migration` | 生成完整交付包、非敏感平台接入建议、环境变量 key 和验收说明。 |
| 平台页面和交互改造 | `ui-ux-pro-max`、`build-web-apps:frontend-testing-debugging` | 仅平台负责人或被明确授权的人使用。 |
| 新经验需要沉淀 | `skill-creator`、`superpowers:writing-skills` | 更新迁移 Skill、长期坑库、Prompt 模板。 |
| 提交 GitHub 前 | `superpowers:verification-before-completion` | 检查测试、文档沉淀、敏感信息和提交范围。 |

新业务开始时，建议第一条指令明确：

```text
请按 SpanAI 迁移 Skill 包集合来协助我迁移这个影刀业务。
请先使用 xbot-playwright-migration，不要改代码。
请同时读取 docs/rpa-migration-pitfalls-and-solutions.md，判断是否有历史坑需要提前规避。
请同时读取 docs/migration-deliverable-standard.md，约束最终交付物。
```

## 7. 标准迁移流程

### 7.1 第一步：让 Codex 先分析，不要直接写代码

第一条指令的目标是让 Codex 使用 `xbot-playwright-migration` Skill 做前置分析。

推荐指令：

```text
请使用 xbot-playwright-migration skill 来分析这个影刀业务迁移，先不要写代码。

业务目标：
- 业务域：财务/实时/T-1/其他
- 任务名称：
- 影刀完整包路径：
- 操作视频路径：
- 输出要求：
- 交付目标：
- 运行频率：
- 已登录环境：
- 最终交付对象：平台负责人

请先完成：
1. 阅读影刀包里的 .dev/*.flow.json 和内嵌 Python。
2. 输出业务验收句。
3. 输出影刀金标准流程图。
4. 梳理输入、输出、交付、失败场景。
5. 判断这是导出任务、接口监听任务、页面操作任务还是混合任务。
6. 对照 pitfall-ledger.md 列出本任务需要提前规避的坑。
7. 对照 docs/rpa-migration-pitfalls-and-solutions.md 判断是否命中历史问题。
8. 对照 docs/migration-deliverable-standard.md 输出最终交付物清单。
9. 告诉我还有哪些业务点必须确认。

确认前不要修改任何文件。
```

这一步很重要。前置分析没确认，不要让 Codex 开始写代码。

### 7.2 第二步：业务确认

业务同事确认以下内容：

- Codex 理解的流程是否和影刀一致。
- 日期、门店、平台、账号范围是否正确。
- 是否存在弹窗、验证码、下载慢、重复提交风险。
- 输出文件或数据是否符合业务要求。
- 交付目标和验收标准是否明确。

如果 Codex 的理解不对，先纠正理解，再进入实现。不要带着错误流程写代码。

### 7.3 第三步：让 Codex 制定实现计划

确认业务流程后，让 Codex 出实现计划。

推荐指令：

```text
前置分析已确认。现在请制定实现计划，先不要改代码。

计划需要包括：
1. 要新增或修改哪些目录和文件。
2. 哪些逻辑放到公共模块，哪些放到当前任务目录。
3. Playwright 如何按照影刀金标准执行。
4. 如何处理等待、弹窗、重复提交、下载、文件验证。
5. 如何写测试。
6. 如何提供非敏感 registry 草案和平台接入建议。
7. 如何做本地真实运行验收。
```

计划确认后，再让 Codex 开始实现。

### 7.4 第四步：实现 Playwright 脚本

实现时要遵守：

- 页面操作跟随影刀金标准，不要让 Codex 自己猜。
- 页面等待使用业务状态，不依赖固定 sleep。
- 日期、门店、账号、报表类型等关键条件必须二次确认。
- 导出类任务要区分“提交导出”和“等待下载”。
- 大文件要轮询远端状态，不能重复提交导出。
- 接口监听类任务要先注册监听，再触发页面动作。
- 文件处理要有测试和 manifest。
- 失败原因要能在平台运行记录中看懂。

推荐指令：

```text
请按已确认的计划开始实现。

实现要求：
1. 严格参考影刀金标准流程。
2. 同一个完整业务放到独立任务目录，公共能力放 common。
3. 不要把本机路径、账号、钉钉密钥、群 ID、Token 写进代码或文档。
4. 给日期、范围、导出、下载、文件处理写测试。
5. 输出非敏感平台接入建议，但不要修改 RPA-automation-platform。
6. 修改完成后运行相关测试并汇报结果。
```

### 7.5 第五步：本地真实运行

脚本测试通过后，要真实跑一次。

真实运行要确认：

- 使用的是本机已登录 Chrome Profile。
- 页面动作和影刀流程一致。
- 没有重复提交、错误日期、错误门店、错误下载。
- 文件或数据真实产出。
- 文件能打开，字段、sheet、日期、数量符合要求。
- 日志和 manifest 能说明这次运行结果。

如果失败，不要反复让 Codex 盲目重跑。要让 Codex 对照影刀流程和 `pitfall-ledger.md` 定位原因。

推荐修复指令：

```text
这次真实运行失败了。请不要盲目重试。

请先做问题分析：
1. 先读取 docs/rpa-migration-pitfalls-and-solutions.md 和 pitfall-ledger.md。
2. 判断是否命中历史问题，并说明匹配依据。
3. 对照影刀金标准，判断卡在哪一步。
4. 判断是页面状态、iframe、日期、门店、弹窗、下载、文件、登录态、交付还是平台状态问题。
5. 给出根因和最小修复方案。
6. 先补测试或诊断日志，再修改代码。
7. 修复后只跑必要的最小验证，再跑完整流程。
```

### 7.6 第六步：准备平台接入建议

业务脚本跑通后，同事只需要准备平台接入建议，交给平台负责人统一接入平台。

每个任务至少要提供：

- 非敏感 registry 草案。
- 业务目录和任务名称。
- 运行命令。
- 资源锁。
- 输出文件或数据说明。
- 交付目标类型。
- 需要平台负责人配置的环境变量 key。

registry 示例：

```yaml
id: finance-invoice
name: 财务发票采集
category: finance
folder: invoice
description: 按业务要求采集发票相关数据并完成交付。
delivery_target: finance-invoice-dingtalk
owner: 财务自动化
enabled: true
schedule:
  type: manual
runtime:
  type: conda
  env: qnh-playwright
working_directory: packages/finance-processing
command:
  - python
  - scripts/run_finance_invoice.py
resources:
  - chrome-profile:default
  - account:finance-platform
  - output:finance-invoice
retry:
  max_attempts: 1
  retry_interval_seconds: 300
```

注意：这是接入建议，不要求开发同事提交到 `registry` 或修改 `RPA-automation-platform`。`delivery_target` 只是非敏感路由 ID，不是真实群 ID 或密钥。

### 7.7 第七步：本地交付验收

同事交付前必须完成本地验收。平台验收由平台负责人接手后完成。

同事本地验收内容：

1. 本地命令可以启动任务。
2. 本机 Chrome 执行业务流程。
3. 文件或数据真实产出。
4. 文件或数据通过业务校验。
5. 本地日志和 manifest 能说明运行结果。
6. 如果本地交付在本任务范围内，交付目标真实收到结果。
7. 迁移文档、长期问题库和平台接入建议已补齐。

### 7.8 第八步：更新文档、长期问题库和 Skill

每个新任务都要补文档：

- 影刀金标准流程。
- 迁移设计。
- 文件或数据处理规则。
- 真实运行验收结果。
- 遇到的问题和最终修复。
- 后续同类任务可复用经验。

每个完整业务提交前必须更新长期问题库 `RPA-playwright-automations/docs/rpa-migration-pitfalls-and-solutions.md`：

```text
### 问题标题

- 首次记录日期：
- 业务/平台：
- 影响范围：
- 现象：
- 根因：
- 最终解决方案：
- 验证方式：
- 复用条件：
- 不适用情况：
- 后续建议：
```

如果本次业务没有新增通用问题，也要在当前业务迁移文档中写明“本次没有新增通用坑”。

如果迁移中遇到新的通用坑，要更新 `xbot-playwright-migration` Skill。只沉淀可复用经验，不要把某个业务的全部细节塞进 Skill。

## 8. 三类任务的迁移重点

### 8.1 财务任务

重点关注：

- 日期周期。
- 门店和账号范围。
- 导出任务是否会重复提交。
- 文件下载和解压。
- Excel sheet、字段、日期、行数校验。
- 钉钉或其他交付目标。

### 8.2 实时任务

重点关注：

- 数据来源是页面还是接口响应。
- 是否需要持续轮询。
- 是否有增量标识。
- 如何去重。
- 写入数据库或推送时如何避免重复。
- 失败后如何补偿。

### 8.3 T-1 任务

重点关注：

- 上一业务日规则。
- 节假日和自然日差异。
- 报表是否生成完成。
- 文件字段和统计口径。
- 定时执行和延迟重试。

## 9. 交付和配置原则

可以进 GitHub：

- 任务 ID。
- 任务名称。
- 业务目录。
- 运行命令。
- 资源锁。
- 非敏感交付路由 ID。
- 示例配置。
- 测试代码。
- 业务迁移文档。

禁止进 GitHub：

- 本机磁盘路径。
- 商家账号、密码、Cookie。
- 钉钉 Client Secret、Token、Webhook。
- 真实群 ID、chatId、openConversationId。
- Worker Token。
- Chrome Profile。
- 下载的真实业务文件。
- 运行日志中的敏感信息。

## 10. 最终交付给平台负责人的内容

同事最终交付的不是一段零散脚本，而是一个完整迁移项目。交付标准见 `RPA-playwright-automations/docs/migration-deliverable-standard.md`。

最少交付：

- 业务分支名。
- 本地运行命令。
- 本地测试命令和结果。
- 本地真实验收结果。
- 业务迁移文档。
- 长期问题库更新说明。
- 脚本入口和任务目录。
- manifest 输出说明。
- 非敏感平台接入建议。
- 需要平台负责人配置的环境变量 key。
- 剩余风险。

## 11. 常用 Codex 指令模板

### 11.1 前置分析

```text
请使用 xbot-playwright-migration skill，先分析这个影刀迁移任务，不要改代码。

请重点阅读影刀完整包里的 .dev/*.flow.json 和内嵌 Python，并输出：
1. 业务验收句
2. 影刀金标准流程
3. 输入、输出、交付目标
4. 适用迁移模式
5. 需要规避的历史坑
6. 是否命中 docs/rpa-migration-pitfalls-and-solutions.md 中的历史问题
7. 按 docs/migration-deliverable-standard.md 输出最终交付物清单
8. 仍需我确认的问题
```

### 11.2 开始实现

```text
前置分析和实现计划已确认，现在开始实现。

要求：
1. 严格按影刀金标准流程。
2. 一个完整业务放在独立任务目录。
3. 公共能力放 common。
4. 敏感配置只走环境变量或本地忽略配置。
5. 写测试。
6. 输出非敏感平台接入建议，不直接改造 RPA-automation-platform。
7. 完成后运行测试并说明验证结果。
```

### 11.3 修复运行失败

```text
真实运行失败了，请不要盲目重试。

请先对照 docs/rpa-migration-pitfalls-and-solutions.md、影刀金标准和 pitfall-ledger.md 分析：
1. 是否命中历史问题。
2. 卡在哪个业务步骤。
3. 根因是什么。
4. 最小修复是什么。
5. 需要补哪些测试或诊断。
6. 修复后如何做最小验证和完整验证。
```

### 11.4 更新 Skill 和长期问题库

```text
这次迁移出现了新的通用经验，请更新长期问题库和 xbot-playwright-migration skill。

要求：
1. 先更新 docs/rpa-migration-pitfalls-and-solutions.md。
2. 如果有通用价值，再更新 xbot-playwright-migration 的 pitfall-ledger 或 prompt-templates。
3. 不写真实账号、群 ID、Token、本机路径。
4. 把坑写成：现象、根因、成功修复、验证方式、复用条件。
5. 更新后运行 skill 校验。
```

## 12. 让 Codex 协助提交 GitHub

如果开发同事不熟悉 GitHub，可以在确认测试通过后，把下面这段指令直接交给 Codex。

注意：只有明确授权时才让 Codex 提交。提交前必须确认没有本地路径、账号、密钥、群 ID、业务文件等敏感内容。

```text
你必须帮我提交本次代码到 GitHub。

提交前请完成：
1. 检查两个仓库的 git status。
2. 检查本次改动是否只包含本任务相关代码、文档和测试。
3. 检查不要提交 .env.local.ps1、data、outputs、下载文件、日志、真实业务文件。
4. 扫描本次 staged diff，确认没有本机路径、账号、钉钉密钥、群 ID、Token、Webhook、Worker Token。
5. 运行相关测试。
6. 确认当前业务迁移文档已更新。
7. 确认 docs/rpa-migration-pitfalls-and-solutions.md 已记录本次遇到的问题和解决方案；如果没有新增通用坑，业务迁移文档里要写明。
8. 确认 docs/migration-deliverable-standard.md 要求的交付物已齐全。
9. 如果有通用经验，确认 xbot-playwright-migration 的 pitfall-ledger 或 prompt-templates 已更新。
10. 确认 GitHub 账号是 202010917129。

如果检查通过：
1. 分别提交 RPA-playwright-automations 和 RPA-automation-platform 中和本任务相关的改动。
2. commit message 使用清晰的英文动词开头，例如 feat/docs/fix/test。
3. 推送到当前业务分支。
4. 最后告诉我：提交哈希、分支名、测试结果、是否有未提交文件、PR 链接。

如果检查不通过，不要提交，先告诉我原因。
```

## 13. 完成前自查

迁移完成前，同事需要逐项确认：

- [ ] 已使用 `xbot-playwright-migration` Skill 做前置分析。
- [ ] 已阅读影刀 `.flow.json` 和内嵌 Python。
- [ ] 已确认业务验收句。
- [ ] 已确认日期、门店、账号、平台范围。
- [ ] 已按业务目录隔离新任务。
- [ ] 已实现 Playwright 脚本。
- [ ] 已补测试。
- [ ] 已真实运行。
- [ ] 已提供非敏感平台接入建议。
- [ ] 已验证文件、数据或交付目标。
- [ ] 已更新业务迁移文档。
- [ ] 已更新长期问题库，或已在业务迁移文档说明本次没有新增通用坑。
- [ ] 如有新通用坑，已更新 Skill。
- [ ] 已按最终交付标准整理交付物。
- [ ] 已确认 GitHub 不包含本机配置和敏感信息。

满足以上检查后，这个业务迁移才算真正可交接。
