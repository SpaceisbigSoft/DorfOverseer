"""(0.110) The way back to an older version: lua/ai-feat-way_back.lua lets go what only 0.110 would, brain/way_back.py
asks until nothing is left. The crews, the zones asleep under an opening and the mood's goods with their own real files.

    python tests/test_110_way_back.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import way_back as W  # noqa: E402

need_lua()
from lupa.lua53 import LuaRuntime  # noqa: E402

LUA = ROOT / "lua"

WORLD = r"""
local read = ...
local G = {site = {}, units = {}, zones = {}, traffic = {}, items = {}, asked = {}, walls = 0, up = false, t = 5000}
local function copy(v) if type(v) ~= 'table' then return v end local o = {} for k, x in pairs(v) do o[k] = copy(x) end return o end
local LABOR = {'MINE', 'BREWER', 'COOK', 'STONECUTTER', 'ENGRAVER', 'HAUL_FOOD', 'SMELT', 'PLANT'}
local labor = {} for i, n in ipairs(LABOR) do labor[n], labor[i] = i, n end
local df = {unit_labor = labor, job_skill = {}, work_detail_mode = {[1] = 'EverybodyDoesThis', [2] = 'OnlySelectedDoesThis'},
  tile_traffic = {Normal = 0, Restricted = 3}, mood_type = {Fell = 4},
  unit = {find = function(id) return G.units[id] end}, building = {find = function(id) return G.zones[id] end},
  item = {find = function(id) return G.items[id] end}, building_type = {}, tile_dig_designation = {No = 0},
  global = {plotinfo = {labor_info = {work_details = {}}, alerts = {civ_alert_idx = 0}}, world = {}}}
local dfhack = {onStateChange = {}, units = {setAutomaticProfessions = function(u)
    if not u.flags4.only_do_assigned_jobs then u.status.labors[labor.HAUL_FOOD] = true end end},
  maps = {getTileFlags = function(p) local k = p.x .. ',' .. p.y .. ',' .. p.z; G.traffic[k] = G.traffic[k] or {traffic = 0}; return G.traffic[k] end}}
local U = {site_get = function(k, d) local v = G.site[k]; if v == nil then return d end return copy(v) end,
  site_put = function(k, v) G.site[k] = copy(v); return true end, abs_tick = function() return G.t end,
  citizens = function() local o = {} for _, u in pairs(G.units) do table.insert(o, u) end return o end, own_labors = function() return {} end}
local env = {}
local fakes = {['ai-util'] = U, ['ai-status'] = {is_halted = function() return false end},
  ['ai-builder'] = {landmarks_data = function() return {list = G.landmarks or {}} end, LANDMARKS_KEY = 'lm'},
  ['ai-werecells'] = {MINER_KEEPS = {MINE = true}}, ['ai-moods'] = {}, ['ai-feat-moods'] = {}, ['ai-threats'] = {were_cursed = function() return false end},
  ['ai-feat-arrivals'] = {FEATURE = {actions = {arrivals_leash = function(a)
      table.insert(G.asked, 'leash'); if G.curfew then return {ok = false, waiting = true, error = 'the curfew holds it'} end
      if not a.dry_run then G.site['ai-overseer/arrivals'].leash = {} end return {ok = true} end}}},
  ['ai-feat-renewal'] = {load_state = function() return {now = G.renewal} end, unpush = function(dry) if not dry then G.renewal = {} end return {ok = true} end},
  ['ai-feat-seal'] = {off = function() return G.seal_off == true end, load_state = function() local w = {} for i = 1, G.walls do w[i] = {} end return {walls = w} end,
    FEATURE = {actions = {seal_keep = function(a) table.insert(G.asked, 'seal'); if not a.dry_run then G.seal_off = a.on == false end return {ok = true} end}}},
  ['ai-lake-cistern'] = {load_state = function() return {tanks_off = G.tanks_off} end},
  ['ai-feat-water'] = {FEATURE = {actions = {lake_cistern = function(a) if a.tanks == 'on' and not a.dry_run then G.tanks_off = nil end return {ok = true} end}}},
  ['ai-lake-cistern-seal'] = {ends = function(d) return G.stair == true end},
  ['ai-waterworks'] = {load_state = function() return {works = G.works or {}} end, gate_state = function(g) return g.state end,
    building = function() return G.gate end, step = function(k, o) table.insert(G.asked, 'shut ' .. k .. ' ' .. tostring(o.shop)); if not o.dry_run then G.gate.state = 'closing' end return {ok = true} end},
  ['ai-defence-audit'] = {all = function() return {refuge = G.refuge == true, line = false} end},
  ['ai-defence-works'] = {report = function() if G.broken then error('unread') end return {works = {{up = G.up}}} end},
  ['ai-feat-defence'] = {FEATURE = {actions = {defence_switch = function(a) if not a.dry_run then G.refuge = a.switches.refuge end return {ok = true} end}}}}
local function reqscript(name)
  if fakes[name] then return fakes[name] end
  if env[name] then return env[name] end
  local e = setmetatable({}, {__index = _G})
  e.dfhack, e.df, e.reqscript, e._G = dfhack, df, reqscript, e
  e.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
  env[name] = e
  assert(load(read(name), name, 't', e))()
  return e
end
function G.unit(id, only)
  local l = {} for i = 1, #LABOR do l[i] = false end
  l[labor[only]] = true
  G.units[id] = {id = id, mood = -1, flags4 = {only_do_assigned_jobs = true}, flags1 = {}, status = {labors = l}, military = {squad_id = -1}, job = {}}
end
function G.hauls(id) return G.units[id].status.labors[labor.HAUL_FOOD] and not G.units[id].flags4.only_do_assigned_jobs end
G.back = function(a) return reqscript('ai-feat-way_back').way_back(a or {}) end
G.reqscript = reqscript
return G
"""


class World:
    def __init__(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.G = self.lua.execute(WORLD, lambda n: (LUA / f"{n}.lua").read_text(encoding="utf-8"))

    def x(self, code):
        return self.lua.execute("local G = ...\n" + code, self.G)

    def back(self, **a):
        r = self.G.back(self.lua.table_from(a))
        return r, {s["what"]: s for s in r.steps.values()}


FULL = """
G.unit(1, 'MINE') G.unit(2, 'COOK') G.unit(3, 'STONECUTTER')
G.site['ai-overseer/vault-miners'] = {ids = {1}, crew = {size = 1, lists = {}}}
G.site['ai-overseer/bench-crew'] = {want = {cook = 1}, members = {['2'] = {trade = 'cook', since = 1}}}
G.site['ai-overseer/show-halls'] = {at = 7, crew = {ids = {3}, since = {['3'] = 1}}}
G.site['ai-overseer/arrivals'] = {leash = {on = true}}
G.items[50] = {id = 50, flags = {forbid = true}}
G.site['ai-overseer/mood-keep'] = {ids = {['50'] = 'silk'}}
G.zones[9] = {id = 9, spec_sub_flag = {active = false}}
G.traffic['4,4,2'] = {traffic = 3}
G.site['ai-overseer/opening-care'] = {['4'] = {at = 4000, zones = {9}, tiles = {{4, 4, 2}}}}
G.landmarks = {{landmark_id = 4, status = 'building', open = {{done = false}}}}
G.renewal, G.walls, G.up, G.refuge, G.tanks_off = {push = true}, 2, true, true, true
"""


@test("a dry run tells everything held and changes nothing; the real one lets the crews, the goods, the zones, the shop and the leash go at once")
def _():
    w = World()
    w.x(FULL)
    r, s = w.back(dry_run=True)
    assert r.left == 12 - 1 and all(v["state"] == ("nothing" if k == "archers' gallery hatch open" or "gate open" in k or "stair open" in k or k == "dwarf called to a building"
                                                  or k.startswith(("soldiers ", "squads ", "children ")) else "would")      # (0.117: test_117_upgrade_jump)
                                    for k, v in s.items()), (r.left, {k: (v["state"], v["n"], v["said"]) for k, v in s.items()})
    assert w.x("return G.units[1].flags4.only_do_assigned_jobs and G.items[50].flags.forbid and not G.zones[9].spec_sub_flag.active and not G.seal_off and G.refuge")
    r, s = w.back()
    left = {k for k, v in s.items() if v["left"]}
    assert left == {"walls at the seal's doors", "refuge or second line raised"} and all(s[k]["state"] == "waiting" for k in left), {
        k: (v["state"], v["said"]) for k, v in s.items()}
    assert w.x("return G.hauls(1) and G.hauls(2) and G.hauls(3)"), "each has his other work back"
    assert w.x("return not G.items[50].flags.forbid and G.zones[9].spec_sub_flag.active and G.traffic['4,4,2'].traffic == 0")
    w.x("G.walls, G.up = 0, false")
    r, s = w.back()
    assert r.left == 0 and all(v["state"] == "nothing" for v in s.values()), {k: v["state"] for k, v in s.items()}


@test("nothing held: nothing asked of a feature; a seal's watcher is told all the same, or it would wall after us; keep_walls leaves it")
def _():
    w = World()
    assert w.back(keep_walls=True)[0].left == 0 and w.x("return #G.asked == 0 and not G.seal_off")
    assert w.back()[0].left == 0 and w.x("return #G.asked == 1 and G.seal_off")
    w.x("G.seal_off, G.walls = nil, 2")
    r, s = w.back(keep_walls=True)
    assert r.left == 0 and "walls at the seal's doors" not in s


@test("a step that fails or must wait is said and counted, and keeps none of the others")
def _():
    w = World()
    w.x(FULL + "G.broken, G.curfew = true, true")
    r, s = w.back()
    assert s["refuge or second line raised"]["state"] == "failed" and "unread" in s["refuge or second line raised"]["said"]
    assert s["work leash"]["state"] == "waiting" and r.left == 4 and w.x("return G.hauls(1)")


@test("(0.112) the reserve's stair left open, and a work filling with its gate open, are let go too: asked until both are shut")
def _():
    w = World()
    w.x("G.stair, G.gate = true, {state = 'open'} G.works = {['magma:MagmaForge'] = {kind = 'magma', stage = 'filling', plan = {gate = {x = 1, y = 1, z = 1}}}, moat = {kind = 'moat', stage = 'done', plan = {gate = {}}}}")
    r, s = w.back(dry_run=True)
    assert r.left == 2 and w.x("return G.gate.state == 'open'"), r.left
    r, s = w.back()
    assert r.left == 2 and s["water reserve's stair open"]["state"] == "waiting" and w.x("return G.gate.state == 'closing'")
    assert "shut magma MagmaForge" in list(w.G.asked.values()) and not any("moat" in a for a in w.G.asked.values())
    w.x("G.stair, G.gate.state = false, 'closed'")
    assert w.back()[0].left == 0


@test("every action and record it names is in the feature that owns it")
def _():
    src = (LUA / "ai-feat-way_back.lua").read_text(encoding="utf-8")
    acts = re.findall(r"act\('([\w-]+)', '(\w+)'\)", src)
    assert len(acts) >= 10
    for f, name in acts:
        assert re.search(rf"\b{name} = ", (LUA / f"{f}.lua").read_text(encoding="utf-8")), (f, name)
    rest = "".join(p.read_text(encoding="utf-8") for p in LUA.glob("ai-*.lua") if p.stem != "ai-feat-way_back")
    keys = re.findall(r"site\('([^']+)'\)", src)
    assert len(keys) >= 6 and not [k for k in keys if f"'{k}'" not in rest], keys


class Bridge:
    def __init__(self, left):
        self.left, self.ran, self.acts = list(left), [], []

    def act(self, a):
        self.acts.append(a)
        n = self.left[0] if a.get("dry_run") or len(self.left) == 1 else self.left.pop(0)
        return {"ok": True, "left": n, "steps": [{"what": "walls", "n": n, "left": n, "state": "waiting" if n else "nothing"}]}

    def run_ticks(self, n):
        self.ran.append(n)

    def wait_for_run(self, n):
        assert self.ran[-1] == n


@test("way_back.py: without --go nothing but a dry run; with it, half days until nothing is left, and never past --days")
def _():
    said = []
    b = Bridge([2])
    assert W.run(b, say=said.append) == 1 and not b.ran and [a.get("dry_run") for a in b.acts] == [True]
    b = Bridge([2, 1, 0])
    assert W.run(b, go=True, say=said.append) == 0 and b.ran == [600, 600] and "Nothing is left" in said[-1]
    b = Bridge([2])
    assert W.run(b, go=True, days=1, say=said.append) == 1 and b.ran == [600, 600]
    b = Bridge([0])
    assert W.run(b, go=True, keep_walls=True, say=said.append) == 0 and not b.ran and all(a["keep_walls"] for a in b.acts)


if __name__ == "__main__":
    finish()
