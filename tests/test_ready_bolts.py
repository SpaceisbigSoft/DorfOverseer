"""The defence works' separate bolt pile, loader and refill guards."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from harness import finish, test
from lupa.lua53 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "brain"))


@test("ready bolts use a clear loader and keep unsafe refills stopped")
def _():
    path = Path(__file__).resolve().parents[1] / "lua/ai-ready-bolts.lua"
    source = path.read_text(encoding="utf-8") if path.exists() else ""
    lua = LuaRuntime()
    lua.execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'ready-bolts', 't', env))()
        assert(env.flank, 'missing ready-bolts placement')
        local engine = {x = 10, y = 10, z = 3}
        local loader_open, cross_open = false, true
        local function clear(p)
            if math.abs(p.x - 10) <= 1 and math.abs(p.y - 10) <= 1 then return false end
            if p.x == 8 and p.y == 10 then return loader_open end
            if p.x == 7 and p.y == 10 then return cross_open end
            return true
        end
        assert(not env.flank(engine, 1, 0, clear))
        loader_open, cross_open = true, false
        assert(not env.flank(engine, 1, 0, clear), 'crossing behind the loader is blocked')
        cross_open = true
        local p, loader = env.flank(engine, 1, 0, clear)
        assert(loader.x == 8 and loader.y == 10 and loader.z == 3)
        assert(p.x == 7 and p.y == 9 and p.z == 3)
        local pile = {settings = {flags = {ammo = true, food = false}}, storage = {max_bins = 4},
                      stockpile_flag = {use_links_only = false}}
        assert(not env.pile_right(pile))
        env.pile_set(pile)
        assert(env.pile_right(pile) and pile.stockpile_flag.use_links_only)
        pile.settings.flags.food = true
        assert(not env.pile_right(pile))
        pile.settings.flags.food = false
        local alarm, linked, canceled, source_ok, enabled = true, false, false, true, true
        env.GAME = {
            calm = function() return not alarm end,
            on = function() return enabled end,
            site = function() return true end,
            source = function() return source_ok end,
            link = function() linked = true end,
            stop = function() linked = false; canceled = true end,
        }
        assert(not env.refill(pile, {}) and not linked and canceled)
        alarm = false
        assert(env.refill(pile, {}) and linked)
        source_ok = false
        assert(not env.refill(pile, {}) and not linked)
        source_ok, enabled = true, false
        assert(not env.refill(pile, {}) and not linked, 'off')
    """, source)


@test("a later dry-front claim can reject one bolt flank or close the loader")
def _():
    path = Path(__file__).resolve().parents[1] / "lua/ai-ready-bolts.lua"
    lua = LuaRuntime()
    lua.execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'ready-bolts', 't', env))()
        local blocked
        local defs = {
            ['ai-fire-deck'] = {bolt_approach = function()
                return function() return true end, {x = 12, y = 10, z = 4}, {z = 3}
            end},
            ['ai-thrower-feed'] = {GAME = {engine = function()
                return {centerx = 10, centery = 10, z = 3, resting_orientation = 1}
            end}},
            ['ai-builder'] = {tile_info = function() return {shape = 'FLOOR', outside = false} end,
                              wagon_way_at = function() return false end, tile_taken = function() return false end},
            ['ai-dry-front-claims'] = {blocker = function() return blocked end},
        }
        env.reqscript = function(name) return defs[name] end
        env.dfhack = {buildings = {findAtTile = function() end}}
        env.df = {siegeengine_orientation = {[1] = 'East'}}
        env.xyz2pos = function() end
        local d = {engine = 1}
        local first = assert(env.GAME.site(d))
        blocked = function(x, y, z) return x == first.x and y == first.y and z == first.z + 1 end
        local second = assert(env.GAME.site(d))
        assert(second.y ~= first.y, 'the claimed roof must be kept clear')
        blocked = function(x, y, z) return x == 8 and y == 10 and z == 3 end
        assert(not env.GAME.site(d), 'the loader is claimed')
        blocked = function(x, y, z) return x == 7 and y == 10 and z == 4 end
        assert(not env.GAME.site(d), 'the crossing roof is claimed')
    """, path.read_text(encoding="utf-8"))


def _with_saved_flank(checks):
    path = Path(__file__).resolve().parents[1] / "lua/ai-ready-bolts.lua"
    lua = LuaRuntime()
    lua.execute(r"""
        local env = setmetatable({}, {__index = _G})
        assert(load(..., 'ready-bolts', 't', env))()
        local blocked, pile
        local defs = {
            ['ai-fire-deck'] = {bolt_approach = function()
                return function() return true end, {x = 12, y = 10, z = 4}, {z = 3}
            end},
            ['ai-thrower-feed'] = {GAME = {engine = function()
                return {centerx = 10, centery = 10, z = 3, resting_orientation = 1}
            end}},
            ['ai-builder'] = {tile_info = function() return {shape = 'FLOOR', outside = false} end,
                              wagon_way_at = function() return false end, tile_taken = function(x, y, z)
                                  return pile and x == pile.x1 and y == pile.y1 and z == pile.z or false
                              end},
            ['ai-dry-front-claims'] = {blocker = function() return blocked end},
        }
        env.reqscript = function(name) return assert(defs[name], name) end
        env.dfhack = {buildings = {findAtTile = function() end}}
        env.xyz2pos = function() end
        env.df = {siegeengine_orientation = {[1] = 'East'}, building_type = {Stockpile = 9},
                  building = {find = function(id) if id == 72 then return pile end end}}
        local d = {engine = 1}
        local first = assert(env.GAME.site(d))
        blocked = function(x, y, z) return x == first.x and y == first.y and z == first.z + 1 end
        local p, loader = env.GAME.site(d)
        assert(p and p.y ~= first.y)
        d.pos, d.pile, d.loader = p, 72, loader
        blocked = nil
        local rechecked = env.GAME.site(d)

        pile = {id = 72, x1 = p.x, x2 = p.x, y1 = p.y, y2 = p.y, z = p.z, name = 'AI ready bolts',
                getType = function() return 9 end, settings = {flags = {ammo = true, food = false}},
                storage = {max_bins = 0}, stockpile_flag = {use_links_only = true},
                links = {take_from_pile = {}, give_to_pile = {}}}
        local linked, enabled, stops = false, true, 0
        local src = {id = 0}
        d.source = src.id
        env.GAME.load = function() return d end
        env.GAME.calm = function() return true end
        env.GAME.on = function() return enabled end
        env.GAME.source = function(_, q) assert(q.y == p.y); return src end
        env.GAME.link = function(b, s)
            linked, b.settings.flags.ammo = true, true
            b.links.take_from_pile = {s}
        end
        env.GAME.stop = function(b)
            stops = stops + 1
            linked, b.settings.flags.ammo = false, false
            b.stockpile_flag.use_links_only = true
            b.links.take_from_pile, b.links.give_to_pile = {}, {}
        end
    """ + checks, path.read_text(encoding="utf-8"))


@test("a saved second flank keeps its refill when the preferred flank clears")
def _():
    _with_saved_flank(r"""
        assert(env.check() and linked, 'reload must keep refilling the saved flank')
        assert(rechecked and rechecked.y == p.y, 'the live recheck must use the dry-checked flank')
        blocked = function(x, y, z) return x == p.x and y == p.y and z == p.z + 1 end
        assert(env.check() and not linked, 'the saved roof can still stop refill')
        blocked = function(x, y, z) return x == loader.x and y == loader.y and z == loader.z end
        assert(env.check() and not linked, 'the loader can still stop refill')
        blocked = nil
        assert(env.check() and linked, 'the same saved flank resumes')
        enabled = false
        assert(env.check() and not linked, 'switch-off still pauses refill')
    """)


@test("a stopped refill stays idle but either surviving link still needs cancellation")
def _():
    _with_saved_flank(r"""
        assert(env.check() and linked)
        enabled = false
        assert(env.check() and not linked and stops == 1)
        assert(env.check() and stops == 1, 'already stopped')
        pile.links.take_from_pile = {src}
        assert(env.check() and stops == 2 and #pile.links.take_from_pile == 0)
        pile.links.give_to_pile = {src}
        assert(env.check() and stops == 3 and #pile.links.give_to_pile == 0)
        pile.stockpile_flag.use_links_only = false
        assert(env.check() and stops == 4 and pile.stockpile_flag.use_links_only)
        assert(env.check() and stops == 4)
    """)


@test("bolt reservations replace a stale saved loader and cover both walking tiles and roofs")
def _():
    _with_saved_flank(r"""
        d.loader = {x = 9, y = 10, z = 3}
        local boxes = env.boxes()
        assert(#boxes == 6)
        local function reserved(x, y, z)
            for _, b in ipairs(boxes) do
                if b.x1 == x and b.x2 == x and b.y1 == y and b.y2 == y and b.z == z then return true end
            end
            return false
        end
        for z = 3, 4 do
            assert(reserved(p.x, p.y, z))
            assert(reserved(8, 10, z) and reserved(7, 10, z))
            assert(not reserved(9, 10, z))
        end
    """)


@test("an unavailable saved flank or missing ammunition source cannot pass either placement check")
def _():
    _with_saved_flank(r"""
        local stock = {pile}
        env.df.global = {world = {buildings = {other = {STOCKPILE = stock}}}}
        local saves, builds = 0, 0
        env.GAME.save = function() saves = saves + 1; return true end
        defs['ai-defence-works'] = {GAME = {build = function() builds = builds + 1; return true end}}
        local function refused(reason)
            for _, dry in ipairs({true, false}) do
                local r = env.step(dry)
                assert(r.ok == false and r.waiting and r.error == reason, r.error)
                assert(saves == 0 and builds == 0 and stops == 0 and not linked)
            end
        end
        blocked = function(x, y, z) return x == p.x and y == p.y and z == p.z end
        refused('the saved bolt flank is unavailable')
        blocked = nil
        env.GAME.source = function() end
        refused('no covered ammunition source')
        defs['ai-thrower-feed'].GAME.engines = function() return {{id = 1}} end
        d, pile, stock[1] = {}, nil, nil
        refused('no covered ammunition source')
    """)


@test("bolt reports count stockpiles with or without the dedicated pile and preserve source zero")
def _():
    _with_saved_flank(r"""
        local stock = {src, pile}
        env.df.global = {world = {buildings = {other = {STOCKPILE = stock}}}}
        env.dfhack.buildings.getStockpileContents = function() return {} end
        assert(env.check() and linked)
        local r = env.report()
        assert(r.id == 72 and r.source == 0 and r.piles == 2 and r.loose and not r.paused)
        enabled = false
        assert(env.check() and not linked)
        r = env.report()
        assert(r.id == 72 and r.source == nil and r.piles == 2 and r.paused)
        d.pile, stock[2] = nil, nil
        r = env.report()
        assert(r.id == nil and r.source == nil and r.piles == 1)
    """)


@test("bolt refusals back off and a reconfigured source can recover without a new stockpile")
def _():
    import features
    import planner_ready_bolts as bolts
    from planner import Memory, PLANNER_CONFIG

    pile = {"piles": 2}
    deck = {"enabled": True, "stage": "ready", "entrance_id": 4}
    defence = {"switches": {"ready_bolts": True}, "ready_bolts": pile}
    s = {"defence": defence, "fire_deck": deck}
    ctx = SimpleNamespace(memory=Memory(), traits={}, cfg=PLANNER_CONFIG, now=0)
    day = bolts.TICKS_PER_DAY
    one = [{"type": "defence_work", "kind": "ready_bolts"}]

    def ask(now, reply=None):
        ctx.now = now
        proposals = []
        bolts.offer(s, ctx, proposals, [])
        if reply is not None:
            for p in proposals:
                features.record(p.action, reply, ctx.memory, now, ctx.cfg, p.rule)
        return [p.action for p in proposals]

    waiting = {"ok": False, "waiting": True, "error": "no covered ammunition source"}
    with patch.object(bolts, "wanted", return_value=True), patch.object(bolts, "lane_quiet", return_value=True):
        assert ask(0, waiting) == one
        assert ask(day - 1) == []
        assert ask(day, waiting) == one and ask(2 * day, waiting) == one
        ctx.memory = Memory.from_dict(ctx.memory.to_dict())
        assert ask(3 * day) == []
        assert ask(4 * day, {"ok": True, "dry_run": True}) == one
        assert ask(4 * day, {"ok": True}) == one
        assert ask(5 * day) == []
        pile["piles"] = 3
        assert ask(5 * day, waiting) == one
        pile["id"] = 72
        assert ask(5 * day, waiting) == one
        deck["entrance_id"] = 5
        assert ask(5 * day, waiting) == one
        pile["source"] = 0
        assert ask(31 * day) == [] and "ready_bolts" not in ctx.memory.ext
        del pile["source"]
        assert ask(31 * day) == one
        defence["switches"]["ready_bolts"] = False
        assert ask(31 * day) == [] and "ready_bolts" not in ctx.memory.ext
        defence["switches"]["ready_bolts"] = True
        assert ask(31 * day) == one


@test("ready bolts spend no retry budget before the selector leaves room for them")
def _():
    from features import context
    from planner import Memory, PLANNER_CONFIG, select
    from planner_core import TICKS_PER_DAY, abs_tick
    from planner_ready_bolts import offer
    from test_r2_h8 import design_fort

    s, memory = design_fort(), Memory()
    s.update(civ_alert=False, others_on_map={"threats": []},
             defence={"switches": {"ready_bolts": True}, "ready_bolts": {"piles": 2}},
             fire_deck={"enabled": True, "stage": "ready", "entrance_id": 4})
    traits = {"fortification": 130, "surface": 60}
    for day in range(4):
        s["date"]["tick"] = day * TICKS_PER_DAY
        cfg = dict(PLANNER_CONFIG, max_actions_per_cycle=int(day == 3))
        proposals = []
        offer(s, context(s, memory, cfg, traits, 30, {}), proposals, [])
        allowed, held = select(proposals, s, memory, cfg)
        assert [p.rule for p in allowed] == (["ready_bolts"] if day == 3 else []), (abs_tick(s), held)
        if day < 3:
            assert held == ["ready_bolts: action limit for this cycle reached"]


@test("the selector uses the bolt retry schedule for current and saved readiness waits")
def _():
    from features import context
    from planner import Memory, PLANNER_CONFIG, record, select
    from planner_core import TICKS_PER_DAY
    from planner_ready_bolts import RETRY_DAYS, offer
    from test_r2_h8 import design_fort

    s = design_fort()
    s.update(civ_alert=False, others_on_map={"threats": []},
             defence={"switches": {"ready_bolts": True}, "ready_bolts": {"piles": 2, "id": 72}},
             fire_deck={"enabled": True, "stage": "ready", "entrance_id": 4})
    traits = {"fortification": 130, "surface": 60}
    start = s["date"]["tick"]
    cfg = PLANNER_CONFIG

    def offers(days, **overrides):
        s["date"]["tick"] = start + days * TICKS_PER_DAY
        options = dict(cfg, **overrides)
        proposals = []
        offer(s, context(s, memory, options, traits, 30, {}), proposals, [])
        return proposals

    readiness = {"ok": False, "error": "no covered ammunition source"}
    memory = Memory()
    first, = offers(0)
    record([(first, dict(readiness, waiting=True))], s, memory, cfg)
    memory = Memory.from_dict(memory.to_dict())
    assert not offers(0)
    ready = offers(1)
    assert ready and select(ready, s, memory, cfg) == (ready, [])

    # Write the old reply to each generic book as the old planner did.
    memory = Memory()
    elapsed = 0
    with patch("planner_ready_bolts.is_readiness_wait", return_value=False):
        for delay in RETRY_DAYS[1:]:
            proposal, = offers(elapsed)
            record([(proposal, readiness)], s, memory, cfg)
            elapsed += delay
    assert memory.refusals and memory.refusal_streaks
    memory = Memory.from_dict(memory.to_dict())
    assert not offers(elapsed - 1)
    ready = offers(elapsed)
    assert ready and select(ready, s, memory, cfg) == (ready, [])
    assert not offers(elapsed, ready_bolts_on=False)
    assert "ready_bolts" not in memory.ext

    memory = Memory()
    elapsed = 0
    for delay in RETRY_DAYS[1:]:
        proposal, = offers(elapsed)
        record([(proposal, {"ok": False, "error": "the game refused the ready bolt pile"})], s, memory, cfg)
        elapsed += delay
    memory = Memory.from_dict(memory.to_dict())
    ready = offers(elapsed)
    allowed, held = select(ready, s, memory, cfg)
    assert ready and not allowed and held


if __name__ == "__main__":
    finish()
