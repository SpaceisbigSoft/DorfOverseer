"""(0.111 5.4) Places that work, or a rest: the bolt thrower's next opening, the small archers' room, the short kill zone.

25 Dec (fort B's copy): "the game would not place the engine at x114 y144 z170" four times over for the same tile;
"no archers' room: an open space"; "the 1-wide stretch 2 tiles in is only 2 long (3 wanted)" at the gate ten enemies used.

    python3 tests/test_111_gatekeep_places.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from defence_world import World, back  # noqa: E402
from harness import finish, test  # noqa: E402
import test_110_defence_works as DW  # noqa: E402


def openings(w, *ys):
    """Openings in the hall's west wall, a post behind each."""
    for y in ys:
        w.W.set(30, 30, y, y, 100, "FORTIFICATION")
    w.lua.eval("""function(W, posts) local S = W.G
        W.posts = posts end""")(w.W, w.lua.table_from([w.lua.table_from({"x": 31, "y": y, "z": 100}) for y in ys]))
    w.lua.execute("local W = ...; W.siege.survey = function() return {}, {posts = W.posts} end", w.W)


def refuse_at(w, dry, *spots):
    """The game takes no engine on these tiles: seen in the dry run, or only when it is placed."""
    w.lua.execute("""local W, dry, no = ...
        local old = W.WK.GAME.build
        W.asked = {}
        W.WK.GAME.build = function(p, d)
            for _, s in ipairs(no) do if p.n ~= 'x' and p.text == 'it' and s == p.x .. ',' .. p.y and (dry or not d) then
                table.insert(W.asked, s) return false, 'dry run: build_unsuitable 1' end end
            return old(p, d)
        end""", w.W, dry, w.lua.table_from(list(spots)))


@test("bolt thrower: a tile the game's dry run refuses is passed over for the next opening's; none left: refused with the reason, and it rests")
def _():
    w = World()
    openings(w, 46, 48)
    refuse_at(w, True, "31,46")
    w.build("bolts")
    b = next(b for b in w.W.bld.values() if b.n == "engine")
    assert (b.x, b.y) == (31, 48)
    w = World()
    openings(w, 46)
    refuse_at(w, True, "31,46")
    r = w.step("bolts")
    assert r.get("refused") and "build_unsuitable 1" in r["error"] and "x31 y46" in r["error"], r
    n = len(w.W.asked)
    assert w.step("bolts").get("refused") and len(w.W.asked) == n, "not asked of the game again before its season"


@test("bolt thrower: a tile refused only as it is placed (or chosen by an older version) is dropped at once and never tried again")
def _():
    w = World()
    openings(w, 46, 48)
    refuse_at(w, False, "31,46")
    r = w.step("bolts")
    assert r.get("waiting") and "another place" in r["error"], r
    w.build("bolts")
    b = next(b for b in w.W.bld.values() if b.n == "engine")
    assert (b.x, b.y) == (31, 48) and len(w.W.asked) == 1


@test("bolt thrower: never on a ramp or a stair behind the opening")
def _():
    for shape in ("RAMP", "STAIR_UPDOWN"):
        w = World()
        openings(w, 46)
        w.W.set(31, 31, 46, 46, 100, shape)
        assert w.step("bolts").get("refused"), shape


def narrow(w):
    """Rock enough for 3 tiles behind the slope's face, no more: a shaft field from x 24 on, but the way in's own rock."""
    for y in list(range(24, 48)) + list(range(53, 80)):
        w.W.set(25, 30, y, y, 100, "FLOOR")
    w.W.scan()
    w.W.changed()


@test("archers' room: where no slope has room for a ballista, a small one: a bolt thrower, two posts, a pile, a door, no way round")
def _():
    w = World()
    narrow(w)
    w.build("room")
    r = w.row("room")
    assert r["small"] is True and r["state"] == "ready", r
    eng = next(b for b in w.W.bld.values() if b.n == "engine")
    pile = next(b for b in w.W.bld.values() if b.n == "bolts")
    posts = back(w.W.WK.posts(w.lua.table_from({"x": 20, "y": 50, "z": 100})))
    assert len(posts) == 2 and all(abs(p["x"] - eng.x) + abs(p["y"] - eng.y) == 1 for p in posts), posts
    assert pile.w * pile.h == 3
    DW.shut(w)
    p = posts[0]
    assert w.group(p["x"], p["y"], 100) != w.group(10, 50, 100)
    assert not World().step("room").get("refused")
    w2 = World()
    w2.build("room")
    assert w2.row("room").get("small") is None, "room enough: the ballista's"


@test("archers' room: refused with what stopped those that came nearest to fitting, and how many")
def _():
    w = World()
    for y in range(24, 80):
        if not 47 <= y <= 53:
            w.W.set(22, 30, y, y, 100, "FLOOR")
    w.W.scan()
    r = w.step("room")
    assert r.get("refused") and "places with" in r["error"], r


@test("kill zone: a stretch of 2 tiles will do where there is none of 3; one of 1 will not")
def _():
    w = World()
    t = w.lua.table_from

    def plan(n):
        w.lua.execute("""local W = ...; W.kz_plan = function(n)
            local KZ = W.KZ
            local L = {}
            local function T(x, y, z)      -- an opening at x 0, two tiles wide, 1 wide from x 2 for n tiles, then a hall
                if z ~= 0 or x < 0 or x > 12 then return {shape = 'WALL'} end
                local wide = (x < 2 or x >= 2 + n) and 1 or 0
                if y < 0 or y > wide then return {shape = 'WALL'} end
                return {shape = 'FLOOR', walk = true}
            end
            local M = {T = T, key = W.G.key, unkey = W.G.unkey, floor = {FLOOR = true}, starts = {{x = 12, y = 0, z = 0}},
                moves = function(x, y, z, _, visit) for _, d in ipairs({{1, 0}, {-1, 0}, {0, 1}, {0, -1}}) do
                    local u = T(x + d[1], y + d[2], z); if u.walk then visit(x + d[1], y + d[2], z) end end end}
            local e = {x = 0, y = 0, z = 0, inside_list = {W.G.key(0, 0, 0), W.G.key(0, 1, 0)}}
            local p, why = KZ.plan_corridor(e, M, false)
            return p and #p.tiles or why
        end""", w.W)
        return w.W.kz_plan(n)
    # (the hall's first tile is one every enemy walks over too)
    assert plan(4) == 5 and plan(1) == 2, (plan(4), plan(1))
    assert "no 1-wide" in str(plan(0)) or "(2 wanted)" in str(plan(0)), plan(0)


if __name__ == "__main__":
    finish()
