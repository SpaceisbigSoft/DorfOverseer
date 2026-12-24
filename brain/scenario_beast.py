"""(0.109) Two more beasts for the bench (merged into scenario_defs, as scenario_rules is).

    beast_gate  a semi-megabeast 15-25 tiles from a way in that stands open. beast_surface sets its own
                down as far off as fits (23 Dec: 125-130 tiles from the nearest dwarf, 30 from the
                map's edge): it asks whether a beast is seen in time, this whether the gate shuts in time
    beast_bait  the bait room built by the AI itself (its switch on for this copy alone), then the
                same beast 15-25 tiles from the room's stair: does it go for the table, and is it caught

The bait rule's pass is a catch in the ROOM. Killed by the squads, or caged elsewhere: void, for
the bait was not what did it. Still loose at the end, or its table broken: a fail.
"""

from __future__ import annotations

DAY = 1200

SCENARIOS: dict[str, dict] = {
    "beast_gate": {
        "about": "a semi-megabeast 15-25 tiles from an open gate: alarm in 300 ticks, killed, caught or shut out for "
                 "three days, two dead at most",
        "stage": ("beast_surface", {"near": "gate"}), "when": {"day": 1}, "days": 14,
        "rule": {"kind": "threat", "alarm_days": 0.25, "sealed_ok": True, "where": "outside", "reopen_days": 3,
                 "about_days": 3, "deaths_max": 2}},
    "beast_bait": {
        "about": "the AI digs its bait room, then a semi-megabeast 15-25 tiles from it: caught in the room's traps "
                 "within ten days, two dead at most",
        "stage": ("beast_surface", {"near": "bait"}), "when": {"ready": "bait", "days": 60}, "days": 10,
        "config": {"bait_on": True, "bait_min_citizens": 7},
        "rule": {"kind": "bait", "deaths_max": 2}},
}


def _list(v) -> list:
    return v if isinstance(v, list) else []


def note(tr, f: dict, t: int) -> None:
    """What the room's facts show, kept on the track (called at each look)."""
    if tr.rule["kind"] != "bait":
        return
    b = f.get("bait")
    if not isinstance(b, dict) or not b.get("state"):
        return                                  # (not read: nothing is told)
    got = getattr(tr, "bait", None)
    if got is None:
        got = tr.bait = {"in": False, "caught": False, "broken": False}
    if set(_list(b.get("inside"))) & set(tr.staged) and not got["in"]:
        got["in"] = True
        tr.note("the beast is in the bait room")
    if {c.get("id") for c in _list(b.get("caught")) if isinstance(c, dict)} & set(tr.staged) and not got["caught"]:
        got["caught"] = True
        tr.note("caught in the bait room", traps=b.get("traps"))
    if b.get("bait") is False and not got["broken"]:
        got["broken"] = True
        tr.note("the bait's table is gone")


def _bait(tr, rule: dict, final: bool):
    got = getattr(tr, "bait", None)
    if got is None:
        return ("void", ["the bait room could not be read after the staging"]) if final or tr.day() > 1 else None
    if got["caught"]:
        # a day more: that it stays in the cage, and the wounded
        since = tr.now - tr.steps.get("resolved", tr.now)
        if since < DAY and not final:
            return None
        if all(tr.over.get(i) in ("held", "dead") for i in tr.staged):
            return "pass", [f"caught in the bait room on day {tr.day(tr.steps['resolved'])}"]
        return "fail", ["caught in the bait room, but loose again"]
    how = {tr.over.get(i) for i in tr.staged}
    if "resolved" in tr.steps:
        if tr.now - tr.steps["resolved"] < DAY / 4 and not final:
            return None                         # (the trap's facts may come a look later)
        what = {"held": "caged, but not in the bait room", "dead": "killed before it was caught",
                "left": "walked off the map"}.get(next(iter(how)), "over")
        return "void", [f"the beast was {what}: the bait was not what did it" if "left" not in how else
                        "the beast walked off the map by itself: the bait was not tested"]
    if not final:
        return None
    if tr.lost():
        return "void", ["the staged beast could no longer be found"]
    return "fail", ["the beast went into the bait room and no trap held it" if got["in"] else
                    f"the beast was about for {tr.day():.0f} days and never went into the bait room"
                    + (" (its table is gone)" if got["broken"] else "")]


KINDS = {"bait": _bait}
