"""Quiet notes (0.110, 4.5): one line a standing matter, and a Needs you only for
what the owner can do.

Last night's logs held 1,000 to 1,700 note lines a year a fort: the same matter said
again each time its words moved (a raving dwarf in another room, miasma on other
tiles). Here a note's *matter* is what it is about: its first words without numbers,
places, titles and what follows the first colon. A matter is printed when it is new,
then once in REMIND_DAYS while it stands. Every line still goes where it went before
(standing.json, the panel, the memory), and each change of words into the fort's own
notes.log; only the night's log is quiet.

A failing rule ("rule x failed ...") is never quiet: loud() lines are printed as before.
"""

from __future__ import annotations

import re

REMIND_DAYS = 336            # a year: a matter standing so long is said again
AGAIN_DAYS = 168              # gone this long and back: new again
KEPT = 600                   # matters remembered a fort
LOUD = re.compile(r"^(?:rule |quiet rule:|cycle |\w+ failed)", re.I)   # (run_digest reads the quiet rules in the log)

FULL_BYTES = 3_000_000       # notes.log, and one old copy
_FULL: dict = {}
SEEN: dict = {}              # {fort key: {matter: [last seen day, last printed day]}}

_QUOTED = re.compile(r'\s*[“"][^“”"]*[”"]')
_PAREN = re.compile(r"\([^()]*\)")
_NUM = re.compile(r"[-+~]?\d[\d.,%/]*")
_PLACE = re.compile(r"\b(?:at )?[xyz]N\b|\belevation N\b|\bzN\b")
_PERSON = re.compile(r'^[^"“:;()]{2,60} ["“][^"”]*["”],? [^:;()]*?(?= (?:has|is|stays|was|carries|would|lies)\b|:|$)')
_NAMED = re.compile(r'[^\W\d_][\w\'’-]* [^\W\d_][\w\'’-]* ["“][^"”]*["”](?:, [A-Z][a-z]+(?: [A-Z][a-z]+)?)?')
GRAVE = re.compile(r"\b(?:insane|raving|berserk|melancholy|catatonic|starving|dehydrated|thirsty|dying|bleed|no way to drink|walk to a drink|drink in reach)", re.I)   # each dwarf's own
SHORT = 14                   # a first part this short names a rule, not the matter: the next part counts too


def matter(note: str) -> str:
    """What a note is about."""
    s = str(note)
    if not GRAVE.search(s):
        s = _NAMED.sub("one", _PERSON.sub("one", s))    # "X, Axe Lord stays in the squad": the matter, not the man
    s = _QUOTED.sub("", s)
    for _ in range(3):
        s = _PAREN.sub("", s)
    s = _NUM.sub("N", s)
    s = _PLACE.sub("", s)
    parts = re.split(r"[:;]\s", s, maxsplit=2)
    head = parts[0]
    if len(head.strip()) < SHORT and len(parts) > 1:
        head += ": " + parts[1].split(",")[0]
    return re.sub(r"\W+", " ", head).strip().lower()[:80]


def loud(note: str) -> bool:
    return bool(LOUD.match(str(note)))


def fresh(key: str, notes: list, day: int, seen: dict | None = None) -> list:
    """The quiet notes to print this cycle; the rest stand as they stood."""
    book = (SEEN if seen is None else seen).setdefault(key, {})
    if any(v[0] > day for v in book.values()):
        book.clear()                          # an older save: everything is new again
    out = []
    for n in notes:
        if loud(n):
            continue
        m = matter(n)
        v = book.pop(m, None)
        new = v is None or day - v[0] >= AGAIN_DAYS or day - v[1] >= REMIND_DAYS
        book[m] = [day, day if new else v[1]]
        if new:
            out.append(n)
    while len(book) > KEPT:
        del book[next(iter(book))]
    return out


# --- Needs you ---------------------------------------------------------------------------
# The AI's own work that hasn't come right yet. The owner can't do more about these than
# the AI, which goes on trying: they are told as notes. (24 Dec: 29 of 34 were these.)
OWN = (re.compile(r"^(?:LONG WAIT: )?(?:the|a) [\w -]+ planned at .+ has waited \d+ days"),
       re.compile(r"^LONG WAIT: .+ is the cavern way's"),
       re.compile(r"in bed, can't stand to walk to a drink and the AI could not get water"),
       re.compile(r"has no way to drink and the AI could not open one"),
       re.compile(r"is dehydrated with drink in reach and the AI found nothing"),
       re.compile(r"^(?:missions|Make contact) \(13b\): the AI's try to .+ stopped"))


def printed(folder, key: str, notes: list, day: int, stamp: str) -> list:
    """What the log shows of this cycle's notes; every changed one goes to the
    fort's own notes.log, so nothing a later look needs is lost. Never raises."""
    from memstore import cap_file
    new = fresh(key, notes, day)
    try:
        old = _FULL.get(key, set())
        now = {re.sub(r"\d+", "#", n): n for n in notes}
        more = [n for sh, n in now.items() if sh not in old]
        if folder is None:
            _FULL[key] = old & set(now)      # nothing written: what is new now is written once there is a folder
        elif more:
            folder.mkdir(parents=True, exist_ok=True)
            cap_file(folder / "notes.log", FULL_BYTES)
            with (folder / "notes.log").open("a", encoding="utf-8") as f:
                f.write("".join(f"[{stamp}] {n}\n" for n in more))
        if folder is not None:
            _FULL[key] = set(now)            # only now: a write that failed is tried again
    except OSError:
        pass
    return new


def his(todo: list) -> tuple[list, list]:
    """(what only the owner can do, what the AI is still at)."""
    own = [t for t in todo if any(p.search(t) for p in OWN)]
    return [t for t in todo if t not in own], own
