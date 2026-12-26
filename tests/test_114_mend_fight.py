"""(0.114 mend) Those caught before the second line's bridge, a creature that can't be read, a gate race whose look fails.

    python3 tests/test_114_mend_fight.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from defence_world import back  # noqa: E402
from harness import finish, need_lua, test  # noqa: E402

need_lua()


def part(name, until):
    g = {"__file__": str(ROOT / "tests" / name), "__name__": "rig"}
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    exec(compile(src[:src.index(until)], name, "exec"), g)
    return g


S = part("test_114_siegeway_lua.py", "\n@test(")
R = part("test_111_gatekeep_race.py", "\n@test(")
opened, look, up, parted, POCKET = S["opened"], S["look"], S["up"], S["parted"], S["POCKET"]


def caught(change, *more):
    w = opened()
    w.W.dangers = w.lua.table_from([w.lua.table_from({"x": x, "y": y, "z": 100}) for x, y in ((22, 50), *more)])
    look(w)
    assert w.W.gate == "open" and w.W.SW.between(*POCKET)
    change(w)
    look(w)
    return w


@test("the gate shut behind some of them: the bridge stays up, whatever rule would lower it, and they are in no breach, till they are gone")
def _():
    for change in (lambda w: setattr(w.W, "rams", 1), lambda w: w.switch(siegeway=False), lambda w: w.switch(line=False),
                   lambda w: setattr(w.W, "halted", True)):
        w = caught(change)
        for _ in range(8):
            assert w.W.gate == "shut" and up(w) is True and parted(w)
            assert w.W.SW.between(*POCKET) is True and not back(w.W.SW.held_ids())
            look(w)
        w.W.foe()
        look(w, 3)
        assert up(w) is False and w.W.SW.between(*POCKET) is False


@test("caught, then the game saved and loaded: known at the first look")
def _():
    w = caught(lambda w: setattr(w.W, "rams", 1))
    w.W.WK.unload()
    assert w.W.SW.between(*POCKET) is False
    look(w)
    assert w.W.SW.between(*POCKET) is True and up(w) is True


@test("one of ours caught with them: the line's own rule decides, as before")
def _():
    w = caught(lambda w: w.W.move(1, 22, 55, 100))
    calls = []
    old = w.W.WK.line_wants
    w.W.WK.line_wants = lambda f: (calls.append(f.pocket), old(f))[1]
    look(w)
    assert calls == [1]


@test("another rule opens the gate with them before the bridge: the gate is the watcher's again, the bridge waits")
def _():
    w = caught(lambda w: setattr(w.W, "booked", False))
    assert w.W.gate == "open" and up(w) is True and not back(w.W.SW.held_ids())
    w.W.gate, w.W.booked = "shut", True                  # the watcher shuts it
    w.W.changed()
    look(w, 5)
    assert up(w) is True and w.W.gate == "shut" and w.row("line")["way"]["open"] is False


FOES = r"""
local src = ...
local n = 0
local env = setmetatable({reqscript = function(m)
    if m == 'ai-gates' then return {visible_dangers = function() return {{pos = {x = 1, y = 1, z = 1}, invader = true}}, n end, inside_fort = function() return false end} end
    return {GAME = {units = function() return {} end}}
end}, {__index = _G})
assert(load(src, 'way', 't', env))()
return function(unread)
    n = unread
    return env.not_open({on = true, booked = true, up = true, works = true, apart = true, own = 0, foes = env.GAME.foes()})
end
"""


@test("a creature in sight that can't be read: the way is not open to them")
def _():
    ask = R["LUA"].execute(FOES, (ROOT / "lua" / "ai-siege-way.lua").read_text(encoding="utf-8"))
    assert ask(0) is None and "read" in (ask(1) or "")


@test("a gate race whose look fails shuts the gate the watcher wanted shut, at once and for good; one only just opened is the watcher's")
def _():
    for wanted in (True, False):
        E, G, F, Race = R["rig"](own=13, foe=23, closed=False, comes=False, foe_pace=1000)
        e = E.GATES.entrances[1]
        if wanted:
            assert Race.hold(E, e, R["seen"](E))
        else:
            Race.opened(E, e)
        assert not R["shut"](G)
        F.read_dangers = R["LUA"].eval("function() error('unread') end")
        G.advance(12)
        assert R["shut"](G) is wanted, wanted
        assert "unread" in Race.DONE.error and len(Race.RACES) == 0


if __name__ == "__main__":
    finish()
