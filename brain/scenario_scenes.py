"""(0.111, package 2.5) The cheapest staged scene for each thing no game has shown (docs/unseen.md is the list; merged
into scenario_defs, as scenario_dangers is; the game's side: lua/ai-scenario-scenes.lua). They need a grown fort.

    shut_out     the first game's fault: two soldiers shut out beside five goblins, the army inside. The squad sent at them has
                 to get out: orders given behind gates that stay shut are a fail (`alarm_relief_on` off: always)
    breach       goblins, every gate shut (by the scene if need be), then a hole in the rock: found within a day, closed within two
                 days after
    refuge       `defence_refuge_on` for this copy alone: the AI builds it, everybody who hides goes in, a beast gets into the
                 fort and stays out of the soldiers' reach: the bridge up within a day, for four days they live on its piles,
                 down within a day after the beast is gone, nobody left cut off
    line         `defence_line_on` the same way: up while the gate is shut, down within a day after, nobody cut off
    reserve      `water_reserve_on` for this copy alone: the lake cistern built and filled in 120 days, sealed, nobody drowned
                 ((0.117) what the AI marks for it is dug by the bench: fort B's miners left such a dig 99 days)
    reserve_beasts     the same, with a forgotten beast near the lake as it fills, and again as the masons wall it up
    reserve_destroyer  the reserve stands; a breaker of buildings in its lake for 30 days: the well still draws
    reserve_low        the reserve stands; its room let down to 2/7: refilled and sealed again
    thief_night  a snatcher near an open gate while part of the fort sleeps, made drowsy for it: DF has no night (the rule of `thief`)
    wounded_out  a soldier struck down outside: in a bed in three days, watered, alive (the rule of `patient`)
"""

from __future__ import annotations

from scenario_dangers import SCENARIOS as DANGERS
from util import as_dict as _d, is_int

DAY = 1200

# (0.113) fed_share: of those made thirsty and hungry as they came in, so many have to drink and eat inside; up_share: the
# bridge up so much of the four days the beast is about. The beast is kept out of the soldiers' reach (ai-scenario-scenes):
# four games gave no verdict, for they killed it in 0.2 to 1.1 days
_REFUGE = {"kind": "bridge", "sent_days": 2, "up_days": 1.6, "down_days": 1, "deaths_max": 2, "in_share": 0.8, "fed_share": 0.8, "up_share": 0.6,
           "shut_days": 5}      # (0.117) 2 to be sent, 2.5 to walk in (HIDE_MAX): only then it never came to its turn
SCENARIOS: dict[str, dict] = {
    "shut_out": {
        "about": "two soldiers shut out beside five goblins, a squad inside sent at them: the gates open for it, no soldier "
                 "stands with orders behind shut gates while they fight alone",
        "stage": ("shut_out", {"count": 5, "out": 2}), "when": {"day": 1}, "days": 8, "ask": {"scenes": True},
        "rule": {"kind": "relief", "stuck_ticks": 1500, "deaths_max": 3}},
    "breach": {
        "about": "five goblins, every gate shut, then a hole in the rock: found within a day, closed within two days after "
                 "they are gone, three dead at most",
        "stage": ("breach", {"count": 5}), "when": {"day": 1}, "days": 24, "ask": {"scenes": True},
        "rule": {"kind": "hole", "open_days": 6, "found_days": 1, "closed_days": 2, "deaths_max": 3}},
    "refuge": {
        "about": "the refuge built and filled by the haulers, then a beast inside the fort that no soldier reaches: all who hide "
                 "are in, its bridge up for four days, they drink and eat from its piles, let out within a day after",
        "stage": ("refuge", {}), "when": {"ready": "refuge", "days": 168, "hurry": "refuge"}, "days": 14, "ask": {"scenes": True},
        "config": {"defence_refuge_on": True, "defence_refuge_min_citizens": 7},
        "rule": dict(_REFUGE)},
    "refuge_stocked": {
        "about": "as refuge, but its piles filled by hand from the fort's own on the copy: whether its bridge holds, whatever "
                 "the haulers do",
        "stage": ("refuge", {}), "when": {"ready": "refuge", "days": 168, "hurry": "refuge_stores"}, "days": 14, "ask": {"scenes": True},
        "config": {"defence_refuge_on": True, "defence_refuge_min_citizens": 7},
        "rule": dict(_REFUGE)},
    "line": {
        "about": "a second line built, then five goblins: its bridge up while the gate is shut, down within a day after, "
                 "nobody cut off",
        "stage": ("line", {"count": 5}), "when": {"ready": "line", "days": 168, "hurry": "line"}, "days": 8, "ask": {"scenes": True},
        "config": {"defence_line_on": True, "defence_line_min_citizens": 7},
        "rule": {"kind": "bridge", "shut_days": 3, "up_days": 1, "down_days": 1, "deaths_max": 2}},
    "siege_way": {
        "about": "(0.114) a second line built, then eight goblins: the gate shut, the bridge up, and only then the gate open to them as "
                 "far as the bridge; none of them past it, nobody of ours before it, the bridge down within a day after",
        "stage": ("line", {"count": 8, "way": True}), "when": {"ready": "line", "days": 168, "hurry": "line"}, "days": 14, "ask": {"scenes": True},
        "config": {"defence_line_on": True, "defence_line_min_citizens": 7, "defence_siegeway_on": True},
        "rule": {"kind": "siege_way", "shut_days": 3, "up_days": 1, "down_days": 1, "deaths_max": 2}},
    "thief_night": {
        **DANGERS["thief"],
        "about": "a snatcher near an open gate while a sixth of the fort sleeps: gone, caught or killed within ten days, "
                 "nobody dead or taken",
        "stage": ("thief", {"kind": "snatcher", "near": "gate", "asleep": 0.15, "night": 0.6}), "tries_days": 5},
    "wounded_out": {
        **DANGERS["patient"],
        "about": "a soldier struck down outside, 15 to 25 tiles from a gate: in a bed within three days, watered, alive",
        "stage": ("patient", {"ticks": 30000, "thirst": 25000, "who": "soldier", "near": "gate"})},
}
_RESERVE = {"config": {"water_reserve_on": True}, "ask": {"scenes": True}}
SCENARIOS.update({
    "reserve": {
        "about": "the water reserve built beside the cavern lake, filled and sealed within 120 days: 5/7 deep, its well up, nobody "
                 "drowned, no water over the lake's level",
        "stage": ("reserve", {}), "when": {"day": 0}, "days": 120, **_RESERVE,
        "rule": {"kind": "reserve", "depth": 5}},
    "reserve_beasts": {
        "about": "the same with a beast near the lake as it fills and as it is walled up: the gate shut to it in time, the "
                 "masons up, then filled and sealed all the same",
        "stage": ("reserve", {"beasts": ["filling", "wall"]}), "when": {"day": 0}, "days": 150, **_RESERVE,
        "rule": {"kind": "reserve", "depth": 5, "beasts": 2, "deaths_max": 0, "by_works": True}},
    "reserve_destroyer": {
        "about": "a swimming breaker of buildings in the sealed reserve's lake for 30 days: the well still draws, no beast in the room",
        "stage": ("reserve_after", {"what": "destroyer"}), "when": {"ready": "reserve", "days": 120, "hurry": "reserve"}, "days": 30, **_RESERVE,
        "rule": {"kind": "sealed", "deaths_max": 0, "by_works": True}},
    "reserve_low": {
        "about": "the sealed reserve let down to 2/7: opened, filled and sealed again within 60 days",
        "stage": ("reserve_after", {"what": "low"}), "when": {"ready": "reserve", "days": 120, "hurry": "reserve"}, "days": 60, **_RESERVE,
        "rule": {"kind": "refill", "depth": 5}},
})
GROUP = tuple(SCENARIOS)
NEAR_MIN = 500                  # (0.115) the beast so long before the refuge's bridge: it had its reason to go up
KEEP_DAYS = 4                   # (lua/ai-scenario-scenes.lua KEEP)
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


def _late(closed, over, rule) -> bool:
    return is_int(over) and closed - over > rule["closed_days"] * DAY


def _hole(tr, rule, final, s):
    opened, found, over, closed = (s.get(k) for k in ("opened_at", "found_at", "over_at", "closed_at"))
    if not is_int(opened):
        if is_int(over):
            return "void", [f"{s.get('bands') or 1} band(s) of goblins were gone before a hole could be made" + (f" ({s['why']})" if s.get("why") else "")]
        if final or tr.day() > rule["open_days"]:
            return "void", [f"the gates were never all shut for {rule['open_days']} days: no hole was made" if not s.get("why") else f"no hole in {rule['open_days']} days: {s['why']}"]
        return None
    came = f"; goblins inside {_on(tr, s.get('came_at'))}" if is_int(s.get("came_at")) else ""
    came += f"; the scene shut the gates {s['pulls']} time(s)" if s.get("pulls") else ""
    if not is_int(found):
        end = min(v for v in (over, closed, tr.now) if is_int(v))
        if is_int(closed) and end - opened <= rule["found_days"] * DAY and not _late(closed, over, rule):
            return "pass", [f"closed {_on(tr, closed)}, never named a breach{came}"]
        if end - opened > rule["found_days"] * DAY:
            return "fail", [f"the hole at x{s.get('x')} y{s.get('y')} z{s.get('z')} stood open {(end - opened) / DAY:.1f} days with goblins "
                            f"about and was not found{came}"]
        if is_int(over) and tr.now - over > DAY:
            return "void", [f"the goblins were gone {(over - opened) / DAY:.1f} days after the hole: too soon to tell{came}"]
        return ("void", ["too late to tell"]) if final else None
    words = f"open {_on(tr, opened)}, found {_on(tr, found)}{came}"
    if found - opened > rule["found_days"] * DAY:
        return "fail", [f"the hole was found late: {words}"]
    if is_int(closed) and _late(closed, over, rule):
        return "fail", [f"{words}, closed only {(closed - over) / DAY:.1f} days after the last goblin"]
    if is_int(closed):
        return "pass", [f"{words}, closed {_on(tr, closed)}"]
    if is_int(over) and tr.now - over > rule["closed_days"] * DAY:
        return "fail", [f"{words}; {rule['closed_days']} days after the last goblin it still stands open"]
    return ("fail" if is_int(over) else "void", [f"{words}; not closed by the end"]) if final else None


def _days(tr, s) -> str:
    """What the piles held day by day, told once each in the timeline too; "" with no such record."""
    rows = [r for r in s.get("days") or [] if isinstance(r, dict)] if isinstance(s.get("days"), list) else []
    for r in rows[getattr(tr, "days_told", 0):] if hasattr(tr, "note") else ():
        tr.note("the refuge", drink=f"{r.get('drink')} of {r.get('want_drink')}", meals=f"{r.get('meals')} of {r.get('want_meals')}",
                inside=f"{r.get('inside')} of {r.get('hiders')}", bridge="up" if r.get("up") else "down", why=r.get("empty"))
        tr.days_told = getattr(tr, "days_told", 0) + 1
    return "drink " + " ".join(str(r.get("drink")) for r in rows) + ", meals " + " ".join(str(r.get("meals")) for r in rows) if rows else ""


def _lived(tr, rule, s) -> tuple[str, str]:
    """(why the refuge did not keep them, or ""; how they lived in it): from its own piles, by their own thirst and hunger."""
    asked = s.get("asked")
    if not is_int(asked):
        return "", ""
    words = f"{s.get('drank')} drank and {s.get('ate')} ate of {asked} made thirsty and hungry" + (f" ({s['fed']} both)" if is_int(s.get("fed")) else "") + f"; its piles {s.get('drink')} to {s.get('drink_end')} drink, " \
            f"{s.get('meals')} to {s.get('meals_end')} meals; highest thirst at the end {s.get('thirst_max')}"
    gone, up = s.get("gone_at"), s.get("up_at")
    fed = s["fed"] if is_int(s.get("fed")) else min(s.get("drank") or 0, s.get("ate") or 0)       # (0.113) the same ones did both
    if fed < rule["fed_share"] * asked:
        return f"they could not live in it: {words}", words
    if is_int(gone) and is_int(up) and gone > up and (s.get("up_ticks") or 0) < rule["up_share"] * (gone - up):
        return f"its bridge was up only {(s.get('up_ticks') or 0) / DAY:.1f} of {(gone - up) / DAY:.1f} days with the beast inside: {words}", words
    return "", words


def loads_words(loads) -> str:
    """(0.117) What came of the loads ordered into the refuge's piles (lua/ai-scenario-scenes.lua loads); "" with none to tell of."""
    piles = [p for p in _d(loads).get("piles") or [] if isinstance(p, dict)] if isinstance(_d(loads).get("piles"), list) else []
    if not piles:
        return ""

    def total(key):
        return sum(p[key] for p in piles if is_int(p.get(key)))
    ways = {k: _d(_d(_d(loads).get("ways")).get(k)) for k in ("fetch", "store", "bare")}
    sent = ", ".join(f"'{k}' {w.get('came') or 0} of {w.get('n') or 0} came" for k, w in ways.items() if k != "bare" or w.get("n"))
    came = "; ".join(f"{str(p.get('pile')).replace('AI refuge ', '')} " + (", ".join(f"{n} {w}" for k, w in (("ordered", "by them"), ("own", "by DF's own hauling"), ("hand", "by the bench"))
                                                                               for n in [_d(p.get("came")).get(k)] if n) or "none") for p in piles)
    return f"loads by hand: {total('asked')} ordered, {total('arrived')} came, {total('given')} given to a hauler: {sent} (units come: {came})"


def tell_loads(row: dict, p) -> None:
    """Beside a refuge scene's verdict, whichever it is."""
    loads = getattr(p, "loads", None)
    if row.get("outcome") and loads_words(loads):
        row["loads"], row["reasons"] = loads, list(row.get("reasons") or []) + [loads_words(loads)]


def _out(s) -> str:
    late = s.get("late")
    return " (the others at: " + ", ".join(f"{k} {n}" for k, n in sorted(late.items(), key=lambda x: (-x[1], x[0]))[:6]) + ")" \
        if isinstance(late, dict) and late else ""


def _bridge(tr, rule, final, s):
    if s.get("kind") == "refuge":
        _days(tr, s)
        dry = [d for d in getattr(tr, "deaths", []) if str(d.get("cause")).upper() in ("THIRST", "HUNGER")]
        if dry:
            return "fail", [f"{len(dry)} died of thirst or hunger ({', '.join(str(d.get('name')) for d in dry[:3])})"]
    refuge = s.get("kind") == "refuge"
    what = "the refuge" if refuge else "the second line"
    due = s.get("inside_at") if refuge else s.get("shut_at")
    up, gone, down = s.get("up_at"), s.get("gone_at"), s.get("down_at")
    hid_of = s.get("hid_of", s.get("hiders"))            # (0.116e) of how many when the beast got in, not at the end
    waited = (s.get("waited") or 0) if refuge else 0     # (0.115) the beast held back for the fort's own about: not the bridge's time
    if waited and is_int(due):
        due = min(due + waited, up) if is_int(up) else due + waited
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
            most, of = s.get("in_most") or 0, s.get("in_most_of")
            # (0.116) once the beast is gone they leave, rightly: who was in then is what counts. One not read is no empty refuge
            inside, hiders = (s.get("inside_gone"), s.get("hiders_gone")) if is_int(gone) else (s.get("inside"), s.get("hiders"))
            if refuge and most and not is_int(inside):
                return "void", [f"who was in the refuge could not be read at the end ({most} of {of} {_on(tr, s.get('in_most_at'))})"]
            if refuge and most and is_int(of) and most >= rule["in_share"] * of and inside < most / 2:
                # (0.116) not the scene's doing, whatever else was wanting: they were in, and the AI's own shelter let them out
                why = "the AI drew its shelter over " + f"{s.get('wide')} tiles {_on(tr, s['wide_at'])}" if is_int(s.get("wide_at")) \
                    else f"the refuge was the shelter no more {_on(tr, s['left_at'])}" if is_int(s.get("left_at")) else "why is not known"
                return "fail", [f"{most} of {s.get('in_most_of')} who hide were in the refuge {_on(tr, s.get('in_most_at'))} and left it with the "
                                f"beast still in the fort ({why}); {inside} were in at the last{_out(s)}, its bridge never up"]
            if waited and (s.get("near_ticks") or 0) < NEAR_MIN and (inside or 0) < (hiders or 0):
                return "void", [f"the bridge had no reason to be up: {inside} of {hiders} who hide were in{_out(s)}, and there was "
                                "no place for the beast before it out of reach of the fort's own"]
            more = f": {s.get('hid')} of {hid_of} who hide were in{_out(s)}, the beast " \
                   + (f"set down before it {_on(tr, s['pressed_at'])}" if is_int(s.get("pressed_at")) else "never close to it") if refuge else ""
            return "fail", [f"{what}'s bridge was not up {late / DAY:.1f} days after it had to be{more}"]
        return ("void", ["the danger was gone before the bridge could be up"]) if is_int(gone) else None
    if up - due > rule["up_days"] * DAY:             # (0.113: seen only after it was up)
        return "fail", [f"{what}'s bridge was up {(up - due) / DAY:.1f} days after it had to be"]
    if refuge and not is_int(s.get("hid")):
        return "void", ["who was in the refuge when the beast got in could not be read"]
    if refuge and (s.get("hid") or 0) < rule["in_share"] * (hid_of or 0):
        return "fail", [f"only {s.get('hid')} of {hid_of} who hide were in the refuge when the beast got in" + _out(s)]
    if refuge and (not s.get("hid") or s.get("asked") == 0):
        return "void", ["nobody who hides was seen in the refuge: nothing was tested"]
    if not is_int(gone):
        return ("void", ["the danger was still about at the end"]) if final else None
    if not is_int(down):
        if tr.now - gone > rule["down_days"] * DAY or final:
            if is_int(s.get("other_at")):
                return "void", [f"another danger was inside the fort after the beast was gone, {_on(tr, s['other_at'])} at the last: {what}'s bridge was up for it"]
            if tr.now - gone <= rule["down_days"] * DAY:       # (0.117) its day was not over yet
                return "void", [f"the time was over {(tr.now - gone) / DAY:.1f} days after the danger, {what}'s bridge still up"]
            return "fail", [f"{what}'s bridge is still up {(tr.now - gone) / DAY:.1f} days after the danger"]
        return None
    if down - gone > rule["down_days"] * DAY and is_int(s.get("other_at")):
        return "void", [f"another danger was inside the fort after the beast was gone, {_on(tr, s['other_at'])} at the last: {what}'s bridge was up for it"]
    if down - gone > rule["down_days"] * DAY:
        return "fail", [f"{what}'s bridge came down {(down - gone) / DAY:.1f} days after the danger"]
    if tr.now - down < 300 and not final:
        return None                              # (the walk areas are DF's own: some ticks behind)
    if (s.get("cut_long") or 0) > CUT_TICKS or s.get("cut"):
        return "fail", [f"{s.get('cut_most')} of the fort's own were cut off, {s.get('cut_long')} ticks together at most"]
    bad, lived = _lived(tr, rule, s) if refuge else ("", "")
    if bad:
        return "fail", [bad]
    if refuge and s.get("killed") and gone - up < KEEP_DAYS * DAY:
        return "void", [f"every beast was killed, the last {(gone - up) / DAY:.1f} days after the bridge was up: {KEEP_DAYS} were wanted"]
    return "pass", [f"{what}: up {(up - due) / DAY:.2f} days after it had to be, down {(down - gone) / DAY:.2f} days after the danger, "
                    + (f"{s.get('hid')} of {hid_of} inside, " if refuge else "") + "nobody cut off" + (f"; {lived}" if lived else "")]


def _way(tr, rule, final, s):
    """The way left open: what must never happen first, then the bridge's own rule, then whether it was open at all."""
    words = f"open {_on(tr, s.get('way_at'))}, {s.get('way_n') or 0} time(s); {s.get('before_most') or 0} of {s.get('came')} before the bridge at once, " \
            f"{s.get('caught') or 0} in cages" + (f"; shut again {_on(tr, s.get('way_shut_at'))}: {s.get('way_why')}" if is_int(s.get("way_shut_at")) else "")
    if is_int(s.get("bridge_down")):
        return "fail", [f"the gate stood open with the bridge not up {_on(tr, s['bridge_down'])}: {words}"]
    if is_int(s.get("past_at")):
        return "fail", [f"{s.get('past_most')} of them got past the bridge {_on(tr, s['past_at'])}: {words}"]
    if is_int(s.get("own_at")):
        return "fail", [f"one of the fort's own (unit {s.get('own_id')}) was before the bridge {_on(tr, s['own_at'])}: {words}"]
    got = _bridge(tr, rule, final, s)
    if got is None or got[0] != "pass":
        return got
    if not is_int(s.get("way_at")):
        return "void", [f"the way was never left open: {s.get('way_not') or 'no reason given'}; {got[1][0]}"]
    if s.get("own_unread"):
        return "void", [f"whether one of the fort's own was before the bridge could not always be read: {words}; {got[1][0]}"]
    if not s.get("before_most") and not s.get("caught_way"):         # (a cage elsewhere is no proof of this way)
        return "void", [f"it stood open and none of them came in: {words}; {got[1][0]}"]
    return "pass", [f"{words}; {got[1][0]}"]


def _stages(tr, s) -> str:
    rows = s.get("stages") if isinstance(s.get("stages"), list) else []
    return " > ".join(f"{_d(r).get('stage')} {tr.day(_d(r).get('at')):.0f}" for r in rows if is_int(_d(r).get("at")))[-420:]


def _wet(tr, s):
    """What no reserve may do, at any time: a fail, or None."""
    drowned = [d for d in tr.deaths if str(d.get("cause")).startswith("DROWN")]
    if drowned:
        return "fail", [f"{len(drowned)} citizen(s) drowned ({', '.join(str(d.get('name')) for d in drowned[:3])}): {_stages(tr, s)}"]
    if is_int(s.get("high_at")):
        return "fail", [f"water stood over the lake's own level at {s.get('high')} {_on(tr, s['high_at'])}: {_stages(tr, s)}"]
    if is_int(s.get("unwatched_at")):
        return "fail", [f"its gate stood open with nobody watching it {_on(tr, s['unwatched_at'])}: {_stages(tr, s)}"]
    return None


def _slain(tr, s):
    """(0.117) The scene's beasts are set down later than the scene, so they are no units of its staging: whom they killed."""
    rows = s.get("beasts") if isinstance(s.get("beasts"), list) else []
    ids = {b.get("id") for b in rows if isinstance(b, dict) and is_int(b.get("id"))}
    slain = [d for d in tr.deaths if d.get("killer_id") in ids]
    return ("fail", [f"a beast at the reserve killed {len(slain)} citizen(s) ({', '.join(str(d.get('name')) for d in slain[:3])}): {_stages(tr, s)}"]) \
        if slain else None


def _beasts(tr, s, wanted: int):
    rows = [b for b in s.get("beasts") or [] if isinstance(b, dict)] if isinstance(s.get("beasts"), list) else []
    for b in rows:
        what = f"the beast at its {b.get('stage')} ({b.get('race')}, {'swims' if b.get('swims') else 'does not swim'}, {b.get('near')} tiles at the nearest)"
        if b.get("inside"):
            return "fail", [f"{what} got into the room"]
        if b.get("open_near") is not None:
            return "fail", [f"the gate stood open with {what}, {b['open_near']} tiles from the plug"]
        if b.get("below_late"):
            return "fail", [f"{b['below_late']} mason(s) still below a day after {what} came"]
    if len(rows) < wanted:
        return "void", [f"{len(rows)} of {wanted} beasts were set down: " + ", ".join(str(b.get("stage")) for b in rows)]
    # (0.118) one the gate was shut to before it was near was what the filling is asked about
    if all((b.get("near") or 999) > 30 and not (b.get("stage") == "filling" and b.get("held") and is_int(b.get("shut_at"))) for b in rows):
        return "void", ["no beast ever came within 30 tiles of the lake's plug: nothing was tested by them"]
    return None


def _reserve(tr, rule, final, s):
    bad = _wet(tr, s) or _slain(tr, s)
    if bad:
        return bad
    if is_int(s.get("done_at")):
        if (s.get("most") or 0) < rule["depth"] or s.get("well") is not True:
            return "fail", [f"called done with {s.get('most')}/7 of water, its well {'up' if s.get('well') else 'not up'}: {_stages(tr, s)}"]
        why = _beasts(tr, s, rule.get("beasts", 0)) if rule.get("beasts") else None
        return why or ("pass", [f"full ({s.get('most')}/7), {'sealed' if s.get('sealed') else 'shut'} and its well up {_on(tr, s['done_at'])}: {_stages(tr, s)}"])
    begun = [r for r in s.get("stages") or [] if _d(r).get("stage") not in ("none", "search", None)] if isinstance(s.get("stages"), list) else []
    if s.get("none") and s.get("stage") == "none" and tr.day() > 5:      # (0.117: it is asked again in a third of a year: nothing more comes)
        return ("fail", [f"given up: {s['none']}: {_stages(tr, s)}"]) if begun else ("void", [f"no reserve can be begun here: {s['none']}"])
    if not final:
        return None
    if not begun and (s.get("none") or s.get("stage") in ("none", "search", None)):
        return "void", [f"no reserve was begun in {tr.day():.0f} days: {s.get('none') or s.get('stage') or 'nothing said'}"]
    return "fail", [f"not finished in {tr.day():.0f} days, at '{s.get('stage')}'" + (f", held by {s['held']}" if s.get("held") else "") + f": {_stages(tr, s)}"]


def _sealed(tr, rule, final, s):
    bad = _wet(tr, s)
    if bad:
        return bad
    if is_int(s.get("inside_at")):
        return "fail", [f"{s.get('race')} got in {_on(tr, s['inside_at'])}"]
    if is_int(s.get("no_well_at")) or (s.get("dry_ticks") or 0) > DAY:
        return "fail", [f"the well stopped giving water (well gone {_on(tr, s.get('no_well_at'))}, {(s.get('dry_ticks') or 0) / DAY:.1f} days too low)"]
    words = f"{s.get('race')} ({'swims' if s.get('swims') else 'does not swim'}, {'breaks buildings' if s.get('breaks') else 'breaks none'}), " \
            f"{s.get('near')} tiles from the gate at the nearest; the gate gone {_on(tr, s.get('gate_gone_at'))}"
    if is_int(s.get("gone_at")) and s["gone_at"] - tr.start < 10 * DAY:
        return "void", [f"it was gone {_on(tr, s['gone_at'])}: {words}"]
    if not final and not is_int(s.get("gone_at")) and not any(s.get(k) is False for k in ("swims", "breaks", "in_lake")):
        return None                              # (0.118v: what it is and where it was set down is known at once, not after 30 days)
    if not (s.get("swims") and s.get("breaks") and s.get("in_lake")):
        return "void", [f"no swimming breaker of buildings was in the lake: {words}"]
    return "pass", [f"the well drew all the time: {words}"]


def _refill(tr, rule, final, s):
    bad = _wet(tr, s)
    if bad:
        return bad
    if is_int(s.get("done_at")):
        # (0.117) filled to: the well draws on while the masons wall it up, and `depth` is its shallowest tile
        full = max(s.get("most") or 0, s.get("depth") or 0)
        return ("pass" if full >= rule["depth"] else "fail"), [f"filled to {full}/7, sealed again at {s.get('depth')}/7 {_on(tr, s['done_at'])}: {_stages(tr, s)}"]
    return ("fail", [("never opened for a refill" if not s.get("left_done") else f"not full and sealed again, at '{s.get('stage')}'") + f": {_stages(tr, s)}"]) \
        if final else None


KINDS = {"reserve": _judged(_reserve), "sealed": _judged(_sealed), "refill": _judged(_refill), "relief": _judged(_relief), "hole": _judged(_hole), "bridge": _judged(_bridge), "siege_way": _judged(_way)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake_script(name: str, play: str) -> dict:
    s = {"place": True, "die": [], "gone": 2.0, "room": 3}
    if name in ("refuge", "refuge_stocked", "line", "siege_way", "reserve_destroyer", "reserve_low") and play == "void":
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
             "closed_at": at(5) if good else None}
    elif name in ("refuge", "refuge_stocked"):
        s = {"kind": "refuge", "sent_at": at(0.3), "inside_at": at(1), "up_at": at(1.2), "gone_at": at(5.2), "down_at": at(5.5) if good else None,
             "hid": 30, "hiders": 34, "cut": 0, "asked": 30, "drank": 30, "ate": 29, "up_ticks": 4700, "drink": 180, "drink_end": 150, "meals": 100, "meals_end": 71}
    elif name in ("reserve", "reserve_beasts"):
        s = {"stage": "search", "none": "no lake"} if play == "void" else {
            "stages": [{"stage": "dig", "at": at(0)}, *([{"stage": "done", "at": at(50)}] if good and day >= 50 else [])], "stage": "done" if good and day >= 50 else "dig",
            "done_at": at(50) if good else None, "most": 5, "sealed": True, "well": True,
            "beasts": [{"stage": x, "race": "FORGOTTEN_BEAST_1", "swims": True, "near": 12} for x in ("filling", "wall")]}
    elif name == "reserve_destroyer":
        s = {"race": "FORGOTTEN_BEAST_1", "swims": True, "breaks": True, "in_lake": True, "near": 2, "inside_at": None if good else at(5)}
    elif name == "reserve_low":
        s = {"left_done": day >= 1, "done_at": at(20) if good else None, "depth": 5, "stage": "done" if good else "filling"}
    elif name == "line":
        s = {"kind": "line", "shut_at": at(0.6), "up_at": at(0.8), "gone_at": at(1.4), "down_at": at(1.7) if good else None, "cut": 0}
    elif name == "siege_way":
        s = {"kind": "way", "came": 8, "shut_at": at(0.4), "up_at": at(0.5), "way_at": at(0.6), "way_n": 1, "before_most": 5 if day >= 1 else 0, "caught": 3,
             "past_at": None if good else at(1.2), "past_most": 0 if good else 2, "gone_at": at(1.6), "down_at": at(1.9), "cut": 0}
    else:
        return None
    return {"op": name, "scene": s}
