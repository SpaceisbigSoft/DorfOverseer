"""(0.119) A beast that breaks doors, outside a fort that only raised bridges shut: the alarm need not stand for it.

The Monastery, 22 Granite to 1 Hematite 253: one ettin, 62 days of alarm, 43.7% idle. It walked the surface over the fort the
whole time (seven places on record, z161 to z170, both gates' bridges up; never inside). As a building destroyer within
`near_threat_tiles` of a dwarf (the dwarves below its feet) it counted as "in reach" whatever the walk map said, so neither the
held-off rule nor the cap could end the alarm, and `unfought` kept it for "inside the fort near the dwarves", which it was not.

  walled   it can't walk to anybody, every way in is shut by the AI, and none of them hangs on a door or hatch alone (a raised
           bridge is the one thing it doesn't break). Not a flier, a fire breather, or one hidden. One of DF's great dangers only
           once planner_beast_gate has said that nobody goes out at it (`tag`): a titan too strong kept everybody in the shelter
           as long as it stood there, and with nobody at a forge or in training the squads it waited for never came
  down     planner_alarm_held.held_over, by its own days (two with everybody in, longer after each time), and with no squad on it
  up       at once when any of that ends: a way opened, a walk to a dwarf, inside; for a new enemy; and before a squad goes out at it

  shut in  (0.119 n5, `alarm_shutin_on`) old fort A, 258 to 260: a hill titan that hurls fire outside for two years and a half, able to
           walk to nobody in any report, and the alarm up 396, 231 and 72 days on end: it breathes fire, one way in is held by a
           hatch alone, and one to five soldiers home from a raid stood outside. Now one that breathes fire, or a way it may break,
           asks for distance instead: the alarm comes down with it `alarm_shutin_far_tiles` from every way in it could harm (any,
           for fire; the doors and hatches, for one that breaks them) all the days of the hold, and is up again the moment it is
           within `alarm_shutin_near_tiles` (the game's own watch: lua/ai-held-watch.lua; the brain's look besides). Those outside
           for `alarm_shutin_out_ticks` and no more of them since: nobody inside hides on for them. The gates stay as they are

Only the alarm asks this. For the gates and the squads it is in reach as before: they stay shut on it."""

from __future__ import annotations

from digest import _d, _l
from util import conf_get as _c, is_int as _int, is_num as _num

__all__ = ["arm_first", "watch_sig", "walled_ids", "view", "raise_for_squads", "raise_for_way", "watch_for", "tag"]
KEY = "beast_held"
WAY_WHY = "tiles from a way in it may break or burn"


def tag(s: dict, memory) -> None:
    """First of note_cycle's: the great beasts nobody goes out at, by the last cycle's word."""
    from planner_beast_gate import held_ids
    s.pop(KEY, None)
    ids = held_ids(memory)
    if ids:
        s[KEY] = sorted(ids)


def _bridged(s: dict) -> bool:
    from planner_holdfast import door_only
    e = _d(s.get("entrances"))
    if e.get("scanned") is not True or "entrances" in _d(s.get("_errors")):
        return False
    ways = [x for x in _l(e.get("entrances")) if isinstance(x, dict) and x.get("kind") != "cavern"]
    return bool(ways) and all(x.get("closed") is True and (_l(x.get("equipment")) or _l(x.get("outer"))) and not door_only(x)
                              and any(_d(b).get("kind") == "bridge" for b in _l(x.get("equipment")) + _l(x.get("outer")))
                              and not _l(x.get("bridges_unworked")) for x in ways)


def _shut_ways(s: dict) -> list:
    """The surface's ways in when the AI's gear shuts every one of them; [] else."""
    e = _d(s.get("entrances"))
    if e.get("scanned") is not True or "entrances" in _d(s.get("_errors")):
        return []
    ways = [x for x in _l(e.get("entrances")) if isinstance(x, dict) and x.get("kind") != "cavern"]
    return ways if all(x.get("closed") is True and (_l(x.get("equipment")) or _l(x.get("outer"))) and not _l(x.get("bridges_unworked"))
                       for x in ways) else []


def _harmed(t: dict, ways: list) -> list:
    """Those of these ways it could come through or burn at: each for a fire breather, those held by a door or hatch alone for any."""
    from planner_holdfast import door_only
    from planner_matchup import fire_breather
    return ways if fire_breather(t) else [e for e in ways if door_only(e)]


def _gap(t: dict, ways: list):
    """Tiles (a level counts 3) from it to the nearest of these; None: not known."""
    p = _d(t.get("pos"))
    if not all(_num(v.get(k)) for v in [p] + ways for k in "xyz"):
        return None
    return min((max(abs(p["x"] - e["x"]), abs(p["y"] - e["y"])) + 3 * abs(p["z"] - e["z"]) for e in ways), default=None)


def _far(s: dict, cfg: dict, t: dict, ways: list) -> bool:
    """(0.119 n5) Far enough from every way it could harm: the wider mark while the alarm is up, the nearer once it is down."""
    from planner_holdfast import door_only
    from planner_matchup import fire_breather
    if not _c(cfg, "alarm_shutin_on"):
        return not fire_breather(t) and not any(door_only(e) for e in ways)
    at = _harmed(t, ways)
    gap = _gap(t, at) if at else None
    return not at or gap is not None and gap > _c(
        cfg, "alarm_shutin_near_tiles" if s.get("civ_alert") is False else "alarm_shutin_far_tiles")


def walled_ids(s: dict, cfg: dict) -> set:
    """The building destroyers outside that the shut ways in keep from everybody."""
    if not _c(cfg, "alarm_walled_on") or not isinstance(s.get("others_on_map"), dict):
        return set()
    inside = set(_l(_d(s.get("entrances")).get("intruders_inside")))
    waited, ways = set(_l(s.get(KEY))), _shut_ways(s)
    if not ways or not _c(cfg, "alarm_shutin_on") and not _bridged(s):
        return set()
    home = _d(_d(s.get("entrances")).get("interior")).get("group")
    out = {t["id"] for t in _l(s["others_on_map"].get("threats")) if isinstance(t, dict) and _int(t.get("id"))
           and (t.get("destroyer") or t.get("great_danger")) and t.get("can_reach_dwarves") is False and t.get("layer") == "upper_levels"
           and t["id"] not in inside and t.get("inside") is not True and t.get("in_fort") is not True
           and not (_int(home) and home > 0 and t.get("walk_group") == home)
           and not any(t.get(k) for k in ("flier", "hidden", "ambush", "were_curse", "transformed"))
           and (not t.get("great_danger") or t["id"] in waited)
           and _far(s, cfg, t, ways)}
    return out


def _on_them(s: dict, ids: set) -> bool:
    return any(isinstance(q, dict) and q.get("ai_orders") and not q.get("guarding") and not q.get("sheltering")
               and set(_l(q.get("kill_ids"))) & ids for q in _l(_d(s.get("military")).get("squads")))


def view(s: dict, cfg: dict) -> dict:
    """The report as the held-off rule may read it: these as any enemy a shut gate stops. s itself with none, or a squad on one."""
    ids = walled_ids(s, cfg)
    if not ids or _on_them(s, ids):
        return s
    o = s["others_on_map"]
    return dict(s, others_on_map=dict(o, threats=[dict(t, destroyer=None, great_danger=False, fire_breather=False, breath=None) if isinstance(t, dict) and t.get("id") in ids else t
                                                  for t in _l(o.get("threats"))]))


def raise_for_squads(s: dict, memory, cfg: dict) -> str:
    """The alarm up again before the gates open for squads sent at one of these."""
    g = _d(getattr(memory, "alarm_gov", None))
    if s.get("civ_alert") is not False or s.get("civ_alert_ready") is not True or not (
            g.get("held_down") or g.get("reach_capped") or g.get("watched")):
        return ""
    ids = walled_ids(s, cfg)
    return "the squads go out at the beast held off outside: the civilians in while the gates are open" if ids and _on_them(s, ids) else ""


def _down_for_them(s: dict, memory, cfg: dict) -> bool:
    g = _d(getattr(memory, "alarm_gov", None))
    return bool(_c(cfg, "alarm_shutin_on") and s.get("civ_alert") is False and (g.get("held_down") or g.get("reach_capped") or g.get("watched")))


def _watched(s: dict) -> list:
    """The door-breakers and great beasts on the surface, those that fly or hide left to the rules for them."""
    if not isinstance(s.get("others_on_map"), dict) or "others_on_map" in _d(s.get("_errors")):
        return []
    return [t for t in _l(s["others_on_map"].get("threats")) if isinstance(t, dict) and _int(t.get("id"))
            and (t.get("destroyer") or t.get("great_danger")) and t.get("layer") == "upper_levels"
            and not any(t.get(k) for k in ("flier", "hidden", "ambush"))]


def raise_for_way(s: dict, memory, cfg: dict) -> str:
    """(0.119 n5) The alarm up again: one of them is near a way in it may break (it need not be near a dwarf, nor able to walk to one)."""
    if not _down_for_them(s, memory, cfg) or s.get("civ_alert_ready") is not True:
        return ""
    ways, e = _shut_ways(s), _d(s.get("entrances"))
    home, inside = _d(e.get("interior")).get("group"), _l(e.get("intruders_inside"))
    for t in _watched(s):
        name = str(t.get("name") or "a beast")[:60]
        if t["id"] in inside or t.get("in_fort") is True or _int(home) and home > 0 and t.get("walk_group") == home:
            return f"1 threat(s) can reach the dwarves ({name}, on the fort's own ground, no more {WAY_WHY})"
        gap = _gap(t, _harmed(t, ways))
        if gap is not None and gap <= _c(cfg, "alarm_shutin_near_tiles"):
            return f"1 threat(s) can reach the dwarves ({name}, {gap} {WAY_WHY})"
    return ""


def watch_for(s: dict, memory, cfg: dict, going_down: bool = False) -> dict:
    """{ids, held: {ways, near, home}} for the game's own watch while the alarm is down with such a beast outside; {} else.
    Each way with those it must fear: [x, y, z, id, ...]. going_down: the alarm is lowered in this very cycle, the watch goes before it."""
    if not (going_down and _c(cfg, "alarm_shutin_on")) and not _down_for_them(s, memory, cfg):
        return {}
    ways, rows = _shut_ways(s), _watched(s)
    at = [e for e in ways if any(e in _harmed(t, ways) for t in rows)]
    home = _d(_d(s.get("entrances")).get("interior"))
    if not at or not all(_int(e.get(k)) for e in at + [home] for k in "xyz"):
        return {}
    held = {"ways": [[e[k] for k in "xyz"] + sorted(t["id"] for t in rows if e in _harmed(t, ways)) for e in at], "near": _c(cfg, "alarm_shutin_near_tiles"),
            "home": [home[k] for k in "xyz"]}
    return {"ids": sorted(t["id"] for t in rows if _harmed(t, ways)), "held": held}


def watch_sig(w: dict) -> str:
    """The same words as lua/ai-held-watch.lua sig()."""
    h = w["held"]
    return ";".join([str(int(h["near"]))] + [",".join(str(int(n)) for n in x) for x in [h["home"]] + h["ways"]])


def arm_first(s: dict, memory, cfg: dict, foes=()) -> tuple:
    """(may the alarm come down now?, the watch to ask for first). With one outside that could harm a way in, only once the game's own
    watch says that it stands and that it runs: between the word and the next report nobody else would look. foes: the alarm's own,
    kept on the list, or its watch over them would be asked for again in this one's place."""
    ids, ways = walled_ids(s, cfg), _shut_ways(s)
    if not _c(cfg, "alarm_shutin_on") or not any(t["id"] in ids and _harmed(t, ways) for t in _watched(s)):
        return True, {}
    a, f, w = _d(s.get("arrivals")), _d(s.get("alarm_foes")), watch_for(s, memory, cfg, True)
    if not w or a.get("on") is not True or a.get("watch") is not True or a.get("off") or "alarm_foes" in _d(s.get("_errors")):
        return False, {}
    have = _d(f.get("watch"))
    if len(w["ids"]) > 40:                           # (more than the game's watch takes; of the alarm's foes as many as still fit)
        return False, {}
    w["ids"] = sorted(w["ids"] + sorted({i for i in foes if _int(i)} - set(w["ids"]))[:40 - len(w["ids"])])
    if f.get("held") == watch_sig(w) and all(str(i) in have for i in w["ids"]):
        return True, {}
    return False, w
