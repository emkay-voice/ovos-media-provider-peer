"""The ovos-audio backend for "house-room" uris: the house's speakers.

ovos-audio picks a backend by the uri's type: "house-room////:…" is this
one's (speakers.py). It is a remote backend – nothing plays on this device –
so play, pause, resume and stop go to the house (``ovos.media.output.*``,
which peers forwards to the house that lends its speakers). Installing the
package is enough: autodetect() makes the one backend.
"""
from __future__ import annotations

from typing import List, Optional

from ovos_bus_client.message import Message
from ovos_plugin_manager.templates.audio import RemoteAudioBackend
from ovos_utils.log import LOG

from .speakers import NS, SEI, URI_PREFIX, read_uri

BACKEND = "house-room"
PLAY_SECONDS = 15        # the house's answer: its speaker may take a while to wake
CONTROL_SECONDS = 8


def ask(bus, kind: str, data: dict, timeout: float = CONTROL_SECONDS) -> dict:
    """Ask the house's ovos-PHAL-plugin-media-output, and wait for its answer."""
    msg = Message(f"{NS}.{kind}", data, {"source": BACKEND})
    try:
        reply = bus.wait_for_response(msg, f"{NS}.{kind}.response", timeout=timeout)
    except Exception as e:  # noqa: BLE001
        LOG.debug(f"house-room: {kind}: {e}")
        reply = None
    if reply is None:
        return {"ok": False, "error": {"code": "no_answer"}}
    return reply.data or {}


class HouseRoomBackend(RemoteAudioBackend):
    def __init__(self, config=None, bus=None, name=BACKEND):
        super().__init__(config or {}, bus, name)
        self.current: Optional[dict] = None    # make_uri's parts of what plays

    def supported_uris(self) -> List[str]:
        return [URI_PREFIX.rstrip(":"), SEI + "//", SEI]

    def _ask(self, kind: str, data: dict, timeout: float = CONTROL_SECONDS) -> dict:
        return ask(self.bus, kind, data, timeout)

    def play(self, repeat=False):
        parts = read_uri(self._now_playing)
        if parts is None:
            LOG.warning(f"house-room: not a uri of mine: {self._now_playing}")
            self.ocp_error()
            return
        data = {k: parts[k] for k in ("room", "uri", "title", "artist", "image") if parts.get(k)}
        answer = self._ask("play", data, PLAY_SECONDS)
        if answer.get("ok") is False:
            LOG.warning(f"house-room: the house did not play it in {parts['room']}: {answer.get('error')}")
            self.current = None
            self.ocp_error()
            return
        self.current = parts
        if self._track_start_callback:
            self._track_start_callback(self._now_playing)

    def _control(self, kind: str) -> bool:
        if not self.current:
            return False
        return self._ask(kind, {"room": self.current["room"]}).get("ok") is not False

    def stop(self) -> bool:
        was = self._control("stop")
        self.current = None
        return was

    def pause(self):
        self._control("pause")

    def resume(self):
        self._control("resume")

    def next(self):
        pass        # one result at a time; OCP moves on by playing the next

    def previous(self):
        pass

    def lower_volume(self):
        pass        # the speaker is in another room than the one listening, maybe

    def restore_volume(self):
        pass

    def track_info(self) -> dict:
        c = self.current or {}
        return {"title": c.get("title", ""), "artist": c.get("artist", ""), "album": "",
                "image": c.get("image", ""), "name": c.get("title", "")}

    def get_track_length(self) -> int:
        return 0

    def get_track_position(self) -> int:
        return 0

    def set_track_position(self, milliseconds):
        pass

    def shutdown(self):
        self.stop()
        super().shutdown()


def autodetect(config, bus):
    """OPM: one backend, whatever Audio.backends says."""
    return [HouseRoomBackend({}, bus, BACKEND)]


load_service = autodetect
