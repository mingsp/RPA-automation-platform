from pathlib import Path

import pytest

from automation_platform.registry import RegistryError, load_registry


def write_registry(script_repo: Path, content: str) -> None:
    registry_dir = script_repo / "registry"
    registry_dir.mkdir(parents=True)
    (registry_dir / "finance-weekly-export.yaml").write_text(content, encoding="utf-8")


def write_nested_registry(script_repo: Path, content: str) -> None:
    registry_dir = script_repo / "registry" / "t1" / "attendance"
    registry_dir.mkdir(parents=True)
    (registry_dir / "t1-qnh-absence-history-export.yaml").write_text(content, encoding="utf-8")


def test_load_registry_reads_finance_job_and_resolves_paths(tmp_path):
    write_registry(
        tmp_path,
        """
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
  artifact_root: packages/finance-processing/outputs
resources:
  - chrome-profile:default
  - account:taobao
retry:
  max_attempts: 1
  retry_interval_seconds: 300
""",
    )

    jobs = load_registry(tmp_path)

    assert len(jobs) == 1
    job = jobs[0]
    assert job.id == "finance-weekly-export"
    assert job.name == "财务周数据导出"
    assert job.enabled is True
    assert job.schedule.day_of_week == "monday"
    assert job.runtime.type == "conda"
    assert job.runtime.env == "qnh-playwright"
    assert job.working_directory == Path("packages/finance-processing")
    assert job.resolved_working_directory == tmp_path / "packages" / "finance-processing"
    assert job.command == ("python", "scripts/run_weekly_finance_exports.py")
    assert job.outputs.artifact_root == Path("packages/finance-processing/outputs")
    assert job.resources == ("chrome-profile:default", "account:taobao")


def test_load_registry_keeps_disabled_jobs_visible(tmp_path):
    write_registry(
        tmp_path,
        """
id: disabled-job
name: Disabled Job
category: finance
owner: automation
enabled: false
schedule:
  type: manual
runtime:
  type: local
working_directory: .
command:
  - python
  - fake.py
outputs:
  artifact_root: outputs/disabled
retry:
  max_attempts: 1
  retry_interval_seconds: 60
""",
    )

    jobs = load_registry(tmp_path)

    assert jobs[0].id == "disabled-job"
    assert jobs[0].enabled is False
    assert jobs[0].schedule.type == "manual"


def test_load_registry_reads_nested_business_registry_files(tmp_path):
    write_nested_registry(
        tmp_path,
        """
id: t1-qnh-absence-history-export
name: QNH Absence History Export
category: t1
folder: attendance
description: Export QNH range-based absence data and import it into MySQL.
owner: T-1 Automation
enabled: false
schedule:
  type: manual
runtime:
  type: python
working_directory: packages/t1-processing
command:
  - scripts/run_qnh_absence_history_export.py
outputs:
  artifact_root: packages/t1-processing/outputs
resources:
  - skill:qnh-et-token
  - database:qnh-data
retry:
  max_attempts: 1
  retry_interval_seconds: 300
""",
    )

    jobs = load_registry(tmp_path)

    assert len(jobs) == 1
    job = jobs[0]
    assert job.id == "t1-qnh-absence-history-export"
    assert job.category == "t1"
    assert job.folder == "attendance"
    assert job.runtime.type == "python"
    assert job.source_file == tmp_path / "registry" / "t1" / "attendance" / "t1-qnh-absence-history-export.yaml"


def test_load_registry_rejects_missing_required_fields(tmp_path):
    write_registry(
        tmp_path,
        """
id: broken-job
name: Broken Job
category: finance
enabled: true
""",
    )

    with pytest.raises(RegistryError) as exc:
        load_registry(tmp_path)

    assert "owner" in str(exc.value)
    assert "command" in str(exc.value)
