import io
import json
from contextlib import contextmanager
from unittest.mock import Mock

import pytest
from botocore.credentials import ReadOnlyCredentials

from sentinel.bma_client import BmaError, BmaSessions, MODEL, ROOT


class Response(io.BytesIO):
    def __init__(self, raw=b"", status=200, mime="application/json"):
        super().__init__(raw)
        self.status = status
        self.mime = mime

    def getheader(self, name, default):
        return self.mime


@pytest.fixture
def transport():
    responses = []
    calls = []

    @contextmanager
    def send(method, path, body, headers):
        calls.append((method, path, json.loads(body) if body else None, headers))
        with responses.pop(0) as response:
            yield response

    creds = ReadOnlyCredentials("fixture", "fixture-secret", "fixture-token")
    return BmaSessions("000000000001", lambda: creds, send=send), responses, calls


CREATE = dict(model=MODEL, role_arn="arn:aws:iam::000000000001:role/test",
              workspace="/workspace", instructions="Reply briefly.")


def test_signed_lifecycle(transport):
    client, responses, calls = transport
    responses.extend([Response(b'{"id":"sess_1"}'), Response(b'{"status":"idle"}'),
                      Response(status=202), Response(status=204)])
    sid = client.create_self_hosted(**CREATE)["id"]
    assert client.get_session(sid)["status"] == "idle"
    assert client.submit_message(sid, "Hello") == {}
    client.delete_session(sid)
    assert [(m, p) for m, p, _, _ in calls] == [
        ("POST", ROOT), ("GET", ROOT + "/sess_1"), ("POST", ROOT + "/sess_1/events"),
        ("DELETE", ROOT + "/sess_1")]
    assert calls[0][2]["environment"] == {"type": "self_hosted", "workspace_directory": "/workspace",
                                          "capability_directories": ["/workspace/skills"]}
    assert calls[2][2]["events"][0]["input"][0]["content"] == [{"type": "input_text", "text": "Hello"}]
    for _, _, _, headers in calls:
        assert "/us-east-1/bedrock-mantle/aws4_request" in headers["Authorization"]
        assert headers["X-Amz-Security-Token"] == "fixture-token"


def test_mock_sentinel_reply(transport):
    client, responses, calls = transport
    prompt = "Reply with the word Sentinel."
    responses.extend([
        Response(status=202),
        Response(b'{"status":"idle"}'),
        Response(b'{"data":[{"role":"assistant","content":[{"type":"output_text",'
                 b'"text":"Sentinel"}]}],"has_more":false}'),
    ])
    client.submit_message("offline", prompt)
    assert calls[0][2]["events"][0]["input"][0]["content"][0]["text"] == prompt
    assert client.get_session("offline")["status"] == "idle"
    item, = client.iter_items("offline")
    assert item["role"] == "assistant"
    reply = item["content"][0]["text"]
    assert reply == "Sentinel"
    print(f"MOCKED user: {prompt}\nMOCKED assistant: {reply}")


def test_paginated_items(transport):
    client, responses, calls = transport
    responses.extend([Response(b'{"data":[{"n":1}],"has_more":true,"last_id":"a+/b"}'),
                      Response(b'{"data":[{"n":2}],"has_more":false}')])
    assert list(client.iter_items("session")) == [{"n": 1}, {"n": 2}]
    assert calls[1][1].endswith("after=a%2B%2Fb")


def test_repeated_cursor(transport):
    client, responses, _ = transport
    responses.extend(Response(b'{"data":[],"has_more":true,"last_id":"x"}') for _ in range(2))
    with pytest.raises(BmaError, match="cursor"):
        list(client.iter_items("session"))


def test_sse(transport):
    client, responses, calls = transport
    responses.append(Response(b': heartbeat\r\n\r\nevent: progress\r\ndata: {"x":\r\ndata: 1}\r\n\r\n',
                              mime="text/event-stream; charset=utf-8"))
    assert list(client.stream_events("session")) == [{"x": 1}]
    assert calls[0][3]["Accept"] == "text/event-stream"


@pytest.mark.parametrize("response", [Response(b"[]"), Response(b"{"), Response(b"{}"),
                                      Response(status=403), Response(status=429), Response(status=307)])
def test_create_failure_is_not_replayed(transport, response):
    client, responses, calls = transport
    responses.append(response)
    with pytest.raises(BmaError):
        client.create_self_hosted(**CREATE)
    assert len(calls) == 1


@pytest.mark.parametrize("change", [{"role_arn": "arn:aws:iam::000000000002:role/test"},
                                    {"workspace": "../elsewhere"}, {"model": "other"}])
def test_configuration_rejected(transport, change):
    client, _, calls = transport
    with pytest.raises(ValueError):
        client.create_self_hosted(**(CREATE | change))
    assert not calls


def test_static_credentials_rejected():
    send = Mock()
    client = BmaSessions("000000000001", lambda: ReadOnlyCredentials("k", "s", None), send=send)
    with pytest.raises(ValueError, match="Temporary"):
        client.list_models()
    send.assert_not_called()
