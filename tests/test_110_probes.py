"""(0.110) The probes on copies: tools/probes/*.lua over a strict made-up fort (tests/probe_world.py), and
tools/probe_copies.py over a made-up PC (tests/night_fakes.py).

    python tests/test_110_probes.py
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, need_lua, skip, test  # noqa: E402

need_lua()
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
import probe_copies as P  # noqa: E402
import probe_pc  # noqa: E402
import test_df_names as names  # noqa: E402
from probe_world import PROBES, World  # noqa: E402

FILES = sorted(p.name for p in PROBES.glob("*.lua"))


# --- the probes ------------------------------------------------------------------------------

@test("probes: nothing but DFHack, no write of any kind in them, one JSON line")
def _():
    assert len(FILES) == 7, FILES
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
            assert left.startswith(("b.n", "b.by_piece", "b.soldiers", "b.civilians", "b.given", "b.none", "b.replace", "c.n", "c.suspended", "out.squads", "row.")), (n, left)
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
local pile = H.building('building_stockpilest', {id = 77, _kind = 'Stockpile', x1 = 20, y1 = 20, x2 = 21, y2 = 21, z = 10,
    links = {give_to_workshop = vec{}}})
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
    assert [{x: p[x] for x in ("id", "free", "group", "only")} for p in k["piles"]] == [{"id": 77, "free": 1, "group": 1, "only": False}] and d["kinds"]["armor"]["n"] == 0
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


# --- the short answers -------------------------------------------------------------------------

@test("summary: a short answer for each probe out of its real JSON, also with nothing in it; the claim named when it is settled")
def _():
    for build, n, want in ((ENCRUST, "probe-encrust", "Setting gems works"), (HEAPS, "probe-refused-heaps", "MAGNETITE: 2, linked 1, free 1"),
                           (ROT, "probe-rot-haul", "1 jobs, 1 without a hauler"), (SHOPS, "stores-shops", "finished_goods: 3 in workshops (oldest 30)"),
                           (TROUSERS, "stores-trousers", "2 on soldiers, 0 on civilians"), (WAY, "cavern_way", "0.110 is right about A")):
        got = " ".join(P.headline(n, World(build).run(n + ".lua")))
        assert all(w in got for w in want.split(", ")), (n, got)
        assert "No short answer" not in " ".join(P.headline(n, World().run(n + ".lua"))), n
    first = World(ROT).run("probe-rot-haul.lua")
    assert "1 of the 2 first seen still wait, 1 are new" in " ".join(P.head_rot({**first, "ids": [101, 7]}, first))


# --- the run -------------------------------------------------------------------------------------

@test("the lines sent to the game: one line, no double quotes, real names; the clock set before the pause goes, popups taken off")
def _():
    from lupa.lua53 import LuaRuntime
    for code in (P.NOW, P.GO, P.PAUSE):
        assert "\n" not in code and '"' not in code
        for m in names.NAME.finditer(names.code_only(code)):
            parts = m[2].lstrip(".").split(".")
            why = names.check_df(parts) if m[1] == "df" else names.check_dfhack(parts, set())
            assert why is None, (m[0], why)
        for chain in re.findall(r"\bg((?:\.\w+)+)", code):
            assert names.check_df(["global", *chain.lstrip(".").split(".")]) is None, chain
    lua = LuaRuntime(unpack_returned_tuples=True)
    G = lua.execute("""
        local gone = 0
        local pops = setmetatable({erase = function(t, i) assert(i == t.n - 1) t.n = t.n - 1 end, n = 2}, {__len = function(t) return t.n end,
            __index = function(t, i) return {delete = function() gone = gone + 1 end} end})
        df = {global = {cur_year = 3, cur_year_tick = 9, pause_state = true, plotinfo = {site_id = 7}, world = {cur_savegame = {save_dir = 'x'}, status = {popups = pops}}}}
        T = {}
        dfhack = {timeout = function(n, w, f) assert(w == 'ticks' and df.global.pause_state) if T.fail then return nil end T.n, T.f = n, f return 5 end}
        function require() return {encode = function(t, o) assert(o.pretty == false) return t end} end
        function print(t) T.said = t end
        return {T = T, gone = function() return gone end, df = df, run = function(c, ...) assert(load(c))(...) return T.said end}""")
    now = G.run(P.NOW)
    assert (now.year, now.tick, now.paused, now.site, now.save) == (3, 9, True, 7, "x")
    assert G.run(P.GO, "600").ok is True and G.df["global"].pause_state is False and G.T.n == 600 and G.gone() == 2
    G.T.f()
    assert G.df["global"].pause_state is True
    G.run(P.GO, "0")
    assert G.df["global"].pause_state is False and G.T.n == 600
    G.run(P.PAUSE)
    G.T.fail = True
    assert G.run(P.GO, "600").ok is False and G.df["global"].pause_state is True      # no clock: it stays paused


def pc_test(name):
    """Made-up games are processes read from /proc."""
    def wrap(fn):
        def go():
            if not sys.platform.startswith("linux"):
                skip("needs /proc")
            fn()
        go.__module__ = fn.__module__
        return test(name)(go)
    return wrap


def play(pc, letters=("A",), **k):
    """(exit code, folder, what was printed)"""
    said = io.StringIO()
    with contextlib.redirect_stdout(said):
        code, out = P.run(list(letters), pc.docs, pc.work, pc.look, code=pc.code, env=pc.env, **k)
    return code, out, said.getvalue()


def result(out, letter="A"):
    return json.loads((out / f"{letter}-result.json").read_text())


@pc_test("the whole run on A and B: all asked while paused, half a day, the second look; saves, last-fort.json and folders as before")
def _():
    with probe_pc.Forts("AB") as pc:
        before, forts = pc.saves(), {x: sorted(p.name for p in f.fort.rglob("*")) for x, f in pc.pcs.items()}
        code, out, said = play(pc, "AB")
        assert code == 0, said
        assert pc.saves() == before and pc.mine() == [], pc.mine()
        for x, f in pc.pcs.items():
            r = result(out, x)
            assert r["outcome"] == "done" and r["untouched"] and r["stood_still"] and r["ticks_played"] == 600 and not r["trouble"], r
            assert Path(r["source"]).name == "autosave 3" and r["info"]["copy_deleted"] and r["info"]["game_closed"], r["info"]
            asked = [ln.split() for ln in (f.game / "asked.txt").read_text().splitlines()]
            assert [a[0] for a in asked] == [*P.ROUND_1, *P.ROUND_2] and all(a[1:] == ["True", "True"] for a in asked), asked
            assert sorted(set(p.name for p in f.fort.rglob("*")) - set(forts[x])) in ([], ["keeper.lock"])
            assert not (f.game / "ai-night-aside").exists() and not (f.game / "old-saves").exists()
        text = (out / "summary.md").read_text()
        assert "## Fort A: done" in text and "## Fort B: done" in text and "(second look)" in text and "are as they were" in text
        assert not (out / "work").exists() and (out / "A-probe-rot-haul-2.json").is_file(), list(out.iterdir())
        assert said.index("Fort A: done") < said.index("--- Fort B ---")


@pc_test("should the game write over an autosave, make a new one or last-fort.json all the same: put back to the byte and the second")
def _():
    with probe_pc.Forts("A") as pc:
        before, f = pc.saves(), pc.pcs["A"]
        (f.game / "autosaves").touch()
        (f.game / "last-fort").write_text(str(f.fort / "logs" / "last-fort.json"))
        code, out, said = play(pc)
        r = result(out)
        assert pc.saves() == before, sorted(set(pc.saves()) ^ set(before))
        assert r["info"]["put_back"] == ["autosave 1"] and r["info"]["last_fort_put_back"] and r["untouched"] and code == 0, (r, said)
        assert len(r["info"]["moved_to_old_saves"]) == 2 and "put back: autosave 1" in (out / "summary.md").read_text()
        assert {p.name for p in (f.game / "old-saves").glob("*/*")} == {"autosave 1", "autosave 4"}


@pc_test("the source itself written over by the game: put back, and told")
def _():
    with probe_pc.Forts("A") as pc:
        f = pc.pcs["A"]
        os.utime(f.game / "save" / "autosave 1" / "world.sav", (time.time() + 50,) * 2)
        before = pc.saves()
        (f.game / "autosaves").touch()
        _code, out, _said = play(pc)
        r = result(out)
        assert Path(r["source"]).name == "autosave 1" and pc.saves() == before and r["untouched"] and r["info"]["copy_deleted"], r


@pc_test("the game dies in the half day: what was answered stands, the copy goes, the next fort is asked")
def _():
    with probe_pc.Forts("AB") as pc:
        before = pc.saves()
        (pc.pcs["A"].game / "dies").touch()
        code, out, said = play(pc, "AB")
        a = result(out)
        assert code == 1 and a["outcome"] == "part" and len(a["probes"]) == 7 and "half day" in a["trouble"][0] and a["untouched"], a
        assert result(out, "B")["outcome"] == "done" and pc.saves() == before and pc.mine() == [], said


@pc_test("news that pauses the game, a probe without an answer, a clock that never pauses it: the rest goes on")
def _():
    with probe_pc.Forts("AB") as pc:
        before, a, b = pc.saves(), pc.pcs["A"], pc.pcs["B"]
        (a.game / "news").touch()
        (a.game / "mute stores-shops").touch()
        (b.game / "timerless").touch()
        code, out, said = play(pc, "AB")
        r = result(out)
        bad = [p for p in r["probes"] if not p["ok"]]
        assert code == 1 and r["ticks_played"] == 600 and [p["probe"] for p in bad] == ["stores-shops"] and "nil value" in bad[0]["why"], (r, said)
        r = result(out, "B")
        assert r["ticks_played"] >= 600 and r["outcome"] == "done" and pc.saves() == before, r


@pc_test("another fort in the save: nothing is asked of it, all put away")
def _():
    with probe_pc.Forts("A") as pc:
        before = pc.saves()
        (pc.pcs["A"].game / "site").write_text("9")
        code, out, _said = play(pc, "A")
        assert code == 1 and "another fort" in result(out)["why"] and not (pc.pcs["A"].game / "asked.txt").exists()
        assert pc.saves() == before and pc.mine() == []
        assert "No answer" not in (out / "summary.md").read_text()


@pc_test("stopped by hand: the game is closed, the copy gone, the second fort not begun")
def _():
    with probe_pc.Forts("AB") as pc:
        before = pc.saves()
        (pc.pcs["A"].game / "news").touch()
        jobs = []

        def asked():
            for p in pc.work.glob("probes-*/A.log"):
                if "Asking the probes" in p.read_text():
                    (p.parent / "stop").write_text("stop")
                    jobs.append(p)
        import threading
        t = threading.Thread(target=lambda: [asked() or time.sleep(0.05) for _ in range(400) if not jobs])
        t.start()
        code, out, said = play(pc, "AB")
        t.join()
        assert code == 1 and jobs and result(out)["why"] == "stopped by hand" and not (out / "B-result.json").exists(), said
        assert pc.saves() == before and pc.mine() == []


@pc_test("--check and every refusal change nothing at all: programs, OBS, memory, disk, a keeper, a broken night, no save, a strange last-fort")
def _():
    with probe_pc.Forts("AB") as pc:
        def tree():
            return {str(p): (p.read_bytes(), p.stat().st_mtime_ns) if p.is_file() else None
                    for r in (pc.docs, pc.work, *(f.dir for f in pc.pcs.values())) for p in r.rglob("*")}
        a, look = pc.pcs["A"], pc.look
        before = tree()
        code, _o, said = play(pc, "AB", check=True)
        assert code == 0 and "Nothing is in the way" in said and "autosave 3" in said and tree() == before, said
        cases = (("rows", "a game runs", [(44, "Dwarf Fortress.exe", "D:\\DF-B\\Dwarf Fortress.exe")]),
                 ("rows", "keeper.py runs", [(44, "python.exe", "python C:\\x\\brain\\keeper.py --revive")]),
                 ("rows", "scenario_bench.py runs", [(44, "python.exe", "python scenario_bench.py run")]),
                 ("rows", "another run of the probes", [(44, "python.exe", "python -u C:\\w\\tools\\probe_copies.py _one x.json")]),
                 ("rows", "can't be told", None))
        for _k, want, rows in cases:
            look.programs = rows
            code, _o, said = play(pc)
            assert code == 2 and want in said and tree() == before, (want, said)
        look.programs = []
        for field, value, want in (("obs", True, "OBS is open"), ("obs", None, "whether OBS"), ("gb", 6.0, "of memory free"), ("gb", None, "memory can't be told"),
                                   ("disk", 3.0, "GB free on")):
            was = getattr(look, field)
            setattr(look, field, value)
            code, _o, said = play(pc)
            assert code == 2 and want in said and tree() == before, (want, said)
            if field == "obs":
                assert play(pc, check=True, even_if_recording=True)[0] == 0
            setattr(look, field, was)
        from util import folder_lock
        lock = folder_lock(a.fort / "logs")
        assert "is at work in" in play(pc)[2]
        lock.close()
        (a.game / "ai-night-aside" / "run1").mkdir(parents=True)
        (a.game / "ai-night-aside" / "run1" / "aside.json").write_text("{}")
        assert "a night broke off" in play(pc)[2]
        shutil.rmtree(a.game / "ai-night-aside")
        last = a.fort / "logs" / "last-fort.json"
        text = last.read_text()
        last.write_text(text.replace(str(a.game), "/elsewhere"))
        assert "doesn't say which save" in play(pc)[2]
        last.write_text(text)
        assert play(pc, check=True)[0] == 0


@pc_test("the newest whole save: a torn one is passed over and told; the fort's own folder counts when it is newer")
def _():
    with probe_pc.Forts("A") as pc:
        root = pc.pcs["A"].game / "save"
        (root / "autosave 3" / "world.sav").write_bytes(b"x" * 100 + b"\0" * 90000)
        os.utime(root / "autosave 3" / "world.sav", (time.time() + 9,) * 2)
        p = P.plan_fort("A", pc.docs)
        assert Path(p["source"]).name == "autosave 2" and "autosave 3" in p["damaged"][0], p
        os.utime(root / "region4" / "world.sav", (time.time() + 5,) * 2)
        assert Path(P.plan_fort("A", pc.docs)["source"]).name == "region4"


@pc_test("--dry-run plays all of it and says how it went")
def _():
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "probe_copies.py"), "--dry-run", "--forts", "B"], capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "9 of 9 questions answered" in r.stdout and "saves are as they were; 0 processes left" in r.stdout, r.stdout + r.stderr


@test("the wrong use; the launcher: ASCII, says how long, how to stop, where the answers are, and passes its words on")
def _():
    with contextlib.redirect_stdout(io.StringIO()):
        assert P.main(["--forts", "X"]) == 3
    bat = (ROOT / "tools" / "launch" / "Run the probes.bat").read_bytes().decode("ascii")
    for want in ("probe_copies.py", "%*", "minutes", "Ctrl+C", "summary.md", "without saving", "pause"):
        assert want in bat, want
    assert "&&" not in bat and "(\n" not in bat.replace("\r", "")       # (no blocks: they break over plain line ends)


if __name__ == "__main__":
    finish()
