"""(0.113) Does a locked hatch hold against a beast that comes from below? (merged into scenario_defs, as scenario_scenes
is; the game's side: lua/ai-scenario-hatch.lua)

lua/ai-cavern-ways.lua held such a hatch for safe, lua/ai-cavern-feet.lua for breakable; since 0.113 both ask
lua/ai-cavern-lids.lua, which takes the careful reading until these have been played. `solo`: they ask DF, not the AI, so
no overseer is started. Any grown fort does; some ten game days, a few minutes each.

    hatch        a well's shaft: a locked iron hatch over four levels of open air, a beast that flies in a chamber below
    hatch_stair  a rescue stair: the same hatch over a stair, a beast that walks
    hatch_stair_flier  (0.118) the stair with a beast that flies: a rescue stair with walls round its foot is open to no other
    hatch_grate  the shaft again under a floor grate (--args cover=bars: floor bars)

pass: it held for four days with the beast right below it, and the beast came up once the hatch was unlocked, or (0.118)
once the cover was opened wide (so it did want to). fail: it was broken from below, or passed as it stood: when, after how
long under it, by what. void: the beast never came near it, somebody else took it down, or it did not come up with the
cover opened wide either (a hatch: a day after it was unlocked; a grate and bars have no lock: after the four days).
(0.118) The eighth game's two voids (scn 160143, 160515): the flier was there and rose to the locked hatch by itself within
65 ticks, for 4,735 of 4,800; unlocked, it did not lift it, and nothing in the scene could tell why.
(0.118) A table stands in the beast's chamber: broken, the beast is one that breaks buildings here and now. The words say it.
"""

from __future__ import annotations

from util import as_dict as _d, is_int

DAY = 1200
LOOSE_MAX = 120                 # ticks it may have been found unlocked before "it held" is said
UNDER_MIN = 600                 # ticks right below a cover before "it held" is said

_ASK = {"when": {"day": 0}, "days": 7, "solo": True, "ask": {"scenes": True}}
SCENARIOS: dict[str, dict] = {
    "hatch": {
        "about": "a locked hatch over an open shaft, a flying beast below that wants up: does it hold for four days",
        "stage": ("hatch", {"cover": "hatch", "foot": "air"}), **_ASK, "rule": {"kind": "lid"}},
    "hatch_stair": {
        "about": "a locked hatch over a stair, a walking beast below that wants up: does it hold for four days",
        "stage": ("hatch", {"cover": "hatch", "foot": "stair"}), **_ASK, "rule": {"kind": "lid"}},
    "hatch_stair_flier": {
        "about": "a locked hatch over a stair, a flying beast below that wants up: does it hold for four days",
        "stage": ("hatch", {"cover": "hatch", "foot": "stair", "flies": True}), **_ASK, "rule": {"kind": "lid"}},
    "hatch_grate": {
        "about": "a closed floor grate over an open shaft, a flying beast below that wants up: does it hold for four days",
        "stage": ("hatch", {"cover": "grate", "foot": "air"}), **_ASK, "rule": {"kind": "lid"}},
}


def grouped(name: str) -> bool:
    return name in SCENARIOS


def _lid(tr, rule, final):
    told = _d(tr.last.get("scene"))
    if told.get("broken"):
        return "void", [f"the look at the scene in the game broke: {told.get('error') or 'it stood still'}"]
    s = told.get("scene")
    if told.get("op") != "hatch" or not isinstance(s, dict):
        return ("void", ["the scene could not be read"]) if final or tr.day() > 1 else None
    what = f"the {'locked hatch' if s.get('cover') == 'hatch' else 'closed ' + str(s.get('cover'))} over " \
           f"{'a stair' if s.get('foot') == 'stair' else 'an open shaft'}"
    who = f"{s.get('race')} ({'flies' if s.get('flier') else 'walks'})"
    under = s.get("under") or 0
    words = f"{under} ticks right below it, nearest {s.get('near')} tile(s)" \
            + (f", DF named it as its target on day {tr.day(s['aimed_at'])}" if is_int(s.get("aimed_at")) else "") \
            + (f", set there {s['put']} time(s) by the scene" if s.get("put") else "") \
            + (f", found unlocked and locked again {s['relocked']} time(s)" if s.get("relocked") else "") \
            + (f"; the table in its chamber it broke on day {tr.day(s['witness_at'])}" if s.get("witness") == "broken" and is_int(s.get("witness_at"))
               else "; the table in its chamber stands: nothing shows that this beast breaks anything" if s.get("witness") == "stands" else "")
    control, broken, passed = s.get("control_at"), s.get("broken_at"), s.get("passed_at")
    loose, opened = s.get("loose") or 0, s.get("opened_at")
    ended = broken if is_int(broken) else passed if is_int(passed) else None
    if is_int(ended):
        if is_int(broken) and s.get("by") != "beast":
            return "void", [f"{what} went on day {tr.day(broken)}, but not by the beast ({s.get('by') or 'unknown'}): {words}"]
        if is_int(control):                         # it held as long as it was locked
            if loose > LOOSE_MAX:
                return "void", [f"{what} was not locked for {loose} ticks of the test: {words}"]
            if under < UNDER_MIN:
                return "void", [f"{what} held, but the beast was hardly ever below it: {words}"]
            if is_int(opened):                      # (0.118)
                return "pass", [f"{what} held four days against {who}" + (f"; unlocked it stayed below for {opened - control} ticks" if opened > control else "")
                                + f"; opened wide, the beast {'broke it' if is_int(broken) else 'came up'} {ended - opened} ticks later: {words}"]
            return "pass", [f"{what} held four days against {who}; unlocked, the beast {'broke it' if is_int(broken) else 'came up'} "
                            f"{ended - control} ticks later: {words}"]
        if s.get("relocked"):
            return "void", [f"{what} was found unlocked before the beast got by it: {words}"]
        if s.get("cover") != "hatch" and loose:
            return "void", [f"{what} stood open for {loose} ticks before the beast got by it: {words}"]
        return "fail", [f"{what} was {'broken from below' if is_int(broken) else 'passed as it stood'} by {who} on day {tr.day(ended)}, "
                        f"{ended - tr.start} ticks after it was set down: {words}"]
    if is_int(s.get("gone_at")):
        return "void", [f"the beast was gone on day {tr.day(s['gone_at'])}, {what} still there: {words}"]
    if not final:
        return None
    if under < UNDER_MIN:
        return "void", [f"{who} never tried {what}: {words}"]
    if is_int(opened):
        return "void", [f"{what} held, but {who} did not come up with it opened wide either in {(tr.now - opened) / DAY:.1f} days: it may never have wanted to ({words})"]
    if s.get("cover") == "hatch":
        return "void", [f"{what} held, but the beast did not come up once it was unlocked either: it may never have wanted to ({words})"]
    if loose > LOOSE_MAX:
        return "void", [f"{what} was not shut for {loose} ticks of the test: {words}"]
    if not is_int(s.get("aimed_at")):           # (0.118: never opened, and a beast that only stands under it may not want up: the eighth game's)
        return "void", [f"{what} held, but it could not be opened and nothing shows that the beast wanted up: {words}"]
    return "pass", [f"{what} held {tr.day():.0f} days against {who} (it could not be opened to ask whether it wants up): {words}"]


KINDS = {"lid": _lid}


# --- the made-up game (scenario_fake) ---------------------------------------------------------------------

def fake(name: str, play: str, zero, t: int) -> dict | None:
    if zero is None:
        return None

    def at(d):
        return zero + int(d * DAY) if t - zero >= d * DAY else None
    s = {**SCENARIOS[name]["stage"][1], "race": "FORGOTTEN_BEAST_3", "flier": name != "hatch_stair", "near": 1,
         "under": 0 if play == "void" else min(t - zero, 4000)}
    if play == "fail":
        s.update(broken_at=at(0.4), by="beast")
    elif s["cover"] == "hatch":
        s.update(control_at=at(4), passed_at=at(4.1) if play == "pass" else None)
    else:
        s.update(control_at=at(4), opened_at=at(4), passed_at=at(4.1) if play == "pass" else None)
    return {"op": "hatch", "scene": s}
