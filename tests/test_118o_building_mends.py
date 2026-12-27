"""(0.118o) What the outside readers found in the joined 0.118, building.

    python tests/test_118o_building_mends.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tests")]
from harness import finish, test  # noqa: E402

sys.argv = sys.argv[:1]


def quiet(name):
    """A test file's helpers, its own tests not run."""
    import importlib
    import harness
    kept = harness.test, harness.make_test, harness.finish
    harness.test, harness.make_test, harness.finish = (lambda *_a, **_k: (lambda f: f)), (lambda **_k: (lambda *_a, **_k: (lambda f: f))), (lambda *_a: None)
    try:
        return importlib.import_module(name)
    finally:
        harness.test, harness.make_test, harness.finish = kept


W0 = quiet("test_waterworks")


@test("a first digging refused at one level: the levels marked above it are let go, nothing under it or of another segment")
def _():
    env, W = W0.magma_world()
    W0.step(env, "magma", shop="MagmaForge")
    p = W.saved["ai-overseer/waterworks"].works["magma:MagmaForge"].plan
    zs = sorted({c.z for c in p.dig.values()}, reverse=True)
    assert len(zs) > 3, zs
    bad = zs[2]
    old, gone, marked = env.designate, [], []

    def designate(cells, z, mode, joined=None):
        if mode == "dig" and z == bad:
            return False
        marked.append(z)
        return old(cells, z, mode)
    env.designate = designate
    env.undesignate = lambda cells: gone.extend(c.z for c in cells.values()) or len(gone)
    env.dig_refused_at = lambda cells, z: (W0.T(x=1, y=1, z=z), "stone refused", False)
    r = W0.step(env, "magma", shop="MagmaForge")
    assert r.ok is False and "would not designate" in r.error, dict(r)
    assert set(marked) == set(zs[:2]) and set(gone) == set(marked), (marked, gone, bad)
    # the ground changed: planned anew, the same marks let go; a later segment's tiles are not touched
    gone.clear()
    n = len(p.dig)
    p.dig[n].z = zs[0] + 5                              # (a tile of the second segment, higher up)
    p.stages = W0.L(W0.L(1, n - 1), W0.L(n, n))
    env.dig_refused_at = lambda cells, z: (W0.T(x=1, y=1, z=z), "no rock any more", True)
    r = W0.step(env, "magma", shop="MagmaForge")
    assert r.afresh and r.stage == "planned" and set(gone) == set(zs[:2]), (dict(r), gone)


@test("a save at 'linking' with the link made and the hatch locked by an older bridge: opened for the one below, locked behind him")
def _():
    env, W = W0.magma_world()
    freed = []
    for _i in range(2):
        W0.step(env, "magma", shop="MagmaForge")
    p = W.saved["ai-overseer/waterworks"].works["magma:MagmaForge"].plan
    W.dig_all(p.dig)
    W0.step(env, "magma", shop="MagmaForge")
    W.build_all()
    assert W0.step(env, "magma", shop="MagmaForge").stage == "linking"
    env.unlock_hatch = freed.append
    home, W.citizens = W.citizens, W0.L(W0.T(x=p.gate.x, y=p.gate.y, z=p.gate.z))
    r = W0.step(env, "magma", shop="MagmaForge")
    assert r.waiting and "under its hatch" in r.error and len(freed) == 1 and W.locked is None, (dict(r), freed)
    W.citizens = home
    assert W0.step(env, "magma", shop="MagmaForge").stage == "filling" and W.locked == freed[0]


@test("a small fort's crew: one of four to six hands, bedrooms or not, also before its still and kitchen; two of seven")
def _():
    C = quiet("test_118h_beds2_crew")
    for adults, most in ((4, 1), (5, 1), (6, 2), (7, 2)):
        s = C.city(1, adults=adults)
        s["buildings"] = {"workshops": {}}
        s["homes"]["rooms_wanted"] = 0
        plain = C.F.size(s, C.CFG, 1)
        s["homes"]["rooms_wanted"] = 7
        got = C.F.size(s, C.CFG, 1)
        assert got == most and (adults >= 7 or got == plain), (adults, plain, got)


@test("a large surface pool grown small since the survey is measured again: no plan; still large: a plan")
def _():
    P = quiet("test_118_water_pool")
    p, why, valid = P.plan(False, wide=12)
    assert p and p.source == "surface pool" and p.extent >= 100 and valid is True, (why, valid)
    P.T.BL.execute("""local W, keep = ...
        for y = 52, 68 do for x = 88, 99 do
          if not (x == keep.x and y == keep.y) then W.set(x, y, 81, {shape = 'FLOOR', material = 'POOL', liquid = false, depth = 0, outside = true}) end
        end end""", P.T.BW, p.water)
    P.T.B.CISTERN_POOL = False
    ok, why = P.T.B.cistern_plan_valid(p)
    assert ok is False and "no longer holds" in why, why


@test("the cavern way's watcher: the first look after 20 ticks, not after 100")
def _():
    src = (ROOT / "lua" / "ai-cavern-way.lua").read_text(encoding="utf-8")
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    body = src[src.index("function watch_start()"):]
    body = body[:body.index("\nend\n") + 5]
    due = lua.execute("""local src = ...
        local e = {SOON_TICKS = 20, WATCH_TICKS = 100, CW_WATCH = {}, watch_alive = function() return false end}
        e.dfhack = {timeout = function(n) e.due = n return 1 end}
        assert(load(src, 'w', 't', e))()
        e.watch_start()
        return e.due""", body)
    assert due == 20, due


@test("a lever's look: how many can walk to both ends, not only to each")
def _():
    F = quiet("test_118g_lever_first")
    for cut, both in ((True, 0), (False, 2)):
        lua, G, D, E = F.fort()
        lua.execute("""local D, E, cut = ...
            E.link_lever(7, 8, false)
            local j = E.lever.jobs[1]
            j.posting_index = 1
            j.general_refs = {{getType = function() return 2 end, getBuilding = function() return {centerx = 20, centery = 20, z = 5} end}}
            D.dfhack = {maps = {getWalkableGroup = function(p) return p.z == 5 and (cut and 4 or 1) or 1 end}}
            D.reqscript('ai-util').citizens = function() return {{pos = {x = 3, y = 1, z = 9}}, {pos = {x = 3, y = 2, z = 9}}, cut and {pos = {x = 20, y = 21, z = 5}} or nil} end""", D, E, cut)
        r = D.lever_look(7)
        assert r.reach == 2 and r.target == (1 if cut else 2) and r.both == both, dict(r)


@test("the gallery takes no squad from the shelter's choke while another danger can reach the dwarves, idle before or at its post")
def _():
    K = quiet("test_118g_fight_gallery")
    Proposal = K.Proposal
    other = [{"id": 7, "can_reach_dwarves": True}]

    def hide():
        return Proposal("shelter_squads", {"type": "shelter_squads", "squads": [192, 200], "station": {"x": 1, "y": 1, "z": 1}}, "hide", 0)
    there = {**K.BOWS, "stationed": K.POST, "sheltering": True, "ai_orders": 1, "orders": 1}
    for squad in (K.BOWS, there):
        got, _n = K.ask(squad, [hide()], other)
        assert not K.posted(got) and [a["squads"] for _r, a in got if a["type"] == "shelter_squads"] == [[192, 200]], got
        got, _n = K.ask(squad, [hide()], [{"id": 19719, "can_reach_dwarves": True}])
        assert [a["squads"] for _r, a in got if a["type"] == "shelter_squads"] == [[192]], got


if __name__ == "__main__":
    finish()
