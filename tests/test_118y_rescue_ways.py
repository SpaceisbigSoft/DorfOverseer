"""(0.118y rescue) What the fourth reading found in the ways back from the caverns: the seal counted on a plug a dwarf was
taking down; ten great beasts in cages hid a loose one; a called-up dwarf fallen out of the recall's burrow was not put
back; a stair with more than thirty gaps never got its walls.

    python tests/test_118y_rescue_ways.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402


@test("lua: the seal calls the plug's removal off before it counts on the wall; it can't: not held; a dry look changes nothing")
def _():
    need_lua()
    import test_g1_cavern_plug as G1
    for how in ("ok", "stuck", "dry"):
        ST, L, w, plug, _hatch = G1.plug_world()
        T, py = ST.T, ST.py
        w.set(8, 10, 5, "WALL", T(L, {"material": "CONSTRUCTION"}))
        w.now = 10_000
        w.site[G1.SITE].plug = T(L, {"x": 8, "y": 10, "z": 5, "removing": w.now})
        jobs = L.table_from([T(L, {"job_type": "RemoveConstruction", "pos": {"x": 8, "y": 10, "z": 5}}),
                             T(L, {"job_type": "RemoveConstruction", "pos": {"x": 30, "y": 10, "z": 5}})])
        env = w.env
        env.df.job_type.RemoveConstruction = "RemoveConstruction"
        env.df["global"].world.jobs = T(L, {"list": {}})
        env.require = L.eval("function(list) return function() return {listpairs = function() local i = 0 return function() "
                             "i = i + 1 if list[i] then return i, list[i] end end end} end end")(jobs)
        mark = T(L, {"dig": 1})
        env.df.tile_dig_designation = T(L, {"No": 0})
        env.dfhack.maps = env.dfhack.maps or T(L, {})
        env.dfhack.maps.getTileFlags = lambda *a: mark
        env.dfhack.job = env.dfhack.job or T(L, {})
        env.dfhack.job.removeJob = L.eval("function(list, on) return function(j) if on then for i = #list, 1, -1 do "
                                          "if list[i] == j then table.remove(list, i) end end end return on end end")(jobs, how == "ok")
        r = py(plug.seal_plug(how == "dry", "all caverns"))
        if how == "ok":
            assert r["held"] == "plug" and len(jobs) == 1 and mark.dig == 0 and w.site[G1.SITE].plug.removing is None, r
        else:
            assert "being taken down" in r["unheld"] and len(jobs) == 2, (how, r)
        assert how != "dry" or (mark.dig == 1 and w.site[G1.SITE].plug.removing is not None)


@test("lua: ten great beasts in cages hide no loose one behind them")
def _():
    need_lua()
    import test_lure as TL
    lua, env, w = TL.world()
    lua.execute("""local env, W = ...
      for i = 1, 12 do W.units[i] = {id = i, fb = true, pos = {x = 5, y = 5, z = 40}, flags1 = {caged = true}} end
      W.units[13] = {id = 13, fb = true, pos = {x = 5, y = 5, z = 40}, flags1 = {}}""", env, w)
    got = TL.py(env.great_beasts())
    assert [b["id"] for b in got if not b.get("caged")] == [13] and len(got) == 11, got


@test("lua: a called-up dwarf found out of the recall's burrow is put into it again")
def _():
    need_lua()
    import test_fb_fixrecall as FR
    L, E, R = FR.fw.rig()
    FR._recalling(L, E)
    kib = next(u for u in E.dfhack.units.getCitizens(True).values() if u.id == 2)
    kib.burrows = L.table()
    E.G.recall.assigned[2] = None
    r = R.call_up(L.table_from([kib]), False)
    assert r.recallable == 1 and r.added == 0 and E.G.recall.assigned[2], dict(r)


@test("lua: more than thirty gaps round a stair want thirty stones, no more: the count stops there")
def _():
    need_lua()
    import test_106_caverns as TC
    L, w = TC.e_world()
    real = w.F.look

    def look(src):
        r = real(src)
        first = r.todo[1]
        for _i in range(40 - len(r.todo)):
            r.todo[len(r.todo) + 1] = first
        return r
    w.F.look = look
    assert TC.both(w.F.due())[0].what == "walls"          # (the rig's thirty stones are all the count ever says)
    w.stones = 29
    assert "stones" in TC.both(w.F.due())[1]


@test("brain: a cage pocket built for another beast is not taken for one that breaks its door: the next opening is; else as before")
def _():
    import test_lure as TL
    beast = {"id": 50, "name": "Ozkak", "kind": "forgotten beast", "cavern": True, "immune": False}
    rows = [TL.row("done", key="1,1,1", done={"how": "caught"}, beast_id=49, immune=False)]
    cands = [{"key": k, "x": 1, "y": 1, "z": 1, "fits": True, "length": 4} for k in ("1,1,1", "2,2,2")]

    def asked(**more):
        props, _n = TL.run(TL.lstate(rows, beasts=[{**beast, **more}], cands=cands))
        return [p.action["opening"] for p in props if p.rule == "lure_build"]
    assert asked(destroyer=True) == ["2,2,2"], asked(destroyer=True)
    assert asked(immune=True) == ["2,2,2"]
    assert asked(destroyer=False) == ["1,1,1"], asked(destroyer=False)


if __name__ == "__main__":
    finish()
