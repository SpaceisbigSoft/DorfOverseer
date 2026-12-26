"""(0.113) No pile that wants barrels or bins is linked: with one take-from link they come from the links alone.

    python3 tests/test_113_barrels_links.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402
from defence_world import back  # noqa: E402
import test_112_fill_refuge as TF  # noqa: E402
import test_r41_pile_links as TL  # noqa: E402

LUA = ROOT / "lua"


def links_world():
    from lupa.lua53 import LuaRuntime
    from lua_modules_util import module_src
    lua = LuaRuntime(unpack_returned_tuples=True)
    got = lua.execute(TL.FAKE, module_src("ai-pile-links.lua"))
    lua.execute("""local env, W = ...
        ENV, WW = env, W
        env.df.workshop_type = env.df.workshop_type or {}
        env.df.global.world.buildings.other.WORKSHOP_ANY = {}
        function food(id, x, barrels, furniture)
            local b = W.pile{id = id, x1 = x, y1 = 1, x2 = x + 2, y2 = 3, settings = {flags = {food = not furniture, furniture = furniture == true}}}
            b.storage.max_barrels = barrels
            return b
        end
        function shop(id, kind)
            table.insert(env.df.workshop_type, kind)
            local b = W.shop{id = id, x1 = id, y1 = 9}
            b.type = #env.df.workshop_type
            table.insert(env.df.global.world.buildings.other.WORKSHOP_ANY, b)
            return b
        end
        function tie(from, l, to) l.take_from_pile:insert(0, from); if to then from.links.give_to_pile:insert(0, to) end end""", *(got if isinstance(got, tuple) else (got,)))
    return lua


@test("unlink_pile: every link into the pile off, both sides; the others' own links stay")
def _():
    lua = links_world()
    assert lua.execute("""local a, b, c, d = food(1, 1, 9), food(2, 10, 9), food(3, 20, 9), food(4, 30, 9)
        tie(a, c.links, c); tie(b, c.links, c); tie(a, d.links, d)
        local n = ENV.unlink_pile(c)
        assert(n == 2 and #c.links.take_from_pile == 0 and #b.links.give_to_pile == 0, n)
        assert(#a.links.give_to_pile == 1 and a.links.give_to_pile[0] == d and #d.links.take_from_pile == 1)
        return ENV.unlink_pile(c)""") == 0


@test("bound(): a linked food pile, still or kitchen is told; not one a furniture pile feeds too, nor one that wants no barrels, nor a mason")
def _():
    lua = links_world()
    r = back(lua.execute("""local a, chests = food(1, 1, 9), food(2, 5, 0, true)
        local bad, fed, bare = food(3, 10, 9), food(4, 20, 9), food(5, 30, 0)
        tie(a, bad.links, bad); tie(a, fed.links, fed); tie(chests, fed.links, fed); tie(a, bare.links, bare)
        local still, free, mason = shop(60, 'Still'), shop(70, 'Kitchen'), shop(80, 'Masons')
        tie(a, still.profile.links); tie(a, mason.profile.links)
        return ENV.bound()"""))
    assert r["n"] == 2 and [(x["kind"], x["id"]) for x in r["list"]] == [("food pile", 3), ("Still", 60)], r


@test("the brain says it once a cycle and links nothing; none: silence")
def _():
    import planner_piles as PP
    notes: list = []
    PP._bound_note({"bound": {"n": 1, "list": [{"kind": "Still", "x": 60, "y": 9, "z": 100}]}}, notes)
    assert "Still at x60 y9" in notes[0] and "barrels" in notes[0]
    PP._bound_note({"bound": {"n": 0, "list": []}}, notes)
    PP._bound_note({}, notes)
    assert len(notes) == 1


@test("a cell's one tile: its load is ordered without a reserve and no empty barrel is let in, as class cells")
def _():
    f = TF.Fort(folk=400)                                  # (250 drink for 400: the refuge would get none)
    t = f.lua.table_from
    rows = t([t({"n": "drink", "kind": "DRINK", "b": f.d, "want": 1, "keep": 0, "bare": True})])
    f.d.storage.max_barrels = 0
    r = back(f.W.A.fill(f.w, rows, False, "cells"))
    assert r["made"] == 1 and f.d.storage.max_barrels == 0 and f.W["class"] == "cells", r
    f.W.haul(1)
    assert f.stock()[0] == 25 and back(f.W.A.fill(f.w, rows, False, "cells"))["made"] == 0


@test("the refuge's step takes an older version's links off, and orders")
def _():
    from defence_world import World
    w = World()
    w.build("refuge", n=14)
    w.W.stock.DRINK = 0
    w.lua.eval("""function(W) W.off = 0
        W.WK.GAME.unlink = function() W.off = W.off + 1 return W.off == 1 and 4 or 0 end
        W.WK.GAME.fill = function() return {made = 0, heading = 2, taken = 0, why = 'drink 0 of 56: 2 load(s) on their way, 0 in hand'} end end""")(w.W)
    r = w.step("refuge", n=14)
    assert r["ok"] and r["unlinked"] == 4 and "links" not in r, r
    r = w.step("refuge", n=14)
    assert r.get("waiting") and "unlinked" not in r, r


@test("nobody else writes a take-from link: only ai-pile-links, for the workshops of one material, switched off as shipped")
def _():
    makes = re.compile(r"(?:vec_put|vec_add|insert_sorted|[^_\w]put)\([^\n]*take_from_pile|take_from_pile:insert")
    who = {p.name for p in LUA.glob("*.lua") if makes.search(p.read_text(encoding="utf-8"))}
    assert who == {"ai-pile-links.lua"}, who
    from planner import PLANNER_CONFIG
    src = (LUA / "ai-pile-links.lua").read_text(encoding="utf-8")
    linkable = re.search(r"LINKABLE = \{(.*?)\}", src, re.S).group(1)
    assert PLANNER_CONFIG["feeder_links_on"] is False and "Still" not in linkable and "Kitchen" not in linkable


if __name__ == "__main__":
    finish()
