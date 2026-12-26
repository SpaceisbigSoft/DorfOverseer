"""(0.110 stores) lua/ai-feat-stores.lua and lua/ai-feat-zoo.lua on a small made-up fort:
the season's fields dealt, uniforms over clothes for the bare, the pile for the bins, the
grazer without grass, dead training orders, the kiln's reaction.

    python tests/test_110_stores_lua.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402

from lupa.lua53 import LuaRuntime  # noqa: E402

WORLD = r"""
local srcs = ...
local W = {site = {}, tick = 100 * 1200, plots = {}, uniforms = {['7'] = 'Steel'}, sq = {}, units = {}, unpastured = {}}
local env = setmetatable({}, {__index = _G})
W.env = env
local function vec(t)
  t = t or {}
  local v = {n = #t}
  for i, x in ipairs(t) do v[i - 1] = x end
  v.insert = function(self, at, x)
    if at == '#' then at = self.n end
    for i = self.n, at + 1, -1 do self[i] = self[i - 1] end
    self[at] = x; self.n = self.n + 1
  end
  v.erase = function(self, at) for i = at, self.n - 2 do self[i] = self[i + 1] end self[self.n - 1] = nil; self.n = self.n - 1 end
  return setmetatable(v, {__len = function(s) return s.n end})
end
W.vec = vec
env.ipairs = function(t)
  local mt = getmetatable(t)
  if mt and mt.__len then
    return function(s, i) i = i + 1; if i < s.n then return i, s[i] end end, t, -1
  end
  return ipairs(t)
end
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
local raws = vec({{id = 'PLUMP', s = {[0] = 1, 1, 1, 1}, under = true}, {id = 'PIGTAIL', s = {[1] = 1, [2] = 1}, under = true},
                  {id = 'BERRY', s = {[0] = 1, 1, 1, 1}}})
W.hf = {}
env.df = {
  global = {cur_year = 5, plotinfo = {equipment = {update = {}}, training = {}}, world = {
    raws = {plants = {all = raws}, reactions = {reactions = {}}},
    buildings = {other = {STOCKPILE = {}, ANY_ZONE = {}, WORKSHOP_ANY = {}}}, items = {other = {BIN = {}}}}},
  plant_raw = {find = function(i) return raws[i] end},
  uniform_category = {pants = 'pants', shoes = 'shoes', body = 'body'},
  inv_item_role_type = {Worn = 2},
  item_type = {[1] = 'PANTS', [2] = 'SHOES', [3] = 'ARMOR', [4] = 'BIN', [5] = 'STATUE', [6] = 'TOOL'},
  building_type = {Stockpile = 9}, building = {find = function(id) return W.b and W.b[id] end},
  squad = {find = function(id) return W.sq[id] end},
  historical_figure = {find = function(id) return {unit_id = id} end},
  unit = {find = function(id) return W.units[id] end},
}
env.dfhack = {items = {getContainedItems = function() return {} end, getSubtypeDef = function(t, s) return {id = s} end,
    getPosition = function(it) return it.x, it.y, it.z end},
  buildings = {findAtTile = function(p) return W.at and W.at(p) end, containsTile = function() return true end,
    getStockpileContents = function(sp) return sp.has or {} end},
  units = {isActive = function(u) return not u.away end, isDead = function(u) return u.dead == true end, isWar = function(u) return u.war == true end,
    isHunter = function() return false end, isPet = function(u) return u.pet == true end, isAdult = function() return true end}}
local U = {now_tick = function() return W.tick end, site_get = function(k, d) return W.site[k] or d end,
  site_put = function(k, v) W.site[k] = v; return true end, units_active = function() return W.active or {} end}
local B = {FARM_CROPS_KEY = 'fc', farm_plot_buildings = function() return W.plots end, current_season = function() return W.season or 1 end,
  farm_crops_data = function() W.site.fc = W.site.fc or {set = {}}; return W.site.fc end,
  plot_place = function(x) return {under = x < 100} end,
  crop_in_season = function(r, s) return r.s[s] ~= nil end,
  crop_grows_on = function(r, p) return (r.under == true) == p.under end,
  qf_try = function(mode, cell, z, x, y, dry) W.placed = {mode = mode, text = cell[1].text, x = x, y = y}; return true end}
W.B = B
local F = {sown = function(b) return b.sown end, pick_record = function(d, k, s, n) return {t = {}} end, was_picked = function() return false end}
env.reqscript = function(n)
  return ({['ai-util'] = U, ['ai-builder'] = B, ['ai-feat-farms'] = F,
    ['ai-military'] = {ai_uniforms = function() return W.uniforms end},
    ['ai-herd'] = {kept_all = function() return W.kept or {} end, fort_animal = function() return true end},
    ['ai-society'] = {unpastured_grazers = function() return W.unpastured end},
    ['ai-food-store'] = {inside_rect = function(box, w, h) return {x = 50, y = 50, z = 1, w = w, h = h} end}})[n]
end
W.mods = {}
for name, src in pairs(srcs) do
  local e = setmetatable({}, {__index = env})
  assert(load(src, name, 't', e))()
  W.mods[name] = e
end
function W.plot(id, x, w, crops, sown)
  local b = {id = id, centerx = x, centery = 1, z = 1, x1 = 1, x2 = w, y1 = 1, y2 = 1, plant_id = {[0] = crops, crops, crops, crops}, sown = sown}
  table.insert(W.plots, b); return b
end
function W.soldier(place, pants)
  local spec = function(n) return {assigned = vec(n and {1} or {})} end
  local pos = {occupant = 10 + place, equipment = {flags = {replace_clothing = true},
    uniform = {pants = {spec(pants)}, shoes = {spec(true)}, body = {spec(true)}}}}
  W.units[10 + place] = {id = 10 + place, inventory = {{mode = 2, item = {getType = function() return 2 end}},
    {mode = 2, item = {getType = function() return 3 end}}}}
  W.sq[7] = W.sq[7] or {id = 7, positions = vec()}      -- (from 0, as DF's)
  W.sq[7].positions:insert('#', pos); return pos
end
return W
"""


def world():
    lua = LuaRuntime(unpack_returned_tuples=True)
    srcs = lua.table_from({n: (ROOT / f"lua/ai-feat-{n}.lua").read_text(encoding="utf-8") for n in ("stores", "zoo", "crafts")})
    w = lua.execute("return function(...) " + WORLD + " end")(srcs)
    return lua, w


def act(lua, w, mod, name, code="{}"):
    return w.mods[mod].FEATURE.actions[name](lua.eval(code))


@test("fields: the sown plot stays, a wanted crop stays, the short crop gets the plot that fits, the rest fallow")
def _():
    lua, w = world()
    a, b, c, d = w.plot(1, 1, 10, 0, True), w.plot(2, 1, 6, 1, False), w.plot(3, 1, 12, 0, False), w.plot(4, 1, 4, 0, False)
    w.site.fc = lua.eval("{set = {['3'] = {0, 0, 0, 0}, ['4'] = {0, 0, 0, 0}, ['2'] = {1, 1, 1, 1}}}")
    r = act(lua, w, "stores", "stores_fields", "{plan = {summer = {{'PIGTAIL', 18}}}}")
    assert r.ok and [x.plant_id[1] for x in (a, b, c, d)] == [0, 1, 1, -1], [x.plant_id[1] for x in (a, b, c, d)]
    assert r.fallow == 1 and r.sown == 1 and r.tiles == 28, dict(r)
    assert a.plant_id[0] == 0, "the player's crop in a season to come stays (never set by the AI)"


@test("fields: a dry run changes nothing; no underground crop goes under the sky")
def _():
    lua, w = world()
    a, sky = w.plot(1, 1, 10, -1, False), w.plot(2, 200, 10, -1, False)
    r = act(lua, w, "stores", "stores_fields", "{dry_run = true, plan = {summer = {{'PLUMP', 40}}}}")
    assert r.changed == 1 and a.plant_id[1] == -1
    act(lua, w, "stores", "stores_fields", "{plan = {summer = {{'PLUMP', 40}}}}")
    assert a.plant_id[1] == 0 and sky.plant_id[1] == -1


@test("dress: five days bare and the uniform goes over clothes; with the piece given and two weeks past, back")
def _():
    lua, w = world()
    bare, whole = w.soldier(0, False), w.soldier(1, True)
    w.units[11].inventory = lua.eval("{{mode=2,item={getType=function() return 1 end}},{mode=2,item={getType=function() return 2 end}},"
                                     "{mode=2,item={getType=function() return 3 end}}}")
    rep = w.mods["stores"].FEATURE.sections.stores_watch
    assert rep().dress.due == 0
    w.tick += 6 * 1200
    assert rep().dress.due == 1
    r = act(lua, w, "stores", "stores_dress")
    assert r.ok and bare.equipment.flags.replace_clothing is False and whole.equipment.flags.replace_clothing is True
    assert w.mods["stores"].over_clothes(7, 0) and not w.mods["stores"].over_clothes(7, 1)
    w.tick += 20 * 1200
    assert rep().dress.back == 0, "still no piece for him"
    bare.equipment.uniform.pants = lua.eval("{{assigned = {1}}}")
    w.tick += 1200
    assert rep().dress.back == 1
    act(lua, w, "stores", "stores_dress")
    assert bare.equipment.flags.replace_clothing is True and not w.mods["stores"].over_clothes(7, 0)


@test("dress: the package switched off puts every uniform back")
def _():
    lua, w = world()
    bare = w.soldier(0, False)
    w.mods["stores"].FEATURE.sections.stores_watch()
    w.tick += 6 * 1200
    act(lua, w, "stores", "stores_dress")
    assert bare.equipment.flags.replace_clothing is False
    act(lua, w, "stores", "stores_dress", "{off = true}")
    assert bare.equipment.flags.replace_clothing is True


@test("bins: a pile full of single things gets a small pile beside it, a bin a tile, linked to nothing (0.113: its bins would come over the link alone)")
def _():
    lua, w = world()
    lua.globals().W = w
    lua.execute("""
      local it = function(x, y) return {x = x, y = y, z = 1, getType = function() return 3 end} end
      local has = {}
      for x = 1, 3 do for y = 1, 3 do table.insert(has, it(x, y)) end end
      local full = {id = 5, x1 = 1, x2 = 3, y1 = 1, y2 = 3, z = 1, has = has, settings = {flags = {finished_goods = true}},
                    links = {give_to_pile = W.vec(), take_from_pile = W.vec()}, getType = function() return 9 end}
      local new = {id = 6, x1 = 50, x2 = 54, y1 = 50, y2 = 54, z = 1, settings = {flags = {finished_goods = true}}, storage = {max_bins = 0},
                   links = {give_to_pile = W.vec(), take_from_pile = W.vec()}, getType = function() return 9 end}
      W.b = {[6] = new}
      W.at = function(p) return p.x >= 50 and new or nil end
      W.env.df.global.world.buildings.other.STOCKPILE = {full}
      W.full, W.new = full, new
    """)
    r = act(lua, w, "stores", "stores_bin_pile")
    assert r.ok and w.new.storage.max_bins == 25, dict(r)
    assert len(w.new.links.take_from_pile) == 0 and len(w.full.links.give_to_pile) == 0


@test("cull: the hungriest spare grazer; never a pet, a kept one or the last of its kind")
def _():
    lua, w = world()
    lua.globals().W = w
    lua.execute("""
      local function g(id, sex, hunger, pet) return {id = id, race = 1, sex = sex, flags2 = {}, name = {}, pet = pet, counters2 = {hunger_timer = hunger}} end
      W.active = {g(1, 0, 5), g(2, 0, 50), g(3, 0, 90, true), g(4, 1, 99), g(5, 0, 95)}
      W.unpastured, W.kept = W.active, {[5] = true}
    """)
    days = lambda: sorted(w.mods["stores"].FEATURE.sections.stores_watch().herd.days.values())
    assert days() == [0, 0], days()
    assert act(lua, w, "stores", "stores_cull").ok is False, "none has gone two weeks"
    w.tick += 15 * 1200
    lua.execute("table.insert(W.active, {id = 9, race = 1, sex = 0, flags2 = {}, name = {}, counters2 = {hunger_timer = 999}})")
    assert days() == [0, 15, 15], "the newcomer has a count of its own"
    r = act(lua, w, "stores", "stores_cull")
    assert r.ok and r.unit_id == 2 and w.active[2].flags2.slaughter is True, dict(r)
    assert act(lua, w, "stores", "stores_cull").rejected, "one waits already"


@test("zoo: training orders for the dead, the gone and the trained come off the list, the others stay")
def _():
    lua, w = world()
    lua.globals().W = w
    lua.execute("""
      local function o(id) return {animal_id = id, flags = {train_war = true}, delete = function() W.freed = (W.freed or 0) + 1 end} end
      W.units[1], W.units[2], W.units[4] = {dead = true}, {}, {war = true}
      W.env.df.global.plotinfo.training.training_assignments = W.vec({o(1), o(2), o(3), o(4)})
    """)
    r = act(lua, w, "zoo", "zoo_training")
    left = w.env.df["global"].plotinfo.training.training_assignments
    assert r.ok and r.cleared == 3 and left.n == 1 and left[0].animal_id == 2 and w.freed == 3, dict(r)


@test("dyes: dye powders, dyed and plain cloth told apart; what is forbidden or a trader's isn't counted")
def _():
    lua, w = world()
    lua.globals().W = w
    lua.execute("""
      local function it(f, n, im, dye) return {flags = f or {}, improvements = im or {}, dye = dye, getStackSize = function() return n or 1 end} end
      W.env.dfhack.matinfo = {decode = function(i) return {material = {flags = {IS_DYE = i.dye}}} end}
      local other = W.env.df.global.world.items.other
      other.STATUE, other.TOOL, other.TOY = {}, {}, {}
      other.POWDER_MISC = {it(nil, 3, nil, true), it(nil, 5, nil, false), it({forbid = true}, 7, nil, true)}
      other.CLOTH = {it(nil, 1, {{dye = {mat_type = -1}}}), it(nil, 1, {{dye = {mat_type = 420}}}), it(nil, 1, {{}}), it({trader = true})}
    """)
    r = w.mods["crafts"].FEATURE.sections.crafts_watch()
    assert (r.dye, r.dyed, r.undyed) == (3, 1, 2), dict(r)
    src = (ROOT / "lua/ai-siege.lua").read_text(encoding="utf-8")
    assert "Dyers = 'wd'" in src, "quickfort's key of the dyer's shop (internal/quickfort/build.lua)"
    assert "dye_cloth = {job = 'DyeCloth'}" in (ROOT / "lua/ai-bridge-orders.lua").read_text(encoding="utf-8")


@test("zoo: a caged wild beast's own cage is built in a hall with free floor all round; never an invader's, a tame one's or a built cage")
def _():
    lua, w = world()
    lua.globals().W = w
    lua.execute("""
      W.built, W.wall = {}, nil
      local e = W.env
      local function cage(f) return {flags = f or {}, x = 1, y = 1, z = 1, getType = function() return 8 end} end
      local function beast(id, o, c) local u = o or {}; u.id, u.flags1, u.cage = id, {caged = true}, c or cage(); W.units[id] = u; return u end
      e.df.item_type[8] = 'CAGE'
      e.df.building_type.Cage = 33
      e.df.civzone_type = {MeetingHall = 1, AnimalTraining = 2}
      e.df.global.plotinfo.training.training_assignments = W.vec({{animal_id = 4, flags = {}}})
      W.hall = {type = 1, x1 = 20, x2 = 24, y1 = 20, y2 = 24, z = 1}
      e.df.global.world.buildings.other.ANY_ZONE = {W.hall}
      W.active = {beast(1, {invader = true}), beast(2, {tame = true}), beast(3, nil, cage({in_building = true})), beast(4), beast(5, {great = true}),
                  beast(9), beast(10)}
      local u = e.dfhack.units
      u.isAnimal, u.isUndead = function() return true end, function() return false end
      u.isTame, u.isInvader, u.isGreatDanger = function(x) return x.tame == true end, function(x) return x.invader == true end, function(x) return x.great == true end
      u.getContainer, u.getRaceReadableName = function(x) return x.cage end, function() return 'jaguar' end
      e.dfhack.maps = {canWalkBetween = function() return not W.far end}
      W.B.tile_info = function(x, y) return {shape = (x == W.wall) and 'WALL' or 'FLOOR'} end
      e.dfhack.buildings.constructBuilding = function(i)
        table.insert(W.built, i); i.items[1].flags.in_building = true; return {id = 77} end
    """)
    dry = act(lua, w, "zoo", "zoo_show", "{dry_run = true}")
    assert dry.ok and dry.unit_id == 9 and len(w.built) == 0, dict(dry)
    r = act(lua, w, "zoo", "zoo_show")
    b = w.built[1]
    assert r.ok and b.type == 33 and (b.pos.x, b.pos.y) == (21, 21), (dict(r), dict(b.pos))
    assert b["items"][1] is not None and w.units[9].cage.flags.in_building
    rep = w.mods["zoo"].FEATURE.sections.zoo_watch()
    assert (rep.beasts, rep.asked, rep.shown) == (1, 1, 1), dict(rep)
    w.wall = 22                                            # a pillar in the middle: every tile has it beside it
    assert act(lua, w, "zoo", "zoo_show").ok is False and len(w.built) == 1
    w.wall, w.far = None, True
    assert act(lua, w, "zoo", "zoo_show").ok is False, "a hall the haulers can't walk to"
    w.far = False
    assert act(lua, w, "zoo", "zoo_show").ok and w.units[10].cage.flags.in_building
    assert act(lua, w, "zoo", "zoo_show").rejected, "none left"


@test("kiln: the reaction found by what it fires and makes")
def _():
    lua, w = world()
    lua.globals().W = w
    lua.execute("""
      W.env.df.global.world.raws.reactions.reactions = {
        {code = 'MAKE_OTHER', reagents = {{has_material_reaction_product = 'GYPSUM'}}, products = {{item_type = 5}}},
        {code = 'FIRE_STATUE', reagents = {{has_material_reaction_product = 'FIRED_MAT'}}, products = {{item_type = 5}}},
        {code = 'FIRE_POT', reagents = {{has_material_reaction_product = 'FIRED_MAT'}}, products = {{item_type = 6, item_subtype = 'ITEM_TOOL_LARGE_POT'}}}}
    """)
    k = w.mods["crafts"].kiln_reaction
    assert k("statue") == "FIRE_STATUE" and k("pot") == "FIRE_POT" and k("hive") is None


@test("fields: a thirsty fort's one plot goes to the brew, not to the two tiles of a kitchen crop")
def _():
    lua, w = world()
    a = w.plot(1, 1, 12, -1, False)
    act(lua, w, "stores", "stores_fields", "{first = {'PLUMP'}, plan = {summer = {{'PLUMP', 10}, {'PIGTAIL', 2}}}}")
    assert a.plant_id[1] == 0, a.plant_id[1]


@test("fields: every plot sown with another crop is no refusal: the coming seasons are set")
def _():
    lua, w = world()
    a = w.plot(1, 1, 10, 0, True)
    r = act(lua, w, "stores", "stores_fields", "{plan = {summer = {{'PIGTAIL', 10}}, autumn = {{'PIGTAIL', 10}}}}")
    assert r.ok and a.plant_id[1] == 0, dict(r)


@test("fields: a big plot that holds a wanted kitchen crop goes to the brew a thirsty fort is short of")
def _():
    lua, w = world()
    big, small = w.plot(1, 1, 25, 1, False), w.plot(2, 1, 9, -1, False)
    w.site.fc = lua.eval("{set = {['1'] = {1, 1, 1, 1}}}")
    act(lua, w, "stores", "stores_fields", "{first = {'PLUMP'}, plan = {summer = {{'PLUMP', 25}, {'PIGTAIL', 4}}}}")
    assert (big.plant_id[1], small.plant_id[1]) == (0, 1)


@test("fields: what is short under the sky leaves no spare plot below in crop")
def _():
    lua, w = world()
    low, spare = w.plot(1, 1, 10, 1, False), w.plot(2, 1, 10, 0, False)
    w.site.fc = lua.eval("{set = {['1'] = {1, 1, 1, 1}, ['2'] = {0, 0, 0, 0}}}")
    act(lua, w, "stores", "stores_fields", "{under = {'PLUMP', 'PIGTAIL'}, plan = {summer = {{'PIGTAIL', 10}, {'BERRY', 10}}}}")
    assert (low.plant_id[1], spare.plant_id[1]) == (1, -1)


@test("fields: a plan nothing can grow is refused and changes nothing; one half met leaves what grows, but not a crop at rest")
def _():
    for rest, want in (("{}", 2), ("{'BERRY'}", -1)):
        lua, w = world()
        sky, low = w.plot(1, 200, 10, 2, False), w.plot(2, 200, 10, -1, False)
        w.site.fc = lua.eval("{set = {['1'] = {2, 2, 2, 2}}}")
        r = act(lua, w, "stores", "stores_fields", "{plan = {summer = {{'PIGTAIL', 20}}}}")
        assert r.ok is False and sky.plant_id[1] == 2, dict(r)
        low.centerx = 1
        r = act(lua, w, "stores", "stores_fields", "{under = {'PLUMP'}, rest = %s, plan = {summer = {{'PIGTAIL', 20}}}}" % rest)
        assert r.ok and low.plant_id[1] == 1 and sky.plant_id[1] == want and r.unmet == 10, (dict(r), sky.plant_id[1])


@test("dress: a man gone from his squad leaves no exception to the next in his place")
def _():
    lua, w = world()
    w.soldier(0, False)
    rep = w.mods["stores"].FEATURE.sections.stores_watch
    rep()
    w.tick += 6 * 1200
    act(lua, w, "stores", "stores_dress")
    assert w.mods["stores"].over_clothes(7, 0)
    w.units[10].dead = True
    w.tick += 1200
    rep()
    assert not w.mods["stores"].over_clothes(7, 0)


@test("dress: a new uniform that replaces clothes again is seen as due and put right")
def _():
    lua, w = world()
    bare = w.soldier(0, False)
    rep = w.mods["stores"].FEATURE.sections.stores_watch
    rep()
    w.tick += 6 * 1200
    act(lua, w, "stores", "stores_dress")
    bare.equipment.flags.replace_clothing = True
    w.tick += 1200
    assert rep().dress.due == 1
    act(lua, w, "stores", "stores_dress")
    assert bare.equipment.flags.replace_clothing is False


@test("bins: an empty bin on a pile that uses bins is no idle one; one stored as furniture, or on the floor, is")
def _():
    lua, w = world()
    lua.globals().W = w
    lua.execute("""
      local function pile(n) return {id = n, storage = {max_bins = n}, settings = {flags = {}}, getType = function() return 9 end} end
      W.at = function(p) return ({pile(5), pile(0)})[p.x] end
      local function bin(x) return {x = x, y = 1, z = 1, flags = {on_ground = true}, getType = function() return 4 end} end
      W.env.df.global.world.items.other.BIN = {bin(1), bin(2), bin(3)}
    """)
    assert w.mods["stores"].FEATURE.sections.stores_watch().bins.empty == 2


if __name__ == "__main__":
    finish()
