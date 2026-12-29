"""(0.119 night, lane odds) What a sortie at an army is weighed against, beyond the group it is sent at.

The armies game, 28 Dec 2026 (862 killed, 35 lost):

  * `facing`: a strike at "a group apart" was weighed by that group alone: 2.3x at six, nine seconds later 0.2x; 9.1x at
    one Manera, 46 others on the map. Now with those who stand near it and near the way to it.
  * `still_to_come`: DF names an army's size at once (140); at 67 seen five squads went out, at 128 they came back (0.5x).
    Until they have come (`army_arriving_days` at most) the bar is raised by those still missing.
  * `lone_green`: squad 192, civilians of mean skill 0 to 11, went out alone; 8 of the first 11 dead were its. A squad's
    power weighs its skill already; now a green one goes only beside a seasoned one, where the fort has one.
  * `trim_far_shooters`: two axe lords shot 95 tiles from the gate. A shooter that far from every gate is on no list of a
    squad without crossbows. No limit for the rest (295 of 873 kills fell more than 60 tiles out, 34 of them shooters).

`army_round_on` off: the first two are left out (`facing`, `met_by`, `still_to_come`), a strike is weighed by its group alone and
the army by those seen, as on 28 Dec: for twin games, which alone can say what is better. The last two are plain faults
mended and stay."""

from __future__ import annotations

import re
from dataclasses import replace

from digest import _d, _l
from util import int_or_none as _int

CONFIG = {
    "army_round_on": True,         # near the target, the gate and the way, and those announced (off: the counter-run)
    "fight_near_tiles": 30,        # an enemy this near the group struck at, or the place they set out from, joins that fight
    "fight_way_tiles": 15,         # ...or this near the straight way to it
    "fight_green_skill": 12.0,     # a melee squad of less mean skill goes at an army only beside a seasoned one
    "fight_shooter_far": 60,       # tiles from every gate: a shooter there is left to the crossbows
    "fight_shooter_off": 75,       # ...one already on the squad's list comes off it only here
    "army_arriving_days": 2.0,     # so long the size DF announced counts, not only those seen
}
SHOOTER = re.compile(r"(bowman|\bmarks[\w-]+|archer|blowgunner)$", re.I)


def conf(cfg, k):
    v = cfg.get(k) if isinstance(cfg, dict) else None
    return CONFIG[k] if v is None else v


# --- those near it and on the way ----------------------------------------------------------

def _gates(s: dict) -> list:
    from planner_matchup import _pos
    return [e for e in _l(_d(s.get("entrances")).get("entrances"))
            if isinstance(e, dict) and e.get("kind") != "cavern" and _pos({"pos": e})]


def starts(s: dict, memory, rows: list, squads: list) -> list:
    """Where these squads set out from: a squad mostly outside from where it is, the others from the gate the sortie
    gathers at (planner_muster_gate.gate_of). [] : not known."""
    from planner_matchup import _pos
    from planner_muster_gate import gate_of
    where, out, inside = _d(_d(s.get("muster")).get("where")), [], not squads
    for q in squads:
        w = _d(where.get(str(q.get("id"))))
        n, o = _int(w.get("n")), _int(w.get("out"))
        if n and o is not None and 2 * o > n and _pos({"pos": w}):
            out.append(w)
        else:
            inside = True
    if inside:
        g = gate_of(s, memory, rows) if _gates(s) else None
        if g and _pos({"pos": g}):
            out.append(g)
    return out


def _off_way(p: dict, a: dict, b: dict) -> float:
    """Tiles from p to the straight way a-b, on the map."""
    dx, dy = b["x"] - a["x"], b["y"] - a["y"]
    n = dx * dx + dy * dy
    u = 0.0 if not n else max(0.0, min(1.0, ((p["x"] - a["x"]) * dx + (p["y"] - a["y"]) * dy) / n))
    return max(abs(a["x"] + u * dx - p["x"]), abs(a["y"] + u * dy - p["y"]))


def _flat(a: dict, b: dict) -> int:
    """Tiles on the map: they are all on the surface, and three tiles a level hid 17 pikemen on the slope by the gate."""
    return max(abs(a["x"] - b["x"]), abs(a["y"] - b["y"]))


def facing(s: dict, memory, cfg: dict, group: list, rows: list, squads: list) -> list:
    """The group and those of `rows` a squad sent at it meets too. A row without a place is not counted."""
    from planner_matchup import _pos
    at = [_pos(t) for t in group if _pos(t)]
    if not at or conf(cfg, "army_round_on") is False:
        return group
    ids = {t.get("id") for t in group}
    near, way = conf(cfg, "fight_near_tiles"), conf(cfg, "fight_way_tiles")
    ways = [(a, min(at, key=lambda p: _flat(p, a))) for a in starts(s, memory, rows, squads)]
    at += [a for a, _b in ways]                  # (who stands round the gate they come out of is met first)
    return group + [t for t in rows if t.get("id") not in ids and _pos(t)
                    and (any(_flat(_pos(t), p) <= near for p in at) or any(_off_way(_pos(t), a, b) <= way for a, b in ways))]


def met_by(s: dict, memory, cfg: dict, rows: list, rest: list, squads: list) -> list:
    """An order at one or two: those of the army (`rest`) near them, near the gate or near the way are met too."""
    return facing(s, memory, cfg, rows, rest, squads) if rest else rows        # (each once: one counted twice made two thieves an army)


# --- the army still arriving ---------------------------------------------------------------

def _army_ids(s: dict) -> set:
    return {t["id"] for t in _l(_d(s.get("others_on_map")).get("threats")) if isinstance(t, dict)
            and _int(t.get("id")) is not None and t.get("invader") and not t.get("great_danger")}


def note_announced(memory, e: dict, now: int) -> None:
    """DF's record of a siege: the size it names (not a thief's, nor an ambush's: those hide)."""
    size = _int(e.get("size"))
    if e.get("siege") is True and size and size > 2:
        from planner_holdfast import holdfast
        holdfast(memory)["coming"] = {"size": size, "t": now, "seen": []}


def note_arrived(s: dict, memory, now: int) -> None:
    """Who of them has been seen (a dead one has come too)."""
    from planner_holdfast import holdfast
    rec = holdfast(memory).get("coming")
    if isinstance(rec, dict):
        if not 0 <= now - (_int(rec.get("t")) or 0) < 10 * 1200:
            holdfast(memory).pop("coming", None)
        else:
            rec["seen"] = sorted({i for i in _l(rec.get("seen")) if _int(i) is not None} | _army_ids(s))


def still_to_come(s: dict, memory, cfg: dict, rows: list | None = None) -> int:
    """How many of the army DF announced nobody has seen yet; 0 from nine in ten on, or once the days are over. `rows`: those an
    order is about; with nobody of an army among them (a cave beast, a wolf, a thief) none are to come."""
    if conf(cfg, "army_round_on") is False:
        return 0
    if rows is not None and not any(t.get("invader") and not t.get("thief") and not str(t.get("layer") or "").startswith("Cavern") for t in rows):
        return 0
    from planner_core import TICKS_PER_DAY, abs_tick
    rec = _d(_d(getattr(memory, "holdfast", None)).get("coming")) if memory is not None else {}
    size, t = _int(rec.get("size")), _int(rec.get("t"))
    if not size or t is None or not 0 <= abs_tick(s) - t < conf(cfg, "army_arriving_days") * TICKS_PER_DAY:
        return 0
    left = size - len({i for i in _l(rec.get("seen")) if _int(i) is not None} | _army_ids(s))
    return left if left * 10 > size else 0


def raised(bar: float, why: str, here: int, coming: int) -> tuple[float, str]:
    """The bar against those here, so that it holds against those still to come as well."""
    if not coming or not here:
        return bar, why
    return round(bar * (here + coming) / here, 2), f"{why}; {coming} more of them are still to come: {(here + coming) / here:.1f} times that"


# --- a green squad alone -------------------------------------------------------------------

def green(q: dict, cfg: dict) -> bool:
    from planner_matchup import shoots
    from planner_muster_gate import _skill
    v = _skill(q)
    return v is not None and v < conf(cfg, "fight_green_skill") and not shoots(q)


def lone_green(party: list, on: list, squads, cfg: dict) -> bool:
    """Nobody but green squads would go, and the fort has a seasoned one (a young fort has none: the odds decide)."""
    from planner_core import can_fight
    from planner_matchup import shoots
    went = list(party) + list(on)
    return bool(party) and all(green(q, cfg) for q in went) and any(
        can_fight(q, cfg) and not shoots(q) and not green(q, cfg) for q in squads)


# --- far shooters --------------------------------------------------------------------------

def far_shooters(s: dict, cfg: dict, rows: list, had=()) -> set:
    """The ids of the shooters far from every gate. `had`: those on the squad's list already (two thresholds)."""
    from planner_matchup import _gap, _pos
    gates, out = _gates(s), set()
    for t in rows:
        if not gates or t.get("great_danger") or not t.get("invader") or not _pos(t) or not SHOOTER.search(str(t.get("name") or "").strip()):
            continue
        if min(_gap(_pos(t), g) for g in gates) > conf(cfg, "fight_shooter_off" if t.get("id") in had else "fight_shooter_far"):
            out.add(t.get("id"))
    return out


def trim_far_shooters(s: dict, memory, cfg: dict, proposals: list, notes: list) -> list:
    """The last look at the kill orders. Only far shooters left on a list: nobody without a crossbow goes, until the wait
    is over (planner_matchup.all_out): then all go at them together, or that siege would never end."""
    from planner_holdfast import _inside_ids, _kill_set, _ratio, _squads, _threats
    from planner_lastout import mine as lastout
    from planner_matchup import all_out, go_bar, shoots, strike_bar
    th, squads, inside, out, off = _threats(s), {q["id"]: q for q in _squads(s)}, _inside_ids(s), [], set()
    for p in proposals:
        a = p.action if isinstance(p.action, dict) else {}
        q, kill = squads.get(a.get("squad_id")), a.get("kill")
        if (a.get("type") != "squad_orders" or not isinstance(kill, list) or not q or shoots(q)
                or lastout(memory, frozenset(i for i in kill if _int(i) is not None))):
            out.append(p)
            continue
        far = far_shooters(s, cfg, [th[i] for i in kill if i in th and i not in inside], _kill_set(q))
        left = [i for i in kill if i not in far]
        if not far or not left and all_out(s, memory, cfg, 99.0, kill):
            out.append(p)
            continue
        off |= far
        if left and set(left) != _kill_set(q) & set(th):       # (the same list again is no order)
            out.append(replace(p, action=dict(a, kill=left)))
    out = _standing(s, memory, cfg, proposals, out, off, squads, th, inside)
    if off:
        # the archers judged strong enough beside those just left at home: by themselves now
        bows = [p for p in out if isinstance(p.action, dict) and p.action.get("type") == "squad_orders" and _l(p.action.get("kill"))
                and set(p.action["kill"]) <= off]
        rows = [th[i] for i in sorted({i for p in bows for i in p.action["kill"]})]
        qs = [squads[i] for i in sorted({p.action.get("squad_id") for p in bows} & set(squads))]
        if len(proposals) > len(out) and qs and _ratio(rows, qs, memory) < (
                strike_bar if all(q.get("ai_orders") for q in qs) else go_bar)(rows, cfg)[0]:
            out = [p for p in out if not any(p is x for x in bows)]
    if off:
        notes.append(f"{len(off)} shooter(s) more than {conf(cfg, 'fight_shooter_far')} tiles from every gate: left to the "
                     "crossbows, no axe runs after them")
    from planner_led_on import keep_near
    return keep_near(s, memory, cfg, out, notes)


def _standing(s, memory, cfg, proposals, out, off, squads, th, inside) -> list:
    """The squads already out, whom no order names this cycle: a shooter gone too far comes off their list as well; nobody else
    left on it: they come home (28 Dec, battle 8: two dead 95 tiles out on the order of an hour before)."""
    from planner_army import fall_back
    from planner_core import Proposal
    from planner_holdfast import _asked, _kill_set, _orders, _players
    from planner_lastout import mine as lastout
    from planner_matchup import all_out, shoots
    asked, home = _asked([p for p in proposals if _orders(p)]), []      # (review: not its new soldiers or gear)
    for i, q in squads.items():
        kill = _kill_set(q) & set(th)
        if (i in asked or not kill or not q.get("ai_orders") or _players(q) or shoots(q) or q.get("sheltering") or q.get("guarding")
                or q.get("hunting") is not None or lastout(memory, kill)):
            continue
        far = far_shooters(s, cfg, [th[k] for k in sorted(kill - inside)], kill)
        left = sorted(kill - far)
        if not far or not left and all_out(s, memory, cfg, 99.0, kill):
            continue
        off |= far
        if left:
            out = out + [Proposal("squad_attack", {"type": "squad_orders", "squad_id": i, "kill": left},
                                  f"{q.get('name') or 'the squad'} leaves {len(far)} far shooter(s) and goes on after the others", 0)]
        else:
            home.append(i)
    return out + fall_back(s, cfg, home, "only shooters far from every gate are left on their list: no axe runs after them", out)
