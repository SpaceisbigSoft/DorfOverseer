"""The citizens' death ledger, read from a fort's journals (23 Dec 2026;
experiment.py's death_class version 3). No game, no tokens.

One class per death, by what a rule could have stopped first, in this order:
  old_age          DF's own cause (0.112)
  were             a were killed them, or they were a changed citizen
  failed_mood      insane (or killed by an insane citizen) after a strange mood
                   the journals followed to its end (MOOD_FAIL_DAY)
  stress_insanity  insane with no such mood
  drowned          DF's own cause
  stranded         shut or cut off outside in their last days, whatever killed
                   them there: thirst, a Cyclops, or nobody known
  thirst_inside    thirst, not known to be shut out
  great_beast      a forgotten beast, titan, dragon ... or its breath
  semi_megabeast   a Cyclops, giant, ettin or minotaur
  own_fight        killed by a citizen of the fort
  other_enemy      any other known killer (goblins, animals, ghosts)
  unknown          no killer and no telling cause: said, never guessed
`killer_class` says who killed, apart from that order: C's four of 5 Dec are
"stranded" killed by a "semi_megabeast". `why` names the evidence.

Checked on the 5 Dec run: 32 citizens (A 0, B 4, C 9, D 2, E 1, F 16) in 14
episodes: were 14, stranded 6, failed mood 5, great beast 3, other enemy 2
(an enraged animal), semi-megabeast 1, drowned 1.
"""

from __future__ import annotations

import re

from util import int_or_none as _int

CLASSES = ("old_age", "were", "failed_mood", "stress_insanity", "drowned", "stranded", "thirst_inside", "great_beast",
           "semi_megabeast", "own_fight", "other_enemy", "unknown")
DAY = 1200
YEAR = 403200
EPISODE_TICKS = 28 * DAY        # deaths less than a game month apart are one episode
MOOD_FAIL_DAY = 35              # DF gives a mood about 41 days; a mood that ended well ends sooner
SHUT_OUT_DAYS = 5               # the last word of them outside at most this long before the death
CHANGED_DAYS = 1                # "changed into a beast" said within this of the death
INSANE = frozenset(("berserk", "raving", "melancholy", "traumatized", "catatonic", "stark raving mad"))
THIRST = frozenset(("THIRST", "DEHYDRATION"))
_WERE = re.compile(r"(?:ghostly\s+)?were[a-z]{2,}\b", re.I)
_SEMI = re.compile(r"(?:cyclops|ettin|minotaur|giant|giantess)(?:\s+child)?$", re.I)
_GREAT = re.compile(r"(?:.*\btitan|forgotten beast|bronze colossus|colossus|(?:.*\b)?dragon|hydra|roc)$", re.I)
_SHUT_RULES = ("gate_stuck", "stranded", "way_in")


def title(name) -> str:
    """What a readable name says after its last comma ('Urist "Werebane", Miner'
    -> 'Miner'); a name with no comma is its own title (an unnamed beast)."""
    return str(name or "").split(",")[-1].strip()


def key(name) -> str:
    """The dwarf's own name, without nickname and profession (both change)."""
    return re.split(r'\s*"|,', str(name or ""))[0].strip()


def tick_of(d) -> int | None:
    """The absolute game tick of an event or a journal row's date."""
    if not isinstance(d, dict):
        return None
    y, t = _int(d.get("year")), _int(d.get("tick"))
    return None if y is None or t is None else y * YEAR + t


class Context:
    """What the journals say around the deaths: moods, changed citizens, who
    was shut outside. Built from every row of a fort's journals."""

    def __init__(self, rows=()):
        self.moods: dict = {}        # unit id -> [(tick, day of the mood)]
        self.changed: list = []      # (tick, text): "... (changed into a beast)"
        self.shut: list = []         # (tick, text) naming citizens who can't get in
        self.scans: list = []        # (tick, {unit ids stranded}, whole list?)
        for d in rows:
            if not isinstance(d, dict):
                continue
            kind, t = d.get("kind"), tick_of(d.get("date"))
            if kind == "mood" and _int(d.get("unit_id")) is not None:
                self.moods.setdefault(d["unit_id"], []).append((t, _int(d.get("day")) or 0))
            if kind != "decision" or t is None:
                continue
            why = str(d.get("reason") or "")
            if "changed into a beast" in why:
                self.changed.append((t, why))
            if d.get("rule") in _SHUT_RULES:
                self.shut.append((t, why))
            r = d.get("result")
            if isinstance(r, dict) and r.get("scanned") and isinstance(r.get("stranded"), list):
                ids = {x.get("id") for x in r["stranded"] if isinstance(x, dict)}
                self.scans.append((t, ids, len(ids) >= (_int(r.get("stranded_total")) or 0)))

    def was_changed(self, name, t) -> bool:
        k = key(name)
        return bool(k) and t is not None and any(
            abs(t - at) <= CHANGED_DAYS * DAY and k in text for at, text in self.changed)

    def mood_failed(self, uid, t) -> bool:
        return any(day >= MOOD_FAIL_DAY and (t is None or at is None or at <= t) for at, day in self.moods.get(uid, ()))

    def shut_out(self, uid, name, t) -> bool:
        """The last word on them before the death: still outside, and lately."""
        if t is None:
            return False
        k, last, inside = key(name), None, None
        for at, text in self.shut:
            if at <= t and k and k in text:
                last = at if last is None else max(last, at)
        for at, ids, whole in self.scans:
            if at > t:
                continue
            if uid is not None and uid in ids:
                last = at if last is None else max(last, at)
            elif whole:
                inside = at if inside is None else max(inside, at)
        if last is None or t - last > SHUT_OUT_DAYS * DAY:
            return False
        return inside is None or inside <= last


def killer_class(ev: dict, beasts=None, at=None) -> str | None:
    """Who killed: were, great_beast, semi_megabeast, citizen, other_enemy, or None."""
    import experiment as X
    name, kind = ev.get("killer"), ev.get("killer_kind")
    ti = title(name)
    if name and (kind == "were" or _WERE.match(ti)):
        return "were"
    kid = ev.get("killer_id")
    if kind == "great beast" or (name and kind != "animal" and _GREAT.match(ti)) or ev.get("great"):
        return "great_beast"
    if kid is not None and any(b.get("unit_id") == kid for b in beasts or ()):
        return "great_beast"
    if name and kind not in ("animal", "citizen") and _SEMI.match(ti):
        return "semi_megabeast"
    if kind == "citizen" or (kind is None and ev.get("kill_kind") == "brawl"):
        return "citizen"
    if name or kid is not None:
        return "other_enemy"
    if str(ev.get("cause") or "").upper() in X.BEAST_CAUSES:
        t = tick_of(ev)
        # a beast that came only after the death killed nobody before it
        about = [b for b in beasts or () if b.get("kind") != "arrival" or not (
            (t is not None and b.get("tick") is not None and b["tick"] > t)
            or (t is None and at is not None and b.get("time") is not None and b["time"] > at))]
        if X._beast_near(ev, at, about):
            return "great_beast"
    return None


def classify(ev: dict, beasts=None, at=None, ctx: Context | None = None) -> dict:
    """{class, killer_class, why} of one citizen's death event."""
    ctx = ctx if ctx is not None else getattr(beasts, "ctx", None)
    k = killer_class(ev, beasts, at)
    t, uid, cause = tick_of(ev), ev.get("unit_id"), str(ev.get("cause") or "").upper()

    def out(c, why):
        return {"class": c, "killer_class": k, "why": why}

    if cause == "OLD_AGE":                 # (0.112) in a fort of 15 years and more; no rule could stop it
        return out("old_age", "died of old age")
    if k == "were":
        return out("were", "killed by a were")
    if _WERE.match(title(ev.get("name"))) and "," in str(ev.get("name")):
        return out("were", "a citizen changed into a were")
    if ctx is not None and ctx.was_changed(ev.get("name"), t):
        return out("were", "a citizen changed into a were")
    if ctx is not None and k == "citizen" and ctx.was_changed(ev.get("killer"), t):
        return out("were", "killed by a citizen changing into a were")
    for mood, who, whose in ((ev.get("mood"), uid, "insane"),
                             (ev.get("killer_mood"), ev.get("killer_id"), "killed by an insane citizen")):
        if str(mood or "").lower() not in INSANE or (whose != "insane" and k != "citizen"):
            continue
        if ctx is None:
            return out("unknown", f"{whose} ({mood}); no journal to tell a failed mood from stress")
        if ctx.mood_failed(who, t):
            return out("failed_mood", f"{whose} ({mood}) after a strange mood of {MOOD_FAIL_DAY}+ days")
        return out("stress_insanity", f"{whose} ({mood}), no failed mood in the journals")
    if cause == "DROWN":
        return out("drowned", "drowned")
    if ctx is not None and ctx.shut_out(uid, ev.get("name"), t):
        return out("stranded", "shut or cut off outside in the last days")
    if cause in THIRST:
        return out("thirst_inside", "thirst, not known to be shut out")
    if k in ("great_beast", "semi_megabeast", "other_enemy"):
        return out(k, f"killed by {ev.get('killer') or 'a beast near'}")
    if k == "citizen":
        return out("own_fight", "killed by a citizen")
    return out("unknown", f"no killer; cause {cause or 'not given'}")


def identity(ev: dict):
    """What makes two death rows one death. The name is part of it: after a
    reload of an older save a new unit can carry a dead one's id."""
    who = key(ev.get("name"))
    uid = ev.get("unit_id")
    return (uid, who) if uid is not None else (None, who, tick_of(ev), ev.get("cause"))


def deaths(rows, start=None, end=None) -> list[dict]:
    """The fort's citizen deaths in the window, each dwarf once: {time, tick,
    event, class, killer_class, why}. `rows`: every row of the journals (what
    lies before the window still tells who was shut out or in a mood)."""
    import experiment as X
    rows = list(rows)
    beasts, ctx = X.beast_sightings(rows), Context(rows)
    out, seen = [], set()
    for d in rows:
        if not isinstance(d, dict) or d.get("kind") != "event" or not X._citizen_death(d.get("event")):
            continue
        ev, t = d["event"], X._time(d.get("time"))
        if t is None or (start is not None and t < start) or (end is not None and t > end):
            continue
        i = identity(ev)
        if i in seen:
            continue
        seen.add(i)
        out.append({"time": t, "tick": tick_of(ev), "event": ev, **classify(ev, beasts, t, ctx)})
    return out


def episodes(ds) -> int | None:
    """Deaths in one fort less than a game month apart, chained, are one
    episode (an outbreak, not its bodies). None when a death has no tick."""
    ticks = [d.get("tick") for d in ds]
    if any(t is None for t in ticks):
        return None
    ticks.sort()
    return sum(1 for i, t in enumerate(ticks) if i == 0 or t - ticks[i - 1] >= EPISODE_TICKS)
