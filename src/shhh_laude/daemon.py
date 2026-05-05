from __future__ import annotations

import logging
import signal
from typing import Optional

from .backend import Backend, Stream, StreamEvent
from .claude_detect import is_claude_stream

log = logging.getLogger(__name__)


class Daemon:
    def __init__(self, backend: Backend) -> None:
        self.backend = backend
        self.claude_streams: set[int] = set()
        self.muted_by_us: set[int] = set()

    def run(self) -> None:
        self._sync_initial()
        self.backend.subscribe_input_events(self._on_event)

    def shutdown(self, signum: int = 0, frame=None) -> None:
        log.info("shutdown signal received, restoring streams")
        self._unmute_all()
        self.backend.stop()

    def install_signal_handlers(self) -> None:
        signal.signal(signal.SIGTERM, self.shutdown)
        signal.signal(signal.SIGINT, self.shutdown)

    def _sync_initial(self) -> None:
        streams = self.backend.list_input_streams()
        claude = [s for s in streams if is_claude_stream(s)]
        self.claude_streams = {s.index for s in claude}
        if not self.claude_streams:
            log.info("startup: no claude stream active, not muting anything")
            return
        log.info(
            "startup: claude active (streams %s), muting others",
            sorted(self.claude_streams),
        )
        for s in streams:
            if s.index in self.claude_streams:
                continue
            self._mute_if_needed(s)

    def _on_event(self, event: StreamEvent) -> None:
        if event.kind == "new":
            self._on_new(event.index)
        elif event.kind == "remove":
            self._on_remove(event.index)
        # "change" events are intentionally ignored — we don't react to mute toggles

    def _on_new(self, index: int) -> None:
        stream = self.backend.get_stream(index)
        if stream is None:
            return
        if is_claude_stream(stream):
            was_active = bool(self.claude_streams)
            self.claude_streams.add(index)
            if not was_active:
                log.info("claude opened mic (stream %s), muting others", index)
                self._mute_existing_others()
            else:
                log.debug("additional claude stream %s, others already muted", index)
            return
        if self.claude_streams:
            log.info("new app stream %s appeared while claude active, muting", index)
            self._mute_if_needed(stream)

    def _on_remove(self, index: int) -> None:
        if index in self.claude_streams:
            self.claude_streams.discard(index)
            if not self.claude_streams:
                log.info("claude closed mic, restoring others")
                self._unmute_all()
            return
        self.muted_by_us.discard(index)

    def _mute_existing_others(self) -> None:
        for s in self.backend.list_input_streams():
            if s.index in self.claude_streams:
                continue
            self._mute_if_needed(s)

    def _mute_if_needed(self, stream: Stream) -> None:
        if stream.muted:
            return
        self.backend.set_stream_mute(stream.index, True)
        self.muted_by_us.add(stream.index)

    def _unmute_all(self) -> None:
        for index in list(self.muted_by_us):
            try:
                self.backend.set_stream_mute(index, False)
            except Exception as exc:
                log.warning("unmute(%s) failed: %s", index, exc)
        self.muted_by_us.clear()
