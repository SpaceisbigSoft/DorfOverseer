"""planner_beast_factor: what the fort learned of a great beast, by its kind
and its traits (0.105.140 G6; split from planner_military_threats, whose
top-level names are pinned by tests/test_r7_d5).

One learned factor for every forgotten beast (memory.fight_factor
["ForgottenBeast"], ~0.42-0.53 on 29 Nov) let the weak ones lower the next:
B's Crawledace (a latching venom, webs, chitin) was judged by what beasts
without venom taught, and 8 Axe Lords died. Now a beast with traits
(fight_traits: its venom's class, webs, its breath's class, flight, armour
2+, its strength band) takes the worst of its kind's and traits' factors: each trait's factor
("<kind>|<trait>") learns only from fights with a beast that has it and
counts how many it has seen ("<kind>|<trait>#n"; shrunk toward 1: n / (n +
TRAIT_SHRINK) of its lesson). The kind's own factor learns, as before, from
fights with a beast of none; for a beast with traits it counts only when it
says "stronger" (all the kind's beasts taught it). A beast killed by one of
the fort's own (no squad fight on) taught "weaker" too (note_lone_kills) until 0.106: off now.
"""

from __future__ import annotations

from digest import _d, _l

__all__ = ["TRAIT_SHRINK", "STR_BANDS", "fight_traits", "learned_factor", "learn_fight", "note_lone_kills"]

TRAIT_SHRINK = 2.0          # a trait seen n times keeps n / (n + 2) of what it learned
STR_BANDS = ((1400, "str:high"), (900, "str:mid"), (0, "str:low"))


def fight_traits(t: dict) -> list:
    """(0.105.140 G6) The traits a great beast's learned factor is keyed on,
    from its facts (none for a row without them)."""
    t = _d(t)
    if not t.get("facts"):
        return []
    out = []
    att = _d(t.get("attacks"))
    v = att.get("venom")
    if v in ("kill", "disable", "mild"):
        out.append(f"venom:{v}")
    elif att.get("deadly"):
        out.append("venom:kill")
    br = {str(b) for b in _l(t.get("breath"))}
    if t.get("webs") or "web" in br:
        out.append("webs")
    if br & {"fire", "dragonfire"}:
        out.append("breath:fire")
    elif br & {"poison_gas", "dust"}:
        out.append(f"breath:{t.get('breath_fx') or 'cloud'}")
    if t.get("flier"):
        out.append("flier")
    a = t.get("armor")
    if isinstance(a, (int, float)) and not isinstance(a, bool) and a >= 2:
        out.append("armor")
    st = t.get("strength")
    if isinstance(st, (int, float)) and not isinstance(st, bool) and st > 0:
        out.append(next(k for lo, k in STR_BANDS if st >= lo))
    return out


def _shrunk(raw: float, n: float) -> float:
    n = max(0.0, float(n))      # (r140 verifier) a negative count read from memory: no lesson, not a division by zero
    return 1.0 + (float(raw) - 1.0) * n / (n + TRAIT_SHRINK)


def fight_key(t: dict) -> str:
    from planner_military_threats import fight_key as _fk
    return _fk(t)


def learned_factor(ff, t: dict) -> float:
    """(0.105.140 G6) What the fort learned of a threat like this one: the
    kind's factor and its traits' (fight_traits), each shrunk toward 1 by how
    few fights taught it. A row without traits: the kind's factor, as before.
    `ff`: memory.fight_factor (or the memory itself).

    (r140 verifier) The factors are not multiplied (one bad fight with a
    4-trait beast made x1.5^4, fifty made x50): the worst lesson of the kind's
    and its traits' counts (max), capped at 4 as a kind's learning always was
    (a called-off fight's kind lesson keeps its own higher value, up to
    FIGHT_FACTOR_MAX) and floored at 0.5 as a lesson always was."""
    if not isinstance(ff, dict):
        ff = _d(getattr(ff, "fight_factor", None))
    t = _d(t)
    from planner_fight_record import KEY, race_of          # (0.110 5.7) an ordinary invader: by its race
    race = race_of(t)
    got = ff.get(KEY + race) if race else None
    if isinstance(got, (int, float)) and not isinstance(got, bool) and got > 0:
        return float(got)
    kind = fight_key(t)
    traits = fight_traits(t)

    def num(k):
        v = ff.get(k)
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v else None
    from planner_military_threats import FIGHT_FACTOR_MAX
    kv = num(kind)
    if not traits:
        return round(min(FIGHT_FACTOR_MAX, kv), 3) if kv and kv > 0 else 1.0
    kn = num(kind + "#n")
    got = []
    if kv is not None and kv > 0:
        got.append(max(1.0, kv) if kn is None else _shrunk(kv, kn))   # an old lesson (all kinds together): only "stronger" carries over
    for tr in traits:
        rv, rn = num(f"{kind}|{tr}"), num(f"{kind}|{tr}#n")
        if rv and rv > 0 and rn and rn > 0:
            got.append(_shrunk(rv, rn))
    if not got:
        return 1.0
    cap = max(4.0, min(FIGHT_FACTOR_MAX, kv)) if kv and kv > 0 else 4.0
    return round(min(cap, max(0.5, max(got))), 3)


def _ffnum(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _learn(ff: dict, key: str, bad: bool) -> None:
    """One lesson for one key (a kind or a trait) with its count."""
    old = _ffnum(ff.get(key)) or 1.0
    ff[key] = round(min(max(4.0, old), max(0.5, old * (1.5 if bad else 0.9))), 2)
    ff[key + "#n"] = (_ffnum(ff.get(key + "#n")) or 0.0) + 1


def _learn_kind(ff: dict, key: str, bad: bool) -> None:
    """A kind's lesson as before 0.105.140 (no count kept)."""
    old = _ffnum(ff.get(key)) or 1.0
    ff[key] = round(min(max(4.0, old), max(0.5, old * (1.5 if bad else 0.9))), 2)


def _learn_traits(ff: dict, kind: str, traits, bad: bool) -> None:
    """A fight with a beast of these traits (none: the kind's own factor, as before)."""
    if traits:
        for tr in traits:
            _learn(ff, f"{kind}|{tr}", bad)
    else:
        _learn_kind(ff, kind, bad)


def learn_fight(ff: dict, f: dict, bad: bool) -> None:
    """A squad fight over (planner_military_threats._fight_outcome): each
    beast's traits learn from it (its kind with none); a record from before
    0.105.140 (no beasts in it): its keys, as before."""
    beasts = [b for b in _l(f.get("beasts")) if isinstance(b, list) and len(b) == 2 and isinstance(b[0], str)]
    if not beasts:
        for k in _l(f.get("keys")):
            if isinstance(k, str):
                _learn_kind(ff, k, bad)
        return
    done = set()
    for kind, traits in beasts:
        for tr in ([str(x) for x in _l(traits)] or [None]):
            if (kind, tr) not in done:
                done.add((kind, tr))
                _learn_traits(ff, kind, [tr] if tr else [], bad)


def note_lone_kills(s: dict, memory, events) -> list:
    """(0.105.140 G6) A great beast killed by one of the fort's own (a death
    event's killer_kind citizen: a civilian or a soldier in a brawl, no squad
    fight on) is a lesson too: its kind or its traits "weaker" (x0.9), as a
    squad fight won. F's Deathlobster fell to one militia captain, E's
    Fishveiled to the queen consort. Returns what was learned, in words."""
    if memory is None:
        return []
    # (0.106 muster) no longer: one dwarf's finishing blow says nothing of the
    # fight before it (a beast that killed twenty and bled out fell to a noble
    # and was "weaker" for the next squads). The squads' own fights teach.
    from planner_core import PLANNER_CONFIG
    if not PLANNER_CONFIG.get("muster_lone_kill_teaches", False):
        return []
    out = []
    ff = memory.fight_factor if isinstance(getattr(memory, "fight_factor", None), dict) else {}
    f = getattr(memory, "fight", None)
    fighting = isinstance(f, dict) and bool(f)
    for e in events or []:
        if not (isinstance(e, dict) and e.get("kind") == "death" and e.get("great")
                and e.get("killer_kind") == "citizen" and not e.get("again")):
            continue
        if fighting:
            continue            # a squad fight is on: its outcome teaches (_fight_outcome)
        kind = fight_key(e)
        traits = fight_traits(e)
        _learn_traits(ff, kind, traits, False)
        out.append(f"{e.get('name') or 'a great beast'} was killed by {e.get('killer') or 'one dwarf'}: "
                   f"{', '.join(traits) or kind} taken as weaker")
    if out:
        memory.fight_factor = ff
    return out


