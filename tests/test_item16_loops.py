"""(item16) Three repeating loops.

1. The cavern way's plug: C ran cavern_way step build -> plug_removing every
   15 s (18:57-19:00), E 163 times in 3 h: look() counted "removing" only while
   the tile's dig mark stood, and DF takes it off once a job takes it. Now the
   marking on record (d.plug.removing, under 2 game days) or a RemoveConstruction
   job at the tile counts too. The planner waits while the way's own step is
   under way (C 18:35-18:51: "the way's door building is under way" each cycle).
   B: "the dig at elevation 34: quickfort would not mark it" every 14-20 min: a
   refused level is tried cell by cell, the refused cells kept blocked (the
   way's search keeps off them), and after 3 refused digs the plan is given up.
2. The artifact display: A 0.105.150, item 24192 given 18 jobs on building 532
   in 10 min: an ok answer with tries >= 3 for the same (item, display) holds the
   item; the display streak needs min(2, the displays the fort has).
3. The siege workshop's "still looking for a free 5x5 room": after 3 in a row
   the rule waits siege_shop_cooldown_ticks, doubling.

    python tests/test_item16_loops.py
"""

from __future__ import annotations

import copy
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import test, finish  # noqa: E402

from planner import Memory, PLANNER_CONFIG, TICKS_PER_DAY  # noqa: E402
import planner_cavern_way as CW  # noqa: E402
import planner_artifacts as PA  # noqa: E402
import planner_siege as PS  # noqa: E402
import planner_siege_search as SS  # noqa: E402
from planner_core_outcomes import _record_any_outcome  # noqa: E402

LUA_DIR = ROOT / "lua"
CFG = dict(PLANNER_CONFIG, artifacts_on=False)   # (0.106) the old way, artifacts_on off


def lua(name: str) -> str:
    return (LUA_DIR / name).read_text(encoding="utf-8")


def _quiet(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    real = harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


# --- 1. the cavern way's plug and dig ---------------------------------------------------------------

G1 = _quiet("test_g1_cavern_plug")
SITE = "ai-overseer/cavern-way"


@test("planner: the plug built, the drawbridge working, the way's door being built: no build step asked (said); "
      "ready: asked; removing: waits")
def _():
    w = dict(G1.C_WAY, state="door_building", plug=dict(G1.C_WAY["plug"], state="built"))
    props, notes = G1.run(G1.state(w))
    assert not [p for p in props if p.rule == "cavern_way_build"], props
    assert any("plug comes down once the way's door building is done" in n for n in notes), notes
    w = dict(w, state="ready")
    props, _n = G1.run(G1.state(w))
    assert [p for p in props if p.rule == "cavern_way_build"], props
    w = dict(w, gate="open", plug=dict(w["plug"], state="removing"))      # (0.110 r2: shut on its builder, it is opened again)
    props, notes = G1.run(G1.state(w))
    assert not [p for p in props if p.rule == "cavern_way_build"], props


@test("(lupa) the plug marked for removal, its mark taken into a job: still 'removing' (no second designateRemove) "
      "for 2 game days; a RemoveConstruction job at the tile counts too; after: marked again")
def _():
    ST, L, w, plug, hatch = G1.plug_world(door_built=True)
    T, py = ST.T, ST.py
    w.site[SITE].plug = T(L, {"x": 8, "y": 10, "z": 5})
    w.set(8, 10, 5, "WALL", T(L, {"material": "CONSTRUCTION"}))
    br = w.mk("Bridge", 9, 10, 5)
    lv2 = w.mk("Trap", 12, 12, 20, T(L, {"trap_type": "Lever"}))
    w.site[SITE].bridge_lever = T(L, {"x": 12, "y": 12, "z": 20})
    w.links[br.id] = T(L, [lv2.id])
    br.gate_flags.raised = True
    w.now = 10_000
    r = py(w.env.build_step(T(L, {}), False))
    assert r["stage"] == "plug_removing" and py(w.removed) == [8], (r, py(w.removed))
    # the tile's mark gone (a job took it): the next cycles wait
    for dt in (15, 300, 2000):
        w.now = 10_000 + dt
        r = py(w.env.build_step(T(L, {}), False))
        assert py(w.removed) == [8] and "being taken down" in str(r.get("error")), (dt, r, py(w.removed))
        rep = py(w.env.report(T(L, {"list": []})))
        assert rep["plug"]["state"] == "removing", rep
    # 2 days on: a RemoveConstruction job still at the tile holds it
    w.now = 10_000 + 2 * 1200 + 1
    jobs = L.eval("function(list) return {listpairs = function(l) local i = 0 return function() i = i + 1 "
                  "if list[i] then return i, list[i] end end end} end")
    job = T(L, {"job_type": "RemoveConstruction", "pos": {"x": 8, "y": 10, "z": 5}})
    w.env.require = lambda n: jobs(T(L, [job]))
    w.env.df.job_type.RemoveConstruction = "RemoveConstruction"
    w.env.df["global"].world.jobs = T(L, {"list": {}})
    r = py(w.env.build_step(T(L, {}), False))
    assert py(w.removed) == [8] and "being taken down" in str(r.get("error")), r
    # no job, the mark gone and the record old: marked again
    w.env.require = lambda n: jobs(T(L, []))
    r = py(w.env.build_step(T(L, {}), False))
    assert r["stage"] == "plug_removing" and py(w.removed) == [8, 8], (r, py(w.removed))


DIG_LOADER = r"""
local W, src = ...
local env = W.env
local real = env.reqscript
local denv = setmetatable({}, {__index = env})
denv.reqscript = function(n)
    if n == 'ai-cavern-way' then return env end
    return real(n)
end
assert(load(src, 'ai-cavern-dig', 't', denv))()
env.reqscript = function(n) if n == 'ai-cavern-dig' then return denv end return real(n) end
local B = real('ai-builder')
W.marked = {}
B.qf_try = function(mode, cells, z, ax, ay, dry_run, need)
    for _, c in ipairs(cells) do
        if W.bad and W.bad[(ax + c.x) .. ',' .. (ay + c.y) .. ',' .. z] then return false, 'dry' end
    end
    if not dry_run then for _, c in ipairs(cells) do W.marked[#W.marked + 1] = (ax + c.x) .. ',' .. (ay + c.y) .. ',' .. z end end
    return true
end
return denv
"""


def dig_world(lever=False):
    ST = G1._quiet("test_fb_stair")
    L, w = ST.cw_world()
    tunnel = [{"x": x, "y": 10, "z": 5} for x in range(9, 1, -1)]
    plan = {"top": {"x": 10, "y": 10, "z": 20}, "bottom_z": 5, "tunnel": tunnel, "door": tunnel[-1],
            "out": {"x": 1, "y": 10, "z": 5}, "dir": [-1, 0], "depth": 15, "length": 8, "layer": "Cavern1"}
    rec = {"plan": plan, "layer": "Cavern1", "started": 500}
    if lever:
        rec["lever"] = {"x": 12, "y": 10, "z": 20}
    w.site[SITE] = ST.T(L, rec)
    dig = L.execute(DIG_LOADER, w, lua("ai-cavern-dig.lua"))
    w.bad = ST.T(L, {"6,10,5": True})
    return ST, L, w, dig


@test("(lupa) B: a level quickfort refuses: tried cell by cell, the rest marked, the refused cell blocked (the "
      "way's search keeps off it); the 3rd refused dig gives the plan up (looked for again later)")
def _():
    ST, L, w, dig = dig_world()
    T, py = ST.T, ST.py
    assert py(w.env.status(w.site[SITE]))["state"] == "dig"
    r = py(w.env.build_step(T(L, {}), True))
    assert r["ok"] is False and r.get("dry_run") is True and r["refused_cells"] == 1, r
    assert dig.blocked(6, 10, 5) is None and py(w.marked) == []           # a dry run books nothing
    r = py(w.env.build_step(T(L, {}), False))
    assert r["ok"] is True and r["refused_cells"] == 1 and r["refusals"] == 1, r
    assert "quickfort would not mark 1 of its 8 cell(s)" in r["note"], r
    assert dig.blocked(6, 10, 5) and dig.blocked(7, 10, 5) is None
    assert "6,10,5" not in py(w.marked) and "7,10,5" in py(w.marked), py(w.marked)
    r = py(w.env.build_step(T(L, {}), False))
    assert r["refusals"] == 2 and not r.get("given_up"), r
    r = py(w.env.build_step(T(L, {}), False))
    assert r["given_up"] is True and r["refused"] is True and r["ok"] is False, r
    site = py(w.site[SITE])
    assert set(site) == {"refused"} and "refused its dig 3 times" in site["refused"]["why"], site
    assert py(w.env.status(w.site[SITE]))["state"] == "none"
    # the way's search: the dig guard's forbid asks the blocked tiles
    cw = lua("ai-cavern-way.lua")
    assert "U.dig_forbidden(x, y, z) or reqscript('ai-cavern-dig').blocked(x, y, z)" in cw
    assert "reqscript('ai-cavern-dig').refused(d, cells, z, dry_run, t, off)" in cw


@test("(lupa) the stair's top refused: its column below blocked too (that start is not taken again); a way with "
      "its lever built is never given up (only the cells quickfort takes marked)")
def _():
    ST, L, w, dig = dig_world(lever=True)
    T, py = ST.T, ST.py
    w.bad = T(L, {"10,10,20": True})
    for i in range(4):
        r = py(w.env.build_step(T(L, {}), False))
        assert not r.get("given_up"), (i, r)
    assert dig.blocked(10, 10, 20) and dig.blocked(10, 10, 19)
    assert py(w.site[SITE]).get("plan"), py(w.site[SITE])


@test("wiring: the dig module listed in the bridge, sizes under 60 KB")
def _():
    assert "'ai-cavern-dig'," in lua("ai-bridge.lua")
    dg = lua("ai-cavern-dig.lua")
    assert "--@ module = true" in dg and "MAX_REFUSALS = 3" in dg
    for f in ("ai-cavern-way.lua", "ai-cavern-plug.lua", "ai-cavern-dig.lua", "ai-bridge.lua"):
        assert len((LUA_DIR / f).read_bytes().replace(b"\r", b"")) < 60_000, f


# --- 2. the artifact display ---------------------------------------------------------------------

AR = _quiet("test_item5_artifact_repeat")


def _display(m, s, item, bid, tries):
    a = {"type": "display_artifact", "item_id": item, "building_id": bid}
    r = {"ok": True, "job_id": 1000 + tries, "item_id": item, "building_id": bid, "kind": "pedestal", "tries": tries}
    _record_any_outcome(a, r, s, m, PA.abs_tick(s))


@test("A: item 24192 answered ok with tries 16, 17, 18 on building 532: held (the item's own streak hold) at the "
      "3rd; the rule asks nothing for it then")
def _():
    m = Memory()
    s = AR.fort(0, displays=(532,), extra={"item_id": 24192})
    _display(m, s, 24192, 532, 16)
    _display(m, s, 24192, 532, 17)
    assert PA.item_held(m, s, 24192) is None
    _display(m, s, 24192, 532, 18)
    rec = PA.item_held(m, s, 24192)
    assert rec is not None and rec["k"] == "streak" and "building 532" in rec["why"], rec
    assert rec["tu"] - PA.abs_tick(s) == 7 * TICKS_PER_DAY, rec
    from planner import plan
    props, _n = plan(s, m, CFG)
    assert not [p for p in props if p.rule == "artifact_display" and p.action.get("item_id") == 24192], props


@test("the same item on another display, or tries under 3, or a refusal: no hold; a dry run books nothing")
def _():
    m = Memory()
    s = AR.fort(0, displays=(532, 533))
    _display(m, s, 39219, 532, 1)
    _display(m, s, 39219, 533, 2)
    _display(m, s, 39219, 532, 3)
    assert PA.item_held(m, s, 39219) is None
    m = Memory()
    for t in (1, 2, 2):
        _display(m, s, 39219, 532, t)
    assert PA.item_held(m, s, 39219) is None                 # 3 answers, but the bridge counted 2
    _display(m, s, 39219, 532, 3)
    assert PA.item_held(m, s, 39219) is not None
    m = Memory()
    for _ in range(4):
        _record_any_outcome({"type": "display_artifact", "item_id": 5, "building_id": 532, "dry_run": True},
                            {"ok": True, "tries": 9}, s, m, PA.abs_tick(s))
        _record_any_outcome({"type": "display_artifact", "item_id": 6, "building_id": 532},
                            {"ok": False, "error": "no"}, s, m, PA.abs_tick(s))
    assert PA.item_held(m, s, 5) is None and PA.item_held(m, s, 6) is None


@test("the display streak: min(2, the fort's displays): one display (A) holds the item on it alone")
def _():
    assert PA.streak_displays(1) == 1 and PA.streak_displays(0) == 1 and PA.streak_displays(5) == 2
    assert PA.streak_displays(None) == PA.ITEM_STREAK_DISPLAYS
    m = Memory()
    s = AR.fort(0, displays=(532,))
    assert PA._note_streak_display(m, s, 24192, 532, 1) is True
    m = Memory()
    assert PA._note_streak_display(m, s, 24192, 532, 2) is False
    assert PA._note_streak_display(m, s, 24192, 533, 2) is True


@test("the no-effect streak on A's only display: the item itself held, said 'the only display'")
def _():
    m = Memory()
    said = []
    for i in range(30):
        _a, notes, _h = AR.cycle(AR.fort(i * 1.05), m, 2665325 + i)
        said += [n for n in notes if "the artifact itself is held" in n]
    assert said and "on the only display" in said[0], said
    assert PA.item_held(m, AR.fort(30 * 1.05), AR.ITEM) is not None


# --- 3. the siege workshop's search -----------------------------------------------------------------

SG = _quiet("test_siege")
SEARCHING = {"ok": False, "rejected": True, "searching": True,
             "error": "still looking for a free 5x5 room for a siege workshop (the search goes on next time)"}


def _shop_props(s, m):
    props, notes = SG.run(s, m)
    return [p for p in props if p.rule == "siege_shop"], notes


@test("siege_shop: 'still looking' twice: asked again; the 3rd in a row: a week's wait (said), then two, then "
      "four (doubling); another answer ends the streak")
def _():
    m = Memory()
    s = SG.fort(SG.siege(), traits={"fortification": 60})
    now = PA.abs_tick(s)
    a = {"type": "place_siege_shop", "entrance_id": 1}
    cd = CFG["siege_shop_cooldown_ticks"]
    assert cd == 7 * TICKS_PER_DAY
    for i in range(2):
        _record_any_outcome(a, SEARCHING, s, m, now)
        assert SS.siege_search_held(m, now) is None
    assert _shop_props(s, m)[0]
    _record_any_outcome(a, SEARCHING, s, m, now)
    assert SS.siege_search_held(m, now) == 7
    props, notes = _shop_props(s, m)
    assert not props and any("looked for again in 7 day(s)" in n for n in notes), notes
    _record_any_outcome(a, SEARCHING, s, m, now + cd)
    assert SS.siege_search_held(m, now + cd) == 14
    _record_any_outcome(a, SEARCHING, s, m, now + 3 * cd)
    assert SS.siege_search_held(m, now + 3 * cd) == 28
    _record_any_outcome(a, {"ok": False, "error": "the fort is not mapped yet"}, s, m, now + 7 * cd)
    assert SS.siege_search_held(m, now + 7 * cd) is None
    _record_any_outcome(a, SEARCHING, s, m, now + 7 * cd)
    assert SS.siege_search_held(m, now + 7 * cd) is None          # the streak began again
    # the cap
    m = Memory()
    for i in range(20):
        _record_any_outcome(a, SEARCHING, s, m, now)
    assert SS.siege_search_held(m, now) == SS.SEARCH_MAX_DAYS
    # a dry run books nothing
    m = Memory()
    for i in range(5):
        _record_any_outcome(dict(a, dry_run=True), SEARCHING, s, m, now)
    assert SS.siege_search_held(m, now) is None


if __name__ == "__main__":
    finish()
