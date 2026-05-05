from __future__ import annotations

from typing import Optional

from shhh_laude.backend import Stream, StreamEvent
from shhh_laude.daemon import Daemon


class FakeBackend:
    def __init__(self, initial: Optional[list[Stream]] = None) -> None:
        self._streams: dict[int, Stream] = {s.index: s for s in (initial or [])}
        self._events: list[StreamEvent] = []
        self._stopped = False

    def list_input_streams(self) -> list[Stream]:
        return list(self._streams.values())

    def get_stream(self, index: int) -> Optional[Stream]:
        return self._streams.get(index)

    def set_stream_mute(self, index: int, mute: bool) -> None:
        s = self._streams[index]
        self._streams[index] = Stream(
            index=s.index, app=s.app, binary=s.binary,
            pid=s.pid, muted=mute, proplist=s.proplist,
        )

    def stop(self) -> None:
        self._stopped = True

    def close(self) -> None:
        pass

    def subscribe_input_events(self, callback) -> None:
        for ev in self._events:
            if self._stopped:
                return
            callback(ev)

    def push_event(self, kind: str, index: int) -> None:
        self._events.append(StreamEvent(kind=kind, index=index))

    def add_stream(self, stream: Stream) -> None:
        self._streams[stream.index] = stream

    def remove_stream(self, index: int) -> None:
        self._streams.pop(index, None)

    def is_muted(self, index: int) -> bool:
        return self._streams[index].muted


def stream(index: int, app: str, binary: str = None, pid: int = None,
           muted: bool = False) -> Stream:
    return Stream(index=index, app=app, binary=binary, pid=pid, muted=muted)


def test_app_open_then_claude_open_mutes_app() -> None:
    firefox = stream(1, "Firefox", "firefox")
    backend = FakeBackend([firefox])

    backend.add_stream(stream(2, "Claude Code", "claude"))
    backend.push_event("new", 2)

    Daemon(backend).run()

    assert backend.is_muted(1) is True
    assert backend.is_muted(2) is False


def test_claude_close_unmutes_app() -> None:
    firefox = stream(1, "Firefox", "firefox")
    claude = stream(2, "Claude Code", "claude")
    backend = FakeBackend([firefox, claude])
    backend.push_event("new", 2)
    backend.push_event("remove", 2)

    Daemon(backend).run()

    assert backend.is_muted(1) is False


def test_app_starts_while_claude_active_gets_muted() -> None:
    claude = stream(2, "Claude Code", "claude")
    backend = FakeBackend([claude])
    backend.push_event("new", 2)

    backend.add_stream(stream(7, "Discord", "Discord"))
    backend.push_event("new", 7)

    Daemon(backend).run()

    assert backend.is_muted(7) is True


def test_app_starts_after_claude_closes_is_not_muted() -> None:
    claude = stream(2, "Claude Code", "claude")
    backend = FakeBackend([claude])
    backend.push_event("new", 2)
    backend.push_event("remove", 2)

    backend.add_stream(stream(7, "Discord", "Discord"))
    backend.push_event("new", 7)

    Daemon(backend).run()

    assert backend.is_muted(7) is False


def test_already_muted_app_is_left_alone_on_unmute() -> None:
    firefox = stream(1, "Firefox", "firefox", muted=True)
    claude = stream(2, "Claude Code", "claude")
    backend = FakeBackend([firefox, claude])
    backend.push_event("new", 2)
    backend.push_event("remove", 2)

    Daemon(backend).run()

    assert backend.is_muted(1) is True


def test_initial_sync_when_claude_already_active() -> None:
    firefox = stream(1, "Firefox", "firefox")
    claude = stream(2, "Claude Code", "claude")
    backend = FakeBackend([firefox, claude])

    Daemon(backend).run()

    assert backend.is_muted(1) is True
    assert backend.is_muted(2) is False


def test_initial_sync_when_no_claude_does_not_mute() -> None:
    firefox = stream(1, "Firefox", "firefox")
    backend = FakeBackend([firefox])

    Daemon(backend).run()

    assert backend.is_muted(1) is False


def test_multiple_claude_streams_only_unmute_when_last_closes() -> None:
    firefox = stream(1, "Firefox", "firefox")
    claude_a = stream(2, "Claude Code", "claude")
    claude_b = stream(3, "Claude Code", "claude")
    backend = FakeBackend([firefox, claude_a, claude_b])
    backend.push_event("remove", 2)
    backend.push_event("remove", 3)

    daemon = Daemon(backend)
    daemon._sync_initial()
    assert backend.is_muted(1) is True

    daemon._on_event(StreamEvent("remove", 2))
    assert backend.is_muted(1) is True, "still active because claude_b is still recording"

    daemon._on_event(StreamEvent("remove", 3))
    assert backend.is_muted(1) is False


def test_arecord_under_claude_is_treated_as_claude(monkeypatch) -> None:
    from shhh_laude import claude_detect

    def fake_reader(path):
        mapping = {
            "/proc/2000/comm": "arecord\n",
            "/proc/2000/cmdline": "arecord\x00",
            "/proc/2000/status": "Name:\tarecord\nPPid:\t1500\n",
            "/proc/1500/comm": "node\n",
            "/proc/1500/cmdline": "node\x00claude\x00",
            "/proc/1500/status": "Name:\tnode\nPPid:\t1\n",
        }
        return mapping[str(path)]

    monkeypatch.setattr(claude_detect, "_read_text_default", fake_reader)

    firefox = stream(1, "Firefox", "firefox")
    arecord = stream(2, "ALSA plug-in [arecord]", "arecord", pid=2000)
    backend = FakeBackend([firefox, arecord])
    Daemon(backend).run()

    assert backend.is_muted(1) is True
