"""(0.109, x2) Shut out with a Cyclops, and nobody at the gate that would open.

The bench of 23 Dec (0.108.1, fort B's copy), scn-20261223230135-a2de: the Cyclops came 26 tiles
from the gate; it shut with a planter 9 tiles out and the militia commander, unarmed, fishing. At
tick 3970 the gate's own answer was "opens briefly once a citizen stands at it, and none does yet"
(the beast 65 tiles off, the planter at x123 y178); she stayed in the shelter's patch round her and
died at 5205, he fished on 94 tiles out and died at 4249.

    python tests/test_109_x2_shutout.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
import harness  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

harness.finish = lambda *a: None
need = need_lua
import test_1073_clash_war as TW  # noqa: E402
import test_106_gates as TG  # noqa: E402
harness.finish = finish

t = TG.t
ALARM = r"""
local E, F, src, society = ...
local G = E.G
SHELTER, COVERED = {}, 0
local function k(p) return p.x .. ',' .. p.y .. ',' .. p.z end
local env = setmetatable({}, {__index = E})
local S = {SHELTER_NAME = 'AI shelter', find_burrow = function() return {id = 4} end}
E.df.global.plotinfo.alerts = {civ_alert_idx = 1, list = {[1] = {burrows = {4}}}}
E.dfhack.maps.isValidTilePos = function() return true end
E.dfhack.maps.getWalkableGroup = function(p)
  local g = G.groups[k(p)]
  if g then return g end
  return p.z == 171 and 5151 or 0
end
E.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
E.dfhack.burrows = {
  setAssignedTile = function(_, p, on) SHELTER[k(p)] = on or nil end,
  listBlocks = function()
    local seen, out = {}, {}
    for s in pairs(SHELTER) do
      local x, y, z = s:match('(%-?%d+),(%-?%d+),(%-?%d+)')
      x, y, z = tonumber(x), tonumber(y), tonumber(z)
      local b = {x = x // 16 * 16, y = y // 16 * 16, z = z}
      if not seen[k(b)] then seen[k(b)] = true; out[#out + 1] = {map_pos = b} end
    end
    return out
  end,
  isAssignedBlockTile = function(_, b, x, y) return SHELTER[(b.map_pos.x + x) .. ',' .. (b.map_pos.y + y) .. ',' .. b.map_pos.z] == true end}
-- (ai-society's: a patch round each one cut off, or what the call gives)
S.cover_cut_off = function(b)
  COVERED = COVERED + 1
  for _, u in ipairs(E.dfhack.units.getCitizens(true)) do
    if u.id == 1 and not (env.patch and env.patch(b, u.id, 5151)) then
      for dx = -8, 8 do SHELTER[(u.pos.x + dx) .. ',' .. u.pos.y .. ',' .. u.pos.z] = true end
    end
  end
end
local function wrap(e)
  local old = e.reqscript
  e.reqscript = function(n)
    if n == 'ai-society' then return S end
    if n == 'ai-gate-call' then return env end
    if n == 'ai-feat-gates' then return F end
    return old(n)
  end
end
wrap(E) wrap(F)
env.reqscript = E.reqscript
if src then assert(load(src, 'ai-gate-call', 't', env))() end
E.stranded_citizens = function()
  local u = G.citizens[1]
  return {list = {{id = 1, x = u.pos.x, y = u.pos.y, z = u.pos.z, group = 5151, by_ai = true, cause = 'lockdown', entrance = {id = 1}}}}
end
S.cover_cut_off({id = 4})
return env
"""


def shut_out(beast_x, call=True, at=(150, 149)):
    need()
    E, G, F = TG.rig()
    G.fault = "none"
    TG.beast(G, beast_x)
    G.citizens[1].pos = t({"x": at[0], "y": at[1], "z": 171})
    p = ROOT / "lua" / "ai-gate-call.lua"
    C = TG.LUA.execute(ALARM, E, F, p.read_text(encoding="utf-8") if p.exists() else None)
    if not call:
        F.SWITCH.call = False
    E.open_entrance(1)
    G.advance(60)
    return E, G, F, C


def shelter():
    return sorted(tuple(int(v) for v in k.split(",")) for k in TG.LUA.eval("SHELTER"))


def walk(G, F, ticks):
    """DF's part: under the alarm one outside the shelter's burrow walks to its nearest tile, 10 ticks a step."""
    for _ in range(ticks // 10):
        p, tiles = G.citizens[1].pos, shelter()
        if tiles and (p.x, p.y, p.z) not in tiles:
            x, y, _z = min(tiles, key=lambda q: max(abs(q[0] - p.x), abs(q[1] - p.y)))
            p.x += (x > p.x) - (x < p.x)
            p.y += (y > p.y) - (y < p.y)
        G.advance(10)
        if F.ST.pulse is not None:
            return True
    return False


@test("the beast far off, a planter 42 tiles out: her patch of the shelter is the ground at the gate, she walks there and "
      "it opens briefly for her")
def _():
    E, G, F, C = shut_out(308)
    assert TG.shut(G)
    got = shelter()
    assert got and all(abs(x - 108) <= 7 and abs(y - 149) <= 7 for x, y, _z in got), got[:5]
    assert walk(G, F, 900) and not TG.shut(G)


@test("switched off she stays where she stands and the gate shut (as it was)")
def _():
    E, G, F, C = shut_out(308, call=False)
    assert not walk(G, F, 900) and TG.shut(G) and G.citizens[1].pos.x == 150


@test("switched off half-way (gates_call_on, or all of gates_on): she has the patch where she stands back at once, the gate stays shut")
def _():
    for change in ({"call": False}, {"on": False}):
        E, G, F, C = shut_out(308)
        walk(G, F, 100)
        p = G.citizens[1].pos
        assert 112 < p.x < 150 and (p.x, p.y, 171) not in shelter()
        F.switch(TG.t(change))
        assert (p.x, p.y, 171) in shelter() and TG.shut(G), change
        x = p.x
        assert not walk(G, F, 200) and G.citizens[1].pos.x == x and TG.shut(G), change


@test("the beast too near for the gate to open (26 tiles, as at the start): nobody is called and nothing opens")
def _():
    E, G, F, C = shut_out(134)
    assert not walk(G, F, 900) and TG.shut(G) and G.citizens[1].pos.x == 150


@test("the beast nearer the gate than she is: not called past it")
def _():
    E, G, F, C = shut_out(108 + 110, at=(108 - 130, 149))
    assert not walk(G, F, 300) and G.citizens[1].pos.x == -22


@test("called, and the beast turns to the gate: she has the patch where she stands back, the gate stays shut")
def _():
    E, G, F, C = shut_out(308)
    walk(G, F, 100)
    TG.beast(G, 148)
    G.advance(60)
    x, y = G.citizens[1].pos.x, G.citizens[1].pos.y
    assert 112 < x < 150 and TG.shut(G)
    assert (x, y, 171) in shelter() and len(TG.LUA.eval("function(c) local n = {} for k in pairs(c) do n[#n+1] = k end return n end")(C.CALLS)) == 0
    assert not walk(G, F, 200) and G.citizens[1].pos.x == x


@test("the ground at the gate leaves out the tiles beside its drawbridge (it does not move with somebody beside it)")
def _():
    E, G, F, C = shut_out(308)
    E.GATES.entrances[1].outer = t([t({"id": 88, "kind": "bridge"})])
    G.blds[88] = t({"id": 88, "x1": 109, "x2": 110, "y1": 148, "y2": 150, "z": 171, "jobs": t([])})
    rows = [(r.x, r.y) for r in C.ground(E, E.GATES.entrances[1], 5151).values()]
    assert rows and all(not (107 <= x <= 112 and 146 <= y <= 152) for x, y in rows), rows[:9]


# --- the soldier ------------------------------------------------------------------------------

def few(**kw):
    s = TW.fort("b-y251-summer", [TW.foe(0, name="Cyclops", size=865285)])
    s["civ_alert_ready"] = True
    qs = s["military"]["squads"]
    for q in qs:
        q.update(members=2, power=dict(q["power"], armed=0, weapons={}, melee_power=0.8, power=0.8), **kw)
    props: list = []
    ids = [17900]
    TW.few_rule(s, TW.CFG, qs, ids, {17900: s["others_on_map"]["threats"][0]}, set(), props, [])
    return [q["id"] for q in qs], [p.action for p in props]


@test("two soldiers with no weapon and a Cyclops about: into the shelter, once; not off the player's order, nor thirsty")
def _():
    ids, got = few()
    assert got == [{"type": "shelter_squads", "squads": ids}], got
    assert few(sheltering=True)[1] == [] and few(parched=1)[1] == [] and few(guarding=True)[1] == []
    TW.CFG["gear_bare_in_on"] = False
    try:
        assert few()[1] == []
    finally:
        TW.CFG.pop("gear_bare_in_on")


@test("a job with no building of its own (fishing, hauling) is cancelled whole: DFHack's removeWorker answers false for it")
def _():
    E, G, F, C = shut_out(308)
    TG.LUA.execute("""local E = ...
      local G = E.G
      DROPPED, WHO = {}, {}
      E.df.job_type = {[1] = 'Fish', [3] = 'ConstructBuilding'}
      E.dfhack.job = E.dfhack.job or {}
      -- (as DFHack 53.17's Job.cpp)
      E.dfhack.job.removeWorker = function(j) if not j.holder then return false end WHO[j.id].job.current_job = nil return true end
      E.dfhack.job.removeJob = function(j) DROPPED[#DROPPED + 1] = j.id WHO[j.id].job.current_job = nil return true end
      for i, job in ipairs({1, 3}) do
        local u = {id = 20 + i, military = {squad_id = 192}, mood = -1, pos = {x = 23, y = 100, z = 171},
                   job = {current_job = {id = 20 + i, job_type = job, holder = job == 3}}}
        G.citizens[i], WHO[20 + i] = u, u
      end
      E.GATES.inside = {[E.key(100, 100, 170)] = true}
    """, E)
    assert C.send_home(t([192])) == 2
    assert list(TG.LUA.eval("DROPPED").values()) == [21]          # the building's job is kept, only its worker let go
    assert C.send_home(t([192])) == 0


@test("an order to the gate or the shelter drops the outdoor job of its soldiers; not a patient's, nor one inside")
def _():
    E, G, F, C = shut_out(308)
    TG.LUA.execute("""local E = ...
      local G = E.G
      DROPPED = {}
      E.df.job_type = {[1] = 'Fish', [2] = 'Rest', [0] = 'x'}
      E.dfhack.job = E.dfhack.job or {}
      E.dfhack.job.removeWorker = function(j) DROPPED[#DROPPED + 1] = j.id for _, c in pairs(G.citizens) do if c.job.current_job == j then c.job.current_job = nil end end return true end
      local function u(id, squad, x, z, job) return {id = id, military = {squad_id = squad}, mood = -1, pos = {x = x, y = 100, z = z},
                                                      job = {current_job = {id = id, job_type = job}}} end
      G.citizens[1], G.citizens[2] = u(21, 192, 23, 171, 1), u(22, 192, 23, 171, 2)
      G.citizens[3], G.citizens[4] = u(23, 5, 23, 171, 1), u(24, 192, 100, 170, 1)
      E.GATES.inside = {[E.key(100, 100, 170)] = true}
    """, E)
    assert C.send_home(t([192])) == 1 and list(TG.LUA.eval("DROPPED").values()) == [21]
    animals = (ROOT / "lua" / "ai-society-animals.lua").read_text(encoding="utf-8")
    fort = (ROOT / "lua" / "ai-bridge-actions-fort.lua").read_text(encoding="utf-8")
    assert "send_home(sent)" in animals and "send_home(went)" in fort


if __name__ == "__main__":
    finish()
