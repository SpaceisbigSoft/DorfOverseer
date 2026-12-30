from __future__ import annotations

import sys
from pathlib import Path

import test_builder as TB
from harness import finish, test

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))
from planner_floors import floor_action  # noqa: E402
from planner_inner_core import _keep_wish  # noqa: E402

B, LUA, W = TB.B, TB.LUA, TB.W
NOW = LUA.table_from({"year": 148, "tick": 100})


class Memory:
    def __init__(self):
        self.ext = {"inner_core": {}}


def sent(action, z, enabled=True):
    memory = Memory()
    _keep_wish(memory.ext["inner_core"],
               {"inner": 1, "missing": ["field", "water", "hospital"], "elevs": [B.elevation_offset() + z]},
               20, {"caution": 100, "fortification": 100}, {})
    return floor_action(action, {"settings": {"floor_layout": "classic"}}, memory, {"inner_core_on": enabled})


def lua_table(data):
    if isinstance(data, dict):
        return LUA.table_from({key: lua_table(value) for key, value in data.items()})
    if isinstance(data, list):
        return LUA.table_from([lua_table(value) for value in data])
    return data


@test("a field's first plots can go to an equally suitable protected level")
def _():
    W.reset()
    for z in (70, 71):
        TB.soil_floor(42, 56, 47, 59, z)
    action = {"type": "farm_plots", "tiles": 20, "dig": True}
    normal = B.farm_plots(lua_table(sent(action, 70, False)), NOW, True)
    prefer = B.farm_plots(lua_table(sent(action, 70)), NOW, True)
    assert normal.ok and prefer.ok and normal.tiles == prefer.tiles
    assert normal.placed[1].elevation == 71 + B.elevation_offset()
    assert prefer.placed[1].elevation == 70 + B.elevation_offset()
    TB.soil_floor(42, 56, 47, 59, 70, liquid=True)
    fallback = B.farm_plots(lua_table(sent(action, 70)), NOW, True)
    assert fallback.ok and fallback.placed[1].elevation == normal.placed[1].elevation


@test("a farm level can be dug on the protected soil when no free plots are available")
def _():
    W.reset()
    W.soil_levels[70], W.soil_levels[71] = True, True
    action = {"type": "farm_plots", "tiles": 20, "dig": True}
    normal = B.farm_plots(lua_table(sent(action, 70, False)), NOW, True)
    assert normal.ok and normal.tiles == 0 and normal.level, dict(normal)
    other = 71 if normal.level.z == 70 else 70
    prefer = B.farm_plots(lua_table(sent(action, other)), NOW, True)
    assert prefer.ok and prefer.tiles == 0 and prefer.level.z == other, dict(prefer)


@test("the well prefers a protected clean drop and falls back from bad water")
def _():
    W.reset()
    for x, z in ((58, 71), (54, 70)):
        W.set(x, 59, z, lua_table({"shape": "FLOOR", "material": "STONE"}))
        W.set(x, 59, z - 1, lua_table({"shape": "EMPTY"}))
        W.set(x, 59, z - 2, lua_table({"shape": "EMPTY", "liquid": True, "depth": 7}))
    action = {"type": "place_well", "inside_only": True}
    normal = B.place_well(lua_table(sent(action, 70, False)), NOW, True)
    prefer = B.place_well(lua_table(sent(action, 70)), NOW, True)
    assert normal.ok and prefer.ok, (dict(normal), dict(prefer))
    assert normal.elevation == 71 + B.elevation_offset()
    assert prefer.elevation == 70 + B.elevation_offset()
    W.set(54, 59, 68, lua_table({"shape": "EMPTY", "liquid": True, "depth": 7, "salt": True}))
    fallback = B.place_well(lua_table(sent(action, 70)), NOW, True)
    assert fallback.ok and fallback.elevation == normal.elevation


@test("the hospital can choose a protected classic site without relaxing its checks")
def _():
    W.reset()
    action = {"type": "start_project", "kind": "hospital", "beds": 4, "floor": False}
    normal = B.start_project(lua_table(sent(action, 70, False)), NOW, True)
    assert normal.ok, dict(normal)
    next_z = 71 if normal.z != 71 else 70
    prefer = B.start_project(lua_table(sent(action, next_z)), NOW, True)
    assert prefer.ok and prefer.z == next_z, (dict(normal), dict(prefer))
    old = B.stage_refusal
    try:
        B.stage_refusal = LUA.eval("""function(base, z)
            return function(kind, cells, how)
                if how.area.z == z then return {ok = false, error = 'unsafe'} end
                return base(kind, cells, how)
            end
        end""")(old, next_z)
        fallback = B.start_project(lua_table(sent(action, next_z)), NOW, True)
        assert fallback.ok and fallback.z == normal.z
    finally:
        B.stage_refusal = old


@test("a batched digging order receives its site wish without altering the proposal")
def _():
    from types import SimpleNamespace
    from cycle_calls import run, send

    class Bridge:
        def __init__(self):
            self.calls = []

        def can_batch(self):
            return True

        def defer(self, action, got):
            self.calls.append(action)
            got({"ok": True}, None)

        def act(self, action):
            self.calls.append(action)
            return {"ok": True}

    first = {"type": "farm_plots", "tiles": 8, "dig": True}
    second = {"type": "farm_plots", "tiles": 4, "dig": False}
    steps = [SimpleNamespace(action=action) for action in (first, second)]
    memory = Memory()
    _keep_wish(memory.ext["inner_core"], {"inner": 1, "missing": ["field"], "elevs": [70]}, 20, {}, {})
    assert run(steps, 0) == steps
    bridge = Bridge()
    assert all(answer["ok"] for answer in send(bridge, steps, memory, {}).values())
    assert bridge.calls[0]["core_site"]["elevs"] == [70]
    assert "core_site" not in first and bridge.calls[1] is second
    bridge = Bridge()
    send(bridge, steps, memory, {"inner_core_on": False})
    assert bridge.calls == [first, second]


if __name__ == "__main__":
    finish()
