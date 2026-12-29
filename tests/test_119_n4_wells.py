"""(0.119 n4 wells) A fort in the middle of its map has water though a great beast lives in the cavern under it: the close
look (every 10 ticks while a hatch stands open over one), the spell (one shaft, two days, a thirsty patient; off as
shipped) and thirst's last word for a climber as for a flier. From fort A and Monastery, 28 Dec 2026.

    python tests/test_119_n4_wells.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, make_test, need_lua  # noqa: E402
import test_110_water_reach as T  # noqa: E402
import test_g2_well_shaft as G  # noqa: E402
from planner import PLANNER_CONFIG  # noqa: E402

test = make_test()

# the rig of test_110_water_reach with timers that run by the tick, units found by id, two wells
MORE = r"""
local env = ...
env.TIMERS, env.STALL, env.FRAMES = {}, false, {}
local function shutter(id, h) h.b = {id = id, door_flags = setmetatable({}, {__index = function(_, k) if k == 'closed' then return h.closed end end})}; return h end
env.dfhack.timeout = function(n, kind, f) local t = {at = env.NOW + n, f = f}
  if kind == 'frames' then t.at = (env.F or 0) + n; env.FRAMES[#env.FRAMES + 1] = t; return t end env.TIMERS[#env.TIMERS + 1] = t; return t end
env.dfhack.timeout_active = function(t) for _, l in ipairs{env.TIMERS, env.FRAMES} do for _, x in ipairs(l) do if x == t then return t.f end end end end
env.df.unit = {find = function(id) for _, u in ipairs(env.UNITS) do if u.id == id then return u end end end}
env.H = {[3] = shutter(7, {id = 7, built = true, closed = true}), [4] = shutter(8, {id = 8, built = true, closed = true})}
env.WELLS_PART_LOCALS.hatch_at = function(x) return env.H[x == 100 and 3 or 4] end
env.anchor_of = function(p) return {x = p.ax or 100, y = 100} end
env.DATA = {list = {{kind = 'well', id = 3, z = 60, shaft_gate = {lever_id = 3, hatch_id = 7, auto_shut = true}},
                    {kind = 'well', id = 4, z = 60, ax = 120, shaft_gate = {lever_id = 4, hatch_id = 8, auto_shut = true}}}}
env.pull = function(id) env.H[id].closed = not env.H[id].closed; env.PULLS = env.PULLS + 1; return true end
env.LOG = {}
function env.run(ticks, move)
  for _ = 1, ticks do
    env.NOW, env.F = env.NOW + 1, (env.F or 0) + 1
    if move then move(env.NOW) end
    if not env.NODOG then
      local due = {}
      for i = #env.FRAMES, 1, -1 do if env.FRAMES[i].at <= env.F then table.insert(due, 1, table.remove(env.FRAMES, i)) end end
      for _, t in ipairs(due) do t.f() end
    end
    if not env.STALL then
      local due = {}
      for i = #env.TIMERS, 1, -1 do if env.TIMERS[i].at <= env.NOW then table.insert(due, 1, table.remove(env.TIMERS, i)) end end
      for _, t in ipairs(due) do t.f() end
    end
  end
end
"""


def game():
    need_lua()
    r = lambda n: (ROOT / "lua" / n).read_text(encoding="utf-8")  # noqa: E731
    src = r("ai-builder-wells-watch.lua")
    lua = T.LuaRuntime(unpack_returned_tuples=True)
    e = lua.execute(T.GAME, src, r("ai-shaft-reach.lua"))
    # the part's file locals were bound before MORE could change them: loaded once more
    lua.execute(MORE, e)
    lua.execute("local env, src = ...; assert(load(src, 'ai-builder-wells-watch', 't', env))(); "
                "env.watch_projects = function() return env.DATA end; env.watch_projects_save = function() return true end", e, src)
    e.NOW = 100000
    e.R.set(True)
    e.shaft_watch_start()
    return lua, e


def beast(e, d, flier=True, speed=225, bid=5, x0=100):
    u = e.unit(x0 + d, 100, 39, speed, flier, False, True)
    u.id = bid
    return u


@test("the fault: a beast 100 tiles from the shaft, as far as a fort in the middle of its map ever has one, kept the well "
      "shut for good; with a spell it opens, the well beside it does not, and it is over after two days")
def _():
    _lua, e = game()
    e.put(beast(e, 100))
    e.run(6000)
    assert e.H[3].closed and e.H[4].closed, "the wide marks: 109 to shut, 134 to open"
    assert e.R.spell(3) is True
    e.run(200)
    assert not e.H[3].closed and e.H[4].closed, "the one shaft"
    assert e.R.close_state().spell == 3 and e.R.close_state().close is True
    e.run(2300)
    assert e.H[3].closed, "ended by itself, the wide marks shut it"
    assert e.R.spell(3) is False, "a rest first"
    e.run(1300)
    assert e.R.spell(3) is True


@test("the worst case, tick by tick: a beast at one tile a tick, straight at the open hatch from 66 tiles, at every phase of the "
      "look, flier or climber, its raws read slower: shut with 29 tiles to go at least")
def _():
    for flier in (True, False):
        for phase in range(0, 10):
            _lua, e = game()
            u = beast(e, 66, flier)
            e.put(u)
            e.run(3000)
            assert e.R.spell(3) is True
            e.run(100 + phase)
            assert not e.H[3].closed, (flier, phase)
            begun, seen = int(e.NOW), []

            def move(now):
                u.pos.x = 100 + max(0, 66 - (now - begun))
                if e.H[3].closed and not seen:
                    seen.append(u.pos.x - 100)
            e.run(66, move)
            assert seen and seen[0] >= 29, (flier, phase, seen)


@test("a second beast comes up at the map's edge between two looks of 100 ticks: the close look finds it by the count")
def _():
    _lua, e = game()
    e.put(beast(e, 100))
    e.run(3000)
    assert e.R.spell(3) is True
    e.run(105)
    assert not e.H[3].closed
    e.UNITS[2] = beast(e, 38, bid=6)
    e.run(11)
    assert e.H[3].closed


@test("a close look that comes late, fails or cannot read a unit ends the spell and shuts the hatch in that tick; no other for 28 days")
def _():
    for how in ("late", "fails", "unread"):
        _lua, e = game()
        u = beast(e, 100)
        e.put(u)
        e.run(3000)
        assert e.R.spell(3) is True
        e.run(105)
        assert not e.H[3].closed
        if how == "late":
            e.STALL = True
            e.run(40)
            e.STALL = False
        elif how == "fails":
            e.df.unit.find = None
        else:
            v = beast(e, 120, bid=6)
            v.broken = True
            e.UNITS[2] = v
        e.run(11)
        assert e.H[3].closed, how
        assert e.R.close_state().late and e.R.spell(3) is False, how
        e.run(3000)
        assert e.H[3].closed, how


@test("open and shut are apart: shut at 40, not opened again at 60 nor within a day, though the spell runs on")
def _():
    _lua, e = game()
    u = beast(e, 100)
    e.put(u)
    e.run(3000)
    e.R.spell(3)
    e.run(150)
    u.pos.x = 139
    e.run(11)
    assert e.H[3].closed
    pulls = e.PULLS
    u.pos.x = 160
    e.run(1100)
    assert e.PULLS == pulls and e.H[3].closed
    u.pos.x = 190
    e.run(80)
    assert e.PULLS == pulls, "a day at least"
    e.run(700)
    assert not e.H[3].closed


@test("codex 1: no `dry` (short of water) lets a great beast nearer than two looks any more: a flier 60 tiles off, a tile a tick, "
      "keeps every hatch shut")
def _():
    _lua, e = game()
    e.put(beast(e, 60, speed=100))
    e.SHAFT_WATCH.dry = True
    e.run(500)
    assert e.H[3].closed and e.H[4].closed


@test("codex 6, agy 1: a spell under `dry` keeps its marks and its end: a climber at 36 shut out, at 55 shut after two days")
def _():
    for to in (155, 136):
        _lua, e = game()
        u = beast(e, 85, False)
        e.put(u)
        e.SHAFT_WATCH.dry = True
        e.run(3000)
        assert e.H[3].closed and e.R.spell(3) is True
        e.run(150)
        assert not e.H[3].closed
        u.pos.x = to
        if to == 155:
            e.run(2000)
            assert not e.H[3].closed
            e.run(300)
            assert e.H[3].closed, "over, shut by the wide marks"
        else:
            e.run(11)
            assert e.H[3].closed
            u.pos.x = 190
            pulls = e.PULLS
            e.run(500)
            assert e.PULLS == pulls, "half a day shut, `dry` or not"


@test("codex 2: the first great beast of all, the hatches open and none known: seen within 10 ticks, not 100")
def _():
    _lua, e = game()
    e.run(3005)
    assert not e.H[3].closed and e.R.close_state().close is True
    e.put(beast(e, 60))
    e.run(11)
    assert e.H[3].closed


@test("codex 4: a second beast let off its chain, or come in another's place, the count unchanged: seen within 10 ticks")
def _():
    for how in ("chain", "place"):
        _lua, e = game()
        e.put(beast(e, 170))
        v = beast(e, 30, bid=6)
        v.flags1.chained = True
        if how == "place":
            v.great = False
        e.UNITS[2] = v
        e.run(3005)
        assert not e.H[3].closed, how
        if how == "chain":
            v.flags1.chained = False
        else:
            e.UNITS[2] = beast(e, 30, bid=7)
            e.df["global"].unit_next_id = 8
        e.run(11)
        assert e.H[3].closed, how


@test("codex 3: a lever that fails is no shutting: the hatch is shut by its flag; one that will not shut at all is an error the brain "
      "reads, no shut_at, and no spell for 28 days; a pull that did not take is not pulled again")
def _():
    for how in ("fails", "throws", "takes nothing", "stuck"):
        lua, e = game()
        lua.execute("""local env, how = ...
          local req = env.reqscript
          env.reqscript = function(n)
            if n == 'ai-util' then return {shut_door = function(b, on) if how ~= 'stuck' then env.H[b.id == 7 and 3 or 4].closed = on end end} end
            return req(n)
          end""", e, how)
        u = beast(e, 100)
        e.put(u)
        e.run(3000)
        e.R.spell(3)
        e.run(150)
        assert not e.H[3].closed
        lua.execute("""local env, how = ...
          env.pull = function() env.PULLS = env.PULLS + 1
            if how == 'throws' then error('no lever') end
            return how == 'takes nothing' end""", e, how)
        n, u.pos.x = e.PULLS, 138
        e.run(21)
        if how == "stuck":
            assert not e.H[3].closed and e.DATA.list[1].shaft_gate.shut_at is None
            e.run(100)
            assert "does not shut" in e.SHAFT_WATCH.error and e.R.close_state().late and e.R.spell(3) is False
        else:
            assert e.H[3].closed and e.DATA.list[1].shaft_gate.shut_at, how
            assert e.PULLS == n + 1, how


@test("a close look that never starts: the hatch the spell opened is shut again in the same tick, also when the record can't be read")
def _():
    for how in ("no timer", "no record"):
        lua, e = game()
        e.put(beast(e, 100))
        e.run(3000)
        e.R.spell(3)
        lua.execute("""local env, how = ...
          if how == 'no record' then
            local real, pull = env.watch_projects, env.pull
            env.pull = function(id) local ok = pull(id); env.watch_projects = function() error('unread') end; return ok end
          else
            local real = env.dfhack.timeout
            env.dfhack.timeout = function(n, w, f) if n == 10 then return nil end return real(n, w, f) end
          end""", e, how)
        e.run(105)
        assert e.PULLS >= 2 and e.H[3].closed and e.R.close_state().late, (how, e.PULLS)


@test("agy 2: a spell is not spent on the day a hatch stays shut at least: it does not begin before")
def _():
    _lua, e = game()
    u = beast(e, 170)
    e.put(u)
    e.run(300)
    assert not e.H[3].closed
    u.pos.x = 200
    e.run(700)
    assert e.H[3].closed and e.R.spell(3) is False
    e.run(600)
    assert e.R.spell(3) is True


@test("codex 8: a hatch shut by the well_shaft step books what it saw as the watcher does")
def _():
    src = (ROOT / "lua" / "ai-builder-wells-shaft.lua").read_text(encoding="utf-8")
    assert src.count("if hit then shaft_seen(p.id, hit, now) end") == 2 and "gate_mem(p.id).seen =" not in src
    lua, e = game()
    e.shaft_seen(3, lua.eval("{v = {great = true, mobile = true}}"), 500)
    e.SHAFT_WATCH.dry = True
    e.MEM[3].shut_at = 500
    assert e.shaft_hold(3, None, 700) == 1000, "the whole day over a flier, `dry` or not"
    e.shaft_seen(4, lua.eval("{v = {great = true, mobile = false}}"), 500)
    e.MEM[4].shut_at = 500
    assert e.shaft_hold(4, None, 700) == 0, "one that only walks comes up no shaft"


@test("no hatch open: no close look runs")
def _():
    _lua, e = game()
    e.put(beast(e, 100))
    e.run(200)
    assert e.H[3].closed and not e.R.close_state().close


# --- the third round ------------------------------------------------------------------------------------

def opened(d=100, flier=True, **k):
    lua, e = game()
    u = beast(e, d, flier, **k)
    e.put(u)
    e.run(3000)
    assert e.R.spell(3) is True
    e.run(150)
    assert not e.H[3].closed
    return lua, e, u


BOOK = "local s = ...; s = s['ai-overseer/shaft_spell']; return s and s.id"


def book(lua, e):
    return lua.execute(BOOK, e.SAVED)


@test("3.1 the ten-tick timer is lost, or looks come 16 ticks apart: the second clock (frames) shuts the hatch within 26 ticks, the beast "
      "a tile a tick from 41 tiles not there yet; the 100-tick watcher stopped too")
def _():
    for how in ("lost", "slow"):
        for phase in range(10):
            lua, e, u = opened()
            e.run(phase)
            if how == "lost":
                lua.execute("local e = ...; for i = #e.TIMERS, 1, -1 do e.TIMERS[i] = nil end", e)
            else:
                lua.execute("""local e = ...; for i = #e.TIMERS, 1, -1 do e.TIMERS[i] = nil end
                    local real = e.dfhack.timeout
                    e.dfhack.timeout = function(n, k, f) return real(n == 10 and k == 'ticks' and 16 or n, k, f) end
                    real(16, 'ticks', e.R.close_tick)""", e)
            begun, seen = int(e.NOW), []

            def move(now):
                u.pos.x = 100 + max(0, 41 - (now - begun))
                if e.H[3].closed and not seen:
                    seen.append(u.pos.x - 100)
            e.run(41, move)
            assert seen and seen[0] >= 14, (how, phase, seen)
            assert e.R.close_state().late


@test("3.1 the map is loaded with the hatch open: it is on the book in the save, and shut by the load, wherever the beast is; then off the book")
def _():
    lua, e, _u = opened()
    assert book(lua, e) == 3
    e.dfhack.onStateChange["ai-shaft-reach"](e.SC_MAP_UNLOADED)
    lua.execute("""local e, src = ...
      for i = #e.TIMERS, 1, -1 do e.TIMERS[i] = nil end
      for i = #e.FRAMES, 1, -1 do e.FRAMES[i] = nil end
      e.SHAFT_WATCH = {on = false}
      WATER = setmetatable({reqscript = function(n) if n == 'ai-shaft-reach' then return e.R elseif n == 'ai-builder' then return e end error(n) end}, {__index = _G})
      e.load_projects = function() return e.DATA end
      assert(load(src, 'water', 't', WATER))()""", e, (ROOT / "lua" / "ai-feat-water.lua").read_text(encoding="utf-8"))
    assert not e.H[3].closed
    lua.execute("pcall(WATER.FEATURE.on_load)")
    assert e.H[3].closed and e.SHAFT_WATCH.on is True, "shut at once, and the watcher runs"
    e.run(20)
    assert book(lua, e) is None
    # no book to be written: no spell
    _lua, e = game()
    e.put(beast(e, 100))
    e.run(3000)
    e.dfhack.persistent.saveSiteData = lambda *a: None
    assert e.R.spell(3) is False


@test("3.2 a beast that can't be judged inside the look is no clear look: the hatch shut, another open one's danger still met")
def _():
    for how in ("flags", "great"):
        lua, e, u = opened()
        lua.execute("""local e, u, how = ...
          if how == 'flags' then u.enemy = nil return end
          local real, n = e.dfhack.units.isGreatDanger, 0
          e.shaft_threats_real = e.shaft_threats
          e.shaft_threats = function(w, units)
            if not units then return e.shaft_threats_real(w) end
            e.dfhack.units.isGreatDanger = function() error('unread') end
            local a, b = e.shaft_threats_real(w, units)
            e.dfhack.units.isGreatDanger = real
            return a, b
          end""", e, u, how)
        e.run(11)
        assert e.H[3].closed and e.R.close_state().late, how


@test("3.3 a hatch that does not shut stays on the book, is tried again every look though the beast is far or gone, no other opened "
      "meanwhile; off the book once its flag reads shut")
def _():
    lua, e, u = opened()
    lua.execute("""local e = ...
      e.REAL, e.TRIES = e.pull, 0
      e.pull = function() e.TRIES = e.TRIES + 1; return true end""", e)
    e.R.distrust(e.NOW, "a test")
    assert not e.H[3].closed and book(lua, e) == 3
    u.pos.x = 300
    e.put(None)
    n = e.TRIES
    e.run(1500)
    assert e.TRIES > n + 20 and book(lua, e) == 3 and e.R.close_state().ending
    assert e.H[4].closed and e.shaft_hold(4, None, e.NOW) > 0 and e.shaft_hold(3, None, e.NOW) > 0
    lua.execute("local e = ...; e.pull = e.REAL", e)
    e.run(30)
    assert e.H[3].closed and book(lua, e) is None and e.R.close_state().ending is None
    lua, e, _u = opened()                       # a flag that can't be read is not shut
    lua.execute("local e = ...; e.H[3].b = nil", e)
    e.R.spell(False)
    e.run(30)
    assert book(lua, e) == 3


@test("3.4 however it ends (two days, the brain's word, the clock gone back, the reach switched off), a beast 120 tiles off or none: shut, "
      "not left to the wide marks (109)")
def _():
    for how in ("days", "word", "clock", "off"):
        for far in (120, None):
            lua, e, u = opened()
            u.pos.x = 220
            if far is None:
                e.put(None)
            e.run(20)
            assert not e.H[3].closed
            if how == "days":
                e.run(2280)
            elif how == "word":
                assert e.R.spell(False) is True
            elif how == "clock":
                e.NOW -= 5000
                e.run(15)
            else:
                e.R.set(False)
            assert e.H[3].closed and book(lua, e) is None, (how, far)


@test("3.5 one shaft: with 3 chosen, 4 is not opened by the watcher though the beast has gone far beyond every mark, marked or not; after the spell it is")
def _():
    _lua, e, u = opened(85)
    u.pos.x = 300
    e.run(1500)
    assert not e.H[3].closed and e.H[4].closed
    assert e.shaft_hold(4, None, e.NOW) > 0
    e.run(4000)
    assert not e.H[4].closed


@test("3.6 exactly 65 tiles opens, 64 does not; 41 stays, 40 shuts")
def _():
    for d, yes in ((65, True), (64, False)):
        _lua, e = game()
        e.put(beast(e, d))
        e.run(3000)
        e.R.spell(3)
        e.run(150)
        assert e.H[3].closed is not yes, d
    _lua, e, u = opened()
    u.pos.x = 141
    e.run(25)
    assert not e.H[3].closed
    u.pos.x = 140
    e.run(11)
    assert e.H[3].closed


# --- the brain -----------------------------------------------------------------------------------------

def row(pid, d, close=None, need=134, climber=True, **k):
    """A shaft shut for Nightgutters by its reach alone, as Monastery's of 1 Granite 254."""
    name = 'Omus Anuon "Nightgutters", Forgotten Beast'
    g = G.gate(project_id=pid, x=100 + pid, shaft_hatch={"x": 101 + pid, "y": 121, "z": 143}, shut_hold=567,
               watch_near={"id": 16550, "name": name, "d": d, "reach": need, "great": True, "climber": climber, "mobile": True, "by_reach": True},
               reach={"on": True, "read": True, "clear": False, "great": [{"id": 16550, "name": name, "d": d, "need": need}],
                      "close": {"close": False} if close is None else close})
    g.update(k)
    return g


def patient(s, timer):
    s["thirst"] = {"list": [{"id": 1, "name": "Zasit", "reason": "injured", "timer": timer, "level": "thirsty"}]}
    return s


class on:
    def __init__(self, v):
        self.v = v

    def __enter__(self):
        self.was = PLANNER_CONFIG.get("water_shaft_spell_on")
        PLANNER_CONFIG["water_shaft_spell_on"] = self.v

    def __exit__(self, *a):
        PLANNER_CONFIG["water_shaft_spell_on"] = self.was


@test("the spell is off as a whole: Monastery's patient, parched or dying, opens nothing over a climber; with the switch on one shaft, never `dry`")
def _():
    for timer in (36000, 60000):
        s = patient(G.state(row(52, 107), row(56, 105), wells=2, patients=1), timer)
        p, _n = G.run(s)
        assert not p, [x.action for x in p]
    with on(True):
        p, _n = G.run(s)
        assert [x.action for x in p] == [{"type": "well_shaft", "close": False, "spell": 52}], [x.action for x in p]
        s = patient(G.state(row(52, 60), row(56, 60), wells=2, patients=1), 60000)
        p, _n = G.run(s)
        assert not p, ("a beast within 65: shut, whoever thirsts", [x.action for x in p])
        s = patient(G.state(row(52, 107, close={"spell": 52, "close": True}), wells=1, patients=1), 60000)
    p, _n = G.run(s)
    assert p and p[0].action["spell"] is False, "switched off while one runs: ended"


@test("the spell: off as shipped and on trial; on, a thirsty patient has one shaft opened, the farthest; not a dry one, not with a beast "
      "within 65, not while the close look is not trusted or rests, not with other water")
def _():
    from switches_off import TRIAL
    assert PLANNER_CONFIG["water_shaft_spell_on"] is False and "water_shaft_spell_on" in TRIAL
    make = lambda *g, **k: patient(G.state(*g, wells=k.pop("wells", len(g)), patients=1), k.pop("timer", 26000))  # noqa: E731
    p, _n = G.run(make(row(52, 107), row(56, 105)))
    assert not any("spell" in x.action for x in p)
    with on(True):
        p, _n = G.run(make(row(52, 65)))
        assert [x.action.get("spell") for x in p] == [52], "opened from 65, as the bridge opens it"
        clear = row(56, 140, watch_near=None, shut_hold=400)
        clear["reach"]["clear"] = True
        p, _n = G.run(make(row(52, 107), clear))
        assert not any("spell" in x.action for x in p), ("one the ordinary marks let open comes first", [x.action for x in p])
        p, _n = G.run(make(row(52, 107), row(56, 105)))
        assert [x.action for x in p] == [{"type": "well_shaft", "close": False, "spell": 52}], [x.action for x in p]
        assert "107 tiles off" in p[0].reason and "Zasit" in p[0].reason, p[0].reason
        for bad in (make(row(52, 64)), make(row(52, 107, close={"ending": "x"})), make(row(52, 107, close={"late": "x"})), make(row(52, 107, close={"rest": 300})),
                    make(row(52, 107, close={}, watch_error="x")), make(row(52, 107), timer=20000), make(row(52, 107), wells=2),
                    make(row(52, 107, shut_hold=900)), make(row(52, 107, digging=True))):
            p, _n = G.run(bad)
            assert not any("spell" in x.action for x in p), [x.action for x in p]
        s = make(row(52, 107), row(56, 105))
        s["env_hazards"] = {"frost": {"wells": [{"x": 153, "y": 121, "z": 156, "water": "dry"}]}}
        p, _n = G.run(s)
        from planner_wells_caverns import _frost_wells
        assert _frost_wells(s), "the dry well is read"
        assert [x.action.get("spell") for x in p] == [56], [x.action for x in p]


@test("a spell that runs is left alone (no `dry` for its hold), and ended once nobody thirsts")
def _():
    run = {"close": True, "spell": 52, "left": 2000}
    with on(True):
        a = row(52, 107, close=run, watch_near=None, shut_hold=300)
        b = row(56, 105, close=run)
        a["reach"]["clear"] = True
        s = patient(G.state(a, b, wells=2, patients=1), 27000)
        p, _n = G.run(s)
        assert not p, [x.action for x in p]
        a["shut_hold"] = 0
        p, _n = G.run(s)
        assert [x.action for x in p] == [{"type": "well_shaft", "close": False}], [x.action for x in p]
        a["gate"] = "open"
        s["thirst"] = {"list": []}
        p, _n = G.run(s)
        assert p and p[0].action.get("spell") is False, [x.action for x in p]


@test("codex 5, 7: a dry, locked or unfinished well is no water: it does not stand in the way of the one that is, nor takes its spell")
def _():
    with on(True):
        for bad in ({"door_locked": True}, {"digging": True}, {"held": True}):
            n = 2 if "door_locked" in bad else 1
            s = patient(G.state(row(52, 120, watch_near=None, gate="open", **bad), row(56, 105), wells=n, patients=1), 36000)
            p, _n = G.run(s)
            assert [x.action.get("spell") for x in p] == [56], (bad, [x.action for x in p])
            s = patient(G.state(row(52, 120, **bad), row(56, 105), wells=n, patients=1), 36000)
            p, _n = G.run(s)
            assert [x.action.get("spell") for x in p] == [56], (bad, [x.action for x in p])
        s = patient(G.state(row(52, 120), row(56, 105), wells=2, patients=1), 36000)
        s["projects"]["open"] = [{"id": 52, "kind": "well", "phase": "furnish"}]
        p, _n = G.run(s)
        assert [x.action.get("spell") for x in p if x.action.get("type") == "well_shaft"] == [56], [x.action for x in p]


@test("agy 4: a call that shuts a hatch begins no spell (it would open nothing); the next one does")
def _():
    near = {"id": 3, "name": "Troll", "d": 10, "mobile": True, "climber": True}
    s = patient(G.state(row(52, 107), row(56, 105, gate="open", door_locked=True, watch_near=near), wells=2, patients=1), 36000)
    with on(True):
        p, _n = G.run(s)
    assert p[0].action["close"] is True and "spell" not in p[0].action, p[0].action


@test("agy 5: a spell ended is a step done, whatever the hatches had to do; the lever of a hatch is set by the hatch before a pull")
def _():
    need_lua()
    src = (ROOT / "lua" / "ai-bridge-actions.lua").read_text(encoding="utf-8")
    fn = src[src.index("function act_well_shaft(a)"):]
    fn = fn[:fn.index("\nend\n") + 5]
    lua = T.LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""RAN = true
      function reject(e) return {ok = false, error = e} end
      function reqscript(n) if n == 'ai-shaft-reach' then return {spell = function(v) return RAN end, set = function() end} end
        return {well_shaft_step = function() return {ok = false, rejected = true, error = 'nothing to do: open', wells = {}} end} end
""" + fn)
    act = lambda **k: lua.globals().act_well_shaft(lua.table_from({"close": False, **k}))  # noqa: E731
    assert act(spell=False).ok is True and act(spell=3).ok is False and act().ok is False
    lua.execute("RAN = false")
    assert act(spell=False).ok is False
    src = (ROOT / "lua" / "ai-builder-cistern-status.lua").read_text(encoding="utf-8")
    fn = src[src.index("function lever_in_step("):]
    fn = fn[:fn.index("\nend\n") + 5]
    lua.execute("""HATCH = {door_flags = {closed = false}, getType = function() return 5 end}
      LEVER = {state = 0, linked_mechanisms = {[0] = {}, [1] = nil}}
      setmetatable(LEVER.linked_mechanisms, {__len = function() return 1 end})
      df = {building = {find = function() return LEVER end}, building_type = {Hatch = 5, Floodgate = 6}, general_ref_type = {BUILDING_HOLDER = 1}}
      dfhack = {items = {getGeneralRef = function() return {getBuilding = function() return HATCH end} end}}
""" + fn)
    lua.execute("lever_in_step(1)")
    assert lua.eval("LEVER.state") == 1, "an open hatch: the next pull shuts it"


if __name__ == "__main__":
    finish()
