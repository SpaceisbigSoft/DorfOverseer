"""(0.114, second round) The one way left open in a siege (lua/ai-siege-way.lua): a gate that will not shut or open, dangers not
read, two ways saved as open, a danger of any kind inside, a tunnel round the bridge, the count of openings in one siege.

    python3 tests/test_114_round2_fightA.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from defence_world import back  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

need_lua()
S = {"__file__": str(ROOT / "tests/test_114_siegeway_lua.py"), "__name__": "rig"}
src = (ROOT / "tests/test_114_siegeway_lua.py").read_text(encoding="utf-8")
exec(compile(src[:src.index("\n@test(")], "rig", "exec"), S)
world, shut, look, up, parted, opened, POCKET = (S[k] for k in ("world", "shut", "look", "up", "parted", "opened", "POCKET"))


def foes(w, body):
    """What is seen, changed: body works on `o`, the drawn fort's own answer."""
    w.lua.execute("local W = ... ; W.foes0 = W.foes0 or W.SW.GAME.foes; W.SW.GAME.foes = function() local o = W.foes0(); " + body + " return o end", w.W)


def stand(w, *at):
    w.W.dangers = w.lua.table_from([w.lua.table_from({"x": x, "y": y, "z": 100}) for x, y in at])


def second(w, name, way):
    """Another line in the save, its way in the given state."""
    w.W.WK.unload()
    w.lua.execute("""local W, name, way = ...
        for _, v in pairs(W.site) do if type(v) == 'table' and v.works then
            v.works[name] = {kind = 'line', spot = '70,70,100', at = {x = 70, y = 70, z = 100}, linked_seen = true, way = {[way] = true, n = 1},
                             site = {bridge = {x = 72, y = 70, z = 100}, walls = {}, traps = {}, pocket = {'71,70,100'}, d = 2}}
        end end""", w.W, name, way)


@test("1: the army gone, another danger still outside, the gate jammed: not said to be shut, the bridge up, tried till it shuts")
def _():
    w = opened()
    w.W.jam = True
    foes(w, "o.army, o.other = 0, 1")
    look(w, 10)
    assert w.W.gate == "open" and up(w) is True and back(w.W.SW.held_ids()) == {77: True}
    assert not any("shut again" in t for t in back(w.W.said))
    w.W.jam = False
    look(w)
    assert w.W.gate == "shut" and "shut again" in back(w.W.said)[-1]


@test("1: jammed open with nothing at all about: the bridge comes down, the gate is tried on, nobody is kept in")
def _():
    w = opened()
    w.W.jam = True
    w.W.foe()
    look(w, 6)
    assert w.W.gate == "open" and up(w) is False and w.W.SW.between(*POCKET) is False
    w.W.jam = False
    look(w)
    assert w.W.gate == "shut" and not back(w.W.SW.held_ids())


@test("2: with some caught, the dangers not read or read in part: the bridge stays up and they are in no breach; for a day at most")
def _():
    for bad in ("error('unread')", "o.front, o.army, o.unread = 0, 0, 1"):
        for line in (True, False):
            w = opened()
            stand(w, (22, 50))
            w.W.rams = 1
            look(w)
            assert w.W.gate == "shut"
            w.switch(line=line)
            foes(w, bad)
            look(w, 40)
            assert up(w) is True and w.W.SW.between(*POCKET) is True, (bad, line)
            look(w, 20)
            assert w.W.SW.between(*POCKET) is False, "a day, then the line's own rules"
            assert up(w) is line


@test("2: the reading fails while the way is open, some before the bridge: the gate shut, they are taken to be there still")
def _():
    w = opened()
    stand(w, (22, 50))
    foes(w, "error('unread')")
    w.switch(line=False)
    look(w, 3)
    assert w.W.gate == "shut" and up(w) is True and w.W.SW.between(*POCKET) is True
    foes(w, "")
    w.W.foe()
    look(w, 3)
    assert up(w) is False and w.W.SW.between(*POCKET) is False


@test("3: after a load another line's way is open, or has some caught: this one opens none, whichever is looked at first")
def _():
    for name in ("line:0", "line:~"):
        for way in ("open", "caught"):
            w = world()
            shut(w)
            second(w, name, way)
            look(w, 20)
            assert w.W.gate == "shut" and w.W.sets is None, (name, way)
            assert w.W.SW.between(71, 70, 100) is True


@test("3: two saved as open: one keeps it, the other shuts")
def _():
    w = opened()
    second(w, "line:0", "open")
    look(w, 2)
    assert w.W.gate == "shut" and parted(w)
    w = opened()
    second(w, "line:~", "open")
    look(w, 2)
    assert w.W.gate == "open" and back(w.W.SW.held_ids()) == {77: True}


FOES = r"""
local src, inside, unread = ...
local row = {pos = {x = 1, y = 1, z = 1}, invader = false, great = false, smash = false}
local env = setmetatable({reqscript = function(m)
    if m == 'ai-gates' then return {visible_dangers = function() return {row}, unread end, inside_fort = function() return inside end} end
    return {GAME = {units = function() return {} end}}
end}, {__index = _G})
assert(load(src, 'way', 't', env))()
local f = env.GAME.foes()
return f.inside, f.unread, f.other
"""


@test("7: any danger inside counts, an ordinary one too; with no map of the inside it is not read")
def _():
    from lupa.lua53 import LuaRuntime
    ask = lambda inside: LuaRuntime(unpack_returned_tuples=True).execute(FOES, (ROOT / "lua/ai-siege-way.lua").read_text(encoding="utf-8"), inside, 0)
    assert ask(True) == (1, 0, 1) and ask(False) == (0, 0, 1) and ask(None) == (0, 1, 1)


@test("8: a tunnel from the far end of the ground before the bridge into the fort, or a tile there not read: the way is not opened")
def _():
    def look_(change):
        w = world()
        shut(w)
        change(w)
        look(w, 6)
        return w
    # the pocket's tiles by the bridge stay in their own area; the far one is home's
    fake = """local W = ...; local g = W.WK.GAME.group
        W.WK.GAME.group = function(p) if p.x == 22 and p.y == 56 then return %s end return g(p) end"""
    for v in ("W.WK.GAME.home()", "nil"):
        w = look_(lambda w: w.lua.execute(fake % v, w.W))
        assert w.W.gate == "shut" and w.W.sets is None, v
    assert look_(lambda w: w.lua.execute(fake % "0", w.W)).W.gate == "open", "a tile nobody walks on is none"


@test("8: one of ours in a room that joins the ground before the bridge: not opened")
def _():
    w = world()
    shut(w)
    w.W.set(23, 23, 56, 56, 100, "FLOOR")
    w.W.move(1, 23, 56, 100)
    w.W.changed()
    look(w, 6)
    assert w.W.gate == "shut" and w.W.sets is None


@test("11: a gate that does not open: not said to be open, tried a few times, then shut and at rest")
def _():
    w = world()
    shut(w)
    w.W.jam = True
    look(w, 5)
    way = w.row("line")["way"]
    assert way["open"] is False and not any("left open" in t for t in back(w.W.said))
    look(w, 15)
    assert not back(w.W.SW.held_ids()) and up(w) is True and "does not open" in w.row("line")["way"]["why"]
    w.W.jam = False
    look(w, 10)
    assert w.W.gate == "shut", "rests"
    w = world()
    shut(w)
    w.W.jam = True
    look(w, 4)
    w.W.jam = False
    look(w)
    assert w.W.gate == "open" and w.row("line")["way"]["open"] is True and "left open" in back(w.W.said)[-1]


@test("12: the same army in sight the while: six openings and no more; once it was away three days: another siege")
def _():
    w = opened()
    n = 1
    for _ in range(60):
        if w.W.gate == "open":
            w.W.rams = 1
            look(w)
            w.W.rams = 0
        was = w.W.gate
        w.W.tick += 300
        look(w)
        n += was == "shut" and w.W.gate == "open"
    assert n == 6
    look(w, 60)
    w.W.foe()
    look(w, 160)
    w.W.army(8, 5)
    look(w, 5)
    assert w.W.gate == "open"


if __name__ == "__main__":
    finish()
