"""(0.110 2.4) Bodies and rot gone: lua/ai-bodies.lua, ai-syndromes' keep_rotting, features/f_health bodies_rule.

A, summer 258 (tests/fixtures/f110/health_run200.json): 78 marked, 57 of the 59 near the miasma bones, skulls, hooves
and hair, the dump empty, 2 bones counted for the moods.

    python tests/test_110_health_bodies.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

from digest import normalize  # noqa: E402
from planner import PLANNER_CONFIG, Memory, plan  # noqa: E402
from features import f_health as FH  # noqa: E402

FAKE = r'''
local src, syn = ...
local W = {items = {}, jobs = {}, site = {}, now = 100000, gone = {}, first = {}, dumps = {}, stuck = {}}
local U = {}
local env = setmetatable({}, {__index = _G})
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.dfhack = {
  maps = {getTileFlags = function(x) return {outside = x >= 100, feature_local = x < 0} end,
          getWalkableGroup = function(p) return p.x >= 200 and 9 or 1 end},
  buildings = {findAtTile = function() return nil end},
  items = {getContainedItems = function() return {} end, getHolderBuilding = function(it) return it.shop end,
           remove = function(it) if W.stuck[it.id] then return false end W.gone[it.id] = true it.flags.removed = true return true end},
  job = {getWorker = function(j) return j.worker end, removeJob = function(j) j.removed = true end},
}
env.df = {global = {world = {items = {other = setmetatable({}, {__index = function(_, k)
      local o = {} for _, it in ipairs(W.items) do if it.kind == k then o[#o + 1] = it end end return o end})},
      jobs = {list = {}}, buildings = {other = {WORKSHOP_ANY = {{type = 3}}}}}},
  job_type = {[1] = 'DumpItem'}, building_type = {Stockpile = 1, Workshop = 2}, workshop_type = {[3] = 'Butchers'}, civzone_type = {}}
env.df.specific_ref_type, env.df.slab_engraving_type = {JOB = 1}, {Memorial = 1}
env.df.job_type[2] = 'StrangeMoodFell'
env.df.item = {find = function(id) for _, it in ipairs(W.items) do if it.id == id and not it.flags.removed then return it end end end}
U = {corpse_race_civ = function(it) return it.race end, now_tick = function() return W.now end, site_get = function(k, d) return W.site[k] or d end,
  site_put = function(k, v) W.site[k] = v; W.puts = (W.puts or 0) + 1 end, citizens = function() return {{pos = {x = 1}}} end,
  forbid_context = function() return {race = 1} end, danger_spots = function() return {} end, near_danger = function(_, x) return x == W.danger end,
  fort_remains = function(it) return it.own == true end, item_pos = function(it) return it.x, 1, 1 end, item_kind = function(it) return it.kind end,
  on_ground = function(it) return it.flags.on_ground == true end, forbidden_reason = function() return 'other_dead' end}
local B
env.reqscript = function(n)
  if n == 'ai-util' then return U end
  if n == 'ai-bodies' then return B end
  if n == 'ai-syndromes' then return {dump_zones = function() return W.dumps end, for_butcher = function(it) return it.fresh == true end} end
  if n == 'ai-feat-donow' then return {want = function(c, js) W.first = {} for _, j in ipairs(js) do W.first[#W.first + 1] = j.id end
      return {first = #js} end, held = function() return W.held or {} end} end
end
B = env
assert(load(src, 'ai-bodies', 't', env))()
local senv = setmetatable({}, {__index = env})
assert(load(syn, 'ai-syndromes', 't', senv))()
function W.add(id, kind, x, o)
  local f = {on_ground = true}
  for k, v in pairs(o or {}) do f[k] = v end
  local cf = {}
  if f.part then cf[f.part] = true end
  cf.rottable = f.limb
  local it = {id = id, kind = kind, x = x, flags = f, corpse_flags = cf, own = f.own, fresh = f.fresh, race = f.race or 2,
              specific_refs = {}, hist_figure_id = f.hf or -1, unit_id = -1, shop = f.shop}
  W.items[#W.items + 1] = it
  return it
end
function W.job(id, item, worker)
  local l = env.df.global.world.jobs.list
  while l.next do l = l.next end
  item.flags.in_job = true
  local j = {id = id, job_type = 1, items = {[0] = {item = item}}, worker = worker, flags = {}}
  l.next = {item = j}
  return j
end
return env, W, senv
'''


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src, syn = ((ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8") for n in ("ai-bodies", "ai-syndromes"))
    env, w, senv = lua.execute(FAKE, src, syn)

    def add(i, kind, x, **o):
        return w.add(i, kind, x, lua.table_from(o))

    def clear(**a):
        return env.clear(lua.table_from(a))
    return env, w, senv, add, clear, lua


@test("lua: a bone marked for the dump comes off it, a body indoors goes on it the same look; own dead, fresh meat for the butcher, outside: left")
def _():
    _env, w, _s, add, clear, _l = world()
    bone, body, own, fresh, out = (add(1, "CORPSEPIECE", 5, part="bone", dump=True), add(2, "CORPSE", 5, forbid=True),
                                   add(3, "CORPSE", 5, own=True), add(4, "CORPSE", 5, fresh=True), add(5, "CORPSE", 150))
    w.dumps[1] = _l.table_from({"id": 7, "x1": 150, "x2": 152, "y1": 5, "y2": 7, "z": 1, "outside": True})
    r = _env.report()
    assert (r.unmark, r.mark, r.marked, r.reach) == (1, 1, 0, 1), (r.unmark, r.mark)
    r = clear()
    assert r.ok and r.unmarked == 1 and bone.flags.dump is False, dict(r)
    assert r.marked == 1 and body.flags.dump and body.flags.forbid is False
    assert not own.flags.dump and not out.flags.dump and not fresh.flags.dump


@test("lua: marked and not hauled: its job first at once; after 3 days indoors, 14 outside, it crumbles; one in a hauler's hands never")
def _():
    env, w, _s, add, clear, _l = world()
    a, b, c, skull = (add(1, "CORPSE", 5, dump=True), add(2, "CORPSE", 150, dump=True), add(3, "REMAINS", 5, dump=True),
                      add(4, "CORPSEPIECE", 5, part="skull", dump=True))
    ja, jc, js = w.job(11, a), w.job(13, c, "Urist"), w.job(14, skull)
    r = clear()
    assert r.rotted == 0 and list(w.first.values()) == [11], list(w.first.values())
    w.now += 3 * 1200
    r = clear()
    assert r.rotted == 1 and w.gone[1] and ja.removed and not w.gone[2] and not w.gone[3] and not w.gone[4]
    w.now += 11 * 1200
    r = clear()
    assert w.gone[2] and w.gone[4] and js.removed and not w.gone[3] and not jc.removed, dict(r)
    assert env.report().rotted == 3


@test("lua: useful parts past 60 stacks stay on the list; rotten food only when rotten; a thing the game keeps is tried again later")
def _():
    env, w, _s, add, clear, _l = world()
    for i in range(70):
        add(i, "CORPSEPIECE", 5, part="bone", dump=True)
    add(100, "MEAT", 5), add(101, "MEAT", 5, rotten=True)
    add(102, "CORPSE", 5, dump=True)
    w.stuck[102] = True
    r = clear()
    assert r.unmarked == 60 and r.marked == 1, (r.unmarked, r.marked)
    w.now += 3 * 1200
    r = clear()
    assert r.failed == 1 and w.gone[101]
    assert clear().ok is False      # nothing due: no try each cycle


@test("lua: ai-syndromes keeps a dry bone from the dump, marks a limb; switched off: both as before")
def _():
    env, _w, senv, add, _c, lua = world()
    ctx = lua.table_from({"danger": {}, "butcher": False})
    U = env.reqscript("ai-util")
    U.near_danger = lambda *a: False

    def why(it):
        got = senv.keep_rotting(lua.table_from({"it": it, "kind": "CORPSEPIECE", "x": 5, "y": 1, "z": 1}), lua.table_from({"danger": {}}),
                                lua.table_from([]))
        return got[0] if isinstance(got, tuple) else got
    bone, limb = add(1, "CORPSEPIECE", 5, part="bone"), add(2, "CORPSEPIECE", 5, part="bone", limb=True)
    assert why(bone) == "for_moods" and why(limb) is None, (why(bone), why(limb))
    env.mode(lua.table_from({"on": False}))
    assert why(bone) is None and env.clear(lua.table_from({})).ok is False and ctx


@test("lua: never taken out of the game: a dwarf without a memorial, an artifact, what a job or a mood has, a full one, what can't be read")
def _():
    env, w, _s, add, clear, lua = world()

    def shop(kind, job=None):
        return lua.table_from({"getType": lambda *_: kind, "jobs": lua.table_from([lua.table_from({"job_type": job})] if job else [])})
    keep = {n: add(n, "CORPSE", 5, dump=True, **o) for n, o in enumerate((
        {"race": 1, "hf": 77}, {"race": 1}, {"artifact_mood": True}, {"in_job": True}, {"owned": True}, {"own": True},
        {"on_ground": False, "shop": shop(2, 2)}, {"on_ground": False, "shop": shop(5)}, {"on_ground": False}, {"container": True},
        {"fresh": True}), 1)}
    odd = add(20, "CORPSE", 5, dump=True)
    odd.specific_refs = None
    full = add(21, "CORPSE", 5, dump=True)
    env.dfhack["items"].getContainedItems = lambda it: lua.table_from([1] if it.id == 21 else [])
    stuck = add(22, "CORPSE", 5, dump=True)
    w.job(9, stuck)
    env.dfhack["job"].removeJob = lambda j: False
    left = add(23, "CORPSE", 5, dump=True, on_ground=False, shop=shop(2))        # a butcher's leftover
    clear()
    w.now += 30 * 1200
    r = clear()
    assert not any(x.flags.removed for x in (*keep.values(), odd, full, stuck)), dict(r.left)
    assert left.flags.removed and r.rotted == 1 and r.failed == 1 and r.left.no_memorial == 2 and r.left.mood == 1, dict(r.left)
    # his slab stands: the visitor's body may go
    slab = add(50, "SLAB", 5, in_building=True)
    slab.engraving_type, slab.topic = 1, 77
    clear()
    assert keep[1].flags.removed and not keep[2].flags.removed


@test("lua: nobody is sent for a body beside a danger or in an alert; one asked for already isn't asked for again")
def _():
    env, w, _s, add, clear, lua = world()
    a, b = add(1, "CORPSE", 5, dump=True), add(2, "CORPSE", 7, dump=True)
    w.job(11, a), w.job(12, b)
    w.danger = 5
    assert env.report().first == 1
    clear()
    assert list(w.first.values()) == [12]
    w.held = lua.table_from({"12": True})
    assert env.report().first == 0
    clear(haul=False)
    assert list(w.first.values()) == []


@test("lua: fresh meat waits for a butcher's shop still to be built")
def _():
    env, w, _s, add, clear, lua = world()
    env.df["global"].world.buildings.other.WORKSHOP_ANY = lua.table_from([])
    meat = add(1, "CORPSE", 5, fresh=True)
    assert env.report().mark == 0
    clear()
    assert not meat.flags.dump


@test("lua: the config's days are the bridge's too: asked for when they are over, no sooner")
def _():
    env, w, _s, add, _c, lua = world()
    add(1, "CORPSE", 5, dump=True)
    env.report()
    for days, late in ((1, 1), (10, 0)):
        env.mode(lua.table_from({"on": True, "indoor_days": days, "days": 14}))
        if days == 1:
            w.now += 1200
        assert (env.report().rot, env.report().indoor_days) == (late, days)
    w.now += 5 * 1200
    assert env.report().rot == 0


@test("lua: more than a call looks at: the next goes on after them, the first sights are kept; off: nothing is read")
def _():
    env, w, _s, add, _c, lua = world()
    env.READ_MAX = 4
    for i in range(1, 11):
        add(i, "CORPSE", 5, dump=True)
    add(11, "MEAT", 5, dump=True, rotten=True)
    for _i in range(3):
        env.report()
    # what the report found is what the action finds: the window moves on only once it is dealt with
    w.now += 3 * 1200
    due = env.report().rot
    assert due == 4 and env.report().rot == 4
    assert _c(dry_run=True).rotted == 4
    # (r3) ...or a day later: in an alert nobody takes it up, and the later parts wait behind it
    at = env.FROM
    w.now += 1200
    env.report()
    assert env.FROM != at
    seen = set(w.site["ai-overseer/bodies"].seen.keys())
    assert seen == {str(i) for i in range(1, 12)}, seen
    env.mode(lua.table_from({"on": False}))
    env.df["global"].world.items = None
    r = env.report()
    assert r.on is False and r.marked is None


def real(**sec):
    s = json.loads((ROOT / "tests" / "fixtures" / "f110" / "health_run200.json").read_text(encoding="utf-8"))
    s.update(sec)
    return s


BODIES = {"on": True, "marked": 78, "jobs": 14, "taken": 0, "oldest_days": 200, "mark": 1, "unmark": 57, "first": 3, "rot": 20, "over14": 20,
          "dumps": [{"id": 120, "outside": True, "reach": True}], "reach": 1}


def rules(s, memory=None, **cfg):
    memory = memory or SimpleNamespace(ext={"health": {}})
    props, notes = [], []
    ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG, **cfg), memory=memory, now=FH.abs_tick(s))
    FH.bodies_rule(s, ctx, props, notes)
    return [p.action for p in props], notes


@test("brain: on A's own report the 14 waiting jobs lead to one bodies_clear; off: only the bridge told")
def _():
    acts, notes = rules(real(bodies=BODIES))
    assert [a["type"] for a in acts] == ["bodies_clear"] and acts[0]["indoor_days"] == 3 and "0 taken" in notes[0], (acts, notes)
    assert rules(real(bodies=BODIES), health_bodies_on=False)[0] == [{"type": "bodies_mode", "on": False}]
    s = real(bodies=dict(BODIES, days=10, indoor_days=3, first=0, rot=0, unmark=0, mark=0))
    assert {"type": "bodies_mode", "on": True, "days": 14, "indoor_days": 3} in rules(s)[0]
    acts, _n = rules(real(bodies=BODIES, civ_alert=True))
    assert [a["type"] for a in acts] == ["bodies_clear"] and acts[0]["haul"] is False
    assert rules(real(bodies=dict(BODIES, unmark=0, rot=0), civ_alert=True))[0] == []
    assert rules(real(bodies={"error": "x"})) == ([], []) and rules(real()) == ([], [])


@test("brain: a dump nobody can walk to is moved after a week, not after a day of shut gates; no dump: one is made")
def _():
    s = real(bodies=dict(BODIES, reach=0, dumps=[{"id": 1, "outside": True, "reach": False}]))
    m = SimpleNamespace(ext={})
    FH.note_cycle(s, m, PLANNER_CONFIG)
    assert "place_dump" not in str(rules(s, m)[0])
    m.ext["health"]["no_dump"] -= 7 * 1200
    assert {"type": "place_dump", "inside": False, "move": True} in rules(s, m)[0]
    FH.note_cycle(real(bodies=BODIES), m, PLANNER_CONFIG)
    assert "no_dump" not in m.ext["health"]
    assert {"type": "place_surface", "kind": "dump"} in rules(real(bodies=dict(BODIES, dumps={}, reach=0)))[0]


@test("plan(): it comes through the whole plan, classed survival; without the section nothing")
def _():
    s = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
    assert not [p for p in plan(normalize(dict(s)), Memory())[0] if p.rule.startswith("bodies")]
    got = [p.rule for p in plan(normalize(dict(s, bodies=BODIES)), Memory())[0]]
    assert "bodies_clear" in got
    import hold_classes as HC
    assert HC.rule_class("bodies_clear") == "survival"


@test("another butcher's shop at 10 bodies for each that stands (it took 25)")
def _():
    from planner_provisions import _butchery_rule

    def ask(corpses, shops, **cfg):
        s = {"provisions": {"butchery": {"corpses": corpses, "butchers": 3, "standing": {}}}, "stocks": {}, "projects": {"open": []},
             "buildings": {"workshops": {"Butchers": shops}}}
        props = []
        _butchery_rule(s, s["provisions"], dict(PLANNER_CONFIG, **cfg), 80, props, [], None)
        return [p.rule for p in props]
    assert "butchery_shop" in ask(12, 1) and "butchery_shop" not in ask(12, 2) and "butchery_shop" not in ask(9, 1)
    assert "butchery_shop" not in ask(12, 1, health_bodies_on=False)


if __name__ == "__main__":
    finish()
