"""(0.106 speed) The full report's repeated reads: the same answers, fewer calls
into the game.

The 5 Dec run (six forts, 0.105.150): the median full report went from 426-470 ms
in the first quarter to 924-1210 ms in the last, spread over some 40 sections.
What they share is measured here on fakes that count every read: the save's
records (JSON) decoded at each call, an item's flags read one by one, every
miasma flow measured against every citizen, the buildings walked again for each
type, and each sliced walk with a slice of its own.

"Old" is the code of commit 0e7504e where this clone has it; without it those
comparisons are made against the same code with the reads switched off.

    python tests/test_106_speed.py
"""

from __future__ import annotations

import random
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, skip, test  # noqa: E402

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402
from lua_modules_util import UTIL_SRC, bridge_later_parts, bridge_part_src  # noqa: E402

BASE = "0e7504e"
FLAG_NAMES = ["on_ground", "in_job", "hostile", "in_inventory", "removed", "in_building", "dead_dwarf", "rotten",
              "spider_web", "construction", "encased", "murder", "foreign", "trader", "owned", "garbage_collect",
              "artifact", "forbid", "dump", "on_fire", "melt"]


class Flags:
    """An item's flags as DFHack hands them: an object, not a table; every read counted."""
    reads = 0

    def __init__(self, *names):
        self.__dict__["names"] = frozenset(names)

    def __getattr__(self, k):
        if k.startswith("__"):
            raise AttributeError(k)
        Flags.reads += 1
        if k == "whole":
            return sum(1 << FLAG_NAMES.index(n) for n in self.names)
        if k not in FLAG_NAMES:
            raise AttributeError(k)
        return k in self.names


WORLD = r"""
local W = {persist = {}, decodes = 0, writes = 0, holder = 0, get_type = 0, mods = {}}
local function deep(v)
    if type(v) ~= 'table' then return v end
    local o = {}
    for k, x in pairs(v) do o[k] = deep(x) end
    return setmetatable(o, getmetatable(v))
end
-- the save: a text per key, and what that text decodes to
function W.save(key, value) W.rev = (W.rev or 0) + 1; W.persist[key] = {raw = 'text ' .. W.rev, value = deep(value)} end
local env = setmetatable({}, {__index = _G})
env.dfhack = {
    persistent = {
        getSiteDataString = function(k) return W.persist[k] and W.persist[k].raw or nil end,
        getSiteData = function(k, default)
            if not W.persist[k] then return default end
            W.decodes = W.decodes + 1
            return deep(W.persist[k].value)
        end,
        saveSiteData = function(k, v) W.writes = W.writes + 1; W.save(k, v) end,
    },
    items = {getHolderUnit = function(it) W.holder = W.holder + 1; return it.carrier end},
    units = {getCitizens = function() return {} end},
}
env.df = {building_type = {Coffin = 1, NestBox = 2, Civzone = 3},
          global = {world = {map = {map_blocks = {}}, buildings = {all = {}}, items = {other = {}, all = {}}}}}
env.qerror = error
env.reqscript = function(n) return W.mods[n] or error('no ' .. n) end
return W, env
"""


def util():
    L = LuaRuntime(unpack_returned_tuples=True)
    W, env = L.execute(WORLD)
    L.execute("local src, env = ...; assert(load(src, 'ai-util', 't', env))()", UTIL_SRC, env)
    assert env.SPEED_ON is False            # a game starts with the old reads
    env.speed_set(True)
    return L, W, env


# --- the save's records ---------------------------------------------------------------

@test("a record read 30 times in a report is decoded once; each reader has a copy of its own")
def _():
    L, W, U = util()
    W.save("k", L.table_from({"list": L.table_from([1, 2]), "n": 5}))
    for _i in range(30):
        d = U.site_get("k", L.table())
        assert d.n == 5 and list(d.list.values()) == [1, 2], dict(d)
        d.n, d.list[1] = 99, 77                       # a reader's changes stay its own
    assert W.decodes == 1, W.decodes
    U.speed_set(False)                                # as before 0.106
    for _i in range(30):
        U.site_get("k", L.table())
    assert W.decodes == 31, W.decodes


@test("a record saved by anyone is seen at the next read; nothing there gives the caller's default")
def _():
    L, W, U = util()
    dflt = L.table()
    assert L.eval("rawequal")(U.site_get("none", dflt), dflt) and U.site_get("none") is None
    W.save("k", L.table_from({"n": 1}))
    assert U.site_get("k", dflt).n == 1
    W.save("k", L.table_from({"n": 2}))               # written past ai-util (another module, another fort)
    assert U.site_get("k", dflt).n == 2 and W.decodes == 2
    W.persist["k"] = None
    assert L.eval("rawequal")(U.site_get("k", dflt), dflt)


@test("a record saved unchanged is not written again; any change is: a value, 1 for 1.0, [] for {}, a key gone")
def _():
    L, W, U = util()
    L.execute("LIST = {}")
    W.save("k", L.eval("{n = 1, l = setmetatable({}, LIST), t = {a = 1}}"))
    d = U.site_get("k", L.table())
    assert U.site_put("k", d) is True and W.writes == 0, W.writes
    for i, change in enumerate(["d.n = 2", "d.n = 1.0", "d.l = {}", "d.t.a = nil", "d.t.b = false"]):
        W.save("k", L.eval("{n = 1, l = setmetatable({}, LIST), t = {a = 1}}"))
        d = U.site_get("k", L.table())
        L.execute("local d = ...; " + change, d)
        n = W.writes
        assert U.site_put("k", d) is True and W.writes == n + 1, (change, i)
    # the save changed under it: written, whatever the copy held
    d = U.site_get("k", L.table())
    W.save("k", L.table_from({"n": 9}))
    n = W.writes
    U.site_put("k", d)
    assert W.writes == n + 1


# --- the items' flags --------------------------------------------------------------------

@test("item_unfree: the same answer as before for 3000 items and every allow set, with under a quarter of the reads")
def _():
    rng = random.Random(7)
    L, W, U = util()
    allows = [None, L.table(), L.table_from({"in_job": True, "held": True, "artifact": True}),
              L.table_from({"held": True}), L.table_from({"forbid": True, "dump": True})]
    kinds = [Flags(*rng.sample(FLAG_NAMES, rng.choice([0, 1, 1, 2, 3]))) for _i in range(60)] + [Flags("in_inventory")]
    items = []
    for i in range(3000):
        it = L.table_from({"id": i, "flags": rng.choice(kinds)})
        it.carrier = 5 if rng.random() < 0.5 else None
        items.append((it, rng.choice(allows)))
    seen = {}
    for on in (False, True):
        U.speed_set(on)
        Flags.reads, W.holder = 0, 0
        seen[on] = ([U.item_unfree(it, a) for it, a in items], W.holder, Flags.reads)
    assert seen[True][0] == seen[False][0]
    assert seen[True][1] == seen[False][1] > 0, (seen[True][1], seen[False][1])             # who carries it is asked as often as before
    assert seen[True][2] * 4 < seen[False][2], (seen[True][2], seen[False][2])
    print(f"  (work: flag reads {seen[False][2]} before, {seen[True][2]} after)")


# --- the walks --------------------------------------------------------------------------

@test("buildings by type: one walk a report, the game's order; outside a report afresh")
def _():
    L, W, U = util()
    L.execute(r"""
        local W, env = ...
        for i = 1, 90 do
            env.df.global.world.buildings.all[i] = {id = i, getType = function() W.get_type = W.get_type + 1; return i % 4 end}
        end
    """, W, U)
    U.report_begin(None)
    for _i in range(3):
        for t in range(4):
            assert [b.id for b in U.buildings_of(t).values()] == [i for i in range(1, 91) if i % 4 == t]
    assert len(list(U.buildings_of(99).values())) == 0
    assert W.get_type == 90, W.get_type
    U.report_end()
    U.buildings_of(1)
    assert W.get_type == 180


@test("sliced walks: smaller slices from the first report on, never raised, put back when switched off")
def _():
    L, W, U = util()
    W.mods["ai-cleanup"] = L.table_from({"BUDGET_MS": 40})
    W.mods["ai-cavern-scan"] = L.table_from({"SCAN_MS": 1e9})      # set by hand: left
    W.mods["ai-forestry"] = L.table_from({"CENSUS_SLICE_MS": 5})   # lower already: left
    U.report_begin(None)
    U.report_end()
    assert U.HAZARD_SLICE_MS == 15 and W.mods["ai-cleanup"].BUDGET_MS == 24
    assert W.mods["ai-cavern-scan"].SCAN_MS == 1e9 and W.mods["ai-forestry"].CENSUS_SLICE_MS == 5
    # ai-util loaded again while the others stay (DFHack keeps its globals)
    L.execute("local src, env = ...; assert(load(src, 'ai-util', 't', env))()", UTIL_SRC, U)
    assert U.SPEED_ON is True
    U.speed_set(False)
    U.report_begin(None)
    U.report_end()
    assert U.HAZARD_SLICE_MS == 30 and W.mods["ai-cleanup"].BUDGET_MS == 40


# --- the bridge's own readers ------------------------------------------------------------

def _old_report() -> str | None:
    out = ""
    for n in ["ai-bridge-report"] + bridge_later_parts("ai-bridge-report"):
        r = subprocess.run(["git", "show", f"{BASE}:lua/{n}.lua"], cwd=ROOT, capture_output=True)
        if r.returncode:
            return None
        out += "\n" + r.stdout.decode("utf-8")
    return out


REPORT = r"""
local src, U, n_flows, n_cit = ...
local C = {pos = 0, abs = 0}
local env = setmetatable({}, {__index = _G})
env._G = env
env.BRIDGE_VERSION = 'v'
env.txt = tostring
env.require = function() return {} end
env.reqscript = function(n) if n == 'ai-util' and U then return U end error('no ' .. n) end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
-- math.abs counted: `nearest` asks it three times a citizen
env.math = setmetatable({abs = function(v) C.abs = C.abs + 1; return math.abs(v) end}, {__index = math})
local names = {[0] = 'Miasma', 'Fire', 'MaterialGas', 'Mist'}
local flow_type = setmetatable({}, {__index = names})
local flows = {}
for i = 1, n_flows do
    -- mostly miasma, as in a fort with rot indoors
    local t = i % 50 == 0 and 1 or i % 70 == 0 and 2 or i % 90 == 0 and 3 or 0
    flows[i] = {type = t, density = i % 11, pos = {x = i % 60, y = (i * 7) % 50, z = 100 + i % 3}}
end
local cits = {}
for i = 1, n_cit do cits[i] = {id = i, pos = {x = i, y = 2 * i, z = 101}, mood = -1} end
local item = {}
env.df = {flow_type = flow_type, mood_type = {Berserk = 7}, civzone_type = {}, building_type = {}, trap_type = {},
          general_ref_type = {}, item_type = {}, items_other_id = {MEAT = 'MEAT', BOULDER = 'BOULDER'},
          global = {flows = flows, plotinfo = {civ_id = 1},
                    world = {units = {active = {}}, items = {other = {MEAT = item}},
                             buildings = {all = {}, other = {STOCKPILE = {}, TRAP = {}}}}}}
env.dfhack = {units = {getCitizens = function() local o = {} for i, u in ipairs(cits) do o[i] = u end return o end,
                       getReadableName = function(u) return 'd' .. u.id end},
              buildings = {findCivzonesAt = function() return {} end, findAtTile = function() return nil end},
              maps = {getWalkableGroup = function() return 1 end,
                      getTileFlags = function() return {flow_size = 0, outside = false} end},
              items = {getContainer = function() return nil end}}
assert(load(src, 'report', 't', env))()
return env, C, item
"""


def plain(v):
    if hasattr(v, "items"):
        return {k: plain(x) for k, x in v.items()}
    return v


def _hazards(src, on=None):
    L, W, U = util()
    U.dfhack.units.getCitizens = None
    env, C, _i = L.execute(REPORT, src, U if on is not None else None, 2000, 100)
    U.dfhack.units = env.dfhack.units
    if on is not None:
        U.speed_set(on)
        env.report_ctx_begin()
    return plain(env.get_hazards()), C.abs


@test("hazards: the same section; only fire and clouds are measured against the citizens, not each miasma flow")
def _():
    out, n = _hazards(bridge_part_src("ai-bridge-report"), True)
    off, k = _hazards(bridge_part_src("ai-bridge-report"), False)
    assert off == out and k > 20 * n, (k, n)       # switched off: measured as before
    assert out["miasma"] > 1500 and out["fires"] > 0 and out["clouds"] > 0, out
    assert out["fire_near"] is not None and out["cloud_near"] is not None and out["miasma_spots"], out
    assert n <= 3 * 100 * (out["fires"] + out["clouds"]), n
    old = _old_report()
    if old is None:
        skip(f"the old section to compare with ({BASE}) is not in this clone")
    was, m = _hazards(old)
    assert was == out
    assert m > 20 * n, (m, n)                      # fails on the old code: every flow, every citizen
    print(f"  (work: distances {m // 3} before, {n // 3} after)")


@test("buildings of a type: walked once a report when on, for each reader when off; the same ones")
def _():
    for on, walks in ((True, 40), (False, 120)):
        L, W, U = util()
        U.speed_set(on)
        env, _c, _i = L.execute(REPORT, bridge_part_src("ai-bridge-report"), U, 0, 0)
        L.execute("local W, a, b = ...; for i = 1, 40 do local x = {id = i, getType = function() "
                  "W.get_type = W.get_type + 1; return i % 4 end}; a[i], b[i] = x, x end",
                  W, env.df["global"].world.buildings.all, U.df["global"].world.buildings.all)
        env.report_ctx_begin()
        for t in (1, 2, 3):
            assert [b.id for b in env.report_buildings(t).values()] == [i for i in range(1, 41) if i % 4 == t]
        assert W.get_type == walks, (on, W.get_type)


@test("stocks: the same count for a stock list inside a report, with a third of the flag reads or fewer")
def _():
    rng = random.Random(3)
    kinds = [Flags(), Flags(), Flags("in_job"), Flags("forbid"), Flags("in_inventory"), Flags("rotten"), Flags("dump")]
    pick = [rng.choice(kinds) for _i in range(2000)]
    got = {}
    for on in (False, True):
        L, W, U = util()
        U.speed_set(on)
        env, _c, items = L.execute(REPORT, bridge_part_src("ai-bridge-report"), U, 0, 0)
        for i, f in enumerate(pick, 1):
            items[i] = L.table_from({"flags": f, "getStackSize": L.eval("function() return %d end" % (i % 5 + 1))})
        env.report_ctx_begin()
        Flags.reads = 0
        w = plain(env.stock_walk("MEAT"))
        got[on] = (w, Flags.reads)
        env.report_ctx_end()
    assert got[True][0] == got[False][0] and got[True][0]["count"] > got[True][0]["free"] > 0, got
    assert got[True][1] * 3 < got[False][1], got
    print(f"  (work: flag reads {got[False][1]} before, {got[True][1]} after)")


# --- the switch ----------------------------------------------------------------------------

@test("the brain's switch: speed_reads off asks the bridge once to turn them off; agreed or unread: nothing")
def _():
    from features import f_speed
    from planner_core import Proposal
    rule = f_speed.FEATURE["rules"][0][1]

    def ask(sec, cfg):
        out: list = []
        rule({"speed": sec} if sec is not None else {}, SimpleNamespace(cfg=cfg, memory=None), out, [])
        assert all(isinstance(p, Proposal) for p in out)
        return [p.action for p in out]

    assert ask({"on": True}, {}) == [] and ask({"on": False}, {"speed_reads": False}) == []
    assert ask({"on": True}, {"speed_reads": False}) == [{"type": "speed_tuning", "on": False}]
    assert ask({"on": False}, {"speed_reads": True}) == [{"type": "speed_tuning", "on": True}]
    for unread in (None, {}, {"error": "x"}, {"on": "yes"}):
        assert ask(unread, {"speed_reads": False}) == []


@test("the bridge's side: the section says what is on and what it saved, the action switches it, a dry run does not")
def _():
    L, W, U = util()
    W.mods["ai-util"] = U
    F = L.execute("local src, U = ...; local e = setmetatable({}, {__index = _G}); e.reqscript = U.reqscript; "
                  "e.dfhack = U.dfhack; assert(load(src, 'f', 't', e))(); return e.FEATURE",
                  (ROOT / "lua" / "ai-feat-speed.lua").read_text(encoding="utf-8"), U)
    W.save("k", L.table_from({"n": 1}))
    U.site_get("k")
    U.site_get("k")
    s = F.sections.speed()
    assert s.on is True and s.decoded == 1 and s.kept == 1 and s.lua_kb > 0, dict(s)
    assert F.sections.speed().kept == 0                       # counted afresh from each report
    act = F.actions.speed_tuning
    assert act(L.table_from({"on": False, "dry_run": True})).ok and U.SPEED_ON is True
    assert act(L.table_from({"on": "no"})).rejected and U.SPEED_ON is True
    assert act(L.table_from({"on": False})).on is False and F.sections.speed().on is False
    U.speed_set = None                                        # an older ai-util beside this file
    assert F.sections.speed().error and act(L.table_from({"on": True, "dry_run": True})).rejected


if __name__ == "__main__":
    finish()
