"""(0.106 hooks-lua) The Lua half of the feature files: lua/ai-feat-<name>.lua
loaded and merged into the bridge by lua/ai-bridge-features.lua. Two dummy
features are written beside a copy of lua/ in a temporary folder; the real hub
runs there, in Lua 5.3, with a reqscript that keeps a module's environment
across a reload as DFHack's does.

    python tests/test_106_hooks_lua.py
"""

from __future__ import annotations

import re
import shutil
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402

LUA_DIR = ROOT / "lua"
HUB = (LUA_DIR / "ai-bridge.lua").read_text(encoding="utf-8")
VERSION = re.search(r"^BRIDGE_VERSION = '([^']+)'", HUB, re.M).group(1)
NAMES = ("upkeep, squadown, alarm, weres, gates, caverns, arrivals, gear, muster, moods, safety, trade, benches, "
         "wood, built, homes, missions, speed, farms, saga, sixpage, seasons, artifacts, drop, fps, scenario, "
         "firstyear, siege, years, bait, naming, renewal, depot, ambush, grandplan, donow, tree, marks, smooth, "
         "decor, parley, health, seal, defence, water, stores, crafts, bees, sheltered_hives, potash, cartline, zoo, ruler-stance, "
         "showhalls, showpieces, mansions, dig_crew, finished, bench_crew, idle, works_finish, court, way_back, "
         "taverns, reuse, dormuse, seats, asdug, cottage_court, world, friends, freetime, repairs, lone_builder, beastgate, "
         "stages, water_safe, stairs, halls_forms, work_places, links, inner_bridge, receiving, inner_core, cells, wards, shrine, memorial_row, "
         "fire_deck, walled_yards, flush_roof, siege_aftermath, apron_canopy, ore_monument, dry_front, counter_kit").split(", ")

GAME = r"""
local dir = ...
local G = {map = true, halted = false, out = nil, action = nil, timers = {}, mtimes = {}, now = 1000, log = {}}
local json = {decode = function() return G.action end, encode = function(t) G.out = t return '' end, encode_file = function(t) G.state = t end}
local utils = {invert = function(t) local o = {} for i, v in ipairs(t) do o[v] = i end return o end}
SC_MAP_LOADED, SC_MAP_UNLOADED = 3, 4
local envs = {}
local dfhack = {onStateChange = {}, internal = {scripts = {}},
  getDFPath = function() return '/df' end, getDFHackVersion = function() return 'x' end, getDFVersion = function() return 'y' end,
  isMapLoaded = function() return G.map end, isWorldLoaded = function() return G.map end,
  world = {isFortressMode = function() return G.map end},
  timeout = function(n, unit, fn) G.timers[#G.timers + 1] = fn return #G.timers end,
  timeout_active = function() return nil end,
  findScript = function(n) local p = dir .. '/' .. n .. '.lua' local f = io.open(p) if f then f:close() return p end end,
  filesystem = {mkdir_recursive = function() end, mtime = function(p) return G.mtimes[p:match('([%w-]+)%.lua$')] or 1 end},
  units = {getCitizens = function() return {} end}}
local df = {global = {cur_year = 1, cur_year_tick = 0, pause_state = true, plotinfo = {site_id = 1}, enabler = {calculated_fps = 1},
                      world = {cur_savegame = {save_dir = 'r'}}}}
local fakes = {['ai-status'] = {is_halted = function() return G.halted end},
               ['ai-util'] = {fort_id = function() return 'f' end, report_ctx_begin = function() end, report_ctx_end = function() end,
                              module_flags_reset = function() end}}
G.fakes = fakes
local function base(env)
  env._G = env
  env.dfhack, env.df, env.qerror, env.print = dfhack, df, error, function() end
  env.os = setmetatable({time = function() return G.now end}, {__index = os})
  env.G = G
  env.require = function(n) return n == 'json' and json or n == 'utils' and utils or error('no ' .. n) end
  env.reqscript = G.reqscript
  return env
end
-- DFHack's: the same environment run again when the file changes; a load that
-- threw is not tried again until then (the half-run environment handed back)
function G.reqscript(n)
  if fakes[n] then return fakes[n] end
  local p = dfhack.findScript(n)
  if not p or not n:find('^ai%-feat%-') then return {PART_VERSIONS = {}} end
  local s = dfhack.internal.scripts[p]
  local mt = dfhack.filesystem.mtime(p)
  if s and s.mtime == mt then return s.env end
  s = s or {env = base(setmetatable({}, {__index = _G}))}
  s.mtime = mt
  dfhack.internal.scripts[p] = s
  assert(loadfile(p, 't', s.env))()
  return s.env
end
local env = base(setmetatable({}, {__index = _G}))
function G.run(...)
  env.dfhack_flags = {module = select('#', ...) == 0}
  assert(loadfile(dir .. '/ai-bridge.lua', 't', env))(...)
  return G.out
end
function G.act(a) G.action = a return G.run('act', '{}') end
G.run()
G.env, G.dfhack = env, dfhack
-- a report of these sections alone (the rest need a whole fort)
function G.report(tier)
  local b = env.build_state
  env.get_dwarves = function() return {total = 0}, nil end
  env.stale_parts = function() return G.stale or {} end
  local keep = {bridge_version = 1, stale_parts = 1, features = 1, dummy_a = 1, dummy_b = 1}
  for n in pairs(env.SECTIONS) do if not keep[n] then env.SECTIONS[n] = function() return {} end end end
  return b(false, tier)
end
return G
"""

A = """--@module = true
PART_VERSION = 'VERSION'
local n = {}
FEATURE = {
  name = 'upkeep',
  actions = {
    dummy_act = function(a) return {ok = true, dry = a.dry_run == true} end,
    dummy_free = function(a) return {ok = true} end,
    dummy_throw = function(a) error('boom') end,
    dummy_nil = function(a) end,
  },
  dry_ok = {'dummy_act'},
  halted_ok = {'dummy_free'},
  sections = {dummy_a = function(ctx) return {tier = ctx.tier} end, dummy_b = function() error('bad read') end},
  pulse = {'dummy_a'},
  on_load = function() table.insert(G.log, 'upkeep on') end,
  on_unload = function() table.insert(G.log, 'upkeep off') end,
}
""".replace("VERSION'", VERSION + "'")
B = """--@module = true
PART_VERSION = '%s'
FEATURE = {name = 'alarm', actions = {other_act = function() return {ok = true} end},
           on_load = function() table.insert(G.log, 'alarm on') end,
           on_unload = function() table.insert(G.log, 'alarm off') end}
""" % VERSION


class Game:
    def __init__(self, **files):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        for p in LUA_DIR.glob("ai-bridge*.lua"):
            shutil.copy(p, self.dir)
        for n, text in files.items():
            self.write(n, text)
        self.L = LuaRuntime(unpack_returned_tuples=True)
        self.G = self.L.execute(GAME, self.dir.as_posix())
        self.M = self.G.env

    def write(self, name, text, mtime=None):
        (self.dir / f"ai-feat-{name}.lua").write_text(text, encoding="utf-8")
        if mtime:
            self.G.mtimes[f"ai-feat-{name}"] = mtime

    def act(self, **a):
        return self.G.act(self.L.table_from(a))

    def failed(self):
        return {f.name: f.error for f in self.M.FEATURES_FAILED.values()}

    def log(self):
        out = list(self.G.log.values())
        self.G.log = self.L.table()
        return out


def names(t):
    return list(t.values()) if t is not None else []


@test("the fixed list is INTERFACE.md's; no feature file at all: nothing merged, nothing failed")
def _():
    g = Game()
    assert names(g.M.FEATURE_NAMES) == NAMES
    assert names(g.M.FEATURES) == [] and g.failed() == {}


@test("two features: actions run, a dry run only where listed, halted only where listed, a throw is an answer")
def _():
    g = Game(upkeep=A, alarm=B)
    assert names(g.M.feature_names()) == ["upkeep", "alarm"], g.failed()
    r = g.act(type="dummy_act", dry_run=True)
    assert r.ok and r.dry and r.action == "dummy_act"
    assert g.act(type="other_act").ok
    r = g.act(type="other_act", dry_run=True)
    assert not r.ok and "no dry run" in r.error
    r = g.act(type="dummy_throw")
    assert r.ok is False and "feature upkeep" in r.error and "boom" in r.error, r.error
    r = g.act(type="dummy_nil")
    assert r.ok is False and "no answer" in r.error
    g.G.halted = True
    assert g.act(type="other_act").halted and g.act(type="dummy_act").halted
    assert g.act(type="dummy_free").ok and g.act(type="dummy_act", dry_run=True).ok


@test("sections: in the full report, the pulse only where listed; one that throws leaves its error; run after run "
      "merges once")
def _():
    g = Game(upkeep=A)
    full = g.G.report("daily")
    assert full.dummy_a.tier == "daily" and "bad read" in full.dummy_b.error
    for _ in range(3):
        g.G.run("version")
    p = g.G.report("pulse")
    assert p.dummy_a.tier == "pulse" and p.dummy_b is None
    pulse = names(g.M.PULSE_SECTIONS)
    assert len(pulse) == len(set(pulse)), pulse


@test("bridge_version, stale_parts and features are in the full report and the pulse; a stale part is seen by the "
      "brain's check in the very next report")
def _():
    from bridge import version_mismatch
    g = Game(upkeep=A, alarm="FEATURE = = 1")
    for tier in ("daily", "pulse"):
        s = g.G.report(tier)
        assert s.bridge_version == VERSION and names(s.stale_parts) == [], tier
        assert names(s.features.loaded) == ["upkeep"], tier
        assert [f.name for f in s.features.failed.values()] == ["alarm"], tier
    g.G.stale = g.L.table_from(["ai-x (0.1)"])
    s = g.G.report("pulse")
    assert names(s.stale_parts) == ["ai-x (0.1)"]
    assert "ai-x (0.1)" in version_mismatch({"bridge_version": VERSION, "stale_parts": names(s.stale_parts)}, VERSION)


@test("stale_parts: a feature of another version or without a mark is listed as any part; a broken one is not (it "
      "must not stop the brain)")
def _():
    g = Game(upkeep=A.replace(VERSION, "0.0.1"), alarm=B.replace("PART_VERSION", "X"), gear="error('boom')")
    assert names(g.M.stale_features()) == ["ai-feat-upkeep (0.0.1)", "ai-feat-alarm (no version mark)"]
    all_stale = names(g.M.stale_parts())
    assert names(g.M.feature_names()) == [] and g.M.ACTIONS.dummy_act is None      # not merged, not started
    g.G.run("status")
    assert g.log() == []
    assert set(names(g.M.stale_features())) <= set(all_stale) and not [x for x in all_stale if "feat-gear" in x]
    g = Game(upkeep=A, alarm=B)
    assert names(g.M.stale_features()) == []


@test("version and modules name a broken feature; the rest of the bridge and the other features work")
def _():
    g = Game(upkeep="local x = = 1", alarm=B)
    fakes = g.L.eval("function(G) G.fakes['ai-layouts'] = {KINDS = {}, STOCKPILES = {}, WORKSHOPS = {}, PART_VERSIONS = {}} end")
    fakes(g.G)
    v = g.G.run("version")
    assert v.ok, v.error
    assert names(v.features) == ["alarm"]
    bad = {f.name: f.error for f in v.features_failed.values()}
    assert list(bad) == ["upkeep"] and "unexpected symbol" in bad["upkeep"], bad
    assert g.act(type="other_act").ok
    m = g.G.run("modules")
    assert not m.ok and "ai-feat-upkeep" in [f.name for f in m.failed.values()]


@test("a name already taken is an error: an action or section of the bridge, one of another feature, the report's own; "
      "that feature is left out whole")
def _():
    def one(body):
        return Game(upkeep=A, alarm=f"PART_VERSION = '{VERSION}'\nFEATURE = {{name = 'alarm', {body}}}")
    fn = "function() return {ok = true} end"
    for body, said in (
            (f"actions = {{fresh = {fn}, unpause = {fn}}}", "'unpause' is already taken (the bridge's own)"),
            (f"actions = {{dummy_act = {fn}}}", "'dummy_act' is already taken (by the feature upkeep)"),
            (f"sections = {{date = {fn}}}", "'date' is already taken"),
            (f"sections = {{perf = {fn}}}", "'perf' is already taken"),
            (f"sections = {{dummy_a = {fn}}}", "(by the feature upkeep)"),
            ("dry_ok = {'dig'}", "dry_ok names 'dig'"),
            ("halted_ok = {'unpause'}", "halted_ok names 'unpause'"),
            ("pulse = {'nosuch'}", "pulse names 'nosuch'"),
            ("actions = {x = 3}", "actions.x is not a function"),
            ("sections = 3", "sections is not a table")):
        g = one(body)
        assert said in g.failed().get("alarm", ""), (body, g.failed())
        assert names(g.M.feature_names()) == ["upkeep"] and g.M.ACTIONS.fresh is None
    assert "FEATURE.name" in Game(alarm=A).failed()["alarm"]
    assert "no FEATURE table" in Game(alarm="x = 1").failed()["alarm"]


@test("on_load once a loaded map, on_unload at its unload, on_load again at the next load, with no command between")
def _():
    g = Game(upkeep=A, alarm=B)
    assert g.log() == []                              # loaded as a module: no command yet
    for _ in range(3):
        g.G.run("halt", "show")
    assert g.log() == ["upkeep on", "alarm on"]
    change = g.G.dfhack.onStateChange["ai-bridge-features"]
    g.G.map = False
    change(4)
    g.G.run("status")
    assert g.log() == ["alarm off", "upkeep off"]
    g.G.map = True
    change(3)
    g.G.timers[len(g.G.timers)]()
    assert g.log() == ["upkeep on", "alarm on"]


@test("a feature's file changed with the map loaded: the old on_unload, then the new on_load, once; broken or gone: "
      "unloaded")
def _():
    g = Game(upkeep=A, alarm=B)
    g.G.run("status")
    g.log()
    g.write("upkeep", A.replace("upkeep on", "new on"), mtime=2)
    g.G.run("status")
    g.G.run("status")
    assert g.log() == ["upkeep off", "new on"]
    g.write("upkeep", "oops(", mtime=3)
    g.G.run("status")
    assert g.log() == ["upkeep off"] and "upkeep" in g.failed()
    (g.dir / "ai-feat-alarm.lua").unlink()
    g.G.run("status")
    assert g.log() == ["alarm off"]


@test("a feature that threw as it loaded stays broken though DFHack hands its half-run module back; it is loaded "
      "afresh after a minute, or at once when its file changes")
def _():
    half = A + "\nif not G.ready then error('needs another file') end\n"
    g = Game(upkeep=half)
    g.G.run("status")
    assert "needs another file" in g.failed()["upkeep"] and g.log() == []
    g.G.ready = True
    g.G.run("status")
    assert "upkeep" in g.failed()
    g.G.now += 61
    g.G.run("status")
    assert g.failed() == {} and g.log() == ["upkeep on"]


@test("a file that changed and makes no FEATURE now does not go on with its old table (its environment is kept)")
def _():
    g = Game(upkeep=A)
    g.G.run("status")
    g.log()
    g.write("upkeep", f"PART_VERSION = '{VERSION}'", mtime=2)
    for _ in range(2):
        g.G.run("status")
        assert "no FEATURE" in g.failed()["upkeep"]
    assert g.log() == ["upkeep off"]


@test("an on_unload that throws is reported and the new file still takes over")
def _():
    g = Game(upkeep=A.replace("on_unload = function()", "on_unload = function() error('stuck')"))
    g.G.run("status")
    g.log()
    g.write("upkeep", A, mtime=2)
    g.G.run("status")
    assert g.log() == ["upkeep on"]
    e = g.G.report("pulse").features.unload_errors
    assert "stuck" in e[1].error


@test("the first act and state after a map load run with on_load done")
def _():
    g = Game(upkeep=A.replace("return {ok = true, dry", "return {ok = true, n = #G.log, dry"))
    assert g.act(type="dummy_act").n == 1


@test("a section's value that JSON can't hold is its error, not the report's loss; a table shared twice is fine")
def _():
    body = "sections = {s = function() %s end}"
    for code, said in (("local t = {}; t.t = t; return {t}", "inside itself"), ("return {f = print}", "a function"),
                       ("return {[{}] = 1}", "a key")):
        g = Game(alarm=f"PART_VERSION = '{VERSION}'\nFEATURE = {{name = 'alarm', {body % code}}}")
        assert said in g.M.SECTIONS.s().error, code
    g = Game(alarm=f"PART_VERSION = '{VERSION}'\nFEATURE = {{name = 'alarm', {body % 'local t = {1}; return {t, t}'}}}")
    assert g.M.SECTIONS.s()[0][1][1] == 1


@test("halted: the cavern way's gate may be shut; it is not built, opened or plugged")
def _():
    g = Game()
    g.L.eval("""function(G) local done = function() return {ok = true} end
        G.fakes['ai-cavern-way'] = {set_gate = done, build_step = done}
        G.fakes['ai-cavern-plug'] = {act = done} end""")(g.G)
    assert g.act(type="cavern_way", step="plug").ok
    g.G.halted = True
    assert g.act(type="cavern_way", step="shut").ok
    for step in ("plug", "build", "open"):
        assert g.act(type="cavern_way", step=step).halted, step


@test("an on_load that throws is reported and tried again after a minute; the command still answers")
def _():
    g = Game(upkeep=A.replace("on_load = function()", "on_load = function() if not G.ready then error('no timer') end"))
    r = g.G.run("halt", "show")
    assert r.ok, r.error
    e = g.G.report("pulse").features.load_errors
    assert [f.name for f in e.values()] == ["upkeep"] and "no timer" in e[1].error
    g.G.ready = True
    g.log()
    g.G.run("status")
    assert g.log() == []
    g.G.now += 61
    g.G.run("status")
    assert "upkeep on" in g.log() and len(g.G.report("pulse").features.load_errors) == 0


@test("the repository's own feature files: in the list, a module, marked with this version")
def _():
    for p in LUA_DIR.glob("ai-feat-*.lua"):
        src = p.read_text(encoding="utf-8")
        assert p.stem[len("ai-feat-"):] in NAMES, p.name
        assert re.search(r"^--@\s*module\s*=\s*true", src, re.M), p.name
        assert re.findall(r"^PART_VERSION = '([^']+)'", src, re.M) == [VERSION], p.name
        assert p.stat().st_size < 60_000, p.name


@test("room: the catalog and the hub have at least 2,000 bytes before 60,000")
def _():
    for n in ("ai-bridge", "ai-bridge-catalog", "ai-bridge-features"):
        assert (LUA_DIR / f"{n}.lua").stat().st_size <= 58_000, n


@test("(cross) the watchdog: its own frame timer, one at a time, calls each feature's ensure and vault_rescue with no bridge call; "
      "a feature gone or broken leaves the rescue running; a failed booking is started again by the next event")
def _():
    text = A.replace("  on_load =", "  ensure = function() table.insert(G.log, 'ensure') if G.bad then error('no timer') end end,\n  on_load =")
    g = Game(upkeep=text)
    g.L.execute("local G = ...; G.fakes['ai-werecells'] = {vault_rescue = function() table.insert(G.log, 'rescue') end}; "
                "G.dfhack.timeout_active = function(id) return G.timers[id] and true or nil end", g.G)
    g.L.execute("""local G = ...; G.tick = function()      -- every booked timer fired once
        local due = G.timers; G.timers = {}; for _, f in pairs(due) do f() end end""", g.G)
    g.act(type="dummy_act")
    g.log()
    for _i in range(3):
        g.G.tick()
        assert g.log() == ["ensure", "rescue"], _i
    g.G.bad = True
    g.G.tick()
    assert "rescue" in g.log() and "no timer" in g.M.features_section().load_errors[1].error
    # an update that does not load: the feature is off, the rescue goes on
    g.write("upkeep", "error('half')", mtime=2)
    g.act(type="other")
    assert g.log() == ["upkeep off"]
    g.G.tick()
    assert g.log() == ["rescue"]
    # the booking fails once: the next pause or menu starts it again
    g.L.execute("local G = ...; G.keep = G.dfhack.timeout; G.dfhack.timeout = function() return nil end", g.G)
    g.G.tick()
    g.G.tick()
    assert g.log() == ["rescue"]
    g.L.execute("local G = ...; G.dfhack.timeout = G.keep; G.dfhack.onStateChange['ai-bridge-features'](99)", g.G)
    g.G.tick()
    assert g.log() == ["rescue"]
    g.G.map = False
    g.G.tick()
    assert g.log() == []


if __name__ == "__main__":
    finish()
