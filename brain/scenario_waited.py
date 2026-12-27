"""(0.118) Scenes for switches that had none and waited for luck in a `long` (merged into scenario_defs, as scenario_scenes
is; the game's side: lua/ai-scenario-waited.lua). Any grown fort whose caverns are sealed does (fort B: Alu in Cavern2).

    tree_stair   `gates_tree_stair_on`: a civilian set on a branch three levels up or more: the AI's stair built beside the
                 tree, he on the fort's ground again within 14 days. (`gates_tree_days` 0 for this copy: asked at once, not after two
                 days up there.) Two such dwarves in some 25 fort years: C 254, and B on 26 Dec (scn 040029: an axe lord 11 days in one)
    seal_round   `seal_round_on`: a door on the seal's record that parts nothing, as the one of B's well gallery in games 7 and 8:
                 let go after a day of it, open for two days after, the seal's other doors shut and no beast with a way in
    cavern_lost  `caverns_lost_on`: a dwarf set on the floor of a cavern that is shut: for two days no reading calls it open; then he is
                 set back

The proof of each is the same scene with its switch out (`--switches-off gates_tree_stair_on`, `--switches-off seal_round_on`,
`--switches-off caverns_lost_on --args off=true`): it has to fail then.
"""

from __future__ import annotations

from scenario_scenes import _judged, _on
from util import as_dict as _d, is_int

DAY = 1200
READS_MIN = 3                   # readings of the caverns with him below, before a word on them
COUNTED = 400                   # ticks: the AI counts a stair as done at its own look

SCENARIOS: dict[str, dict] = {
    "tree_stair": {
        "about": "a civilian on a branch three levels up: a stair built beside the tree and he on the fort's ground within 14 days, nobody lost",
        "stage": ("tree_up", {}), "when": {"day": 1}, "days": 14, "ask": {"scenes": True},
        "config": {"gates_tree_stair_on": True, "gates_tree_days": 0},
        "rule": {"kind": "treestair", "down_days": 2, "deaths_max": 0}},
    "seal_round": {
        "about": "a door on the cavern seal's record that parts nothing: let go within three days, open for two days after, the rest of the seal shut",
        "stage": ("seal_door", {}), "when": {"day": 1}, "days": 6, "ask": {"scenes": True},
        "config": {"seal_round_on": True},
        "rule": {"kind": "sealround", "let_days": 3, "open_days": 2}},
    "cavern_lost": {
        "about": "a dwarf set on the floor of a shut cavern for two days: no reading of the caverns calls it open for him",
        "stage": ("lost_below", {}), "when": {"day": 1}, "days": 4, "ask": {"scenes": True},
        "config": {"caverns_lost_on": True},
        "rule": {"kind": "cavernlost"}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _treestair(tr, rule, final, s):
    stairs, down, begun = s.get("stairs") or 0, s.get("down_at"), s.get("begun") or 0
    words = f"{s.get('up')} levels up at x{s.get('x')} y{s.get('y')} z{s.get('z')}; stair asked for {_on(tr, s.get('asked_at'))}, {begun} step(s) begun, down {_on(tr, down)}" \
            + (f"; the tree marked for the axe {_on(tr, s['marked_at'])}" if is_int(s.get("marked_at")) else "")
    if is_int(s.get("dead_at")):
        return "fail", [f"he died up there or on his way down {_on(tr, s['dead_at'])}: {words}"]
    if s.get("unsure"):
        return "void", [f"his stair and another's ended at one look, one done and one given up: {words}"]
    if (s.get("given_up") or 0) > 0:
        return "fail", [f"the stair was given up: {words}"]
    if is_int(down):
        if stairs > 0:
            return "pass", [f"he came down by the stair: {words}"]
        if tr.now - down < COUNTED and not final:
            return None
        return "void", [f"he came down without a stair that was ever finished: {words}"]
    if not final:
        return None
    if is_int(s.get("asked_at")):
        return "fail", [f"after {tr.day():.0f} days he is still up there" + (", though the stair was called done" if stairs else "") + f": {words}"]
    return "fail", [f"no stair was asked for in {tr.day():.0f} days: {words}"]


def _sealround(tr, rule, final, s):
    let, state = s.get("let_at"), s.get("state")
    words = f"known to part nothing {_on(tr, s.get('round_at'))}, let go {_on(tr, let)}, open {(s.get('open_ticks') or 0) / DAY:.1f} days, somebody in it for {s.get('passed') or 0} ticks" \
            + (f", found open {s['found']} time(s) before" if s.get("found") else "")
    if is_int(s.get("leak_at")):
        return "fail", [f"{s.get('leak')} could walk to the dwarves {_on(tr, s['leak_at'])}: {words}"]
    if is_int(s.get("others_at")):
        return "fail", [f"another door of the seal ({s.get('other')}) stood open {_on(tr, s['others_at'])}: {words}"]
    if (s.get("relocked") or 0) > 0:
        return "fail", [f"let go, and locked again {s['relocked']} time(s): {words}"]
    if is_int(s.get("gone_at")):
        return "void", [f"the door was gone {_on(tr, s['gone_at'])}: {words}"]
    if is_int(let) and let > tr.start + rule["let_days"] * DAY:
        return "fail", [f"let go later than within {rule['let_days']} days: {words}"]
    if is_int(let) and (s.get("open_ticks") or 0) >= rule["open_days"] * DAY:
        return "pass", [words]
    if is_int(s.get("ended_at")):
        return "void", [f"the seal itself was gone {_on(tr, s['ended_at'])}: {words}"]
    if not final:
        return None
    if is_int(let) and tr.now - let > (rule["open_days"] + 0.25) * DAY:       # (its time was there: written down as free, and shut all the same)
        return "fail", [f"let go, but it did not stand open for {rule['open_days']} days: {words}"]
    if is_int(let):
        return "void", [f"too late to tell whether it stays open: {words}"]
    return "fail", [f"the seal kept its lock on a door that parts nothing for {tr.day():.0f} days (it reads '{state}'{': ' + str(s['why']) if s.get('why') else ''}"
                    + ("" if s.get("on") else "; seal_round_on is off in the game") + f"): {words}"]


def _cavernlost(tr, rule, final, s):
    reads, lost, after = s.get("reads") or 0, s.get("lost_reads") or 0, _d(s.get("after"))
    words = f"{s.get('cavern')}: {reads} reading(s) with him below, {lost} of them counted him lost"
    if is_int(s.get("dead_at")):
        return "void", [f"he died down there {_on(tr, s['dead_at'])}, where the scene had put him: {words}"]
    if is_int(s.get("home_at")):
        return "void", [f"he walked home {_on(tr, s['home_at'])}: a way into {s.get('cavern')} is open, whatever is read: {words}"]
    if is_int(s.get("open_at")):
        return "fail", [f"it read open {_on(tr, s['open_at'])} for a dwarf lost on its floor" + ("" if s.get("on") else " (caverns_lost_on is off in the game)") + f": {words}"]
    if not after:
        return ("void", [f"not read to the end: {words}"]) if final else None
    if reads < READS_MIN or not lost:
        return "void", [f"he was never read as lost: {words}"]
    if after.get("open"):
        return "void", [f"it read open once he was back: a way in of its own: {words}"]
    return "pass", [f"{words}, none called it open; he is back"]


KINDS = {"treestair": _judged(_treestair), "sealround": _judged(_sealround), "cavernlost": _judged(_cavernlost)}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None

    def at(d):
        return zero + int(d * DAY) if t - zero >= d * DAY else None
    good = play == "pass"
    if name == "tree_stair":
        s = {"up": 4, "x": 60, "y": 60, "z": 172, "asked_at": None if play == "void" else at(0.4), "begun": 3, "stairs": int(good and at(4) is not None),
             "down_at": at(1) if play == "void" else at(4.2) if good else None, "given_up": 0}
        return {"op": "tree_up", "scene": s}
    if name == "seal_round":
        s = {"door": 9, "on": True, "round_at": at(0.1), "let_at": at(1.3) if good else None, "open_ticks": max(0, t - zero - int(1.3 * DAY)) if good else 0,
             "relocked": 0, "passed": 40, "state": "round", "ended_at": at(1) if play == "void" else None}
        return {"op": "seal_door", "scene": s}
    s = {"cavern": "Cavern1", "on": good, "reads": min(5, int((t - zero) / 400)), "lost_reads": 0 if play == "void" else min(5, int((t - zero) / 400)),
         "open_at": at(0.4) if play == "fail" else None, "back_at": at(2), "after": {"open": False} if at(2.4) else None}
    return {"op": "lost_below", "scene": s}
