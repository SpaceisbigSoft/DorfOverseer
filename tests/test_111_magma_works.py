"""(0.111 magma) 8.3-8.5: how much magma there is, magma-safe stone by name, glass for what is short, obsidian.

    python tests/test_111_magma_works.py
"""
from __future__ import annotations

import copy
import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools"), str(ROOT / "tests")]
from harness import finish, test  # noqa: E402

import planner_glass as G  # noqa: E402
import planner_magma_forge as F  # noqa: E402
import planner_water as PW  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402

REAL = json.loads((ROOT / "tests/fixtures/f111/magma-b-y257-water.json").read_text())   # fort B, 25 Dec 2026


def cfg(**kw):
    return {**PLANNER_CONFIG, **kw}


def fort_b(**water):
    s = {"date": {"year": 257, "tick": 0}, "dwarves": {"total": 99, "adults": 95},
         "settings": {"traits": {}, "open_caverns": "always", "cavern_wells": "always"},
         "waterworks": {"works": {}, "refused": {}}, "others_on_map": {}, "map": {"dwarves": {"z_bottom": 161}, "layers": []},
         "stocks": {"drink": 900, "prepared_meals": 900}, "farms": {"tiles": 400}, "projects": {"open": []}, "_errors": {},
         "military": {"gear": {}, "squads": []}, **copy.deepcopy(REAL)}
    s["water"].update(water)
    return s


def water(s, **kw):
    props, notes = [], []
    PW._waterworks_rule(s, None, cfg(**kw), props, notes)
    return [p.action for p in props if p.rule == "waterworks_magma"], notes


import planner_water as _pit  # noqa: E402  (0.111) the one-pit magma workshop is off as shipped: on here
_pit.PLANNER_CONFIG["magma_pit_on"] = True


@test("fort B as it was: every magma body a stair reaches is one tile in a cavern: no pit, no cavern opened for it")
def _():
    near = [b for b in REAL["water"]["waters"] if b["kind"] == "magma" and b["nearest"]["z"] > 100]
    assert near and all(b["volume"] == 7 and b["magma"] == "cavern" for b in near)
    PW_ready = PW.magma_choice.__globals__
    assert PW_ready["player_rules"](fort_b())["open_caverns"] == "always", "the switch lets it open caverns"
    old, _ = water(fort_b(), magma_volume_on=False)
    assert old and old[0]["open_caverns"] is True, old                      # (what the game was asked on 25 Dec)
    new, notes = water(fort_b())
    assert not new, new
    said = [n for n in notes if "too little" in n]
    assert len(said) == 1 and "150 levels" in said[0], notes


@test("a pipe with magma enough is still taken, a spot beside it passed over; no volume read: as before")
def _():
    pipe = {"kind": "magma", "magma": "pipe", "d": 40, "volume": 9000, "reach": 40, "nearest": {"x": 1, "y": 1, "z": 140},
            "top": {"x": 1, "y": 1, "z": 140}}
    s = fort_b()
    s["water"]["waters"].append(pipe)
    assert PW.magma_choice(s, cfg()) == ("pipe", False) and F.choice(s, cfg()) == "pipe" and F.only_spots(s, cfg()) == ""
    pipe["volume"] = 40
    assert F.choice(s, cfg()) == "" and F.choice(s, cfg(magma_volume_on=False)) == "pipe"
    del pipe["volume"]
    assert F.choice(s, cfg()) == "pipe"
    s = fort_b(magma={"tiles": 1, "z1": 140, "z2": 140, "top_nearest": {"x": 1, "y": 1, "z": 140}})
    s["water"]["waters"].append(dict(pipe, magma="pool", volume=7))
    assert PW.magma_choice(s, cfg())[0] == "" and PW.magma_choice(s, cfg(magma_volume_on=False))[0] == "near"


def parts(row, **kw):
    props, notes = [], []
    PW._parts_orders("magma", row, {"orders": []}, "digging", "the magma hall", props, notes, cfg(**kw))
    return [p.action for p in props], notes


@test("the gate and its mechanisms are ordered of a stone magma does not melt, by name; none lying free: said, no order")
def _():
    row = {"style": "hall", "magma_parts": {"floodgates": 0, "mechanisms": 1},
           "magma_stones": [{"token": "INORGANIC:BAUXITE", "n": 1}, {"token": "INORGANIC:DOLOMITE", "n": 4}]}
    acts, _ = parts(row)
    assert [(a["recipe"], a["amount"], a["material"]) for a in acts] == [
        ("stone_floodgate", 1, "INORGANIC:DOLOMITE"), ("mechanisms", 2, "INORGANIC:DOLOMITE")], acts
    acts, notes = parts({**row, "magma_stones": []})
    assert not acts and "no stone that stands magma" in notes[0]
    old = [{"type": "work_order", "recipe": "stone_floodgate", "amount": 1}, {"type": "work_order", "recipe": "mechanisms", "amount": 2}]
    assert parts({k: v for k, v in row.items() if k != "magma_stones"})[0] == old and parts(row, magma_safe_stone_on=False)[0] == old


# --- the bridge -------------------------------------------------------------------------------------

try:
    import lupa.lua53  # noqa: F401
    LUA = True
except ImportError:
    LUA = False

if LUA:
    sys.argv = sys.argv[:1]
    import test_109_magma_forge as M  # noqa: E402  (its map pieces; its own tests run with it)

    @test("the bridge: a volcano of a few tiles is no source; one that would run dry is refused with the numbers")
    def _():
        def ask(volume, on=True):
            d, env = M.works(M.volcano(), ({**M.BODY, "volume": volume},))
            env.MAGMA_VOLUME_ON = on
            return M.plain(env.step("magma", M.lay(d, {"dry_run": True, "forge": {"shops": M.ALL}})))
        assert ask(700000)["ok"]
        r = ask(7)
        assert not r["ok"] and "too little to fill a basin" in r["error"], r
        r = ask(300)
        assert not r["ok"] and "it would run dry" in r["error"], r
        assert ask(7, on=False)["ok"]

    @test("the bridge, the one-pit workshop: single tiles are no candidates, the near box's own neither")
    def _():
        spot = {"kind": "magma", "magma": "cavern", "volume": 7, "d": 72, "nearest": {"x": 75, "y": 187, "z": 100},
                "top": {"x": 75, "y": 187, "z": 100}, "reach": 20}
        d, env = M.works(M.volcano(), (spot,), {"x": 75, "y": 187, "z": 100})
        r = M.plain(env.step("magma", M.lay(d, {"dry_run": True, "open_caverns": True})))
        assert not r["ok"] and "no magma found" in r["error"], r

    @test("the bridge lists the magma-safe stone free for a mason: not limestone, not ore, not forbidden, not carried")
    def _():
        d, env = M.works(M.volcano())
        env.MAT = d.lua.execute(r"""
            local heat = {[0] = 13000, [1] = 11500, [2] = 13500, [3] = 14000}
            local names = {[0] = 'DOLOMITE', [1] = 'SILTSTONE', [2] = 'BAUXITE', [3] = 'HEMATITE'}
            local function mat(i)
              return {material = {flags = {IS_STONE = true}, heat = {mat_fixed_temp = 60001, melting_point = heat[i],
                boiling_point = 60001, ignite_point = 60001, heatdam_point = 60001}}, getToken = function() return 'INORGANIC:' .. names[i] end}
            end
            return {decode = function(a, i) if type(a) == 'table' then return mat(a.mat_index) end return mat(i) end}""")
        items = d.lua.execute(r"""
            local out = {}
            for _, r in ipairs({{0}, {0}, {1}, {1}, {1}, {2}, {2, 'forbid'}, {2, 'in_job'}, {2, 'held'}, {3}}) do
              table.insert(out, {mat_type = 0, mat_index = r[1], held = r[2] == 'held', flags = {forbid = r[2] == 'forbid', in_job = r[2] == 'in_job'}})
            end
            return out""")
        d.lua.execute(r"""
            local env, items = ...
            env.dfhack = setmetatable({matinfo = env.MAT}, {__index = env.dfhack})
            env.df = setmetatable({global = {plotinfo = {economic_stone = {[0] = 0, 0, 0, 1, 0}}, world = {items = {other = {BOULDER = items}}}}},
                                  {__index = env.df})
            local old = env.reqscript
            env.reqscript = function(n) if n == 'ai-builder' then return {item_held = function(i) return i.held end} end return old(n) end
            """, env, items)
        got = M.plain(env.magma_safe_stones())
        assert got == [{"token": "INORGANIC:DOLOMITE", "n": 2}, {"token": "INORGANIC:BAUXITE", "n": 1}], got


    import test_109_mist as MI  # noqa: E402
    import test_x_e3 as P  # noqa: E402

    @test("the hall: every segment of the channel can be reached from what was dug before it, however short the segments")
    def _():
        site = M.volcano()
        d, env = M.works(site)
        env.dig_segment = lambda: 3
        r = M.plain(env.step("magma", M.lay(d, {"dry_run": True, "forge": {"shops": M.ALL, "forms": ["facing"]}})))
        assert r["ok"] and r["plan"]["form"] == "facing", r
        p = r["plan"]
        done = set(site.walk(site.citizens))
        for a, b in p["stages"]:
            todo = [(c["x"], c["y"], c["z"], c["text"]) for c in p["dig"][a - 1:b]]
            while todo:
                ready = [c for c in todo if any((c[0] + dx, c[1] + dy, c[2]) in done for dx, dy in M.S.SIDE8)]
                assert ready, (a, b, todo)
                for c in ready:
                    todo.remove(c)
                    done.add(c[:3])
                    if c[3] == "h":
                        done.add((c[0], c[1], c[2] - 1))

    def power_built(env, W):
        """As test_x_e3's build_power, up to the link."""
        P.step(env, "power")
        p = P.works(W).power.plan
        P.step(env, "power")
        W.dig_all(p.dig)
        P.step(env, "power")
        W.dig_all(p.dig2)
        for _ in range(60):
            r = P.step(env, "power")
            if r.stage == "linking":
                return p
            W.build_all()
            if P.works(W).power.dig3:
                W.dig_all(p.dig3)
        raise AssertionError(dict(r))

    @test("power: the hatch is locked only when the gear under it is linked and the shaft empty (the mechanic goes down)")
    def _():
        env, W = P.stack_world()
        W.locked, free = None, []                         # (the stack's own hatch is locked already)
        env.unlock_hatch = free.append
        linked = env.is_linked
        env.is_linked = lambda *a: False
        env.link_pending = lambda *a: True
        p = power_built(env, W)
        r = P.step(env, "power")
        assert r.waiting and W.locked is None and free, (dict(r), W.locked, free)
        env.is_linked = linked
        home, down = W.citizens, [c for c in P.tolist(p.pocket) if c.z > p.shaft.z1][0]
        W.citizens = P.L(P.T(x=down.x, y=down.y, z=down.z))
        r = P.step(env, "power")
        assert r.waiting and "still in the power shaft" in r.error and W.locked is None, dict(r)
        W.citizens = home
        assert P.step(env, "power").stage == "running" and W.locked is not None

    @test("power: a pull still on its way is called off when the power is shut; given up, the pumps are worked by hand again")
    def _():
        env, W = P.stack_world()
        P.build_power(env, W)
        gone, hand = [], {}
        env.cancel_pulls = gone.append
        env.gear_engaged = lambda *_a: False             # (the lever asked for, nobody there yet)
        env.set_pump_manual = lambda i, on: hand.__setitem__(i, on)
        P.step(env, "power")
        assert hand and not any(hand.values())
        P.step(env, "power", shut=True, why="dwarves in deep water")
        assert gone and not any(hand.values())
        P.step(env, "power", retire=True, why="no wind")
        assert all(hand.values())

    @test("mist: gate B waits while someone is in the feed or the drain; one on the hall's floor holds up nothing")
    def _():
        def at_gate_b(where):
            lua, env, W, p = MI.built()
            c = where(p)
            for _ in range(40):
                r = MI.step(lua, env)
                W.settle()
                W.dwarves()
                W.water(60, p.src)
                W.tick += MI.DAY // 2
                if MI.saved(W).run == "A" and env.building(p.gate2.x, p.gate2.y, p.gate2.z, "Floodgate").closed is False:
                    W.citizens[1].x, W.citizens[1].y, W.citizens[1].z = c.x, c.y, c.z
                if "gate B waits" in str(r.error) or r.opening == "B":
                    return r
            raise AssertionError(r.error)
        assert "drain" in str(at_gate_b(lambda p: p.edge).error)
        assert at_gate_b(lambda p: p.landing[1]).opening == "B"


# --- glass and obsidian -------------------------------------------------------------------------------

def sand(**sup):
    return {"date": {"year": 12, "tick": 0}, "dwarves": {"total": 60, "adults": 60, "citizens": 60, "idle_adults": 0}, "orders": [],
            "settings": {"traits": {}}, "projects": {"open": []}, "stocks": {"wood": 300, "leather": 40, "drink": 900, "prepared_meals": 900},
            "trade": {"goods": 900}, "buildings": {"workshops": {"Leatherworks": 1, "Craftsdwarfs": 2}, "furnaces": {"GlassFurnace": 1, "WoodFurnace": 1}},
            "military": {"gear": {"flask_places": 0}}, "stone_use": {"usable": 500, "economic": {}}, "stone_types": [], "farms": {"tiles": 300},
            "supplies": {"sand_layers": ["yellow sand"], "sand_zones": 1, "sand_bags": 0, "empty_bags": 5, "fuel": 9, "green_glass": 9,
                         "windows_free": 9, **sup}}


def glass(s, **kw):
    from planner_industry_stone import _glass_rule
    props, notes = [], []
    _glass_rule(s, cfg(**kw), props, notes)
    return [p.action for p in props], notes


@test("glass: a busy fort on sand makes it for a mood, a soldier, a window; before, idle hands alone began it")
def _():
    assert glass(sand())[0] == []                                          # nothing short: nothing
    s = sand(green_glass=0)
    assert glass(s)[0] == [{"type": "work_order", "recipe": "collect_sand", "amount": 3}]
    assert glass(s, glass_uses_on=False)[0] == []
    s = sand()
    s["military"]["gear"], s["stocks"]["leather"] = {"flask_places": 20, "flasks_assigned": 5}, 0
    assert glass(s)[0][0]["recipe"] == "collect_sand"
    s = sand(windows_free=1, sand_bags=4)
    assert glass(s)[0] == []                                               # no halls with windows here
    s["settings"]["traits"]["grandeur"] = 60
    assert glass(s)[0] == [{"type": "work_order", "recipe": "glass_window", "amount": 2}]
    s["orders"] = [{"id": 1, "recipe": "glass_window", "amount_left": 2, "by_ai": True}]
    assert glass(s)[0] == []
    s = sand(windows_free=0, sand_bags=3, green_glass=0)
    s["settings"]["traits"]["grandeur"] = 60
    assert glass(s)[0] == [], "the sand a mood's glass needs is not spent on windows"


@test("glass: a magma glass furnace waits for no charcoal; no sand on the map: nothing")
def _():
    s = sand(green_glass=0, fuel=0)
    assert glass(s)[0][0]["recipe"] == "make_charcoal"
    s["buildings"]["furnaces"] = {"MagmaGlassFurnace": 1}
    assert glass(s)[0][0]["recipe"] == "collect_sand"
    assert glass(sand(green_glass=0, sand_layers=[], sand_zones=0))[0] == []


@test("glass vials for soldiers without leather: a magma glass furnace makes them with no charcoal in the fort")
def _():
    from planner_army import _flask_rule
    s = sand(sand_bags=3, fuel=0)
    s["military"]["gear"], s["stocks"]["leather"] = {"flask_places": 20, "flasks_assigned": 5}, 0

    def ask():
        props = []
        _flask_rule(s, None, cfg(), props, [])
        return [p.action for p in props]
    assert ask() == []
    s["buildings"]["furnaces"] = {"MagmaGlassFurnace": 1}
    assert ask() == [{"type": "work_order", "recipe": "glass_vial", "amount": 3}]


@test("obsidian: allowed to the crafters once a pile lies there, then crafts of it by name while goods are few")
def _():
    s = sand()
    s["stone_use"]["economic"] = {"OBSIDIAN": {"n": 11}}
    assert glass(s)[0] == []
    s["stone_use"]["economic"]["OBSIDIAN"]["n"] = 40
    assert glass(s)[0] == [{"type": "allow_stone", "stone": "OBSIDIAN"}] and glass(s, obsidian_on=False)[0] == []
    s["stone_use"]["economic"], s["stone_types"] = {}, [{"token": "INORGANIC:OBSIDIAN", "count": 40}]
    assert glass(s)[0] == []                                               # goods enough
    s["trade"]["goods"] = 0
    assert glass(s)[0] == [{"type": "work_order", "recipe": "stone_crafts", "amount": 5, "material": "INORGANIC:OBSIDIAN"}]


@test("mist: a hall given as a table of its own (a charter's look) chooses the forms, and breaks nothing")
def _():
    import design
    import planner_mist
    was, design.current = design.current, lambda _c: {"hall": {"shape": "round"}}
    try:
        assert planner_mist.wish({"fort": {"name": "a"}}, None, {})["forms"] == ["basin", "fall"]
    finally:
        design.current = was


@test("the effects: power over need, magma shops, a gate left open, mist: read from the report; nothing there: no verdict")
def _():
    E = importlib.import_module("effects.magma_works")
    assert all(m["read"]({}) is None for m in E.MEASURES)
    r = {"waterworks": {"works": {"power": {"stage": "running", "engaged": True, "power": 100, "power_need": 63},
                                  "magma:MagmaForge": {"kind": "magma", "stage": "done", "gate": "open"},
                                  "mist": {"benefit": {"on": {"in_mist": 12}}}}},
         "buildings": {"workshops": {"MagmaForge": 2}, "furnaces": {"MagmaSmelter": 1, "Kiln": 1}}}
    assert [m["read"](r) for m in E.MEASURES] == [37, 3, 12, 1]
    assert [e["check"]({}, {}, {}, {}) for e in E.EFFECTS] == [None] * len(E.EFFECTS)


if __name__ == "__main__":
    finish()
