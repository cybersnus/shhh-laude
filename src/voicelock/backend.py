from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Optional, Protocol


@dataclass(frozen=True)
class Stream:
    index: int
    app: str
    binary: Optional[str]
    pid: Optional[int]
    muted: bool
    proplist: dict = field(default_factory=dict)


@dataclass(frozen=True)
class StreamEvent:
    kind: str  # "new" | "change" | "remove"
    index: int


EventCallback = Callable[[StreamEvent], None]


class Backend(Protocol):
    def list_input_streams(self) -> list[Stream]: ...

    def get_stream(self, index: int) -> Optional[Stream]: ...

    def set_stream_mute(self, index: int, mute: bool) -> None: ...

    def subscribe_input_events(self, callback: EventCallback) -> None:
        """Run an event loop that calls `callback` for each source-output event.

        Returns when `stop()` is called from another thread / signal handler.
        """

    def stop(self) -> None: ...

    def close(self) -> None: ...
