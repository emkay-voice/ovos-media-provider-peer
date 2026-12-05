"""Played on the house's speakers: "play Kim Larsen in the living room".

While this device borrows the house's speakers (``ovos.media.output``) as
well as its music, a room of the house's said at the end of what to play
makes the provider's results play there, not here. Such a result's uri says
where and what:

    house-room////:<{"room", "uri", "title", "artist", "image"} as JSON, quoted>

OCP hands it to ovos-audio, whose backend for it (backend.py) asks the house
to play the address in the room (``ovos.media.output.play``, forwarded by
peers) and to pause, resume and stop it there. The speaker fetches the music
from the house itself.
"""
from __future__ import annotations

import json
from typing import Any, List, Optional
from urllib.parse import quote, unquote

from ovos_plugin_manager.templates.ocp import OCPStreamExtractor
from ovos_utils import classproperty

SEI = "house-room"
URI_PREFIX = SEI + "////:"
NS = "ovos.media.output"


def make_uri(room: str, uri: str, title: str = "", artist: str = "", image: str = "") -> str:
    data = {"room": room, "uri": uri}
    for k, v in (("title", title), ("artist", artist), ("image", image)):
        if v:
            data[k] = v
    return URI_PREFIX + quote(json.dumps(data, ensure_ascii=False, separators=(",", ":")), safe="")


def played_uri(uri: str) -> str:
    """What the extractor makes of a result's uri: "house-room:<the rest>".
    OCP's extractors run again for as long as a uri starts with "<sei>//"."""
    return SEI + ":" + uri[len(SEI):].lstrip("/").lstrip(":")


def read_uri(uri: Any) -> Optional[dict[str, str]]:
    """make_uri's parts, or None for any other uri (also the extracted form)."""
    if isinstance(uri, (list, tuple)):     # (uri, mime)
        uri = uri[0] if uri else None
    if not isinstance(uri, str) or not (uri.startswith(SEI + ":") or uri.startswith(SEI + "//")):
        return None
    try:
        data = json.loads(unquote(uri[len(SEI):].lstrip("/").lstrip(":")))
    except ValueError:
        return None
    if not isinstance(data, dict) or not data.get("room") or not data.get("uri"):
        return None
    return {k: str(v) for k, v in data.items() if isinstance(v, str)}


class HouseRoomExtractor(OCPStreamExtractor):
    """Tells OCP (and ovos-audio) that "house-room//" is known here. The
    backend plays the uri itself; the extracted form only drops the slashes."""

    @classproperty
    def supported_seis(cls) -> List[str]:
        return [SEI]

    def validate_uri(self, uri) -> bool:
        return isinstance(uri, str) and uri.startswith(SEI + "//") and read_uri(uri) is not None

    def extract_stream(self, uri, video=True):
        return {"uri": played_uri(uri)}
