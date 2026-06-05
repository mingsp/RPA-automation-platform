from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .registry import AutomationJob
from .settings import Settings
from .store import ArtifactRecord, RunRecord, RunStepRecord


DAY_LABELS = {
    "monday": "周一",
    "tuesday": "周二",
    "wednesday": "周三",
    "thursday": "周四",
    "friday": "周五",
    "saturday": "周六",
    "sunday": "周日",
}

CATEGORY_LABELS = {
    "finance": "财务数据",
    "realtime": "实时数据",
    "t1": "T-1 数据",
    "t-1": "T-1 数据",
    "product": "商品活动",
    "store": "门店数据",
    "report": "报表交付",
}

DIRECTORY_META = {
    "finance": {
        "name": "财务数据",
        "description": "财务账单、结算对账、文件交付和后续财务自动化任务。",
        "order": 10,
    },
    "realtime": {
        "name": "实时数据",
        "description": "门店经营、订单和履约相关的实时数据采集任务。",
        "order": 20,
    },
    "t1": {
        "name": "T-1 数据",
        "description": "按上一业务日沉淀的经营数据、报表和异常处理任务。",
        "order": 30,
    },
}

FOLDER_META = {
    ("finance", "weekly-billing"): {
        "name": "周账单采集",
        "description": "每周汇总上一周淘宝闪购、京东秒送、抖音来客账单，并交付财务确认。",
        "order": 10,
    },
    ("finance", "invoice"): {
        "name": "发票管理",
        "description": "财务发票开具、下载、核验和交付相关自动化任务。",
        "order": 20,
    },
    ("finance", "reconciliation"): {
        "name": "对账复核",
        "description": "财务对账、差异复核和结果沉淀相关自动化任务。",
        "order": 30,
    },
    ("finance", "settlement"): {
        "name": "结算处理",
        "description": "结算文件采集、处理和交付相关自动化任务。",
        "order": 40,
    },
    ("finance", "general"): {
        "name": "财务自动化",
        "description": "财务域下尚未细分目录的自动化任务。",
        "order": 90,
    },
    ("realtime", "store-sales"): {
        "name": "门店实时数据",
        "description": "门店经营、销售和履约相关实时采集任务。",
        "order": 10,
    },
    ("realtime", "order-monitor"): {
        "name": "订单实时监控",
        "description": "订单状态、履约进度和异常监控相关自动化任务。",
        "order": 20,
    },
    ("realtime", "general"): {
        "name": "实时采集",
        "description": "实时数据域下待迁移的自动化任务。",
        "order": 90,
    },
    ("t1", "daily-report"): {
        "name": "T-1 日报",
        "description": "上一业务日经营数据、报表和文件交付任务。",
        "order": 10,
    },
    ("t1", "review"): {
        "name": "T-1 复核",
        "description": "上一业务日数据复核、差异检查和补偿处理任务。",
        "order": 20,
    },
    ("t1", "profit-loss"): {
        "name": "盈亏分析入库",
        "description": "牵牛花盈亏分析分渠道、全渠道等 T-1 口径数据入库任务。",
        "order": 30,
    },
    ("t1", "general"): {
        "name": "T-1 采集",
        "description": "T-1 数据域下待迁移的自动化任务。",
        "order": 90,
    },
}

STATUS_LABELS = {
    "queued": "待运行",
    "running": "运行中",
    "success": "成功",
    "failed": "异常",
    "configured": "已配置",
    "not_configured": "待配置",
    "ready": "正常",
    "pending": "待完善",
    "none": "暂无记录",
    "draft": "草稿",
    "local_verified": "本地已验证",
    "platform_verified": "平台已验证",
    "production_ready": "可上线",
    "scheduled": "已定时",
    "manual_guard": "人工盯跑",
    "paused": "已暂停",
    "blocked": "阻塞",
}

TASK_TYPE_LABELS = {
    "playwright": "页面采集任务",
    "pure_script": "文件生成任务",
    "api_ingest": "数据入库任务",
    "file_export": "文件导出",
    "mixed": "混合流程",
}

DEFAULT_WORKER = "财务执行机 1"

TASK_BLUEPRINTS = {
    "finance-weekly-export": {
        "task_type": "playwright",
        "production_status": "scheduled",
        "default_worker": DEFAULT_WORKER,
        "business_goal": "每周完成淘宝闪购、京东秒送、抖音来客三端财务账单采集、文件处理和钉钉交付。",
        "input_channels": ("三端商家后台登录态", "上周一到上周日账单时间", "任务级钉钉交付目标"),
        "output_channels": ("淘宝处理后账单文件", "京东原始账单文件", "抖音来客原始账单文件", "钉钉群文件推送回执"),
        "risks": ("淘宝导出大文件耗时较长，必须防重复提交", "页面弹窗和登录态失效会导致流程中断", "下载完成前不能误判任务成功"),
        "steps": (
            "打开淘宝闪购账单页",
            "选择上周一到上周日",
            "选择全部门店",
            "搜索并提交淘宝导出",
            "提交京东账单导出",
            "提交抖音来客账单导出",
            "轮询下载结果",
            "处理文件并校验",
            "推送钉钉",
        ),
    },
    "finance-taobao-eleme-invoice": {
        "task_type": "playwright",
        "production_status": "manual_guard",
        "default_worker": DEFAULT_WORKER,
        "business_goal": "迁移淘宝饿了么财务开票流程，完成指定发票类型的申请、结果记录和后续交付准备。",
        "input_channels": ("饿了么商家后台登录态", "开票总账号权限", "发票抬头和费用类型"),
        "output_channels": ("开票申请结果", "运行结果记录", "后续可交付文件或记录"),
        "risks": ("账号切换和风控弹窗需要严格按原流程执行", "发票类型较多，必须保留清晰步骤证据", "发票只能按业务周期开具，生产执行必须人工盯跑"),
        "steps": (
            "确认浏览器登录环境",
            "切换到开票总账号",
            "进入饿了么开票服务",
            "读取发票抬头列表",
            "提交技术服务费发票",
            "提交门店推广费发票",
            "提交增值服务费发票",
            "恢复个人工作账号",
            "记录开票结果",
        ),
    },
    "finance-delivery-fee-export": {
        "task_type": "pure_script",
        "production_status": "scheduled",
        "default_worker": "服务器自动执行",
        "business_goal": "从数据库查询并生成美团配送费数据文件，按任务配置推送到目标群。",
        "input_channels": ("数据库只读连接", "业务日期参数", "任务级钉钉交付目标"),
        "output_channels": ("美团配送费 Excel", "钉钉群文件推送回执", "运行结果记录"),
        "risks": ("生产配置切换后禁止手动误触发", "查询口径需要和原任务保持一致"),
        "steps": ("确认配送费数据范围", "查询美团配送费数据", "汇总门店配送费", "生成财务文件", "推送到目标群"),
    },
    "finance-cost-price-export": {
        "task_type": "pure_script",
        "production_status": "scheduled",
        "default_worker": "服务器自动执行",
        "business_goal": "从数据库导出美团成本价数据文件，供财务进行成本核对。",
        "input_channels": ("数据库只读连接", "业务日期参数", "任务级钉钉交付目标"),
        "output_channels": ("美团成本价 Excel", "钉钉群文件推送回执", "运行结果记录"),
        "risks": ("生产配置切换后禁止手动误触发", "导出字段和排序需要持续对齐业务样例"),
        "steps": ("确认成本价数据范围", "查询美团成本价数据", "汇总门店成本价", "生成财务文件", "推送到目标群"),
    },
    "finance-profit-loss-by-channel-ingest": {
        "task_type": "api_ingest",
        "production_status": "paused",
        "default_worker": "服务器自动执行",
        "business_goal": "拉取牵牛花盈亏分析分渠道数据，并按日期和门店维度幂等入库。",
        "input_channels": ("牵牛花访问凭证", "门店列表", "目标数据库"),
        "output_channels": ("分渠道盈亏分析入库结果", "入库行数摘要", "运行结果记录"),
        "risks": ("必须覆盖截止 T-2 的 33 天窗口，不能只跑单日", "每日入库要幂等，避免重复数据", "运行日志可观测性补齐前先不启用自动定时"),
        "steps": ("确认采集日期范围", "获取门店列表", "按天采集分渠道盈亏数据", "校验分渠道数据", "更新分渠道入库结果", "记录入库摘要"),
    },
    "finance-profit-loss-all-channel-ingest": {
        "task_type": "api_ingest",
        "production_status": "paused",
        "default_worker": "服务器自动执行",
        "business_goal": "拉取牵牛花盈亏分析全渠道数据，并按日期和门店维度幂等入库。",
        "input_channels": ("牵牛花访问凭证", "门店列表", "目标数据库"),
        "output_channels": ("全渠道盈亏分析入库结果", "入库行数摘要", "运行结果记录"),
        "risks": ("必须覆盖截止 T-2 的 33 天窗口，不能只跑单日", "每日入库要幂等，避免重复数据", "运行日志可观测性补齐前先不启用自动定时"),
        "steps": ("确认采集日期范围", "获取门店列表", "按天采集全渠道盈亏数据", "校验全渠道数据", "更新全渠道入库结果", "记录入库摘要"),
    },
}


PLATFORM_MODULES = (
    {
        "key": "catalog",
        "name": "自动化目录",
        "summary": "按业务域、任务组和具体任务管理所有迁移结果，避免任务数量增长后失控。",
        "owner": "平台管理员",
        "maturity": "已接入",
        "capabilities": ("业务目录", "任务分组", "负责人", "生产状态", "运行入口"),
    },
    {
        "key": "execution",
        "name": "执行记录",
        "summary": "记录每次运行的排队、执行、完成、文件和异常，支持业务追溯。",
        "owner": "任务维护人",
        "maturity": "已接入",
        "capabilities": ("运行状态", "业务周期", "日志", "结果清单", "异常原因"),
    },
    {
        "key": "evidence",
        "name": "证据中心",
        "summary": "集中保存输出文件、关键截图、日志和推送回执，方便还原任务执行过程。",
        "owner": "运维/排障人员",
        "maturity": "建设中",
        "capabilities": ("文件下载", "截图证据", "推送回执", "数据库写入摘要", "失败快照"),
    },
    {
        "key": "worker",
        "name": "执行电脑中心",
        "summary": "按电脑、账号、负责人和资源锁管理执行环境，确保任务归属清晰。",
        "owner": "平台管理员",
        "maturity": "建设中",
        "capabilities": ("Worker 归属", "资源标签", "并行能力", "登录环境", "负责任务"),
    },
    {
        "key": "schedule",
        "name": "调度中心",
        "summary": "读取历史定时任务表并与平台计划对照，后续逐步接管生产调度。",
        "owner": "平台管理员",
        "maturity": "只读接入",
        "capabilities": ("平台计划", "历史原计划", "差异核对", "人工确认", "调度接管"),
    },
    {
        "key": "configuration",
        "name": "系统管理",
        "summary": "管理交付目标、任务交付关系、浏览器登录环境和执行记录。",
        "owner": "平台管理员",
        "maturity": "已接入",
        "capabilities": ("钉钉目标", "任务绑定", "登录环境", "执行记录清理"),
    },
)


@dataclass(frozen=True)
class BusinessMetric:
    key: str
    label: str
    value: str
    helper: str


@dataclass(frozen=True)
class BusinessArea:
    key: str
    name: str
    status: str
    status_label: str
    primary_metric: str
    summary: str


@dataclass(frozen=True)
class BusinessDomain:
    key: str
    name: str
    automation_count: int


@dataclass(frozen=True)
class AutomationCard:
    id: str
    name: str
    domain: str
    folder: str
    description: str
    owner: str
    task_type_label: str
    default_worker: str
    production_status: str
    production_status_label: str
    schedule: str
    enabled: bool
    latest_status: str
    latest_status_label: str
    delivery: str


@dataclass(frozen=True)
class AutomationFolder:
    key: str
    name: str
    description: str
    status: str
    status_label: str
    automation_count: int
    enabled_count: int
    jobs: tuple[AutomationCard, ...]


@dataclass(frozen=True)
class AutomationDirectory:
    key: str
    name: str
    description: str
    status: str
    status_label: str
    automation_count: int
    enabled_count: int
    folder_count: int
    folders: tuple[AutomationFolder, ...]


@dataclass(frozen=True)
class RunListItem:
    id: int
    job_id: str
    automation_name: str
    status: str
    status_label: str
    business_period: str
    started_at: str
    finished_at: str
    output_count: int
    delivery: str


@dataclass(frozen=True)
class FileDeliveryItem:
    run_id: int
    artifact_index: int
    job_id: str
    automation_name: str
    name: str
    status: str
    status_label: str
    business_period: str
    size_label: str
    finished_at: str
    delivery: str


@dataclass(frozen=True)
class PlatformPlane:
    key: str
    name: str
    status: str
    summary: str
    primary_metric: str


@dataclass(frozen=True)
class IntegrationChannel:
    key: str
    name: str
    status: str
    summary: str


@dataclass(frozen=True)
class TimelineStep:
    key: str
    label: str
    state: str
    timestamp: str | None = None


@dataclass(frozen=True)
class PlatformOverview:
    metrics: dict[str, int]
    planes: tuple[PlatformPlane, ...]
    integration_channels: tuple[IntegrationChannel, ...]
    resource_names: tuple[str, ...]
    headline_metrics: tuple[BusinessMetric, ...] = ()
    business_areas: tuple[BusinessArea, ...] = ()
    business_domains: tuple[BusinessDomain, ...] = ()
    automation_directories: tuple[AutomationDirectory, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "metrics": dict(self.metrics),
            "planes": [asdict(plane) for plane in self.planes],
            "integrations": [asdict(channel) for channel in self.integration_channels],
            "resources": list(self.resource_names),
            "headline_metrics": [asdict(metric) for metric in self.headline_metrics],
            "business_areas": [asdict(area) for area in self.business_areas],
            "business_domains": [asdict(domain) for domain in self.business_domains],
            "automation_directories": [asdict(directory) for directory in self.automation_directories],
        }


def build_platform_overview(
    jobs: list[AutomationJob],
    runs: list[RunRecord],
    artifacts: list[ArtifactRecord],
    settings: Settings,
) -> PlatformOverview:
    resource_names = tuple(sorted({resource for job in jobs for resource in job.resources}))
    latest_runs = latest_runs_by_job(jobs, runs)
    metrics = {
        "jobs": len(jobs),
        "enabled_jobs": sum(1 for job in jobs if job.enabled),
        "success_runs": sum(1 for run in runs if run.status == "success"),
        "failed_runs": sum(1 for run in runs if run.status == "failed"),
        "running_runs": sum(1 for run in runs if run.status in {"queued", "running"}),
        "queued_runs": sum(1 for run in runs if run.status == "queued"),
        "max_parallel_runs": settings.max_parallel_runs,
        "artifacts": len(artifacts),
        "resource_locks": len(resource_names),
    }
    dingtalk_configured = settings.dingtalk.is_configured
    delivery_status = "ready" if dingtalk_configured else "pending"
    delivery_summary = "钉钉文件推送已接入" if dingtalk_configured else "钉钉、通知和后续外部分发"
    planes = (
        PlatformPlane("control", "任务管理", "ready", "自动化目录、负责人和运行安排", str(metrics["jobs"])),
        PlatformPlane("execution", "运行跟踪", "ready", "排队、并行处理和异常记录", str(settings.max_parallel_runs)),
        PlatformPlane("artifact", "文件交付", "ready", "最终文件、运行明细和下载入口", str(metrics["artifacts"])),
        PlatformPlane("delivery", "推送通道", delivery_status, delivery_summary, "1" if dingtalk_configured else "0"),
    )
    dingtalk_status = "configured" if dingtalk_configured else "not_configured"
    if dingtalk_configured and settings.dingtalk.chat_id:
        dingtalk_summary = "使用已验证的群会话通道推送成功文件"
    elif dingtalk_configured:
        dingtalk_summary = "使用企业内部应用机器人推送成功文件"
    else:
        dingtalk_summary = "等待应用凭证、会话 ID 和推送规则"
    integrations = (
        IntegrationChannel("dingtalk", "钉钉", dingtalk_status, dingtalk_summary),
    )
    return PlatformOverview(
        metrics=metrics,
        planes=planes,
        integration_channels=integrations,
        resource_names=resource_names,
        headline_metrics=(
            BusinessMetric("automations", "自动化任务", str(metrics["jobs"]), "已接入平台的业务任务"),
            BusinessMetric("enabled", "可运行任务", str(metrics["enabled_jobs"]), "当前允许业务触发"),
            BusinessMetric("running", "运行中", str(metrics["running_runs"]), "正在处理或等待处理"),
            BusinessMetric("failed", "异常记录", str(metrics["failed_runs"]), "需要处理或重跑"),
            BusinessMetric("files", "文件结果", str(metrics["artifacts"]), "已生成的业务文件"),
            BusinessMetric("parallel", "并行能力", str(metrics["max_parallel_runs"]), "同一时间可处理的任务数"),
        ),
        business_areas=(
            BusinessArea("catalog", "自动化目录", "ready", "正常", str(metrics["jobs"]), "统一查看已接入和待接入的业务自动化。"),
            BusinessArea("runs", "运行跟踪", "ready", "正常", str(metrics["running_runs"]), "记录每次运行的结果、文件和异常。"),
            BusinessArea("files", "文件交付", "ready", "正常", str(metrics["artifacts"]), "集中查看最终文件和推送结果。"),
            BusinessArea("delivery", "钉钉推送", delivery_status, STATUS_LABELS[delivery_status], "已接入" if dingtalk_configured else "待配置", delivery_summary),
        ),
        business_domains=_business_domains(jobs),
        automation_directories=build_automation_directories(jobs, latest_runs, settings),
    )


def run_timeline(run: RunRecord) -> tuple[TimelineStep, ...]:
    queued_state = "done"
    running_state = _state_from_timestamp(run.started_at, run.status in {"queued"})
    finished_state = _state_from_timestamp(run.finished_at, run.status in {"queued", "running"})
    artifact_state = "done" if run.artifacts else ("waiting" if run.status in {"queued", "running"} else "empty")
    if run.status == "failed":
        finished_state = "failed"
    return (
        TimelineStep("queued", "排队", queued_state, run.created_at),
        TimelineStep("running", "执行", running_state, run.started_at),
        TimelineStep("finished", "完成", finished_state, run.finished_at),
        TimelineStep("files", "文件", artifact_state, run.finished_at),
    )


def business_steps_for_job(job: AutomationJob) -> tuple[dict[str, Any], ...]:
    steps = job.steps or tuple(TASK_BLUEPRINTS.get(job.id, {}).get("steps", ()))
    return tuple(
        {
            "key": _step_key(index, name),
            "name": name,
            "order": index + 1,
            "description": _step_description(job, name),
            "lane": _step_lane(job, name),
            "lane_label": _step_lane_label(_step_lane(job, name)),
            "stage": _step_stage(job, index, len(steps)),
            "expected_result": _step_expected_result(job, name),
            "operator_hint": _step_operator_hint(job, name),
            "evidence_type": _step_evidence_type(job, name),
            "guardrail": _step_guardrail(job, name),
        }
        for index, name in enumerate(steps)
    )


def run_business_steps(
    job: AutomationJob,
    recorded_steps: list[RunStepRecord],
    run: RunRecord | None = None,
) -> tuple[dict[str, Any], ...]:
    recorded_by_key = {step.step_key: step for step in recorded_steps}
    result: list[dict[str, Any]] = []
    for step in business_steps_for_job(job):
        recorded = recorded_by_key.get(step["key"]) or _recorded_by_name(recorded_steps, step["name"])
        result.append(_business_step_state(step, recorded, run))
    extra_keys = {step["key"] for step in result}
    for recorded in recorded_steps:
        if result and recorded.step_key == "task_execution":
            continue
        if recorded.step_key not in extra_keys and not any(item["name"] == recorded.step_name for item in result):
            result.append(_business_step_state({"key": recorded.step_key, "name": recorded.step_name, "order": len(result) + 1, "description": ""}, recorded, run))
    return tuple(result)


def job_process_flow(job: AutomationJob) -> dict[str, Any]:
    steps = list(business_steps_for_job(job))
    lane_keys = _ordered_lanes(steps)
    return {
        "summary": {
            "step_count": len(steps),
            "lane_count": len(lane_keys),
            "task_type": task_type(job),
            "task_type_label": task_type_label(job),
            "default_worker": default_worker(job),
        },
        "lanes": [{"key": key, "label": _step_lane_label(key), "description": _lane_description(key)} for key in lane_keys],
        "nodes": steps,
        "edges": _step_edges(steps),
        "reading_order": "按节点编号从左到右阅读；同一泳道代表同一类业务动作，便于维护时快速定位页面操作、结果整理、结果交付或入库节点。",
    }


def job_flow_maintenance(job: AutomationJob) -> dict[str, Any]:
    steps = list(business_steps_for_job(job))
    step_count = len(steps)
    return {
        "summary": {
            "title": "任务流程维护",
            "description": "集中查看任务流程、执行进度、结果证据和异常处理信息，确保任务接入后仍然可看、可懂、可排查。",
            "step_count": step_count,
            "evidence_contract_count": len(job_observability_contract(job)),
        },
        "layers": (
            {
                "key": "blueprint",
                "name": "任务流程",
                "status": "ready" if step_count else "pending",
                "purpose": "运行前看清这个任务要做什么、按什么顺序做、由谁维护。",
                "platform_view": "任务详情",
                "maintenance_value": "任务多起来后，维护人不用先读代码，也能理解业务流程。",
            },
            {
                "key": "runtime",
                "name": "运行进度",
                "status": "ready",
                "purpose": "运行中看清当前走到哪一步、哪些步骤完成、哪里正在等待。",
                "platform_view": "执行详情",
                "maintenance_value": "定位卡点时先看业务节点，再看日志，减少无效排查。",
            },
            {
                "key": "evidence",
                "name": "结果证据",
                "status": "ready",
                "purpose": "把截图、日志、文件、入库行数、推送回执沉淀到运行记录里。",
                "platform_view": "执行详情",
                "maintenance_value": "即使看不到现场操作，也能通过证据还原关键结果。",
            },
            {
                "key": "failure_replay",
                "name": "异常处理",
                "status": "ready",
                "purpose": "失败时直接展示失败步骤、最后成功步骤、错误原因和安全处理建议。",
                "platform_view": "执行详情",
                "maintenance_value": "让新接手同事能按平台提示排查，不从整段日志里盲找。",
            },
        ),
        "step_contracts": tuple(
            {
                "name": step["name"],
                "lane": step["lane_label"],
                "stage": step["stage"],
                "expected_evidence": step["evidence_type"],
                "guardrail": step["guardrail"],
            }
            for step in steps
        ),
    }


def run_failure_diagnostic(run: RunRecord, job: AutomationJob, recorded_steps: list[RunStepRecord]) -> dict[str, Any]:
    steps = list(run_business_steps(job, recorded_steps, run))
    failed_step = next((step for step in steps if step.get("status") == "failed"), None)
    last_success = next((step for step in reversed(steps) if step.get("status") == "success"), None)
    has_failure = run.status == "failed" or failed_step is not None
    retry_risk = _retry_risk_text(job, failed_step)
    return {
        "has_failure": has_failure,
        "title": "异常处理",
        "summary": _failure_summary(run, failed_step),
        "failed_step": _diagnostic_step(failed_step),
        "last_success_step": _diagnostic_step(last_success),
        "error": failed_step.get("error") if failed_step else run.error,
        "log_summary": _run_log_summary(run),
        "safe_next_action": _safe_next_action(job, failed_step, run),
        "retry_risk": retry_risk,
        "needs_manual_check": task_type(job) == "playwright" or "开票" in job.name or bool(retry_risk),
    }


def run_execution_visual(run: RunRecord, job: AutomationJob, recorded_steps: list[RunStepRecord]) -> dict[str, Any]:
    steps = list(run_business_steps(job, recorded_steps, run))
    counts = _step_status_counts(steps)
    current_step = _current_step(steps, run.status)
    total = len(steps)
    completed = counts["success"]
    progress = int(round((completed / total) * 100)) if total else 0
    if run.status == "success" and total:
        progress = 100
    evidence_count = sum(1 for step in steps if step.get("evidence"))
    return {
        "summary": {
            "progress_percent": progress,
            "step_count": total,
            "success_count": counts["success"],
            "running_count": counts["running"],
            "failed_count": counts["failed"],
            "pending_count": counts["pending"],
            "evidence_count": evidence_count,
            "artifact_count": len(run.artifacts or []),
            "has_manifest": bool(run.manifest_path),
            "has_log": bool(run.log_file),
        },
        "current_step": current_step,
        "lanes": [{"key": key, "label": _step_lane_label(key), "description": _lane_description(key)} for key in _ordered_lanes(steps)],
        "nodes": steps,
        "edges": _step_edges(steps),
        "operator_message": _run_operator_message(run, current_step),
    }


def platform_modules() -> tuple[dict[str, Any], ...]:
    return tuple(dict(module) for module in PLATFORM_MODULES)


def job_business_profile(job: AutomationJob) -> dict[str, Any]:
    blueprint = _blueprint(job)
    return {
        "goal": str(blueprint.get("business_goal") or default_job_description(job)),
        "task_identity": (
            {"label": "任务 ID", "value": job.id},
            {"label": "业务目录", "value": f"{category_label(job.category)} / {folder_label(job.category, job.folder)}"},
            {"label": "任务类型", "value": task_type_label(job)},
            {"label": "维护人", "value": job.maintainer or job.owner},
        ),
        "input_channels": _tuple_text(blueprint.get("input_channels")) or _default_inputs(job),
        "output_channels": _tuple_text(blueprint.get("output_channels")) or _default_outputs(job),
    }


def job_execution_policy(job: AutomationJob) -> dict[str, Any]:
    is_page_task = task_type(job) == "playwright"
    return {
        "trigger_mode": "平台派发或人工触发",
        "default_worker": default_worker(job),
        "parallel_policy": "同资源锁任务串行，不冲突任务允许并行",
        "login_environment": "复用执行电脑本机已登录 Chrome Profile" if is_page_task else "不依赖浏览器登录态",
        "retry_policy": f"最多 {job.retry.max_attempts} 次，间隔 {job.retry.retry_interval_seconds} 秒",
        "artifact_policy": "每次运行必须回传日志、结果清单和产出文件；页面自动化任务应逐步补关键截图。",
    }


def job_production_checklist(job: AutomationJob, delivery_configured: bool) -> tuple[dict[str, Any], ...]:
    is_page_task = task_type(job) == "playwright"
    is_ingest = task_type(job) == "api_ingest"
    items = [
        ("registry", "任务已登记到 registry", True, "任务能在平台目录中出现。"),
        ("worker", "默认执行电脑已明确", default_worker(job) != "待分配", default_worker(job)),
        ("schedule", "运行计划已声明", job.schedule.type != "manual", schedule_label(job)),
        ("delivery", "交付目标已配置", delivery_configured or is_ingest, "文件推送任务必须绑定钉钉或其他交付目标。"),
        ("manifest", "运行结果清单已纳入验收", True, "用于追溯业务周期、文件和结果。"),
    ]
    if is_page_task:
        items.extend(
            [
                ("login", "浏览器登录态可复用", True, "生产前需在目标 Worker 上验证账号长期有效。"),
                ("screenshots", "关键步骤截图已规划", True, "失败时必须能定位页面状态。"),
            ]
        )
    if is_ingest:
        items.extend(
            [
                ("idempotency", "入库幂等策略已明确", True, "按日期和业务维度替换或去重。"),
                ("database", "生产数据库配置待上线切换", production_status(job) in {"production_ready", "scheduled"}, "上线前确认库、表、账号和权限。"),
            ]
        )
    return tuple(_checklist_item(*item) for item in items)


def job_observability_contract(job: AutomationJob) -> tuple[dict[str, Any], ...]:
    base = [
        ("run_log", "执行日志", "必须保存完整任务日志，失败时用于定位异常。"),
        ("manifest", "运行结果清单", "记录业务周期、输出文件、推送结果和关键统计。"),
        ("artifact", "结果文件", "文件导出任务必须上传最终业务文件。"),
    ]
    if task_type(job) == "playwright":
        base.extend(
            [
                ("step_events", "业务步骤事件", "每个关键点击、等待、下载和推送节点应逐步上报。"),
                ("screenshots", "关键截图", "开始、参数确认、提交、失败和完成节点应保留截图。"),
            ]
        )
    if task_type(job) == "api_ingest":
        base.extend(
            [
                ("row_count", "入库行数摘要", "记录读取、清理、写入和覆盖的行数。"),
                ("idempotency", "幂等证据", "记录本次覆盖日期范围和去重条件。"),
            ]
        )
    return tuple({"key": key, "name": name, "description": description} for key, name, description in base)


def job_risk_controls(job: AutomationJob) -> tuple[dict[str, Any], ...]:
    risks = _tuple_text(_blueprint(job).get("risks"))
    if not risks:
        risks = (
            "配置缺失会导致任务无法交付到目标位置。",
            "执行环境变更可能导致本地登录态或数据库连接失效。",
            "任务上线前需要至少一次平台触发验收。",
        )
    return tuple(
        {
            "key": f"risk_{index + 1:02d}",
            "title": risk,
            "control": _risk_control_text(job, risk),
        }
        for index, risk in enumerate(risks)
    )


def job_documentation_links(job: AutomationJob) -> tuple[dict[str, Any], ...]:
    folder = job.folder or "general"
    return (
        {"label": "任务 README", "path": f"packages/{job.category}-processing/.../{job.id}/README.md", "status": "应维护"},
        {"label": "迁移 Skill", "path": f"packages/{job.category}-processing/.../{job.id}/skill/SKILL.md", "status": "应维护"},
        {"label": "踩坑记录", "path": "docs/rpa-migration-issues-and-solutions.md", "status": "持续更新"},
        {"label": "Registry 配置", "path": f"registry/{job.category}/{folder}/{job.id}.yaml", "status": "已读取"},
    )


def job_acceptance_criteria(job: AutomationJob) -> tuple[str, ...]:
    criteria = [
        "能从平台任务详情页触发或派发任务。",
        "运行完成后能在执行记录中看到状态、业务周期、日志和结果清单。",
        "失败时能定位到业务步骤、错误原因和必要证据。",
    ]
    if task_type(job) in {"playwright", "pure_script", "file_export"}:
        criteria.append("成功运行后能在文件交付中看到最终业务文件。")
    if task_type(job) == "api_ingest":
        criteria.append("成功运行后能看到写入行数、日期范围和幂等处理摘要。")
    if production_status(job) == "manual_guard":
        criteria.append("生产执行前必须完成业务人工确认，并由负责人盯跑。")
    elif production_status(job) not in {"production_ready", "scheduled"}:
        criteria.append("上线前必须补齐当前生产状态对应的阻塞项。")
    return tuple(criteria)


def job_resource_lock_items(job: AutomationJob) -> tuple[dict[str, str], ...]:
    return tuple(
        {
            "name": resource,
            "type": resource.split(":", 1)[0] if ":" in resource else "resource",
            "description": _resource_description(resource),
        }
        for resource in job.resources
    )


def _state_from_timestamp(timestamp: str | None, blocked: bool) -> str:
    if timestamp:
        return "done"
    return "waiting" if blocked else "empty"


def _blueprint(job: AutomationJob) -> dict[str, Any]:
    return TASK_BLUEPRINTS.get(job.id, {})


def _tuple_text(value: Any) -> tuple[str, ...]:
    if not value:
        return ()
    if isinstance(value, str):
        return (value,)
    return tuple(str(item) for item in value if str(item).strip())


def _default_inputs(job: AutomationJob) -> tuple[str, ...]:
    inputs = ["任务 registry 配置", "业务执行日期或周期"]
    if task_type(job) == "playwright":
        inputs.append("执行电脑本机浏览器登录态")
    if job.delivery_target:
        inputs.append("任务交付目标配置")
    return tuple(inputs)


def _default_outputs(job: AutomationJob) -> tuple[str, ...]:
    if task_type(job) == "api_ingest":
        return ("数据库写入结果", "运行结果清单", "任务日志")
    if task_type(job) in {"pure_script", "file_export", "playwright"}:
        return ("业务文件", "运行结果清单", "任务日志")
    return ("运行结果", "运行结果清单", "任务日志")


def _checklist_item(key: str, label: str, passed: bool, detail: str) -> dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "status": "success" if passed else "pending",
        "status_label": "已具备" if passed else "待补齐",
        "detail": detail,
    }


def _risk_control_text(job: AutomationJob, risk: str) -> str:
    if "重复" in risk or "幂等" in risk:
        return "通过任务锁、导出任务接管、唯一键或日期维度替换避免重复执行造成重复数据。"
    if "登录" in risk or "弹窗" in risk or "风控" in risk:
        return "严格参考原任务标准流程，失败时保留截图和页面状态，再进入人工处理。"
    if "数据库" in risk or "生产库" in risk:
        return "开发和测试使用独立配置，上线前只切换配置文件并做最小权限校验。"
    if task_type(job) == "playwright":
        return "通过业务步骤、截图和结果清单把页面操作变成可追溯证据。"
    return "通过配置清单、运行日志和结果清单在上线前完成复核。"


def _resource_description(resource: str) -> str:
    if resource.startswith("account:"):
        return "平台账号或业务账号资源，同一账号相关任务默认需要串行。"
    if resource.startswith("chrome-profile:"):
        return "浏览器登录环境资源，页面自动化任务需要复用。"
    if resource.startswith("output:"):
        return "文件输出目录资源，避免并发写入互相覆盖。"
    if resource.startswith("database:"):
        return "数据库连接资源，入库任务需要按权限和幂等策略执行。"
    return "任务声明的共享资源锁。"


def build_automation_cards(
    jobs: list[AutomationJob],
    latest_runs: dict[str, RunRecord | None],
    settings: Settings,
) -> tuple[AutomationCard, ...]:
    return tuple(
        AutomationCard(
            id=job.id,
            name=job.name,
            domain=category_label(job.category),
            folder=folder_label(job.category, job.folder),
            description=job.description or default_job_description(job),
            owner=job.owner,
            task_type_label=task_type_label(job),
            default_worker=default_worker(job),
            production_status=production_status(job),
            production_status_label=status_label(production_status(job)),
            schedule=schedule_label(job),
            enabled=job.enabled,
            latest_status=(latest_runs.get(job.id).status if latest_runs.get(job.id) else "none"),
            latest_status_label=(status_label(latest_runs[job.id].status) if latest_runs.get(job.id) else "暂无记录"),
            delivery=job_delivery_label(job, settings, latest_runs.get(job.id)),
        )
        for job in jobs
    )


def build_automation_directories(
    jobs: list[AutomationJob],
    latest_runs: dict[str, RunRecord | None],
    settings: Settings,
    *,
    include_empty: bool = True,
) -> tuple[AutomationDirectory, ...]:
    cards_by_id = {card.id: card for card in build_automation_cards(jobs, latest_runs, settings)}
    grouped: dict[str, dict[str, list[AutomationCard]]] = {}
    for job in jobs:
        category = _normalized_category(job.category)
        job_folder_key = folder_key(job)
        grouped.setdefault(category, {}).setdefault(job_folder_key, []).append(cards_by_id[job.id])

    directory_keys = set(grouped)
    if include_empty:
        directory_keys.update(DIRECTORY_META)

    directories: list[AutomationDirectory] = []
    for directory_key in sorted(directory_keys, key=_directory_order):
        folder_map = grouped.get(directory_key, {})
        folders = tuple(
            _build_folder(directory_key, key, cards)
            for key, cards in sorted(folder_map.items(), key=lambda item: _folder_order(directory_key, item[0]))
        )
        cards = tuple(card for folder in folders for card in folder.jobs)
        status, label = _aggregate_status(cards, empty_label="待接入")
        directories.append(
            AutomationDirectory(
                key=directory_key,
                name=directory_name(directory_key),
                description=directory_description(directory_key),
                status=status,
                status_label=label,
                automation_count=len(cards),
                enabled_count=sum(1 for card in cards if card.enabled),
                folder_count=len(folders),
                folders=folders,
            )
        )
    return tuple(directories)


def build_run_items(
    runs: list[RunRecord],
    jobs_by_id: dict[str, AutomationJob],
    settings: Settings,
) -> tuple[RunListItem, ...]:
    return tuple(
        RunListItem(
            id=run.id,
            job_id=run.job_id,
            automation_name=_job_name(jobs_by_id, run.job_id),
            status=run.status,
            status_label=status_label(run.status),
            business_period=business_period(run),
            started_at=run.started_at or run.created_at,
            finished_at=run.finished_at or "",
            output_count=len(run.artifacts or []),
            delivery=run_delivery_label(jobs_by_id.get(run.job_id), settings, run) if run.status == "success" else "未交付",
        )
        for run in runs
    )


def build_file_delivery_items(
    artifacts: list[ArtifactRecord],
    runs_by_id: dict[int, RunRecord],
    jobs_by_id: dict[str, AutomationJob],
    settings: Settings,
) -> tuple[FileDeliveryItem, ...]:
    items: list[FileDeliveryItem] = []
    for artifact in artifacts:
        run = runs_by_id.get(artifact.run_id)
        items.append(
            FileDeliveryItem(
                run_id=artifact.run_id,
                artifact_index=artifact.artifact_index,
                job_id=artifact.job_id,
                automation_name=_job_name(jobs_by_id, artifact.job_id),
                name=artifact.name,
                status=artifact.status,
                status_label=status_label(artifact.status),
                business_period=business_period(run) if run else "未记录",
                size_label=_size_label(artifact.size_bytes),
                finished_at=artifact.finished_at or artifact.created_at,
                delivery=artifact_delivery_label(jobs_by_id.get(artifact.job_id), settings) if artifact.status == "success" else "未交付",
            )
        )
    return tuple(items)


def category_label(category: str) -> str:
    return CATEGORY_LABELS.get(category.lower(), category)


def directory_name(category: str) -> str:
    key = _normalized_category(category)
    return str(DIRECTORY_META.get(key, {}).get("name") or category_label(key))


def directory_description(category: str) -> str:
    key = _normalized_category(category)
    return str(DIRECTORY_META.get(key, {}).get("description") or f"{category_label(key)}相关自动化任务。")


def folder_key(job: AutomationJob) -> str:
    value = (job.folder or "general").strip().lower()
    return value or "general"


def folder_label(category: str, folder: str | None) -> str:
    key = (_normalized_category(category), (folder or "general").strip().lower() or "general")
    meta = FOLDER_META.get(key)
    if meta:
        return str(meta["name"])
    if folder:
        return folder
    return "通用任务"


def folder_description(category: str, folder: str | None) -> str:
    key = (_normalized_category(category), (folder or "general").strip().lower() or "general")
    meta = FOLDER_META.get(key)
    if meta:
        return str(meta["description"])
    return f"{folder_label(category, folder)}目录下的自动化任务。"


def default_job_description(job: AutomationJob) -> str:
    return f"{category_label(job.category)}下的{job.name}任务。"


def status_label(status: str) -> str:
    return STATUS_LABELS.get(status, status)


def schedule_label(job: AutomationJob) -> str:
    if job.schedule.type == "weekly":
        day = DAY_LABELS.get((job.schedule.day_of_week or "").lower(), job.schedule.day_of_week or "")
        time = job.schedule.time or ""
        return f"每{day} {time}".strip()
    if job.schedule.type == "manual":
        return "手动运行"
    if job.schedule.type == "daily":
        return f"每天 {job.schedule.time or ''}".strip()
    if job.schedule.type == "monthly":
        return f"每月{job.schedule.day_of_month or ''}日 {job.schedule.time or ''}".strip()
    if job.schedule.type == "cron":
        return f"cron {job.schedule.cron or ''}".strip()
    return job.schedule.type or "未设置"


def task_type(job: AutomationJob) -> str:
    return job.task_type or str(TASK_BLUEPRINTS.get(job.id, {}).get("task_type") or "mixed")


def task_type_label(job: AutomationJob) -> str:
    return TASK_TYPE_LABELS.get(task_type(job), task_type(job))


def default_worker(job: AutomationJob) -> str:
    return job.default_worker or str(TASK_BLUEPRINTS.get(job.id, {}).get("default_worker") or "待分配")


def production_status(job: AutomationJob) -> str:
    return job.production_status or str(TASK_BLUEPRINTS.get(job.id, {}).get("production_status") or ("scheduled" if job.enabled else "draft"))


def delivery_label(settings: Settings) -> str:
    return "钉钉文件推送" if settings.dingtalk.is_configured else "待配置文件推送"


def job_delivery_label(job: AutomationJob, settings: Settings, latest_run: RunRecord | None = None) -> str:
    if _job_writes_database(job):
        return "数据库入库已完成" if latest_run and latest_run.status == "success" else "数据库入库"
    if latest_run and latest_run.status == "success":
        return "文件已产出并交付" if latest_run.artifacts else "任务已完成"
    if settings.dingtalk.is_configured:
        return "钉钉文件推送"
    return "任务交付目标已绑定" if job.delivery_target else "待配置交付目标"


def run_delivery_label(job: AutomationJob | None, settings: Settings, run: RunRecord) -> str:
    if job and _job_writes_database(job):
        return "数据库入库已完成"
    if run.artifacts:
        return "文件已产出并交付"
    if settings.dingtalk.is_configured:
        return "钉钉文件推送"
    return "任务已完成"


def artifact_delivery_label(job: AutomationJob | None, settings: Settings) -> str:
    if job and _job_writes_database(job):
        return "数据库入库已完成"
    if settings.dingtalk.is_configured:
        return "钉钉文件推送"
    return "文件已产出并交付"


def _job_writes_database(job: AutomationJob) -> bool:
    if task_type(job) == "api_ingest":
        return True
    if str(job.delivery_target or "").startswith("database:"):
        return True
    resources = tuple(job.resources or ())
    return any(resource.startswith("database:") for resource in resources) and ("ingest" in job.id or "入库" in job.name)


def business_period(run: RunRecord | None) -> str:
    if run is None:
        return "未记录"
    payload = _manifest_payload(run)
    if not payload:
        return "未记录"
    start = payload.get("week_start") or payload.get("start_date")
    end = payload.get("week_end") or payload.get("end_date")
    if start and end:
        return f"{start} 至 {end}"
    return "未记录"


def _business_domains(jobs: list[AutomationJob]) -> tuple[BusinessDomain, ...]:
    counts: dict[str, int] = {}
    for job in jobs:
        counts[job.category] = counts.get(job.category, 0) + 1
    return tuple(
        BusinessDomain(key=key, name=category_label(key), automation_count=count)
        for key, count in sorted(counts.items())
    )


def latest_runs_by_job(jobs: list[AutomationJob], runs: list[RunRecord]) -> dict[str, RunRecord | None]:
    latest: dict[str, RunRecord | None] = {job.id: None for job in jobs}
    for run in runs:
        if run.job_id in latest and latest[run.job_id] is None:
            latest[run.job_id] = run
    return latest


def _build_folder(category: str, key: str, cards: list[AutomationCard]) -> AutomationFolder:
    status, label = _aggregate_status(tuple(cards), empty_label="待接入")
    return AutomationFolder(
        key=key,
        name=folder_label(category, key),
        description=folder_description(category, key),
        status=status,
        status_label=label,
        automation_count=len(cards),
        enabled_count=sum(1 for card in cards if card.enabled),
        jobs=tuple(sorted(cards, key=lambda card: card.name)),
    )


def _aggregate_status(cards: tuple[AutomationCard, ...], *, empty_label: str) -> tuple[str, str]:
    if not cards:
        return "pending", empty_label
    statuses = {card.latest_status for card in cards}
    if statuses & {"queued", "running"}:
        return "running", "运行中"
    if "failed" in statuses:
        return "failed", "有异常"
    return "ready", "已接入"


def _normalized_category(category: str) -> str:
    value = category.lower()
    return "t1" if value == "t-1" else value


def _directory_order(key: str) -> tuple[int, str]:
    return int(DIRECTORY_META.get(key, {}).get("order", 1000)), key


def _folder_order(category: str, key: str) -> tuple[int, str]:
    return int(FOLDER_META.get((category, key), {}).get("order", 1000)), key


def _job_name(jobs_by_id: dict[str, AutomationJob], job_id: str) -> str:
    return jobs_by_id[job_id].name if job_id in jobs_by_id else job_id


def _manifest_payload(run: RunRecord) -> dict[str, Any]:
    if not run.manifest_path:
        return {}
    path = Path(run.manifest_path)
    if not path.exists() or not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def _size_label(size_bytes: int | None) -> str:
    if size_bytes is None:
        return ""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / 1024 / 1024:.1f} MB"


def _step_key(index: int, name: str) -> str:
    safe = "".join(character.lower() if character.isalnum() else "_" for character in name)
    safe = "_".join(part for part in safe.split("_") if part)
    return f"step_{index + 1:02d}_{safe[:32]}" if safe else f"step_{index + 1:02d}"


def _step_description(job: AutomationJob, name: str) -> str:
    if task_type(job) == "playwright":
        return f"页面操作：{name}"
    if task_type(job) == "api_ingest":
        return f"数据入库：{name}"
    if task_type(job) == "pure_script":
        return f"文件生成：{name}"
    return name


def _step_lane(job: AutomationJob, name: str) -> str:
    text = name.lower()
    if task_type(job) == "playwright":
        if any(keyword in name for keyword in ("打开", "进入", "切换", "选择", "搜索", "提交", "刷新")):
            return "page_action"
        if any(keyword in name for keyword in ("轮询", "等待", "下载")):
            return "wait_download"
        if any(keyword in name for keyword in ("处理", "校验", "写入")):
            return "data_processing"
        if any(keyword in name for keyword in ("推送", "交付")):
            return "delivery"
        return "page_action"
    if task_type(job) == "api_ingest":
        if any(keyword in name for keyword in ("读取", "获取", "拉取", "循环")) or "cookie" in text:
            return "data_fetch"
        if any(keyword in name for keyword in ("入库", "写入", "替换")):
            return "database_write"
        return "data_processing"
    if task_type(job) in {"pure_script", "file_export"}:
        if any(keyword in name for keyword in ("查询", "读取")):
            return "data_fetch"
        if any(keyword in name for keyword in ("生成", "汇总")):
            return "data_processing"
        if any(keyword in name for keyword in ("推送", "交付")):
            return "delivery"
        return "script_action"
    return "script_action"


def _step_lane_label(lane: str) -> str:
    labels = {
        "page_action": "页面操作",
        "wait_download": "等待与下载",
        "script_action": "业务处理",
        "data_fetch": "获取数据",
        "data_processing": "整理数据",
        "database_write": "写入结果",
        "delivery": "结果交付",
    }
    return labels.get(lane, lane)


def _lane_description(lane: str) -> str:
    descriptions = {
        "page_action": "按业务流程完成页面操作。",
        "wait_download": "等待导出完成并取得结果。",
        "script_action": "执行任务中的业务处理。",
        "data_fetch": "从业务系统取得本次数据。",
        "data_processing": "按业务规则整理结果。",
        "database_write": "把结果写入目标数据表。",
        "delivery": "把结果交付到目标位置。",
    }
    return descriptions.get(lane, "任务流程中的业务动作。")


def _step_stage(job: AutomationJob, index: int, total: int) -> str:
    if total <= 1:
        return "执行"
    if index == 0:
        return "启动"
    if index == total - 1:
        return "收尾"
    if task_type(job) == "playwright":
        return "页面采集"
    if task_type(job) == "api_ingest":
        return "读取入库"
    return "业务处理"


def _step_expected_result(job: AutomationJob, name: str) -> str:
    if any(keyword in name for keyword in ("打开", "进入", "切换")):
        return "目标页面或账号环境已进入，后续步骤可继续执行。"
    if any(keyword in name for keyword in ("选择", "搜索")):
        return "页面筛选条件已按业务周期和范围确认。"
    if any(keyword in name for keyword in ("提交", "导出")):
        return "导出或申请任务已真实触发，并记录可等待的任务状态。"
    if any(keyword in name for keyword in ("轮询", "等待", "下载")):
        return "异步任务完成，文件已落盘或结果已可读取。"
    if any(keyword in name for keyword in ("处理", "校验", "汇总", "生成")):
        return "业务数据已按任务规则处理，并形成可交付结果。"
    if any(keyword in name for keyword in ("入库", "写入", "替换")):
        return "数据已按日期和业务维度幂等写入，行数摘要可追溯。"
    if any(keyword in name for keyword in ("推送", "交付")):
        return "结果已发送到任务绑定目标，并保留推送回执。"
    if task_type(job) == "api_ingest":
        return "数据采集或入库动作完成，并保留运行记录。"
    return "当前业务动作完成，并保留运行记录。"


def _step_operator_hint(job: AutomationJob, name: str) -> str:
    if task_type(job) == "playwright":
        if any(keyword in name for keyword in ("选择", "提交", "导出", "搜索")):
            return "按原任务的按钮顺序执行；页面未出现目标控件时先截图定位，不做无意义刷新。"
        if any(keyword in name for keyword in ("轮询", "等待", "下载")):
            return "导出已触发后只接管等待和定时查询，禁止重复提交同一导出任务。"
        return "复用执行电脑已登录环境，优先参考原任务标准步骤。"
    if task_type(job) == "api_ingest":
        return "先确认日期窗口、唯一键和测试库配置，成功后再切换生产库。"
    if task_type(job) in {"pure_script", "file_export"}:
        return "确认数据范围和交付目标后执行，结果应能在平台中追溯。"
    return "执行前确认业务范围和交付目标。"


def _step_evidence_type(job: AutomationJob, name: str) -> str:
    if task_type(job) == "playwright":
        if any(keyword in name for keyword in ("打开", "选择", "搜索", "提交", "导出")):
            return "关键截图 + 步骤日志"
        if any(keyword in name for keyword in ("轮询", "等待", "下载")):
            return "下载记录 + 文件路径"
        return "步骤日志"
    if task_type(job) == "api_ingest":
        if any(keyword in name for keyword in ("入库", "写入", "替换")):
            return "入库行数 + 幂等摘要"
        return "接口响应摘要"
    if any(keyword in name for keyword in ("推送", "交付")):
        return "推送回执"
    if any(keyword in name for keyword in ("生成", "导出")):
        return "结果文件"
    return "运行记录"


def _step_guardrail(job: AutomationJob, name: str) -> str:
    if any(keyword in name for keyword in ("导出", "提交", "下载", "轮询", "等待")):
        return "必须先判断已有导出状态，已在执行时只等待，不重复触发。"
    if any(keyword in name for keyword in ("入库", "写入", "替换")):
        return "必须记录日期范围、唯一键和影响行数，避免重复入库。"
    if task_type(job) == "playwright":
        return "严格按原任务标准动作执行，失败优先截图和诊断，不盲目重试。"
    return "必须保留可追溯的运行记录，生产切换只调整任务配置。"


def _ordered_lanes(steps: list[dict[str, Any]]) -> tuple[str, ...]:
    preferred = ("page_action", "wait_download", "script_action", "data_fetch", "data_processing", "database_write", "delivery")
    present = {str(step.get("lane") or "script_action") for step in steps}
    ordered = [lane for lane in preferred if lane in present]
    ordered.extend(sorted(present - set(ordered)))
    return tuple(ordered)


def _step_edges(steps: list[dict[str, Any]]) -> list[dict[str, str]]:
    return [
        {
            "from": str(steps[index]["key"]),
            "to": str(steps[index + 1]["key"]),
            "label": "下一步",
        }
        for index in range(max(0, len(steps) - 1))
    ]


def _step_status_counts(steps: list[dict[str, Any]]) -> dict[str, int]:
    counts = {"success": 0, "running": 0, "failed": 0, "pending": 0}
    for step in steps:
        status = str(step.get("status") or "pending")
        if status == "success":
            counts["success"] += 1
        elif status in {"running", "queued"}:
            counts["running"] += 1
        elif status == "failed":
            counts["failed"] += 1
        else:
            counts["pending"] += 1
    return counts


def _current_step(steps: list[dict[str, Any]], run_status: str) -> dict[str, Any] | None:
    if not steps:
        return None
    for status in ("running", "queued", "failed", "pending"):
        match = next((step for step in steps if step.get("status") == status), None)
        if match:
            return match
    if run_status == "success":
        return steps[-1]
    return steps[0]


def _run_operator_message(run: RunRecord, current_step: dict[str, Any] | None) -> str:
    if run.status == "success":
        return "本次运行已完成，可查看文件、结果清单、日志和交付结果。"
    if run.status == "failed":
        return "本次运行异常，请优先查看失败节点、错误原因和证据。"
    if current_step:
        return f"当前关注节点：{current_step.get('name')}。"
    return "等待执行电脑接收任务并上报步骤。"


def _diagnostic_step(step: dict[str, Any] | None) -> dict[str, Any] | None:
    if not step:
        return None
    return {
        "name": step.get("name"),
        "status": step.get("status"),
        "status_label": step.get("status_label"),
        "summary": step.get("business_summary") or step.get("description") or "",
        "evidence_summary": step.get("evidence_summary") or "",
        "error": step.get("error"),
    }


def _failure_summary(run: RunRecord, failed_step: dict[str, Any] | None) -> str:
    if failed_step:
        return f"本次运行在“{failed_step.get('name')}”步骤异常，优先查看该节点证据和运行日志。"
    if run.status == "failed":
        return "本次运行异常，但未定位到具体业务节点，请优先查看运行日志和结果清单。"
    return "本次运行未发现失败节点。"


def _run_log_summary(run: RunRecord) -> dict[str, Any]:
    if run.status != "failed":
        return {"available": False, "summary": "", "lines": []}
    if not run.log_file:
        return {"available": False, "summary": "暂无运行日志。", "lines": []}
    path = Path(run.log_file)
    if not path.exists() or not path.is_file():
        return {"available": False, "summary": "日志文件未回传。", "lines": []}
    try:
        lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return {"available": False, "summary": "日志读取失败。", "lines": []}
    tail = [line.strip() for line in lines[-120:] if line.strip()]
    keywords = ("error", "exception", "traceback", "failed", "timeout", "异常", "失败", "错误", "超时")
    matches = [line for line in tail if any(keyword in line.lower() for keyword in keywords)]
    excerpt = tuple(_compact_log_line(line) for line in (matches[-6:] or tail[-6:]))
    summary = run.error or (excerpt[-1] if excerpt else "任务异常，暂无可提取日志。")
    return {"available": bool(excerpt), "summary": _compact_log_line(summary), "lines": list(excerpt)}


def _compact_log_line(value: str, limit: int = 180) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= limit else f"{text[: limit - 1]}..."


def _safe_next_action(job: AutomationJob, failed_step: dict[str, Any] | None, run: RunRecord) -> str:
    name = str((failed_step or {}).get("name") or "")
    if task_type(job) == "playwright":
        if any(keyword in name for keyword in ("登录", "打开", "进入", "切换")):
            return "先在执行电脑确认浏览器登录态和页面状态，再从平台重新派发。"
        if any(keyword in name for keyword in ("导出", "提交", "下载", "等待", "轮询")):
            return "先确认平台是否已提交远端任务；如已提交，只接管等待和下载，不重复触发导出。"
        return "先查看失败节点截图、页面状态和日志，再按任务标准步骤复核。"
    if task_type(job) == "api_ingest":
        return "先确认日期窗口、目标库表、访问凭证状态和入库行数，再决定是否按同一日期窗口重跑。"
    if task_type(job) in {"pure_script", "file_export"}:
        return "先确认数据源、输出文件和交付目标；文件未生成时可重跑，已推送时需避免重复发送。"
    if run.error:
        return "先处理异常原因，再重新运行。"
    return "查看运行日志后再决定是否重跑。"


def _retry_risk_text(job: AutomationJob, failed_step: dict[str, Any] | None) -> str:
    name = str((failed_step or {}).get("name") or "")
    if "开票" in job.name:
        return "发票任务可能不可重复执行，必须人工确认后再重跑。"
    if any(keyword in name for keyword in ("导出", "提交", "推送", "交付")):
        return "该步骤可能已经触发外部动作，重跑前需确认是否会重复导出或重复推送。"
    if task_type(job) == "api_ingest":
        return "入库任务按日期和业务维度覆盖写入，重跑前需确认目标日期窗口正确。"
    return ""


def _recorded_by_name(steps: list[RunStepRecord], name: str) -> RunStepRecord | None:
    return next((step for step in steps if step.step_name == name), None)


def _business_step_state(
    step: dict[str, Any],
    recorded: RunStepRecord | None,
    run: RunRecord | None = None,
) -> dict[str, Any]:
    if not recorded:
        if run and run.status == "success":
            return {
                **step,
                "status": "success",
                "status_label": "成功",
                "started_at": run.started_at,
                "ended_at": run.finished_at,
                "duration_ms": None,
                "business_summary": "该业务节点已随本次运行完成。",
                "evidence": {},
                "error": None,
            }
        return {
            **step,
            "status": "pending",
            "status_label": "未开始",
            "started_at": None,
            "ended_at": None,
            "duration_ms": None,
            "business_summary": "",
            "evidence": {},
            "error": None,
        }
    display_status = recorded.status
    display_label = status_label(recorded.status)
    business_summary = recorded.business_summary or ""
    if run and run.status == "success" and recorded.status in {"running", "queued"}:
        display_status = "success"
        display_label = "成功"
        business_summary = business_summary or "该业务节点已随本次运行完成。"
    evidence = recorded.evidence_json or {}
    return {
        **step,
        "status": display_status,
        "status_label": display_label,
        "started_at": recorded.started_at,
        "ended_at": recorded.ended_at,
        "duration_ms": recorded.duration_ms,
        "business_summary": business_summary,
        "evidence": evidence,
        "evidence_summary": _step_evidence_summary(evidence),
        "error": recorded.error,
    }


def _step_evidence_summary(evidence: dict | None) -> str:
    if not evidence:
        return ""
    rows: list[str] = []
    date_start = evidence.get("date_start")
    date_end = evidence.get("date_end")
    if date_start and date_end:
        rows.append(f"周期：{date_start} 至 {date_end}")
    elif evidence.get("date"):
        rows.append(f"日期：{evidence['date']}")
    if "days" in evidence:
        rows.append(f"天数：{evidence['days']}")
    total_inserted = evidence.get("total_inserted_rows")
    if total_inserted is not None:
        rows.append(f"写入：{total_inserted} 行")
    elif evidence.get("inserted_rows") is not None:
        rows.append(f"写入：{evidence['inserted_rows']} 行")
    if evidence.get("fetched_rows") is not None:
        rows.append(f"读取：{evidence['fetched_rows']} 行")
    if evidence.get("deleted_rows") is not None:
        rows.append(f"覆盖：{evidence['deleted_rows']} 行")
    artifact = evidence.get("artifact") or evidence.get("file") or evidence.get("filename")
    if artifact:
        rows.append(f"文件：{Path(str(artifact)).name}")
    if evidence.get("screenshot"):
        rows.append("截图已回传")
    return "；".join(rows)
