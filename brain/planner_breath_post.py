"""(0.112) No squad waits at a choke for a beast no melee may face.

B, 28 Slate 258: Smoxspu, a flying forgotten beast whose dust kills, could reach the dwarves by a well's rescue stair.
The report said "no melee" and "the squads 122, the crossbows 52 against its 346", and in the same cycle all five
squads were sent to stand in that stair, two steps from the cavern. Its dust took 33 of the fort's 99 there in 1,700
ticks, 28 of them bled to death. A choke is where a cloud does most harm.

So while a great danger of that kind (planner_matchup.melee_bar: dust, gas, a deadly cloud, webs, fire, a body of
flame) can reach the dwarves, planner_shelter.squad_station_spot gives no choke but the barracks, for every caller but
the crossbows' own rules. Crossbows strong enough to shoot it (the bar of planner_military_threats._no_melee_beasts)
keep the choke, but not against a breath that kills: it reaches whoever shoots from the open. At such a beast they shoot from inside the shut gates (planner_firebreath.fire_ranged_ok) or not at all, and one that is in
the fort has no such place. The barracks they wait in is one it is not near (FAR). Switch: `post_off_breath_on`."""

from __future__ import annotations

from digest import _d, _l

__all__ = ["breath_rows", "breath_words", "breath_archers", "needs_slits", "stand_off"]

FAR = 25          # tiles, a level counting 3: a barracks this far from the beast is out of its breath and its sight
SLITS = "its breath reaches whoever shoots from the open, and no fortification stands between"


def needs_slits(t, cfg: dict | None = None) -> bool:
    """The game's own facts say its breath kills: no archer stands in the open before it. (Dust or gas that only numbs or sickens, or of which
    nothing is known: the crossbows' choke of 29 Nov stands. Fire has planner_firebreath.)"""
    if (cfg or {}).get("post_off_breath_on", True) is False:
        return False
    t = _d(t)
    return t.get("breath_fx") == "kill"


def stand_off(rows: list, bars: list, squads: list) -> list:
    """The barracks in the order to wait in: where the squads stand already while it is far off, else as given, the ones
    it is near last and the farthest of them first."""
    spots = [p for p in (_d(t.get("pos")) for t in rows) if all(isinstance(p.get(k), int) for k in ("x", "y", "z"))]
    if not spots:
        return bars

    def off(b):
        return min(max(abs(b["x"] - p["x"]), abs(b["y"] - p["y"])) + 3 * abs(b["z"] - p["z"]) for p in spots)
    here = [_d(q.get("stationed")) for q in squads]
    return sorted(bars, key=lambda b: (min(off(b), FAR) < FAR, -min(off(b), 10 ** 6) if off(b) < FAR else 0,
                                       {k: b[k] for k in ("x", "y", "z")} not in here))


def breath_rows(s: dict, cfg: dict | None) -> list:
    """The great dangers in reach that no melee squad may face."""
    if (cfg or {}).get("post_off_breath_on", True) is False:
        return []
    from planner_core import reachable_threats
    from planner_matchup import melee_bar
    rows = {t.get("id"): t for t in _l(_d(s.get("others_on_map")).get("threats"))
            if isinstance(t, dict) and t.get("great_danger") and melee_bar(t)}
    if not rows:
        return []
    reach = set(reachable_threats(s, _d(_d(s.get("settings")).get("traits")), cfg or {}))
    return [t for i, t in rows.items() if i in reach]


def breath_words(rows: list) -> str:
    from planner_matchup import melee_bar
    return f"{rows[0].get('name') or 'the beast'}: {melee_bar(rows[0])}, so nobody waits for it at a choke"


def breath_archers(s: dict, memory, cfg: dict, rows: list, squads: list) -> set:
    """The crossbow squads' ids when they alone may shoot at it from the choke, judged as _no_melee_beasts judges."""
    from planner_beast_factor import learned_factor
    from planner_core import can_fight
    from planner_matchup import fight_bar_of, judge, ranged_only, shoots
    mine = [q for q in squads if shoots(q) and can_fight(q, cfg)]
    if not mine or any(needs_slits(t, cfg) for t in rows):
        return set()
    ff = _d(getattr(memory, "fight_factor", None))
    j = judge(rows, ranged_only(mine), lambda t: learned_factor(ff, t))
    return {q["id"] for q in mine} if (j.get("ratio") or 0) >= fight_bar_of(s, memory, cfg) else set()
