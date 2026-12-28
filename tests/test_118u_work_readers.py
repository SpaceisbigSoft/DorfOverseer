"""(0.118u work) What two readers found in the evening's joined lanes: armour is no clothing, bolts on an empty squad's list are
nobody's supply, a toy on a hauler's back is not played with.

    python tests/test_118u_work_readers.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402


def borrowed(name):
    """An older test file's made-up fort, without its tests."""
    import types
    src = (ROOT / "tests" / f"{name}.py").read_text(encoding="utf-8")
    src = src.replace("from harness import finish, test", "test = lambda words: (lambda f: f)")
    m = types.ModuleType(name)
    m.__file__ = str(ROOT / "tests" / f"{name}.py")
    exec(compile(src, name, "exec"), m.__dict__)
    return m


Q = borrowed("test_118q_oldage_field")
SB = borrowed("test_118t_squads_bolts")


@test("field clothes: leather and bone armour of another race stays, and one whose kind can't be read; neither counts as one of the thirty kept")
def _():
    lua, env, w = Q.world()
    armour = [Q.gear(lua, w, kind="ARMOR", forbid=False, subtype=lua.table_from({"armorlevel": 1})) for _i in range(35)]
    unread = Q.gear(lua, w, kind="ARMOR", forbid=False, subtype=lua.table_from({"id": "x"}))
    shirts = [Q.gear(lua, w, kind="ARMOR", forbid=False) for _i in range(32)]
    r = env.empty_dump(lua.table_from({"field": True, "max": 100}), False)
    assert not any(x.flags.removed for x in armour + [unread])
    assert r.removed == 2 and sum(1 for x in shirts if x.flags.removed) == 2, r.removed


@test("field clothes: what may not go anyway (at the depot) is not one of the thirty that stay for the fort")
def _():
    lua, env, w = Q.world()
    for _i in range(30):
        Q.gear(lua, w, forbid=False, pos=(80, 80, 150))
    loose = [Q.gear(lua, w, forbid=False) for _i in range(31)]
    r = env.empty_dump(lua.table_from({"field": True, "max": 100}), False)
    assert r.removed == 1 and sum(1 for x in loose if x.flags.removed) == 1, r.removed


@test("a hundred bolts on an empty crossbow squad's list hide no other squad's want")
def _():
    s, g = SB.fort(30, 161, 161, 161)
    plain = SB.BS.orders(s, g, SB.Memory())
    assert plain, "the squad is short"
    s, g = SB.fort(30, 261, 161, 161)
    q = next(q for q in s["military"]["squads"] if q.get("ammo"))
    s["military"]["squads"].append(dict(q, id=99, members=0, ammo=dict(q["ammo"], units=100)))
    assert SB.BS.orders(s, g, SB.Memory()) == plain


@test("toys in a hand: a child's, not the hauler's who brings a new one to the store")
def _():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    n = lua.execute("""local src = ...
      local function toy(who) return {flags = {in_inventory = true}, who = who} end
      local env = setmetatable({}, {__index = _G})
      env.df = {global = {world = {items = {other = {STATUE = {}, TOOL = {}, ARMOR = {}, HELM = {}, PANTS = {}, GLOVES = {}, SHOES = {},
        TOY = {toy({child = true}), toy({}), toy(nil)}}}}}}
      env.dfhack = {items = {getHolderUnit = function(i) return i.who end}, units = {isChild = function(u) return u.child == true end}}
      env.reqscript = function() return {} end
      assert(load(src, 'c', 't', env))()
      return env.used({}).toys_used""", (ROOT / "lua/ai-feat-crafts.lua").read_text(encoding="utf-8"))
    assert n == 1, n


if __name__ == "__main__":
    finish()
