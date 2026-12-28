"""The chronicle: the fort's story as it happened, in short entries.

    chronicle.add(memory, state, "siege", "a siege hardened the fort")
    chronicle.lines(memory, 4)           # newest first, for the panel and the strategist
    chronicle.consolidate(memory, year)  # small entries over two years old become one line a year

It keeps the fort's whole history: eras, sieges, slain beasts, quirks earned
and lost, caverns and magma found, gates walled, levels finished, lessons
learned. The culture history (brain/culture.py) is stored beside it in the
same part of the save. Major entries are kept for ever; minor ones (a level
finished, a gate walled) are summed up a year at a time once they are two
years old, so a long fort's chronicle stays a readable size.

Kept in memory.chronicle: {"entries": [{"y", "d", "k", "t"}], "years": {year: {kind: count}}}.
(0.106) The saga (brain/saga.py) adds the named dead, the slain, artifacts,
curses and madness, and the season's story ("tale").
A script writes these in plain words; the AI-written chronicle
(brain/storyteller.py, off by default) adds a "story" paragraph a season.
"""

from __future__ import annotations

import json
import re

from util import date_tick

MAX_ENTRIES = 300
MINOR = {"built": ("level finished", "levels finished"), "gate": ("gate walled", "gates walled"),
         "learned": ("lesson learned", "lessons learned"), "registry": ("change noticed", "changes noticed"),
         "phase": ("change of phase", "changes of phase")}
MAJOR = {"era", "siege", "beast", "quirk", "found", "founded", "death", "plan", "story", "artifact", "curse", "madness"}
# (0.106 saga) "tale": the season's story from brain/saga_words.py. Longer than an entry, so it is
# given only to who asks for it: never to the panel's lines, the strategist or the AI chronicle
TALE = "tale"
TALE_MAX = 900
MAX_BYTES = 46_000            # with the saga's lines: under memstore's budget beside the culture
DROP_ORDER = (("trouble",) + tuple(MINOR), ("season", "plan"), ("birth", "artifact"))
TROUBLE_GAP = 14 * 1200       # trouble back within two weeks is the same trouble


def _state(memory) -> dict:
    c = memory.chronicle if isinstance(memory.chronicle, dict) else {}
    memory.chronicle = c
    if not isinstance(c.get("entries"), list):
        c["entries"] = []
    if not isinstance(c.get("years"), dict):
        c["years"] = {}
    return c


# (r6 c2) kept local: unlike util's helpers (`or {}`, not a dict check)
def _date(state: dict) -> str:
    d = state.get("date") or {}
    return f"{d.get('day')} {d.get('month')} y{d.get('year')}"


def _saga_on() -> bool:
    try:
        from planner import PLANNER_CONFIG
        return PLANNER_CONFIG.get("saga_on") is True
    except Exception:  # noqa: BLE001  (words only)
        return False


def add(memory, state: dict, kind: str, text: str, when: dict | None = None) -> dict | None:
    """One entry; the same words on the same day are kept once. `when`: the
    event's own date ({"y", "date"}, a saga row) in place of the state's."""
    c = _state(memory)
    saga_on = _saga_on()
    if saga_on and kind == "trouble" and not date_failed(state):
        done, e = _trouble(c, state, " ".join(str(text).split()))
        if done:
            return e
    text = " ".join(str(text).split())[:140]
    if not text:
        return None
    year = (state.get("date") or {}).get("year")
    if date_failed(state):     # (0.105.33, B5) kept, but undated: no year 0 to rewind or sum up
        e = {"y": None, "d": "date unknown", "k": kind, "t": text}
    else:
        e = {"y": year, "d": _date(state), "k": kind, "t": text}
        if when:
            e.update(y=when["y"], d=f"{when['date'].rsplit(' ', 1)[0]} y{when['y']}", n=when["t"])
        elif saga_on and kind == "trouble":
            e.update(s=date_tick(state.get("date")), w=[text])
    for old in c["entries"][-12:]:
        if old.get("d") == e["d"] and old.get("t") == text:
            return None
    c["entries"].append(e)
    if saga_on:
        _fit(c)
    elif len(c["entries"]) > MAX_ENTRIES:
        # over the limit even after consolidating: the oldest minor ones go first
        minor = [i for i, x in enumerate(c["entries"]) if x.get("k") not in MAJOR]
        drop = set(minor[:len(c["entries"]) - MAX_ENTRIES])
        left = [x for i, x in enumerate(c["entries"]) if i not in drop]
        c["entries"] = [x for x in left[:-MAX_ENTRIES] if x.get("k") == "founded"] + left[-MAX_ENTRIES:]
    return e


def _worse(new: str, old: str) -> bool:
    """Two readings of one trouble: deaths, the starving and the parched count up; stores and heads down."""
    a, b = ([float(x) for x in re.findall(r"\d+(?:\.\d+)?", t)] for t in (new, old))
    if not a or not b:
        return False
    if new.startswith("the fort shrank"):
        return a[1:2] < b[1:2]
    if new.startswith(("only", "less than")):
        return a[0] < b[0]
    return sum(a[:2]) > sum(b[:2]) if "starving" in new else a[0] > b[0]


def _trouble(c: dict, state: dict, text: str) -> tuple:
    """(0.106, W10) A trouble is one entry from its start to its end, with its
    worst numbers: every changed number made a new line (78 of E's 163).
    (True, entry) when an entry on the books took it, else (False, None)."""
    now = date_tick(state.get("date"))
    over = text == "out of trouble"
    last = next((e for e in reversed(c["entries"]) if e.get("k") == "trouble" and isinstance(e.get("w"), list)), None)
    if last is None or now < last.get("s", 0):
        return over, None                  # (0.118) the end of a trouble no longer in the book is no trouble of its own
    if "e" in last:
        if over:
            return True, None
        if now - last["e"] > TROUBLE_GAP:
            return False, None
        del last["e"]
    if over:
        last["e"] = now
        days = max(1, (now - last["s"]) // 1200)
        last["t"] = ("; ".join(last["w"])[:110] + f" (at worst; over in {days} day{'s' if days != 1 else ''})")[:140]
        return True, last
    for part in text.split("; "):
        sig = re.sub(r"[\d.]+", "#", part)
        i = next((i for i, w in enumerate(last["w"]) if re.sub(r"[\d.]+", "#", w) == sig), None)
        if i is None:
            last["w"] = (last["w"] + [part])[-5:]
        elif _worse(part, last["w"][i]):
            last["w"][i] = part
    last["t"] = "; ".join(last["w"])[:140]
    return True, last


def _fit(c: dict) -> None:
    """Under the entry and size caps: the operator's lines go before the people's."""
    es = c["entries"]
    size = [len(json.dumps(e, ensure_ascii=False).encode()) + 2 for e in es]
    n, total = len(es), sum(size)
    if n <= MAX_ENTRIES and total <= MAX_BYTES:
        return
    drop: set = set()
    for kinds in DROP_ORDER + (None,):
        for i, e in enumerate(es[:-1]):
            if n - len(drop) <= MAX_ENTRIES and total <= MAX_BYTES:
                break
            # (0.118) the founding never: the oldest line of all was the first to go once only major ones were left (some
            # 15 years on), and with it the fort's age (planner_gates.fort_years; renewal then read a fort of two years)
            if i not in drop and e.get("k") != "founded" and (kinds is None or e.get("k") in kinds):
                drop.add(i)
                total -= size[i]
    c["entries"] = [e for i, e in enumerate(es) if i not in drop]


def add_tale(memory, row: dict) -> None:
    """A season's or a year's story (a saga row): whole sentences, up to
    TALE_MAX. The year's story takes the place of its seasons' (the book keeps them)."""
    c = _state(memory)
    text = str(row.get("text") or "")
    if len(text) > TALE_MAX:
        text = text[:TALE_MAX].rsplit(". ", 1)[0] + "."
    span = row.get("span")
    c["entries"] = [e for e in c["entries"] if not (e.get("k") == TALE and e.get("y") == row["y"]
                                                   and (span == "year" or e.get("d") == f"{row['season']} y{row['y']}"))]
    if text:
        c["entries"].append({"y": row["y"], "d": f"y{row['y']}" if span == "year" else f"{row['season']} y{row['y']}",
                             "k": TALE, "t": text, "n": row.get("t", 0)})
        _fit(c)


def forget_after(memory, t: int) -> None:
    """The saga's entries dated after now: an older save was loaded, they have not happened."""
    c = _state(memory)
    if any(isinstance(e.get("n"), int) and e["n"] > t for e in c["entries"]):
        c["entries"] = [e for e in c["entries"] if not (isinstance(e.get("n"), int) and e["n"] > t)]


def date_failed(state) -> bool:
    """(0.105.33, B5) The report's date section failed: its year 0 is not a date."""
    if not isinstance(state, dict):
        return False
    d = state.get("date")
    return "date" in (state.get("_errors") or {}) or (isinstance(d, dict) and "error" in d)


def rewind(memory, year: int, state: dict | None = None) -> None:
    """An older save was loaded: forget entries from years after it.
    (0.105.33, B5) Not for a year below 1 or a report whose date failed
    (normalize() puts in year 0): that is no save, and would wipe it all."""
    if not isinstance(year, int) or isinstance(year, bool) or year < 1 or date_failed(state):
        return
    c = _state(memory)
    c["entries"] = [e for e in c["entries"] if not isinstance(e.get("y"), int) or e["y"] <= year]
    c["years"] = {k: v for k, v in c["years"].items() if not str(k).isdigit() or int(k) <= year}


def consolidate(memory, year: int) -> int:
    """Minor entries more than two years old become a count for their year."""
    c = _state(memory)
    keep, n = [], 0
    for e in c["entries"]:
        y = e.get("y")
        if e.get("k") in MINOR and isinstance(y, int) and year - y > 2:
            counts = c["years"].setdefault(str(y), {})
            counts[e["k"]] = counts.get(e["k"], 0) + 1
            n += 1
        else:
            keep.append(e)
    c["entries"] = keep
    return n


def lines(memory, limit: int = 4, kinds: set | None = None) -> list[str]:
    c = _state(memory)
    out = []
    for e in reversed(c["entries"]):
        if (kinds and e.get("k") not in kinds) or (e.get("k") == TALE and not (kinds and TALE in kinds)):
            continue
        out.append(f"{e.get('d')}: {e.get('t')}")
        if len(out) >= limit:
            break
    return out


def year_lines(memory, limit: int = 3) -> list[str]:
    """'year 150: 4 levels finished, 2 gates walled' for the summed-up years."""
    c = _state(memory)
    out = []
    for y in sorted(c["years"], key=lambda k: int(k) if str(k).isdigit() else 0, reverse=True)[:limit]:
        parts = []
        for k, n in sorted(c["years"][y].items()):
            one, many = MINOR.get(k, (k, k))
            parts.append(f"{n} {one if n == 1 else many}")
        out.append(f"year {y}: " + ", ".join(parts))
    return out
