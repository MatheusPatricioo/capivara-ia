"""Publishes a Reels video on Instagram with the Content Publishing API (Facebook Login
flow), sending the local file by resumable upload:

1. POST graph.facebook.com/<version>/<ig-user-id>/media with media_type=REELS and
   upload_type=resumable: Instagram creates a container and answers its id and an upload uri;
2. POST <uri> (rupload.facebook.com) with the file's bytes;
3. GET <container-id>?fields=status_code until FINISHED (Instagram processes the video);
4. POST <ig-user-id>/media_publish with creation_id=<container-id>: the post goes live;
5. GET <media-id>?fields=permalink: the link to show.

The token goes only in the Authorization header, never in a URL, so logs never show it.
"""

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
from pydantic import SecretStr

from src.domain.publishing import PostToPublish, PublishedPost, PublishingError

GRAPH_HOST = "https://graph.facebook.com"
FINISHED = "FINISHED"
FAILED_STATUSES = frozenset({"ERROR", "EXPIRED"})


UPLOAD_ATTEMPTS = 3
UPLOAD_RETRY_SECONDS = 5.0


class InstagramReelsPublisher:
    def __init__(
        self,
        instagram_user_id: str,
        access_token: SecretStr,
        api_version: str,
        status_poll_seconds: float = 10.0,
        max_status_polls: int = 30,
        timeout_seconds: float = 300.0,
        transport: httpx.BaseTransport | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._instagram_user_id = instagram_user_id
        self._access_token = access_token
        self._graph_url = f"{GRAPH_HOST}/{api_version}"
        self._status_poll_seconds = status_poll_seconds
        self._max_status_polls = max_status_polls
        self._timeout_seconds = timeout_seconds
        self._transport = transport
        self._sleep = sleep

    @property
    def network_name(self) -> str:
        return "Instagram"

    def publish(self, post: PostToPublish) -> PublishedPost:
        with httpx.Client(timeout=self._timeout_seconds, transport=self._transport) as client:
            try:
                container_id, upload_uri = self._create_container(client, post)
                self._upload(client, upload_uri, post.video_path)
                self._wait_until_processed(client, container_id)
                media_id = self._publish_container(client, container_id)
                return PublishedPost(self._permalink(client, media_id))
            except httpx.HTTPError as error:
                raise PublishingError(f"Não consegui falar com o Instagram: {error}") from error

    def _create_container(self, client: httpx.Client, post: PostToPublish) -> tuple[str, str]:
        fields = {
            "media_type": "REELS",
            "upload_type": "resumable",
            "caption": post.text,
            "share_to_feed": "true",
        }
        if post.is_ai_generated:
            fields["is_ai_generated"] = "true"
        answer = self._graph(
            client.post(
                f"{self._graph_url}/{self._instagram_user_id}/media",
                data=fields,
                headers=self._graph_headers(),
            )
        )
        return _text_field(answer, "id"), _text_field(answer, "uri")

    def _upload(self, client: httpx.Client, upload_uri: str, video_path: Path) -> None:
        """rupload sometimes fails for a moment ("Request processing failed"): a resumable
        upload may simply be sent again, so it is tried UPLOAD_ATTEMPTS times."""
        video = video_path.read_bytes()
        message = ""
        for attempt in range(UPLOAD_ATTEMPTS):
            if attempt > 0:
                self._sleep(UPLOAD_RETRY_SECONDS)
            response = client.post(
                upload_uri,
                content=video,
                headers={
                    "Authorization": f"OAuth {self._access_token.get_secret_value()}",
                    "offset": "0",
                    "file_size": str(len(video)),
                },
            )
            answer = _json_of(response)
            if not response.is_error and answer.get("success") is True:
                return
            message = _error_message(answer)
        raise PublishingError(f"O upload do vídeo falhou {UPLOAD_ATTEMPTS} vezes: {message}")

    def _wait_until_processed(self, client: httpx.Client, container_id: str) -> None:
        for _poll in range(self._max_status_polls):
            answer = self._graph(
                client.get(
                    f"{self._graph_url}/{container_id}",
                    params={"fields": "status_code,status"},
                    headers=self._graph_headers(),
                )
            )
            status_code = answer.get("status_code")
            if status_code == FINISHED:
                return
            if status_code in FAILED_STATUSES:
                detail = answer.get("status", status_code)
                raise PublishingError(f"O Instagram não aceitou o vídeo ({detail}).")
            self._sleep(self._status_poll_seconds)
        raise PublishingError("O Instagram demorou demais para processar o vídeo.")

    def _publish_container(self, client: httpx.Client, container_id: str) -> str:
        answer = self._graph(
            client.post(
                f"{self._graph_url}/{self._instagram_user_id}/media_publish",
                data={"creation_id": container_id},
                headers=self._graph_headers(),
            )
        )
        return _text_field(answer, "id")

    def _permalink(self, client: httpx.Client, media_id: str) -> str:
        answer = self._graph(
            client.get(
                f"{self._graph_url}/{media_id}",
                params={"fields": "permalink"},
                headers=self._graph_headers(),
            )
        )
        return _text_field(answer, "permalink")

    def _graph_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._access_token.get_secret_value()}"}

    @staticmethod
    def _graph(response: httpx.Response) -> dict[str, Any]:
        answer = _json_of(response)
        if response.is_error or "error" in answer:
            raise PublishingError(f"O Instagram recusou: {_error_message(answer)}")
        return answer


def _json_of(response: httpx.Response) -> dict[str, Any]:
    try:
        answer = response.json()
    except ValueError:
        return {}
    return answer if isinstance(answer, dict) else {}


def _error_message(answer: dict[str, Any]) -> str:
    """Graph errors come as {"error": {"message": ...}}; upload errors as {"debug_info": ...}."""
    for key in ("error", "debug_info"):
        detail = answer.get(key)
        if isinstance(detail, dict) and isinstance(detail.get("message"), str):
            return str(detail["message"])
    return "sem detalhes"


def _text_field(answer: dict[str, Any], name: str) -> str:
    value = answer.get(name)
    if not isinstance(value, str) or not value:
        raise PublishingError(f"O Instagram respondeu sem o campo {name}.")
    return value
