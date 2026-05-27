# Enterprise Automation Platform Redesign

## Date

2026-05-27

## Background

SpanAI is migrating existing Yingdao/XBot RPA workflows and new Playwright automations into one long-lived internal platform. Finance weekly export is only the first workflow. The platform must be designed as an enterprise automation operations system from the beginning, so new migrations can be added by registration and standard contracts rather than by redesigning pages each time.

The current prototype exposes too many implementation details on operator pages, such as worker pools, resource locks, CDP endpoints, runtime commands, manifests, and local paths. These details are useful for administrators and developers, but they should not be the primary language for business users.

## Product Positioning

The platform is an internal automation operations platform for discovering, running, monitoring, reviewing, and handing off business automation tasks.

Business users should see:

- what business task is available;
- who owns it;
- when it runs;
- what business period it covers;
- whether it succeeded;
- what files were produced;
- whether files were delivered;
- what business-readable issue needs attention.

They should not need to understand browser debugging, Python environments, command lines, resource locks, manifests, or local machine paths to operate a task.

## Design Principles

1. **Business pages use business language.** Technical constraints move to diagnostics and system management.
2. **One platform, many business domains.** Finance, realtime, T-1, store, product, report, and future RPA migrations use the same platform shape.
3. **Migration is a first-class workflow.** Yingdao/XBot package, video, selectors, Python scripts, sample files, and migration notes should be tracked as project assets.
4. **Every run leaves an audit trail.** The platform records status, business period, generated files, delivery state, failure summary, and operator actions.
5. **Execution details remain available, not prominent.** Developers can still inspect logs, manifests, environment checks, and runner details from admin/diagnostic surfaces.

## Information Architecture

### Workbench

The first page answers: what needs attention today?

It shows:

- task health summary;
- running and waiting tasks;
- recent failures;
- latest delivered files;
- upcoming scheduled runs;
- business domains currently onboarded.

No technical implementation wording should appear here.

### Automation Catalog

This replaces "script directory" as the primary task listing.

Each row shows:

- automation name;
- business domain;
- owner;
- schedule;
- last result;
- delivery status;
- quick run action.

Technical fields such as runtime, command, working directory, and artifact root are hidden from the default table. They can appear in an administrator diagnostics section.

### Automation Detail

This page explains one automation from a business perspective:

- purpose;
- business owner;
- run schedule;
- expected output;
- delivery channel;
- recent runs;
- known notes or migration status.

The primary action is "Run now". Secondary actions can include "View records" and "View files".

### Run History

This page tracks every execution.

Default columns:

- run number;
- automation;
- business period;
- result;
- started time;
- completed time;
- files;
- delivery.

Developer-only values such as return code can be moved into run detail diagnostics.

### Run Detail

The first section is a business result summary:

- result;
- automation name;
- business period;
- generated files;
- delivery result;
- failure summary if any.

The second section is a simple progress timeline:

1. queued;
2. running;
3. files generated;
4. delivered.

Detailed logs and manifest downloads remain available in a diagnostics block lower on the page.

### File Delivery

This replaces "artifact center" for business users.

It shows final business files:

- file name;
- automation;
- business period;
- generated time;
- delivery status;
- download action.

Raw staging files and manifests stay in diagnostics.

### Exception Center

This page collects failed runs and common issues:

- login expired;
- page changed;
- export record limit reached;
- download did not finish;
- file validation failed;
- DingTalk delivery failed.

Each issue should show a plain-language cause and next action before showing technical logs.

### Migration Center

This page tracks upcoming and in-progress migrations:

- source system: Yingdao/XBot package, video only, or new automation;
- business domain;
- migration status;
- known traps;
- owner;
- next validation step.

Existing XBot package exports are treated as high-value source assets because they expose visual flow order, selector names, waits, branches, downloads, and custom Python code.

### System Management

This section is for administrators and developers.

It may show:

- execution machine health;
- browser profile status;
- account environment;
- concurrency capacity;
- resource conflicts;
- local paths;
- Python environment;
- CDP endpoint;
- raw logs and manifests.

This is the only area where technical constraints should be visible.

## Business Object Model

### BusinessDomain

Examples: finance, realtime, T-1, product activity, store data, report delivery.

The domain groups automations for navigation, ownership, and reporting.

### Automation

The business-facing definition of a repeatable task.

It includes:

- name;
- domain;
- owner;
- purpose;
- schedule;
- expected outputs;
- delivery target;
- status.

The existing `AutomationJob` remains the internal execution definition, but the UI should present it through an `Automation` view model.

### Run

One execution of an automation.

Business-facing fields:

- run id;
- automation name;
- business period;
- status;
- started/completed time;
- output count;
- delivery state;
- issue summary.

### FileDelivery

The final file handoff state.

It includes:

- file name;
- business period;
- automation;
- created time;
- delivery channel;
- delivery status.

### MigrationItem

A migration work item for an existing or new automation.

It includes:

- source asset type;
- current stage;
- known traps;
- target automation;
- next action.

## Architecture Direction

The internal architecture should be layered as follows:

```mermaid
flowchart TB
  BusinessUI["Business UI"]
  BusinessVM["Business View Models"]
  Control["Control Plane"]
  Execution["Execution Plane"]
  SDK["Automation Package Contract"]
  Artifacts["File And Delivery Pipeline"]
  Diagnostics["System Diagnostics"]

  BusinessUI --> BusinessVM
  BusinessVM --> Control
  Control --> Execution
  Execution --> SDK
  SDK --> Artifacts
  Control --> Artifacts
  Diagnostics --> Control
  Diagnostics --> Execution
  Diagnostics --> Artifacts
```

### Business UI

Templates and routes that use operator-facing language.

### Business View Models

A translation layer from internal job/run/artifact/settings records into business concepts. This is where technical status becomes human status.

Examples:

- `finance` becomes `财务数据`;
- `success` becomes `成功`;
- resource conflicts become `账号或执行环境被占用`;
- manifest path becomes `运行明细文件`.

### Control Plane

Keeps registry loading, run store access, scheduling, and queue control.

### Execution Plane

Keeps runner, dispatcher, worker slots, resource conflict handling, and runtime adapters.

### Automation Package Contract

Every automation package should continue producing a manifest and final files. Future packages should also expose business metadata such as business period, output type, and validation summary.

### File And Delivery Pipeline

Handles final files, local storage, DingTalk delivery, future retention, and delivery status.

### Diagnostics

Shows technical details for administrators without making them the default platform language.

## Migration Workflow Standard

Existing Yingdao/XBot migrations should follow this order:

1. collect full project package;
2. inspect visual flow export and custom Python modules;
3. use video only to confirm runtime pop-ups and page behavior;
4. rebuild the flow as a Playwright package;
5. add file/date/business validation;
6. register the automation;
7. run through the platform;
8. record traps and validation results in GitHub issues.

If only video exists, migration is slower and riskier. The requester must provide a precise click-by-click process and expected outputs.

## UI Language Rules

Business pages should avoid these terms:

- CDP;
- WebSocket;
- conda;
- command;
- runtime;
- worker;
- resource lock;
- manifest;
- local path;
- return code.

Preferred terms:

- 账号环境;
- 执行机器;
- 并行能力;
- 文件结果;
- 推送状态;
- 异常原因;
- 业务周期;
- 负责人;
- 下次运行时间;
- 运行明细.

## First Refactor Scope

This first platform refactor should not rebuild the entire backend. It should introduce the new business-facing model while preserving the existing working runner.

Required changes:

1. Rename business navigation:
   - 控制台 -> 工作台;
   - 脚本目录 -> 自动化目录;
   - 产物中心 -> 文件交付;
   - 环境检查 -> 系统管理.
2. Add business view models that translate jobs, runs, artifacts, and settings into operator-facing labels.
3. Remove technical fields from default business pages.
4. Keep logs, manifests, command, runtime, and environment details in diagnostics sections.
5. Update tests so they assert business language rather than technical language.

## Later Phases

### Phase 2: Migration Center

Add a page for tracking Yingdao/XBot package migrations, source assets, traps, validation runs, and next actions.

### Phase 3: Exception Center

Add failure classification and business-readable recovery suggestions.

### Phase 4: Scheduling And Permissions

Add page-level schedule controls, role-based actions, and audit trail.

### Phase 5: Shared Execution Environment

Move from local-first execution toward a stable execution machine or server deployment.

## Acceptance Criteria For First Refactor

- Default pages no longer expose technical constraints to business users.
- The platform still lists and runs `finance-weekly-export`.
- Run detail still provides access to files, logs, and manifest, but diagnostics are visually secondary.
- Existing API behavior remains compatible.
- Platform tests pass.
- The design supports adding new migrated automations without redesigning the page structure.
