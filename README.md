# ovos-media-provider-peer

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
- Only a lender's answer counts: a device that lends its own media answers
  `ovos.media.search` too, and its providers are OCP's already.

The contract is peers' [docs/LENDING.md](https://github.com/emkay-voice/ovos-PHAL-plugin-peers/blob/dev/docs/LENDING.md),
part 3.

Made for [Emkay](https://github.com/emkay-voice/emkay), meant for any
OpenVoiceOS with peers.

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained
by Andreas Lorensen.
