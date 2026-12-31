"""The firing deck keeps its natural shell and opens only onto the fort."""

from harness import finish, need_lua, test
from pathlib import Path
from types import SimpleNamespace
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))


@test("F1 asks at inclusive thresholds and switch off preserves the proposal list")
def slider_and_switch():
    from planner import Memory, PLANNER_CONFIG
    from planner_fire_deck import offer, off

    s = {"civ_alert": False, "others_on_map": {"threats": []}, "fire_deck": {"enabled": True},
         "entrances": {"entrances": [{"kind": "surface", "sealed": True, "id": 1, "x": 10, "y": 10, "z": 10}]}}
    cfg = dict(PLANNER_CONFIG)
    ctx = SimpleNamespace(cfg=cfg, citizens=40, traits={"militarism": 40, "fortification": 40},
                          memory=Memory(), rules={}, now=100)
    picked = []
    cfg["fire_deck_on"] = False
    offer(s, ctx, picked, [])
    assert picked == [] and "fire_deck" not in ctx.memory.ext
    cfg["fire_deck_on"] = True
    ctx.traits["fortification"] = 39
    offer(s, ctx, picked, [])
    assert picked == []
    ctx.traits["fortification"] = 40
    ctx.citizens = 39
    offer(s, ctx, picked, [])
    assert picked == []
    ctx.citizens = 40
    offer(s, ctx, picked, [])
    assert [p.action for p in picked] == [{"type": "fire_deck", "entrance_id": 1}]
    s["fire_deck"] = {"entrance": {"x": 10, "y": 10, "z": 10}, "stage": "ready", "enabled": True}
    off(s, ctx, picked, [])
    assert picked[-1].action == {"type": "fire_deck", "enabled": False}
    s["fire_deck"]["enabled"] = False
    offer(s, ctx, picked, [])
    assert picked[-1].action == {"type": "fire_deck", "enabled": True}


@test("F1 leaves a blocked site alone and resumes when its shell is clear again")
def blocked_stage():
    from planner import Memory, PLANNER_CONFIG
    from planner_fire_deck import offer

    entrance = {"kind": "surface", "sealed": True, "id": 1, "x": 10, "y": 10, "z": 10}
    deck = {"enabled": True, "stage": "blocked", "entrance": {k: entrance[k] for k in ("x", "y", "z")}}
    s = {"fire_deck": deck, "entrances": {"entrances": [entrance]}, "civ_alert": False, "others_on_map": {"threats": []}}
    ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG), citizens=40, traits={"militarism": 40, "fortification": 40},
                          memory=Memory(), rules={}, now=100)
    picked = []
    offer(s, ctx, picked, [])
    assert not picked and "fire_deck" not in ctx.memory.ext
    deck["stage"] = "post"
    offer(s, ctx, picked, [])
    assert [p.action for p in picked] == [{"type": "fire_deck", "entrance_id": 1}]


@test("F1 skips an old report after normalization and accepts the live empty Lua section")
def report_availability():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from digest import normalize
    from planner import Memory, PLANNER_CONFIG
    from planner_fire_deck import offer

    ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG), citizens=40, traits={"militarism": 40, "fortification": 40},
                          memory=Memory(), rules={}, now=100)
    s = {"civ_alert": False, "others_on_map": {"threats": []},
         "entrances": {"entrances": [{"kind": "surface", "sealed": True, "id": 1, "x": 10, "y": 10, "z": 10}]}}
    picked = []
    offer(s, ctx, picked, [])
    normalize(s)
    assert s["fire_deck"] == {}
    offer(s, ctx, picked, [])
    assert picked == [] and "fire_deck" not in ctx.memory.ext

    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute((ROOT / "lua" / "ai-fire-deck.lua").read_text(encoding="utf-8"))
    lua.execute("""
        local deck = {report=report}
        reqscript = function(name)
            if name == 'ai-fire-deck' then return deck end
            assert(name == 'ai-util')
            return {site_get=function(_,default) return default end}
        end
    """)
    lua.execute((ROOT / "lua" / "ai-feat-fire_deck.lua").read_text(encoding="utf-8"))
    s["fire_deck"] = dict(lua.globals().FEATURE.sections.fire_deck())
    assert s["fire_deck"] == {"enabled": True}
    s["_errors"]["fire_deck"] = "stale"
    offer(s, ctx, picked, [])
    assert picked == [] and "fire_deck" not in ctx.memory.ext
    del s["_errors"]["fire_deck"]
    offer(s, ctx, picked, [])
    assert [p.action for p in picked] == [{"type": "fire_deck", "entrance_id": 1}]


@test("F1 checks the roof, barracks side and stage order")
def supported_shell_and_stages():
    need_lua()
    from lupa.lua53 import LuaRuntime

    lua = LuaRuntime(unpack_returned_tuples=True)
    path = ROOT / "lua" / "ai-fire-deck.lua"
    lua.execute(path.read_text(encoding="utf-8"))
    lua.execute("""
        local function rock() return {shape='WALL', material='STONE'} end
        local function floor() return {shape='FLOOR', material='STONE'} end
        local air = {shape='EMPTY', outside=true}
        local changes = {}
        local function key(x,y,z) return x .. ',' .. y .. ',' .. z end
        local function read(x,y,z)
            local k = key(x,y,z)
            if changes[k] then return changes[k] end
            if z == 10 and x == 11 and y == 10 then return {shape='FLOOR', outside=true} end
            if z == 11 and x == 11 and y == 10 then return air end
            if z == 10 and x >= 8 and x <= 10 and y == 10 then return floor() end
            return rock()
        end
        local function home(p) return p.x == 8 and p.y == 10 and p.z == 10 end
        local function candidate(check) return plan({x=10,y=10,z=10}, 1, 0, read, check or home) end
        local p = assert(candidate())
        assert(p.foot.x == 8 and p.slit.x == 10 and p.post.x == 9)
        assert(not plan({x=10,y=10,z=10}, 1, 0, read, home,
                        function(c) return key(c.x,c.y,c.z) ~= '8,10,10' end))
        local saved = {deck=p}
        reqscript = function(name)
            assert(name == 'ai-util')
            return {site_get=function() return saved end,
                    site_put=function(_,v) saved=v; return true end}
        end
        local foot = boxes()[1]
        assert(foot.x1 == 8 and foot.x2 == 8 and foot.y1 == 10 and foot.y2 == 10 and foot.z == 10)
        assert(step({enabled=false,dry_run=true}).changed and saved.enabled == nil)
        assert(step({enabled=false}).changed and saved.enabled == false)
        assert(#posts({}) == 0)
        local claim = work_blocker()
        for _, c in ipairs({p.foot, p.top, p.post, p.slit}) do assert(claim(c.x, c.y, c.z)) end
        assert(not claim(8, 9, 11) and not claim(8, 10, 12))
        assert(step({enabled=true}).changed and saved.enabled == true)
        changes['10,10,12'] = air
        assert(not candidate())
        changes['10,10,12'] = nil
        changes['8,9,11'] = air
        assert(not candidate())
        changes['8,9,11'] = nil
        assert(not candidate(function() return false end))
        assert(next_step(p, read).key == 'Cu')
        changes['8,10,10'] = {shape='STAIR_UP'}
        assert(next_step(p, read).key == 'j')
        changes['8,10,11'] = {shape='STAIR_DOWN'}
        assert(next_step(p, read).key == 'd')
        changes['9,10,11'] = floor()
        assert(next_step(p, read).key == 's')
        changes['10,10,11'] = {shape='WALL', material='STONE', smooth=true}
        assert(next_step(p, read).key == 'F')
        changes['10,10,11'] = {shape='FORTIFICATION', material='STONE'}
        assert(next_step(p, read).stage == 'ready')
        changes['9,10,12'] = air
        assert(next_step(p, read).stage == 'blocked')
    """)


if __name__ == "__main__":
    finish()
