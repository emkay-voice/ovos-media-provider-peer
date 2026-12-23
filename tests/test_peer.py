"""The house's media as the tablet's own results: through peers' own exchange,
with the house's ovos-PHAL-plugin-media-lender answering."""
import time
import urllib.request

import pytest
from mediavocab import MediaType, Release, Signals, Work
from ovos_bus_client.message import Message
from ovos_utils.fakebus import FakeBus

import ovos_media_provider_peer as peer
from ovos_media_provider_peer import PeerMediaProvider


class Provider:
    """The house's own provider (its NAS)."""

    def __init__(self, releases):
        self.releases, self.asked = releases, []

    def search(self, signals, lang="en-us", **env):
        self.asked.append((signals, lang, env))
        return list(self.releases)

    def shutdown(self):
        pass


def answer_peers_get(bus, exchange):
    """What PeersPlugin answers on ovos.peers.get: the exchange's view."""
    bus.on("ovos.peers.get", lambda m: bus.emit(m.response(exchange.status())))


@pytest.fixture
def house(tmp_path):
    from ovos_phal_plugin_media_lender import MediaLenderPlugin
    from ovos_phal_plugin_media_lender.streams import Streams
    from ovos_phal_plugin_peers import offers as O
    from ovos_phal_plugin_peers.exchange import Exchange
    from ovos_phal_plugin_peers.link import loopback

    song = tmp_path / "susan.mp3"
    song.write_bytes(b"ID3" + b"x" * 997)
    nas = Provider([Release(work=Work(title="Susan Himmelblå", media_type=MediaType.MUSIC),
                            uri=song.as_uri(), match_confidence=0.9)])
    house_bus, tab_bus = FakeBus(), FakeBus()
    streams = Streams("", "127.0.0.1", 0)
    lender = MediaLenderPlugin(bus=house_bus, config={}, providers={"local": nas}, streams=streams)
    pi = Exchange(house_bus, "pi", "Huset", offers={"ovos.media": O.clean("ovos.media")})
    tab = Exchange(tab_bus, "tab", "Emkay", kind="browser", timeout=3)
    answer_peers_get(tab_bus, tab)

    class H:
        pass
    h = H()
    h.house_bus, h.tab_bus, h.nas, h.tab, h.pi, h.streams = house_bus, tab_bus, nas, tab, pi, streams

    def connect():
        a, b = loopback("tab", "pi")
        pi.add_link(b)
        tab.add_link(a)
    h.connect = connect
    peer.attach(tab_bus)
    yield h
    lender.shutdown()
    pi.close()
    tab.close()
    peer.attach(None)


def test_the_houses_music_as_this_devices_own(house):
    house.connect()
    p = PeerMediaProvider()
    got = p.search(Signals(title="susan himmelblå"), "da-dk", supported_playback_types={"audio"})
    assert [r.work.title for r in got] == ["Susan Himmelblå"]
    assert got[0].extra["lent_by"] == "pi" and got[0].match_confidence == 0.9
    signals, lang, env = house.nas.asked[0]
    assert signals.title == "susan himmelblå" and lang == "da-dk" and env == {"supported_playback_types": {"audio"}}
    # the tablet plays it from the house's address, with CORS
    r = urllib.request.urlopen(urllib.request.Request(got[0].uri, headers={"Range": "bytes=0-2"}), timeout=5)
    assert r.status == 206 and r.read() == b"ID3" and r.headers["Access-Control-Allow-Origin"] == "*"


def test_nothing_borrowed_nothing_asked_and_no_wait(house):
    p = PeerMediaProvider()                     # not connected: nothing borrowed
    t = time.monotonic()
    assert p.search(Signals(title="susan")) == []
    assert time.monotonic() - t < 1.5 and house.nas.asked == []
    assert p.search(Signals(title="susan")) == []           # and peers isn't asked again at once


def test_without_peers_at_all(house):
    peer.attach(FakeBus())                                   # nobody answers ovos.peers.get
    assert PeerMediaProvider().search(Signals(title="susan")) == []


def test_an_answer_from_this_device_is_not_a_lenders(house):
    """A lender on this device too: its own providers are OCP's already."""
    house.tab_bus.on("ovos.media.search", lambda m: house.tab_bus.emit(m.response({"ok": True, "results": [
        Release(work=Work(title="Here", media_type=MediaType.MUSIC), uri="https://x").model_dump(mode="json")]})))
    p = PeerMediaProvider()
    p._lender, p._asked_at = "pi", time.monotonic()          # as if borrowed
    house.tab.borrowed = {}                                  # but peers doesn't forward
    assert p.search(Signals(title="here")) == []


def test_the_house_itself_asks_its_lender_on_its_own_bus(house):
    """The house's OVOS thinks for its satellites: the lender is on this bus, nothing is borrowed."""
    peer.attach(house.house_bus)
    assert PeerMediaProvider().search(Signals(title="susan himmelblå"), "da-dk") == []
    got = PeerMediaProvider({"here": True}).search(Signals(title="susan himmelblå"), "da-dk")
    assert [r.work.title for r in got] == ["Susan Himmelblå"]
    assert "lent_by" not in got[0].extra and got[0].uri.startswith("http")


def test_here_without_a_lender_finds_nothing(house):
    peer.attach(FakeBus())
    assert PeerMediaProvider({"here": True, "timeout": 0.2}).search(Signals(title="susan"), "da-dk") == []


def test_two_searches_at_once_get_their_own_answers(monkeypatch):
    """The answers have the same type, and the first to come is not both's."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    from mediavocab import MediaType, Signals
    from ovos_utils.fakebus import FakeBus
    import ovos_media_provider_peer as peer
    bus, both = FakeBus(), threading.Barrier(2)

    def lender(message):
        title = message.data["signals"]["title"]
        both.wait(5)            # both have asked before either is answered
        bus.emit(message.response({"ok": True, "results": [
            {"work": {"title": f"{title} - Song", "media_type": "music"}, "uri": f"https://h/{title}"}]}))
    bus.on("ovos.media.search", lender)
    monkeypatch.setattr(peer, "get_bus", lambda: bus)
    p = peer.PeerMediaProvider({"here": True})
    with ThreadPoolExecutor(2) as pool:
        got = list(pool.map(lambda t: p.search(Signals(title=t, medium=MediaType.MUSIC, role="query"), "da-dk"), ["Queen", "Abba"]))
    assert [[r.work.title for r in found] for found in got] == [["Queen - Song"], ["Abba - Song"]]
