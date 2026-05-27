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


def test_dingtalk_delivery_settings_can_be_configured_from_environment(monkeypatch):
    monkeypatch.setenv("SPANAI_DINGTALK_CLIENT_ID", "client-id")
    monkeypatch.setenv("SPANAI_DINGTALK_CLIENT_SECRET", "top-secret")
    monkeypatch.setenv("SPANAI_DINGTALK_ROBOT_CODE", "robot-code")
    monkeypatch.setenv("SPANAI_DINGTALK_OPEN_CONVERSATION_ID", "conversation-id")

    settings = Settings.from_env()

    assert settings.dingtalk.is_configured is True
    assert settings.dingtalk.app_key == "client-id"
    assert settings.dingtalk.robot_code == "robot-code"
    assert "top-secret" not in repr(settings.dingtalk)


def test_dingtalk_delivery_can_target_chat_id_without_enterprise_robot(monkeypatch):
    monkeypatch.setenv("SPANAI_DINGTALK_CLIENT_ID", "client-id")
    monkeypatch.setenv("SPANAI_DINGTALK_CLIENT_SECRET", "top-secret")
    monkeypatch.setenv("SPANAI_DINGTALK_CHAT_ID", "chat-id")
    monkeypatch.delenv("SPANAI_DINGTALK_ROBOT_CODE", raising=False)
    monkeypatch.delenv("SPANAI_DINGTALK_OPEN_CONVERSATION_ID", raising=False)

    settings = Settings.from_env()

    assert settings.dingtalk.is_configured is True
    assert settings.dingtalk.chat_id == "chat-id"
