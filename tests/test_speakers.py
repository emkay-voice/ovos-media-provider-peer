"""'Play it in the living room': the house's music on the house's speakers,
through peers' own exchange, with the house's ovos-PHAL-plugin-media-lender and
ovos-PHAL-plugin-media-output answering."""
import time

import pytest
from mediavocab import MediaType, Release, Signals, Work
from ovos_bus_client.message import Message
from ovos_utils.fakebus import FakeBus

import ovos_media_provider_peer as peer
from ovos_media_provider_peer import PeerMediaProvider
from ovos_media_provider_peer.backend import HouseRoomBackend
from ovos_media_provider_peer.rooms import split_room
from ovos_media_provider_peer.speakers import HouseRoomExtractor, make_uri, played_uri, read_uri
from ovos_phal_plugin_media_output import OutputPlugin

from test_peer import Provider, answer_peers_get


class Speaker(OutputPlugin):
    name = "cast"

    def __init__(self):
        super().__init__({}, None)
        self.calls = []
        self.state_now = "idle"

    def outputs(self):
        return [{"id": "c1", "name": "Stuehøjttaler", "state": self.state_now}]

    def play(self, oid, uri, meta):
        self.calls.append(("play", oid, uri, meta))
        self.state_now = "playing"

    def control(self, oid, action):
        self.calls.append((action, oid))
        self.state_now = {"pause": "paused", "resume": "playing", "stop": "idle"}[action]


@pytest.fixture
def house(tmp_path):
    from ovos_phal_plugin_media_lender import MediaLenderPlugin
    from ovos_phal_plugin_media_lender.streams import Streams
    from ovos_phal_plugin_media_output import MediaOutputPlugin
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
    speaker = Speaker()
    outputs = MediaOutputPlugin(bus=house_bus, config={"data_dir": str(tmp_path / "out"),
                                                       "rooms": {"cast:c1": "Stue"}},
                                plugins={"cast": speaker}, classes={})
    pi = Exchange(house_bus, "pi", "Huset", offers={"ovos.media": O.clean("ovos.media"),
                                                    "ovos.media.output": O.clean("ovos.media.output")})
    tab = Exchange(tab_bus, "tab", "Emkay", kind="browser", timeout=3)
    answer_peers_get(tab_bus, tab)
    a, b = loopback("tab", "pi")
    pi.add_link(b)
    tab.add_link(a)
    for _ in range(50):                  # the house answers for its speakers before anything is asked
        reply = tab_bus.wait_for_response(Message("ovos.media.output.get"), "ovos.media.output.get.response", 1)
        if reply is not None and reply.data.get("ok") and reply.data.get("rooms"):
            break
        time.sleep(0.1)
    peer.attach(tab_bus)

    class H:
        pass
    h = H()
    h.tab_bus, h.nas, h.speaker = tab_bus, nas, speaker
    yield h
    outputs.shutdown()
    lender.shutdown()
    pi.close()
    tab.close()
    peer.attach(None)


def test_rooms_said():
    assert split_room("Kim Larsen i stuen", "da-dk", ["Stue", "Køkken"]) == ("kim larsen", "Stue")
    assert split_room("Kim Larsen inde i køkkenet", "da-dk", ["Stue", "Køkken"]) == ("kim larsen", "Køkken")
    assert split_room("jazz in the living room", "en-us", ["Living room"]) == ("jazz", "Living room")
    assert split_room("Kim Larsen", "da-dk", ["Stue"]) == ("Kim Larsen", None)
    assert split_room("musikken fra stuen", "da-dk", ["Stue"]) == ("musikken fra stuen", None)


def test_the_uri_says_where_and_what():
    uri = make_uri("Stue", "https://house/media/abc.mp3", "Susan Himmelblå")
    assert HouseRoomExtractor().validate_uri(uri)
    assert read_uri(uri) == read_uri(played_uri(uri)) == \
        {"room": "Stue", "uri": "https://house/media/abc.mp3", "title": "Susan Himmelblå"}
    assert read_uri("https://house/media/abc.mp3") is None


def test_played_on_the_houses_speaker_in_the_room_said(house):
    got = PeerMediaProvider().search(Signals(title="susan himmelblå i stuen"), "da-dk")
    assert [r.work.title for r in got] == ["Susan Himmelblå"]
    assert house.nas.asked[0][0].title == "susan himmelblå"          # the room is not searched for
    parts = read_uri(got[0].uri)
    assert parts["room"] == "Stue" and parts["uri"].startswith("http://127.0.0.1:")

    backend = HouseRoomBackend({}, house.tab_bus)
    started = []
    backend.set_track_start_callback(started.append)
    backend._now_playing = played_uri(got[0].uri)
    backend.play()
    kind, oid, uri, meta = house.speaker.calls[-1]
    assert (kind, oid, uri, meta["title"]) == ("play", "c1", parts["uri"], "Susan Himmelblå")
    assert started == [backend._now_playing]
    assert backend.track_info()["title"] == "Susan Himmelblå"
    backend.pause()
    assert house.speaker.state_now == "paused"
    backend.resume()
    assert backend.stop() is True
    assert house.speaker.calls[-1] == ("stop", "c1")


def test_without_a_room_it_plays_here(house):
    got = PeerMediaProvider().search(Signals(title="susan himmelblå"), "da-dk")
    assert got[0].uri.startswith("http://127.0.0.1:") and "room" not in got[0].extra


def test_a_room_the_house_has_not(house):
    got = PeerMediaProvider().search(Signals(title="susan himmelblå i garagen"), "da-dk")
    assert house.nas.asked[0][0].title == "susan himmelblå i garagen"
    assert all(read_uri(r.uri) is None for r in got)


def test_the_ovos_media_player_in_the_room_said(house):
    media = pytest.importorskip("ovos_plugin_manager.templates.media")
    if not hasattr(media, "PlaybackEvent"):
        pytest.skip("needs ovos-plugin-manager 3")
    from ovos_media_provider_peer.media import HouseRoomMediaBackend
    PlaybackEvent = media.PlaybackEvent

    got = PeerMediaProvider().search(Signals(title="susan himmelblå i stuen"), "da-dk")
    parts = read_uri(got[0].uri)
    backend = HouseRoomMediaBackend({}, house.tab_bus)        # as ovos-media makes it
    events = []
    backend.bind_event_reporter(lambda event, **data: events.append((event, data)))
    uri = played_uri(got[0].uri)
    assert uri.split(":")[0] in backend.supported_uris()
    assert backend.get_track_length() is None
    assert backend.load_track(uri) and not backend.load_track("https://example.com/x.mp3")
    backend.play()
    kind, oid, played, meta = house.speaker.calls[-1]
    assert (kind, oid, played, meta["title"]) == ("play", "c1", parts["uri"], "Susan Himmelblå")
    assert events == [(PlaybackEvent.TRACK_START, {"uri": uri})]
    assert backend.track_info()["title"] == "Susan Himmelblå"
    backend.pause()
    assert house.speaker.state_now == "paused"
    backend.resume()
    assert backend.stop() is True
    assert house.speaker.calls[-1] == ("stop", "c1")
    assert events[-1] == (PlaybackEvent.STOPPED, {"uri": uri})
    assert backend.stop() is False


def test_the_ovos_media_player_without_a_house(monkeypatch):
    media = pytest.importorskip("ovos_plugin_manager.templates.media")
    if not hasattr(media, "PlaybackEvent"):
        pytest.skip("needs ovos-plugin-manager 3")
    from ovos_media_provider_peer import media as player
    monkeypatch.setattr(player, "PLAY_SECONDS", 0.2)
    backend = player.HouseRoomMediaBackend({}, FakeBus())
    events = []
    backend.bind_event_reporter(lambda event, **data: events.append((event, data)))
    uri = make_uri("Stue", "https://house/media/abc.mp3")
    backend.load_track(uri)
    backend.play()
    assert events[-1][0] == media.PlaybackEvent.ERROR and events[-1][1]["uri"] == uri
    assert backend.stop() is False
