"""(0.113) Who is sent away: held to it until he is off the map, looked at, followed whether a vampire or not.

In all the logs five were sent. Fort A, 24 Dec: a migrant two tiles from the edge went. Inod, four times: never.

    python tests/test_113_vampgone_sent.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
import planner_lurkers as P  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from effects import lurkers as E  # noqa: E402

OFF = {"lurkers_sent_on": False}
ROW = {"id": 9, "name": "Inod", "ticks": 1300}

# a game of one dwarf: DF's part (W.df_moves) walks him by his station, ends what is marked ended and, while W.pull, gives
# him new company every 30 ticks and leads him back in, as Inod's tavern did
WORLD = r"""
local src = ...
local W = {site = {}, tick = 1000, acts = {}, timers = {}, pull = false, counts = true, halted = false}
local env = setmetatable({}, {__index = _G})
W.env = env
local function vec(l) return setmetatable({}, {__len = function() return #l end,
    __index = function(_, k) if k == 'erase' then return function(_, i) table.remove(l, i + 1) end end return l[k + 1] end, dfhack = l}) end
env.ipairs = function(v)                         -- (DFHack's own, from 0 for DF's lists)
  local m = getmetatable(v)
  if not (m and m.dfhack) then return ipairs(v) end
  return function(_, i) i = i + 1 if m.dfhack[i + 1] ~= nil then return i, m.dfhack[i + 1] end end, v, -1
end
W.social = {}
W.u = {id = 9, citizen = false, vamp = true, pos = {x = 50, y = 50, z = 10}, flags1 = {}, flags2 = {visitor = true}, animal = {leave_countdown = 0},
       occupations = vec{}, social_activities = vec(W.social), military = {squad_id = -1}, job = {}, path = {goal = 1}, relationship_ids = {GroupLeader = 4},
       idle_area = {x = 50, y = 50, z = 10}, idle_area_type = 1, idle_area_threshold = 3, following = {}}
W.citizens = {}
function W.company()
  local id = #W.acts + 1
  W.acts[id] = {events = {[0] = {flags = {}, getType = function() return 14 end}}}
  setmetatable(W.acts[id].events, {__len = function() return 1 end})
  table.insert(W.social, id)
end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {global = {world = {map = {x_count = 100, y_count = 100, z_count = 20}}}, unit = {find = function(id) return id == 9 and not W.gone and W.u or nil end},
  activity_entry = {find = function(id) return W.acts[id] end}, activity_event_type = {[14] = 'Performance'},
  unit_station_type = {[1] = 'MeetingLocation', [26] = 'HeadForEdge', HeadForEdge = 26}, unit_path_goal = {[1] = 'Socialize'}, job_type = {}}
env.dfhack = {
  timeout = function(n, _, f) table.insert(W.timers, {at = W.tick + n, f = f}) end,
  units = {isCitizen = function(u) return u.citizen end, isBloodsucker = function(u) return u.vamp end, isDead = function(u) return u.dead == true end,
    isActive = function(u) return true end, getNoblePositions = function(u) return nil end, getCitizens = function() return W.citizens end,
    isChild = function(c) return c.child == true end, isBaby = function() return false end,
    teleport = function(u, p) u.pos = {x = p.x, y = p.y, z = p.z} return true end}, military = {}}
local mods = {
  ['ai-util'] = {now_tick = function() return W.tick end, site_get = function(k, d) return W.site[k] or d end, site_put = function(k, v) W.site[k] = v end,
                 drop_job = function(u) return false end},
  ['ai-status'] = {is_halted = function() return W.halted end},
  ['ai-last-seen'] = {edge_distance = function(x, y) return math.min(x, y, 99 - x, 99 - y) end},
  ['ai-recovery'] = {edge_group_at = function() return 1 end, edge_tile_near = function(w, h, lo, hi, at, p, g) return {x = 0, y = p.y, z = p.z} end},
  makeown = {make_own = function(u) u.citizen, u.flags1.forest, u.flags2.visitor = true, false, false end}}
env.reqscript = function(n) return mods[n] end
function W.run(ticks)
  for _ = 1, ticks do
    W.tick = W.tick + 1
    local due = {}
    for i = #W.timers, 1, -1 do if W.timers[i].at <= W.tick then table.insert(due, table.remove(W.timers, i)) end end
    for _, d in ipairs(due) do d.f() end
    if not W.gone then
      local u = W.u
      if W.counts and u.animal.leave_countdown > 0 then u.animal.leave_countdown = u.animal.leave_countdown - 1 end
      for i = #W.social, 1, -1 do if W.acts[W.social[i]].events[0].flags.dismissed then table.remove(W.social, i) end end
      if W.pull and W.tick % 30 == 0 and #W.social == 0 then W.company() end
      if W.df_stays then u.pos.x = math.min(u.pos.x + 1, 50) end
      if not W.df_stays and #W.social == 0 and u.flags1.forest and not u.flags2.visitor and u.animal.leave_countdown == 0 and u.idle_area_type == 26 then
        if u.pos.x <= 0 then W.gone = true else u.pos.x = u.pos.x - 1 end
      end
    end
  end
end
assert(load(src, 'ai-lurkers', 't', env))()
W.L = env
return W
"""


def world(pull=False, **facts):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    W = lua.execute(WORLD, (ROOT / "lua" / "ai-lurkers.lua").read_text(encoding="utf-8"))
    W.pull = pull
    for k, v in facts.items():
        W[k] = v
    return lua, W, lambda **a: dict(W.L.step(lua.table_from(dict(a, unit_id=9)), False).items())


def py(v):
    if hasattr(v, "items"):
        d = {k: py(x) for k, x in v.items()}
        return [d[i] for i in range(1, len(d) + 1)] if d and set(d) == set(range(1, len(d) + 1)) else d
    return v


def name(_u):
    return "Inod"


@test("lua: company that takes him again and again: ended each time, and he is off the map within a day; the old way he never goes")
def _():
    _lua, W, step = world(pull=True)
    W.company()
    W.L.sent(W.u, True, "Inod")
    assert W.u.flags2.visitor is False and W.u.flags1.forest is True
    W.run(1250)
    row = py(W.L.leaving(name))
    assert row[0]["ended"] > 1 and row[0]["trace"][0]["act"] == "Performance" and row[0]["edge"] == 49, row
    assert step(step="walk")["ok"]
    W.run(800)
    assert W.gone is True and py(W.L.leaving(name)) == {}
    t = py(W.L.tally())
    assert (t["sent"], t["went"], t["kept"]) == (1, 1, 0) and t["list"][0]["name"] == "Inod" and t["list"][0]["by"] == "station", t
    _lua, W, step = world(pull=True)
    W.company()
    W.L.sent(W.u, False)
    assert step(step="walk", hold=False)["ok"] and len(W.timers) == 0
    W.run(3000)
    assert not W.gone


@test("lua: a countdown DF does not count is put to 0; the trace says so and which station DF gave him itself")
def _():
    _lua, W, _s = world(counts=False)
    W.L.sent(W.u, True, "Inod")
    W.run(700)
    assert W.u.animal.leave_countdown == 2, "its turn is the third"
    W.run(150)
    tr = py(W.L.leaving(name))[0]["trace"]
    assert W.u.animal.leave_countdown == 0 and any("countdown" in (x.get("did") or "") for x in tr) and tr[0]["st"] == "MeetingLocation", tr
    assert W.u.idle_area_type == 1, "DF's own station yet"
    _s(step="walk")
    W.run(30)
    assert any("station HeadForEdge set" in (x.get("did") or "") for x in py(W.L.leaving(name))[0]["trace"])


@test("lua: set down at the edge and walked in again: set back five times, not for ever; the watch ends after a day and when the AI is halted it only looks")
def _():
    _lua, W, step = world(df_stays=True)
    W.L.sent(W.u, True, "Inod")
    r = step(step="edge")
    assert r["ok"] and W.u.pos.x == 0
    W.run(1300)
    row = py(W.L.leaving(name))[0]
    assert row["set_back"] == 5 and row["edge"] > 6 and len(W.timers) == 0 and len(row["trace"]) <= 12, row
    W.halted = True
    W.u.flags1.forest = False
    step(step="walk")
    W.u.flags1.forest = False
    W.run(100)
    assert W.u.flags1.forest is False and not W.gone


@test("one thing at a time: whichever makes him walk, the tally names it; his civilisation is off him only for its turn and given back")
def _():
    # the game walks him only once this is so
    for needs, by in (("u.flags1.forest", "flags"), ("#W.social == 0 and W.tick > 1450", "company"), ("u.animal.leave_countdown == 0", "countdown"),
                      ("u.idle_area_type == 26", "station"), ("u.civ_id == -1", "no_civ"), ("u.pos.x == 0 and u.civ_id ~= -1", "edge"),
                      ("u.pos.x == 0 and u.civ_id == -1 and W.tick > 4000", "edge_no_civ")):
        lua, W, step = world(counts=False, df_stays=True)
        W.u.civ_id = 300
        W.want = lua.eval("function(W) return function() local u = W.u return %s end end" % needs)(W)
        lua.execute("""local W = ... W.day = function(n) for _ = 1, n do
            if W.want() then if W.u.pos.x <= 0 then W.gone = true return end W.u.pos.x = W.u.pos.x - 1 end
            W.tick = W.tick + 1
            for i = #W.timers, 1, -1 do if W.timers[i].at <= W.tick then table.remove(W.timers, i).f() end end end end""", W)
        W.L.sent(W.u, True, "Inod")
        W.day(1250)
        for s in ("walk", "edge"):
            if not W.gone:
                assert W.u.civ_id == 300 or s == "edge"
                step(step=s)
                assert W.u.civ_id == 300
                W.day(1250)
        t = py((W.L.leaving(name), W.L.tally())[1])
        assert t["went"] == 1 and t["list"][0]["by"] == by, (needs, by, t)


@test("lua: one no vampire is followed the same way, in the end a citizen again and never picked twice; nobody with a child here is picked")
def _():
    lua, W, step = world(df_stays=True)
    W.u.vamp = False
    W.L.sent(W.u, True, "Urist")
    assert py(W.L.leaving(name))[0]["any"] is True and step(step="walk")["ok"]
    W.run(1300)
    assert step(step="take_back")["ok"] and W.u.citizen is True and W.L.kept(9) is True
    t = py(W.L.tally())
    assert t["kept"] == 1 and t["went"] == 0 and t["kept_ticks"] == 0, t
    W.citizens = lua.eval("{{id = 3, child = true, relationship_ids = {Mother = 9, Father = -1}}}")
    assert W.L.family(W.u) is True
    W.citizens = lua.eval("{{id = 3, child = true, relationship_ids = {Mother = 4, Father = -1}}}")
    assert W.L.family(W.u) is False


def ask(row, cfg=None):
    out, notes = [], []
    P.leaving_rule({"killers": {"list": [], "leaving": [dict(ROW, **row)]}}, SimpleNamespace(cfg=dict(PLANNER_CONFIG, **{"lurkers_no_civ_on": True, **(cfg or {})}), memory=Memory()), out, notes)
    return [p.action for p in out], notes


@test("the switch no_civ off: that try is left out; no squad is set on one sent; a living child anywhere is said")
def _():
    lua, W, step = world(df_stays=True)
    W.u.civ_id = 300
    W.env.df.histfig_hf_link_type = lua.eval("{[2] = 'CHILD'}")
    W.env.df.historical_figure = lua.eval("{find = function(i) return ({[5] = {histfig_links = {{target_hf = 6, getType = function() return 2 end}}}, [6] = {died_year = -1}})[i] end}")
    W.u.hist_figure_id = 5
    W.L.sent(W.u, True, "Inod")
    assert py(W.L.leaving(name))[0]["child"] is True and W.L.sent_out(W.u) is True
    step(step="edge", no_civ=False)
    W.run(1100)
    assert W.u.civ_id == 300 and py(W.L.leaving(name))[0]["try"] == "edge"
    step(step="take_back")
    assert W.L.sent_out(W.u) is False
    assert ask({"try": "company", "child": True})[1][0].endswith("trying: his company and work ended; he has a living child")
    assert ask({}, {"lurkers_no_civ_on": False})[0] == [{"type": "expel_dwarf", "unit_id": 9, "step": "walk", "no_civ": False}]
    src = (ROOT / "lua" / "ai-military-duty.lua").read_text(encoding="utf-8")
    fn = src[src.index("function kill_target_ok("):]
    assert fn.index("Berserk then return true") < fn.index("sent_out(u)") < fn.index("U.isDanger")


@test("brain: one on his way is given four days, one who is not a step a day; what he does is said; the switch off: as before, in the action too")
def _():
    assert ask({"heading": True, "edge": 40})[0] == []
    assert "on his way off the map; 40 tiles from the map's edge" in ask({"heading": True, "edge": 40})[1][0]
    assert ask({"heading": True, "edge": 40, "ticks": 4900})[0][0]["step"] == "take_back"
    a, n = ask({"act": "Performance", "edge": 60, "ended": 3})
    assert a == [{"type": "expel_dwarf", "unit_id": 9, "step": "walk"}] and "busy with Performance" in n[0] and "3 times" in n[0], (a, n)
    a, n = ask({"heading": True, "edge": 40}, OFF)
    assert a == [{"type": "expel_dwarf", "unit_id": 9, "step": "walk", "hold": False}] and "tiles" not in n[0], (a, n)
    a, n = ask({"any": True, "step": "edge", "step_ticks": 1300})
    assert a[0]["step"] == "take_back" and "vampire" not in n[0], (a, n)
    assert ask({"any": True}, OFF) == ([], [])


def _log(cfg=None, vamp=False, cursed="vampire", breaks=()):
    """Game 4 as its log has it: sent at 176212, a look every 1300 ticks; DF's flag gone by the first."""
    lua, W, step = world(df_stays=True)
    W.u.vamp = True
    lua.execute("local W, k = ... local old = W.env.reqscript W.env.reqscript = function(n) if n == 'ai-killers' then return {curse_kind = function() return k end} end return old(n) end", W, cursed)
    W.tick = 176212
    W.L.sent(W.u, True, "Inod")
    W.u.vamp = vamp
    m, asked = Memory(), []
    for _i in range(8):
        W.run(1300)
        rows = py(W.L.leaving(name))
        if not rows:
            break
        out = []
        P.leaving_rule({"date": {"year": 0, "tick": W.tick}, "killers": {"list": {}, "leaving": rows}}, SimpleNamespace(cfg=dict(PLANNER_CONFIG, **{"lurkers_no_civ_on": True, **(cfg or {})}), memory=m), out, [])
        for p in out:
            a = {k: v for k, v in p.action.items() if k not in ("type", "unit_id")}
            r = {"ok": False} if a["step"] in breaks else step(**a)
            P.note_asked(p.action, r, m, W.tick)
            asked.append((a["step"], (W.tick - 176212) / 1200, r["ok"], r.get("vampire")))
    return W, asked


@test("game 4's log: sent, then DF reads him no vampire: every step is taken all the same, and he is back for the vault within three and a half days")
def _():
    W, asked = _log()
    assert [a[0] for a in asked] == ["walk", "edge", "take_back"] and all(a[2] for a in asked), asked
    assert asked[-1][1] <= 3.5 and asked[-1][3] is True and W.u.citizen is True and W.L.kept(9) is True, asked
    assert _log(cursed=None)[1][-1][3] is False, "the curse gone altogether: a plain dwarf again, no cell"


@test("a step refused, whatever the reason: the next a day later, never the same for ever; the last is asked for again until it is done")
def _():
    for breaks in (("walk",), ("walk", "edge")):
        W, asked = _log(breaks=breaks)
        assert asked[-1][0] == "take_back" and asked[-1][2] and asked[-1][1] <= 3.5 and len(asked) == 3, asked
    W, asked = _log(breaks=("walk", "edge", "take_back"))
    assert [a[0] for a in asked[:3]] == ["walk", "edge", "take_back"] and len(asked) > 5 and {a[0] for a in asked[3:]} == {"take_back"}, asked
    assert {a[0] for a in _log(OFF)[1]} == {"walk"} and not any(a[2] for a in _log(OFF)[1]), "the switch off: as in the log"


@test("lua: behind rock without food only while DF lets him neither hunger nor thirst; DF's flag gone: he stays by his curse")
def _():
    lua, W, _s = world()
    K = "local W = ... local old = W.env.reqscript W.env.reqscript = function(n) if n == 'ai-killers' then return {curse_kind = function() return 'vampire' end, state = function() return {cells = {['9'] = {kind = 'vault'}}} end} end return old(n) end"
    lua.execute(K, W)
    W.u.vamp = False
    assert W.L.walled(W.u) is True
    W.u.counters2 = lua.eval("{thirst_timer = 41000, hunger_timer = 0}")
    assert W.L.walled(W.u) is False


@test("brain: the Growth slider sends no next one while the last is here, nor for half a year after one had to be taken back")
def _():
    from planner_growth import _shrink_rule
    import planner_growth as G
    old = G.growth_mode
    G.growth_mode = lambda s, c: ("shrink", 28)
    try:
        def go(killers, cfg=None):
            out = []
            _shrink_rule({"date": {"year": 250, "tick": 0}, "killers": killers}, Memory(), dict(PLANNER_CONFIG, **(cfg or {})), 60, out)
            return [p.action for p in out]
        assert go({}) == [{"type": "expel_dwarf"}] and go({"sent": {"sent": 1, "went": 1}}) == [{"type": "expel_dwarf"}]
        here, back = {"leaving": [dict(ROW, any=True)]}, {"sent": {"kept_ticks": 1200}}
        assert go(here) == [] and go(back) == [] and go({"sent": {"kept_ticks": 169 * 1200}}) != []
        assert go({"leaving": [ROW]}) != [], "a vampire on his way holds nothing up"
        assert go(here, OFF) == [{"type": "expel_dwarf", "follow": False}]
    finally:
        G.growth_mode = old


@test("the effects: each step its own promise; Lua's empty lists read as nobody; one taken back did not go")
def _():
    by = {x["what"]: x for x in E.EFFECTS}
    for step in (None, "walk", "edge", "take_back"):
        assert sum(bool(x["when"]({"type": "expel_dwarf", "step": step} if step else {"type": "expel_dwarf"}, {})) for x in E.EFFECTS) == 1, step
    r = lambda rows, **more: {"killers": dict({"list": {}, "leaving": rows}, **more)}  # noqa: E731
    gone, way = by["the one sent away is off the map"]["check"], by["told again, he is on his way to the map's edge"]["check"]
    me = {"unit_id": 9}
    assert gone({}, r({}), me, {}) is True and gone({}, r([ROW]), me, {}) is False and gone({}, {}, me, {}) is None
    assert gone({}, r([ROW]), {}, me) is False and gone(r({}), r({}, sent={"kept": 1}), {}, me) is False
    assert way(r([dict(ROW, edge=60)]), r([dict(ROW, edge=40)]), me, {}) is True
    assert way(r([dict(ROW, edge=60)]), r([dict(ROW, edge=70)]), me, {}) is False and way({}, r([dict(ROW, heading=True)]), me, {}) is True
    assert E.went({"killers": {"sent": {"sent": 5, "went": 1}}}) == 20 and E.vampires_left(r({})) == 0


@test("the hooks: on record first, freed before DF hears of it, held to it after; the answer names him")
def _():
    n = (ROOT / "lua" / "ai-society-needs.lua").read_text(encoding="utf-8")
    fn = n[n.index("function expel_one("):n.index("IC_KEY =")]
    assert 0 < fn.index("L.book, best") < fn.index("L.free(best)") < fn.index("em.desert(best") < fn.index("L.hold, best")
    assert "a.follow ~= false" in (ROOT / "lua" / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    assert "tally()" in (ROOT / "lua" / "ai-killers-cell.lua").read_text(encoding="utf-8")


@test("(review 2) lua: one who went and is here again a year on is on no list, no step and never made a citizen; gone for a moment only: he had not gone")
def _():
    lua, W, step = world()
    W.L.sent(W.u, True, "Inod")
    gone = lua.eval("function(W, v) W.gone = v end")
    gone(W, True)
    W.tick += 1300
    assert py(W.L.leaving(name)) == {} and py(W.L.tally())["went"] == 1
    gone(W, False)
    W.tick += 1300
    assert len(py(W.L.leaving(name))) == 1 and py(W.L.tally())["went"] == 0
    gone(W, True)
    W.tick += 1300
    W.L.leaving(name)
    gone(W, False)
    W.tick += 40000
    assert py(W.L.leaving(name)) == {} and py(W.L.tally())["went"] == 1 and W.L.sent_out(W.u) is False
    assert step(step="take_back").get("rejected") and W.u.citizen is False


@test("(review 2) a step the planner held back was never asked for: it comes again; the bridge's answer, a refusal too, books it")
def _():
    m, book = Memory(), PLANNER_CONFIG
    def go(tick):
        out = []
        P.leaving_rule({"date": {"year": 0, "tick": tick}, "killers": {"leaving": [dict(ROW, ticks=tick - 1000)]}}, SimpleNamespace(cfg=book, memory=m), out, [])
        return [p.action for p in out]
    assert [a["step"] for t in (2300, 2400, 3600) for a in go(t)] == ["walk"] * 3 and not m.ext.get("lurkers", {}).get("asked")
    import features
    features.record(go(3600)[0], {"ok": False}, m, 3600, dict(PLANNER_CONFIG), "cursed")
    assert go(3700) == [] and go(4200) == []
    assert "take_back" == go(4900)[0]["step"], "three days: the last"
    m2 = Memory()
    P.note_asked({"type": "expel_dwarf", "step": "walk", "unit_id": 9}, {"ok": False}, m2, 2300)
    m = m2
    assert go(3500)[0]["step"] == "edge"


@test("(review 2) each by its own switch: the vampires' off, one the Growth slider sent is followed all the same")
def _():
    off = {"lurkers_vampire_on": False}
    assert ask({"any": True}, off)[0][0]["step"] == "walk" and ask({}, off) == ([], [])


@test("(review) lua: his civilisation is given back when the edge step fails and when he is taken back, whatever comes of it")
def _():
    lua, W, step = world()
    W.u.civ_id = 77
    W.L.sent(W.u, True, "Inod")
    for a in ({"step": "edge"}, {"step": "take_back"}):
        W.site["ai-overseer/expelled"].who["9"].civ, W.u.civ_id = 77, -1
        lua.execute("local W = ... W.env.reqscript('ai-recovery').edge_tile_near = function() return nil end W.env.reqscript('makeown').make_own = function() error('no') end", W)
        assert not step(**a).get("ok") and W.u.civ_id == 77, (a, W.u.civ_id)


if __name__ == "__main__":
    finish()
