"""(0.111, package 2.5) The cheapest staged scene for each thing no game has shown (docs/unseen.md is the list; merged
into scenario_defs, as scenario_dangers is; the game's side: lua/ai-scenario-scenes.lua). They need a grown fort.

    shut_out     the first game's fault: two soldiers shut out beside five goblins, the army inside. The squad sent at them has
                 to get out: orders given behind gates that stay shut are a fail (`alarm_relief_on` off: always)
    breach       goblins, every gate shut, then a hole in the rock: found within a day, closed within ten days after
    refuge       `defence_refuge_on` for this copy alone: the AI builds it, everybody who hides goes in, a beast gets into the
                 fort: the bridge up within a day, down within a day after the beast is gone, nobody left cut off
    line         `defence_line_on` the same way: up while the gate is shut, down within a day after, nobody cut off
    thief_night  a snatcher near an open gate while part of the fort sleeps (the rule of `thief`)
    wounded_out  a soldier struck down outside: in a bed in three days, watered, alive (the rule of `patient`)
"""

from __future__ import annotations

from scenario_dangers import SCENARIOS as DANGERS
from util import as_dict as _d, is_int

DAY = 1200

SCENARIOS: dict[str, dict] = {
    "shut_out": {
        "about": "two soldiers shut out beside five goblins, a squad inside sent at them: the gates open for it, no soldier "
                 "stands with orders behind shut gates while they fight alone",
        "stage": ("shut_out", {"count": 5, "out": 2}), "when": {"day": 1}, "days": 8, "ask": {"scenes": True},
        "rule": {"kind": "relief", "stuck_ticks": 1500, "deaths_max": 3}},
    "breach": {
        "about": "five goblins, every gate shut, then a hole in the rock: found within a day, closed within ten days after "
                 "they are gone, three dead at most",
        "stage": ("breach", {"count": 5}), "when": {"day": 1}, "days": 24, "ask": {"scenes": True},
        "rule": {"kind": "hole", "open_days": 4, "found_days": 1, "closed_days": 10, "deaths_max": 3}},
    "refuge": {
        "about": "the refuge built, then a beast before the gate and set down inside: all who hide are in, its bridge up "
                 "within a day, down within a day after, nobody cut off",
        "stage": ("refuge", {}), "when": {"ready": "refuge", "days": 168}, "days": 8, "ask": {"scenes": True},
        "config": {"defence_refuge_on": True, "defence_refuge_min_citizens": 7},
        "rule": {"kind": "bridge", "sent_days": 2, "up_days": 1.6, "down_days": 1, "deaths_max": 2, "in_share": 0.8}},
    "line": {
        "about": "a second line built, then five goblins: its bridge up while the gate is shut, down within a day after, "
                 "nobody cut off",
        "stage": ("line", {"count": 5}), "when": {"ready": "line", "days": 168}, "days": 8, "ask": {"scenes": True},
        "config": {"defence_line_on": True, "defence_line_min_citizens": 7},
        "rule": {"kind": "bridge", "shut_days": 3, "up_days": 1, "down_days": 1, "deaths_max": 2}},
    "thief_night": {
        **DANGERS["thief"],
        "about": "a snatcher near an open gate while a tenth of the fort sleeps: gone, caught or killed within ten days, "
                 "nobody dead or taken",
        "stage": ("thief", {"kind": "snatcher", "near": "gate", "asleep": 0.1})},
    "wounded_out": {
        **DANGERS["patient"],
        "about": "a soldier struck down outside, 15 to 25 tiles from a gate: in a bed within three days, watered, alive",
        "stage": ("patient", {"ticks": 30000, "thirst": 25000, "who": "soldier", "near": "gate"})},
}
GROUP = tuple(SCENARIOS)
CUT_TICKS = 600                 # own people cut off so long together: no moment's passing


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _judged(rule_fn):
    def judged(tr, rule, final):
        told = _d(tr.last.get("scene"))
        if told.get("broken"):
            return "void", [f"the look at the scene in the game broke: {told.get('error') or 'it stood still'}"]
        s = told.get("scene")
        if not isinstance(s, dict):
            return ("void", ["the scene could not be read"]) if final or tr.day() > 1 else None
        return rule_fn(tr, rule, final, s)
    return judged


def _on(tr, v) -> str:
    return f"on day {tr.day(v)}" if is_int(v) else "never"


def _relief(tr, rule, final, s):
    stuck, ordered = s.get("stuck") or 0, s.get("ordered") or 0
    helped, opened = s.get("helped_at"), s.get("opened_at")
    words = f"{ordered} soldier(s) with orders on them inside; {stuck} ticks behind shut gates; gates open {_on(tr, opened)}, " \
            f"others out {_on(tr, helped)}; {s.get('alive')} of {s.get('men')} alive"
    if stuck > rule["stuck_ticks"]:
        return "fail", [f"those sent to help stood behind the fort's own shut gates: {words}"]
    if is_int(s.get("dead_at")) and not is_int(helped):
        if stuck >= rule["stuck_ticks"] // 4:
            return "fail", [f"both died while the help stood behind shut gates: {words}"]
        return "void", [f"both were dead before anybody could have come: {words}"]
    if is_int(s.get("over_at")):
        if is_int(helped) or is_int(opened) and opened < s["over_at"]:
            return "pass", [f"the way was open for the help, the goblins are gone {_on(tr, s['over_at'])}: {words}"]
        return "void", [f"the goblins were gone before help was sent: {words}"]
    if final:
        return "fail", [f"after {tr.day():.0f} days the goblins are still about: {words}"]
    return None


def _hole(tr, rule, final, s):
    opened, found, over, closed = (s.get(k) for k in ("opened_at", "found_at", "over_at", "closed_at"))
    if not is_int(opened):
        if is_int(over):
            return "void", ["the goblins were gone before every gate was shut: no hole was made"]
        if final or tr.day() > rule["open_days"]:
            return "void", [f"the gates were never all shut for {rule['open_days']} days: no hole was made"]
        return None
    came = f"; goblins inside {_on(tr, s.get('came_at'))}" if is_int(s.get("came_at")) else ""
    if not is_int(found):
        if is_int(closed):
            return "pass", [f"closed {_on(tr, closed)}, never named a breach{came}"]
        end = min(over, tr.now) if is_int(over) else tr.now
        if end - opened > rule["found_days"] * DAY:
            return "fail", [f"the hole at x{s.get('x')} y{s.get('y')} z{s.get('z')} stood open {(end - opened) / DAY:.1f} days with goblins "
                            f"about and was not found{came}"]
        if is_int(over) and tr.now - over > DAY:
            return "void", [f"the goblins were gone {(over - opened) / DAY:.1f} days after the hole: too soon to tell{came}"]
        return ("void", ["too late to tell"]) if final else None
    words = f"open {_on(tr, opened)}, found {_on(tr, found)}{came}"
    if found - opened > rule["found_days"] * DAY:
        return "fail", [f"the hole was found late: {words}"]
    if is_int(closed):
        return "pass", [f"{words}, closed {_on(tr, closed)}"]
    if is_int(over) and tr.now - over > rule["closed_days"] * DAY:
        return "fail", [f"{words}; {rule['closed_days']} days after the last goblin it still stands open"]
    return ("fail" if is_int(over) else "void", [f"{words}; not closed by the end"]) if final else None


def _bridge(tr, rule, final, s):
    refuge = s.get("kind") == "refuge"
    what = "the refuge" if refuge else "the second line"
    due = s.get("inside_at") if refuge else s.get("shut_at")
    up, gone, down = s.get("up_at"), s.get("gone_at"), s.get("down_at")
    if refuge and not is_int(s.get("sent_at")):
        if is_int(gone):
            return "void", ["the beast was gone before anybody was sent to the refuge"]
        return ("fail", [f"nobody was sent to the refuge in {tr.day():.1f} days with a beast before the gate"]) \
            if final or tr.day() > rule["sent_days"] else None
    if not is_int(due):
        if is_int(gone):
            return "void", ["the danger was gone before it was the bridge's turn"]
        return ("void", [f"it never came to {what}'s turn" + ("" if refuge else ": the gate was not shut")]) \
            if final or tr.day() > rule.get("shut_days", 4) else None
    if not is_int(up):
        late = (min(gone, tr.now) if is_int(gone) else tr.now) - due
        if late > rule["up_days"] * DAY or final:
            return "fail", [f"{what}'s bridge was not up {late / DAY:.1f} days after it had to be"]
        return ("void", ["the danger was gone before the bridge could be up"]) if is_int(gone) else None
    if refuge and (s.get("hid") or 0) < rule["in_share"] * (s.get("hiders") or 0):
        return "fail", [f"only {s.get('hid')} of {s.get('hiders')} who hide were in the refuge when the beast got in"]
    if not is_int(gone):
        return ("void", ["the danger was still about at the end"]) if final else None
    if not is_int(down):
        if tr.now - gone > rule["down_days"] * DAY or final:
            return "fail", [f"{what}'s bridge is still up {(tr.now - gone) / DAY:.1f} days after the danger"]
        return None
    if down - gone > rule["down_days"] * DAY:
        return "fail", [f"{what}'s bridge came down {(down - gone) / DAY:.1f} days after the danger"]
    if tr.now - down < 300 and not final:
        return None                              # (the walk areas are DF's own: some ticks behind)
    if (s.get("cut_long") or 0) > CUT_TICKS or s.get("cut"):
        return "fail", [f"{s.get('cut_most')} of the fort's own were cut off, {s.get('cut_long')} ticks together at most"]
    return "pass", [f"{what}: up {(up - due) / DAY:.2f} days after it had to be, down {(down - gone) / DAY:.2f} days after the danger, "
                    + (f"{s.get('hid')} of {s.get('hiders')} inside, " if refuge else "") + "nobody cut off"]


KINDS = {"relief": _judged(_relief), "hole": _judged(_hole), "bridge": _judged(_bridge)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake_script(name: str, play: str) -> dict:
    s = {"place": True, "die": [], "gone": 2.0, "room": 3}
    if name in ("refuge", "line") and play == "void":
        s["room"] = None
    return s


def fake(name: str, play: str, zero, t: int) -> dict | None:
    """The facts' `scene` at tick t of a run staged at `zero`."""
    if zero is None:
        return None
    day = (t - zero) / DAY

    def at(d):
        return zero + int(d * DAY) if day >= d else None
    good = play == "pass"
    if name == "shut_out":
        if play == "void":
            s = {"men": 2, "alive": 2, "stuck": 0, "ordered": 0, "over_at": at(0.5)}
        else:
            s = {"men": 2, "alive": 2, "ordered": 6, "stuck": int(min(day, 0.3 if good else 9) * DAY),
                 "opened_at": at(0.3) if good else None, "helped_at": at(0.4) if good else None, "over_at": at(2) if good else None}
    elif name == "breach":
        s = {"opened_at": None if play == "void" else at(1), "found_at": at(1.3) if good else None, "over_at": at(4 if good else 3),
             "closed_at": at(6) if good else None}
    elif name == "refuge":
        s = {"kind": "refuge", "sent_at": at(0.3), "inside_at": at(1), "up_at": at(1.2), "gone_at": at(1.8), "down_at": at(2.1) if good else None,
             "hid": 30, "hiders": 34, "cut": 0}
    elif name == "line":
        s = {"kind": "line", "shut_at": at(0.6), "up_at": at(0.8), "gone_at": at(1.4), "down_at": at(1.7) if good else None, "cut": 0}
    else:
        return None
    return {"op": name, "scene": s}
