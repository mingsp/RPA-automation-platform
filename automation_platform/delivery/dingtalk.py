from __future__ import annotations

import json
import mimetypes
from pathlib import Path
from typing import Iterable

import httpx

from automation_platform.registry import AutomationJob
from automation_platform.settings import DingtalkSettings
from automation_platform.store import RunRecord

from .models import DeliveryReceipt


SUPPORTED_FILE_TYPES = {"xlsx", "pdf", "zip", "rar", "doc", "docx"}


class DingtalkDeliveryError(RuntimeError):
    pass


class DingtalkFileDelivery:
    def __init__(
        self,
        settings: DingtalkSettings,
        http_client: httpx.Client | None = None,
    ) -> None:
        if not settings.is_configured:
            missing = ", ".join(settings.missing_fields)
            raise DingtalkDeliveryError(f"DingTalk delivery is not configured: {missing}")
        self.settings = settings
        self.http_client = http_client or httpx.Client(timeout=settings.timeout_seconds)

    def deliver_files(self, files: Iterable[Path]) -> list[DeliveryReceipt]:
        access_token = self._get_access_token()
        receipts: list[DeliveryReceipt] = []
        for file_path in files:
            path = Path(file_path)
            if not path.exists() or not path.is_file():
                raise DingtalkDeliveryError(f"Artifact file does not exist: {path.name}")
            file_type = _file_type(path)
            media_id = self._upload_file(access_token, path)
            delivery_id = self._send_file_message(
                access_token=access_token,
                media_id=media_id,
                file_name=path.name,
                file_type=file_type,
            )
            receipts.append(
                DeliveryReceipt(
                    channel="dingtalk",
                    artifact_path=str(path),
                    artifact_name=path.name,
                    external_id=delivery_id,
                )
            )
        return receipts

    def _get_access_token(self) -> str:
        response = _post(
            self.http_client,
            "get DingTalk access token",
            f"{self.settings.api_base_url}/v1.0/oauth2/accessToken",
            json={
                "appKey": self.settings.app_key,
                "appSecret": self.settings.app_secret,
            },
        )
        payload = _json_response(response, "get DingTalk access token")
        access_token = payload.get("accessToken")
        if not access_token:
            raise DingtalkDeliveryError(f"DingTalk access token response missing accessToken: {payload}")
        return str(access_token)

    def _upload_file(self, access_token: str, file_path: Path) -> str:
        content_type = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        with file_path.open("rb") as file_handle:
            response = _post(
                self.http_client,
                f"upload {file_path.name} to DingTalk",
                f"{self.settings.oapi_base_url}/media/upload",
                params={"access_token": access_token, "type": "file"},
                files={"media": (file_path.name, file_handle, content_type)},
            )
        payload = _json_response(response, f"upload {file_path.name} to DingTalk")
        if int(payload.get("errcode", 0)) != 0:
            message = payload.get("errmsg") or payload
            raise DingtalkDeliveryError(f"DingTalk media upload failed for {file_path.name}: {message}")
        media_id = payload.get("media_id")
        if not media_id:
            raise DingtalkDeliveryError(f"DingTalk media upload response missing media_id for {file_path.name}")
        return str(media_id)

    def _send_file_message(
        self,
        access_token: str,
        media_id: str,
        file_name: str,
        file_type: str,
    ) -> str:
        if self.settings.chat_id:
            return self._send_chat_file_message(access_token, media_id, file_name)
        if self.settings.robot_code and self.settings.open_conversation_id:
            return self._send_robot_file_message(access_token, media_id, file_name, file_type)
        raise DingtalkDeliveryError(f"DingTalk target is missing group information for {file_name}")

    def _send_robot_file_message(
        self,
        access_token: str,
        media_id: str,
        file_name: str,
        file_type: str,
    ) -> str:
        response = _post(
            self.http_client,
            f"send {file_name} to DingTalk group",
            f"{self.settings.api_base_url}/v1.0/robot/groupMessages/send",
            headers={"x-acs-dingtalk-access-token": access_token},
            json={
                "msgKey": "sampleFile",
                "msgParam": json.dumps(
                    {
                        "mediaId": media_id,
                        "fileName": file_name,
                        "fileType": file_type,
                    },
                    ensure_ascii=False,
                ),
                "openConversationId": self.settings.open_conversation_id,
                "robotCode": self.settings.robot_code,
            },
        )
        payload = _json_response(response, f"send {file_name} to DingTalk group")
        process_query_key = payload.get("processQueryKey")
        if not process_query_key:
            code = payload.get("code") or payload.get("errcode")
            message = payload.get("message") or payload.get("errmsg") or payload
            raise DingtalkDeliveryError(f"DingTalk file message failed for {file_name}: {code} {message}")
        return str(process_query_key)

    def _send_chat_file_message(
        self,
        access_token: str,
        media_id: str,
        file_name: str,
    ) -> str:
        response = _post(
            self.http_client,
            f"send {file_name} to DingTalk chat",
            f"{self.settings.oapi_base_url}/chat/send",
            params={"access_token": access_token},
            json={
                "chatid": self.settings.chat_id,
                "msg": {
                    "msgtype": "file",
                    "file": {"media_id": media_id},
                },
            },
        )
        payload = _json_response(response, f"send {file_name} to DingTalk chat")
        if int(payload.get("errcode", 0)) != 0:
            message = payload.get("errmsg") or payload
            raise DingtalkDeliveryError(f"DingTalk chat file message failed for {file_name}: {message}")
        message_id = payload.get("messageId")
        if not message_id:
            raise DingtalkDeliveryError(f"DingTalk chat file message response missing messageId for {file_name}")
        return str(message_id)


class DingtalkMessageDelivery:
    def __init__(
        self,
        settings: DingtalkSettings,
        http_client: httpx.Client | None = None,
    ) -> None:
        if not settings.is_configured:
            missing = ", ".join(settings.missing_fields)
            raise DingtalkDeliveryError(f"DingTalk message delivery is not configured: {missing}")
        self.settings = settings
        self.http_client = http_client or httpx.Client(timeout=settings.timeout_seconds)

    def send_text(self, content: str) -> str:
        access_token = self._get_access_token()
        if self.settings.robot_code and self.settings.open_conversation_id:
            return self._send_robot_text_message(access_token, content)
        if self.settings.chat_id:
            return self._send_chat_text_message(access_token, content)
        raise DingtalkDeliveryError("DingTalk target is missing group information")

    def send_markdown(self, title: str, content: str) -> str:
        access_token = self._get_access_token()
        if self.settings.robot_code and self.settings.open_conversation_id:
            return self._send_robot_markdown_message(access_token, title, content)
        return self.send_text(f"{title}\n{content}")

    def _get_access_token(self) -> str:
        response = _post(
            self.http_client,
            "get DingTalk access token",
            f"{self.settings.api_base_url}/v1.0/oauth2/accessToken",
            json={
                "appKey": self.settings.app_key,
                "appSecret": self.settings.app_secret,
            },
        )
        payload = _json_response(response, "get DingTalk access token")
        access_token = payload.get("accessToken")
        if not access_token:
            raise DingtalkDeliveryError(f"DingTalk access token response missing accessToken: {payload}")
        return str(access_token)

    def _send_robot_text_message(self, access_token: str, content: str) -> str:
        response = _post(
            self.http_client,
            "send DingTalk run report",
            f"{self.settings.api_base_url}/v1.0/robot/groupMessages/send",
            headers={"x-acs-dingtalk-access-token": access_token},
            json={
                "msgKey": "sampleText",
                "msgParam": json.dumps({"content": content}, ensure_ascii=False),
                "openConversationId": self.settings.open_conversation_id,
                "robotCode": self.settings.robot_code,
            },
        )
        payload = _json_response(response, "send DingTalk run report")
        process_query_key = payload.get("processQueryKey")
        if not process_query_key:
            code = payload.get("code") or payload.get("errcode")
            message = payload.get("message") or payload.get("errmsg") or payload
            raise DingtalkDeliveryError(f"DingTalk text message failed: {code} {message}")
        return str(process_query_key)

    def _send_robot_markdown_message(self, access_token: str, title: str, content: str) -> str:
        response = _post(
            self.http_client,
            "send DingTalk run report card",
            f"{self.settings.api_base_url}/v1.0/robot/groupMessages/send",
            headers={"x-acs-dingtalk-access-token": access_token},
            json={
                "msgKey": "sampleMarkdown",
                "msgParam": json.dumps(
                    {
                        "title": title,
                        "text": content,
                    },
                    ensure_ascii=False,
                ),
                "openConversationId": self.settings.open_conversation_id,
                "robotCode": self.settings.robot_code,
            },
        )
        payload = _json_response(response, "send DingTalk run report card")
        process_query_key = payload.get("processQueryKey")
        if not process_query_key:
            code = payload.get("code") or payload.get("errcode")
            message = payload.get("message") or payload.get("errmsg") or payload
            raise DingtalkDeliveryError(f"DingTalk markdown message failed: {code} {message}")
        return str(process_query_key)

    def _send_chat_text_message(self, access_token: str, content: str) -> str:
        response = _post(
            self.http_client,
            "send DingTalk chat report",
            f"{self.settings.oapi_base_url}/chat/send",
            params={"access_token": access_token},
            json={
                "chatid": self.settings.chat_id,
                "msg": {
                    "msgtype": "text",
                    "text": {"content": content},
                },
            },
        )
        payload = _json_response(response, "send DingTalk chat report")
        if int(payload.get("errcode", 0)) != 0:
            message = payload.get("errmsg") or payload
            raise DingtalkDeliveryError(f"DingTalk chat text message failed: {message}")
        message_id = payload.get("messageId")
        if not message_id:
            raise DingtalkDeliveryError("DingTalk chat text response missing messageId")
        return str(message_id)


class DingtalkRunDelivery:
    def __init__(self, file_delivery: DingtalkFileDelivery) -> None:
        self.file_delivery = file_delivery

    def deliver_run(
        self,
        job: AutomationJob,
        run: RunRecord,
        artifact_paths: Iterable[Path],
    ) -> list[DeliveryReceipt]:
        return self.file_delivery.deliver_files(artifact_paths)


def _file_type(file_path: Path) -> str:
    file_type = file_path.suffix.lower().lstrip(".")
    if file_type not in SUPPORTED_FILE_TYPES:
        supported = ", ".join(sorted(SUPPORTED_FILE_TYPES))
        raise DingtalkDeliveryError(f"Unsupported DingTalk file type for {file_path.name}: {supported}")
    return file_type


def _json_response(response: httpx.Response, action: str) -> dict[str, object]:
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        detail = _response_error_detail(response)
        raise DingtalkDeliveryError(
            f"Failed to {action}: HTTP {response.status_code} {detail}".strip()
        ) from exc
    try:
        payload = response.json()
    except json.JSONDecodeError as exc:
        raise DingtalkDeliveryError(f"Failed to {action}: invalid JSON response") from exc
    if not isinstance(payload, dict):
        raise DingtalkDeliveryError(f"Failed to {action}: unexpected response {payload}")
    return payload


def _post(client: httpx.Client, action: str, url: str, **kwargs) -> httpx.Response:
    try:
        return client.post(url, **kwargs)
    except Exception as exc:
        raise DingtalkDeliveryError(f"Failed to {action}: {type(exc).__name__} {exc}") from exc


def _response_error_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except json.JSONDecodeError:
        return response.text[:500]
    if isinstance(payload, dict):
        code = payload.get("code") or payload.get("errcode")
        message = payload.get("message") or payload.get("errmsg")
        if code or message:
            return f"{code or ''} {message or ''}".strip()
    return str(payload)[:500]
