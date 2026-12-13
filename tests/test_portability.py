import http.client
import json
import subprocess
from unittest.mock import Mock

import pytest

from local_knowledge_assistant import ollama
from local_knowledge_assistant.retrieval import search


@pytest.fixture
def direct(monkeypatch):
    monkeypatch.delenv("LKA_OLLAMA_TRANSPORT", raising=False)
    client = Mock()
    monkeypatch.setattr(http.client, "HTTPConnection", client)
    response = client.return_value.getresponse.return_value
    response.status = 200
    response.length = None
    response.read.return_value = b'{"ok":true}'
    return client


def test_loopback(direct):
    assert ollama.request("tags") == {"ok": True}
    direct.assert_called_once_with("127.0.0.1", 11434, timeout=5)
    direct.return_value.request.assert_called_once_with("GET", "/api/tags")
    direct.return_value.close.assert_called_once()
    ollama.request("embed", {"input": ["sample"]})
    direct.assert_called_with("127.0.0.1", 11434, timeout=120)
    method, path, body, headers = direct.return_value.request.call_args.args
    assert (method, path, json.loads(body)) == (
        "POST",
        "/api/embed",
        {"input": ["sample"]},
    )
    assert headers["Content-Type"] == "application/json"


@pytest.mark.parametrize(
    "error,code",
    [
        (TimeoutError(), "timeout"),
        (ConnectionRefusedError(), "transport_unavailable"),
        (http.client.IncompleteRead(b"x"), "invalid_response"),
    ],
)
def test_failure(direct, error, code):
    direct.return_value.getresponse.side_effect = error
    with pytest.raises(ollama.Failure, match=code):
        ollama.request("tags")
    direct.return_value.close.assert_called_once()


@pytest.mark.parametrize(
    "status,length,body,code",
    [
        (302, None, b"{}", "request_failed"),
        (200, 5, b"{}", "invalid_response"),
        (200, None, b"[]", "invalid_response"),
        (200, None, b"invalid", "invalid_response"),
        (200, 9000000, b"{}", "invalid_response"),
    ],
)
def test_response(direct, status, length, body, code):
    response = direct.return_value.getresponse.return_value
    response.status, response.length, response.read.return_value = status, length, body
    with pytest.raises(ollama.Failure, match=code):
        ollama.request("chat", {"text": "private"})


def test_skips(tmp_path):
    root = tmp_path / "docs"
    root.mkdir()
    for name in [
        "token_utils.py",
        "token_parser.py",
        "tokens.py",
        "auth_token.py",
        "secrets.md",
        "token_utils.secret.py",
    ]:
        (root / name).write_text("marker")
    (root / "broken.md").write_bytes(b"\xff")
    (root / "link").symlink_to(root)
    db = tmp_path / "db"
    cmd = ["lka", "--db", str(db), "index", str(root)]
    summary = json.loads(subprocess.check_output(cmd))
    assert summary["skipped"] == {"sensitive_name": 4, "invalid_utf8": 1, "symlink": 1}
    assert "skipped_paths" not in summary
    assert {hit["path"] for hit in search(db, "marker")} == {
        "token_utils.py",
        "token_parser.py",
    }
    details = json.loads(subprocess.check_output([*cmd, "--show-skips"]))
    assert {"path": "tokens.py", "reason": "sensitive_name"} in details["skipped_paths"]
