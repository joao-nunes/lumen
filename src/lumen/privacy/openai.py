"""OpenAI's Chat Completions API: the hosted model behind the gateway (spec 012 §2.2).

Only `lumen.privacy.hosted` imports this, so every call has already passed local-only mode,
redaction and the audit log. What it sends is Tier 1 text, which still describes a person's
feelings, so the controls of `lumen.privacy.local_model` apply where they fit: HTTPS only, to
OpenAI's fixed address; no redirects; proxy settings ignored; TLS verified against the system's
certificates; a 60-second timeout; no retries. The API key appears in no error, log or repr.
"""

import ssl
from typing import Any
from urllib.parse import urlsplit

import httpx2
from pydantic import SecretStr

from lumen.privacy.provider import MAX_REPLY_TOKENS, HostedReply, MalformedReplyError

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
TIMEOUT_SECONDS = 60.0


class ProviderError(Exception):
    """OpenAI didn't answer, or answered with an error (`provider_failed`). No message: a
    provider's error can quote the request."""

    def __init__(self) -> None:
        super().__init__()


class OpenAIModel:
    """One exchange per call: the instructions as the system message, the Tier 1 text as the
    user's. `url` and `trusted` are for tests only, which pass a local server and its CA."""

    provider = "openai"

    def __init__(
        self,
        *,
        model: str,
        api_key: SecretStr,
        url: str = OPENAI_URL,
        trusted: ssl.SSLContext | None = None,
    ) -> None:
        if urlsplit(url).scheme != "https":
            raise ValueError("The hosted model's address must use HTTPS")
        self._model = model
        self._key = api_key
        self._url = url
        # True: the system's certificates, through truststore.
        self._verify: ssl.SSLContext | bool = trusted if trusted is not None else True

    @property
    def model(self) -> str:
        return self._model

    def __repr__(self) -> str:
        return f"OpenAIModel(model={self._model!r})"

    def complete(self, instructions: str, content: str) -> HostedReply:
        body = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": content},
            ],
            # Without this, OpenAI may keep the exchange as stored application state.
            "store": False,
            "max_completion_tokens": MAX_REPLY_TOKENS,
        }
        try:
            # trust_env=False: a proxy setting would carry the text and the key elsewhere.
            response = httpx2.post(
                self._url,
                json=body,
                headers={"Authorization": f"Bearer {self._key.get_secret_value()}"},
                timeout=TIMEOUT_SECONDS,
                trust_env=False,
                follow_redirects=False,
                verify=self._verify,
            )
            payload: Any = response.json() if response.status_code == 200 else None
            answered = response.status_code == 200
        except (httpx2.HTTPError, ValueError, RecursionError):
            # Raised below, outside this block: inside it, the original error, which can quote
            # the request or the key, would stay attached as the context even with `from None`.
            answered, payload = False, None
        if not answered:
            raise ProviderError
        reply = _parse(payload)
        if reply is None:
            raise MalformedReplyError
        return reply


def _parse(payload: Any) -> HostedReply | None:
    """The reply in OpenAI's documented shape, finished normally, or None."""
    try:
        choice = payload["choices"][0]
        text = choice["message"]["content"]
        finished = choice["finish_reason"]
        tokens = (payload["usage"]["prompt_tokens"], payload["usage"]["completion_tokens"])
    except (TypeError, LookupError):
        return None
    counts_ok = all(type(n) is int and n >= 0 for n in tokens)
    # "length" means cut off at the cap, and a refusal has no text: neither is a usable reply.
    if not isinstance(text, str) or finished != "stop" or not counts_ok:
        return None
    return HostedReply(text, tokens[0], tokens[1])
