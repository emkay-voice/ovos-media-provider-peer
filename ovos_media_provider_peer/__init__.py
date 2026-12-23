"""ovos-media-provider-peer: the house's media as this device's own results.

A MediaProvider (``opm.media.provider`` "peer") that, while this device
borrows ``ovos.media`` from another one with ovos-PHAL-plugin-peers (the
house, with ovos-PHAL-plugin-media-lender), searches by asking
``ovos.media.search`` - and returns the lender's releases as its own. OCP picks
among them and its other providers' results as usual, and plays the one it
picks itself: each release's uri is an address of the lender's that a
browser can play (a file on the house's NAS, a radio stream, YouTube).

Nothing borrowed, or the lender away: ``[]`` at once, as a provider does that
can't serve a query - peers is asked what is borrowed (``ovos.peers.get``),
and that is kept half a minute.

While the house's speakers are borrowed too (``ovos.media.output``), "play Kim
Larsen in the living room" searches the house for "Kim Larsen" and the
results play on the house's speaker in that room, not here (speakers.py,
backend.py).

In the house itself the lender is on this very bus, and nothing is borrowed.
With ``"here": true`` in this provider's settings it is asked all the same, so
an OVOS that thinks for others (HiveMind satellites) finds the music it lends.
"""
from __future__ import annotations

import threading
import time
import uuid
from typing import ClassVar, List, Optional, Set

from ovos_bus_client.message import Message
from ovos_plugin_manager.templates.media_provider import MediaProvider
from ovos_utils.log import LOG

from .compat import providers_are_media_skills
from .rooms import split_room
from .speakers import NS as SPEAKERS, HouseRoomExtractor, make_uri

NAME = "peer"
#: in a search's context: which question an answer belongs to
ASKED = "media_peer_asked"
NS = "ovos.media"
SEARCH_SECONDS = 5.0            # the lender's own answer comes within 4 (LENDING.md 3.1)
BORROWED_SECONDS = 30.0
ROOMS_SECONDS = 60.0
RETRY_SECONDS = 5.0

_bus = None
_bus_lock = threading.Lock()


def attach(bus) -> None:
    """The bus to use in this process (a test, or a host that has one at hand)."""
    global _bus
    _bus = bus


def get_bus():
    """The bus attached here, or a client of this OVOS's messagebus (the
    provider runs inside ovos-core's OCP pipeline, which keeps no bus for it)."""
    global _bus
    with _bus_lock:
        if _bus is None:
            try:
                from ovos_bus_client import MessageBusClient
                bus = MessageBusClient()
                bus.run_in_thread()
                if not bus.connected_event.wait(10):
                    LOG.warning("media peer: no messagebus")
                _bus = bus
            except Exception as e:  # noqa: BLE001 - no bus: nothing to ask
                LOG.warning(f"media peer: no messagebus: {e}")
                return None
        return _bus


def ask(bus, message: Message, reply_type: str, timeout: float) -> Optional[Message]:
    """The answer to this message and to no other. Two searches at once have the same reply type, and the first answer
    is not both's: each question has an id in its context, which the answer brings back. One without an id is taken -
    from a lender whose answers don't keep the context."""
    message.context[ASKED] = mine = uuid.uuid4().hex
    done, got = threading.Event(), []

    def answered(reply):
        if (reply.context or {}).get(ASKED, mine) == mine and not got:
            got.append(reply)
            done.set()

    bus.on(reply_type, answered)
    try:
        bus.emit(message)
        done.wait(timeout)
    finally:
        bus.remove(reply_type, answered)
    return got[0] if got else None


class PeerMediaProvider(MediaProvider):
    """The lender's media search, as this device's."""

    name: ClassVar[str] = NAME

    def __init__(self, config: Optional[dict] = None):
        super().__init__(config)
        providers_are_media_skills()     # until OCP has its fix (compat.py)
        self.timeout = float(self.config.get("timeout", SEARCH_SECONDS))
        self.here = self.config.get("here") is True   # the lender is on this bus: the house itself
        self._lender: Optional[str] = None
        self._speakers: Optional[str] = None
        self._asked_at = float("-inf")   # never: time.monotonic() may be small just after boot
        self._rooms: list = []
        self._rooms_at = float("-inf")

    def lender(self, bus) -> Optional[str]:
        """Who this device borrows ovos.media from now (peers' answer, kept half a minute)."""
        if time.monotonic() - self._asked_at < BORROWED_SECONDS:
            return self._lender
        self._asked_at = time.monotonic()
        try:
            reply = bus.wait_for_response(Message("ovos.peers.get", {}), "ovos.peers.get.response", 1.0)
        except Exception:  # noqa: BLE001
            reply = None
        borrowing = ((reply.data or {}).get("borrowing") or {}) if reply else {}
        self._lender = borrowing.get(NS)
        self._speakers = borrowing.get(SPEAKERS)
        return self._lender

    def rooms(self, bus) -> list:
        """The rooms of the house's speakers, while they are borrowed (kept a minute)."""
        if not self._speakers:
            return []
        if time.monotonic() - self._rooms_at < ROOMS_SECONDS:
            return self._rooms
        self._rooms_at = time.monotonic()
        try:
            reply = bus.wait_for_response(Message(f"{SPEAKERS}.get", {}), f"{SPEAKERS}.get.response", 3.0)
        except Exception:  # noqa: BLE001
            reply = None
        lent = reply is not None and ((reply.context or {}).get("peers") or {}).get("from")
        if not lent or (reply.data or {}).get("ok") is False:
            # no answer, or the house said no (not ready yet, away): ask again soon
            self._rooms_at = time.monotonic() - ROOMS_SECONDS + RETRY_SECONDS
            self._rooms = []
            return self._rooms
        self._rooms = [r for r in (reply.data or {}).get("rooms") or [] if isinstance(r, str)]
        return self._rooms

    def search(self, signals, lang: str = "en-us", *,
               supported_playback_types: Optional[Set[str]] = None,
               blocked_genres: Optional[Set[str]] = None,
               region: Optional[str] = None,
               session_id: Optional[str] = None) -> List:
        bus = get_bus()
        if bus is None or not (self.here or self.lender(bus)):
            return []
        room = None
        rooms = self.rooms(bus) if (signals.title or "").strip() and not self.here else []
        if rooms:
            query, room = split_room(signals.title, lang, rooms)
            if room and query:
                signals = signals.model_copy(update={"title": query})
            else:
                room = None
        data = {"signals": signals.model_dump(mode="json", exclude_none=True), "lang": lang}
        if supported_playback_types:
            data["supported_playback_types"] = sorted(str(t) for t in supported_playback_types)
        if blocked_genres:
            data["blocked_genres"] = sorted(blocked_genres)
        if region:
            data["region"] = region
        context = {"session": {"session_id": session_id}} if session_id else {}
        try:
            reply = ask(bus, Message(f"{NS}.search", data, context), f"{NS}.search.response", self.timeout)
        except Exception as e:  # noqa: BLE001
            LOG.debug(f"media peer: {e}")
            reply = None
        if reply is None:
            return []
        lender = ((reply.context or {}).get("peers") or {}).get("from")
        if not lender and not self.here:
            return []          # answered here, not by a lender: this device's own providers are asked anyway
        if (reply.data or {}).get("ok") is False:
            if ((reply.data.get("error") or {}).get("code")) in ("peer_unavailable", "peer_timeout"):
                self._asked_at = time.monotonic()        # away: don't ask again for half a minute
                self._lender = None
            return []
        return self._releases(reply.data.get("results") or [], lender, room)

    @staticmethod
    def _releases(results: list, lender: Optional[str], room: Optional[str] = None) -> list:
        from mediavocab import Release
        out = []
        for item in results:
            try:
                r = Release.model_validate(item)
            except Exception as e:  # noqa: BLE001 - one bad result doesn't spoil the rest
                LOG.debug(f"media peer: a result left out: {e}")
                continue
            if lender:
                r.extra["lent_by"] = lender
            if room:
                r.extra["room"] = room
                artist = r.work.extra.get("artist") if isinstance(r.work.extra, dict) else ""
                r.uri = make_uri(room, r.uri or "", r.work.title or "", str(artist or ""), r.image or "")
            out.append(r)
        return out


__all__ = ["PeerMediaProvider", "HouseRoomExtractor", "attach", "get_bus"]
