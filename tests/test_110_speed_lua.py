"""(0.110, 2.7) The report's dear walks made cheaper: the marks counted by level, the job list only for an idle miner, the
gear every second day, one look at the units for all wells.

    python tests/test_110_speed_lua.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402


def text(name):
    return (ROOT / "lua" / name).read_text(encoding="utf-8")


def cut(src, a, b):
    return src[src.index(a):src.index(b, src.index(a))]


def lua():
    need_lua()
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True)


@test("the marks: the whole map walked once, then the dwarves' levels and the marked ones; anew when a level is new")
def _():
    L = lua()
    L.execute("""
      NOW, CITS, ASKED = 1000, {{pos = {z = 50}}, {pos = {z = 60}}}, 0
      U = {abs_tick = function() return NOW end, fort_id = function() return 'f' end}
      function report_citizens() return CITS end
      function shape_of() return 0 end
      NONE = setmetatable({}, {__index = function() return {dig = 0} end})
      local function block(z, n)
        local flags = setmetatable({}, {__index = function(_, k) ASKED = ASKED + 1; return n > 0 end})
        local col = setmetatable({}, {__index = function(_, y) return {dig = y < n and 1 or 0} end})
        return {map_pos = {z = z}, flags = flags, designation = setmetatable({}, {__index = function(_, x) return x == 0 and col or NONE end})}
      end
      BLOCKS = {}
      for z = 1, 150 do BLOCKS[z] = block(z, (z == 55 or z == 20) and 3 or 0) end
      function mark(z, n) BLOCKS[z] = block(z, n) end
      df = {tiletype_shape = {SHRUB = 9}, tile_dig_designation = {No = 0}, global = {world = {map = {map_blocks = BLOCKS}}}}
    """)
    L.execute(cut(text("ai-labor.lua"), "DESIG_WHOLE, DESIG", "local function details()").replace(
        "local function count_designations", "function count_designations"))

    def count():
        L.execute("ASKED = 0; D, G = count_designations(5000)")
        return L.eval("D"), L.eval("ASKED")
    assert count() == (6, 150)
    n, asked = count()
    assert n == 6 and asked == 22, asked                   # 45..65 and the marked level 20
    L.execute("mark(47, 2)")
    assert count()[0] == 8, "a new mark on the dwarves' levels: seen at once"
    L.execute("mark(100, 4); U.DIG_LEVELS = {[100] = true}")
    assert count() == (12, 150), "the AI marked a level nobody is on: the whole map once"
    assert count() == (12, 23)
    L.execute("CITS[1].pos.z = 30")
    assert count()[1] == 150
    L.execute("NOW = NOW + 7 * 1200")
    assert count()[1] == 150
    assert L.eval("(count_designations(5))") == 5


@test("the digging crew: the job list is walked for one who stands idle, else once a game day")
def _():
    import test_110_dig_crew as old
    src = Path(old.__file__).read_text(encoding="utf-8")
    assert "GAME.jobs" in text("ai-feat-dig_crew.lua") and src
    L = lua()
    L.execute("""
      T, WALKS = 5000, 0
      REC = {ids = {1, 2}, crew = {size = 2}}
      MEN = {[1] = {id = 1, job = {current_job = {job_type = 3}}, social_activities = {}},
             [2] = {id = 2, job = {current_job = {job_type = 3}}, social_activities = {}}}
      U = {site_get = function() return REC end, abs_tick = function() return T end}
      function reqscript() return U end
      df = {job_type = {[3] = 'Dig'}, global = {plotinfo = {alerts = {civ_alert_idx = 0}}}}
      dfhack = {units = {}, job = {}, maps = {}}
    """)
    L.execute(text("ai-feat-dig_crew.lua"))
    L.execute("""
      GAME.jobs = function() WALKS = WALKS + 1; return {{job = {}, x = 1, y = 1, z = 1, kind = 'Dig'}}, 7 end
      GAME.unit = function(id) return MEN[id] end
      GAME.halted = function() return false end
      GAME.pos = function() return 1, 1, 1 end
      GROUPS = 0
      GAME.group = function() GROUPS = GROUPS + 1; return 5 end
      GAME.pick = function() return true end
      GIVEN = 0
      GAME.give = function() GIVEN = GIVEN + 1; return true end
      for i = 1, 4 do look(); T = T + 300 end
    """)
    assert L.eval("WALKS") == 1 and L.eval("S.waiting") == 1 and L.eval("S.reach") == 1 and L.eval("S.smooth") == 7
    L.execute("look()")
    assert L.eval("WALKS") == 2
    L.execute("T = T + 10; MEN[2].job.current_job = nil; look()")
    assert L.eval("WALKS") == 3 and L.eval("GIVEN") == 1, "an idle one has his job at the same look as before"
    assert L.eval("#S.looks") == 6 and L.eval("S.looks[3].dig") == 2


@test("the gear: counted every second day while calm; at once with an alarm, orders, other soldiers or an action that touches it")
def _():
    L = lua()
    L.execute("""
      T, N = 10000, 0
      U = {abs_tick = function() return T end, fort_id = function() return 'f' end, REPORT_CTX = {}}
      df = {global = {plotinfo = {alerts = {civ_alert_idx = 0}}}}
      function gear_report() N = N + 1; if FAIL then error('x') end return {n = N} end
      OUT = {soldiers = 9, squads = {{ai_orders = 0}}}
    """)
    L.execute(cut(text("ai-military.lua"), "GEAR_KEEP = ", "function report(txt)"))

    def g(code=""):
        L.execute(code + " R = kept_gear(OUT)")
        return L.eval("R.n")
    assert [g(), g("T = T + 1300"), g("T = T + 1300")] == [1, 1, 2]
    assert g("gear_touched('work_order')") == 2 and g("gear_touched('assign_weapons')") == 3
    assert g("OUT.squads[1].ai_orders = 1") == 4 and g("") == 5
    assert g("OUT.squads[1].ai_orders = 0; df.global.plotinfo.alerts.civ_alert_idx = 1") == 6
    assert g("df.global.plotinfo.alerts.civ_alert_idx = 0; OUT.soldiers = 8") == 7
    assert g("gear_touched('x'); FAIL = true") is None
    assert g("FAIL = false") == 9, "a failed count is not kept"
    assert "gear_touched(action.type)" in text("ai-bridge.lua")


@test("(the review) the wells: with the reach switch off no unit is looked at; on, one walk a report for all shafts")
def _():
    L = lua()
    L.execute("""
      WALKS, CTX = 0, {}
      local memo = {}
      U = {report_memo = function(k, f) if not CTX then return f() end if CTX[k] == nil then CTX[k] = f() end return CTX[k] end}
      BUILDER = {SHAFT_WATCH_TICKS = 100}
      function reqscript(n) return n == 'ai-util' and U or BUILDER end
      local unit = {id = 1, race = 1, caste = 0, pos = {x = 5, y = 5, z = 2}, flags1 = {}}
      dfhack = {units = {isGreatDanger = function(u) WALKS = WALKS + 1; return true end, isActive = function() return true end,
                         isDead = function() return false end, getReadableName = function() return 'X' end},
                maps = {}, persistent = {getSiteData = function() return {on = true} end, saveSiteData = function() end}}
      df = {global = {world = {units = {active = {unit}}}}}
    """)
    L.execute(text("ai-shaft-reach.lua"))
    L.execute("W = {x = 5, y = 5, z = 20, hz = 10}")
    a = L.eval("verdict(W, false)")
    b = L.eval("verdict(W, false)")
    assert L.eval("WALKS") == 1 and a.great[1].d == b.great[1].d == 8 and a.clear is False
    L.execute("CTX = nil; verdict(W, false); verdict(W, false)")
    assert L.eval("WALKS") == 3, "outside a report each look is its own"
    L.execute("ON = false; WALKS = 0")
    assert L.eval("verdict(W, false)").on is False and L.eval("WALKS") == 0, "switched off no unit is looked at"


if __name__ == "__main__":
    finish()
