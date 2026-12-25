"""(0.109.3) The ruler's building place and danger: slot D's bench of 24 Dec (fort A), five agitated ravens
146 tiles off and more had all of 20 starts refused while the brain read calm.

    python tests/test_1093_ruler_danger.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, test  # noqa: E402
from ruler_fake import World, unlive  # noqa: E402
import ruler_loop as L  # noqa: E402
import ruler_place as RP  # noqa: E402
import test_109_ruler_place as TP  # noqa: E402

FORT = """
  local at, watch, hub = ...
  df = {global = {plotinfo = {alerts = {civ_alert_idx = 0}},
                  world = {units = {active = {}}, buildings = {other = {TRADE_DEPOT = {}}}}},
        mood_type = {Berserk = 6}}
  local function flag(k) return function(u) return u[k] == true end end
  dfhack.units = {isDead = flag('dead'), isCitizen = flag('citizen'), isInvader = flag('invader'),
    isHidden = flag('hidden'), isDanger = function() return true end, isAgitated = flag('agitated'),
    isAnimal = flag('animal'), isGreatDanger = flag('great'), isNightCreature = flag('night'), isUndead = flag('undead'),
    getPosition = function(u) return u.x, u.y, u.z end}
  dfhack.units.isCitizen = function() return false end
  local src = watch:sub(watch:find('WILD_GATE_SIZE = 200000', 1, true), -1)
  src = src:sub(1, src:find('\\nend\\n', 1, true) + 4)
  local W = setmetatable({}, {__index = _G})
  assert(load(src, 'watch', 't', W))()
  -- the real keys of the gates' scan, and the names ai-gates gives out
  local a = hub:find('local function key(', 1, true)
  local _, b = hub:find('return k %% 4096[^\\n]*', a)
  local key, unkey = assert(load(hub:sub(a, b) .. ' return key, unkey'))()
  W.unkey, W.GATES = unkey, {entrances = {{kind = 'surface', outs = {[key(at[1], at[2], at[3])] = true}},
                                          {kind = 'cavern', outs = {[key(98, 43, 193)] = true}}}}
  -- (a DF vector: reading past its end is an error)
  setmetatable(df.global.world.buildings.other.TRADE_DEPOT, {__index = function(_, i)
    if i == 0 then error('index out of bounds') end end})
  reqscript = function(n)
    local M = {['ai-killer-birds'] = {SIZE = 2500}, ['ai-gates'] = W}
    return M[n] or error('no script of that name: ' .. n)
  end
  return function(B, unit, dwarf)
    B.citizen_positions = function() return {dwarf} end
    B.citizen_groups = function() return {[1] = true} end
    B.walk_group = function() return unit.g or 0 end
    unit.id, unit.flags1 = unit.id or 1, unit.flags1 or {}
    unit.enemy = {normal_race = -1, race = 1, caste_flags = {FLIER = unit.flier}}
    if unit.size then unit.body = {size_info = {size_cur = unit.size}} end
    df.global.world.units.active = {unit}
    return B.ruler_danger()
  end"""


def fort():
    lua, B, _W, _go = TP.builder(None)
    src = [(ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8") for n in ("ai-gates-watch", "ai-gates")]
    run = lua.execute(FORT, lua.eval("{200, 200, 170}"), *src)
    return lambda unit, dwarf="{x = 100, y = 189, z = 171}": run(B, lua.eval("{" + unit + "}"), lua.eval(dwarf))


RAVEN = "agitated = true, animal = true, flier = true, size = 113, "
GIANT = "agitated = true, animal = true, flier = true, size = 20000, "


@test("lua: D's five ravens at their places of the bench are no danger; near a dwarf or a way in they are")
def _():
    ask = fort()
    for at in ("x = 98, y = 43, z = 193", "x = 0, y = 236, z = 191", "x = 208, y = 287, z = 192", "x = 5, y = 0, z = 193"):
        assert ask(RAVEN + at) is None, at
    assert ask(RAVEN + "x = 110, y = 189, z = 173") == "a danger is about"
    assert ask(RAVEN + "x = 205, y = 200, z = 172") == "a danger is about"       # (the way in, no dwarf near)


@test("lua: a giant bird counts within 60 tiles, and until it is past 80")
def _():
    ask = fort()
    at = "x = 100, z = 171, y = 189 - "
    assert ask(GIANT + at + "70") is None
    assert ask(GIANT + at + "60") and ask(GIANT + at + "75")
    assert ask(GIANT + at + "81") is None and ask(GIANT + at + "75") is None
    assert ask(GIANT + "x = 250, y = 200, z = 172")                               # (50 from the way in)


@test("lua: far off and still a danger: a great beast that flies, an invader, the undead, a were, one on the "
      "dwarves' ground, one that is no wild animal, one whose size or dwarves can't be read")
def _():
    ask, at = fort(), "x = 5, y = 0, z = 193"
    for more in ("great = true, ", "invader = true, ", "undead = true, ", "night = true, ", "g = 1, ", "agitated = false, ",
                 "animal = false, ", "size = false, ", "size = 200000, "):
        assert ask(RAVEN + more + at) == "a danger is about", more
    assert ask(RAVEN + at, "nil") == "a danger is about"
    assert ask("great = true, flier = true, hidden = true, " + at) is None         # (unseen: as before)


@test("the brain waits by the game's own reading; switched off, or from an older bridge, by its own alone")
def _():
    s = TP.report()
    import game_speed
    from planner_config import PLANNER_CONFIG
    old = game_speed.danger
    game_speed.danger = lambda s, m: ""
    try:
        assert RP.danger(s) == ""
        s["projects"]["ruler_danger"] = "a danger is about"
        assert RP.danger(s) == "the game's side: a danger is about"
        PLANNER_CONFIG["ruler_same_danger_on"] = False
        assert RP.danger(s) == ""
    finally:
        PLANNER_CONFIG["ruler_same_danger_on"] = True
        game_speed.danger = old


@test("a lease shut out by the game's side waits, sends nothing, asks no council, and ends as danger: no lock")
def _():
    import game_speed
    old, state = game_speed.danger, World.state
    game_speed.danger = lambda s, m: ""
    shut = {"on": False}

    def with_word(self, *a, **k):
        s = state(self, *a, **k)
        if shut["on"]:
            s.setdefault("projects", {})["ruler_danger"] = "a danger is about"
        return s
    World.state = with_word
    try:
        w = World().install()
        w.run(3)
        lease = dict(w.book["leases"][0])
        assert lease["state"] == "open", lease
        council, shut["on"] = w.book["turns"].get("council"), True
        w.day()
        assert w.book["leases"][0]["state"] == "suspended" and L.LIVE["pushed"] == []
        w.run(130)
        assert w.book["leases"] == [] and w.book["turns"].get("council") == council
        row = w.what("closed")[0]
        assert row["result"] == "danger" and lease["row"] not in w.book["locked"], (row, w.book["locked"])
    finally:
        World.state, game_speed.danger = state, old
        unlive()


if __name__ == "__main__":
    sys.exit(finish())
