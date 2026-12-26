"""(0.113 game4) The fourth bench game (25 Dec 2026): asks the game refused again and again, and one hall marked and set
aside by turns.

    python tests/test_113_game4_asks.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402
from features import f_smooth as F  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402


def borrow(name):
    """Another test file's helpers: some call finish() as they are read, which would end this run."""
    import importlib
    real, harness.finish = harness.finish, lambda *_a, **_k: None
    try:
        return importlib.import_module(name)
    finally:
        harness.finish = real


HALL = {"zone": 27, "kind": "tavern", "value": 1520, "rough": 0, "plain": 0, "waiting": 0}


def _fort(open_, adults=29, halls=None):
    return {"smoothing": {"mode": True, "open": open_, "later": 731, "ready": 0}, "labor": {"adults": adults},
            **({"show_halls": {"halls": halls}} if halls else {})}


@test("smoothing: 242 tiles more beside 48 open would be set aside again (the game's own numbers); with room they stay")
def _():
    m, cfg = Memory(), dict(PLANNER_CONFIG)
    assert "48 smoothing jobs are open" in F.no_room(_fort(48, halls=[HALL]), cfg, m, 242)
    assert F.no_room(_fort(20, 60), dict(cfg, showhalls_on=False), m, 242) == ""       # cap 200: up to 300 stand
    assert F.no_room(_fort(20), cfg, m, 10) == ""
    assert F.no_room(_fort(48), dict(cfg, smooth_on=False), m, 242) == "" and F.no_room({}, cfg, m, 242) == ""


@test("smoothing: what no_room lets by, tidy_rule leaves alone; what it holds, tidy_rule would drop")
def _():
    cfg = dict(PLANNER_CONFIG)
    for n in (0, 30, 60, 116, 200):
        for more in (1, 40, 80, 150, 242):
            m, got = Memory(), []
            held = F.no_room(_fort(n), cfg, m, more)
            F.tidy_rule(_fort(n + more), NS(cfg=cfg, memory=m), got, [])
            dropped = any("the oldest set aside" in p.reason for p in got)
            assert bool(held) == dropped, (n, more, held, [p.reason for p in got])


@test("a landmark's rough rock is not asked for while there is no room for it; asked past its 60 days, or with room")
def _():
    import copy
    import json
    from planner import plan
    base = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))

    def run(open_, **decor):
        s = copy.deepcopy(base)
        s["projects"] = {"open": [], "finished": 0, "max_open": 2, "decorating": [
            {"id": 93, "kind": "landmark", "phase": "decorate", "next": "engrave", "decor": dict(smooth_lost=242, smooth_waiting=0, **decor)}]}
        s["smoothing"], s["labor"] = {"mode": True, "open": open_}, dict(s.get("labor") or {}, adults=29)
        props, notes = plan(s, Memory())[:2]
        return [p.action for p in props if p.action.get("type") == "engrave_project"], [n for n in notes if "stay rough" in n]
    asked, notes = run(48)
    assert not asked and notes, (asked, notes)
    assert run(48, timed_out=True)[0] == [{"type": "engrave_project", "project_id": 93}]


@test("drinks: no ask for other plants when every waiting brew is begun or named (20 of 42 asks refused); an older bridge asked as before")
def _():
    import planner_booze as B
    T = borrow("test_111_crafts_table")
    s = T.rep()
    s["farms_watch"].update(brew_waiting=2, barrels_free=0, barrels_away=21)
    ask = lambda **k: [p.action for p in T.run(B.kinds_rule, dict(s, farms_kitchen=dict(s["farms_kitchen"], **k)), T.ctx(T.mem()))[0]]  # noqa: E731
    want = [{"type": "farms_brew_kinds", "all": True}]
    assert ask() == want and ask(brew_open={"some": 0, "all": 3}) == want
    assert ask(brew_open={"some": 2, "all": 0}) == []


@test("felling marks: a tree in a cavern or one marked to bring somebody down is no far mark to lift; an older bridge's count still read")
def _():
    TT = borrow("test_1091_tree_irritation")
    asked = lambda **w: [x.action for x in TT.run(TT.state(wood=w, v=2), TT.memory())[0] if x.rule == "tree_far"]  # noqa: E731
    assert asked(far_open=1, far_lift=0) == [] and asked(far_open=3, far_lift=2) == [{"type": "tree_far"}] == asked(far_open=1)


@test("lua: the wood report's far_lift counts a far surface mark nobody is at; a tree being cut, one a dwarf is up in don't count")
def _():
    need_lua()
    TW = borrow("test_106_wood")
    lua, env, w, feat = TW.fort()[:4]
    lua.execute("""local env, src = ...
      local old, e = env.reqscript, setmetatable({}, {__index = env})
      assert(load(src, 'ai-feat-tree', 't', e))()
      env.reqscript = function(n) if n == 'ai-feat-tree' then return e end return old(n) end""", env, (ROOT / "lua" / "ai-feat-tree.lua").read_text(encoding="utf-8"))
    a = w.dwarf(1, lua.table_from([]))
    TW.tree(lua, w, 200), TW.tree(lua, w, 210), TW.tree(lua, w, 220)
    w.job(200, 5, None), w.job(220, 5, None)
    b = w.dwarf(2, lua.table_from([]))
    b.pos = lua.eval("{x = 221, y = 5, z = 12}")
    w.job(210, 5, a)
    r = feat.report()
    assert (r.far_open, r.far_lift) == (3, 1), dict(r)


@test("lua: how many brews could be named is told, and the ask names just as many; then none, and a refusal has the count read again")
def _():
    need_lua()
    TS = borrow("test_1091_society")
    lua, w = TS.farm_world()
    b = w.still(4)
    for i in range(1, 5):
        b.jobs[i].items, b.jobs[i].flags = lua.table(), lua.table()
        b.jobs[i].job_items = lua.eval("{elements = {{has_material_reaction_product = 'DRINK_MAT', mat_type = -1, mat_index = -1}}}")
    mk = lua.eval("function(k, n) return {mat_type = 419, mat_index = k, flags = {}, pos = {x = 113, y = 143, z = 169}, "
                  "id = 1, getStackSize = function() return n end} end")
    w.env.df["global"].world["items"].other.PLANT = lua.table_from([mk(1, 500), mk(1, 500)] + [mk(4, 5) for _ in range(3)])
    w.env.df["global"].world["items"].other.DRINK = lua.table()
    old = w.env.reqscript
    w.env.reqscript = lua.eval("""function(old) return function(n)
        if n ~= 'ai-bridge' then return old(n) end
        return {kitchen_holds_load = function() return {} end, cheap_cook_kinds = function() return {}, 0 end}
      end end""")(old)
    TS.links(lua, w, b)
    told = lambda: dict(w.feat.kitchen_report().brew_open)  # noqa: E731
    assert told() == {"some": 2, "all": 3}, told()                  # four wait, three stacks of radishes
    r = w.feat.brew_kinds(lua.table_from({"all": True}))
    assert r.ok and r.named == 3 and told() == {"some": 0, "all": 0}, (dict(r), told())
    r = w.feat.brew_kinds(lua.table_from({"all": True}))
    assert r.ok is False and list(r.stale.values()) == ["farms_kitchen"]


@test("the refuge's scene: a beast the soldiers kill before the bridge is up is followed by another, eight at most")
def _():
    need_lua()
    BS = borrow("test_111_bench_scenes")
    s = BS.Scene()
    lua = s.g.lua
    s.W.g.world.raws.creatures = lua.eval("{all = {{creature_id = 'MINOTAUR'}}}")
    s.W.T.put_beast = lua.eval("function(W) return function(race, p) W.next = W.next + 1; W.unit(W.next, p.x, {race = 2}); return {ok = true, race = race, units = {W.next}} end end")(s.W)
    for x in range(1, 50):
        s.W.gt.GATES.inside[x] = True
    row = {"kind": "refuge", "state": "ready", "linked": True, "up": False, "drink": 99, "meals": 99, "hiders": 8, "inside": 0, "in_use": True,
           "box": {"x1": 1, "x2": 4, "y1": 1, "y2": 9, "z": 10}, "mouth": {"x": 5, "y": 5, "z": 10}}
    work = s.g.to([row])
    s.X.works = work
    first = s.ask("refuge")["units"][0]
    s.W.run(100)
    s.W.dead[first] = True
    s.W.run(50)
    t = s.told()["scene"]
    assert t["beasts"] == 2 and "gone_at" not in t, t
    work[1].inside = 7
    s.W.run(100)
    assert s.told()["scene"]["inside_at"]
    s.W.dead[first + 1] = True                      # inside, its bridge not up yet
    s.W.run(50)
    third = s.W.units[first + 2]
    assert s.told()["scene"]["beasts"] == 3 and 32 <= third.pos.x < 50, third.pos.x
    work[1].up = True
    s.W.run(100)
    s.W.dead[first + 2] = True
    s.W.run(50)
    t = s.told()["scene"]
    assert "gone_at" not in t and t["beasts"] == 4 and not s.told().get("error"), "(refscene) the bridge is watched for four days: a danger is there all the time"


@test("lua: a soldier taken out of a squad: the kept needs report is forgotten, and the brain is told nothing narrower than before")
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-bridge.lua").read_text(encoding="utf-8")
    a = src.index("    if result.ok == true and not action.dry_run then\n        for _, name in ipairs(CACHE_INVALIDATES")
    b = src.index("    -- (0.104.141) a refusal that says", a)
    sect = (ROOT / "lua" / "ai-bridge-sections.lua").read_text(encoding="utf-8")
    c = sect.index("CACHE_FORGETS = {")
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute("CACHE_INVALIDATES = {}; SECTION_CACHE = {needs = 1, homes = 1}\n" + sect[c:sect.index("\n", c)]
                + "\nfunction run(action, result)\n" + src[a:b] + "    return result end")
    G = lua.globals()
    G.run(lua.table_from({"type": "stress_release"}), lua.table_from({"ok": False}))
    G.run(lua.table_from({"type": "stress_release", "dry_run": True}), lua.table_from({"ok": True}))
    assert G.SECTION_CACHE.needs == 1
    r = G.run(lua.table_from({"type": "stress_release"}), lua.table_from({"ok": True}))
    assert G.SECTION_CACHE.needs is None and G.SECTION_CACHE.homes == 1 and r.invalidates is None


if __name__ == "__main__":
    finish()
