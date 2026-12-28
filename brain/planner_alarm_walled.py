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

Only the alarm asks this. For the gates and the squads it is in reach as before: they stay shut on it."""

from __future__ import annotations

from digest import _d, _l
from util import conf_get as _c, is_int as _int

__all__ = ["walled_ids", "view", "raise_for_squads", "tag"]
KEY = "beast_held"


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


def walled_ids(s: dict, cfg: dict) -> set:
    """The building destroyers outside that the raised bridges keep from everybody."""
    from planner_matchup import fire_breather
    if not _c(cfg, "alarm_walled_on") or not isinstance(s.get("others_on_map"), dict):
        return set()
    inside = set(_l(_d(s.get("entrances")).get("intruders_inside")))
    waited = set(_l(s.get(KEY)))
    out = {t["id"] for t in _l(s["others_on_map"].get("threats")) if isinstance(t, dict) and _int(t.get("id"))
           and (t.get("destroyer") or t.get("great_danger")) and t.get("can_reach_dwarves") is False and t.get("layer") == "upper_levels"
           and t["id"] not in inside and t.get("inside") is not True and t.get("in_fort") is not True
           and not any(t.get(k) for k in ("flier", "hidden", "ambush", "were_curse", "transformed"))
           and (not t.get("great_danger") or t["id"] in waited)
           and not fire_breather(t)}
    return out if out and _bridged(s) else set()


def _on_them(s: dict, ids: set) -> bool:
    return any(isinstance(q, dict) and q.get("ai_orders") and not q.get("guarding") and not q.get("sheltering")
               and set(_l(q.get("kill_ids"))) & ids for q in _l(_d(s.get("military")).get("squads")))


def view(s: dict, cfg: dict) -> dict:
    """The report as the held-off rule may read it: these as any enemy a shut gate stops. s itself with none, or a squad on one."""
    ids = walled_ids(s, cfg)
    if not ids or _on_them(s, ids):
        return s
    o = s["others_on_map"]
    return dict(s, others_on_map=dict(o, threats=[dict(t, destroyer=None, great_danger=False) if isinstance(t, dict) and t.get("id") in ids else t
                                                  for t in _l(o.get("threats"))]))


def raise_for_squads(s: dict, memory, cfg: dict) -> str:
    """The alarm up again before the gates open for squads sent at one of these."""
    g = _d(getattr(memory, "alarm_gov", None))
    if s.get("civ_alert") is not False or s.get("civ_alert_ready") is not True or not (
            g.get("held_down") or g.get("reach_capped")):
        return ""
    ids = walled_ids(s, cfg)
    return "the squads go out at the beast held off outside: the civilians in while the gates are open" if ids and _on_them(s, ids) else ""
