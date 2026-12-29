"""(0.119) A killer with a cell who is not in it (old fort A, 28 Dec 2026: Shorast, unit 17795). For most of two years his cell read "not
locked yet"; he had its burrow alone, with nothing in it, and drank only once past 50000, seven times over. The let-outs and the last
resort looked at locked cells alone; no hauler was ever given a load for a cell's pile (128 of each kind lost, none ever on DF's job
board); killer_cell was asked 156 times. Now he is out of the burrow at the levels of one locked in, set back at the last, set down in his
cell once the haulers had their day, and asked for less and less.

    python tests/test_119_n4_cell.py
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, make_test, need_lua  # noqa: E402
import test_i114_killer_cell as K  # noqa: E402
import test_114_refstore_watch as R  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

test = make_test()
DAY = 1200


def loose(door=True):
    """Given a cell, its pile made and empty; he walks the fort."""
    need_lua()
    lua, env, w = K.world()
    u = w.unit(K.T(lua, {"id": 3, "name": "Dent", "citizen": True, "pos": {"x": 10, "y": 10, "z": 100}, "flags1": {}, "counters": {"unconscious": 0}, "relationship_ids": {"Dragger": -1}}))
    w.bedrooms[1] = K.T(lua, {"id": 500, "x1": 20, "y1": 20, "x2": 22, "y2": 22, "z": 100, "assigned_unit_id": -1})
    d = w.door(K.T(lua, {"id": 600, "x": 23, "y": 21, "z": 100})) if door else None
    w.bed(20, 20, 100)
    env.reqscript = lua.eval("""function(env, w) local old = env.reqscript
        env.dfhack.units.teleport = function(u, p) if w.stuck then return false end u.pos = p; w.moves = (w.moves or 0) + 1 return true end
        env.df.job_type = {[9] = 'Rest'}
        w.fed = 0
        return function(n)
          if n == 'ai-health' then return {under_care = function() if w.care == 'broken' then error('x') end return w.care end}
          elseif n == 'ai-lurkers' then return {apart = function() return w.apart end, walled_ids = function() return {} end, tally = function() end} end
          if n == 'ai-status' then return {is_halted = function() return w.halted == true end} end
          if n == 'ai-feat-weres' then return {kept_ids = function() return {[3] = w.vault} end} end
          if n == 'ai-defence-audit' then return {fill = function() w.fed = w.fed + 1 return {made = 1, heading = 0} end} end
          if n == 'ai-threats' then return {load_state = function() return {cells = {}} end, drop_path = function() end,
              cell_spot = function(z) return {x = z.x1 + 1, y = z.y1 + 1, z = z.z} end} end
          return old(n) end end""")(env, w)
    K.cell(lua, env, [3])                             # placed
    K.cell(lua, env, [3])                             # its pile made
    return lua, env, w, u, d


def row(env):
    return K.py(env.report())["cells"][0]


def in_burrow(w):
    return any(b.units[3] for b in w.burrows.values() if str(b.name).startswith("AI killer cell"))


@test("lua: a cell given and he not in it: thirsty, he is let out of its burrow, with no brain asking, and taken back once he drank")
def _():
    lua, env, w, u, _d = loose()
    assert in_burrow(w) and env.fed_held() == 0
    u.counters2.thirst_timer = 21000
    assert env.fed_held() == 1 and not in_burrow(w), "he may drink anywhere"
    r = row(env)
    assert r["out"] is True and r["let_outs"] == 1 and r["idle"] is True, r
    u.counters2.thirst_timer = 100
    assert not row(env).get("idle")
    K.cell(lua, env, [3])
    assert in_burrow(w) and not row(env).get("out")


@test("lua: he drinks nowhere all the same, in a tantrum or in chains: set back before 50000, on record; the report does it too")
def _():
    lua, env, w, u, _d = loose()
    u.counters2.thirst_timer, u.counters2.hunger_timer = 45600, 60000
    lua.execute("local env, u = ...; env.df.soldier_mood_type = {[2] = 'Tantrum'}; u.counters = {soldier_mood = 2, unconscious = 0}", env, u)
    assert env.fed_held() == 1 and u.counters2.thirst_timer == 0 and u.counters2.hunger_timer == 60000
    r = row(env)
    assert r["fed"] == 1 and r["fed_last"]["thirst"] == 45600 and r["fed_last"]["locked"] is False and not r.get("out") and in_burrow(w), r
    u.counters2.hunger_timer = 72600
    row(env)
    assert u.counters2.hunger_timer == 0


@test("lua: he does not come: a day for the haulers, then he is set down in it and locked in at once; an empty pile makes it two")
def _():
    for drink in (True, False):
        lua, env, w, u, d = loose()
        if drink:
            w.contents[701] = lua.table_from([w.item(1, 20)])
        K.advance(env, 600)
        assert row(env)["idle"] is True and K.cell(lua, env, [3])["waiting"] == ["Dent"] and not w.moves
        K.advance(env, 700)
        assert bool(row(env).get("idle")) != drink
        r = K.cell(lua, env, [3])
        assert bool(r["locked"]) == drink, (drink, r)
        K.advance(env, 1200)
        if not drink:
            r = K.cell(lua, env, [3])
        assert r["locked"] == ["Dent"] and (u.pos.x, u.pos.y) == (21, 21) and d.door_flags.forbidden is True, r


@test("lua: no door, abed, or the move refused: he stays where he is, the asks come further and further apart")
def _():
    lua, env, w, u, _d = loose(door=False)
    K.advance(env, 5 * DAY)
    K.cell(lua, env, [3])
    assert not w.moves
    lua, env, w, u, _d = loose()
    u.job = K.T(lua, {"current_job": {"job_type": 9}})
    K.advance(env, 3 * DAY)
    assert K.cell(lua, env, [3])["move_error"] == "he lies in a bed" and not w.moves
    lua, env, w, u, d = loose()
    w.stuck = True
    asked = 0
    for _i in range(200):                             # a hundred days, a look each half day
        if not row(env).get("idle"):
            K.cell(lua, env, [3])
            asked += 1
        K.advance(env, DAY // 2)
    assert 10 <= asked <= 22, asked
    w.stuck = None
    u.pos = K.T(lua, {"x": 21, "y": 21, "z": 100})    # he comes by himself: at once
    assert not row(env).get("idle") and K.cell(lua, env, [3])["locked"] == ["Dent"] and d.door_flags.forbidden is True


@test("lua: his pile is open to the haulers while the cell is unlocked, not once it is locked nor with one raging in it; switched off: as before")
def _():
    lua, env, w, u, _d = loose()
    assert list(K.py(env.open_piles())) == [701]
    u.pos = K.T(lua, {"x": 21, "y": 21, "z": 100})
    u.race, u.enemy.normal_race = 1301, 1
    assert not K.py(env.open_piles())
    u.race, u.enemy.normal_race = 1, -1
    K.cell(lua, env, [3])
    assert not K.py(env.open_piles()) and row(env)["locked"] is True
    lua, env, w, u, _d = loose()
    env.cell(K.T(lua, {"units": [3], "sure": False}), False)
    u.counters2.thirst_timer = 48000
    assert env.fed_held() == 0 and not K.py(env.open_piles()) and u.counters2.thirst_timer == 48000 and not row(env).get("idle")


def rage(lua, env, u, on=True):
    lua.execute("local env, u, on = ...; env.df.soldier_mood_type = {[2] = 'Tantrum'}; u.counters.soldier_mood = on and 2 or 0", env, u, on)


@test("lua: raging, or a killing within the day: not let out of the burrow; one already out is taken back and locked in at once")
def _():
    for how in ("rage", "brain"):
        lua, env, w, u, d = loose()
        u.counters2.thirst_timer = 21000
        assert env.fed_held() == 1 and not in_burrow(w)
        if how == "rage":
            rage(lua, env, u)
        r = K.cell(lua, env, [3], urgent=[3])
        assert r["locked"] == ["Dent"] and in_burrow(w) and d.door_flags.forbidden is True and w.moves == 1, (how, r)
        u.counters2.thirst_timer = 45100
        assert env.fed_held() == 1 and u.counters2.thirst_timer == 0 and d.door_flags.forbidden is True
        row(env)
        assert d.door_flags.forbidden is True


@test("lua: unlocked, not calm and thirsty: he keeps the burrow until his thirst is set back at 45000")
def _():
    lua, env, w, u, _d = loose()
    rage(lua, env, u)
    u.counters2.thirst_timer = 30000
    assert env.fed_held() == 0 and in_burrow(w) and not row(env).get("out")
    u.counters2.thirst_timer = 45100
    assert env.fed_held() == 1 and u.counters2.thirst_timer == 0 and in_burrow(w)


@test("lua: no hauler and no load for one who killed within the day or rages, wherever he is; the switch read from the save first")
def _():
    lua, env, w, u, _d = loose()
    assert K.py(env.open_piles())
    w.stuck = True
    K.cell(lua, env, [3], urgent=[3])
    n = w.fed
    K.advance(env, 600)
    row(env)
    assert not K.py(env.open_piles()) and w.fed == n
    K.advance(env, DAY)
    row(env)
    assert K.py(env.open_piles()) and w.fed == n + 1
    w.halted = True
    K.advance(env, 600)
    row(env)
    assert w.fed == n + 1, "halted: nothing ordered"
    env.cell(K.T(lua, {"units": [3], "sure": False}), False)
    env.SURE = True                                   # a fresh load of the module
    assert not K.py(env.open_piles())


@test("lua: not asked, his loads are ordered anew all the same, waited for or out")
def _():
    lua, env, w, u, _d = loose()
    for out in (False, True):
        u.counters2.thirst_timer = 21000 if out else 0
        n = w.fed
        for _i in range(3):
            K.advance(env, 400)
            assert row(env)["idle"] is True
        assert w.fed == n + 3 and bool(row(env).get("out")) == out


@test("lua: a patient is not taken: in a hospital, unconscious, carried, not to be read, kept by the moon cells; one DF asks care for: after 28 days")
def _():
    def after(days, **kw):
        lua, env, w, u, _d = loose()
        for k, v in kw.items():
            if k == "unconscious":
                u.counters.unconscious = v
            elif k == "dragged":
                u.relationship_ids = K.T(lua, {"Dragger": 9})
            else:
                w[k] = v
        K.advance(env, days * DAY)
        return K.cell(lua, env, [3]), w
    for kw in ({"care": "hospital"}, {"unconscious": 50}, {"dragged": 1}, {"care": "broken"}, {"vault": True}, {"care": "asked"}):
        r, w = after(3, **kw)
        assert not w.moves and r["waiting"] == ["Dent"] and r["move_error"], (kw, r)
    assert not after(29, care="hospital")[1].moves and not after(29, care="treated")[1].moves
    for urgent in (None, [3]):                        # raging or not: a treatment asked for counts 28 days, then no more
        lua, env, w, _u, _d = loose()
        w.care = "asked"
        for day in range(32):
            K.advance(env, DAY)
            K.cell(lua, env, [3], urgent=urgent)
            assert bool(w.moves) == (day >= (28 if urgent else 29)), (day, urgent, w.moves)
    lua, env, w, u, _d = loose()
    K.advance(env, 3 * DAY)
    u.relationship_ids = None
    assert "could not be read" in K.cell(lua, env, [3])["move_error"] and not w.moves
    assert after(3)[1].moves == 1


@test("lua: a door that will not lock: he does not count as locked in, by himself or brought")
def _():
    for inside in (True, False):
        lua, env, w, u, d = loose()
        d.door_flags = lua.eval("setmetatable({}, {__index = {forbidden = false}, __newindex = function() error('held') end})")
        if inside:
            u.pos = K.T(lua, {"x": 21, "y": 21, "z": 100})
        else:
            K.advance(env, 3 * DAY)
        r = K.cell(lua, env, [3])
        assert not r["locked"] and "not lock" in r["move_error"] and not row(env).get("locked"), (inside, r)


@test("lua: brought in to an empty pile, his doors stay shut at the next asks; three days on they open for the haulers")
def _():
    lua, env, w, _u, d = loose()
    K.advance(env, 3 * DAY)
    assert K.cell(lua, env, [3])["locked"] == ["Dent"]
    K.advance(env, DAY)
    assert row(env)["restock_wait"] is True
    K.cell(lua, env, [3])
    assert d.door_flags.forbidden is True
    K.advance(env, 2 * DAY + 10)
    K.cell(lua, env, [3])
    assert d.door_flags.forbidden is False


@test("lua: the moment is wrong (a hauler in there): tried again the next day; days given keep running while he is out to drink; no pile is no drink")
def _():
    lua, env, w, u, _d = loose()
    other = w.unit(K.T(lua, {"id": 8, "name": "Urist", "citizen": True, "pos": {"x": 21, "y": 21, "z": 100}}))
    for _i in range(6):
        K.advance(env, DAY)
        K.cell(lua, env, [3])
    assert row(env)["move_error"] == "someone else is in the cell" and row(env)["idle"] is True
    other.pos = K.T(lua, {"x": 1, "y": 1, "z": 100})
    K.advance(env, DAY)
    assert not row(env).get("idle") and K.cell(lua, env, [3])["locked"] == ["Dent"]
    lua, env, w, u, _d = loose()
    u.counters2.thirst_timer = 21000
    env.fed_held()
    K.advance(env, 2 * DAY)
    u.counters2.thirst_timer = 0
    K.cell(lua, env, [3])                             # back in the burrow
    assert K.cell(lua, env, [3])["locked"] == ["Dent"], "no new two days"
    lua, env, w, u, _d = loose()
    w.piles[1], w.qf_refuse = None, True
    K.advance(env, DAY + 100)
    K.cell(lua, env, [3])
    assert not w.moves, "no pile: two days, as an empty one"


def killing(lua, env, w, ago):
    """Shot from the game's own incidents: he killed a citizen so many ticks ago."""
    w.unit(K.T(lua, {"id": 90, "name": "Victim", "citizen": True, "own": True, "is_dead": True, "civ_id": 10}))
    g = env.df["global"]
    w.incidents[len(list(w.incidents)) + 1] = K.T(lua, {"criminal": 3, "victim": 90, "death_cause": 7, "conflict_level": 6,
                                                        "event_year": g.cur_year, "event_time": g.cur_year_tick - ago})


@test("lua: ai-health's own word: in a hospital, a doctor at it, asked for, none; what can't be read is an error, no 'none'")
def _():
    import re
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua" / "ai-health.lua").read_text(encoding="utf-8")
    fn = re.search(r"\nfunction under_care\(u\).*?\nend\n", src, re.S).group(0)
    rq = re.search(r"\nlocal RQ = \{.*?\}", src, re.S).group(0)
    ask = LuaRuntime().execute("""local rq, fn = ...
        return function(case)
            local u = {id = 3, pos = {}, health = {flags = {rq_surgery = case == 'asked'}}}
            local job = {worker = case ~= 'nobody', ref = {unit_id = 3}}
            local env = setmetatable({}, {__index = _G})
            env.hospitals = function() return {[9] = true} end
            env.df = {general_ref_type = {UNIT_PATIENT = 1}, global = {world = {jobs = {list = {next = (case == 'treated' or case == 'nobody') and {item = job} or nil}}}}}
            env.dfhack = {buildings = {findCivzonesAt = function() if case == 'broken' then error('x') end return case == 'hospital' and {{id = 9}} or nil end},
                          job = {getGeneralRef = function(j) return j.ref end, getWorker = function(j) return j.worker or nil end}}
            assert(load(rq .. fn, 'h', 't', env))()
            local ok, v = pcall(env.under_care, u)
            return not ok and 'error' or v
        end""", rq, fn)
    got = {c: ask(c) for c in ("hospital", "treated", "nobody", "asked", "well", "broken")}
    assert got == {"hospital": "hospital", "treated": "treated", "nobody": None, "asked": "asked", "well": None, "broken": "error"}, got


@test("lua: a killing the incidents tell of, the brain silent: no let-out, no hauler, no load from that tick on; a day later as before")
def _():
    lua, env, w, u, _d = loose()
    K.advance(env, 1000)
    killing(lua, env, w, 10)
    u.counters2.thirst_timer = 21000
    assert env.fed_held() == 0 and in_burrow(w), "the watcher, before any report"
    lua, env, w, u, _d = loose()
    K.advance(env, 1000)
    n = w.fed
    killing(lua, env, w, 10)
    u.counters2.thirst_timer = 21000
    assert not row(env).get("out") and in_burrow(w) and w.fed == n
    assert not K.py(env.open_piles()) and list(K.py(env.danger_piles())) == [701]
    K.advance(env, DAY)
    assert row(env)["out"] is True and K.py(env.open_piles()) and not K.py(env.danger_piles())


@test("lua: a room with no door is never called locked; no other to go to: asked for less and less")
def _():
    lua, env, w, u, _d = loose(door=False)
    u.pos = K.T(lua, {"x": 21, "y": 21, "z": 100})
    r = K.cell(lua, env, [3])
    assert not r["locked"] and r["move_error"] == "it has no door" and not row(env).get("locked") and row(env)["idle"] is True, r


def second(lua, w, i):
    w.bedrooms[1 + i] = K.T(lua, {"id": 500 + i, "x1": 20 + 10 * i, "y1": 20, "x2": 22 + 10 * i, "y2": 22, "z": 100, "assigned_unit_id": -1})
    return w.door(K.T(lua, {"id": 600 + i, "x": 23 + 10 * i, "y": 21, "z": 100}))


@test("lua: locked, yet DF walks out of it, seen twice: another room; one look, or none to go to: he stays; two rooms in 28 days at most")
def _():
    lua, env, w, u, d = loose()
    w.apart = False
    u.pos = K.T(lua, {"x": 21, "y": 21, "z": 100})
    assert K.cell(lua, env, [3])["locked"] == ["Dent"]
    env.state().cells["3"].restock_end = 10 ** 9          # (no haulers in this one)
    lua.execute("local env = ...; env.larder_low = function() return false end", env)
    w.contents[701] = lua.table_from([w.item(1, 20), w.item(2, 5)])
    K.advance(env, 400)
    assert not row(env).get("leaks")
    K.advance(env, 700)
    assert not row(env).get("leaks"), "nowhere to go"
    second(lua, w, 1)
    assert row(env)["leaks"] is True
    w.apart = True
    assert not row(env).get("leaks"), "shut after all"
    w.apart = False
    row(env)
    K.cell(lua, env, [3])
    assert env.state().cells["3"].zone == 500, "one look"
    K.advance(env, 700)
    K.cell(lua, env, [3])
    assert env.state().cells["3"].zone == 501 and d.door_flags.forbidden is False
    second(lua, w, 2), second(lua, w, 3)
    zones = set()
    for _i in range(20):
        K.advance(env, 700)
        u.counters2.thirst_timer = 0
        z = env.state().cells["3"].zone
        u.pos = K.T(lua, {"x": 21 + 10 * (z - 500), "y": 21, "z": 100})
        K.cell(lua, env, [3])
        row(env)
        zones.add(z)
    assert len(zones) == 2, zones


@test("lua: an urgent one new to his cell is in it and locked in by the same action")
def _():
    lua, env, w, u, d = loose()
    env.state().cells["3"] = None
    K.cell(lua, env, [])
    d.door_flags.forbidden, u.pos = False, K.T(lua, {"x": 10, "y": 10, "z": 100})
    r = K.cell(lua, env, [3], urgent=[3])
    assert r["placed"] == ["Dent"] and r["locked"] == ["Dent"] and d.door_flags.forbidden is True, r


@test("bridge: the switch on again: the action without the word sets it back in the save; the brain asks once for it")
def _():
    import re
    lua, env, w, u, _d = loose()
    cat = (ROOT / "lua" / "ai-bridge-catalog.lua").read_text(encoding="utf-8")
    body = re.search(r"    killer_cell = function\(a\).*?\n    end,", cat, re.S).group(0)
    act = lua.eval("function(src, env) return assert(load('local reqscript, reject = ...; return {' .. src .. '}'))(function() return env end, error).killer_cell end")(body, env)
    act(K.T(lua, {"units": [3], "sure": False}))
    assert K.py(env.report())["sure_off"] is True
    act(K.T(lua, {"units": [3]}))
    assert not K.py(env.report()).get("sure_off")
    s = K.state([K.krow(5, "Dent", ago=5 * DAY)], cells=[K.empty_cell(5, locked=True, drink=5, food=5)])
    assert not K.run(s, Memory())[0]
    s["killers"]["sure_off"] = True
    cells = K.run(s, Memory())[0]
    assert cells and "sure" not in cells[0].action


@test("lua: a load under way to one who turns dangerous is called back, his hauler not blamed; not one that is another job by now")
def _():
    from lupa.lua53 import LuaRuntime
    for case in ("danger", "calm", "other"):
        need_lua()
        W = LuaRuntime(unpack_returned_tuples=True).execute("""local src = ...
            local W = (function(...) """ + R.SIM + """ end)(src)
            W.off, W.tired, W.danger = 0, 0, false
            W.M.dfhack.job.removeJob = function(j) W.off = W.off + 1
                for _, it in pairs(W.items) do if it.job == j then it.job, it.flags.in_job, it.holder = nil, nil, nil end end return true end
            W.M.GAME.open_cells = function() return {[1805] = true} end
            W.M.GAME.danger = function() return W.danger and {[1805] = true} or {} end
            W.M.GAME.tired = function() W.tired = W.tired + 1 end
            W.M.GAME.hands = function(rows) local out = {}
                for _, r in ipairs(rows) do W.items[r.it].job.worker = {name = 'Urist', id = 7}; out[r.id] = {id = 7, name = 'Urist'} end return out end
            return W""", (ROOT / "lua/ai-store-watch.lua").read_text(encoding="utf-8"))
        W.pile(1, "", 1, 30, 100)
        pile = W.pile(1805, "AI cell larder 17795", 20, 21, 80)
        b = W.item("BARREL", 1, 4, 100)
        W.item("DRINK", 25, 0, 0, b)
        W.M.ordered(pile, b, W.job(b, "StoreItemInStockpile", None, 20, 80), "DRINK", 25)
        W.run(100)
        if case == "other":
            W.job(b, "PrepareMeal", "Cook")
        W.danger = case != "calm"
        W.run(100)
        assert W.off == (1 if case == "danger" else 0), (case, W.off)
        if case == "danger":
            r = R.back(W.M.report())["rows"][0]
            assert r["lost_last"]["why"] == "called back" and W.tired == 0, r


@test("lua: the watch gives a cell's load to a hauler while the cell is open; a locked one's to nobody")
def _():
    from lupa.lua53 import LuaRuntime
    for is_open in (True, False):
        need_lua()
        W = LuaRuntime(unpack_returned_tuples=True).execute("""local src, open = ...
            local W = (function(...) """ + R.SIM + """ end)(src)
            W.got = 0
            W.M.GAME.open_cells = function() return open and {[1805] = true} or {} end
            W.M.GAME.hands = function(rows) W.got = W.got + #rows return {} end
            return W""", (ROOT / "lua/ai-store-watch.lua").read_text(encoding="utf-8"), is_open)
        W.pile(1, "", 1, 30, 100)
        pile = W.pile(1805, "AI cell larder 17795", 20, 21, 80)
        b = W.item("BARREL", 1, 4, 100)
        W.item("DRINK", 25, 0, 0, b)
        W.M.ordered(pile, b, W.job(b, "StoreItemInStockpile", None, 20, 80), "DRINK", 25)
        W.run(100)
        assert (W.got > 0) == is_open, (is_open, W.got)


def state(**cell):
    return K.state([K.krow(5, "Dent", ago=5 * DAY)], cells=[K.empty_cell(5, locked=False, **cell)])


@test("brain: one the cell action can do nothing for now is not asked about; the switch goes along")
def _():
    assert K.run(state(), Memory())[0]
    assert not K.run(state(idle=True), Memory())[0]
    assert not K.run(state(idle=True, out=True), Memory())[0]
    assert K.run(state(idle=True, door_free=True), Memory())[0], "a room with a door is free: he is moved"
    import planner_killers as PK
    props: list = []
    PK._killer_rule(state(), dict(PLANNER_CONFIG, cell_sure_on=False), props, [], Memory())
    assert props[0].action["sure"] is False


@test("brain: thirst set back by hand is said, each time once")
def _():
    m, fed = Memory(), {"tick": 77, "thirst": 47600, "hunger": 9, "locked": False}
    said = [n for _i in range(2) for n in K.run(state(fed=1, fed_last=fed), m)[1] if "set back to 0 directly" in n]
    assert len(said) == 1 and "thirst 47600" in said[0], said
    said = [n for n in K.run(state(fed=2, fed_last=dict(fed, tick=90)), m)[1] if "set back to 0 directly" in n]
    assert len(said) == 1


@test("brain: a prisoner with a cell of the AI's is not proposed for release (refused every cycle); the others are")
def _():
    from planner_society import _prisoner_water_rule
    s = {"justice": {"prisoners": [{"id": 5, "name": "Dent", "days": 30, "thirst": 26000}]}, "killers": {"list": [], "cells": [{"unit_id": 5}]}}
    props: list = []
    _prisoner_water_rule(s, dict(PLANNER_CONFIG), props, [])
    assert not props, props
    s["justice"]["prisoners"].append({"id": 6, "name": "Urist", "days": 30, "thirst": 26000})
    _prisoner_water_rule(s, dict(PLANNER_CONFIG), props, [])
    assert len(props) == 1 and "Urist" in props[0].reason and "Dent" not in props[0].reason, props


@test("brain: a cell's pile to which nothing comes is said once in 28 days, with the count; a day on which something came at once")
def _():
    import planner_store_watch as SW
    ctx, notes = types.SimpleNamespace(memory=types.SimpleNamespace(ext={}), cfg={}), []
    def day(n, **last):
        r = {"pile": "AI cell larder 17795", "id": 1805, "today": {"day": n + 1, "start": 0},
             "last": {"day": n, "start": 0, "asked": 1, "lost": {"nobody took it": 1}, **last}}
        SW.stores_rule({"defence": {"stores": {"rows": [r]}}}, ctx, [], notes)
    for n in range(100, 129):
        day(n)
    assert len(notes) == 2 and "nothing came on 28 days" in notes[1], notes
    day(129, given=1, lost={"cut off": 1})                  # it fails in another way: said at once, and then no more either
    day(130, given=1, lost={"cut off": 1})
    day(131)
    assert len(notes) == 3 and "cut off" in notes[2], notes
    day(132, arrived=1, came={"ordered": 25}, lost={})
    assert len(notes) == 4


if __name__ == "__main__":
    finish()
