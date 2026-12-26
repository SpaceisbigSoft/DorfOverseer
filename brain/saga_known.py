"""What the saga gets wrong when it takes a row by its words alone (0.118, 4.5). Pure.

    as_beast      a were-creature killed in its other shape: fort A's Astan came as a weregiraffe on 18 Malachite 257
                  and was "the human child" its killer had killed on the 19th; fort C's was "the baroness consort"
    without_rank  the game's own word of its coming has rank and land about the name
    known_line    a dwarf known for the office he bears was told twice ("Udil the chief medical dwarf: became chief
                  medical dwarf"); one whose office went to another still stood as its holder
    spread        five homecomings of the messenger among the ten best moments: a small kind has PLACES of them
    plain_moment  the numbers a quirk was earned by belong to the Culture tab, not to a story
"""

from __future__ import annotations

import re

from util import DAY_TICKS

NEAR = 8 * DAY_TICKS             # a were-creature is a beast for some days about the full moon
RANK = re.compile(r"^(?:(?:king|queen|baron|baroness|count|countess|duke|duchess|lord|lady|general|captain|mayor)(?: consort)?) ", re.I)
LAND = re.compile(r" of (?:the )?[A-Z]\w*(?: [A-Z]\w*)*$")
PLACES = {"contact": 1, "quirk": 2, "era": 2, "level": 2, "office": 3, "legend": 3}


def without_rank(name: str) -> str:
    """'Baroness consort Rimtar Nangêskeskal of Speechgilds' -> 'Rimtar Nangêskeskal'."""
    bare = RANK.sub("", name)
    return LAND.sub("", bare) if bare != name and len(bare.split()) > 1 else name


def as_beast(rows: list, dead: dict, t: int) -> str:
    """The were-creature this dead stranger was seen as within NEAR, or "". Its name in the row is put right."""
    from saga import call_of, parse, person, were
    n = parse(str(dead.get("name")) + ", x")
    native = " ".join(n["native"].lower().split())
    if " " not in native:                               # one word is no name to tell two by
        return ""
    for r in reversed(rows):
        if r["kind"] != "curse" or abs(t - r["t"]) > NEAR:
            continue
        b = person(r, "beast")
        if f" {native} " in f" {str(b.get('name')).lower()} ":
            into = were(b.get("role") or "")
            if into:
                dead["role"], dead["call"] = into, call_of(n["native"], n["eng"], into, False)
            return into
    return ""


def known_line(h: dict, rows: list) -> str:
    """A line of 'Names to know'."""
    from saga import _name_key, _int, person
    office, words = str(h.get("role") or ""), list(h["deeds"])
    held = [r for r in rows if r["kind"] == "office" and r.get("office") == office]
    if not held:
        return h["line"]
    p = person(held[-1], "dwarf")
    mine = p.get("unit") == h["unit"] if _int(p.get("unit")) and _int(h.get("unit")) else _name_key(str(p.get("name"))) == _name_key(str(h.get("name")))
    head, gone = h["line"].split(": ", 1)[0], "" if h["alive"] else " (dead)"
    for i, w in enumerate(words):
        m = re.fullmatch(rf"became {re.escape(office)} \((\d+)\)", w)
        if m and mine and h["alive"]:
            words[i] = f"in that office since {m[1]}"
        elif m and not mine:
            words[i], head = f"{office} for a time ({m[1]})", f"{h['call']}{gone}"
    return f"{head}: {'; '.join(words)}"


def spread(best: list, n: int) -> list:
    out, had = [], {}
    for r in best:
        k = r["kind"]
        had[k] = had.get(k, 0) + 1
        if had[k] <= PLACES.get(k, n):
            out.append(r)
    return out[:n]


def plain_moment(r: dict) -> str:
    from saga_words import moment
    return moment({**r, "what": r["what"].split(" (")[0]}) if r["kind"] == "quirk" else moment(r)
