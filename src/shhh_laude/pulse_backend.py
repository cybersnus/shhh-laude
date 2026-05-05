from __future__ import annotations

import logging
import time
from typing import Optional

import pulsectl

from .backend import EventCallback, Stream, StreamEvent

log = logging.getLogger(__name__)


class PulseBackend:
    def __init__(self, client_name: str = "shhh-laude") -> None:
        self._client_name = client_name
        self._pulse = pulsectl.Pulse(client_name)
        self._stop = False

    def list_input_streams(self) -> list[Stream]:
        return [_to_stream(so) for so in self._pulse.source_output_list()]

    def get_stream(self, index: int) -> Optional[Stream]:
        for so in self._pulse.source_output_list():
            if so.index == index:
                return _to_stream(so)
        return None

    def set_stream_mute(self, index: int, mute: bool) -> None:
        try:
            self._pulse.source_output_mute(index, mute)
        except pulsectl.PulseOperationFailed as exc:
            log.warning("mute(%s, %s) failed: %s", index, mute, exc)

    def subscribe_input_events(self, callback: EventCallback) -> None:
        pending: list[pulsectl.PulseEventInfo] = []

        def event_cb(ev: pulsectl.PulseEventInfo) -> None:
            pending.append(ev)
            raise pulsectl.PulseLoopStop

        while not self._stop:
            try:
                self._pulse.event_mask_set("source_output")
                self._pulse.event_callback_set(event_cb)
                self._pulse.event_listen(timeout=1.0)
            except pulsectl.PulseDisconnected:
                log.warning("pulseaudio disconnected, reconnecting...")
                self._reconnect()
                continue
            except pulsectl.PulseError as exc:
                log.warning("pulse event loop error: %s", exc)
                time.sleep(0.5)
                continue
            while pending:
                ev = pending.pop(0)
                event = _to_event(ev)
                if event is not None:
                    callback(event)

    def stop(self) -> None:
        self._stop = True

    def close(self) -> None:
        try:
            self._pulse.close()
        except Exception:
            pass

    def __enter__(self) -> "PulseBackend":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    def _reconnect(self) -> None:
        try:
            self._pulse.close()
        except Exception:
            pass
        for attempt in range(10):
            if self._stop:
                return
            try:
                self._pulse = pulsectl.Pulse(self._client_name)
                return
            except pulsectl.PulseError:
                time.sleep(min(2 ** attempt, 30))
        raise RuntimeError("could not reconnect to pulseaudio")


def _to_event(ev) -> Optional[StreamEvent]:
    facility = _enum_name(getattr(ev, "facility", ""))
    if facility != "source_output":
        return None
    kind = _enum_name(getattr(ev, "t", ""))
    if kind not in {"new", "change", "remove"}:
        return None
    return StreamEvent(kind=kind, index=int(ev.index))


def _enum_name(value) -> str:
    # pulsectl wraps enums as `<EnumValue event-type=new>`. Extract the trailing name.
    text = str(value)
    if "=" in text:
        text = text.rsplit("=", 1)[1]
    return text.rstrip(">").strip()


def _to_stream(so) -> Stream:
    proplist = dict(so.proplist) if so.proplist else {}
    binary = proplist.get("application.process.binary")
    pid_raw = proplist.get("application.process.id")
    pid = _safe_int(pid_raw)
    app = (
        proplist.get("application.name")
        or proplist.get("media.name")
        or so.name
        or ""
    )
    return Stream(
        index=so.index,
        app=app,
        binary=binary,
        pid=pid,
        muted=bool(so.mute),
        proplist=proplist,
    )


def _safe_int(value) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
