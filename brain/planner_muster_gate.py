"""(0.111 muster) What comes before the fight: at the gate, near, in number, nobody alone.

25 Dec 2026, a copy of fort B, five goblins at 3.9x (Work/gauntlet-0.110). The squad was told to gather in
its barracks at x80 y185, 58 tiles from the gate; its kill order came 220 ticks before the gate shut and it
was locked in. Two soldiers of other squads were outside and died one after the other. So, each by its switch:

  * muster_gate_on: the place is just inside the gate the enemy comes to (the bridge's `muster.posts`), the
    wait no longer than the enemy's walk to it. Odds plain (`muster_plain_ratio`) and the enemy there before
    the squad could gather, or near a dwarf: no wait. Never plain at a great danger. The unarmed stay deep inside.
  * muster_two_on: from `muster_two_from` enemies on, `muster_two_squads` go, the nearest that fight first,
    one able squad always left at home.
  * muster_call_on: the soldiers outside alone are called in, or join their squad (lua/ai-muster-call.lua).

An older bridge without `muster.posts` / `where`: as before."""

from __future__ import annotations

from digest import _d, _l
from util import int_or_none as _int

CONFIG = {
    "muster_gate_on": True,
    "muster_plain_ratio": 2.0,        # so many times as strong: the odds are plain
    "muster_step_ticks": 9,           # game ticks a dwarf takes for a tile
    "muster_two_on": True,
    "muster_two_from": 4,             # enemies (not fewer) that get more than one squad
    "muster_two_squads": 2,
    "muster_green_skill": 3.0,        # a squad of less mean skill is never the second one
    "muster_call_on": True,
}
CALL_AGAIN = 600                      # game ticks


def conf(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


def _at(o) -> tuple | None:
    o = _d(o)
    p = tuple(_int(o.get(k)) for k in "xyz")
    return None if None in p else p


def _gap(a: tuple, b: tuple) -> int:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1])) + 3 * abs(a[2] - b[2])


# --- the place and the ways ----------------------------------------------------------------

def gate_of(s: dict, memory, rows: list) -> dict | None:
    from planner_siege_watch import gate_they_come_at
    return gate_they_come_at(s, rows, memory)[0] if rows else None


def gate_spot(s: dict, memory, cfg, rows: list) -> dict | None:
    """{x, y, z} just inside the gate these come to; None: not known, or switched off."""
    if not conf(cfg, "muster_gate_on"):
        return None
    e = gate_of(s, memory, rows)
    p = _at(_d(_d(s.get("muster")).get("posts")).get(str(_d(e).get("id"))))
    return None if p is None else dict(zip("xyz", p))


def foe_ticks(cfg, rows: list, e) -> int | None:
    """Game ticks till the first of them stands at this gate, by the straight line; None: not known."""
    g, best = _at(e), None
    for t in rows:
        p = _at(t.get("pos"))
        if g is None or p is None:
            return None
        sp = t.get("speed")
        sp = min(4.0, max(0.25, sp)) if isinstance(sp, (int, float)) and not isinstance(sp, bool) and sp > 0 else 1.0
        n = int(_gap(p, g) * conf(cfg, "muster_step_ticks") / sp)
        best = n if best is None else min(best, n)
    return best


def squad_ticks(s: dict, cfg, q: dict, e) -> int | None:
    """Game ticks this squad needs to that gate from where most of it is; None: not known."""
    g, p = _at(e), _at(_d(_d(s.get("muster")).get("where")).get(str(q.get("id"))))
    return None if g is None or p is None else _gap(p, g) * conf(cfg, "muster_step_ticks")


def timing(s: dict, memory, cfg, rows: list, squads: list, gap_s: float, hurry: bool) -> tuple[str, float | None]:
    """(why nobody waits, or "", the longest wait in real seconds or None: not bounded by it)."""
    if gate_spot(s, memory, cfg, rows) is None:        # (switched off, or an older bridge)
        return "", None
    e = gate_of(s, memory, rows)
    foe = foe_ticks(cfg, rows, e) if e else None
    if foe is None:
        return "", None
    from planner_muster import held_view
    from planner_war_hold import _ratio
    cyc = _d(_d(getattr(memory, "ext", None)).get("muster")).get("gap_t")
    cyc = cyc if isinstance(cyc, int) and cyc > 0 else 600
    # (the unarmed ones stay behind: the odds of those who go)
    from planner_holdfast import army_facing       # (0.118x) even odds with 160 is 3x the 50 named: "no waiting"
    r = _ratio(s, memory, army_facing(s, memory, cfg, rows), [held_view(q) for q in squads])
    mine = max([squad_ticks(s, cfg, q, e) or 0 for q in squads] or [0])
    if r >= conf(cfg, "muster_plain_ratio") and not any(t.get("great_danger") for t in rows):
        if foe <= mine + cyc:
            return f"{r:.1f}x and they are {foe} ticks from the gate: no waiting", None
        if hurry:
            return f"{r:.1f}x and one of ours is near them: no waiting", None
    return "", max(0.0, foe * gap_s / cyc)


# --- who goes ------------------------------------------------------------------------------

def _skill(q: dict):
    v = _d(q.get("power")).get("skill")
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def wider(s: dict, memory, cfg, rows: list, on: list, party: list, pool: list, bar: float, ratio) -> list | None:
    """The party for an enemy of some number: nearest first, by twos; None: as the odds alone picked it.
    `ratio(squads)`: their odds together with those on these already."""
    want = conf(cfg, "muster_two_squads") - len(on)
    if (not conf(cfg, "muster_two_on") or len(rows) < conf(cfg, "muster_two_from") or want < 1
            or any(t.get("great_danger") or t.get("flier") for t in rows)):
        return None
    from planner_matchup import shoots
    from planner_muster import may_go
    e = gate_of(s, memory, rows)
    able = [q for q in pool if may_go(q, cfg) and not int(q.get("parched") or 0)]
    keen = [q for q in able if not shoots(q) and (_skill(q) is None or _skill(q) >= conf(cfg, "muster_green_skill"))]
    power = {q["id"]: -float(_d(q.get("power")).get("power") or 0) for q in keen}
    # a home for the guard: one that can fight and does not go
    most = max(1, len(able) - 1)

    def leaves_one(qs):
        return len(qs) <= max(most, len(party))
    if e is not None and keen and all(squad_ticks(s, cfg, q, e) is not None for q in keen):
        near = sorted(keen, key=lambda q: (squad_ticks(s, cfg, q, e) // 270, power[q["id"]], q["id"]))
        out = []
        for q in near:
            out.append(q)
            if len(out) >= want and ratio(out) >= max(bar, conf(cfg, "muster_plain_ratio")):
                break
        # (no more squads than the strongest-first pick and the second one: near, not many)
        if ratio(out) >= max(bar, conf(cfg, "muster_plain_ratio")) and len(out) <= max(want, len(party)) and leaves_one(out):
            return out
    have = {q["id"] for q in party}
    out = list(party)
    for q in sorted((q for q in keen if q["id"] not in have), key=lambda q: (power[q["id"]], q["id"])):
        if len(out) >= want or not leaves_one(out + [q]):
            break
        out.append(q)
    return out if len(out) > len(party) else None


# --- who is really outside -----------------------------------------------------------------

def outside_of(s: dict, squads: list) -> tuple[int, int] | None:
    """(soldiers of these squads outside, all of them); None: the bridge doesn't say."""
    w, n, out = _d(_d(s.get("muster")).get("where")), 0, 0
    for q in squads:
        r = _d(w.get(str(q.get("id"))))
        if _int(r.get("n")) is None or _int(r.get("out")) is None:
            return None
        n, out = n + r["n"], out + r["out"]
    return out, n


def on_them_words(s: dict, squads: list) -> str:
    """ "the squads already out clear them", when somebody of theirs is outside."""
    got = outside_of(s, squads)
    if got is None or got[1] == 0:
        return "the squads already out clear them"
    if got[0] == 0:
        return f"the squads sent at them are strong enough, but all {got[1]} soldiers are still inside"
    return f"the squads already out clear them, {got[0]} of {got[1]} soldiers outside"


# --- the call ------------------------------------------------------------------------------

def call_rule(s: dict, memory, cfg, proposals: list, notes: list) -> None:
    """The soldiers outside alone called in, while an enemy stands outside."""
    from planner_core import Proposal, reachable_threats, _traits, great_present
    sec = _d(s.get("muster"))
    call = sec.get("call")
    if not isinstance(call, dict) or "others_on_map" in _d(s.get("_errors")):
        return
    if not conf(cfg, "muster_call_on"):
        if call.get("on") or _int(call.get("standing")):
            proposals.append(Proposal("muster", {"type": "muster_call", "on": False}, "switched off: the soldiers called in go back to theirs", 3))
        return
    if call.get("on"):
        n = _int(call.get("standing")) or 0
        if n:
            notes.append(f"{n} soldier(s) outside alone called in, or to the others outside")
        return
    rows = [t for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)]
    out = {i for i in _l(sec.get("outside")) if _int(i) is not None}
    foes = [t for t in rows if t.get("id") in out and (t.get("invader") or t.get("great_danger"))]
    alone = [r for r in _l(sec.get("out")) if isinstance(r, dict)]
    if not foes or not alone:
        return
    if not (s.get("civ_alert") is True or reachable_threats(s, _traits(s), cfg) or great_present(s)):
        return
    from planner_core import abs_tick
    from planner_muster import _book
    book, now = _book(memory), abs_tick(s)             # (one the bridge ended at once isn't asked each cycle)
    last = book.get("call_t")
    if _int(last) is not None and 0 <= now - last < CALL_AGAIN:
        return
    book["call_t"] = now
    names = ", ".join(sorted({str(t.get("name") or "an enemy") for t in foes}))[:60]
    proposals.append(Proposal("muster", {"type": "muster_call", "on": True},
                              f"{names} outside and {len(alone)} soldier(s) of ours out there: those not with their squad "
                              "come in by the nearest way clear of the enemy, or go to each other", 0))
