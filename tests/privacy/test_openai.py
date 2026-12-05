"""Spec 012 AC-14 and AC-15: the hosted client's network controls, against a real local HTTPS
server and its own test CA, and its API key kept out of every error, log and repr."""

import json
import logging
import ssl
import threading
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
import trustme
from pydantic import SecretStr

from lumen.config import Settings
from lumen.privacy.hosted import hosted_model
from lumen.privacy.openai import OpenAIModel
from lumen.privacy.provider import MAX_REPLY_TOKENS, HostedReply, MalformedReplyError

KEY = "sk-test-not-a-real-key"  # what AC-15 looks for in every error, log and repr
MODEL = "gpt-test"
PATH = "/v1/chat/completions"


def completion(content: object = "A reply.", **changes: Any) -> dict[str, Any]:
    """A reply in the shape OpenAI documents for Chat Completions."""
    return {
        "choices": [
            {"message": {"role": "assistant", "content": content}, "finish_reason": "stop"}
        ],
        "usage": {"prompt_tokens": 31, "completion_tokens": 7},
        **changes,
    }


class HttpsServer:
    """Records each request (path, headers, body) and answers with `reply`."""

    def __init__(self, ca: trustme.CA) -> None:
        self.requests: list[dict[str, Any]] = []
        self.reply: Callable[[BaseHTTPRequestHandler], None] = lambda h: self.send(h, completion())
        server = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = self.rfile.read(int(self.headers["Content-Length"]))
                server.requests.append(
                    {"path": self.path, "headers": dict(self.headers), "body": json.loads(body)}
                )
                server.reply(self)

            def log_message(self, format: str, *args: object) -> None:
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        context = ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        ca.issue_cert("127.0.0.1").configure_cert(context)
        self.httpd.socket = context.wrap_socket(self.httpd.socket, server_side=True)
        self.base = f"https://127.0.0.1:{self.httpd.server_port}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    @staticmethod
    def send(
        handler: BaseHTTPRequestHandler,
        payload: object,
        status: int = 200,
        headers: dict[str, str] | None = None,
    ) -> None:
        body = json.dumps(payload).encode()
        handler.send_response(status)
        for name, value in (headers or {}).items():
            handler.send_header(name, value)
        handler.send_header("Content-Type", "application/json")
        handler.send_header("Content-Length", str(len(body)))
        handler.end_headers()
        handler.wfile.write(body)


@pytest.fixture(scope="module")
def ca() -> trustme.CA:
    return trustme.CA()


@pytest.fixture
def server(ca: trustme.CA) -> Iterator[HttpsServer]:
    https = HttpsServer(ca)
    yield https
    https.httpd.shutdown()
    https.httpd.server_close()


def trusting(ca: trustme.CA) -> ssl.SSLContext:
    context = ssl.create_default_context()
    ca.configure_trust(context)
    return context


@pytest.fixture
def client(server: HttpsServer, ca: trustme.CA) -> OpenAIModel:
    return OpenAIModel(
        model=MODEL, api_key=SecretStr(KEY), url=server.base + PATH, trusted=trusting(ca)
    )


def test_ac14_one_chat_completion_with_nothing_stored(
    client: OpenAIModel, server: HttpsServer
) -> None:
    assert client.complete("Be brief.", "[PERSON_1] called.") == HostedReply("A reply.", 31, 7)

    [request] = server.requests
    assert request["path"] == PATH
    assert request["headers"]["Authorization"] == f"Bearer {KEY}"
    assert request["body"] == {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": "Be brief."},
            {"role": "user", "content": "[PERSON_1] called."},
        ],
        # Without this, OpenAI may keep the exchange as stored application state.
        "store": False,
        "max_completion_tokens": MAX_REPLY_TOKENS,
    }


def test_ac14_an_http_address_is_refused_before_any_connection() -> None:
    with pytest.raises(ValueError, match="HTTPS"):
        OpenAIModel(model=MODEL, api_key=SecretStr(KEY), url="http://127.0.0.1:9" + PATH)


def test_ac14_a_redirect_fails_closed_without_being_followed(
    client: OpenAIModel, server: HttpsServer
) -> None:
    # A 307 would repeat the POST, text and key included, wherever it points.
    server.reply = lambda h: (
        server.send(h, {}, 307, {"Location": server.base + "/elsewhere"})
        if h.path == PATH
        else server.send(h, completion())
    )
    with pytest.raises(Exception) as raised:
        client.complete("Be brief.", "[PERSON_1] called.")

    assert not isinstance(raised.value, MalformedReplyError)
    assert [r["path"] for r in server.requests] == [PATH]


def test_ac14_proxy_settings_are_ignored(
    client: OpenAIModel, server: HttpsServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Nothing listens on port 9: a client that used the proxy would fail. NO_PROXY could exempt
    # the test server and make this pass whatever the client does, so it goes.
    for name in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.setenv(name, "http://127.0.0.1:9")
    for name in ("NO_PROXY", "no_proxy"):
        monkeypatch.delenv(name, raising=False)

    assert client.complete("Be brief.", "x") == HostedReply("A reply.", 31, 7)
    assert len(server.requests) == 1


def test_ac14_a_certificate_from_another_ca_is_rejected(server: HttpsServer) -> None:
    stranger = OpenAIModel(
        model=MODEL,
        api_key=SecretStr(KEY),
        url=server.base + PATH,
        trusted=trusting(trustme.CA()),
    )
    with pytest.raises(Exception) as raised:
        stranger.complete("Be brief.", "[PERSON_1] called.")

    assert not isinstance(raised.value, MalformedReplyError)
    assert server.requests == []


def test_ac14_by_default_the_certificate_is_checked_against_the_systems_cas(
    server: HttpsServer,
) -> None:
    # Production passes no `trusted`: the test server's CA isn't one the system trusts.
    default = OpenAIModel(model=MODEL, api_key=SecretStr(KEY), url=server.base + PATH)
    with pytest.raises(Exception) as raised:
        default.complete("Be brief.", "[PERSON_1] called.")

    assert not isinstance(raised.value, MalformedReplyError)
    assert server.requests == []


@pytest.mark.parametrize(
    "payload",
    [
        completion(content=None),  # a refusal, or a reply with tool calls only
        completion(content=["not", "text"]),
        completion(choices=[]),
        completion(usage={"prompt_tokens": 31}),
        completion(usage={"prompt_tokens": True, "completion_tokens": 7}),
        completion(
            choices=[{"message": {"content": "Cut o"}, "finish_reason": "length"}]
        ),  # cut off at the token cap
        ["not", "an", "object"],
    ],
)
def test_a_reply_that_breaks_the_documented_shape_is_a_bad_reply(
    client: OpenAIModel, server: HttpsServer, payload: object
) -> None:
    server.reply = lambda h: server.send(h, payload)
    with pytest.raises(MalformedReplyError):
        client.complete("Be brief.", "x")


def test_ac15_an_error_that_echoes_the_request_never_carries_the_key(
    client: OpenAIModel, server: HttpsServer, caplog: pytest.LogCaptureFixture
) -> None:
    server.reply = lambda h: server.send(
        h, {"error": {"message": f"Bad key {h.headers['Authorization']} for x"}}, 401
    )
    caplog.set_level(logging.DEBUG)
    with pytest.raises(Exception) as raised:
        client.complete("Be brief.", "[PERSON_1] called.")

    error = raised.value
    assert (str(error), error.__cause__, error.__context__) == ("", None, None)
    shown = [repr(error), repr(client), caplog.text]
    assert [KEY in text for text in shown] == [False, False, False]


def test_ac14_no_key_or_an_unmeasured_model_means_no_client() -> None:
    measured = Settings.model_fields["hosted_model"].default
    assert hosted_model(measured, None) is None
    assert hosted_model(measured, SecretStr("")) is None
    # A model whose placeholder replies weren't measured could break re-hydration (Q16).
    assert hosted_model(MODEL, SecretStr(KEY)) is None

    built = hosted_model(measured, SecretStr(KEY))
    assert built is not None
    assert (built.provider, built.model) == ("openai", measured)
    # Only the measurement itself may reach a model before it's measured (Q17).
    unmeasured = hosted_model(MODEL, SecretStr(KEY), for_measurement=True)
    assert unmeasured is not None
    assert unmeasured.model == MODEL
