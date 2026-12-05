"""What a hosted model's client gives the gateway (spec 012 §2.2).

Kept apart from both, so the gateway and the provider's client can share these types without
importing each other the wrong way round: only `lumen.privacy.hosted` imports the client.
"""

from dataclasses import dataclass
from typing import Protocol

# The most one reply may use, reasoning included: it caps what one call can cost.
MAX_REPLY_TOKENS = 1024


@dataclass(frozen=True, slots=True)
class HostedReply:
    text: str
    input_tokens: int
    output_tokens: int


class MalformedReplyError(Exception):
    """The provider answered, but not in its documented shape (`bad_reply`).

    Any other exception from `complete` is a provider error (`provider_failed`). Neither ever
    carries a message, since a provider's reply can quote the request.
    """

    def __init__(self) -> None:
        super().__init__()


class HostedModel(Protocol):
    """A hosted model's client: the provider's in production, a fake in tests."""

    @property
    def provider(self) -> str: ...

    @property
    def model(self) -> str: ...

    def complete(self, instructions: str, content: str) -> HostedReply:
        """The reply to one exchange. Raises on any failure; never retries."""
        ...
