from automation_platform.store import RunStore


def test_run_store_creates_and_completes_runs(tmp_path):
    store = RunStore(tmp_path / "runs.sqlite3")
    run = store.create_run("finance-weekly-export")

    assert run.id > 0
    assert run.job_id == "finance-weekly-export"
    assert run.status == "queued"

    running = store.mark_running(run.id, log_file=tmp_path / "run.log")
    assert running.status == "running"
    assert running.log_file == str(tmp_path / "run.log")

    finished = store.finish_run(
        run.id,
        status="success",
        return_code=0,
        manifest_path=tmp_path / "manifest.json",
        artifacts=[str(tmp_path / "taobao.xlsx"), str(tmp_path / "jd.xlsx")],
    )

    assert finished.status == "success"
    assert finished.return_code == 0
    assert finished.manifest_path == str(tmp_path / "manifest.json")
    assert finished.artifacts == [str(tmp_path / "taobao.xlsx"), str(tmp_path / "jd.xlsx")]
    assert finished.finished_at is not None


def test_run_store_lists_runs_newest_first(tmp_path):
    store = RunStore(tmp_path / "runs.sqlite3")
    first = store.create_run("first-job")
    second = store.create_run("second-job")

    runs = store.list_runs()

    assert [run.id for run in runs] == [second.id, first.id]
    assert store.get_run(first.id).job_id == "first-job"
    assert store.list_runs_for_job("second-job")[0].id == second.id


def test_run_store_records_failures(tmp_path):
    store = RunStore(tmp_path / "runs.sqlite3")
    run = store.create_run("finance-weekly-export")

    failed = store.finish_run(run.id, status="failed", return_code=2, error="download timeout")

    assert failed.status == "failed"
    assert failed.return_code == 2
    assert failed.error == "download timeout"


def test_run_store_records_business_steps(tmp_path):
    store = RunStore(tmp_path / "runs.sqlite3")
    run = store.create_run("finance-weekly-export")

    step = store.upsert_run_step(
        run.id,
        step_key="taobao_select_date",
        step_name="选择账单日期",
        status="success",
        started_at="2026-06-04T01:00:00+00:00",
        ended_at="2026-06-04T01:00:03+00:00",
        duration_ms=3000,
        business_summary="已选择上周一到上周日",
        evidence={"screenshot": "step.png"},
    )
    steps = store.list_run_steps(run.id)

    assert step.step_name == "选择账单日期"
    assert steps[0].status == "success"
    assert steps[0].evidence_json == {"screenshot": "step.png"}

    assert store.clear_runs() == 1
    assert store.list_run_steps(run.id) == []
