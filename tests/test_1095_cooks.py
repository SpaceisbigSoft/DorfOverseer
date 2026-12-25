"""(0.109.5) Repeats of the night of 24 Dec 2026, from the journals of forts A, B, C and F:
the kept cook asked for again and again (C 121 times: at rest in the recreation burrow, or his
cooking lost with DF's "specialist" mark), a healer of no skill called the best, a shaft's
unworked dig jobs never renewed (26 of 26 asks).

    python tests/test_1095_cooks.py
"""

from __future__ import annotations

import json

from harness import test, finish, need_lua, ROOT
import test_1094_haulers as H
import test_1071_loops as L71
import test_i5_bedrest as BR
import test_item33_labor_idle as I33
from test_r41_hauling import T, py, labors, HAULS

# journal lines, as written (names left out)
C_COOK = json.loads('{"time": "2026-12-24T09:17:49", "rule": "cook_staff", "action": {"type": "relieve_haulers", '
                    '"count": 1, "cooks": [17031]}}')            # asked again 9:18:26, 9:19:01, 9:19:36
C_REST = json.loads('{"time": "2026-12-24T09:17:37", "rule": "recreation", "result": {"added": ["Domas Dastotlogem"]}}')
C_HEALER = json.loads('{"time": "2026-12-24T02:47:20", "rule": "bed_rest", "result": {"action": "bed_rest", '
                      '"healer": {"skill": 0, "unit_id": 16782}, "kept": [], "ok": true, "sent": []}}')
DOMAS = C_COOK["action"]["cooks"][0]


def fort_c(rest=()):
    """fort A's details (every fort's), C's best cook (a tavern keeper) and a second one; DF as the
    journals show it: a labour no detail carries (cooking) is everybody's but the marked ones'."""
    lua, env, w, det = H.fort_a()
    lua.execute("""local env, W = ...
        env.df.unit_labor.COOK, env.df.unit_labor[60] = 60, 'COOK'
        env.df.unit_labor.BREWER, env.df.unit_labor[61] = 61, 'BREWER'
        env.REST = {}
        local was = W.recompute
        W.recompute = function(u)
            was(u)
            local free = not u.flags4.only_do_assigned_jobs
            u.status.labors[60], u.status.labors[61] = free, free
        end
        W.recompute_all = function() for _, u in ipairs(W.units) do W.recompute(u) end end
        env.dfhack.units.setAutomaticProfessions = W.recompute
        local req = env.reqscript
        env.reqscript = function(n)
            if n ~= 'ai-labor' then return req(n) end
            return {rec_member_ids = function() return env.REST end,
                    give_labor = function(u, tok) u.status.labors[env.df.unit_labor[tok]] = true; return true end}
        end""", env, w)
    for i in (DOMAS, 17806):
        w.unit(T(lua, {"id": i, "posts": [1]}))
    for i in rest:
        env.REST[i] = True
    w.recompute_all()
    return lua, env, w


def cook(env, i):
    return env.df.unit.find(i).status.labors[60] is True


@test("C's journal: the kept cook loses his hauling, not his cooking, when the work details change; no mark")
def _():
    need_lua()
    lua, env, w = fort_c()
    u = env.df.unit.find(DOMAS)
    r = py(env.relieve_cooks(T(lua, C_COOK["action"]["cooks"]), False, False))
    assert r["ok"] and len(r["cooks"]) == 1, r
    assert u.flags4.only_do_assigned_jobs is False and labors(env, u) == [] and cook(env, DOMAS)
    w.recompute_all()                                                 # narrow_detail: everyone worked out anew
    assert cook(env, DOMAS) and u.status.labors[61], "the mark cost him cooking and brewing"
    env.report()
    assert labors(env, u) == [] and cook(env, DOMAS)
    r = py(env.relieve_cooks(T(lua, []), True, False))
    assert r["ok"] and labors(env, u) == sorted(HAULS) and cook(env, DOMAS), r


@test("a save of 0.109.4: the AI's mark comes off, the labours it cost come back; one you marked yourself stays")
def _():
    need_lua()
    for back in (False, True):
        lua, env, w = fort_c()
        u, yours = env.df.unit.find(DOMAS), env.df.unit.find(17806)
        w.site["ai-overseer/hauling"] = T(lua, {"cooks": {str(DOMAS): True}, "relieved": {str(DOMAS): 5}})
        u.flags4.only_do_assigned_jobs = yours.flags4.only_do_assigned_jobs = True
        w.recompute_all()
        assert not cook(env, DOMAS)
        r = py(env.relieve_cooks(T(lua, [] if back else [DOMAS, 17806]), back, False))
        assert r["ok"], r
        st = w.site["ai-overseer/hauling"]
        assert u.flags4.only_do_assigned_jobs is False and cook(env, DOMAS) and u.status.labors[61]
        assert labors(env, u) == (sorted(HAULS) if back else [])
        assert st.relieved[str(DOMAS)] is None and st.yours[str(DOMAS)] is None
        assert yours.flags4.only_do_assigned_jobs is True


@test("C 9:17:37 and 9:17:49: a cook in the recreation burrow is left at rest, kept or dropped")
def _():
    need_lua()
    assert C_REST["time"] < C_COOK["time"]
    lua, env, w = fort_c(rest=(DOMAS,))
    u = env.df.unit.find(DOMAS)
    lua.execute("local u = ... ; for l in pairs(u.status.labors) do u.status.labors[l] = false end", u)
    r = py(env.relieve_cooks(T(lua, [DOMAS]), False, False))
    assert not r["ok"] and "recreation" in r["error"] and not cook(env, DOMAS), r
    r = py(env.relieve_cooks(T(lua, [DOMAS, 17806]), False, False))
    assert r["ok"] and len(r["cooks"]) == 1 and len(r["resting"]) == 1 and not cook(env, DOMAS), r
    w.site["ai-overseer/hauling"].cooks[str(DOMAS)] = True
    r = py(env.relieve_cooks(T(lua, [17806]), False, False))
    assert r["ok"] and labors(env, u) == [] and not cook(env, DOMAS), r


@test("hauling_relieve_on off gives back the others' hauling, not a kept cook's (no tug of war)")
def _():
    need_lua()
    lua, env, w = fort_c()
    env.relieve_cooks(T(lua, [DOMAS]), False, False)
    assert py(env.report())["haulers"].get("light") is None
    assert not py(env.relieve_haulers(2, True, False, None, False, True))["ok"]
    env.relieve_haulers(1, False, False)
    assert py(env.report())["haulers"]["light"] == 1
    assert py(env.relieve_haulers(2, True, False, None, False, True))["ok"]
    assert labors(env, env.df.unit.find(DOMAS)) == []


@test("the report's free cooks: none at rest, and one whose hauling is switched off doesn't haul")
def _():
    need_lua()
    lua, env, w = fort_c(rest=(17806,))
    src = (ROOT / "lua" / "ai-bridge-report-supplies.lua").read_text(encoding="utf-8")
    src = src[src.index("COOK_AWAY = COOK_AWAY"):src.index("-- (13c) Where the first citizen")]
    env.relieve_cooks(T(lua, [DOMAS]), False, False)
    w.recompute_all()                                                 # DF gave his hauling back since
    free, staffed = lua.eval("""function(env, src)
        env.report_citizens = function() return env.dfhack.units.getCitizens() end
        env.df.job_skill.COOK = 77
        env.dfhack.units.isAdult = function() return true end
        env.dfhack.units.isSane = function() return true end
        env.dfhack.units.getNominalSkill = function(u) return u.id == 17806 and 9 or u.id == 17031 and 6 or 0 end
        assert(load(src, 'free_cooks', 't', env))()
        return env.free_cooks()
    end""")(env, src)
    rows = py(free)
    assert [(x["id"], x["cook"], x["hauls"]) for x in rows] == [(DOMAS, True, False)], rows
    assert py(staffed) == [DOMAS]


@test("never without a cook: the only good cook at rest, the kitchens at his skill open to all at once; nobody asked for")
def _():
    s = I33.cook_fort([], kitchen_min=5, best=0, able=(0, 0, 0), staffed=(DOMAS,))
    props = I33.plan(s, I33.Memory())[0]
    assert [p.action["min_level"] for p in I33.by_rule(props, "good_cooks")] == [0]
    assert not I33.by_rule(props, "cook_staff")


@test("C 2:47:20: a healer of skill 0 is not called the best (he is still named); one with skill is")
def _():
    h = C_HEALER["result"]["healer"]
    bed = dict(BR.B_BED, ready_rediag=0, rediag_waiting=0, who=[], healthy_diagnosers=0,
               healer_candidate={"id": h["unit_id"], "skill": h["skill"]})
    got, notes = BR.run(dict(BR.B_INF, bed=bed))
    assert len(got) == 1 and "best" not in got[0].reason and "no skill" in got[0].reason, got
    assert any("no skill" in n for n in notes) and not any("best at it" in n for n in notes), notes
    got, _n = BR.run(dict(BR.B_INF, bed=dict(bed, healer_candidate={"id": 17801, "skill": 5})))
    assert "best at it" in got[0].reason, got


@test("F 8:49:45 and A 8:44:42: a shaft's channel and gallery under a job (DF clears the mark) are renewed; the well's "
      "own channel and a level held back are not")
def _():
    # F: "x136 y127 z150: DigChannel, no worker"; A: "x109 y136 z158: Dig, no worker": freed 0, renewed 0
    L71.need_lua()
    W, LUA, D37 = L71.W, L71.LUA, L71.D37
    tab = LUA.table_from
    for up, want in (([], 3), ([18], 2)):
        W.reset()
        g = D37.lua_setup()
        p = D37.level(dig_done="open")
        p["shaft"] = tab([19, 18, 17])
        p["shaft_stairs"] = tab([tab({"x": 51, "y": 51, "z": 18, "key": "i"})])
        p["gallery"] = tab([tab({"x": 59, "y": 50})])
        p["held"] = tab({"z": 17})
        p["up"] = tab({"zs": tab(up)})
        g.set_jobs(tab([D37.job(50, 50, 18), D37.job(51, 51, 18), D37.job(59, 50, 20), D37.job(50, 50, 20),
                        D37.job(50, 50, 17)]))
        kept, L71.B.job_tiles = L71.B.job_tiles, LUA.eval(
            "function() local o = {} for _, q in ipairs(JOBS) do o[q.pos.x .. ',' .. q.pos.y .. ',' .. q.pos.z] = q end "
            "return o end")                                                  # (the harness's knows no job list)
        try:
            r = L71.B.free_dig_jobs(1)
        finally:
            L71.B.job_tiles = kept
        assert r.ok and r.renewed == want, (up, dict(r))
        assert W.get(59, 50, 20).dig_text == "d" and W.get(51, 51, 18).dig_text == "i"
        if not up:
            assert W.get(50, 50, 18).dig_text == "h"


if __name__ == "__main__":
    finish()
