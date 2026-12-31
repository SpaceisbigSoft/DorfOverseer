from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]

from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG, abs_tick, plan, record, refusal_key, select  # noqa: E402
from test_planner import fort  # noqa: E402


def home(piety=40, verticality=20, citizens=51):
    s = fort()
    s["dwarves"].update(total=citizens, adults=citizens)
    s["settings"]["traits"] = {"piety": piety, "verticality": verticality}
    s["projects"]["open"] = []
    s["locations"]["count"]["TEMPLE"] = 0
    s["locations"]["list"] = [loc for loc in s["locations"].get("list", []) if loc.get("type") != "TEMPLE"]
    s["shrines"] = {"home": {"elevation": 58, "project_id": 31}}
    return s


def projects(s, memory=None, cfg=PLANNER_CONFIG):
    return [p.action for p in plan(s, memory if memory is not None else Memory(), cfg)[0]
            if p.action.get("type") == "start_project" and p.action.get("kind") == "temple"
            and not p.action.get("profession")]


@test("Piety 40 begins with a small shrine at the first bedroom landing")
def _():
    placed = projects(home())
    assert len(placed) == 1 and placed[0].get("shrine_role") == "home", placed


@test("the ceremonial room needs Piety 60, Verticality 20 and 51 citizens")
def _():
    for piety, verticality, citizens in ((59, 20, 51), (60, 19, 51), (60, 20, 50), (60, 20, 51)):
        s = home(piety, verticality, citizens)
        s["shrines"]["home_shrine"] = True
        got = [a for a in projects(s) if a.get("shrine_role") == "ceremonial"]
        if (piety, verticality, citizens) == (60, 20, 51):
            assert len(got) == 1 and got[0]["size"] == "grand", got
        else:
            assert not got, got
    s = home(39)
    assert not [a for a in projects(s) if a.get("shrine_role")], s
    off = dict(PLANNER_CONFIG, shrine_on=False)
    assert all("shrine_role" not in a for a in projects(home(), cfg=off))
    old = home()
    old.pop("shrines")
    assert projects(old) == projects(home(), cfg=off)


@test("a successful prayer room spends the season even after memory reload")
def _():
    from planner_shrine import SEASON, record

    m = Memory()
    s = home()
    s["date"]["tick"] = SEASON - 1
    now = s["date"]["year"] * (SEASON * 4) + s["date"]["tick"]
    action = projects(s, m)[0]
    record(action, {"ok": True, "dry_run": True}, m, now)
    assert projects(s, m)
    record(action, {"ok": True, "project_id": 11}, m, now)
    m = Memory.from_dict(m.to_dict())
    assert not projects(s, m)
    s["date"]["tick"] += 1
    assert projects(s, m) and projects(s, m)[0]["shrine_season"]


@test("a refused landing shrine leaves room for an agreed temple until the retry is due")
def _():
    s, m = home(), Memory()
    s["petitions"] = {"pending": [], "agreed": [{"loc": "TEMPLE", "deity_hf": 535, "tier": 1, "days": 330}]}

    def selected_temples(state, memory, cfg=PLANNER_CONFIG):
        proposals, _ = plan(state, memory, cfg)
        allowed, held = select(proposals, state, memory, dict(cfg, max_actions_per_cycle=len(proposals)))
        return [p for p in allowed if p.action.get("type") == "start_project" and p.action.get("kind") == "temple"
                and not p.action.get("profession")], held

    before, held = selected_temples(s, m)
    assert len(before) == 1 and before[0].action.get("shrine_role") == "home", (before, held)
    shrine = before[0]
    reply = {"ok": False, "error": "the first bedroom landing cannot be reached"}
    key = refusal_key(shrine)
    record([(shrine, reply)], s, m)
    s["date"]["tick"] += m.refusals[key]["until"] - abs_tick(s)
    retry, held = selected_temples(s, m)
    assert [p.action for p in retry] == [shrine.action], (retry, held)
    # A second refusal keeps the shrine waiting beyond the normal build cooldown.
    record([(retry[0], reply)], s, m)
    until = m.refusals[key]["until"]
    assert abs_tick(s) < until
    m = Memory.from_dict(m.to_dict())
    assert m.refusals[key]["until"] == until
    s["date"]["tick"] += until - abs_tick(s) - 1

    off = dict(PLANNER_CONFIG, shrine_on=False)
    legacy = dict(s)
    legacy.pop("shrines")
    legacy_picks, _ = selected_temples(legacy, m, off)
    off_picks, held = selected_temples(s, m, off)
    assert len(off_picks) == 1 and off_picks[0].rule == "petition_build", (off_picks, held)
    petition = off_picks[0]
    assert petition.action["deity_hf"] == 535 and "shrine_season" not in petition.action
    assert [p.action for p in off_picks] == [p.action for p in legacy_picks]
    assert refusal_key(petition) != key and refusal_key(petition) not in m.refusals

    waiting, held = selected_temples(s, m)
    assert [p.rule for p in waiting] == ["petition_build"], (waiting, held)
    assert waiting[0].action == dict(petition.action, shrine_season=True)
    s["date"]["tick"] += 1
    due, held = selected_temples(s, m)
    assert [p.action for p in due] == [shrine.action], (due, held)


@test("a faster second bedroom project cannot take the first landing's shrine")
def _():
    need_lua()
    from embark_world import Embark
    e = Embark("flat")
    e.lua.execute("""
        local S = ...
        local first = {kind = 'bedrooms', phase = 'dig', z = 56, id = 3, stair = {x = 20, y = 30}}
        local second = {kind = 'bedrooms', phase = 'done', z = 55, id = 4, stair = {x = 21, y = 31}}
        assert(not S.home{list = {first, second}})
        first.phase = 'furnish'
        assert(S.home{list = {first, second}}.project_id == 3)
        local past = {kind = 'bedrooms', z = 56, landing = first.stair}
        assert(S.home{old_areas = {past}, list = {second}}.x == 20)
    """, e.mod("ai-shrine"))


@test("the bridge puts a small room on the home landing and a larger room beyond a turn")
def _():
    need_lua()
    from test_120_work_join import place, plain, ready_fort

    e = ready_fort()
    home_level = place(e, "bedrooms", rooms=4, room_size=3, floor=False)
    e.work()
    e.finish()
    e.inside(4, z=home_level["z"])
    builder = e.mod("ai-builder")
    dry = plain(e.act("start_project", kind="temple", size="shrine", shrine_role="home", shrine_width=3, dry_run=True))
    assert dry["ok"] and dry["dry_run"] and builder.load_projects().shrine_season is None, dry
    ward = place(e, "temple", size="shrine", shrine_role="home", shrine_width=3, shrine_season=True)
    assert ward["z"] == home_level["z"] and ward["summary"]["shrine_role"] == "home", ward
    room = next(p for p in builder.load_projects().list.values() if p.id == ward["project_id"])
    assert len(room.cells.zone) == 1 and room.cells.zone[1].text == "m{location=temple}(3x3)"
    retarget = e.call(builder.retarget_hall, room.id, {"profession": "FARMER"}, True)
    assert not retarget["ok"] and "keeps its purpose" in retarget["error"], retarget
    rejected = plain(e.act("start_project", kind="temple", size="grand", shrine_role="ceremonial"))
    assert not rejected["ok"] and "already started this season" in rejected["error"], rejected
    e.work()
    shrine = e.mod("ai-shrine")
    e.lua.execute("""
        local S, W = ...
        local sites, make = {buildings = {}}, W.building
        W.building = function(kind, x1, y1, x2, y2, z, f)
            local b = make(kind, x1, y1, x2, y2, z, f)
            if kind == 'Civzone' and f and f.text_:find('location=temple', 1, true) then
                b.location_id = 9000 + #sites.buildings
                sites.buildings[#sites.buildings + 1] = {id = b.location_id, flags = {},
                    getType = function() return 1 end, getContents = function() return {building_ids = {b.id}} end}
            end
            return b
        end
        S.dfhack = setmetatable({world = {getCurrentSite = function() return sites end}}, {__index = S.dfhack})
        S.df = setmetatable({abstract_building_type = {[1] = 'TEMPLE'}}, {__index = S.df})
    """, shrine, e.W)
    furnished = e.call(builder.furnish_project, room.id, True)
    assert furnished["ok"], furnished
    p = builder.load_projects()
    next(q for q in p.list.values() if q.id == room.id).phase = "dig"
    assert builder.save_projects(p)
    again = e.call(builder.furnish_project, room.id, True)
    assert again["ok"] and len(shrine.dfhack.world.getCurrentSite().buildings) == 1, again
    e.finish()
    place(e, "storage", piles=["stone"], room_size=7, max_elev=home_level["elevation"] - 1, floor=False)
    e.work()
    e.finish()
    e.W.tick(100800)
    original = shrine.df
    e.lua.execute("""
        local S, x, y, z = ...
        S.df = {global = {world = {buildings = {other = {ZONE_DINING_HALL =
            {{x1 = x, x2 = x, y1 = y, y2 = y, z = z}}}}}}}
    """, shrine, ward["stair"]["x"], ward["stair"]["y"], home_level["z"])
    blocked = plain(e.act("start_project", kind="temple", size="grand", shrine_role="ceremonial"))
    shrine.df = original
    assert not blocked["ok"] and "required landing" in blocked["error"], blocked
    data = builder.load_projects()
    e.lua.execute("""
        local d, x, y, z = ...
        d.list[#d.list+1] = {id = 987, kind = 'dining', phase = 'done', anchor = {x = x, y = y}, z = z,
            cells = {zone = {{x = 0, y = 0, text = 'd(3x3)'}}}}
    """, data, ward["stair"]["x"], ward["stair"]["y"], home_level["z"])
    assert builder.save_projects(data)
    blocked = plain(e.act("start_project", kind="temple", size="grand", shrine_role="ceremonial"))
    assert not blocked["ok"] and "required landing" in blocked["error"], blocked
    e.lua.execute("local d = ...; d.list[#d.list] = nil", data)
    assert builder.save_projects(data)
    grand = place(e, "temple", size="grand", shrine_role="ceremonial", shrine_season=True)
    assert grand["z"] != home_level["z"] and grand["summary"]["shrine_role"] == "ceremonial", grand
    hall = next(p for p in builder.load_projects().list.values() if p.id == grand["project_id"])
    assert len({x.x for x in hall.links.values()}) > 1 and len({x.y for x in hall.links.values()}) > 1
    assert len(hall.cells.zone) == 1
    assert not e.errors, e.errors


if __name__ == "__main__":
    finish()
