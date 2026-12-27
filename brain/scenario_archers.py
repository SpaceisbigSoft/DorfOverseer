"""(0.118, package 1.7) The bench's scene `archers` (merged into scenario_defs; the game's side: lua/ai-archers.lua).

A crossbow squad that trains at a range gets 800 wooden bolts on its range's list on the first day; for 30 days it is left alone. The
chain is range, order, bolts, quiver, target, skill; with the bolts there, one of three things is seen:
    pass   they shoot them and learn: the range was short of bolts, and `gear_bolts_stock_on` is worth its wood
    fail   "never at the target" or "few shot": bolts are not what is short (men, targets, time); more of them are wasted
    fail   "shot, not learned": practice teaches too little: crossbows as posts only
Any grown fort with such a squad: B's copy (squad 200, ranges 505 and 1138). Some 9 minutes of play."""

from __future__ import annotations

from planner_bow_dose import POINTS_A_BOLT
from scenario_scenes import _judged, _on
from util import is_int

DAY = 1200
SCENARIOS: dict[str, dict] = {
    "archers": {
        "about": "a crossbow squad at its range with 800 wooden bolts more for 30 days: do they shoot them, and does it teach them",
        "stage": ("archers", {"bolts": 800}), "when": {"day": 1}, "days": 30, "ask": {"scenes": True},
        # (30 a man in 30 days: 0.7 of a level a season at skill 4.6, the pace of the night of 24 Dec at 1,000 bolts a season and more)
        "rule": {"kind": "archers", "used_min": 30, "points_share": 0.5, "looks_min": 100, "away_share": 0.25}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _archers(tr, rule, final, s):
    if is_int(s.get("gone_at")):
        return "void", [f"the squad was no more {_on(tr, s['gone_at'])}"]
    if not final:
        return None
    looks, men = s.get("looks") or 0, s.get("men") or 0
    if looks < rule["looks_min"] or not men or s.get("xp") is None or s.get("soft") is None:
        return "void", [f"looked at {looks} time(s) only"]
    # (bolts the fort makes meanwhile hide some of those shot: what is said is the least)
    used, points = max(0, s["soft0"] - s["soft"]) / men, s["xp"] - s["xp0"]
    words = f"{men} archers, {s.get('list0')} bolts on the range's list; {used:.0f} a man used up, {points:.0f} points a man learned " \
            f"({s.get('archer', 0) - s.get('archer0', 0):.0f} as archers), {(s.get('shooting') or 0) / looks:.1f} at the target at a time, {s.get('shoot_most')} at most, " \
            f"{(s.get('drilling') or 0) / looks:.1f} at other training, " \
            f"{(s.get('stocked') or 0) / looks:.1f} with practice bolts in the quiver"
    if s.get("men_now") != men:
        return "void", [f"{men} soldiers then, {s.get('men_now')} now: {words}"]
    if (s.get("away") or 0) > rule["away_share"] * looks:
        return "void", [f"the squad was under orders for {100 * s['away'] // looks}% of the time: {words}"]
    if (s.get("list0") or 0) < rule["used_min"] * men:
        return "void", [f"the bolts never came onto the range's list: {words}"]
    if used < rule["used_min"] and points >= rule["points_share"] * POINTS_A_BOLT * rule["used_min"]:
        # (0.118: they learned as those do who shot enough: the fort made bolts meanwhile)
        return "void", [f"more was shot than the stock tells, how much is not known: {words}"]
    if used < rule["used_min"]:
        why = "never at the target" if not s.get("shoot_most") else "few shot though the bolts lay there"
        return "fail", [f"{why}: {words}"]
    if points < rule["points_share"] * POINTS_A_BOLT * used:
        return "fail", [f"shot, not learned ({points / used:.1f} points a bolt, {POINTS_A_BOLT} reckoned): {words}"]
    return "pass", [f"{points / used:.1f} points a bolt: {words}"]


KINDS = {"archers": _judged(_archers)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None
    d = min(30.0, (t - zero) / DAY)
    used = 20 * d if play != "fail" else 2 * d
    return {"op": "archers", "scene": {
        "squad": 200, "men": 10, "men_now": 9 if play == "void" else 10, "bolts": 800, "list0": 830, "list": int(830 - used), "soft0": 900, "soft": int(900 - used),
        "xp0": 3100.0, "xp": 3100.0 + used * 0.75, "archer0": 900.0, "archer": 900.0 + used * 0.75, "looks": int(d * 12), "shooting": int(d * 24), "shoot_most": 4,
        "drilling": 0, "stocked": int(d * 60), "away": 0, "empty": 0}}
