import json

import httpx
import pytest

from automation_platform.delivery.dingtalk import (
    DingtalkDeliveryError,
    DingtalkFileDelivery,
)
from automation_platform.settings import DingtalkSettings


def make_settings() -> DingtalkSettings:
    return DingtalkSettings(
        app_key="app-key",
        app_secret="app-secret",
        robot_code="robot-code",
        open_conversation_id="conversation-id",
    )


def test_dingtalk_delivery_uploads_file_and_sends_sample_file_message(tmp_path):
    artifact = tmp_path / "taobao.xlsx"
    artifact.write_bytes(b"fake workbook")
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.path == "/v1.0/oauth2/accessToken":
            assert json.loads(request.content) == {
                "appKey": "app-key",
                "appSecret": "app-secret",
            }
            return httpx.Response(200, json={"accessToken": "access-token", "expireIn": 7200})
        if request.url.path == "/media/upload":
            assert request.url.params["access_token"] == "access-token"
            assert request.url.params["type"] == "file"
            assert "multipart/form-data" in request.headers["content-type"]
            assert b"fake workbook" in request.content
            return httpx.Response(200, json={"errcode": 0, "errmsg": "ok", "media_id": "@media"})
        if request.url.path == "/v1.0/robot/groupMessages/send":
            assert request.headers["x-acs-dingtalk-access-token"] == "access-token"
            payload = json.loads(request.content)
            assert payload["msgKey"] == "sampleFile"
            assert payload["robotCode"] == "robot-code"
            assert payload["openConversationId"] == "conversation-id"
            assert json.loads(payload["msgParam"]) == {
                "mediaId": "@media",
                "fileName": "taobao.xlsx",
                "fileType": "xlsx",
            }
            return httpx.Response(200, json={"processQueryKey": "process-key"})
        raise AssertionError(f"Unexpected request: {request.url}")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    delivery = DingtalkFileDelivery(make_settings(), http_client=client)

    receipts = delivery.deliver_files([artifact])

    assert [call.url.path for call in calls] == [
        "/v1.0/oauth2/accessToken",
        "/media/upload",
        "/v1.0/robot/groupMessages/send",
    ]
    assert receipts[0].artifact_name == "taobao.xlsx"
    assert receipts[0].external_id == "process-key"


def test_dingtalk_delivery_can_send_file_to_chat_id_without_robot_code(tmp_path):
    artifact = tmp_path / "taobao.xlsx"
    artifact.write_bytes(b"fake workbook")
    settings = DingtalkSettings(
        app_key="app-key",
        app_secret="app-secret",
        chat_id="chat-id",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1.0/oauth2/accessToken":
            return httpx.Response(200, json={"accessToken": "access-token", "expireIn": 7200})
        if request.url.path == "/media/upload":
            return httpx.Response(200, json={"errcode": 0, "errmsg": "ok", "media_id": "@media"})
        if request.url.path == "/chat/send":
            assert request.url.params["access_token"] == "access-token"
            assert json.loads(request.content) == {
                "chatid": "chat-id",
                "msg": {
                    "msgtype": "file",
                    "file": {"media_id": "@media"},
                },
            }
            return httpx.Response(200, json={"errcode": 0, "errmsg": "ok", "messageId": "message-id"})
        raise AssertionError(f"Unexpected request: {request.url}")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    delivery = DingtalkFileDelivery(settings, http_client=client)

    receipts = delivery.deliver_files([artifact])

    assert receipts[0].external_id == "message-id"


def test_dingtalk_delivery_prefers_chat_id_when_both_targets_exist(tmp_path):
    artifact = tmp_path / "taobao.xlsx"
    artifact.write_bytes(b"fake workbook")
    settings = DingtalkSettings(
        app_key="app-key",
        app_secret="app-secret",
        robot_code="robot-code",
        open_conversation_id="conversation-id",
        chat_id="legacy-chat-id",
    )
    paths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        paths.append(request.url.path)
        if request.url.path == "/v1.0/oauth2/accessToken":
            return httpx.Response(200, json={"accessToken": "access-token", "expireIn": 7200})
        if request.url.path == "/media/upload":
            return httpx.Response(200, json={"errcode": 0, "errmsg": "ok", "media_id": "@media"})
        if request.url.path == "/chat/send":
            payload = json.loads(request.content)
            assert payload["chatid"] == "legacy-chat-id"
            return httpx.Response(200, json={"errcode": 0, "errmsg": "ok", "messageId": "message-id"})
        raise AssertionError(f"Unexpected request: {request.url}")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    delivery = DingtalkFileDelivery(settings, http_client=client)

    receipts = delivery.deliver_files([artifact])

    assert "/v1.0/robot/groupMessages/send" not in paths
    assert receipts[0].external_id == "message-id"


def test_dingtalk_delivery_raises_clear_error_when_upload_fails(tmp_path):
    artifact = tmp_path / "taobao.xlsx"
    artifact.write_bytes(b"fake workbook")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1.0/oauth2/accessToken":
            return httpx.Response(200, json={"accessToken": "access-token", "expireIn": 7200})
        return httpx.Response(200, json={"errcode": 40001, "errmsg": "invalid media"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    delivery = DingtalkFileDelivery(make_settings(), http_client=client)

    with pytest.raises(DingtalkDeliveryError, match="invalid media"):
        delivery.deliver_files([artifact])


def test_dingtalk_delivery_includes_response_body_for_http_errors(tmp_path):
    artifact = tmp_path / "taobao.xlsx"
    artifact.write_bytes(b"fake workbook")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1.0/oauth2/accessToken":
            return httpx.Response(200, json={"accessToken": "access-token", "expireIn": 7200})
        if request.url.path == "/media/upload":
            return httpx.Response(200, json={"errcode": 0, "errmsg": "ok", "media_id": "@media"})
        return httpx.Response(
            400,
            json={"code": "invalid.openConversationId", "message": "无效的openConversationId"},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    delivery = DingtalkFileDelivery(make_settings(), http_client=client)

    with pytest.raises(DingtalkDeliveryError, match="invalid.openConversationId"):
        delivery.deliver_files([artifact])


def test_dingtalk_delivery_wraps_network_errors_with_action(tmp_path):
    artifact = tmp_path / "taobao.xlsx"
    artifact.write_bytes(b"fake workbook")

    def handler(_request: httpx.Request) -> httpx.Response:
        raise OSError(0, "Error")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    delivery = DingtalkFileDelivery(make_settings(), http_client=client)

    with pytest.raises(DingtalkDeliveryError, match="get DingTalk access token"):
        delivery.deliver_files([artifact])
