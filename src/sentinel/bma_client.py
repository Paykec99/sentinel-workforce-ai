"""SigV4 client for the single-account, self-hosted Sentinel proof of life."""
import json
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from http.client import HTTPSConnection
from pathlib import PurePosixPath
from typing import Any
from urllib.parse import quote, urlencode

from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.credentials import ReadOnlyCredentials

REGION = "us-east-1"
HOST = f"bedrock-mantle.{REGION}.api.aws"
ROOT = "/openai/v1/agents/sessions"
MODEL = "openai.gpt-5.6-luna"
MAX_BYTES = 1024 * 1024
Document = dict[str, Any]


class BmaError(RuntimeError):
    """A request failed or the response could not be used safely."""


@contextmanager
def _send(method, path, body, headers):
    connection = HTTPSConnection(HOST, timeout=10)
    try:
        connection.request(method, path, body=body, headers=headers)
        with connection.getresponse() as response:
            yield response
    finally:
        connection.close()


def _object(raw: bytes) -> Document:
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeError) as exc:
        raise BmaError("Invalid JSON response") from exc
    if not isinstance(value, dict):
        raise BmaError("Expected a JSON object")
    return value


def _path(session_id: str) -> str:
    if not session_id or session_id in (".", ".."):
        raise ValueError("Missing or invalid session ID")
    return f"{ROOT}/{quote(session_id, safe='')}"


class BmaSessions:
    """Inject short-lived credentials explicitly. Import and construction perform no I/O."""

    def __init__(self, account: str, credentials: Callable[[], ReadOnlyCredentials], *, send=_send):
        if not re.fullmatch(r"[0-9]{12}", account):
            raise ValueError("Expected independently verified account ID")
        self.account = account
        self.credentials = credentials
        self.send = send

    @contextmanager
    def _request(self, method: str, path: str, payload=None, *, accept="application/json"):
        creds = self.credentials()
        if not creds or not all((creds.access_key, creds.secret_key, creds.token)):
            raise ValueError("Temporary signing credentials required")
        body = json.dumps(payload).encode() if payload is not None else None
        headers = {"Accept": accept, "Host": HOST}
        if body is not None:
            headers["Content-Type"] = "application/json"
        request = AWSRequest(method=method, url=f"https://{HOST}{path}", data=body, headers=headers)
        SigV4Auth(creds, "bedrock-mantle", REGION).add_auth(request)
        with self.send(method, path, body, dict(request.headers)) as response:
            if not 200 <= response.status < 300:
                raise BmaError(f"BMA returned HTTP {response.status}")
            yield response

    def _json(self, method, path, payload=None, *, empty_ok=False) -> Document:
        with self._request(method, path, payload) as response:
            raw = response.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise BmaError("Response exceeded size limit")
        return {} if empty_ok and not raw else _object(raw)

    def list_models(self) -> Document:
        return self._json("GET", "/v1/models")

    def create_self_hosted(self, *, model: str, role_arn: str, workspace: str,
                           instructions: str) -> Document:
        if model != MODEL or not re.fullmatch(
            rf"arn:aws:iam::{self.account}:role/[A-Za-z0-9+=,.@_/-]+", role_arn
        ):
            raise ValueError("Unexpected model or session role account")
        directory = PurePosixPath(workspace)
        if not directory.is_absolute() or directory == PurePosixPath("/") or ".." in directory.parts:
            raise ValueError("Expected a dedicated absolute Linux workspace")
        result = self._json("POST", ROOT, {
            "agent": {"model": model, "instructions": instructions},
            "environment": {"type": "self_hosted", "workspace_directory": workspace,
                            "capability_directories": [str(directory / "skills")]},
            "role_arn": role_arn, "stream": False,
        })
        if not isinstance(result.get("id"), str) or not result["id"]:
            raise BmaError("Create response missing session ID; reconcile before retry")
        return result

    def get_session(self, session_id: str) -> Document:
        return self._json("GET", _path(session_id))

    def submit_message(self, session_id: str, text: str) -> Document:
        if not text.strip():
            raise ValueError("Empty message")
        return self._json("POST", _path(session_id) + "/events", {"events": [{
            "type": "agent.session.input.message", "input": [
                {"role": "user", "content": [{"type": "input_text", "text": text}]}]
        }]}, empty_ok=True)

    def cancel_turn(self, session_id: str) -> Document:
        return self._json("POST", _path(session_id) + "/events",
                          {"events": [{"type": "agent.session.input.cancel"}]}, empty_ok=True)

    def stream_events(self, session_id: str) -> Iterator[Document]:
        with self._request("GET", _path(session_id) + "/events", accept="text/event-stream") as response:
            if response.getheader("Content-Type", "").partition(";")[0].strip() != "text/event-stream":
                raise BmaError("Expected event stream")
            data = []
            total = 0
            while line := response.readline(65537):
                total += len(line)
                if len(line) > 65536 or total > MAX_BYTES:
                    raise BmaError("Event stream exceeded limit")
                line = line.rstrip(b"\r\n")
                if not line and data:
                    yield _object(b"\n".join(data))
                    data.clear()
                elif line.startswith(b"data:"):
                    data.append(line[5:].lstrip(b" "))
            if data:
                raise BmaError("Incomplete event frame")

    def iter_items(self, session_id: str) -> Iterator[Document]:
        query = {"limit": "100", "order": "asc"}
        seen = set()
        for _ in range(10):
            page = self._json("GET", _path(session_id) + "/items?" + urlencode(query))
            items = page.get("data")
            if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
                raise BmaError("Invalid item page")
            yield from items
            if page.get("has_more") is False:
                return
            cursor = page.get("last_id")
            if page.get("has_more") is not True or not isinstance(cursor, str) or not cursor or cursor in seen:
                raise BmaError("Invalid pagination cursor")
            seen.add(cursor)
            query["after"] = cursor
        raise BmaError("Item page limit reached")

    def delete_session(self, session_id: str) -> None:
        self._json("DELETE", _path(session_id), empty_ok=True)
