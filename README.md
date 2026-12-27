# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-media-provider-peer/main/icon.png' card_color='#000000' width='50' height='50' style='vertical-align:bottom'/> ovos-media-provider-peer

The house's media as this device's own results. "Spil Kim Larsen" said to a
tablet: OCP asks its providers as always – and this one asks the house, which
searches the music on its NAS, radio, YouTube, SoundCloud, whatever it has.
OCP picks among all the results and plays the one it picks, here.

```
pip install ovos-media-provider-peer
```

- A MediaProvider (`opm.media.provider` "peer") – the new OCP way, no OCP skill.
- While this device borrows `ovos.media` with
  [peers](https://github.com/emkay-voice/ovos-PHAL-plugin-peers), it searches by
  asking `ovos.media.search`, answered by the lender's
  [ovos-PHAL-plugin-media-lender](https://github.com/emkay-voice/ovos-PHAL-plugin-media-lender),
  and returns the lender's releases. Each one's uri is an https address of the
  house's that a browser can play – the device plays it itself.
- Nothing borrowed, or the house away: `[]` at once. Peers is asked what is
  borrowed (`ovos.peers.get`), and that is kept half a minute, so a search
  never waits for a house that isn't there.
- Only a lender's answer counts (but see below): a device that lends its own media answers
  `ovos.media.search` too, and its providers are OCP's already.

## In the house itself

An OVOS that thinks for others – satellites of HiveMind – has its lender on its
own bus, and borrows nothing. This setting makes it ask that lender all the
same, so its satellites find the music it lends (as
[Emkay Home](https://github.com/emkay-voice/emkay-home) does):

[`here`](#without-the-control-panel) set to `true`.

## On the house's speakers

"Spil Kim Larsen i stuen": while the house's speakers are borrowed too
(`ovos.media.output`, the house's
[ovos-PHAL-plugin-media-output](https://github.com/emkay-voice/ovos-PHAL-plugin-media-output)),
a room of the house's said at the end is cut from the search, and the results
play on the house's speaker in that room instead of here. Rooms are matched
as said: "stuen" is "Stue".

Such a result's uri is `house-room////:…` (where and what). The package's
ovos-audio backend for it asks the house to play the address in the room,
and pause, resume and stop it there; the speaker fetches the music from the
house itself. With ovos-audio, installing the package is enough.

With ovos-media (ovos-plugin-manager 3) the same player is
`ovos-media-audio-plugin-house-room`. ovos-media does not load a remote player
by itself, so it needs an entry in `media`:

```json
"audio_players": {"house-room": {"module": "ovos-media-audio-plugin-house-room"}}
```

The contract is peers' [docs/LENDING.md](https://github.com/emkay-voice/ovos-PHAL-plugin-peers/blob/main/docs/LENDING.md),
part 3.

Made for [Emkay](https://github.com/emkay-voice/emkay), meant for any
OpenVoiceOS with peers.

## Without the control panel

The settings are in `~/.config/mycroft/mycroft.conf`, under `media_providers` → `peer`:

| Setting | Default | What it does |
|---|---|---|
| `here` | `false` | Ask the lender on this device's own bus: for an OVOS that thinks for others, [above](#in-the-house-itself) |
| `timeout` | `5.0` | Seconds a search may take |
| `enabled` | `true` | The provider itself. `false` turns it off |

For example, in the house itself:

```json
{
  "media_providers": {
    "peer": {
      "here": true
    }
  }
}
```

If `mycroft.conf` already has a `media_providers` part, put the plugin's part inside it. Restart
OpenVoiceOS afterwards.

## Questions and ideas

Ask, share an idea or show what you made in [Emkay's discussions](https://github.com/orgs/emkay-voice/discussions) – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-media-provider-peer/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen.
