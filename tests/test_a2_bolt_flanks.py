"""Ready bolts try reserve sources at the other flank and engine."""

from pathlib import Path

from harness import finish, need_lua, test


@test('ready bolts try the other flank and the next engine when only those have a source')
def _():
    need_lua()
    from lupa.lua53 import LuaRuntime

    source = Path(__file__).resolve().parents[1] / 'lua' / 'ai-ready-bolts.lua'
    LuaRuntime().execute(r"""
        local E = setmetatable({}, {__index=_G})
        assert(load(..., 'ready-bolts', 't', E))()
        local engines = {{id=1, centerx=10, centery=10, z=3, resting_orientation=1},
                         {id=2, centerx=16, centery=10, z=3, resting_orientation=1}}
        local pile = {id=5, z=3, settings={flags={ammo=true}}, getType=function() return 9 end}
        local defs = {
            ['ai-fire-deck']={bolt_approach=function() return function() return true end, {x=18,y=10,z=4},{z=3} end},
            ['ai-thrower-feed']={GAME={engines=function() return engines end, engine=function(id) return engines[id] end}},
            ['ai-defence-works']={GAME={build=function(_, dry) assert(dry); return true end}},
            ['ai-builder']={tile_info=function() return {shape='FLOOR',outside=false} end,
                wagon_way_at=function() return false end,tile_taken=function() return false end},
            ['ai-dry-front-claims']={blocker=function() end},
        }
        E.reqscript = function(n) return assert(defs[n], n) end
        E.df = {building_type={Stockpile=9},siegeengine_orientation={[1]='East'},
            global={world={buildings={other={STOCKPILE={pile}}}}}}
        E.dfhack = {maps={canWalkBetween=function() return true end}, buildings={findAtTile=function() end}}
        E.xyz2pos=function() return {} end
        E.GAME.on=function() return true end
        E.GAME.calm=E.GAME.on
        E.GAME.load=function() return {} end

        pile.x1,pile.x2,pile.y1,pile.y2 = 7,7,16,16
        local other = E.step(true)
        assert(other.ok and other.pos.x==7 and other.pos.y==11 and other.source==5, other.error)

        pile.x1,pile.x2,pile.y1,pile.y2 = 14,14,9,9
        local next_engine = E.step(true)
        assert(next_engine.ok and next_engine.pos.x==13 and next_engine.pos.y==9 and next_engine.source==5, next_engine.error)
    """, source.read_text(encoding='utf-8'))


if __name__ == '__main__':
    finish()
