"""(0.118y) The lock out of the caverns (merged into scenario_defs, as scenario_scenes is; the game's side:
lua/ai-scenario-fetch.lua). `caverns_far_rescue_on` is on for these copies alone; it stays off as shipped.

A dwarf is set on a seen cavern floor more than 15 tiles from every cavern well. All the rest is the AI's own: a stair beside a
well, behind the well's door and two hatches, one side always shut.

    cavern_fetch        nothing broken: he and the miner home within ten days, never both sides open, the corridor tile walled
                        within three days after
    cavern_fetch_one    the lower hatch gone at stage `open`, somebody in the lock: out within a day, the upper hatch shut
    cavern_fetch_both   both gone: the well's door stays locked, the lock is told as damaged, another well's rescue begins within
                        three days. Needs two wells with a way down to one cavern (fort B has them). Last of a game: that door stays locked

The two with a hatch gone are void where the rescue never comes to `open`: that is cavern_fetch's question. A danger that held the
rescue up for a day or more makes a late one void, not a fail. Its proof: `cavern_fetch --switches-off caverns_far_rescue_on
--args off=true` has to fail. `cavern_fetch_one --args take=top` takes the upper hatch instead.
"""

from __future__ import annotations

from scenario_scenes import _judged, _on
from util import as_dict as _d, is_int

DAY = 1200
HELD = DAY                      # ticks a danger may hold it up before a late rescue says nothing
STAGES = ("dig", "hatch", "break", "open", "closing", "damaged")
# (`caverns_far_after_days` 0: asked at once, not after two days down there; the seal may need days to let the well's door go once
# the beast it was shut for is off the map)
# (0.119 n5) `caverns_breach_lids_on` False: with a well over that cavern the AI's own cavern way then never digs its last tile. On B's
# copy it dug it on day 8 of the wait (29 Dec, "cavern_way_build ... breach 922"), the wells' hatches locked for it: the lost one would
# have walked home by it (void), and a well whose hatch is its lock could not be used
_SAME = {"when": {"day": 1}, "tries_days": 14, "ask": {"scenes": True}, 
         "config": {"caverns_far_rescue_on": True, "caverns_far_after_days": 0, "caverns_breach_lids_on": False}}

SCENARIOS: dict[str, dict] = {
    "cavern_fetch": {
        "about": "a dwarf lost in the caverns far from any well: he and the miner home through the lock within ten days, never both "
                 "sides open, its corridor walled within three days after",
        "stage": ("fetch", {"take": "none"}), "days": 14, **_SAME,
        "rule": {"kind": "fetch", "home_days": 10, "wall_days": 3}},
    "cavern_fetch_one": {
        "about": "the same, the lower hatch destroyed while the way is open: whoever is in the lock is out within a day, the upper hatch shut",
        "stage": ("fetch", {"take": "low"}), "days": 14, **_SAME,
        "rule": {"kind": "fetchone", "out_days": 1}},
    "cavern_fetch_both": {
        "about": "the same, both hatches destroyed: the well's door stays locked and another well's rescue begins within three days",
        "stage": ("fetch", {"take": "both"}), "days": 16, **_SAME,
        "rule": {"kind": "fetchboth", "second_days": 3}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _words(tr, s) -> str:
    stages = _d(s.get("stages"))
    path = " > ".join(f"{k} {tr.day(stages[k]):.1f}" for k in sorted((k for k in STAGES if is_int(stages.get(k))), key=lambda k: stages[k]))
    return f"{s.get('tiles')} tiles from the well, in {s.get('cavern')}; " + (f"well {s.get('well')}: {path}" if path else "no way up was begun") \
        + (f"; ended: {s['result']}" if s.get("result") else "") + (f"; waits: {s['wait']}" if s.get("wait") else "") \
        + (f"; the rescue says: {s['why']}" if s.get("why") and not path else "") \
        + (f"; held up {(s.get('held') or 0) / DAY:.1f} days by {s.get('danger')}" if s.get("held") else "")


def _always(tr, s, words):
    """What fails or voids each of the three, whatever was broken."""
    if is_int(s.get("both_at")):
        return "fail", [f"both sides of the lock stood open to the cavern {_on(tr, s['both_at'])}: {words}"]
    if is_int(s.get("dead_in")):
        return "fail", [f"one of those in the lock or on its stair died {_on(tr, s['dead_in'])}: {words}"]
    if is_int(s.get("dead_below")) and not is_int(s.get("taken_at")):
        return "void", [f"he died down there {_on(tr, s['dead_below'])}, where the scene had put him: {words}"]
    return None


def _held(s, since=0) -> bool:
    return (s.get("held") or 0) - (since or 0) >= HELD


def _fetch(tr, rule, final, s):
    words, stages = _words(tr, s), _d(s.get("stages"))
    got = _always(tr, s, words)
    if got:
        return got
    if is_int(s.get("lost_home_at")) and not is_int(stages.get("open")):
        return "void", [f"he came home {_on(tr, s['lost_home_at'])}, not by the lock: {words}"]
    home, over, walled = s.get("home_at"), s.get("over_at"), s.get("walled_at")
    limit = tr.start + rule["home_days"] * DAY
    if not is_int(home) or home > limit:
        if not (final or tr.now > limit):
            return None
        who = f"home {_on(tr, home)}, later than {rule['home_days']} days" if is_int(home) else f"after {tr.day():.0f} days {s.get('home') or 0} of {s.get('men')} are home"
        return ("void" if _held(s) else "fail"), [f"{who}: {words}"]
    if is_int(over):
        if is_int(walled) and walled <= over + rule["wall_days"] * DAY:
            return "pass", [f"all {s.get('men')} home {_on(tr, home)}, the corridor walled {_on(tr, walled)}: {words}"]
        if is_int(walled) or tr.now > over + rule["wall_days"] * DAY:
            return "fail", [f"home {_on(tr, home)}, but the corridor was walled {_on(tr, walled)}, not within {rule['wall_days']} days: {words}"]
    if not final:
        return None
    if is_int(over):
        return "void", [f"home {_on(tr, home)}, too late to tell whether the corridor is walled: {words}"]
    return "fail", [f"home {_on(tr, home)}, but the lock was never shut again: {words}"]


def _not_taken(tr, final, s, words):
    """Before the hatches went: (void, why), or None: go on."""
    if s.get("no_take"):
        return "void", [f"no hatch was taken away: {s['no_take']}: {words}"]
    if is_int(s.get("missed_at")):
        return "void", [f"the way was shut again {_on(tr, s['missed_at'])} before a hatch could be taken away: {words}"]
    if final:
        return "void", [f"it never came to the stage where a hatch is taken away (cavern_fetch asks for that): {words}"]
    return None


def _one(tr, rule, final, s):
    words, taken, out = _words(tr, s), s.get("taken_at"), s.get("out_at")
    got = _always(tr, s, words)
    if got:
        return got
    if not is_int(taken):
        return _not_taken(tr, final, s, words)
    which, other = ("upper", "lower") if s.get("take") == "top" else ("lower", "upper")
    words = f"the {which} hatch gone {_on(tr, taken)} with {s.get('inside')} in the lock: {words}"
    if is_int(s.get("loose_at")):
        return "fail", [f"the {other} hatch was not shut {_on(tr, s['loose_at'])}: {words}"]
    if is_int(out) and out - taken > rule["out_days"] * DAY or not is_int(out) and tr.now - taken > rule["out_days"] * DAY:
        return "fail", [f"{s.get('out') or 0} of {s.get('inside')} out within {rule['out_days']} day(s): {words}"]
    if is_int(out) and is_int(s.get("ended_at")):
        return "pass", [f"all out {(out - taken) / DAY:.1f} days after, the {other} hatch shut: {words}"]
    return ("void", [f"too late to tell whether they come out: {words}"]) if final else None


def _both(tr, rule, final, s):
    words, taken = _words(tr, s), s.get("taken_at")
    if is_int(s.get("door_open_at")):
        return "fail", [f"both hatches gone, and the well's door stood unlocked {_on(tr, s['door_open_at'])}: {words}"]
    got = _always(tr, s, words)
    if got:
        return got
    if not is_int(taken):
        return _not_taken(tr, final, s, words)
    words = f"both hatches gone {_on(tr, taken)} with {s.get('inside')} in the lock: {words}"
    damaged, second, limit = s.get("damaged_at"), s.get("second_at"), taken + rule["second_days"] * DAY
    if is_int(s.get("ended_at")) and is_int(damaged) and is_int(second) and second <= limit:
        return "pass", [f"the door stayed locked, well {s.get('second_well')}'s rescue began {_on(tr, second)}: {words}"]
    if is_int(second) and second > limit or not (is_int(second) and is_int(damaged)) and tr.now > limit:
        if _held(s, s.get("held_before")):
            return "void", [f"a danger held the second rescue up: {words}"]
        return "fail", [("the lock was never told as damaged" if not is_int(damaged) else f"another well's rescue began {_on(tr, second)}" if is_int(second)
                         else "no other well's rescue began")
                        + f", {rule['second_days']} days allowed" + (f" (it says: {s['why']})" if s.get("why") else "") + f": {words}"]
    return ("void", [f"too late to tell whether another well fetches them: {words}"]) if final else None


KINDS = {"fetch": _judged(_fetch), "fetchone": _judged(_one), "fetchboth": _judged(_both)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None

    def at(d, yes=True):
        return zero + int(d * DAY) if yes and t - zero >= d * DAY else None
    good, void = play == "pass", play == "void"
    stages = {k: at(d) for k, d in (("dig", 0.3), ("hatch", 3), ("break", 4), ("open", 5)) if at(d) and not (void and k == "open")}
    s = {"take": SCENARIOS[name]["stage"][1]["take"], "unit": 7, "cavern": "Cavern1", "tiles": 45, "wells": 2, "well": 18, "stages": stages, "men": 2, "home": 0,
         "held": max(0, t - zero - 4 * DAY) if void else 0, "danger": "a made-up troll" if void else None}
    if name == "cavern_fetch":
        home = at(5.5, good)
        s.update(home=2 if home else 0, lost_home_at=home, home_at=home, over_at=at(5.5, not void), walled_at=at(7, good), ended_at=at(7, good))
    elif not void:
        s.update(taken_at=at(5.1), inside=1 if at(5.1) else None, held_before=0)
        if name == "cavern_fetch_one":
            s.update(out=int(good and at(5.3) is not None), out_at=at(5.3, good), ended_at=at(5.6, good))
        else:
            s.update(damaged_at=at(5.1), second_at=at(6, good), second_well=19 if at(6, good) else None, ended_at=at(6.3, good))
    return {"op": "fetch", "scene": s}
