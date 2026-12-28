"""(0.119) beast_choke of 28 Dec, twice: 7 and 8 shooters in the gallery for 14 days, the beast never in the tunnel, no bolt shot, "fail".

It was set down 9 tiles from the way's door and wandered (182 rows of its goals: MarauderMill and SeekStation, no opponent), some 7,000
ticks later more than 50 tiles off. No tile of a cavern sees into the gallery, the door open or not. So the scene now sets it before the
openings once shooters stand there, and one that never stood there is no fail of the gallery's.

    python tests/test_119_nchoke_lead.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
import scenario_defs as SD  # noqa: E402
import test_110_caverns_choke as C  # noqa: E402

SIM = r"""
local src, choke, P = ...
local env = setmetatable({}, {__index = _G})
env.reqscript = function(n) if n == 'ai-choke' then return choke end error('no ' .. n) end
assert(load(src, 'ai-scenario-prey', 't', env))()
local L = env.LG
P.u = {pos = {x = 40, y = 30, z = 5}}
P.group, P.inside, P.moves = 21, 1, 0
L.halted = function() return P.halted == true end
L.beast = function(id) if id == 9 and not P.dead then return P.u end end
L.group = function() return P.group end
L.inside = function() return P.inside end
L.move = function(u, p) P.moves = P.moves + 1; u.pos = {x = p.x, y = p.y, z = p.z}; return true end
L.later = function(f) P.timer = f end
P.env = env
return P
"""


def manned(men=2):
    f = C.Way()
    f.build()
    f.beast()
    assert f.do("open")["ok"]
    f.men = men
    f.env.GAME.gunners = lambda at: f.men
    f.P = f.lua.execute(SIM, (ROOT / "lua" / "ai-scenario-prey.lua").read_text(encoding="utf-8"), f.env, f.lua.table_from({}))
    f.P.env.lead(9)
    return f


def beats(f, n):
    for _i in range(n):
        t, f.P.timer = f.P.timer, None
        if t is None:
            return
        t()


@test("lua: set before the middle opening once shooters stood there three looks in a row, not before; not again while it is in the tunnel")
def _():
    f = manned(0)
    beats(f, 10)
    assert f.P.moves == 0
    f.men = 3
    beats(f, 2)
    assert f.P.moves == 0
    beats(f, 1)
    p = f.P.u.pos
    assert f.P.moves == 1 and (p.x, p.y, p.z) == (13, 10, 5) and f.t[13, 11, 5]["shape"] == "FORTIFICATION", (p.x, p.y, p.z)
    beats(f, 60)
    assert f.P.moves == 1 and f.P.env.LED.error is None


@test("lua: walked out, it is set there again a day or two later, four times in all; dead, no more looks")
def _():
    f = manned()
    beats(f, 3)
    away = f.lua.eval("function(P) P.u.pos = {x = 40, y = 30, z = 5} end")
    away(f.P)
    beats(f, 20)
    assert f.P.moves == 1
    for _i in range(8):
        away(f.P)
        beats(f, 30)
    assert f.P.moves == 4 and f.P.timer is None
    f = manned()
    f.P.dead = True
    beats(f, 5)
    assert f.P.moves == 0 and f.P.timer is None


@test("lua: never with the drawbridge down, the AI halted, one of ours in the tunnel, or the tunnel on the fort's own ground")
def _():
    f = manned()
    f.W.up = False
    beats(f, 6)
    f.W.up, f.P.halted = True, True
    beats(f, 6)
    f.P.halted, f.W.folk = False, f.lua.table_from(["15,10,5"])
    beats(f, 6)
    f.W.folk, f.P.group = f.lua.table_from([]), 1
    beats(f, 6)
    assert f.P.moves == 0
    f.P.group = 21
    beats(f, 1)
    assert f.P.moves == 1 and f.P.env.LED.error is None


def judged(fight, **more):
    b = {"year": 251, "tick": 3000, "citizens": [1, 2], "soldiers": [], "outside": [], "entrances": [], "staged": []}
    sc = SD.SCENARIOS["beast_choke"]
    tr = SD.Track(sc, {"units": [900]}, b)
    for i in range(1, sc["days"] * 4 + 1):
        ch = {"state": "ready", "hatch": True, "hatch_for": "fight", "manned": 7, "target": {"id": 900}, "fight": {"id": 900, **fight}, **more}
        tr.update({**b, "tick": 3000 + i * 300, "choke": ch, "staged": [{"id": 900, "found": True, "dead": False, "active": True, "reach": False}]})
        got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=i == sc["days"] * 4)
        if got:
            return got[0], got[1][0], [x["what"] for x in tr.timeline]


NIGHT = {"looks": 135, "manned": 91, "most": 8, "tunnel": 0, "front": 0, "both": 0, "wounds": 0, "ours": 0}


@test("bench: the night's own numbers are void, not a fail; before the openings and alive, or there with nobody at them, a fail as before")
def _():
    how, why, _n = judged(NIGHT)
    assert how == "void" and "never stood before an opening" in why and "91 of 135 looks" in why, why
    how, why, notes = judged({**NIGHT, "tunnel": 9, "front": 6, "both": 6, "wounds": 4, "ours": 4}, led=2)
    assert how == "fail" and "set it before the openings 2 time(s)" in why, why
    assert "the scene set the beast before the gallery's openings" in notes
    assert judged({**NIGHT, "tunnel": 3, "front": 2})[0] == "fail"


@test("bench: the scene asks for it")
def _():
    assert SD.SCENARIOS["beast_choke"]["stage"][1].get("lead") is True
    src = (ROOT / "lua" / "ai-feat-scenario.lua").read_text(encoding="utf-8")
    assert "a.lead then reqscript('ai-scenario-prey').lead(r.units[1])" in src


if __name__ == "__main__":
    finish()
