"""(0.114, second round) The scene of the way left open, the siege's measure, what guards the fort, a save, the worker count.

    python tests/test_114_round2_scenes.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
for d in ("tests", "brain"):
    sys.path.insert(0, str(ROOT / d))
from harness import finish, need_lua, test  # noqa: E402

DAY = 1200


def runtime():
    need_lua()
    from lupa.lua53 import LuaRuntime
    return LuaRuntime(unpack_returned_tuples=True)


@test("the worker count: the burrow's members unread is no fort where everybody can work")
def _():
    src = (ROOT / "lua/ai-bridge-report.lua").read_text(encoding="utf-8")
    body = re.search(r"^function get_dwarves\(.*?^end$", src, re.S | re.M).group(0)
    rt = runtime()
    rt.execute("""
      STRESS_LABELS, CRAFT_SKILLS = {[3] = 'fine'}, {}
      txt, inc = tostring, function(t, k) t[k] = (t[k] or 0) + 1 end
      df = {job_type = {Rest = 1}, job_skill = {}}
      dfhack = {units = {isChild = function() return false end, isBaby = function() return false end, getStressCategory = function() return 3 end,
        getProfessionName = function() return 'x' end}}
      local function U(id) return {id = id, military = {squad_id = -1}, job = {}, health = {flags = {}}, social_activities = {}, status = {current_soul = {skills = {}}}} end
      report_citizens = function() return {U(1), U(2), U(3)} end
      reqscript = function(n)
        if n == 'ai-labor' then return {rec_member_ids = function() error('no save') end, idle_excuse = function() return nil end} end
        error('none') end""")
    rt.execute(body)
    d = rt.eval("(get_dwarves())")
    assert d["off_work"] is None and d["work_capable"] is None and d["adults"] == 3
    from planner_workforce import count
    c = count({"dwarves": {"adults": 60, "in_squads": 20}, "society": {"recreation": {"members": 7}}, "taverns": {"study": {"n": 2}}})
    assert c["off"]["burrow"] == 7 and c["off"]["study"] == 2, c


@test("more than twelve guarding pieces: those nobody came to in three days make room for the thirteenth")
def _():
    import planner_guard_first as GF
    piece = lambda i, kind="WeaponTrap": {"kind": kind, "id": i, "cause": "idle", "held": False, "days": 40 - i}      # noqa: E731
    m = SimpleNamespace(ext={})

    def ask(rows, day):
        out = []
        mine = GF.built_rule({}, SimpleNamespace(cfg={}, memory=m, now=day * DAY), rows, set(), out)
        assert mine == {r["id"] for r in rows}
        for p in out:
            GF.record(p.action, {"ok": True, "ids": p.action["ids"]}, m, day * DAY)
        return out[0].action["ids"] if out else None
    rows = [piece(i) for i in range(1, 14)]
    assert ask(rows, 100) == list(range(1, 13)) and ask(rows, 101) is None
    assert ask(rows, 103) == [13, *range(1, 12)]
    m.ext.clear()
    assert ask(rows[:12], 100) == list(range(1, 13)) and ask(rows[:12], 103) is None, "twelve or fewer: as before"
    m.ext.clear()
    assert ask(rows, 100) and ask([*rows, piece(20, "Bridge")], 101)[0] == 20, "a gate's bridge still goes before the traps"


@test("a save: one answer that failed in the waiting does not send the next cycle into it")
def _():
    import dfhack
    import save_wait
    src = (ROOT / "tests/test_114_speed_save.py").read_text(encoding="utf-8")
    env: dict = {"__name__": "borrowed", "__file__": str(ROOT / "tests/test_114_speed_save.py")}
    exec(compile(src[:src.index("\n@test(")], "speed_save", "exec"), env)  # noqa: S102
    real, broke, again = save_wait.wait_out, [], []

    def once(bridge, *a, **k):
        if len(broke) < 1:
            broke.append(1)
            return "broke"
        again.append(real(bridge, *a, **k))
        return again[-1]
    assert issubclass(dfhack.NoAnswer, dfhack.DFHackError)
    save_wait.wait_out = once
    try:
        _asked, _said, _hands, cycles = env["play"](120, [(35.0, 62.0)], seen=99.0)
    finally:
        save_wait.wait_out = real
    assert broke and again == ["over"], again
    assert not [c for c in cycles if 35 <= c < 62] and [c for c in cycles if c >= 62], cycles


# --- the scene of the way left open -------------------------------------------------------------------------------

def scene():
    import test_114_mend_scenes as M
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua/ai-scenario-scenes.lua").read_text(encoding="utf-8")
    part = src[src.index("WAY_HOLD, WAY_MAX ="):src.index("-- --- the water reserve")]
    sim = M.SIM.replace("df = {unit = {find = function() end}},",
                        "df = {unit = {find = function() return S.units[1] end}}, dfhack = {units = {getCitizens = function() return S.folk or error('unread') end}},")
    assert sim != M.SIM
    lua = LuaRuntime(unpack_returned_tuples=True)
    S = lua.execute(sim, part)
    S.folk = lua.table()
    S.start()
    return S, lua


@test("the way left open: one of the fort's own before the bridge is written down with his number, unread is said")
def _():
    S, lua = scene()
    S.unit(5)
    man = lua.eval("{id = 77, pos = {x = 9, y = 0, z = 0}}")
    S.folk = lua.table(man)
    S.open = True
    S.beat(100)
    assert S.scene.own_at is None and not S.scene.own_unread
    man.pos.x = 5
    S.beat(125)
    man.pos.x = 9
    S.beat(150)
    assert (S.scene.own_at, S.scene.own_id) == (125, 77)
    S.folk = None
    S.beat(175)
    assert S.scene.own_unread is True


@test("caught in a cage: only one before the bridge, after the way was open, is a proof of it; carried off later, still one")
def _():
    for x, opened, want in ((5, True, 1), (30, True, None), (30, False, None)):
        S, _lua = scene()
        u = S.unit(x)
        S.open = opened
        S.beat(100)
        u.flags1.caged = True
        S.beat(125)
        u.pos.x = 5
        S.beat(150)
        assert (S.scene.caught, S.scene.caught_way) == (1, want), (x, opened, S.scene.caught_way)


@test("the scene's judge: one of ours before the bridge fails it; a cage elsewhere proves nothing; the unread is void")
def _():
    import scenario_scenes as SC
    from scenario_defs import SCENARIOS
    rule = SCENARIOS["siege_way"]["rule"]
    t = lambda d: int(d * DAY)      # noqa: E731
    good = {"kind": "way", "came": 8, "shut_at": t(0.4), "up_at": t(0.5), "way_at": t(0.6), "before_most": 4, "caught": 2, "gone_at": t(3), "down_at": t(3.2), "cut": 0}

    def judge(**s):
        tr = SimpleNamespace(last={"scene": {"scene": {**good, **s}}}, now=t(5), start=0, deaths=[], rule={},
                             day=lambda x=None: (t(5) if x is None else x) / DAY, lost=lambda: False)
        return SC.KINDS["siege_way"](tr, rule, False)
    assert judge()[0] == "pass"
    v = judge(own_at=t(1), own_id=77)
    assert v[0] == "fail" and "77" in v[1][0], v
    assert judge(own_unread=True)[0] == "void"
    assert judge(before_most=0)[0] == "void" and judge(before_most=0, caught_way=1)[0] == "pass"


# --- the real siege's measure -------------------------------------------------------------------------------------

@test("the measure: a tile that can't be read is no hole; shut floodgates, bars and locked doors are shut, a door merely closed is not")
def _():
    src = (ROOT / "lua/ai-scenario-siege.lua").read_text(encoding="utf-8")
    part = src[src.index("CUTS_MAX, PLANS_MAX"):src.index("local function look(run)")]
    rt = runtime()
    rt.execute("""
        MAP, B = {['1,0,0'] = 'WALL'}, nil
        function xyz2pos(x, y, z) return {x = x, y = y, z = z} end
        dfhack = {maps = {getTileType = function(x, y, z) return MAP[x .. ',' .. y .. ',' .. z] end},
                  buildings = {findAtTile = function(p) return p.x == 5 and p.z == 1 and B or nil end}}
        df = {tiletype = {attrs = {WALL = {shape = 'WALL', material = 'STONE'}, FLOOR = {shape = 'FLOOR', material = 'STONE'}}},
              tiletype_shape = {WALL = 'WALL', FLOOR = 'FLOOR'}, tiletype_material = {STONE = 'STONE'}, building_type = setmetatable({}, {__index = function(_, k) return k end})}
        local function vec(t) return setmetatable({}, {__index = function(_, i) return t[i + 1] end, __len = function() return #t end}) end
        local function strict(t) return setmetatable(t, {__index = function(_, k) error('no field ' .. tostring(k)) end}) end
        function put(kind, f)      -- a field that is not the kind's own throws, as in the game
            B = strict({[(kind == 'Door' or kind == 'Hatch') and 'door_flags' or 'gate_flags'] = strict(f), getType = function() return kind end})
        end
        VEC = vec""")
    rt.execute(part + """
        function run(xs, zs)
            local ys = {} for i in ipairs(xs) do ys[i] = 0 end
            local r = {}
            note_cuts(r, {next_dig_progress_ind = 0, next_cage_spring_ind = 0, plan = {{path = {x = VEC(xs), y = VEC(ys), z = VEC(zs)}}}}, 7)
            return (next(r.meets))
        end
        function flat() return run({4, 5, 6}, {1, 1, 1}) end
        function down() return run({4, 5, 5}, {1, 1, 0}) end
        function cut()
            local v, r = {next_dig_progress_ind = 1, dig_progress = VEC{1}, dig_progress_x = VEC{1}, dig_progress_y = VEC{0}, dig_progress_z = VEC{0},
                          next_cage_spring_ind = 0, plan = {}}, {}
            note_cuts(r, v, 100)
            MAP['1,0,0'] = nil; note_cuts(r, v, 200)
            local unread = r.cuts[1].open_at
            MAP['1,0,0'] = 'FLOOR'; note_cuts(r, v, 300)
            return unread, r.cuts[1].open_at
        end""")
    g = rt.globals()
    assert g.cut() == (None, 300), g.cut()
    at = " x5 y0 z1"
    for kind, word in (("Floodgate", "floodgate"), ("GrateWall", "wall grate"), ("BarsVertical", "bars")):
        g.put(kind, rt.table(closed=True))
        assert g.flat() == word + at, (kind, g.flat())
        g.put(kind, rt.table(closed=False))
        assert g.flat() is None
    for kind, word in (("GrateFloor", "floor grate"), ("BarsFloor", "floor bars")):
        g.put(kind, rt.table(closed=True))
        assert g.flat() is None and g.down() == word + at, "over it they walk; through it they don't"
    for closed, lock, lever, want in ((True, True, False, True), (True, False, True, True), (True, False, False, False), (False, True, False, False)):
        g.put("Door", rt.table(closed=closed, forbidden=lock, operated_by_mechanisms=lever))
        assert g.flat() == ("door" + at if want else None), (closed, lock, lever)
        g.put("Hatch", rt.table(closed=closed, forbidden=lock, operated_by_mechanisms=lever))
        assert g.down() == ("hatch" + at if want else None) and g.flat() is None


@test("the army's measures use the floor of the fort's own type: 50 of 100 outside the squads is short in a garden fort")
def _():
    from effects import army_1_8 as E
    m = {x["name"]: x["read"] for x in E.MEASURES}
    fort = lambda **t: {"dwarves": {"adults": 100}, "military": {"squads": [{"id": 1, "members": 50}]}, "settings": {"traits": t}}      # noqa: E731
    over, past = (next(v for k, v in m.items() if w in k) for w in ("outside the squads", "past the workers"))
    garden, war = fort(militarism=-70), fort(militarism=130)
    assert over(garden) < 0 < past(garden) and past(war) == 0 < over(war), (over(garden), past(garden), over(war), past(war))
    assert over({}) is None


if __name__ == "__main__":
    finish()
