"""(0.112 5.2, 5.6) The refuge with those in it who can't come, and the real alarms of six years played on it: nobody
is shut out or in, nobody dies of thirst or hunger; a dry shelter; the traps' upkeep.

tests/fixtures/f112/alarms_six_years.json: the 35 alarms the journals of forts A, B, C, F (24 and 5 Dec 2026) hold whole:
{fort, year, day, days, foes, fills: [[days since, civilians, drink, food]], over}.

    python3 tests/test_112_refuge_alarms.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from defence_world import World, back  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

ALARMS = json.loads((ROOT / "tests/fixtures/f112/alarms_six_years.json").read_text(encoding="utf-8"))
DAY, INSIDE = 1200, (36, 50, 100)
THIRSTY, DEHYDRATED, HUNGRY, STARVING = 25000, 50000, 50000, 75000

# the drawn world's people, with what the game knows of each (its own fake only tells where they stand)
HIDERS = """function(W) W.WK.GAME.hiders = function(home)
    local out = {}
    for i, u in ipairs(W.folk) do if not W.soldiers[i] then
        table.insert(out, {x = u.pos.x, y = u.pos.y, z = u.pos.z, guest = u.guest, stays = u.stays, thirst = u.thirst, hunger = u.hunger}) end end
    return out end end"""


def refuge(drink=80, meals=60):
    w = World()
    w.build("refuge", n=14)
    w.W.stock.DRINK, w.W.stock.FOOD = drink, meals
    w.lua.eval(HIDERS)(w.W)
    w.W.pick = w.lua.table_from({"box": True})
    w.box = w.row("refuge")["box"]
    return w


def seat(w, i):
    w.W.move(i, w.box["x1"] + 1 + i % 5, w.box["y1"] + i // 5, 90)


def look(w):
    w.W.WK.look()
    return next(b for b in w.W.bld.values() if b.n == "bridge").up


@test("one in a sickbed, a mood or a chain is not waited for: the bridge goes up with all who can come (before: at 12 tiles)")
def _():
    w = refuge()
    for i in range(1, 12):
        seat(w, i)
    w.W.foe(*INSIDE)
    assert look(w) is False, "three who can come are out"
    for i, why in ((12, "patient"), (13, "mood"), (14, "held")):
        w.W.folk[i].stays = why
    assert look(w) is True
    r = w.row("refuge")
    assert (r["hiders"], r["inside"], r["stays"]) == (11, 11, {"patient": 1, "mood": 1, "held": 1}), r
    m = w.row("refuge")["mouth"]                    # well again, and before the bridge: let in
    w.W.folk[12].stays = None
    w.W.move(12, m["x"], m["y"], m["z"])
    assert look(w) is False


@test("a guest who lives here is waited for by nobody, and let in when he stands before the bridge")
def _():
    w = refuge()
    for i in range(1, 14):
        seat(w, i)
    w.W.folk[14].guest = True
    w.W.foe(*INSIDE)
    assert look(w) is True
    m = w.row("refuge")["mouth"]
    w.W.move(14, m["x"], m["y"], m["z"])
    assert look(w) is False


@test("who can't come, as the game tells it: a baby, a patient, a mood, a chain, a walk cut off; never one who only sleeps")
def _():
    w = World()
    f = w.lua.eval("""function(W, u, home) W.WK._G = nil
        local e = getmetatable(W.WK).__index
        return W.WK.who_stays(u, home) end""")
    w.lua.eval("""function(W) local d = W.WK.dfhack; d.units.isBaby = function(u) return u.baby == true end
        W.WK.df.job_type = {[1] = 'Rest', [2] = 'Sleep', [3] = 'StoreItemInStockpile'} end""")(w.W)

    def u(**kw):
        t = w.lua.eval("function(j, unc, mood, caged, baby) return {pos = {x = 36, y = 46, z = 90}, mood = mood, baby = baby, flags1 = {caged = caged, chained = false}, "
                       "counters = {unconscious = unc}, job = {current_job = j > 0 and {job_type = j} or nil}} end")
        return t(kw.get("job", 0), kw.get("out", 0), kw.get("mood", -1), kw.get("caged", False), kw.get("baby", False))
    assert f(w.W, u(), None) is None and f(w.W, u(job=2, out=500), None) is None and f(w.W, u(job=3), None) is None
    assert f(w.W, u(job=1), None) == "patient" and f(w.W, u(out=9), None) == "patient"
    assert f(w.W, u(mood=0), None) == "mood" and f(w.W, u(mood=9), None) is None, "traumatized is no strange mood"
    assert f(w.W, u(caged=True), None) == "held" and f(w.W, u(baby=True, mood=8), None) == "baby"
    g = w.group(36, 46, 90)
    assert f(w.W, u(), g) is None and f(w.W, u(), g + 1) == "cut_off" and f(w.W, u(), 0) is None


@test("a were or a berserk dwarf inside raises the refuge's bridge while it is the shelter; the second line never minds one")
def _():
    w = refuge()
    for i in range(1, 15):
        seat(w, i)
    w.lua.eval("""function(W) W.WK.GAME.dangers = function() return {{x = 36, y = 50, z = 100, inside = true, minor = true}} end end""")(w.W)
    assert look(w) is True
    w.W.pick = None
    assert look(w) is False, "no longer the shelter: an army's business"
    real = (ROOT / "lua/ai-defence-works.lua").read_text(encoding="utf-8")
    assert "way_out(d, major)" in real and "ipairs(major) do table.insert(rows" in real


def play(w, days, inside=(0.25, 0.75), camp=False, step=100):
    """One alarm: a danger outside, inside for its middle part, then gone. Two hide late, one lies sick, one is in a mood.
    Each drinks at 25,000 and eats at 50,000 ticks from the refuge's piles when he is in it. {cut, thirst, down, ups}"""
    lua_t, n = w.W, 14
    ticks = int(days * DAY)
    for i in range(1, n + 1):
        lua_t.folk[i].thirst, lua_t.folk[i].hunger = (i * 1700) % 24000, (i * 3400) % 48000
        lua_t.folk[i].stays = {13: "patient", 14: "mood"}.get(i)
        lua_t.move(i, 37 + i % 4, 46 + i // 4, 90)
    got = {"cut": 0, "thirst": 0, "hunger": 0, "ups": 0, "down": None, "shut": 0}
    was, cut, m = False, 0, w.row("refuge")["mouth"]
    for t in range(0, ticks + 2 * DAY, step):
        part = t / max(ticks, 1)
        if t < ticks and (camp or inside[0] <= part < inside[1]):
            lua_t.foe(*INSIDE)
        elif t < ticks:
            lua_t.foe(12, 50, 100)
        else:
            lua_t.foe()
        for i in range(1, 13):                      # they walk in at half a day; the last two a day later, and only over a bridge that is down
            if t == DAY // 2 and i <= 10:
                seat(w, i)
            elif t >= DAY + DAY // 2 and i > 10:
                p = lua_t.folk[i].pos
                if not (w.box["x1"] <= p.x <= w.box["x2"] and w.box["y1"] <= p.y <= w.box["y2"]):
                    if was:
                        lua_t.move(i, m["x"], m["y"], m["z"])
                    else:
                        seat(w, i)
        up = look(w)
        lua_t.tick += step
        got["ups"] += up and not was
        got["shut"] += step if up else 0
        waits = [i for i in range(1, 13) if (lua_t.folk[i].pos.x, lua_t.folk[i].pos.y) == (m["x"], m["y"])]
        cut = cut + step if up and waits else 0
        got["cut"] = max(got["cut"], cut)
        if t >= ticks and not up and got["down"] is None:
            got["down"] = t - ticks
        was = up
        for i in range(1, 13):
            u = lua_t.folk[i]
            u.thirst, u.hunger = u.thirst + step, u.hunger + step
            free = not up and t >= ticks             # (let out: the fort's own stores)
            at_home = w.box["x1"] <= u.pos.x <= w.box["x2"] and w.box["y1"] <= u.pos.y <= w.box["y2"]
            if u.thirst >= THIRSTY and (free or not at_home or lua_t.stock.DRINK > 0):
                u.thirst = 0
                if at_home and not free:
                    lua_t.stock.DRINK -= 1
            if u.hunger >= HUNGRY and (free or not at_home or lua_t.stock.FOOD > 0):
                u.hunger = 0
                if at_home and not free:
                    lua_t.stock.FOOD -= 1
            got["thirst"], got["hunger"] = max(got["thirst"], u.thirst), max(got["hunger"], u.hunger)
    return got


@test("the 35 real alarms on the refuge, stocked with the least it is ever chosen with: up in the danger, nobody shut out or in, nobody parched")
def _():
    need_lua()
    assert len(ALARMS) == 35 and 28 < max(a["days"] for a in ALARMS) < 29
    w = refuge()
    for days in sorted({max(2.5, a["days"]) for a in ALARMS}):
        w.W.stock.DRINK, w.W.stock.FOOD = 2 * 12, 12              # (refuge_holds: two drinks and a meal each)
        g = play(w, days)
        assert g["ups"] >= 1 and g["cut"] <= DAY // 2 and g["down"] is not None and g["down"] <= DAY, (days, g)
        assert g["thirst"] < THIRSTY + 200 and g["hunger"] < HUNGRY + 200, (days, g)


@test("a danger that camps inside for 120 days, far longer than any: the piles run dry and the hall opens before anybody is dehydrated")
def _():
    w = refuge()
    w.W.stock.DRINK, w.W.stock.FOOD = 24, 60
    out = {}
    lk, was = w.W, []
    for i in range(1, 15):
        seat(w, i)
        lk.folk[i].thirst = 0
    w.W.foe(*INSIDE)
    for t in range(0, 120 * DAY, 300):
        up = look(w)
        w.W.tick += 300
        was.append(up)
        if was and was[0] and not up:
            out = {"at": t, "thirst": max(lk.folk[i].thirst for i in range(1, 15)), "drink": lk.stock.DRINK}
            break
        for i in range(1, 15):
            u = lk.folk[i]
            u.thirst += 300
            if u.thirst >= THIRSTY and lk.stock.DRINK > 0:
                u.thirst, lk.stock.DRINK = 0, lk.stock.DRINK - 1
    assert out and out["drink"] == 0 and 40000 <= out["thirst"] < DEHYDRATED, out
    assert look(w) is False, "and it does not go up again on them"


@test("the forts' own shelter in the same alarms: in 34 of 35 its drink outlasts the alarm; the one that was dry is F's spring of 250")
def _():
    short = []
    for a in ALARMS:
        for since, civs, drink, _food in a["fills"][:1]:
            if drink * THIRSTY / civs < (a["days"] - since) * DAY:
                short.append((a["fort"], a["year"], a["days"]))
    assert short == [("F", 250, 26.8)], short


# --- a dry shelter ------------------------------------------------------------------------------

def dry(timer, near=60, reach=False, **cfg):
    import planner_thirst as PT
    from planner import Memory, PLANNER_CONFIG
    foe = {"id": 5, "name": "a wolverine man", "can_reach_dwarves": reach, "distance_to_nearest_dwarf": near}
    s = {"date": {"year": 250, "tick": 46000}, "civ_alert": True, "civ_alert_shelter": "ai", "others_on_map": {"threats": [foe]},
         "thirst": {"list": [dict(id=7, name="Dwarf 7", reason="alert", timer=timer, x=1, y=2, z=3)], "deaths": []}}
    mem = Memory()
    mem.shelter_supply = {"tick": 1, "tiles": 90, "dry": True}
    out: list = []
    PT._thirst_rule(s, dict(PLANNER_CONFIG, **cfg), out, [], mem)
    return [p.action["type"] for p in out if p.rule == "thirst"]


@test("a shelter with no drink: with no enemy near the alarm comes down at 35,000, not at 50,000 (F: 27 days, seven dwarves)")
def _():
    assert dry(36000) == ["civ_alert"] and dry(30000) == ["refresh_shelter"]
    assert dry(36000, near=5) == ["refresh_shelter"] and dry(51000, near=5) == ["civ_alert"], "an enemy at the door: as before"
    assert dry(36000, reach=True) == ["refresh_shelter"], "a way in to them: as before"
    assert dry(36000, farms_dry_alarm_on=False) == ["refresh_shelter"]


# --- the traps ------------------------------------------------------------------------------------

TRAPS = r"""
local src = ...
local W = {tick = 1000, traps = {}, asked = {}}
local env = setmetatable({}, {__index = _G})
env.dfhack = {job = {getWorker = function(j) return j.worker end}}
env.df = {trap_type = {[0] = 'Lever', [1] = 'StoneFallTrap', [2] = 'WeaponTrap', [3] = 'CageTrap'},
    item_type = {CAGE = 'CAGE', [1] = 'CAGE', [2] = 'TRAPPARTS', [3] = 'CORPSE'}, job_type = {[1] = 'LoadStoneTrap', [2] = 'CleanTrap', [3] = 'DestroyBuilding'},
    global = {world = {buildings = {other = {TRAP = W.traps}}}}}
env.reqscript = function(n)
    if n == 'ai-util' then return {abs_tick = function() return W.tick end} end
    return {want = function(c, jobs, o) W.asked = {c, #jobs, o.dry}; return {first = #jobs, waiting = 0} end}
end
assert(load(src, 'traps', 't', env))()
function W.trap(id, kind, state, items, job, worker, stage)
    local its = {}
    for _, t in ipairs(items or {}) do table.insert(its, {item = {flags = {}, getType = function() return t end}}) end
    local b = {id = id, trap_type = kind, state = state, contained_items = its, jobs = job and {{id = id, job_type = job, worker = worker, flags = {}}} or {},
               centerx = id, centery = 5, z = 90, getBuildStage = function() return stage or 1 end, getMaxBuildStage = function() return 1 end}
    table.insert(W.traps, b)
end
W.T = env
return W
"""


def traps():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    return lua, lua.execute(TRAPS, (ROOT / "lua/ai-defence-audit.lua").read_text(encoding="utf-8"))


@test("traps: fallen, jammed, caged-out ones counted with their days; a lever, an unbuilt one and an armed one not; the late jobs go first")
def _():
    lua, W = traps()
    L = lua.table_from
    W.trap(1, 0, 1)                                 # a pulled lever is no trap
    W.trap(2, 1, 1, L([2]), 1)                      # fallen, its job there
    W.trap(3, 2, 0, L([2, 3]))                      # a body in it
    W.trap(4, 3, 0, L([2]))                         # no cage
    W.trap(5, 3, 0, L([2, 1]))                      # loaded
    W.trap(6, 1, 1, L([2]), 1, None, 0)             # not built yet
    W.trap(7, 1, 1, L([2]), 1, 99)                  # a mechanic is on his way
    r = back(W.T.traps_report())
    assert (r["n"], r["out"]) == (5, 4) and r["kinds"]["cage"] == {"n": 2, "out": 1}, r
    assert not back(W.T.traps_mend(L({"days": 7})))["ok"]
    W.tick = W.tick + 8 * DAY
    r = back(W.T.traps_report())
    assert {(w["id"], w["days"], w["job"]) for w in r["waits"]} == {(2, 8, True), (3, 8, False), (4, 8, False), (7, 8, True)}, r
    assert back(W.T.traps_mend(L({"days": 7, "dry_run": True})))["jobs"] == 1 and W.asked[3] is True
    r = back(W.T.traps_mend(L({"days": 7})))
    assert r["ok"] and (W.asked[1], W.asked[2]) == ("traps", 1), r
    W.traps[2].state = 0                            # loaded, and sprung again later: its days begin anew
    W.T.traps_report()
    W.traps[2].state = 1
    assert [w["days"] for w in back(W.T.traps_report())["waits"] if w["id"] == 2] == [0]


def ask(waits, alert=False, **cfg):
    import types
    from planner import Memory, PLANNER_CONFIG
    import planner_defence as D
    s = {"civ_alert": alert, "others_on_map": {"threats": []}, "entrances": {"armed": False}, "defence": {"traps": {"out": len(waits), "waits": waits}}}
    c = types.SimpleNamespace(cfg=dict(PLANNER_CONFIG, **cfg), memory=Memory(), traits={}, now=1)
    out, notes = [], []
    D.traps_rule(s, c, out, notes)
    return [p.action for p in out], notes


@test("traps: in quiet a job nobody took in a week goes first; one with no job is said with its why; never in an alarm, nor switched off")
def _():
    late = {"id": 2, "kind": "stone", "x": 1, "y": 2, "days": 9, "job": True}
    assert ask([late]) == ([{"type": "defence_traps", "days": 7}], [])
    assert ask([dict(late, days=3)]) == ([], []) and ask([dict(late, taken=True)]) == ([], [])
    assert ask([late], alert=True) == ([], []) and ask([late], defence_traps_on=False) == ([], [])
    acts, notes = ask([{"id": 4, "kind": "cage", "x": 1, "y": 2, "days": 20, "job": False}])
    assert not acts and "no empty cage" in notes[0], notes


@test("effects: days the refuge's stock lasts, fewer traps out, and those not waited for in the pick's words")
def _():
    from effects import defence_5_2 as E2, defence_5_6 as E6
    import planner_defence as D
    r = {"defence": {"works": [{"kind": "refuge", "state": "ready", "drink": 100, "meals": 50, "hiders": 50}], "traps": {"out": 1}}}
    assert E2.lasts(r) == 42 and E2.lasts({}) is None
    assert E6.fewer_out({"defence": {"traps": {"out": 3}}}, r, {}, {}) is True and E6.fewer_out({}, r, {}, {}) is None
    assert D.stays_words({"stays": {"patient": 2, "mood": 1}}) == "; not waited for: 2 in a sickbed, 1 in a strange mood" and D.stays_words({}) == ""


if __name__ == "__main__":
    finish()
