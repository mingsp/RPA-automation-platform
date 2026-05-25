from automation_platform.settings import Settings


def test_scheduler_is_disabled_by_default_until_explicitly_enabled(monkeypatch):
    monkeypatch.delenv("SPANAI_START_SCHEDULER", raising=False)

    settings = Settings.from_env()

    assert settings.start_scheduler is False


def test_scheduler_can_be_enabled_from_environment(monkeypatch):
    monkeypatch.setenv("SPANAI_START_SCHEDULER", "1")

    settings = Settings.from_env()

    assert settings.start_scheduler is True


def test_max_parallel_runs_can_be_configured_from_environment(monkeypatch):
    monkeypatch.setenv("SPANAI_MAX_PARALLEL_RUNS", "4")

    settings = Settings.from_env()

    assert settings.max_parallel_runs == 4
