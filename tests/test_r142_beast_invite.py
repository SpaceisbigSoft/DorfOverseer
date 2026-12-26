"""(0.105.142) The Rules' "Invite a forgotten beast (test)": the switch
(settings, rules-request), the planner's one action, the bridge action and
lua/ai-beast-invite.lua (the world's own forgotten beast, non-fliers first,
set down 8-20 tiles from the AI cavern way's far end on its walk area, once;
never halted, never with a great danger about; a beast DFHack doesn't call a
danger made a marauder).

    python tests/test_r142_beast_invite.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import code_has, finish, need_lua, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
from planner import Memory  # noqa: E402
import planner_siege as PS  # noqa: E402
import hold_classes as HC  # noqa: E402
import overseer_words  # noqa: E402
from planner_core import Proposal  # noqa: E402

LUA = ROOT / "lua"


def _src(name: str) -> str:
    return __import__("lua_modules_util").whole_src(name)


# --- the wiring ---------------------------------------------------------------------------

@test("settings: invite_beast off by default, kept by sanitize and for_ai, no preset carries it")
def _():
    s = _src("ai-overseer-settings.lua")
    assert code_has(s, "function defaults() local d = base_defaults(); d.invite_beast = false; return d end")
    assert code_has(s, "out.invite_beast = type(s) == 'table' and s.invite_beast == true")
    assert code_has(s, "out.invite_beast = sanitize(s).invite_beast")
    assert "'invite_beast'" not in s.split("PRESET_RULE_KEYS = {", 1)[1].split("}", 1)[0]


@test("the bridge: the action in the catalog, the module in BRIDGE_MODULES, its words and class")
def _():
    assert code_has(_src("ai-bridge-catalog.lua"),
                    "invite_beast = function(a) return reqscript('ai-beast-invite').invite_beast(a.dry_run == true) end,")
    assert "'ai-beast-invite'," in _src("ai-bridge.lua")
    assert "invite_beast" in overseer_words.SHORT_WORDS
    assert HC.step_class(Proposal("invite_beast", {"type": "invite_beast"}, "", 6)) == HC.EXPANSION


# --- the planner --------------------------------------------------------------------------

def _state(on=True, threats=None):
    return {"settings": {"invite_beast": on}, "others_on_map": {"threats": threats or []}}


def _run(s, memory=None):
    props, notes = [], []
    PS._invite_beast_rule(s, memory, {}, props, notes)
    return props, notes


@test("planner: the switch on, nothing about: one invite_beast action")
def _():
    props, notes = _run(_state())
    assert [p.action for p in props] == [{"type": "invite_beast"}], props
    assert props[0].rule == "invite_beast"


@test("planner: the switch off (or missing): nothing")
def _():
    assert _run(_state(on=False)) == ([], [])
    assert _run({"settings": {}}) == ([], [])
    assert _run({}) == ([], [])


@test("planner: a great danger already on the map: waits, says why")
def _():
    props, notes = _run(_state(threats=[{"id": 4, "great_danger": True}]))
    assert not props and "great danger" in notes[0]
    props, notes = _run(_state(threats=[{"id": 4, "great_danger": False, "invader": True}]))
    assert len(props) == 1, "a plain threat doesn't hold it"


@test("planner: a crisis: waits")
def _():
    m = Memory()
    m.crisis = {"why": "tantrum spiral"}
    props, notes = _run(_state(), m)
    assert not props and "crisis" in notes[0]


@test("planner: the rule runs inside _siege_rules")
def _():
    props, notes = [], []
    PS._siege_rules({"settings": {"invite_beast": True}, "others_on_map": {"threats": []}}, None, {}, props, notes)
    assert "invite_beast" in [p.action.get("type") for p in props]


# --- the Lua module, over a fake game -----------------------------------------------------

FAKE = r"""
local src, halted, way = ...
local W = {saved = nil, spawned = {}, site = {}}
local env = setmetatable({}, {__index = _G})
env.df = {global = {world = {units = {active = {}}, raws = {creatures = {all = {}}}}},
          unit = {find = function(id) return W.units and W.units[id] end}}
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.dfhack = {units = {}, maps = {}, df2utf = function(s) return s end}
env.dfhack.units.isDead = function(u) return u.dead == true end
env.dfhack.units.isGreatDanger = function(u) return u.great == true end
env.dfhack.units.isDanger = function(u) return u.danger == true or u.flags1.marauder == true end
env.dfhack.units.getReadableName = function(u) return u.name or 'a beast' end
-- the cavern: x >= 50 on z 3 is group 5 (the way's far end at 50,50,3); x < 50 group 2
env.dfhack.maps.getWalkableGroup = function(p) if p.z ~= 3 then return 0 end if p.x >= 50 then return 5 end return 2 end
local settings = {invite_beast = true}
W.settings = settings
local S = {load_settings = function() return settings end,
           save_settings = function(s) W.saved = s; settings.invite_beast = s.invite_beast end}
local U = {site_get = function(k, d) if k == 'ai-overseer/cavern-way' then return way or d end return W.site[k] or d end,
           site_put = function(k, v) W.site[k] = v end, abs_tick = function() return 777 end}
W.danger_made = false
local SP = {standable = function(x, y, z) return W.blocked == nil or not W.blocked[x .. ',' .. y] end,
            spawn_units = function(o)
                table.insert(W.spawned, o)
                if W.fail then return nil, 'no unit', {route = 'none'} end
                W.units = {[9001] = {id = 9001, flags1 = {}, danger = W.danger_made, great = true, name = 'Ogon'}}
                return {9001}, nil, {route = 'native'}
            end,
            brief = function(info) return {route = info.route} end}
env.reqscript = function(n)
    if n == 'ai-util' then return U end
    if n == 'ai-overseer-settings' then return S end
    if n == 'ai-spawn' then return SP end
    if n == 'ai-status' then return {is_halted = function() return halted == true end} end
    error('reqscript ' .. tostring(n))
end
assert(load(src, 'ai-beast-invite', 't', env))()
return env, W
"""


def _lua(halted=False, way=True):
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    wayt = lua.eval("function(x, y, z) return {plan = {out = {x = x, y = y, z = z}}} end")(50, 50, 3) if way else None
    env, w = lua.execute(FAKE, _src("ai-beast-invite.lua"), halted, wayt)
    _lua.runtime = lua
    return env, w


def _raws(env, rows):
    lua = _lua.runtime
    mk = lua.eval("""function(rows)
        local all = {}
        for i, r in ipairs(rows) do
            local c = {creature_id = r[1], caste = {{flags = {FLIER = r[2] == true}}}}
            all[i] = c
        end
        return all end""")
    env.df["global"]["world"]["raws"]["creatures"]["all"] = mk(lua.table_from([lua.table_from(r) for r in rows]))


@test("Lua: a non-flying forgotten beast first, 8-20 tiles from the way's far end on its walk area; switch off, recorded")
def _():
    need_lua()
    env, w = _lua()
    _raws(env, [("GOBLIN", False), ("FORGOTTEN_BEAST_3", True), ("FORGOTTEN_BEAST_7", False), ("FORGOTTEN_BEAST_12", False)])
    r = env.invite_beast(False)
    assert r.ok is True, dict(r)
    assert r.race == "FORGOTTEN_BEAST_7", r.race
    o = w.spawned[1]
    assert o.race == "FORGOTTEN_BEAST_7" and o.count == 1 and o.civ_id == -1
    p = o.pos
    d = max(abs(p.x - 50), abs(p.y - 50))
    assert 8 <= d <= 20 and p.z == 3 and p.x >= 50, (p.x, p.y, p.z)
    assert w.saved.invite_beast is False, "the switch turned off"
    rec = w.site["ai-overseer/beast-invite"]
    assert rec.unit == 9001 and rec.race == "FORGOTTEN_BEAST_7" and rec.tick == 777
    assert r.marauder is True and r.danger is True, "not a danger as made: a marauder"


@test("Lua: a beast already a danger is left as it is (no marauder)")
def _():
    need_lua()
    env, w = _lua()
    w.danger_made = True
    _raws(env, [("FORGOTTEN_BEAST_1", False)])
    r = env.invite_beast(False)
    assert r.ok is True and r.marauder is None and r.danger is True


@test("Lua: dry run: the race and the spot, nothing placed, the switch left on")
def _():
    need_lua()
    env, w = _lua()
    _raws(env, [("FORGOTTEN_BEAST_1", True)])
    r = env.invite_beast(True)
    assert r.ok is True and r.dry_run is True and r.race == "FORGOTTEN_BEAST_1" and r.flier is True
    assert len(w.spawned) == 0 and w.saved is None


@test("Lua: refused: halted; the switch off; a great danger about; no beast raws; no cavern way")
def _():
    need_lua()
    env, w = _lua(halted=True)
    _raws(env, [("FORGOTTEN_BEAST_1", False)])
    r = env.invite_beast(False)
    assert r.ok is False and r.rejected is True and "halted" in r.error
    env, w = _lua()
    _raws(env, [("FORGOTTEN_BEAST_1", False)])
    w.settings.invite_beast = False
    r = env.invite_beast(False)
    assert r.rejected is True and "off" in r.error
    env, w = _lua()
    _raws(env, [("FORGOTTEN_BEAST_1", False)])
    env.df["global"]["world"]["units"]["active"] = _lua.runtime.table_from(
        [_lua.runtime.eval("{id = 4, flags1 = {}, great = true, name = 'Titan'}")])
    r = env.invite_beast(False)
    assert r.rejected is True and "great danger" in r.error and "Titan" in r.error
    env, w = _lua()
    _raws(env, [("GOBLIN", False)])
    r = env.invite_beast(False)
    assert r.rejected is True and "FORGOTTEN_BEAST" in r.error
    env, w = _lua(way=False)
    _raws(env, [("FORGOTTEN_BEAST_1", False)])
    r = env.invite_beast(False)
    assert r.rejected is True and "cavern way" in r.error
    assert len(w.spawned) == 0


@test("Lua: the spawner places none: said, the switch stays on for another try")
def _():
    need_lua()
    env, w = _lua()
    w.fail = True
    _raws(env, [("FORGOTTEN_BEAST_1", False)])
    r = env.invite_beast(False)
    assert r.ok is False and "no beast placed" in r.error
    assert w.saved is None


if __name__ == "__main__":
    finish()
