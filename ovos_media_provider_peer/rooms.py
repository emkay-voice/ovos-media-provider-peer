"""Where to play: "... i stuen", "... in the kitchen" – a room of the house's.

The rooms are the house's (``ovos.media.output.get``), so nothing about the
house is written here: only the little words that come before a room in each
language. A room said is cut from what is searched for ("Kim Larsen i stuen"
searches "Kim Larsen"). A spoken room may carry an ending its name has not:
Danish "stuen", "køkkenet" for "Stue", "Køkken"; Basque "egongelan" for
"Egongela" (Basque has no word before the room, the ending says "in").
"""
from __future__ import annotations

import re
import unicodedata
from typing import Optional

#: the words before a room, longest first
PREPOSITIONS = {
    "en": ["in the", "on the", "in my", "in", "on"],
    "da": ["inde i", "ude i", "oppe i", "nede i", "i", "på"],
    "de": ["in der", "in dem", "auf dem", "auf der", "im", "in", "auf"],
    "es": ["en el", "en la", "en los", "en las", "en"],
    "fr": ["dans le", "dans la", "dans les", "dans l'", "sur le", "sur la", "dans", "au", "à la", "sur"],
    "it": ["nella", "nello", "nel", "nell'", "sulla", "sul", "in"],
    "nl": ["in de", "in het", "op de", "op het", "in", "op"],
    "pt": ["na", "no", "nas", "nos", "em"],
    "ca": ["a la", "al", "a l'", "a", "en"],
    "gl": ["na", "no", "nas", "nos", "en"],
    "eu": [],
}
#: an ending a spoken room may have that its name has not
MAX_ENDING = 4


def _lang(lang: str) -> str:
    return (lang or "en").replace("_", "-").split("-")[0].lower()


def norm(text: str) -> str:
    """Lower case, no punctuation, single spaces (accents kept: "køkken")."""
    text = unicodedata.normalize("NFC", str(text or "")).casefold()
    text = re.sub(r"[^\w' ]+", " ", text)
    return " ".join(text.split())


def _fits(spoken: str, name: str) -> bool:
    if not name:
        return False
    if spoken == name:
        return True
    return (len(name) >= 3 and spoken.startswith(name)
            and len(spoken) - len(name) <= MAX_ENDING and " " not in spoken[len(name):])


def split_room(phrase: str, lang: str, rooms: list[str]) -> tuple[str, Optional[str]]:
    """(what to search for, the room said as the house names it), or
    (phrase, None) when no room of the house's was said at the end."""
    words = norm(phrase).split()
    preps = [p.split() for p in PREPOSITIONS.get(_lang(lang), PREPOSITIONS["en"])]
    names = sorted(((norm(r), r) for r in rooms if norm(r)), key=lambda x: -len(x[0]))
    for n in (3, 2, 1):
        if len(words) <= n:
            continue
        spoken = " ".join(words[-n:])
        room = next((r for name, r in names if _fits(spoken, name)), None)
        if room is None:
            continue
        before = words[:-n]
        if not preps:                      # Basque: the ending says "in"
            return " ".join(before), room
        for prep in sorted(preps, key=len, reverse=True):
            if len(before) > len(prep) and before[-len(prep):] == prep:
                return " ".join(before[:-len(prep)]), room
    return phrase.strip(), None
