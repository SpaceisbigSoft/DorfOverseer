"""Exact petition zones keep the identity of their own placement across a retry."""

from pathlib import Path

from harness import finish, need_lua, test


def retry_zone(reassigned, legacy=False):
    need_lua()
    from lupa.lua53 import LuaRuntime

    source = Path(__file__).resolve().parents[1] / 'lua' / 'ai-builder-projects-finish.lua'
    LuaRuntime().execute(r"""
        local source, reassigned, legacy = ...
        local stored = {id=1, kind='temple', phase='dig', z=5, params={prayer_exact=true,religion=71}}
        local df = {global = {building_next_id=90}, abstract_building_type = {[1]='TEMPLE'},
            religious_practice_type = {[0]='ANY', [1]='RELIGION_ENID', RELIGION_ENID=1}}
        local zones, placed, unreadable = {}, 0, false
        local site = {buildings={}, next_building_id=100}
        local locations = site.buildings
        local function add_zone()
            local loc = {id=site.next_building_id, getType=function() return 1 end, deity_type=0, deity_data={}}
            site.next_building_id = loc.id + 1
            local zone = {id=df.global.building_next_id, location_id=loc.id}
            df.global.building_next_id = zone.id + 1
            table.insert(zones, 1, zone)
            table.insert(locations, loc)
            return loc
        end
        local dfhack = {world={getCurrentSite=function() return site end},
            buildings={findCivzonesAt=function()
                if unreadable then error('location reader unavailable') end
                return zones
            end}}
        local function copy(v)
            if type(v) ~= 'table' then return v end
            local out = {}
            for k, x in pairs(v) do out[k] = copy(x) end
            return out
        end
        local function load_part()
            local E = setmetatable({df=df,dfhack=dfhack}, {__index=_G})
            assert(load(source, 'projects-finish', 't', E))()
            E.reqscript = function(name)
                if name == 'ai-shrine' then
                    return {dedicated=function(loc, pr) return loc.deity_data.Religion == pr.religion end}
                end
                return {keep_off=function(cells) return cells end}
            end
            E.elevation_offset=function() return 0 end
            E.now_tick=function() return 1 end
            E.load_projects=function() return {list={copy(stored)}} end
            E.save_projects=function(d) stored=copy(d.list[1]); return true end
            E.dig_progress=function() return {dug=1,total=1} end
            E.rock_left=function() return 0 end
            E.stage_handover=function() end
            E.layouts={tiles_from_dig=function() return {} end}
            E.anchor_of=function() return {x=10,y=10} end
            E.cells_of=function(_, mode) return mode=='zone' and {{x=1,y=1,text='m{location=temple}'}} or {} end
            E.quickfort_apply=function(mode)
                assert(mode=='zone')
                placed = placed + 1
                add_zone()
                unreadable = true
                return {zone_designated={value=1}}
            end
            return E
        end
        local first = load_part().furnish_project(1, true)
        assert(first.retry and placed==1 and not stored.petition_location)
        local ours, original_zone = locations[1], zones[1]
        local foreign = add_zone()
        if reassigned then original_zone.location_id = foreign.id end
        if legacy then
            stored.petition_location = ours.id
            stored.petition_zone_ids, stored.petition_location_ids = nil, nil
        end
        unreadable = false
        local second = load_part().furnish_project(1, true)
        assert(placed==1 and foreign.deity_type==0)
        if reassigned then
            assert(second.retry and not stored.petition_location and ours.deity_type==0)
        else
            assert(second.ok and second.placed.dedicated==ours.id, second.error)
            assert(ours.deity_data.Religion==71 and stored.petition_location==ours.id and stored.phase=='furnish')
        end
    """, source.read_text(encoding='utf-8'), reassigned, legacy)


@test('exact petition dedication recovers its own zone after a failed readback and reload')
def _():
    retry_zone(False)
    retry_zone(False, legacy=True)


@test('a player temple cannot inherit petition ownership by taking over the new zone')
def _():
    retry_zone(True)


if __name__ == '__main__':
    finish()
