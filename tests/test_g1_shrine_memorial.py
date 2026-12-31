"""Exercise the shared bedroom landing through the shrine and slab bridge actions."""
from harness import finish, need_lua, test

from embark_world import plain
from planner import Memory, PLANNER_CONFIG, plan
from planner_shrine import SEASON, record
from test_120_shrine import home
from test_120_work_join import place, ready_fort
from test_planner import settled_fort


SHRINE = {"kind": "temple", "size": "shrine", "shrine_role": "home", "shrine_width": 3, "shrine_season": True}
ROW = {"max": 1, "memorial_row": {"piety": True, "military": False}}


def landing():
    e = ready_fort()
    first = place(e, "bedrooms", rooms=4, room_size=3, floor=False)
    e.work()
    e.finish()
    e.inside(4, z=first["z"])
    x, y = first["stair"]["x"], first["stair"]["y"]
    z = first["z"]
    contested, earlier = (x + 6, y, z), (x + 1, y + 10, z)
    lane = [(x + i, y, z) for i in range(6)]
    for a, b in [(x + 6, y), (x + 5, y - 1), (x + 5, y + 1)]:
        e.W.set(a, b, z, "FLOOR", e.table({"hidden": False}))
    for j in range(1, 16):
        e.W.set(x - 1, y + j, z, "FLOOR", e.table({"hidden": False}))
    for i in range(-2, 5):
        e.W.set(x + i, y + 9, z, "FLOOR", e.table({"hidden": False}))
    e.W.set(*earlier, "FLOOR", e.table({"hidden": False}))
    e.W.set(x + 3, y + 10, z, "FLOOR", e.table({"hidden": False}))
    for a in range(x - 1, x + 2):
        for b in range(y + 13, y + 16):
            e.W.set(a, b, z, "FLOOR", e.table({"hidden": False}))
    e.lua.execute(r"""
        local W, B, x, y, z = ...
        local area = {x1=x-2,y1=y-1,x2=x+6,y2=y+11,z=z}
        local d = B.load_projects()
        d.list[#d.list+1] = {id=d.next_id, kind='tombs', phase='done', z=z, area=area,
                             anchor={x=x,y=y}, stair={x=x,y=y},
                             summary={memorial_recesses={{x=1,y=10},{x=6,y=0},{x=3,y=10}}}}
        d.next_id = d.next_id + 1
        assert(B.save_projects(d))
        W.building('Civzone', x-1,y+13,x+1,y+15,z,{type=df.civzone_type.MeetingHall})

        -- The fake already models tile occupancy and walk groups. Supply the
        -- slab vector and construction adapter it does not have.
        local other, items = df.global.world.buildings.other, df.global.world.items.other
        other.SLAB, items.SLAB = {}, {}
        local figures, units, incidents = {}, {}, {}
        local unit_find = df.unit.find
        df.unit.find = function(id) return units[id] or unit_find(id) end
        dfhack.units.isGhost = function() return false end
        df.historical_figure.find = function(id) return figures[id] end
        df.incident = {find = function(id) return incidents[id] end}
        W.memorial = function(hf, held)
            local id = 9000 + hf
            local u = {id=id, hist_figure_id=hf, race=df.global.plotinfo.race_id, civ_id=df.global.plotinfo.civ_id,
                       counters={death_id=hf}, military={squad_id=-1}}
            units[id], figures[hf] = u, {unit_id=id,entity_links={}}
            incidents[hf] = {victim=id,event_year=250,event_time=hf}
            local it = {id=id,topic=hf,engraving_type=df.slab_engraving_type.Memorial,flags={in_job=held},
                        pos={x=x-1,y=y+2,z=z}}
            items.SLAB[#items.SLAB+1] = it
            return it
        end
        dfhack.buildings.checkFreeTiles = function(p) return dfhack.buildings.findAtTile(p) == nil end
        dfhack.buildings.constructBuilding = function(spec)
            local p, it = spec.pos, spec.items[1]
            assert(spec.type == df.building_type.Slab and dfhack.buildings.findAtTile(p) == nil)
            local site = W.building('Slab',p.x,p.y,p.x,p.y,p.z,{built_=false})
            site.contained_items:insert('#', {item=it})
            other.SLAB[#other.SLAB+1] = site
            it.flags.in_job = true
            return site
        end
    """, e.W, e.mod("ai-builder"), x, y, z)
    old = e.W.memorial(10, True)
    e.W.memorial(20, False)
    return e, contested, earlier, lane, old


def report(e, section):
    return e.call(e.mod("ai-bridge").SECTIONS[section])[0]


def project(e, id_):
    return next(plain(p) for p in e.mod("ai-builder").load_projects().list.values() if p.id == id_)


def reload_readers(e):
    for module in ("ai-memorial-row", "ai-builder", "ai-shrine"):
        e.W.loaded[module] = None


def built(e, xyz):
    return e.g.dfhack.buildings.findAtTile(e.table(dict(zip(("x", "y", "z"), xyz))))


def spot(reply):
    assert reply["ok"] and len(reply["placed"]) == 1, reply
    p = reply["placed"][0]
    return p["hf"], (p["x"], p["y"], p["elevation"])


def start_shrine(e):
    before = plain(e.mod("ai-builder").load_projects())
    preview = e.act("start_project", **SHRINE, dry_run=True)
    assert preview["ok"] and preview["new_corridor"] == 1 and preview["corridor"] == 7, preview
    assert plain(e.mod("ai-builder").load_projects()) == before
    assert report(e, "shrines").get("season") is None
    started = e.act("start_project", **SHRINE)
    assert started["ok"] and started["anchor"] == preview["anchor"], started
    assert report(e, "shrines")["home_shrine"]
    return started


def finish_shrine(e, started):
    shrine = e.mod("ai-shrine")
    e.lua.execute("""
        local S, W = ...
        local site, build = {buildings = {}}, W.building
        W.building = function(kind, x1, y1, x2, y2, z, f)
            local b = build(kind, x1, y1, x2, y2, z, f)
            if kind == 'Civzone' and f and f.text_:find('location=temple', 1, true) then
                b.location_id = b.id + 9000
                table.insert(site.buildings, {id=b.location_id, flags={}, getType=function() return 1 end,
                    getContents=function() return {building_ids={b.id}} end})
            end
            return b
        end
        S.dfhack = setmetatable({world = {getCurrentSite = function() return site end}}, {__index = S.dfhack})
        S.df = setmetatable({abstract_building_type = {[1] = 'TEMPLE'}}, {__index = S.df})
    """, shrine, e.W)
    e.work()
    command = e.call(e.mod("ai-builder").furnish_project, started["project_id"], True)
    assert command["ok"], command
    e.finish()
    assert report(e, "shrines")["home_shrine"]


@test("G1 shrine first: its pending approach must keep an older slab reservation and exclude the competing slab")
def _():
    need_lua()
    e, contested, earlier, lane, old = landing()
    assert report(e, "memorial_rows") == {"recesses_planned": 3, "free_tombs": 0}
    started = start_shrine(e)
    p = project(e, started["project_id"])
    x, y, z = contested
    assert p["phase"] == "dig" and p["anchor"] == {"x": x + 1, "y": y}
    assert len(p["links"]) == 1 and len(p["shrine_walk"]) == 6
    assert {"x": -1, "y": 0} in p["shrine_walk"]
    assert e.W.peek(x, y, z).shape == "FLOOR" and all(built(e, pt) is None for pt in lane)
    assert built(e, earlier) is None and old.flags.in_job is True
    reload_readers(e)
    assert project(e, p["id"]) == p
    dry = e.act("place_slabs", **ROW, dry_run=True)
    assert dry["ok"] and built(e, contested) is None and built(e, earlier) is None
    answer = e.act("place_slabs", **ROW)
    assert len(e.g.df["global"].world.manager_orders.all) == 0
    if not answer["ok"]:
        again = e.act("place_slabs", **ROW)
        assert not again["ok"] and again["error"] == answer["error"], (answer, again)
        assert built(e, contested) is None and built(e, earlier) is None
    else:
        hf, where = spot(answer)
        assert hf == 20 and where != earlier
        assert where != contested, f"slab {hf} at {where} on the pending shrine approach to {p['anchor']}"


@test("G1 memorial first: shrine must choose another approach or refuse consistently")
def _():
    need_lua()
    e, contested, earlier, lane, _ = landing()
    preview = e.act("start_project", **SHRINE, dry_run=True)
    assert preview["ok"] and preview["anchor"] == {"x": contested[0] + 1, "y": contested[1]}, preview
    assert spot(e.act("place_slabs", **ROW)) == (20, contested)
    prior = built(e, contested).id
    retry = e.act("start_project", **SHRINE, dry_run=True)
    assert report(e, "shrines").get("season") is None and built(e, contested).id == prior
    answer = e.act("start_project", **SHRINE)
    assert built(e, contested).id == prior and built(e, earlier) is None
    assert all(built(e, pt) is None for pt in lane)
    if not answer["ok"]:
        again = e.act("start_project", **SHRINE)
        assert not retry["ok"] and retry["error"] == answer["error"], (retry, answer)
        assert not again["ok"] and again["error"] == answer["error"], (answer, again)
        assert report(e, "shrines").get("season") is None
    else:
        assert retry["ok"] and retry["anchor"] == answer["anchor"], (retry, answer)
        assert answer["anchor"] != preview["anchor"], f"shrine kept its approach across slab {prior} at {contested}"
        finish_shrine(e, answer)
        room = (answer["anchor"]["x"] + 1, answer["anchor"]["y"], answer["z"])
        assert e.W.group(*lane[0]) == e.W.group(*room) != 0


@test("G1 furnished shrine: the clear approach survives legacy slab fallback and older slab placement after reload")
def _():
    need_lua()
    e, contested, earlier, lane, old = landing()
    started = start_shrine(e)
    finish_shrine(e, started)
    p = project(e, started["project_id"])
    x, y, z = contested
    assert e.W.group(*lane[0]) == e.W.group(x + 2, y, z) != 0
    hf, where = spot(e.act("place_slabs", **ROW))
    assert hf == 20 and where not in {earlier, contested, *lane}
    old.flags.in_job = False
    # Clear the decoded Lua readers. The new reads use the same saved projects and game map.
    # The furnished shrine report has a fake site object on its module.
    e.W.loaded["ai-memorial-row"] = None
    e.W.loaded["ai-builder"] = None
    assert report(e, "memorial_rows")["recesses_planned"] == 3
    assert project(e, p["id"]) == p
    assert spot(e.act("place_slabs", **ROW)) == (10, earlier)
    assert all(built(e, pt) is None for pt in [*lane, contested, (x + 1, y, z)])
    assert e.W.group(*lane[0]) == e.W.group(x + 2, y, z) != 0
    assert len(e.g.df["global"].world.manager_orders.all) == 0
    assert not e.errors, e.errors


@test("G1 a slab at the only safe shrine approach gives the same dry and live refusal")
def _():
    need_lua()
    e, contested, _, lane, _ = landing()
    x, y, z = lane[0]
    for dx, dy in [(-6, 0), (0, -2), (0, 2)]:
        e.W.set(x + dx, y + dy, z, "WALL", e.table({"aq": True}))
    preview = e.act("start_project", **SHRINE, dry_run=True)
    assert preview["ok"] and preview["anchor"] == {"x": contested[0] + 1, "y": y}, preview
    assert spot(e.act("place_slabs", **ROW)) == (20, contested)
    before = plain(e.mod("ai-builder").load_projects())
    failures = [e.act("start_project", **SHRINE, dry_run=dry) for dry in (True, False, False)]
    assert all(not r["ok"] and "clear approach" in r["error"] for r in failures), failures
    assert len({r["error"] for r in failures}) == 1
    assert plain(e.mod("ai-builder").load_projects()) == before
    assert built(e, contested) is not None and all(built(e, pt) is None for pt in lane)


@test("G1 older pending shrines with their original sparse links protect the reused floor after reload")
def _():
    need_lua()
    e, contested, earlier, _, _ = landing()
    started = start_shrine(e)
    builder = e.mod("ai-builder")
    d = builder.load_projects()
    p = next(p for p in d.list.values() if p.id == started["project_id"])
    p.shrine_walk = None
    assert len(p.links) == 1 and builder.save_projects(d)
    reload_readers(e)
    assert report(e, "shrines")["home_shrine"]
    assert project(e, p.id).get("shrine_walk") is None
    hf, where = spot(e.act("place_slabs", **ROW))
    assert hf == 20 and where not in {contested, earlier}
    assert built(e, contested) is None and built(e, earlier) is None


def relevant(state, memory=None, cfg=PLANNER_CONFIG):
    proposals = plan(state, memory if memory is not None else Memory(), cfg)[0]
    return [p.action for p in proposals if p.action["type"] in {
        "place_slabs", "engrave_memorials", "entomb_dead",
    } or (p.action["type"] == "start_project" and p.action.get("kind") in {"temple", "memorial"})]


def state_for(e, citizens=50):
    state = home(60, 20, citizens)
    for section in ("shrines", "memorial_rows"):
        state[section] = report(e, section)
    state["supplies"]["memorial_slabs"] = 1
    state["dead"]["ghosts"] = 0
    return state


@test("G1 eight seasons: 40/60 citizens cross the 50-citizen ceremonial threshold while the slab offer stays steady")
def _():
    need_lua()
    e, *_ = landing()
    finish_shrine(e, start_shrine(e))
    memories = Memory(), Memory()
    offers, slabs = [], []
    for index in range(8):
        if index == 4:
            memories = tuple(Memory.from_dict(m.to_dict()) for m in memories)
        state = state_for(e, 40 if index % 2 == 0 else 60)
        state["date"].update(year=250 + index // 4, tick=(index % 4) * SEASON)
        first, second = (relevant(state, m) for m in memories)
        ceremonial = [a for a in first if a.get("shrine_role") == "ceremonial"]
        assert first == second, (index, first, second)
        offers.append(bool(ceremonial))
        slabs.append(next(a for a in first if a["type"] == "place_slabs"))
        if ceremonial:
            assert ceremonial[0]["shrine_season"]
            now = state["date"]["year"] * SEASON * 4 + state["date"]["tick"]
            accepted = Memory.from_dict(memories[1].to_dict())
            record(ceremonial[0], {"ok": True, "project_id": 987}, accepted, now)
            accepted = Memory.from_dict(accepted.to_dict())
            assert all(a.get("shrine_role") != "ceremonial" for a in relevant(state, accepted))
    assert offers == [False, True] * 4
    assert slabs == [{"type": "place_slabs", **ROW}] * 8


@test("G1 switches and missing reports keep the other feature and the old placement available")
def _():
    need_lua()
    e, contested, earlier, _, _ = landing()
    state = state_for(e)
    state["dead"].update(memorials_wanted=2, unreachable_dead=2)
    state["buildings"].setdefault("workshops", {})["Masons"] = 1
    state["supplies"]["slabs"] = 2
    on = relevant(state)
    mem_off = relevant(state, cfg=dict(PLANNER_CONFIG, memorial_row_on=False))
    shrine_off = relevant(state, cfg=dict(PLANNER_CONFIG, shrine_on=False))
    assert [a for a in on if a.get("shrine_role")] == [a for a in mem_off if a.get("shrine_role")]
    assert [a for a in on if a["type"] == "place_slabs"] == [a for a in shrine_off if a["type"] == "place_slabs"]
    orders = [a for a in on if a["type"] == "engrave_memorials"]
    assert orders and orders == [a for a in mem_off if a["type"] == "engrave_memorials"]
    assert orders == [a for a in shrine_off if a["type"] == "engrave_memorials"]
    for missing in ("shrines", "memorial_rows"):
        old = dict(state)
        old.pop(missing)
        expected = shrine_off if missing == "shrines" else mem_off
        assert relevant(old) == expected
    empty = dict(state, shrines={}, memorial_rows={})
    assert relevant(empty) == relevant(state, cfg=dict(PLANNER_CONFIG, shrine_on=False, memorial_row_on=False))
    legacy = next(a for a in mem_off if a["type"] == "place_slabs")
    it = e.g.df["global"].world["items"].other.SLAB[2]
    pos = it.pos
    it.pos = e.table({"x": 40, "y": 40, "z": contested[2]})
    isolated = e.act("place_slabs", max=legacy["max"])
    assert not isolated["ok"] and "carried to" in isolated["error"], isolated
    it.pos = pos
    hf, where = spot(e.act("place_slabs", max=legacy["max"]))
    assert hf == 20 and where not in {earlier, contested}
    assert len(e.g.df["global"].world.manager_orders.all) == 0


@test("G1 the separate one-per-season memorial hall rule still holds with shrine and named slabs enabled")
def _():
    need_lua()
    e, *_ = landing()
    finish_shrine(e, start_shrine(e))
    state = settled_fort()
    state.update({name: report(e, name) for name in ("shrines", "memorial_rows")})
    state["settings"]["traits"] = {"piety": 40}
    state["locations"]["count"]["TEMPLE"] = 1
    state["supplies"]["memorial_slabs"] = 1
    state["dead"]["ghosts"] = 0
    memory = Memory(culture={"beasts_slain": ["Shulmik the Jackalowls", "Thomo the Waters of Mining"],
                             "memorials_built": ["Shulmik the Jackalowls"]})
    state["date"].update(year=250, tick=SEASON - 1)
    memory.last_memorial_tick = 250 * 4 * SEASON
    for tick, due in [(SEASON - 1, False), (SEASON, True)]:
        state["date"]["tick"] = tick
        for cfg in (PLANNER_CONFIG, dict(PLANNER_CONFIG, shrine_on=False, memorial_row_on=False)):
            actions = relevant(state, Memory.from_dict(memory.to_dict()), cfg)
            assert any(a.get("kind") == "memorial" for a in actions) is due, (tick, actions)
    assert len(e.g.df["global"].world.manager_orders.all) == 0


if __name__ == "__main__":
    finish()
