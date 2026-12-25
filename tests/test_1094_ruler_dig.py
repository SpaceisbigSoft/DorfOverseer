"""(0.109.4) Bench ruler_scripted of 0.109.3: the ruler's tavern in open, dry, cold reach stood at 0 of 127 tiles for
31 days. 11 dwarves held the mining labour, none dug; three raises said "2 miner(s) kept" and the game's side kept
none, the level being at priority 4. The fort's only other dig, a well at 46 of 59, stood as still.

    python tests/test_1094_ruler_dig.py
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import ruler_place as RP  # noqa: E402
from planner import Memory, record  # noqa: E402
from planner_building_rooms import _dig_stall_rule  # noqa: E402
from planner_core import TICKS_PER_DAY  # noqa: E402

spec = importlib.util.spec_from_file_location("x3", ROOT / "tests" / "test_109_x3-digs.py")
X3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(X3)
ON = dict(X3.CFG, ruler_mode="scripted")
OPEN = "x108 y133 z161: Dig, no worker (dessource, priority 4)"          # the run's own words
WELL = {"id": 89, "kind": "well", "phase": "dig", "dig": {"dug": 46, "total": 59, "digging": 0, "queued": 1, "held": 12}}

# (the bench report of 1 Granite 258, cut short)
WAY = {"beyond": 0, "breached": False, "bridge_given_up": {"state": "bridge_building"}, "depth": 29, "gate": "closed",
       "hatch_closed": True, "layer": "Cavern1", "length": 12, "linked": True, "state": "bridge_given_up"}
SECTIONS = {"werewatch": {"armed": True, "digging": 0}, "descent": {"state": "none"}, "cavern_way": WAY,
            "waterworks": {"refused": {}, "works": []}, "stocks": {"drink": 1371, "prepared_meals": 1266},
            "water": {"ok": True, "done": True, "cistern": {"none": True}}}


def run(others=(WELL,), cfg=ON, danger="", ruler=True, days=32, each=None, **s_more):
    """Every raise of the tavern in `days`, as the ruler's step sends it: [(day, action, reason)]."""
    m, out, real = Memory(), [], RP.danger
    RP.danger = lambda s, memory=None: danger
    try:
        for day in range(days):
            lv = {"id": 102, "kind": "tavern", "phase": "dig", "ruler": ruler or None,
                  "dig": {"dug": 0, "total": 127, "digging": 0, "queued": 1, "waiting": [OPEN],
                          "reach": {"checked": 1, "reachable": 1, "tiles": 127}}}
            open_ = [lv] + [dict(q, dig=dict(q["dig"])) for q in others]
            if each:
                each(day, open_)
            s = dict(SECTIONS, **{"date": {"year": 258, "tick": 36000 + day * TICKS_PER_DAY}, "labor": {"miners": 11},
                      "projects": {"open": open_}})
            s.update(s_more)
            ps = []
            _dig_stall_rule(s, m, cfg, open_, ps, [])
            ps = [p for p in ps if p.action["type"] == "prioritize_dig" and p.action["project_id"] == 102]
            if ruler and cfg is not X3.CFG:
                ps = RP.split(ps, s, m, cfg, [])[1]
            record([(p, {"ok": True, "priority": p.action["priority"], "tiles": 127}) for p in ps], s, m)
            out += [(day, p.action, p.reason) for p in ps]
    finally:
        RP.danger = real
    return out


def kept(**kw):
    got = run(**kw)
    assert got, "raised at all"
    for _d, a, why in got:
        assert ("miners" in a) == ("kept to digging" in why), (a, why)       # what is said is what is asked
    return {(a.get("miners"), a.get("spare"), a["priority"]) for _d, a, _w in got}


@test("brain: the bench's tavern beside the well that stands still: two of the eleven miners, as spare, at priority 4")
def _():
    assert (2, True, 4) in kept()
    assert (2, True, 4) in kept(others=())


@test("brain: none while the fort has digging of its own, a well that gets on, an urgent one or a cell to dig")
def _():
    none = {(None, None, 4)}
    level = dict(WELL, id=5, kind="storage")
    assert kept(others=(WELL, level)) == none
    assert kept(others=(dict(WELL, urgent=True),)) == none
    assert kept(others=(dict(WELL, dig=dict(WELL["dig"], digging=1)),)) == none
    def gets_on(day, open_): open_[1]["dig"]["dug"] = day // 3  # noqa: E704
    assert kept(each=gets_on) == none
    assert kept(werewatch={"digging": 4}) == none and kept(werewatch={"error": "x"}) == none
    # (a level nobody can reach holds nobody back; one not judged whole does)
    cut = dict(level, dig=dict(level["dig"], reach={"checked": 9, "reachable": 0}))
    assert (2, True, 4) in kept(others=(cut,))
    cut["dig"]["reach"]["partial"] = True
    assert kept(others=(cut,)) == none


@test("brain: none in danger, with meals short, or switched off; the fort's own level is asked for as before")
def _():
    none = {(None, None, 4)}
    assert kept(danger="a siege") == none
    assert kept(dwarves={"total": 105}, stocks={"drink": 20, "prepared_meals": 1200}) == none
    assert kept(cfg=dict(ON, ruler_dig_keep_on=False)) == none
    assert {(a.get("miners"), a.get("spare")) for _d, a, _w in run(ruler=False)} >= {(2, None)}


GO, NONE = (2, True, 4), {(None, None, 4)}
# rows of real reports: B's and F's irrigation, the bench's cistern
IRR = {"kind": "irrigation", "gate_at": {"e": 38, "x": 107, "y": 169}, "lever_name": "AI irrigation", "path_tiles": 36}
CIS = {"depth": 7, "elevation": 30, "gate": "shut", "lever_linked": True, "source": "brook", "v": 2}


def works(**r):
    return {"refused": {}, "works": {r.get("kind", "irrigation"): dict(IRR, **r)}}


@test("brain: none while a water work of the fort's has tiles to dig or is not settled; done, held or retired: kept")
def _():
    for r in ({"stage": "digging", "dig_left": 35}, {"stage": "digging", "dig_left": 0}, {"stage": "planned"},
              {"stage": "building", "build_left": 1}, {"stage": "filling"}, {"stage": "finishing", "wet": 0}, {},
              {"stage": "held", "dig_left": 2}, {"kind": "moat", "stage": "digging", "dig_left": 9},
              {"kind": "drain", "stage": "digging", "dig_left": 4}):
        assert kept(waterworks=works(**r)) == NONE, r
    for stage in ("done", "held", "retired", "running"):
        assert GO in kept(waterworks=works(stage=stage)), stage


@test("brain: none while the cistern has tiles to dig or is not settled; done: kept")
def _():
    water = lambda **c: dict(SECTIONS["water"], cistern_status=dict(CIS, **c))  # noqa: E731
    for c in ({"stage": "digging", "dig_left": 69}, {"stage": "hole", "dig_left": 1}, {"stage": "plug"}, {"stage": "filling"}):
        assert kept(water=water(**c)) == NONE, c
    assert GO in kept(water=water(stage="done"))


@test("brain: none while the cavern way or the stair past the cavern is to dig; built on, ready or given up: kept")
def _():
    for state in ("dig", "digging", "breach", "breaching", "breach_unmark", "new word"):
        assert kept(cavern_way=dict(WAY, state=state)) == NONE, state
    for state in ("none", "refused", "lever", "hatch_building", "bridge_building", "bridge_given_up", "door_building", "ready"):
        assert GO in kept(cavern_way=dict(WAY, state=state)), state
    for state, want in (("ready", False), ("working", False), ("built", True), ("blocked", True)):
        assert (GO in kept(descent={"state": state})) is want, state


@test("brain: none while a section it needs is unread")
def _():
    import dig_keepers as DK
    for k in ("water", "waterworks", "cavern_way", "descent", "werewatch"):
        for bad in ({k: {}}, {k: {"error": "x"}}, {k: None}, {"_errors": {k: "x"}}, {"_errors": {k + ".part": "x"}}):
            assert kept(**bad) == NONE, (k, bad)
    assert kept(water=dict(SECTIONS["water"], cistern_status_error="x")) == NONE
    whole = dict(SECTIONS, projects={"open": []}, labor={"miners": 11})
    assert DK.fort_digs(whole) == ""
    for k in DK.OWN_DIGS:
        assert DK.fort_digs(dict(whole, _errors={k: "x"})) == f"{k} unread"


@X3.lua_test("lua: a level at 4 gets miners only as spare; dry never")
def _():
    w, marks = X3.world()
    w.start(0, 1000)
    src = ((ROOT / "lua" / "ai-bridge-actions.lua").read_text(encoding="utf-8") + "\n"
            + (ROOT / "lua" / "ai-bridge-actions-lore.lua").read_text(encoding="utf-8"))
    w.G.src = "DIG_KEEP_TICKS = " + src.split("DIG_KEEP_TICKS = ", 1)[1].split("\n-- (0.105.35) an AI level's marker", 1)[0]
    w.x("""
        local e = setmetatable({project_id = function(a) return a.project_id end, int_in = function(v) return v end,
            reqscript = function(n) if n == 'ai-werecells' then return E.W end
                if n == 'ai-util' then return {abs_tick = E.W.VAULT_DO.tick} end return E.reqscript(n) end}, {__index = _G})
        assert(load(G.src, 'act', 't', e))()
        G.act, G.pri = e.act_prioritize_dig, 4""")
    act = lambda **kw: w.G.act(w.lua.table_from(dict({"project_id": 102, "priority": 4}, **kw)))  # noqa: E731
    act(miners=2)
    act(miners=2, spare=True, dry_run=True)
    act(spare=True)
    assert marks() == []
    assert act(miners=2, spare=True).kept == 2 and marks() == [2, 3]


if __name__ == "__main__":
    finish()
