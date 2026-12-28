"""(0.118q, 3.11 and 10.1) What armies leave on the field of an old fort, and where water flows.

    python tests/test_118q_oldage_field.py

Fort B, autumn 257 to autumn 259 (runs 231208 and 134249): between two censuses a season apart 1,350 forbidden things went from
"other_dead" to "unknown" (2,949 to 1,599; 1,312 to 2,636; 4,371 in all both times): the dead had rotted, their gear lay there
"maybe the player's" and nobody touched it again. Clothes nobody can wear lay loose, 95 to 2,418. Flowing blocks 25 to 303, no word where.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import test_disposal_actions as A  # noqa: E402
import test_disposal_brain as B  # noqa: E402

FIELD = (90, 90, 150)


def world():
    lua, env, w = A.world()
    p = ROOT / "lua" / "ai-field-clothes.lua"
    env.dfhack["items"]["isSquadEquipment"] = lua.eval("function(it) return it.squad == true end")
    env.dfhack["items"]["getHolderBuilding"] = lua.eval("function(it) return it.building end")
    env.dfhack["buildings"]["findAtTile"] = lua.eval("function(p) return p.x == 80 and {getType = function() return 9 end} or nil end")
    env.df.building_type["TradeDepot"], env["xyz2pos"] = 9, lua.eval("function(x, y, z) return {x = x, y = y, z = z} end")
    if p.exists():
        mod = lua.execute("local src, env = ... local e = setmetatable({}, {__index = env}) assert(load(src, 'field', 't', e))() return e",
                          p.read_text(encoding="utf-8"), env)
        env.reqscript = lua.eval("function(old, dis, mod) return function(n) if n == 'ai-field-clothes' then return mod end "
                                 "if n == 'ai-disposal' then return dis end return old(n) end end")(env.reqscript, env, mod)
    return lua, env, w


def gear(lua, w, kind="SHOES", pos=FIELD, race=2, forbid=True, **kw):
    flags = {"forbid": forbid, "on_ground": True, **kw.pop("flags", {})}
    if kind != "WEAPON":
        kw.setdefault("subtype", lua.table_from({"armorlevel": 0}))      # (0.118u) clothing, by DF's own word
    return A.mk(lua, w, kind=kind, pos=pos, maker_race=race, flags=flags, **kw)


@test("the dead enemy has rotted: what he wore is still the dead's, let go and stored; the player's own forbidden things are not")
def _():
    lua, env, w = world()
    sword, shoe = gear(lua, w, "WEAPON", metal=True), gear(lua, w, race=1, flags={"foreign": True})
    mine = gear(lua, w, "WEAPON", race=1, metal=True)
    w.piles[1] = lua.table_from({"x1": 60, "y1": 60, "x2": 62, "y2": 62, "z": 150})
    piled = gear(lua, w, "WEAPON", pos=(61, 61, 150), metal=True)
    r = env.unforbid_items(lua.table_from({"max": 50}), False)
    assert r.n == 2 and not sword.flags.forbid and not shoe.flags.forbid, (r.n, dict(r.skipped))
    assert mine.flags.forbid and piled.flags.forbid, "made here, or stored: the player's"


@test("clothes of another race's size: some kept, the rest removed; metal, fine, a squad's, ours, stored and the unknown stay")
def _():
    lua, env, w = world()
    for i in range(40):
        gear(lua, w, forbid=i % 2 == 0)
    w.piles[1] = lua.table_from({"x1": 60, "y1": 60, "x2": 62, "y2": 62, "z": 150})
    stay = [gear(lua, w, metal=True), gear(lua, w, quality=3), gear(lua, w, squad=True), gear(lua, w, race=1, forbid=False),
            gear(lua, w, pos=(61, 61, 150)), gear(lua, w, flags={"artifact": True}),
            gear(lua, w, race=None)]
    dry = env.empty_dump(lua.table_from({"field": True, "max": 100}), True)
    assert dry.n == 10 and len(list(w.removed.values())) == 0, dry.n
    r = env.empty_dump(lua.table_from({"field": True, "max": 4}), False)
    assert r.ok and r.removed == 4 and r.more is True
    r = env.empty_dump(lua.table_from({"field": True, "max": 100}), False)
    assert r.removed == 6 and not any(x.flags.removed for x in stay), r.removed
    r = env.empty_dump(lua.table_from({"field": True, "max": 100}), False)
    assert r.ok is False and r.rejected, "thirty of a kind stay for good"


@test("a siege is on, or a danger beside them: nothing is removed")
def _():
    lua, env, w = world()
    for _i in range(40):
        gear(lua, w)
    foe = w.unit(lua.table_from({"danger": True, "invader": True, "pos": lua.table_from({"x": 91, "y": 91, "z": 150})}))
    assert env.empty_dump(lua.table_from({"field": True, "max": 100}), False).ok is False
    assert foe and len(list(w.removed.values())) == 0
    for _i in range(3):
        w.unit(lua.table_from({"danger": True, "invader": True, "pos": lua.table_from({"x": 10, "y": 10, "z": 150})}))
    r = env.empty_dump(lua.table_from({"field": True, "max": 100}), False)
    assert r.siege and r.rejected


def rules(n, level="destroy", **cfg):
    s, m = B.state(level)
    m.census["items"]["field_clothes"] = n
    props = []
    B._disposal_rules(s, dict(B.PLANNER_CONFIG, **cfg), props, [], m, B.player_rules(s))
    return {p.rule: p.action for p in props}, s, m


@test("brain: from 200 on they go, before the rest is let go for the haulers; not under it, not on a milder level, not switched off")
def _():
    got, s, m = rules(1400)
    assert got["disposal_field"] == {"type": "empty_dump", "field": True, "max": 300} and "disposal_unforbid" not in got, got
    for other in (rules(199)[0], rules(1400, "dump")[0], rules(1400, disposal_field_on=False)[0], rules(None)[0]):
        assert "disposal_field" not in other and "disposal_unforbid" in other, other
    m.last_fired["disposal_field"] = B.abs_tick(s)
    got = B.run(s, m)[0]
    assert "disposal_field" not in got and "disposal_unforbid" not in got, "a batch done: counted again first (0.118w: the rest not let go meanwhile)"


@test("the census counts them; the flowing blocks are told by level, and how many lie in the fort")
def _():
    import test_r40_cleanup as C
    src = (ROOT / "lua" / "ai-census.lua").read_text(encoding="utf-8")
    assert "field_clothes = field, field_forbidden = field_forbidden" in src
    lua, env, w = C.world()
    C.fort(lua, w)
    for x, y, z in ((64, 64, 100), (0, 0, 120), (16, 0, 120), (32, 0, 120)):
        w.block(C.T(lua, {"x": x, "y": y, "z": z, "flags": {"update_liquid": True}}))
    fl = C.py(C.full_pass(env)["fluids"])
    assert fl["blocks"] == 4 and fl["fort"] == 1, fl
    assert [(r["z"], r["n"]) for r in fl["at"]] == [(120, 3), (100, 1)], fl


if __name__ == "__main__":
    finish()
