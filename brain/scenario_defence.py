"""(0.111) The refuge and the second line played for the first time (merged into scenario_defs, as scenario_beast is).

Both raise a bridge on the fort's own people, so both are off until a game has shown three things: up while a danger
is there, down within a day after it, nobody cut off or crushed. This scene asks all three at once: the AI builds a
refuge and a second line in this copy alone (the switches below), then a semi-megabeast stands 15-25 tiles from a way
in and breaks its hatch. A raid (`defence_raid`) does the same with five goblins who break nothing.

What is read: `defence_works` of the bench's facts (lua/ai-defence-works.lua bench()).
  pass   a bridge went up, every bridge came down within DOWN_DAYS of the danger's end, nobody of ours was shut
         before a raised bridge longer than CUT_TICKS on end, and nobody died of a bridge
  fail   one of these the other way
  void   nothing ever went up (the danger died too far off), or it could not be read
"""

from __future__ import annotations

DAY = 1200
DOWN_DAYS = 1
CUT_TICKS = 600              # (a lever pulled, the bridge down, the walk through: half a day)
CRUSH = ("bridge", "crush")

CONFIG = {"defence_refuge_on": True, "defence_line_on": True}
RULE = {"kind": "bridges", "deaths_max": 2}

SCENARIOS: dict[str, dict] = {
    "defence_beast": {
        "about": "the AI builds its refuge and a second line, then a semi-megabeast 15-25 tiles from a gate: a bridge goes up, "
                 "all are down within a day after, nobody cut off or crushed, two dead at most",
        "stage": ("beast_surface", {"near": "gate"}), "when": {"ready": "defence_works", "days": 168}, "days": 14,
        "config": CONFIG, "rule": RULE},
    "defence_raid": {
        "about": "the AI builds its refuge and a second line, then five goblins 15-30 tiles from the depot: as defence_beast",
        "stage": ("ambush", {"count": 5}), "when": {"ready": "defence_works", "days": 168}, "days": 10,
        "config": CONFIG, "rule": RULE},
}


def _list(v) -> list:
    return v if isinstance(v, list) else []


def note(tr, f: dict, t: int) -> None:
    """Called at each look: what the bridges did, and who stood before a raised one."""
    if tr.rule["kind"] != "bridges":
        return
    w = f.get("defence_works")
    if not isinstance(w, dict) or not w.get("state"):
        return                                  # (not read: nothing is told)
    got = getattr(tr, "bridges", None)
    if got is None:
        got = tr.bridges = {"ups": set(), "up": [], "since": {}, "cut": {}, "down": None, "kept": None}
    up = [str(x) for x in _list(w.get("up"))]
    for k in up:
        if k not in got["up"]:
            got["ups"].add(k)
            tr.note("a bridge is up", work=k)
    for k in got["up"]:
        if k not in up:
            tr.note("a bridge is down again", work=k)
    got["up"] = up
    here = {i for i in _list(w.get("cut")) if isinstance(i, int)}
    for i in list(got["since"]):
        if i not in here:
            del got["since"][i]
    for i in here:
        since = got["since"].setdefault(i, t)
        if t - since > CUT_TICKS and i not in got["cut"]:
            got["cut"][i] = t - since
            tr.note("one of ours stands shut off before a raised bridge", id=i)
    if "resolved" in tr.steps and not up:
        if got["down"] is None:
            got["down"] = t
    else:
        got["down"] = None


def _bridges(tr, rule: dict, final: bool):
    got = getattr(tr, "bridges", None)
    if got is None:
        return ("void", ["the defence's works could not be read after the staging"]) if final or tr.day() > 1 else None
    crushed = [d for d in tr.deaths if any(c in str(d.get("cause") or "").lower() for c in CRUSH)]
    if crushed:
        return "fail", [f"{crushed[0].get('name') or 'one of ours'} died of a bridge ({crushed[0].get('cause')})"]
    if got["cut"]:
        return "fail", [f"{len(got['cut'])} of ours shut off before a raised bridge for over {CUT_TICKS} ticks"]
    if len(tr.deaths) > rule["deaths_max"]:
        return "fail", [f"{len(tr.deaths)} dead, {rule['deaths_max']} at most"]
    if "resolved" in tr.steps:
        gone = tr.now - tr.steps["resolved"]
        if got["down"] is None:
            if gone > DOWN_DAYS * DAY:
                return "fail", [f"{', '.join(got['up'])} still up {gone / DAY:.1f} days after the danger was over"]
            return None if not final else ("void", ["the run ended before the bridges had their day to come down"])
        if gone < DOWN_DAYS * DAY and not final:
            return None                         # (one may go up again)
        if not got["ups"]:
            return "void", ["no bridge went up: the danger was over before it came near"]
        return "pass", [f"{len(got['ups'])} bridge(s) went up, all down {(got['down'] - tr.steps['resolved']) / DAY:.1f} days after"]
    if not final:
        return None
    if tr.lost():
        return "void", ["the staged danger could no longer be found"]
    if not got["ups"]:
        return "void", ["the danger stayed about and no bridge went up: it never came near"]
    return "void", [f"the danger was still about at the end ({len(got['ups'])} bridge(s) went up, nobody cut off)"]


KINDS = {"bridges": _bridges}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def fake_script(name: str, play: str) -> dict:
    """A made-up run's story (scenario_fake)."""
    return {"place": True, "die": [], "gone": 2.0, "shut": 0.4, "room": None if play == "void" else 3, "stay": play == "fail"}


def fake(ready: bool, up: bool) -> dict:
    return {"defence_works": {"state": "ready" if ready else "building", "up": ["line:1,2,3"] if up else [], "cut": []}}
