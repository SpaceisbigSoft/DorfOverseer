"""(0.110) The probes on copies: tools/probes/*.lua over a strict made-up fort (tests/probe_world.py), and
tools/probe_copies.py over a made-up PC (tests/night_fakes.py).

    python tests/test_110_probes.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, need_lua, test  # noqa: E402

need_lua()
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from probe_world import PROBES, World  # noqa: E402

FILES = sorted(p.name for p in PROBES.glob("*.lua"))


# --- the probes ------------------------------------------------------------------------------

@test("probes: nothing but DFHack, no write of any kind in them, one JSON line")
def _():
    assert len(FILES) == 6, FILES
    for n in FILES:
        src = (PROBES / n).read_text(encoding="utf-8")
        code = re.sub(r"--[^\n]*", "", src)
        assert src.isascii(), n
        for bad in ("reqscript", "run_command", "run_script", "saveSiteData", "timeout", "io.", "os.", ":insert", ":erase", ":resize", ":delete",
                    ":assign", "df.new", "encode_file", "load", "createItem", "designat" + "e(", "gui."):
            assert not re.search(r"(?<!\w)" + re.escape(bad) if bad[0].isalpha() else re.escape(bad), code), (n, bad)
        # what stands left of a "=" is the probe's own table or local, never the game's
        for m in re.finditer(r"(?m)^\s*((?:df|dfhack|it|u|b|j|o|f|q|c|inv|des|occ|sp|z|a|block)(?:\.\w+|\[[^\]]*\])+[^=\n~<>]*)=(?!=)", code):
            left = m[1].strip()
            assert left.startswith(("b.n", "b.by_piece", "b.soldiers", "b.civilians", "b.given", "b.none", "b.replace", "c.n", "c.suspended")), (n, left)
        assert code.count("print(") == 1 and code.rstrip().endswith("print(json.encode(out, {pretty = false}))"), n


@test("probes: in an empty fort each answers, with no error")
def _():
    for n in FILES:
        d = World().run(n)
        assert not d["errors"], (n, d["errors"])
        assert (d["year"], d["tick"], d["paused"]) == (105, 4000, True), d


ENCRUST = r"""
H.unit{id = 1, hist_figure_id = 70, military = {squad_id = -1, squad_position = -1}, _labors = {ENCRUST_GEM = true}}
H.unit{id = 2, hist_figure_id = 71, military = {squad_id = 3, squad_position = 0}, _labors = {ENCRUST_GEM = true}}
H.unit{id = 9, hist_figure_id = -1, _citizen = false}
local gem, stone = H.mat('RUBY', true), H.mat('GRANITE')
local function im(m, maker) return S('itemimprovement_coveredst', {mat_type = 0, mat_index = m.index, maker = maker}) end
H.item('SMALLGEM', {id = 1, _mat = gem})
H.item('SMALLGEM', {id = 2, _mat = gem, flags = {forbid = true}})
H.item('RING', {id = 3, improvements = vec{im(gem, 70), im(gem, 70)}})
H.item('RING', {id = 4, improvements = vec{im(gem, 12), im(stone, 70)}})
H.item('RING', {id = 5, improvements = vec{im(gem, 70)}, flags = {trader = true}})
H.item('AMULET', {id = 6, flags = {in_job = true}})
H.item('SMALLGEM', {id = 7})
G.orders = {S('manager_order', {id = 5, job_type = df.job_type.EncrustWithGems, mat_type = 0, mat_index = gem.index, amount_left = 2, amount_total = 2,
    status = {active = true, validated = true}, specflag = {encrust_flags = {finished_goods = true}}}),
    S('manager_order', {id = 6, job_type = df.job_type.Dig})}
local j = H.job{id = 8, job_type = 'EncrustWithGems', order_id = 5, _off = true, job_items = {elements = vec{S('job_item', {item_type = df.item_type.SMALLGEM,
    mat_type = 0, mat_index = 0, quantity = 1, flags1 = {}, flags2 = {}, flags3 = {}})}}}
j.specflag = {encrust_flags = {finished_goods = true}}
H.building('building_workshopst', {id = 40, _kind = 'Workshop', type = df.workshop_type.Jewelers, x1 = 1, y1 = 1, z = 10, jobs = vec{j},
    profile = {permitted_workers = vec{}, min_level = 0, max_level = 15, links = {take_from_pile = vec{}, give_to_pile = vec{}}}})
G.reports = {'Urist cancels Encrust with ruby: Needs gem.', 'It rains.'}
"""


@test("probe-encrust: settings by the fort's own hands counted, a merchant's and a stranger's not; the order, the job, the bench")
def _():
    w = World(ENCRUST)
    d = w.run("probe-encrust.lua")
    # the one gem whose material can't be read (id 7) counts as unknown and breaks nothing
    assert not d["errors"] and d["cut"] == {"INORGANIC:RUBY": 1, "unknown": 1}, d
    assert d["set"]["n"] == 1 and d["set"]["settings"] == 2 and d["others"] == 1 and d["set"]["by_gem"] == {"INORGANIC:RUBY": 2}, d["set"]
    assert d["set"]["samples"][0]["name"] == "a caf?? ring" and d["goods"] == 2 and d["setters"] == 1
    assert d["orders"] == [{"id": 5, "left": 2, "total": 2, "category": "finished_goods", "material": "INORGANIC:RUBY", "cut": 1, "active": True, "validated": True}]
    assert d["jobs"][0]["asks"][0]["item"] == "SMALLGEM" and d["shops"][0]["max"] == 15 and len(d["words"]) == 1, d
    # a part that can't be read is told and costs only itself
    w.do("rawset(df.global.world, 'manager_orders', nil)")
    d = w.run("probe-encrust.lua")
    assert "manager_orders" in d["errors"]["orders"]["first"] and d["orders"] == [] and d["set"]["n"] == 1 and len(d["words"]) == 1, d


HEAPS = r"""
H.unit{id = 1, hist_figure_id = 70}
local granite, magnetite, jasper, flux = H.mat('GRANITE'), H.mat('MAGNETITE', false, true), H.mat('PICTURE JASPER', true), H.mat('CALCITE')
G.econ = {false, false, false, true}
local n = 0
local function put(kind, m, at, flags) n = n + 1 return H.item(kind, {id = n, _mat = m, _at = at, flags = flags}) end
local function shop(id, tname, kind, ty, x, piles)
    H.building(tname, {id = id, _kind = kind, type = ty, x1 = x, y1 = 1, x2 = x + 2, y2 = 3, z = 10,
        profile = {permitted_workers = vec{}, min_level = 0, max_level = 15, links = {take_from_pile = vec(piles or {}), give_to_pile = vec{}}}})
end
local pile = H.building('building_stockpilest', {id = 77, _kind = 'Stockpile', x1 = 20, y1 = 20, x2 = 21, y2 = 21, z = 10})
shop(50, 'building_workshopst', 'Workshop', df.workshop_type.Masons, 1)
shop(51, 'building_furnacest', 'Furnace', df.furnace_type.Smelter, 5, {pile})
put('BOULDER', granite, {30, 30, 10})
put('BOULDER', granite, {30, 31, 10}, {forbid = true})
H.tile(31, 31, 10, {water = 1, magma = true})
put('BOULDER', granite, {31, 31, 10})
H.tile(32, 31, 10, {water = 2})
put('BOULDER', granite, {32, 31, 10})
H.tile(33, 31, 10, {group = 9})
put('BOULDER', granite, {33, 31, 10})
put('BOULDER', flux, {30, 30, 10})
put('BOULDER', magnetite, {20, 20, 10})
put('BOULDER', magnetite, {30, 30, 10})
local r = put('ROUGH', jasper, {30, 30, 10})
local bin = put('BIN', granite, {30, 30, 10}, {in_job = true})
G.inside[r] = bin
put('ROUGH', jasper, {30, 30, 10})
put('BOULDER', nil, {30, 30, 10})
G.reports = {'Urist cancels Construct rock blocks: Needs non-economic hard stone.'}
"""


@test("probe-refused-heaps: each thing by what bars it; magma by its bit; the flux only when named")
def _():
    w = World(HEAPS)
    d = w.run("probe-refused-heaps.lua")
    why = {k: v["why"] for k, v in d["heaps"].items()}
    assert not d["errors"], d["errors"]
    assert why == {"GRANITE": {"free": 2, "flag:forbid": 1, "deep": 1, "nowhere": 1}, "MAGNETITE": {"free": 1, "linked": 1},
                   "PICTURE JASPER (rough)": {"holder:in_job": 1, "shop": 1}}, why
    assert d["shops"]["ore"][0]["piles"] == [77] and d["civilians"] == 1 and d["all_in_burrows"] is False and len(d["words"]) == 1
    assert list(w.run("probe-refused-heaps.lua", "calcite")["heaps"]) == ["CALCITE"]
    w.do("G.units[1].burrows = vec{30}; rawset(df.global.plotinfo, 'burrows', H.G.none or {list = vec{S('burrow', {id = 30})}})")
    d = w.run("probe-refused-heaps.lua")
    assert d["all_in_burrows"] is True and d["heaps"]["GRANITE"]["why"]["burrow"] == 2, d["heaps"]["GRANITE"]


ROT = r"""
H.tile(5, 5, 10, {group = 1})
local dump = H.job{id = 90, job_type = 'DumpItem', pos = {x = 40, y = 40, z = 10}}
H.unit{id = 1, hist_figure_id = 70, _labors = {HAUL_REFUSE = true}}
H.unit{id = 2, hist_figure_id = 71, _labors = {HAUL_REFUSE = true}, military = {squad_id = 4, squad_position = 0}, _at = {6, 5, 10}, burrows = vec{3}}
H.tile(6, 5, 10, {group = 0})
H.building('building_civzonest', {id = 11, _kind = 'Civzone', type = df.civzone_type.Dump, x1 = 40, y1 = 40, x2 = 41, y2 = 40, z = 10, spec_sub_flag = {active = true}})
H.building('building_civzonest', {id = 12, _kind = 'Civzone', type = df.civzone_type.Dump, x1 = 60, y1 = 40, x2 = 60, y2 = 40, z = 10, spec_sub_flag = {active = true}})
H.tile(41, 40, 10, {group = 0})
H.tile(60, 40, 10, {group = 0})
local a = H.item('CORPSEPIECE', {id = 100, _at = {8, 8, 10}, flags = {dump = true, on_ground = true}, corpse_flags = {rottable = true}})
H.item('CORPSEPIECE', {id = 101, _at = {60, 40, 10}, flags = {dump = true, on_ground = true}, corpse_flags = {}})
H.item('BOULDER', {id = 102, _at = {8, 8, 10}})
dump.items = vec{S('job_item_ref', {item = a})}
"""


@test("probe-rot-haul: who hauls, a dump nobody can reach (walk group 0 is no place), the untaken job, what is marked")
def _():
    d = World(ROT).run("probe-rot-haul.lua")
    assert not d["errors"], d["errors"]
    assert d["haulers"] == {"n": 2, "squad": 1, "burrowed": 1, "by_job": {"none": 1, "none (soldier)": 1}, "groups": {"1": 1, "0": 1}}, d["haulers"]
    assert [(x["id"], x["reach"], x["tiles"]) for x in d["dumps"]] == [(11, 1, {"1": 1, "0": 1}), (12, 0, {"0": 1})], d["dumps"]
    assert d["job_counts"] == {"n": 1, "untaken": 1, "suspended": 0} and d["jobs"][0]["item"] == 100 and d["ids"] == [100, 101], d
    assert d["marks"]["by"] == {"CORPSEPIECE | rots | floor | inside | reached | - | job": 1,
                                "CORPSEPIECE | dry | floor | inside | NOT reached | - | no job": 1}, d["marks"]
    assert d["orders"]["gather_refuse_outside"] == "0"


SHOPS = r"""
local links = {take_from_pile = vec{}, give_to_pile = vec{}}
local b = H.building('building_workshopst', {id = 50, _kind = 'Workshop', type = df.workshop_type.Craftsdwarfs, x1 = 1, y1 = 1, x2 = 3, y2 = 3, z = 10,
    profile = {permitted_workers = vec{}, min_level = 0, max_level = 15, links = links}})
H.tile(2, 2, 10, {group = 0})          -- the bench's own blocked tile, where the thing lies
H.tile(20, 20, 10, {pile = true, item = true})
H.tile(21, 20, 10, {pile = true})
H.building('building_stockpilest', {id = 77, _kind = 'Stockpile', x1 = 20, y1 = 20, x2 = 21, y2 = 20, z = 10, settings = {flags = {finished_goods = true}},
    stockpile_flag = {}})
for i = 1, 3 do local it = H.item('RING', {id = i, _at = {2, 2, 10}, age = i * 10}) G.holder[it] = b end
H.item('RING', {id = 9, _at = {30, 30, 10}, age = 99})
"""


@test("stores-shops: a thing on a bench's blocked tile still has its pile in reach; the free tiles, the oldest")
def _():
    w = World(SHOPS)
    d = w.run("stores-shops.lua")
    k = d["kinds"]["finished_goods"]
    assert not d["errors"] and (k["n"], k["oldest"], k["no_pile"], k["linked_only"]) == (3, 30, 0, 0) and k["shops"] == {"Craftsdwarfs": 3}, (d["errors"], k)
    assert k["piles"] == [{"id": 77, "free": 1, "group": 1, "only": False}] and d["kinds"]["armor"]["n"] == 0
    w.do("rawset(G.buildings[2].o.stockpile_flag, 'use_links_only', true)")
    assert w.run("stores-shops.lua")["kinds"]["finished_goods"]["no_pile"] == 3


TROUSERS = r"""
local function wears(...) local l = {} for i, k in ipairs({...}) do l[i] = S('unit_inventory_item', {mode = df.inv_item_role_type.Worn, item = H.item(k, {id = i})}) end return vec(l) end
H.unit{id = 1, hist_figure_id = 70, race = 5, inventory = wears('PANTS', 'SHOES', 'ARMOR')}
H.unit{id = 2, hist_figure_id = 71, race = 5, inventory = wears('SHOES'), military = {squad_id = 4, squad_position = 0}}
local function spec(...) return S('squad_uniform_spec', {assigned = vec{...}}) end
local uni = setmetatable({}, {__index = function(_, k) return k == df.uniform_category.pants and vec{spec()} or k == df.uniform_category.body and vec{spec(33)} or vec{} end})
G.squads = {[4] = S('squad', {id = 4, positions = vec{S('squad_position', {equipment = {uniform = uni, flags = {replace_clothing = true}}})}})}
H.building('building_civzonest', {id = 11, _kind = 'Civzone', type = df.civzone_type.AnimalTraining, x1 = 40, y1 = 40, z = 10})
G.training = {S('training_assignment', {animal_id = 2, flags = {train_war = true}}), S('training_assignment', {animal_id = 99, flags = {}})}
G.reactions = {S('reaction', {code = 'MAKE_CLAY_STATUE', reagents = vec{S('reaction_reagent_itemst', {has_material_reaction_product = 'FIRED_MAT'})},
    products = vec{S('reaction_product_itemst', {item_type = df.item_type.STATUE})}})}
"""


@test("stores-trousers: the bare by soldier and civilian, given or not; trainers, kilns")
def _():
    d = World(TROUSERS).run("stores-trousers.lua")
    assert not d["errors"], d["errors"]
    assert d["bare"] == {"n": 2, "civilians": 0, "soldiers": 2, "given_not_worn": 1, "none_given": 1, "replace": 2, "by_piece": {"PANTS": 1, "ARMOR": 1}}, d["bare"]
    assert [(r["piece"], r["entries"], r["given"]) for r in d["rows"]] == [("PANTS", 1, 0), ("ARMOR", 1, 1)], d["rows"]
    assert d["training"]["zones"] == 1 and [o["state"] for o in d["training"]["orders"]] == ["alive", "gone"]
    assert d["kilns"] == [{"code": "MAKE_CLAY_STATUE", "makes": "STATUE"}]


WAY = r"""
H.unit{id = 1, hist_figure_id = 70, _at = {5, 5, 20}}
H.unit{id = 2, hist_figure_id = 71, _at = {6, 5, 20}}
for z = 9, 21 do for x = 8, 16 do for y = 8, 12 do H.tile(x, y, z, {shape = 'WALL'}) end end end
for z = 10, 20 do H.tile(10, 10, z, {shape = 'STAIR_UPDOWN', group = 7}) end
H.tile(11, 10, 15, {shape = 'FLOOR', group = 3})
for x = 11, 13 do H.tile(x, 10, 10, {shape = 'FLOOR', group = 7}) end
local function p(x, z) return {x = x, y = 10, z = z} end
G.site = {['ai-overseer/cavern-way'] = {breach_marks = 4, lever = {x = 6, y = 6, z = 20}, plan = {top = p(10, 20), bottom_z = 10,
    tunnel = {p(11, 10), p(12, 10), p(13, 10), p(14, 10)}, door = p(14, 10), out = p(15, 10)}}}
H.building('building_hatchst', {id = 30, _kind = 'Hatch', x1 = 10, y1 = 10, z = 20, door_flags = {closed = true}})
H.building('building_bridgest', {id = 31, _kind = 'Bridge', x1 = 11, y1 = 10, z = 10, _stage = 0, gate_flags = {raised = true},
    jobs = vec{H.job{id = 91, job_type = 'ConstructBuilding', _off = true}}})
H.building('building_trapst', {id = 32, _kind = 'Trap', x1 = 6, y1 = 6, z = 20, linked_mechanisms = vec{}})
H.job{id = 92, job_type = 'Dig', pos = p(14, 10)}
"""


@test("cavern_way: A's cut off builders and B's job without its mark, from the save's own record")
def _():
    w = World(WAY)
    d = w.run("cavern_way.lua")
    v = {x["about"]: x["answer"] for x in d["verdicts"]}
    assert not d["errors"], d["errors"]
    assert v == {"does a posted dig job take the mark off its tile": "yes", "are the bridge's builders cut off": "yes",
                 "what is on the last tile": "job, no mark"}, d["verdicts"]
    assert d["rock_left"] == 1 and d["cells"] == 15 and d["joins"] == [{"x": 11, "y": 10, "z": 15, "shape": "FLOOR", "group": 3}], d
    assert d["buildings"]["hatch"]["closed"] is True and d["buildings"]["bridge"]["stage"] == 0 and d["buildings"]["bridge"]["jobs"][0]["type"] == "ConstructBuilding"
    assert d["tiles"]["last tile"]["job"]["type"] == "Dig" and d["buildings"]["lever"]["links"] == 0
    w.do("H.tile(14, 10, 10, {shape = 'WALL', dig = 'Default'})")
    v = {x["about"]: x["answer"] for x in w.run("cavern_way.lua")["verdicts"]}
    assert v["does a posted dig job take the mark off its tile"] == "no" and v["what is on the last tile"] == "job and mark"


@test("cavern_way: no way planned (C, F): the rock under the levels the citizens walk, and why it was refused")
def _():
    d = World(r"""
H.unit{id = 1, hist_figure_id = 70, _at = {5, 5, 20}}
G.site = {['ai-overseer/cavern-way'] = {refused = {why = 'no place'}}}
local walk = setmetatable({}, {__index = function() return setmetatable({}, {__index = function() return 1 end}) end})
G.blocks = {S('map_block', {map_pos = {x = 0, y = 0, z = 20}, walkable = walk})}
for z = 15, 19 do for x = 0, 15 do for y = 0, 15 do H.tile(x, y, z, {shape = 'WALL', aquifer = z == 15 or nil}) end end end
""").run("cavern_way.lua")
    assert not d["errors"] and d["planned"] is False and d["refused"] == "no place", d
    assert d["levels"] == [{"z": 20, "floor": 25, "ends": {"05 levels down: aquifer": 25}}], d["levels"]


if __name__ == "__main__":
    finish()
