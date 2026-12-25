"""(0.111 muster) Which of the squads free to go do go on a mission: as many as the errand needs.

25 Dec 2026, a copy of fort B: "send squad 203, squad 215, squad 201" (its strongest, and one the AI was
disbanding, one soldier left of it) against a site judged 27.9 times weaker; then four squads, fifteen
soldiers, the strongest again and three recruits of skill 0, to explore a ruin DF calls empty.

  * no recruits (mean skill under missions_party_skill) and no remnant of a squad (under min_squad_to_fight);
  * to explore, or fetch an artifact: one squad, the least strong that is fit; the strongest guard the fort;
  * a raid and its like: the strongest, no more of them than missions_party_enough times what the site asks for;
  * a rescue: all the free, fit ones, as before.
Off: missions_party_on."""

from __future__ import annotations

from digest import _d
from planner_messenger import on
from util import int_or_none as _int

ERRANDS = ("explore", "recover_artifact")


def _party_num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def _power(q: dict) -> float:
    return _party_num(_d(q.get("power")).get("power")) or 0.0


def fit(q: dict, cfg: dict, lost: int = 0) -> bool:
    """`lost`: those on its roll who are gone from the map (_away_squads' `gone`)."""
    skill = _party_num(_d(q.get("power")).get("skill"))
    return ((_int(q.get("members")) or 0) - lost >= max(int(cfg.get("min_squad_to_fight", 3)), int(cfg.get("mission_min_soldiers", 2)))
            and (skill is None or skill >= float(cfg.get("missions_party_skill", 3.0))))


def party(s: dict, cfg: dict, target: dict, squads: list) -> list:
    """Those of `squads` (strongest first) that go for this target; [] when none is fit."""
    if not on("missions_party_on", cfg):
        return squads
    from planner_missions_base import _away_squads
    away = _away_squads(s)
    able = [q for q in squads if fit(q, cfg, _int(_d(away.get(q.get("id"))).get("gone")) or 0)]
    goal = target.get("goal")
    if goal in ERRANDS:
        return able[-1:]
    need = _party_num(target.get("need"))
    if need is None or goal == "rescue":
        return able
    enough = need * float(cfg.get("raid_ratio", 2.0)) * float(cfg.get("missions_party_enough", 3.0))
    out: list = []
    for q in able:
        out.append(q)
        if sum(_power(x) for x in out) >= enough:
            break
    # (the greens were counted when the site was judged: without them it must still be clearly beaten)
    return out if sum(_power(x) for x in out) >= need * float(cfg.get("raid_ratio", 2.0)) else []


def at_home(s: dict, sent: int) -> int:
    """The soldiers really at home once these have left (the rule's own number is the least that must stay)."""
    from planner_missions_base import _away_squads, _soldiers
    rows = _away_squads(s).values()
    gone = sum((_int(_d(r).get("away")) or 0) + (_int(_d(r).get("gone")) or 0) for r in rows)
    return max(0, _soldiers(s) - gone - sent)
