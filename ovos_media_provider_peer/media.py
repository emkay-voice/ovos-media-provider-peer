# Copyright 2026 emkay-voice
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""The ovos-media player: the house's speaker in the room said.

The same as backend.py, for ovos-media instead of ovos-audio. It is a remote
player, so ovos-media only loads it with an entry under media.audio_players:

    "audio_players": {"house-room": {"module": "ovos-media-audio-plugin-house-room"}}

The house does not say when its speaker reaches the end of a track, so this
reports the start and a stop, and leaves the end to the speaker.
"""
from __future__ import annotations

from typing import List, Optional

from ovos_plugin_manager.templates.media import PlaybackEvent, RemoteAudioPlayerBackend
from ovos_utils.log import LOG

from .backend import PLAY_SECONDS, ask
from .speakers import SEI, URI_PREFIX, read_uri


class HouseRoomMediaBackend(RemoteAudioPlayerBackend):
    can_seek = False

    def __init__(self, config=None, bus=None):
        super().__init__(config=config, bus=bus)
        self._uri: Optional[str] = None
        self.current: Optional[dict] = None    # make_uri's parts of what plays

    def supported_uris(self) -> List[str]:
        return [URI_PREFIX.rstrip(":"), SEI + "//", SEI]

    def load_track(self, uri: str, metadata: dict = None) -> bool:
        if read_uri(uri) is None:
            return False
        self._uri = uri
        self.meta = dict(metadata or {})
        return True

    def play(self):
        parts = read_uri(self._uri)
        if parts is None:
            self.report(PlaybackEvent.ERROR, error="no track", uri=self._uri or SEI)
            return
        data = {k: parts[k] for k in ("room", "uri", "title", "artist", "image") if parts.get(k)}
        answer = ask(self.bus, "play", data, PLAY_SECONDS)
        if answer.get("ok") is False:
            LOG.warning(f"house-room: the house did not play it in {parts['room']}: {answer.get('error')}")
            self.current = None
            self.report(PlaybackEvent.ERROR, error=str(answer.get("error")), uri=self._uri)
            return
        self.current = parts
        self.report(PlaybackEvent.TRACK_START, uri=self._uri)

    def _control(self, kind: str) -> bool:
        if not self.current:
            return False
        return ask(self.bus, kind, {"room": self.current["room"]}).get("ok") is not False

    def _stop(self) -> bool:
        if not self.current:
            return False
        self._control("stop")
        self.current = None
        self.report_track_end(uri=self._uri)
        return True

    def pause(self):
        self._control("pause")

    def resume(self):
        self._control("resume")

    def track_info(self) -> dict:
        c = self.current or {}
        title = c.get("title") or self.meta.get("title", "")
        return {"title": title, "name": title, "album": self.meta.get("album", ""),
                "artist": c.get("artist") or self.meta.get("artist", ""),
                "image": c.get("image") or self.meta.get("image", "")}

    def get_track_length(self) -> Optional[int]:
        return -1 if self.current else None     # the house does not say

    def get_track_position(self) -> Optional[int]:
        return 0 if self.current else None
