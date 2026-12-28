"""(0.110 6.3) Halls worth visiting: one hall in hand, its crew, the heap of marks dropped, temples without digging.

    python tests/test_110_halls_show.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, have_lua, make_test, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal  # noqa: E402
from features import f_showhalls as F, f_smooth  # noqa: E402

DAY = 1200


def hall(zone, kind, value=200, **kw):
    return dict({"zone": zone, "kind": kind, "value": value, "area": 80, "tiles": 120, "smooth": 0, "to_engrave": 120, "engraved": 0,
                 "waiting": 0, "rough": 120, "plain": 0, "statues": 1, "days": 0}, **kw)


# run200's fort: three taverns, three temples, 31 workers, 2,902 tiles set aside
def state(day=300, rows=None, **kw):
    rows = rows if rows is not None else [hall(83, "tavern", 144), hall(343, "tavern", 205), hall(933, "tavern", 741),
                                          hall(13, "temple", 279), hall(721, "temple", 193), hall(179, "dining", 342)]
    return dict({"date": {"year": 258, "tick": day * DAY}, "dwarves": {"total": 105}, "labor": {"adults": 31}, "civ_alert": False,
                 "stocks": {"drink": 1368, "prepared_meals": 1245}, "show_halls": {"halls": rows, "unread": 0, "crew": []},
                 "supplies": {"statues": 2}, "orders": [], "projects": {"max_open": 4, "open": []}, "_errors": {}}, **kw)


def ctx(memory, **kw):
    return NS(memory=memory, cfg=dict(PLANNER_CONFIG, **kw), traits={}, citizens=105, rules={}, now=0)


def mem():
    m = Memory()
    m.ext["showhalls"] = {}
    return m


def rules(s, m, **kw):
    ps, notes = [], []
    F.work_rule(s, ctx(m, **kw), ps, notes)
    return {p.rule: p.action for p in ps}


@test("the best tavern first, then the temple, then the dining hall; one hall at a time")
def _():
    m, s = mem(), state()
    assert [h["zone"] for h in F.ranked(F.halls(s))] == [933, 13, 179, 343, 721, 83]
    F.note(s, m, PLANNER_CONFIG)
    r = rules(s, m)
    assert r["showhalls_work"] == {"type": "hall_work", "zone_id": 933, "step": "smooth"} and r["showhalls_crew"]["want"] == 2, r
    ps = [Proposal("polish", {"type": "polish"}, "", 7)]
    F.polish_filter(s, ctx(m), ps, [])
    assert not ps


@test("smooth, wait, engrave, statues, worth enough: then the next hall")
def _():
    m, s = mem(), state()
    F.note(s, m, PLANNER_CONFIG)
    h = s["show_halls"]["halls"][2]
    h.update(rough=0, waiting=120)
    assert "showhalls_work" not in rules(s, m)
    h.update(waiting=0, smooth=120, plain=120)
    assert rules(s, m)["showhalls_work"]["step"] == "engrave"
    h.update(plain=0, engraved=120, value=1700)
    s["show_halls"]["crew"] = [{"id": 1}]
    r = rules(s, m)
    assert r["showhalls_statue"]["what"] == "statue" and r["showhalls_release"]["want"] == 0 and "showhalls_crew" not in r, r
    s["supplies"]["statues"] = 0
    assert rules(s, m)["showhalls_statue"]["recipe"] == "stone_statue"
    h.update(value=2100)                 # (0.118 s1: a hall whose rock is done holds no place: test_118s_halls_beside)
    F.note(s, m, PLANNER_CONFIG)
    assert m.ext["showhalls"]["zone"] == 13 and m.ext["showhalls"]["done"] == {"933": 2100}
    line = F._journal(s, m)
    assert line[0]["what"] == "finished" and line[0]["value"] == 2100 and not F._journal(s, m)


@test("a hall nobody gets on with rests after 28 days, an alarm aside, and comes back; what is all done ends the work")
def _():
    m = mem()
    F.note(state(0), m, PLANNER_CONFIG)
    for d in range(1, 28):
        F.note(state(d), m, PLANNER_CONFIG)
    assert m.ext["showhalls"]["zone"] == 933
    F.note(state(27, civ_alert=True), m, PLANNER_CONFIG)
    F.note(state(54), m, PLANNER_CONFIG)
    assert m.ext["showhalls"]["zone"] == 933, "the alarm's days do not count"
    F.note(state(55), m, PLANNER_CONFIG)
    assert m.ext["showhalls"]["zone"] == 13 and "933" in m.ext["showhalls"]["rest"]
    done = [hall(5, "tavern", 2500, rough=0, smooth=120, engraved=120)]
    m = mem()
    F.note(state(1, done), m, PLANNER_CONFIG)
    assert "zone" not in m.ext["showhalls"] and not rules(state(1, done), m)


@test("no crew with few workers, short drink or an alarm; a crew there then goes; off: let go")
def _():
    for kw in ({"labor": {"adults": 11}}, {"stocks": {"drink": 20, "prepared_meals": 1245}}, {"civ_alert": True}):
        m, s = mem(), state(**kw)
        s["show_halls"]["crew"] = [{"id": 1}]
        F.note(state(), m, PLANNER_CONFIG)
        r = rules(s, m)
        assert "showhalls_crew" not in r and r["showhalls_release"] == {"type": "hall_crew", "want": 0, "done": False}, (kw, r)
    s = state()
    s["show_halls"].update(at=933, crew=[{"id": 1}])
    ps = []
    F._off(s, ctx(mem()), ps, [])
    assert ps[0].action == {"type": "hall_crew", "want": 0, "done": True}


@test("a hall in hand: what lies aside of the halls is dropped, the marks kept to it and 40 more; none in hand, or off: as before")
def _():
    m, s = mem(), state(smoothing={"mode": True, "open": 98, "later": 2902, "ready": 2902, "halls": 410, "good": 640})
    F.note(s, m, PLANNER_CONFIG)
    s["show_halls"]["halls"][2].update(rough=0, waiting=90)
    ps = []
    f_smooth.tidy_rule(s, ctx(m, finished_on=False), ps, [])
    assert ps[0].action == {"type": "smooth_tidy", "cap": 130, "forget": True} and "410" in ps[0].reason, ps[0].action
    for mm, kw in ((m, {"showhalls_on": False}), (mem(), {})):      # (a finished tavern alone is no reason to forget a bedroom)
        ps = []
        f_smooth.tidy_rule(s, ctx(mm, finished_on=False, **kw), ps, [])
        assert not ps


def temples(n):
    return {"locations": {"list": [{"id": i, "type": "TEMPLE", "any_deity": True} for i in range(n)]}}


def full():
    return {"max_open": 4, "open": [{"id": i, "kind": "dining", "phase": "dig"} for i in range(4)]}


def shrine(**kw):
    return Proposal("homes_temple", dict({"type": "start_project", "kind": "temple", "size": "shrine", "by_need": "prayer"}, **kw), "9 pray to X", 5)


@test("a shrine asked for with the slots full: a spare temple is given to that god; with none to spare, urgent after 45 days")
def _():
    m, s, ps = mem(), state(projects=full(), **temples(2)), [shrine(deity_hf=538)]
    F.temple_rule(s, ctx(m), ps, [])
    assert ps[0].action == {"type": "dedicate_spare", "deity_hf": 538} and ps[0].rule == "showhalls_temple"
    m = mem()
    for d, urgent in ((0, False), (30, False), (46, True)):
        ps = [shrine(deity_hf=538)]
        F.temple_rule(state(d, projects=full(), **temples(1)), ctx(m), ps, [])
        assert ps[0].action["type"] == "start_project" and bool(ps[0].action.get("urgent")) is urgent, d
    ps = [shrine(deity_hf=538)]
    F.temple_rule(state(50, **temples(1)), ctx(m), ps, [])
    assert not ps[0].action.get("urgent"), "a slot is free: as ever"


@test("a petition's temple agreed to: given one of the spare ones, not the last")
def _():
    wish = {"petitions": {"agreed": [{"loc": "TEMPLE", "deity_hf": 535, "deity": "Stodir", "tier": 1}]}}
    ps = []
    F.temple_rule(state(**wish, **temples(3)), ctx(mem()), ps, [])
    assert ps[0].action == {"type": "dedicate_spare", "deity_hf": 535}
    ps = []
    F.temple_rule(state(**wish, **temples(1)), ctx(mem()), ps, [])
    assert not ps


@test("an artifact given up says why, though the assignment is gone by then (8 of 18 on 24 Dec said nothing)")
def _():
    from features import f_artifacts as A
    m = Memory()
    row = {"item_id": 7, "mine": True, "state": "loose", "assigned": 9, "assigned_by_ai": True, "name": "Blanchnarrow"}
    m.ext["artifacts"] = {"job": {"item": 7, "b": 9, "at": 0, "wu": 0.0, "name": "Blanchnarrow"}}
    s = {"date": {"year": 0, "tick": 30 * DAY}, "civ_alert": False, "unattended": {"now": 1}, "artifacts": {"read_at": 30 * DAY, "artifacts": [row]}}
    import planner_switch
    keep, planner_switch.wall_now = planner_switch.wall_now, lambda s: 10.0 ** 6
    try:
        A.note_cycle(s, m, PLANNER_CONFIG)
        assert m.ext["artifacts"]["job"]["do"] == "unshow"
        A.record({"type": "unshow_artifact", "item_id": 7, "building_id": 9}, {"ok": True}, m, 30 * DAY)
        row.update(assigned=None, assigned_by_ai=None)
        s["date"]["tick"] = s["artifacts"]["read_at"] = 31 * DAY
        A.note_cycle(s, m, PLANNER_CONFIG)
    finally:
        planner_switch.wall_now = keep
    line = [e for e in m.ext["artifacts"]["say"] if e["what"] == "given up"][0]
    assert line["why_not"] == ["no_job"], line


@test("the effects file reads the reports it is given, whatever is missing")
def _():
    from effects import halls_show as E
    a = {"type": "hall_work", "zone_id": 933, "step": "smooth"}
    b, n = state(), state()
    chk = {e["action"]: e["check"] for e in E.EFFECTS}
    assert chk["hall_work"](b, n, a, {}) is False
    n["show_halls"]["halls"][2]["smooth"] = 30
    assert chk["hall_work"](b, n, a, {}) is True and chk["hall_work"]({}, n, a, {}) is None and chk["hall_work"](None, None, a, None) is None
    assert E.MEASURES[0]["read"](b) == 741 and all(x["read"]({}) is None and x["read"]({"show_halls": None}) is None for x in E.MEASURES)
    assert E.SWITCH in PLANNER_CONFIG


# --- the game's side ---------------------------------------------------------------------------

FAKE = r"""
local src, dsrc, ssrc, usrc = ...
local function enum(l) local e = {} for i, n in ipairs(l) do e[i - 1] = n; e[n] = i - 1 end return e end
local W = {tick = 1000 * 1200, sites = {}, jobs = {}, later = {}, engr = {}, tiles = {}, marked = {}, zones = {}, units = {}, detailed = 0}
local E = {}
for k, v in pairs(_G) do E[k] = v end
E.df = {civzone_type = {}, building = {find = function(id) return W.zones[id] end},
  unit_labor = enum({'MINE', 'STONECUTTER', 'ENGRAVER', 'BREWER', 'PLANT', 'COOK', 'HAUL_STONE', 'CARPENTER'}),
  job_skill = {DETAILSTONE = 1}, job_type = {}, abstract_building_type = enum({'INN_TAVERN', 'TEMPLE'}),
  religious_practice_type = {[-1] = 'NONE', [0] = 'WORSHIP_HFID', [1] = 'RELIGION_ENID', WORSHIP_HFID = 0, RELIGION_ENID = 1},
  historical_figure = {find = function(id) return id == 535 and {} or nil end}, historical_entity = {find = function() end},
  global = {plotinfo = {labor_info = {work_details = {}}}}}
E.df.unit_labor.STONECUTTER, E.df.unit_labor.ENGRAVER = 1, 2
local AUTO = {[0] = true, true, true, true, true, true, true}
E.dfhack = {df2utf = tostring, units = {isActive = function(u) return not u.dead end, isDead = function(u) return u.dead == true end, isAdult = function() return true end, isSane = function() return true end,
    getNoblePositions = function(u) return u.noble and {1} or {} end, getNominalSkill = function(u) return u.skill or 0 end,
    setAutomaticProfessions = function(u) W.detailed = W.detailed + 1; for l, on in pairs(u.details) do u.status.labors[l] = on end end}}
E.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
local mods = {}
mods['ai-util'] = {site_get = function(k, d) return W.sites[k] or d end, site_put = function(k, v) W.sites[k] = v return true end,
  abs_tick = function() return W.tick end, citizens = function() return W.units end, name_of_raw = function(u) return 'u' .. u.id end}
do local e = setmetatable({}, {__index = E}) assert(load(usrc, 'own', 't', e))() mods['ai-util'].own_labors = e.own_labors end
mods['ai-threats'] = {were_cursed = function() return false end}
mods['ai-feat-homes'] = {is_quiet = function() return false end}
mods['ai-noble-demands'] = {ai_areas = function() return {{x1 = 0, y1 = 0, x2 = 99, y2 = 99, z = 5}} end,
  inside_areas = function(b, a) return b.z == a[1].z end, engravings_on = function() return W.engr end,
  zone_worth = function() return 50, 1, 0 end,
  zone_tiles = function(z) local out = {} for y = z.y1 - 1, z.y2 + 1 do for x = z.x1 - 1, z.x2 + 1 do
      table.insert(out, {x = x, y = y, ring = (x < z.x1 or x > z.x2 or y < z.y1 or y > z.y2) or nil}) end end return out end}
mods['ai-builder'] = {elevation_offset = function() return 0 end, rock_jobs = function() return W.jobs end,
  tile_info = function(x, y) return {shape = W.floor and 'FLOOR' or 'WALL'} end,
  rock_count = function(cells, z, a, ctx) local m = {tiles = 0, smooth = 0, waiting = 0, engraving = 0, marked = 0, to_engrave = 0, engraved = 0, rough = {}, plain = {}}
      for _, c in ipairs(cells) do m.tiles = m.tiles + 1
        if W.marked[c.x .. ',' .. c.y] then m.waiting = m.waiting + 1 else table.insert(m.rough, {x = c.x, y = c.y, text = 's'}) end end return m end,
  quickfort_apply = function(mode, cells, z) for _, c in ipairs(cells) do W.marked[c.x .. ',' .. c.y] = true end
      return {dig_designated = {value = #cells}} end,
  projects_read_only = function() return {list = {}} end, POLISH_ORDER = {}, HALLS = {}}
E.reqscript = function(n) return mods[n] or error('no ' .. n) end
E.pcall, E.GAME = pcall, nil
local function part(name, text) local e = setmetatable({}, {__index = E}); assert(load(text, name, 't', e))(); mods[name] = e; return e end
local S = part('ai-feat-smooth', ssrc)
S.GAME.jobs = function() return W.open or {} end
S.GAME.sites = function() return W.built or {} end
S.GAME.drop = function() return true end S.GAME.unmark = function() end S.GAME.dropped = function() end S.GAME.put = function() end
local D = part('ai-feat-decor', dsrc)
D.GAME.noble_rooms = function() return {} end
local H = part('ai-feat-showhalls', src)
H.GAME.zones = function() local out = {} for id, z in pairs(W.zones) do table.insert(out, {id = id, kind = z.kind, value = 0, z = z}) end return out end
H.GAME.unit = function(id) for _, u in ipairs(W.units) do if u.id == id then return u end end end
H.GAME.temples = function() return W.temples end
W.unit = function(id, labors, o)
    local u = {id = id, mood = -1, military = {squad_id = -1}, flags1 = {}, flags4 = {only_do_assigned_jobs = false}, status = {labors = {}},
               details = {}, occupations = {}, job = {}}
    for l = 0, 6 do u.status.labors[l], u.details[l] = false, false end
    for _, n in ipairs(labors) do u.status.labors[E.df.unit_labor[n]], u.details[E.df.unit_labor[n]] = true, true end
    for k, v in pairs(o or {}) do u[k] = v end
    table.insert(W.units, u)
    return u
end
W.on = function(u) local out = {} for l = 0, 7 do if u.status.labors[l] then table.insert(out, E.df.unit_labor[l]) end end table.sort(out) return table.concat(out, ' ') end
return {W = W, H = H, D = D, S = S, E = E}
"""


def world():
    need_lua()
    from test_106_weres import own_labors_src
    from test_builder import LUA
    src = lambda n: (ROOT / "lua" / f"{n}.lua").read_text(encoding="utf-8").replace("--@module = true", "")  # noqa: E731
    g = LUA.execute(FAKE, src("ai-feat-showhalls"),
                    src("ai-feat-decor"), src("ai-feat-smooth"), own_labors_src())
    g.W.zones[933] = LUA.eval("{id = 933, kind = 'tavern', x1 = 10, y1 = 10, x2 = 14, y2 = 14, z = 5}")
    g.W.zones[13] = LUA.eval("{id = 13, kind = 'temple', x1 = 30, y1 = 10, x2 = 33, y2 = 14, z = 5}")
    g.W.zones[7] = LUA.eval("{id = 7, kind = 'tavern', x1 = 30, y1 = 10, x2 = 33, y2 = 14, z = 9}")
    return LUA, g


@test("the halls are read from their zones, whatever became of their levels; another's rooms are left out; a hall marked is in hand")
def _():
    lua, g = world()
    r = g.H.section()
    assert sorted(h.zone for h in r.halls.values()) == [13, 933] and r.unread == 0 and r.at is None
    a = g.H.hall_work(lua.eval("{zone_id = 933, step = 'smooth'}"))
    assert a.ok and a.designated == 49, dict(a)                       # 5x5 and the ring round it
    assert g.H.hall_work(lua.eval("{zone_id = 933, step = 'smooth'}")).rejected
    r = g.H.section()
    assert r.at == 933 and [h.waiting for h in r.halls.values() if h.zone == 933] == [49]
    rank = g.D.ranker()
    assert rank(12, 12, 5) == 0 and rank(9, 9, 5) == 0 and rank(31, 12, 5) > 12, "its tiles go before all else, its level long off the list"
    assert not g.H.hall_work(lua.eval("{zone_id = 7, step = 'smooth'}")).ok


@test("the crew: the best engravers with no other post, bound to it; given everything back; the last brewer never")
def _():
    lua, g = world()
    W, H = g.W, g.H
    all_ = "{'STONECUTTER', 'ENGRAVER', 'HAUL_STONE'}"
    W.unit(1, lua.eval("{'BREWER', 'ENGRAVER'}"), lua.eval("{skill = 9}"))
    two = W.unit(2, lua.eval(all_), lua.eval("{skill = 5}"))
    W.unit(3, lua.eval(all_), lua.eval("{skill = 8, noble = true}"))
    W.unit(4, lua.eval("{'MINE', 'ENGRAVER'}"), lua.eval("{skill = 7}"))
    W.unit(5, lua.eval(all_), lua.eval("{skill = 1}"))
    W.unit(6, lua.eval(all_), lua.eval("{skill = 6, military = {squad_id = 3}}"))
    r = H.hall_crew(lua.eval("{want = 2, days = 7}"))
    assert r.ok and r.crew == 2 and [x.id for x in H.section().crew.values()] == [2, 5]
    assert two.flags4.only_do_assigned_jobs and W.on(two) == "ENGRAVER STONECUTTER"
    H.settle()
    assert two.flags4.only_do_assigned_jobs
    W.units[5].military.squad_id = 1                                    # drafted: let go at once, by the game's side
    H.settle()
    assert not W.units[5].flags4.only_do_assigned_jobs and [x.id for x in H.section().crew.values()] == [2]
    W.tick += 8 * DAY                                                   # the brain silent past its days
    H.settle()
    assert not two.flags4.only_do_assigned_jobs and W.on(two) == "ENGRAVER HAUL_STONE STONECUTTER" and not len(H.section().crew)
    assert H.hall_crew(lua.eval("{want = 0}")).rejected


@test("the only two brewers are not both taken; one made a miner since, or the last left of his trade, goes back; the file gone: all go")
def _():
    lua, g = world()
    W, H = g.W, g.H
    W.unit(1, lua.eval("{'BREWER', 'ENGRAVER'}"), lua.eval("{skill = 9}"))
    W.unit(2, lua.eval("{'BREWER', 'ENGRAVER'}"), lua.eval("{skill = 8}"))
    W.unit(3, lua.eval("{'ENGRAVER'}"), lua.eval("{skill = 1}"))
    crew = lambda: [x.id for x in H.section().crew.values()]  # noqa: E731
    H.hall_crew(lua.eval("{want = 2, days = 7}"))
    assert crew() == [1, 3], crew()
    W.units[3].status.labors[0] = True                                  # given a pick
    H.hall_crew(lua.eval("{want = 2, days = 7}"))
    assert crew() == [1] and not W.units[3].flags4.only_do_assigned_jobs
    W.units[2].military.squad_id = 4                                    # the other brewer drafted: nobody else to take
    W.units[3].status.labors[0], W.units[3].noble = False, True
    r = H.hall_crew(lua.eval("{want = 2, days = 7}"))
    assert r.ok and r.crew == 0 and r.let_go == 1 and "BREWER" in W.on(W.units[1]), dict(r)
    W.units[2].military.squad_id = -1
    H.hall_crew(lua.eval("{want = 1, days = 7}"))
    assert crew() == [1]
    H.FEATURE.on_unload("map")
    assert crew() == [1]
    H.FEATURE.on_unload("removed")
    assert crew() == [] and not W.units[1].flags4.only_do_assigned_jobs and "BREWER" in W.on(W.units[1])


@test("a dead one leaves the crew; a labour no detail gives him is kept for him, though another's detail carries it")
def _():
    lua, g = world()
    lua.execute("""local E = ...
        E.df.work_detail_mode = {[1] = 'EverybodyDoesThis', [2] = 'NobodyDoesThis', [3] = 'OnlySelectedDoesThis'}
        E.df.global.plotinfo.labor_info.work_details = {{allowed_labors = {[5] = true}, flags = {mode = 3}, assigned_units = {77}},
            {allowed_labors = {[6] = true}, flags = {mode = 1}, assigned_units = {}}}""", g.H.FEATURE and g.E)
    u = g.W.unit(1, lua.eval("{'ENGRAVER', 'HAUL_STONE'}"), lua.eval("{skill = 9}"))
    v = g.W.unit(2, lua.eval("{'COOK'}"))
    u.status.labors[5] = True                       # given to him alone
    assert g.H.hall_crew(lua.eval("{want = 1, days = 7}")).crew == 1
    assert list(g.W.sites["ai-overseer/show-halls"].crew.own["1"].values()) == ["ENGRAVER", "COOK"]
    g.H.hall_crew(lua.eval("{want = 0}"))
    assert "COOK" in g.W.on(u) and v is not None
    g.H.hall_crew(lua.eval("{want = 1, days = 7}"))
    u.dead = True
    g.H.settle()
    assert not len(g.H.section().crew)


@test("one the digging crew has taken over is theirs: the halls' record lets go of him and nothing else; no building cap: no word")
def _():
    lua, g = world()
    u = g.W.unit(1, lua.eval("{'ENGRAVER'}"), lua.eval("{skill = 9}"))
    for turn in ("settle", "renewal", "joining"):
        g.W.sites["ai-overseer/vault-miners"] = None
        if turn != "joining":
            assert g.H.hall_crew(lua.eval("{want = 1, days = 7}")).ok
        g.W.sites["ai-overseer/vault-miners"] = lua.eval("{ids = {1}}")
        u.flags4.only_do_assigned_jobs = turn != "joining"
        u.status.labors[0] = turn != "joining"
        if turn == "settle":
            g.H.settle()
        else:
            g.H.hall_crew(lua.eval("{want = 1, days = 7}"))
        assert not len(g.H.section().crew) and u.flags4.only_do_assigned_jobs is (turn != "joining"), turn
        assert u.status.labors[0] is (turn != "joining")
        u.flags4.only_do_assigned_jobs, u.status.labors[0] = False, False
    s = state(projects={"open": []}, **temples(2))
    ps = [shrine(deity_hf=538)]
    F.temple_rule(s, ctx(mem()), ps, [])
    assert ps[0].action["type"] == "start_project"


@test("a temple refused, or given and seen to change nothing, isn't asked again while the temples stay the same: the shrine's wait counts")
def _():
    m, act = mem(), {"type": "dedicate_spare", "deity_hf": 538}
    def ask(day, n=2):
        ps = [shrine(deity_hf=538)]
        F.temple_rule(state(day, projects=full(), **temples(n)), ctx(m), ps, [])
        return ps[0].action
    assert ask(0) == act
    F._record(act, {"ok": False, "rejected": True}, m, F.abs_tick(state(0)))
    assert ask(1)["type"] == "start_project" and ask(47).get("urgent")
    assert ask(48, n=3) == act and ask(115) == act


@test("no second statue on a reading older than the first")
def _():
    m, s = mem(), state()
    F.note(s, m, PLANNER_CONFIG)
    h = s["show_halls"]["halls"][2]
    h.update(rough=0, smooth=120, engraved=120, value=900, statues=5, days=0)
    assert rules(s, m)["showhalls_statue"]["type"] == "place_in_zone"
    F._record({"type": "place_in_zone", "zone_id": 933, "what": "statue"}, {"ok": True}, m, F.abs_tick(s))
    later = state(302, rows=[h])
    h["days"] = 2
    assert "showhalls_statue" not in rules(later, m)
    h["days"] = 0
    assert "showhalls_statue" in rules(later, m)


@test("a crew member has had his 28 days: another's turn, and 28 days' rest")
def _():
    lua, g = world()
    for i in (1, 2):
        g.W.unit(i, lua.eval("{'STONECUTTER', 'HAUL_STONE'}"), lua.eval("{skill = %d}" % (9 - i)))
    g.H.hall_crew(lua.eval("{want = 1}"))
    g.W.tick += 28 * DAY
    g.H.hall_crew(lua.eval("{want = 1}"))
    assert [x.id for x in g.H.section().crew.values()] == [2] and not g.W.units[1].flags4.only_do_assigned_jobs
    g.H.hall_crew(lua.eval("{want = 2}"))
    assert [x.id for x in g.H.section().crew.values()] == [2]


@test("smooth_tidy forget: what is set aside of a hall is dropped, but under something unbuilt; a bedroom's comes back as ever")
def _():
    lua, g = world()
    key = g.S.KEY
    g.W.sites[key] = lua.eval("{['5|s'] = '10:1-30 11:10-10'}")
    g.W.built = lua.eval("{['10,11,5'] = {x = 10, y = 11, z = 5}}")
    r = g.S.smooth_tidy(lua.eval("{cap = 130, forget = true, dry_run = true}"))
    assert r.ok and r.forgot == 9 and r.back == 21 and g.S.section().later == 31 and g.S.section().halls == 9, dict(r)
    r = g.S.smooth_tidy(lua.eval("{cap = 130, forget = true}"))
    assert r.ok and r.back == 21 and g.S.section().later == 1
    assert g.S.smooth_tidy(lua.eval("{cap = 130, forget = true}")).rejected
    g.W.sites[key] = lua.eval("{['5|s'] = '10:1-30'}")
    assert g.S.smooth_tidy(lua.eval("{cap = 130}")).back == 30


@test("the least of several temples to every god is given to one; the last stays everybody's")
def _():
    lua, g = world()
    g.W.temples = lua.eval("{{any = true, value = 279, loc = {id = 0, deity_type = -1, deity_data = {}}},"
                           " {any = true, value = 183, loc = {id = 7, deity_type = -1, deity_data = {}}}}")
    r = g.H.dedicate_spare(lua.eval("{deity_hf = 535}"))
    t = g.W.temples[2]
    assert r.ok and r.location_id == 7 and t.loc.deity_type == 0 and t.loc.deity_data.Deity == 535
    t.any = False
    assert "already" in g.H.dedicate_spare(lua.eval("{deity_hf = 535}")).error
    t.loc.deity_data.Deity = 1
    assert "only one" in g.H.dedicate_spare(lua.eval("{deity_hf = 535}")).error
    assert g.H.dedicate_spare(lua.eval("{deity_hf = 9}")).rejected and g.H.dedicate_spare(lua.eval("{}")).rejected


@test("a cruciform shrine's zone has no corner: its temple is found and dedicated all the same (A's shrine for Stodir, project 66)")
def _():
    need_lua()
    from test_builder import B, LUA
    LUA.execute("""
        local function enum(names) local e = {} for i, n in pairs(names) do e[i] = n; e[n] = i end return e end
        _G.df = _G.df or {}
        KEPT = {df.abstract_building_type, df.religious_practice_type, dfhack.world, dfhack.buildings}
        df.abstract_building_type = enum({[0] = 'INN_TAVERN', [1] = 'TEMPLE'})
        df.religious_practice_type = enum({[-1] = 'NONE', [0] = 'WORSHIP_HFID', [1] = 'RELIGION_ENID'})
        LOC = {id = 4, deity_type = -1, deity_data = {}, getType = function() return 1 end}
        dfhack.world = {getCurrentSite = function() return {buildings = {LOC}} end}
        dfhack.buildings = {findCivzonesAt = function(p) return p.x >= 15 and p.x <= 17 and p.y == 20 and p.z == 70 and {{location_id = 4}} or {} end}
    """)
    p = LUA.eval("{kind = 'temple', z = 70, anchor = {x = 10, y = 20}, cells = {zone = {{x = 2, y = -4, text = 'm{location=temple}(9x9)'}}}}")
    try:
        assert B.dedicate_temple(p, LUA.eval("{deity_hf = 535}")) == 4 and LUA.globals().LOC.deity_data.Deity == 535
    finally:
        LUA.execute("df.abstract_building_type, df.religious_practice_type, dfhack.world, dfhack.buildings = table.unpack(KEPT, 1, 4)")


@test("r3: a new reckoning gives one of the crew his other work back: taken off at the next look, not in three days")
def _():
    lua, g = world()
    u = g.W.unit(1, lua.eval("{'ENGRAVER', 'HAUL_STONE'}"), lua.eval("{skill = 9}"))
    g.H.hall_crew(lua.eval("{want = 1, days = 7}"))
    g.E.dfhack.units.setAutomaticProfessions(u)
    assert "HAUL_STONE" in g.W.on(u)
    g.H.settle()
    assert g.W.on(u) == "ENGRAVER STONECUTTER", g.W.on(u)
    n = g.W.detailed
    g.H.settle()
    assert g.W.detailed == n, "nothing to put right: nothing done"


@test("r3: a crew stands down to the urgent line itself, and one report without the stocks sends nobody home")
def _():
    m = mem()
    F.note(state(), m, PLANNER_CONFIG)
    from planner_core import PLANNER_CONFIG as C
    meals = int(1.2 * C["urgent_meals_per_dwarf"] * state()["dwarves"]["total"])
    drink = int(1.2 * C["urgent_drink_per_dwarf"] * state()["dwarves"]["total"])
    low = {"stocks": {"drink": drink, "prepared_meals": meals}}
    r = rules(state(**low), m)
    assert "showhalls_crew" not in r and "showhalls_release" not in r, r
    for kw, want in ((low, True), ({"stocks": {"drink": 900}}, False)):
        s = state(**kw)
        s["show_halls"]["crew"] = [{"id": 1}]
        r = rules(s, m)
        assert "showhalls_release" not in r and ("showhalls_crew" in r) is want, (kw, r)


if __name__ == "__main__":
    finish()
