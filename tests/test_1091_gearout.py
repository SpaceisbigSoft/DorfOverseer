"""(0.109.1, gearout) B, 24 Dec: marksdwarves sent 100 tiles out among giant cardinals for single bolts.

  * lua/ai-gear-far.lua: gear and bolts far outside off the squads' lists while there is danger, back after;
  * free_bolts and unforbid_items leave them alone (the 5 bolts handed out 6 s before the alarm of 08:44:53);
  * lua/ai-rescue-out.lua: one lying wounded outside put into the shelter's burrow while no enemy is near;
  * ai-past-beast says what the soldier lacks, not "unarmed".

    python tests/test_1091_gearout.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

FAKE = r"""
local far_src, rescue_src, beast_src, muster_src, birds_src, watch_src, save_src = ...
T, ALERT, DANGERS, HALTED, NOTES, DROPPED, GAVE = 1000, 0, {}, false, {}, 0, 0
SITE, UNITS = {}, {}
function vec(list)
    local t = {}
    for i, v in ipairs(list or {}) do t[i - 1] = v end
    return setmetatable(t, {__len = function(s) local n = 0 while rawget(s, n) ~= nil do n = n + 1 end return n end,
        __index = {insert = function(s, _, v) s[#s] = v end,
                   erase = function(s, at) local n = #s for i = at, n - 2 do s[i] = s[i + 1] end s[n - 1] = nil end}})
end
-- (ipairs over DF's vectors starts at 0)
local function dfpairs(t)
    if getmetatable(t) and getmetatable(t).__len then
        return function(s, i) i = i + 1 if rawget(s, i) ~= nil then return i, rawget(s, i) end end, t, -1
    end
    return ipairs(t)
end
ITEMS = {}
function unit_of(id) for _, u in ipairs(UNITS) do if u.id == id then return u end end end
function item(id, ty, x, flags)
    local it = {id = id, x = x, flags = flags or {on_ground = true}, getType = function() return ty end}
    ITEMS[id] = it
    return it
end
-- the gate at x100; 91-93 single bolts: far out, near the gate, forbidden far out; 94 a stack in store
item(91, 38, 230); item(92, 38, 110); item(93, 38, 200, {on_ground = true, forbid = true}); item(94, 38, 50)
item(20, 24, 180); item(21, 24, 160)       -- two weapons far out, the second beside its soldier
MAN = {id = 7, x = 150, uniform = {uniform_pickup = vec({91, 92, 20}), pickup_flags = {}}, path = {dest = {x = 230, y = 1, z = 5}},
       job = {current_job = {job_type = 5, items = {[0] = {item = ITEMS[91]}}}}}
MATE = {id = 8, x = 155, uniform = {uniform_pickup = vec({21}), pickup_flags = {}}, path = {dest = {x = -30000}}, job = {}}
local function place(hf, w)
    local uni = {}
    for c = 0, 6 do uni[c] = vec({}) end
    uni[6] = vec({{assigned = vec({w})}})
    return {occupant = hf, equipment = {uniform = uni, assigned_items = vec({w}), quiver = -1, backpack = -1, flask = -1}}
end
SQ = {id = 200, positions = vec({place(7, 20), place(8, 21)}),
      ammo = {ammunition = vec({{assigned = vec({91, 92, 93, 94})}}), ammo_items = vec({91, 94}), ammo_units = vec({7, 8}), update = {}}}
EQ = {items_assigned = {}, items_unassigned = {}, update = {}}
G = {GATES = {inside = {}, entrances = {{kind = 'surface', x = 100, y = 1, z = 5}}}, key = function(x) return x end,
     visible_dangers = function() return DANGERS, 0 end, fort_interior = function() return {group = 1} end}
for x = 0, 99 do G.GATES.inside[x] = true end
SHELTER = {id = 3, tiles = {}}
local mods = {}
local function no() return false end
mods['ai-builder'] = {}
mods['ai-util'] = {abs_tick = function() return T end, site_get = function(k, d) return SITE[k] or d end,
    site_put = function(k, v) SITE[k] = v return true end, fort_entity = function() return {squads = vec({200})} end,
    drop_job = function(u) u.job.current_job = nil DROPPED = DROPPED + 1 return true end, name_of = function() return 'M' end}
mods['ai-gates'] = G
mods['ai-status'] = {is_halted = function() return HALTED end}
mods['ai-military-gear'] = {equipment_lists = function() return EQ end, AW_LEDGER = {[20] = {}},
    GEAR_PART_LOCALS = {vec_remove = function() end, vec_add = function() end},
    assign_weapons = function(_, n) GAVE = GAVE + n return {ok = true} end}
mods['ai-military'] = {}
mods['ai-feat-gates'] = {note = function(k, t) table.insert(NOTES, k .. ': ' .. t) end}
mods['ai-society'] = {SHELTER_NAME = 'S', find_burrow = function() return SHELTER end, cover_cut_off = function() COVERED = (COVERED or 0) + 1 end}
WOUNDED = {id = 9, x = 170, flags1 = {on_ground = true}, health = {flags = {needs_healthcare = true}}}
local function load_mod(src, name)
    local env = setmetatable({}, {__index = _G})
    env.ipairs = dfpairs
    env.reqscript = function(n) return mods[n] end
    env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
    env.df = {item_type = {[38] = 'AMMO', [24] = 'WEAPON', WEAPON = 24, QUIVER = 40, AMMO = 38}, job_type = {[5] = 'PickupEquipment'}, uniform_category = {_last_item = 6},
        item = {find = function(id) return ITEMS[id] end}, squad = {find = function() return SQ end},
        historical_figure = {find = function(id) return {unit_id = id} end},
        unit = {find = function(id) return ({[7] = MAN, [8] = MATE, [9] = WOUNDED})[id] or unit_of(id) or {enemy = {caste_flags = {FLIER = id == 66}}} end},
        creature_raw = {find = function() return nil end},
        global = {world = {units = {active = UNITS}}, plotinfo = {equipment = EQ, alerts = {civ_alert_idx = ALERT, list = {[1] = {burrows = {3}}}}}}}
    setmetatable(env.df.global.plotinfo.alerts, {__index = function(_, k) if k == 'civ_alert_idx' then return ALERT end end})
    env.df.global.plotinfo.alerts.civ_alert_idx = nil
    env.dfhack = {timeout = function() return 1 end, timeout_active = function() return true end,
        items = {getPosition = function(it) return it.x, 1, 5 end, getContainedItems = function(it) return it.has end},
        units = {getPosition = function(u) return u.x, 1, 5 end, isDead = function(u) return u.dead == true end,
                 getCitizens = function() return {WOUNDED} end,
                 isAgitated = function(u) return u.agitated == true end, isAnimal = function() return true end, isAlive = function(u) return not u.dead end,
                 isInvader = no, isGreatDanger = no, isSemiMegabeast = no, isNightCreature = no, isUndead = no, isHidden = no, isCitizen = no,
                 isFortControlled = no, isTame = no, isDanger = function(u) return u.agitated == true end},
        maps = {getTileFlags = function(x) return {subterranean = x < 90} end, isValidTilePos = function() return true end,
                getWalkableGroup = function(p) return CUT and p.x > 100 and 2 or 1 end},
        burrows = {isAssignedTile = function(b, p) return b.tiles[p.x .. ',' .. p.y] == true end,
                   setAssignedTile = function(b, p, on) b.tiles[p.x .. ',' .. p.y] = on or nil end}}
    assert(load(src, name, 't', env))()
    mods[name] = env
    return env
end
load_mod(beast_src, 'ai-past-beast')
if birds_src then load_mod(birds_src, 'ai-killer-birds') end
-- the gates' own lists: the real visible_dangers (a small animal only as a pack of three) and fell_danger
REALG = load_mod(watch_src .. save_src, 'the gates')
function bird(id, x, more)
    local u = {id = id, agitated = true, pos = {x = x, y = 1, z = 5}, flags1 = {}, race = 1, caste = 0,
               enemy = {caste_flags = {FLIER = true}}, body = {size_info = {size_cur = 3500}}}
    for k, v in pairs(more or {}) do u[k] = v end
    table.insert(UNITS, u)
    return u
end
function real() G.visible_dangers = REALG.visible_dangers end
RES = load_mod(rescue_src, 'ai-rescue-out')
FARM = load_mod(far_src, 'ai-gear-far')
MUS = load_mod(muster_src, 'ai-feat-muster')
function tiles() local n = 0 for _ in pairs(SHELTER.tiles) do n = n + 1 end return n end
function flat(v) local t = {} for i = 0, #v - 1 do t[#t + 1] = tostring(v[i]) end return table.concat(t, ' ') end
"""


def _slice(name, a, b):
    s = (ROOT / "lua" / name).read_text(encoding="utf-8")
    return s[s.index(a):s.index(b, s.index(a))] + "\n"


_BIRDS = ROOT / "lua" / "ai-killer-birds.lua"
REAL = (_BIRDS.read_text(encoding="utf-8") if _BIRDS.exists() else None,
        "function sealed_below() return false end\n" + _slice("ai-gates-watch.lua", "WILD_GATE_SIZE = 200000", "-- (0.109.1) A danger shut in the caverns")
        + _slice("ai-gates-watch.lua", "function visible_dangers()", "-- (0.105.3) A gate the watcher shut opens"),
        _slice("ai-gates-save.lua", "FELL_ENEMY = 30", "local function fells()"))


def stage():
    need_lua()
    from lupa.lua53 import LuaRuntime
    L = LuaRuntime(unpack_returned_tuples=True)
    L.execute(FAKE, *((ROOT / "lua" / f"ai-{n}.lua").read_text(encoding="utf-8")
                      for n in ("gear-far", "rescue-out", "past-beast", "feat-muster")),
              *REAL)
    return L, L.globals()


def lists(L):
    return [L.eval(e) for e in ("flat(SQ.ammo.ammunition[0].assigned)", "flat(SQ.ammo.ammo_items)", "flat(SQ.ammo.ammo_units)",
                                "flat(SQ.positions[0].equipment.uniform[6][0].assigned)", "flat(SQ.positions[0].equipment.assigned_items)",
                                "flat(MAN.uniform.uniform_pickup)")]


@test("the alarm: what lies far out is off the lists and forbidden, the walk to it stopped, a weapon from the store asked for")
def _():
    L, g = stage()
    g.ALERT = 1
    assert g.FARM.look() is True
    assert lists(L) == ["92 94", "94", "8", "", "", "92"], lists(L)
    assert g.ITEMS[91].flags.forbid and g.ITEMS[20].flags.forbid and not g.ITEMS[92].flags.forbid and not g.ITEMS[94].flags.forbid
    assert g.DROPPED == 1 and g.GAVE == 1 and g.MAN.uniform.pickup_flags.update and "gear_far" in g.NOTES[1]
    assert L.eval("flat(SQ.positions[1].equipment.assigned_items)") == "21"      # (its soldier stands 5 tiles from it)


@test("calm: let go again only after a day without alarm or flier, and never what was forbidden before")
def _():
    L, g = stage()
    g.ALERT = 1
    g.FARM.look()
    g.ALERT = 0
    g.T += 600
    assert g.FARM.look() is True and g.ITEMS[91].flags.forbid
    g.T += 700
    assert g.FARM.look() is False and not g.ITEMS[91].flags.forbid and not g.ITEMS[20].flags.forbid and g.ITEMS[93].flags.forbid
    assert g.FARM.look() is False


@test("a flier within 60 tiles of the piece, one on foot within 40; one farther off, the halt and the switch: nothing taken")
def _():
    for how, taken in (("flier", True), ("walker", False), ("near walker", True), ("halt", False), ("off", False)):
        L, g = stage()
        L.execute("DANGERS = {{id = %d, pos = {x = %d, y = 1, z = 5}}}" % (66 if how == "flier" else 65, 250 if "near" in how else 280))
        if how in ("halt", "off"):
            g.ALERT = 1
        g.HALTED = how == "halt"
        if how == "off":
            assert g.FARM.mode(L.table_from({"far": False, "rescue": True})).ok
        g.FARM.look()
        assert bool(g.ITEMS[91].flags.forbid) is taken, how
    L, g = stage()                                  # switched off in the middle: all let go at once
    g.ALERT = 1
    g.FARM.look()
    g.FARM.mode(L.table_from({"far": False, "rescue": True}))
    g.FARM.look()
    assert not g.ITEMS[91].flags.forbid


@test("the test for others: a bolt far out waits in peace too; weapons and forbidden things only in a danger")
def _():
    L, g = stage()
    peace, now = g.FARM.tester(False), g.FARM.tester(True)
    assert peace(230, 1, 5) and not peace(110, 1, 5) and not peace(50, 1, 5) and not now(230, 1, 5)
    g.ALERT = 1
    g.FARM.look()
    assert g.FARM.tester(True)(230, 1, 5) and not g.FARM.tester(True)(None, None, None)
    g.G.GATES.inside = None                          # (the gates not mapped: nobody knows what is far)
    assert not g.FARM.tester(False)(230, 1, 5)


@test("the hand-out: a bolt far out is no free bolt (the squad was given five of them, one by one)")
def _():
    from test_r2_h4 import ammo_env
    lua, n, env, eq, sq7, sq8 = ammo_env()
    M = lua.eval("function(env) return env.reqscript('ai-military-gear') end")(env)
    lua.execute("""local env, M = ...
        M.far_test = function(now) return function(x) return now == false and x == 230 end end
        for id, x in pairs({[91] = 230, [92] = 110}) do
            local it = env.df.item.find(id)
            it.flags.on_ground, it.x = true, x
        end
        local old = env.dfhack.items.getPosition
        env.dfhack.items.getPosition = function(it) if it.x then return it.x, 1, 5 end return old(it) end""", env, M)
    free = env.free_bolts()
    assert sorted(free[i].it.id for i in range(1, n(free) + 1)) == [92, 93, 94, 98]


@test("the weapons' pool and the forbidden let go ask it too, while there is danger")
def _():
    text = {n: (ROOT / "lua" / f"ai-{n}.lua").read_text(encoding="utf-8")
            for n in ("military-gear", "military-gear-fixes", "disposal")}
    assert all("far_test(true)" in text[n] for n in ("military-gear", "military-gear-fixes")) and "tester(true)" in text["disposal"]


@test("wounded outside in the alarm: nine tiles round him in the shelter while no enemy is near, out again when one comes")
def _():
    L, g = stage()
    g.RES.look()
    assert g.tiles() == 0                            # (no alarm: DF's rescuers go as they like)
    g.ALERT = 1
    g.RES.look()
    assert g.tiles() == 9 and "rescue_out" in g.NOTES[1]
    L.execute("DANGERS = {{id = 65, pos = {x = 200, y = 1, z = 5}}}")
    g.RES.look()
    assert g.tiles() == 9                            # (30 tiles: between the two)
    L.execute("DANGERS[1].pos.x = 190")
    g.RES.look()
    assert g.tiles() == 0
    L.execute("DANGERS[1].pos.x = 200")
    g.RES.look()
    assert g.tiles() == 0                            # (not begun again so near)


@test("none for a flier 60 tiles off, an enemy on the way home, one cut off, already up, halted or switched off; fetched: over")
def _():
    for how in ("DANGERS = {{id = 66, pos = {x = 230, y = 1, z = 5}}}", "DANGERS = {{id = 65, pos = {x = 105, y = 20, z = 5}}}",
                "CUT = true", "WOUNDED.flags1.on_ground = false", "HALTED = true",
                "SITE['ai-overseer/gear-far-off'] = {rescue = true}"):
        L, g = stage()
        g.ALERT = 1
        L.execute(how)
        g.RES.look()
        assert g.tiles() == 0, how
    L, g = stage()
    g.ALERT = 1
    g.RES.look()
    g.WOUNDED.x = 160                                # (carried)
    g.RES.look()
    assert g.tiles() == 0


@test("the rescue's tiles never stay behind: a gate shut, the gates unmapped or the game loaded in between, then an enemy beside him")
def _():
    beside = "DANGERS = {{id = 65, pos = {x = 171, y = 2, z = 5}}}"
    for one, two in (("CUT = true", "CUT = false"), ("KEEP = G.GATES.inside G.GATES.inside = nil", "G.GATES.inside = KEEP"),
                     ("for k in pairs(RES.OUT or {}) do RES.OUT[k] = nil end", "")):
        L, g = stage()
        g.ALERT = 1
        g.RES.look()
        assert g.tiles() == 9
        L.execute(one)
        if two:
            g.RES.look()
            assert g.tiles() == 0, one               # (whatever the walk group)
            L.execute(two)
            g.RES.look()
        L.execute(beside)
        g.RES.look()
        assert g.tiles() == 0, one
    L, g = stage()                                   # loaded with the alarm down: the leftovers go
    g.ALERT = 1
    g.RES.look()
    L.execute("for k in pairs(RES.OUT or {}) do RES.OUT[k] = nil end")
    g.ALERT = 0
    g.RES.look()
    assert g.tiles() == 0 and L.eval("next(SITE['ai-overseer/rescue-out'])") is None


@test("a tile that would not come out keeps its record, and is tried again")
def _():
    L, g = stage()
    g.ALERT = 1
    g.RES.look()
    L.execute("SET = RES.dfhack.burrows.setAssignedTile RES.dfhack.burrows.setAssignedTile = function() error('no') end")
    g.ALERT = 0
    assert g.RES.look() is True and g.tiles() == 9
    L.execute("RES.dfhack.burrows.setAssignedTile = SET")
    assert g.RES.look() is False and g.tiles() == 0


@test("a beast shut in the caverns below does not keep the rescuers in; the same one loose does")
def _():
    for sealed, n in (("true", 9), ("false", 0)):
        L, g = stage()
        g.ALERT = 1
        L.execute("DANGERS = {{id = 65, sealed = %s, pos = {x = 172, y = 1, z = -20}}}" % sealed)
        g.RES.look()
        assert g.tiles() == n, sealed


@test("armour taken off is asked for again, at once and after the calm: every kind's update flag")
def _():
    L, g = stage()
    L.execute("""ITEMS[91].x, ITEMS[20].x, ITEMS[21].x, ITEMS[30] = 50, 50, 50, nil
        item(30, 25, 200)
        SQ.positions[0].equipment.uniform[0] = vec({{assigned = vec({30})}})""")
    kinds = ("weapon", "armor", "shoes", "shield", "helm", "gloves", "pants", "ammo", "backpack", "quiver", "flask")
    g.ALERT = 1
    g.FARM.look()
    assert g.ITEMS[30].flags.forbid
    assert all(g.EQ.update[k] and g.SQ.ammo.update[k] for k in kinds), dict(g.EQ.update)
    L.execute("EQ.update, SQ.ammo.update = {}, {}")
    g.T += 100
    g.FARM.look()
    assert not dict(g.EQ.update)                     # (nothing more taken: DF is not asked at every look)
    g.ALERT = 0
    g.T += 1300
    g.FARM.look()
    assert not g.ITEMS[30].flags.forbid and all(g.EQ.update[k] and g.SQ.ammo.update[k] for k in kinds)


@test("the real list of dangers: one or two killer birds are none to it, three 150 tiles off are three")
def _():
    for xs, n in (((170,), 0), ((170, 172), 0), ((390, 392, 394), 3)):
        L, g = stage()
        for i, x in enumerate(xs):
            g.bird(70 + i, x)
        g.real()
        assert L.eval("#REALG.visible_dangers()") == n


@test("one or two killer birds near keep gear, rescuers and woodcutters off; three 150 tiles off none of them")
def _():
    # the piece x230, the wounded x170, the tree x170, the gate x100
    for xs, off in (((200,), True), ((200, 210), True), ((390, 392, 394), False)):
        L, g = stage()
        for i, x in enumerate(xs):
            g.bird(70 + i, x)
        g.real()
        g.FARM.look()
        assert bool(g.ITEMS[91].flags.forbid) is off, ("gear", xs)
        g.ALERT = 1
        g.RES.look()
        assert g.tiles() == (0 if off else 9), ("rescue", xs)
        dd = L.eval("REALG.fell_danger(REALG.visible_dangers(), {x = 170, y = 1, z = 5}, 5000)")
        assert (dd is not None) is off, ("tree", xs)
    L, g = stage()                                   # (over the way home, not over him)
    g.WOUNDED.x = 240
    g.bird(70, 120)
    g.real()
    g.ALERT = 1
    g.RES.look()
    assert g.tiles() == 0


@test("none of them: a raven, a calm one, a caged, dead or walking one, one in the caverns")
def _():
    for more in ("{body = {size_info = {size_cur = 1200}}}", "{agitated = false}", "{flags1 = {caged = true}}", "{dead = true}",
                 "{enemy = {caste_flags = {FLIER = false}}}", "{pos = {x = 80, y = 1, z = 5}}"):
        L, g = stage()
        L.execute("bird(70, 200, %s)" % more)
        assert L.eval("#FARM.reqscript('ai-killer-birds').birds()") == 0, more


@test("a piece is held for the bird over it alone, and let go a day after it has gone 75 tiles off, whatever flies elsewhere")
def _():
    L, g = stage()
    g.ITEMS[91].x = 400                              # another bolt far from the bird
    b = g.bird(70, 170)
    g.real()
    g.FARM.look()
    assert g.ITEMS[20].flags.forbid and not g.ITEMS[91].flags.forbid
    now = g.FARM.tester(True)
    assert now(180, 1, 5) and not now(400, 1, 5)
    b.pos.x = 250                                    # 70 off: between the two
    for _i in range(10):
        g.T += 600
        g.FARM.look()
    assert g.ITEMS[20].flags.forbid
    b.pos.x = 260
    g.T += 600
    g.FARM.look()
    assert g.ITEMS[20].flags.forbid and g.FARM.tester(True)(180, 1, 5)      # (its day)
    g.T += 700
    assert g.FARM.look() is True and not g.ITEMS[20].flags.forbid
    assert L.eval("next(SITE['ai-overseer/gear-far'])") is None


@test("the note says what he lacks: B's marksdwarf had his crossbow in hand")
def _():
    L, g = stage()
    L.execute("BEAST = RES.reqscript('ai-past-beast')")
    lacks = g.BEAST.lacks
    row = L.table_from
    assert lacks(row({"held": False})) == "no weapon in hand"
    assert lacks(row({"held": True, "ranged": True, "bolts": 0, "quiver": True})) == "a crossbow, no bolts in the quiver"
    assert "no quiver" in lacks(row({"held": True, "ranged": True, "bolts": 0, "quiver": False}))


@test("the brain keeps the bridge's switches as its settings have them; an older bridge is not asked")
def _():
    from features import f_gear as F
    ctx = SimpleNamespace(cfg=dict(F.CONFIG), memory=None)

    def ask(sec, **cfg):
        out: list = []
        F.far_mode({"gear_far": sec}, SimpleNamespace(cfg=dict(ctx.cfg, **cfg)), out, [])
        return [p.action for p in out]
    both = {"far": True, "rescue": True}
    assert ask(both) == [] and ask({}) == [] and ask({"error": "x"}) == []
    assert ask(both, gear_far_on=False) == [{"type": "gear_far_mode", "far": False, "rescue": True}]
    assert ask(both, gear_on=False) == [{"type": "gear_far_mode", "far": False, "rescue": False}]


if __name__ == "__main__":
    finish()
