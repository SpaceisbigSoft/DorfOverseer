"""(0.106 alarm) The civilian alarm comes down when its own enemies are gone.

brain/features/f_alarm.py, planner_alarm (_facts_off, _alarm_switch, _rehold),
planner_weather's keep-in behind alarm_weather_on, lua/ai-feat-alarm.lua on a
strict fake game, and the 30 alarms of 5 Dec (tests/alarm_replay.py).

    python tests/test_106_alarm.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, need_lua  # noqa: E402
import alarm_replay as R  # noqa: E402
import planner_alarm as PA  # noqa: E402
import planner_switch as SW  # noqa: E402
import planner_weather as PW  # noqa: E402
from features import f_alarm as F  # noqa: E402
from planner import Memory, PLANNER_CONFIG, Proposal  # noqa: E402
from planner_core import TICKS_PER_DAY  # noqa: E402

CFG = {**PLANNER_CONFIG, **F.CONFIG}
OFF = {"type": "civ_alert", "on": False}
WHY = "1 threat(s) can reach the dwarves"


def fort(w, up=True, fate="dead", threats=(), **kw):
    s = R.state({"foes": [], "quiet": None, "cycles": [[0, 0]], "off": 0, "why": "x"}, int(w * 100), w, up, [])
    s["others_on_map"] = {"threats": list(threats), "threats_that_can_reach_dwarves":
                          len([t for t in threats if t.get("can_reach_dwarves")])}
    s["alarm_foes"] = {"watch": {"9": fate} if fate else {}, "n": 1, "lurk": 0}
    if "threats_" in kw:                        # the threats section (threats: the others_on_map rows)
        s["threats"] = kw.pop("threats_")
    s.update(kw)
    return s


WERE = {"id": 9, "name": "Kad, Werejackal", "can_reach_dwarves": True, "distance_to_nearest_dwarf": 40,
        "layer": "upper_levels", "kinds": ["NightCreature"]}


def raised(why=WHY, threats=(WERE,), **kw):
    """The alarm up at w = 0 for these."""
    m = Memory()
    s = fort(0, up=False, threats=threats, **kw)
    F.note_cycle(s, m, CFG)
    SW.note_switches(s, m)
    p = [Proposal("threat_alert", {"type": "civ_alert", "on": True}, why, 0)]
    PA.govern_alarm(s, m, CFG, p, [])
    SW.note_switch(p[0], {"ok": True}, s, m)
    m.ai_alert_raised = True
    PA.note_alarm_change(m, R.abs_tick(s), True, why, wall=s["wall_time"])
    return m


def cycles(m, ws, cfg=CFG, offered=False, **kw):
    """The governor at these seconds; the first w it lets the alarm down at (None: never), and the notes."""
    notes = []
    for w in ws:
        s = fort(w, **kw)
        F.note_cycle(s, m, cfg)
        SW.note_switches(s, m)
        p = [Proposal("threat_alert", dict(OFF), "no threat has been able to reach the dwarves", 0)] if offered else []
        PA.govern_alarm(s, m, cfg, p, notes)
        if any(x.action == OFF for x in p):
            m.last = (s, p[-1])
            return w, notes
    return None, notes


STEPS = [13 * i for i in range(1, 46)]          # a cycle every 13 s, under the 600 s hold


@test("its enemy dead, caged or off the map and nothing else about: down after the short hold, saying so")
def _():
    for fate in F.GONE:
        w, _n = cycles(raised(), STEPS, fate=fate)
        # (0.112) dead or caged for certain: 12 s after it was raised and two reports; gone from the map: 30 s as before
        assert w is not None and (30 <= w <= 60 if fate == "left" else 12 <= w <= 30), (fate, w)
        assert 30 <= cycles(raised(), STEPS, cfg=dict(CFG, alarm_dead_on=False), fate=fate)[0] <= 60, fate


@test("alive out of sight, not found, unanswered, or the section missing: up through the whole hold")
def _():
    for fate in ("here", "unknown", ""):
        w, notes = cycles(raised(), STEPS, fate=fate, offered=True)
        assert w is None, (fate, w)
        assert any("not known to be over" in n for n in notes), notes[-1:]
    assert cycles(raised(), STEPS, alarm_foes=None)[0] is None
    assert cycles(raised(), STEPS + [620], fate="here", offered=True)[0] == 620, "the old hold still ends it"


@test("(0.106.2) a wild animal out of reach for the quiet days: down, alive or not; back in reach, invader or beast: up")
def _():
    marmot = {"id": 9, "name": "Giant Hoary Marmot", "animal": True, "can_reach_dwarves": True,
              "distance_to_nearest_dwarf": 39, "layer": "upper_levels", "size": 27932}

    def run(row, quiet=5, days_ago=4, **kw):
        pack = [dict(row, id=i) for i in range(9, 14)]      # enough of them to raise it (wild_pack)
        m = raised(threats=pack)
        kw.setdefault("alarm_foes", {"watch": {str(i): "here" for i in range(9, 14)}, "n": 5, "lurk": 0})
        m.quiet_cycles, m.last_great_tick = quiet, None
        m.last_threat_tick = R.abs_tick(fort(STEPS[0])) - days_ago * 1200
        return cycles(m, STEPS[:4], **kw)[0]
    assert run(marmot) is not None
    assert run(marmot, days_ago=0) is None and run(marmot, quiet=0) is None, "not yet quiet"
    assert run(marmot, threats=[dict(marmot, id=i) for i in range(9, 14)]) is None, "they can reach them"
    assert run(dict(marmot, great_danger=True)) is None and run(dict(marmot, invader=True)) is None
    assert run(WERE) is None


@test("any unread report, a hidden creature above, another enemy in reach or held off, a berserk dwarf: up")
def _():
    other = dict(WERE, id=10, name="Bo, Cyclops")
    for kw in ({"_errors": {"others_on_map": "x"}}, {"_errors": {"hazards": "x"}}, {"_errors": {"alarm_foes": "x"}},
               {"_errors": {"threats": "x"}}, {"others_on_map": {"error": "x"}},
               {"alarm_foes": {"watch": {"9": "dead"}, "lurk": 1}},
               {"alarm_foes": {"watch": {"9": "dead"}, "lurk": 0, "lurk_unread": True}},
               {"alarm_foes": {"watch": {"9": "dead"}}}, {"hazards": None}, {"hazards": {}}, {"threats_": None},
               {"threats_": {}},
               {"threats": [other]}, {"threats": [dict(other, can_reach_dwarves=False, invader=True)]},
               {"hazards": {"berserk": [{"id": 5, "name": "Urist"}]}}):
        assert cycles(raised(), STEPS, **kw)[0] is None, kw


@test("an enemy that joined while it was up must be gone too; one caged that breaks out counts as about again")
def _():
    m = raised()
    two = dict(WERE, id=10, name="Bo, Cyclops")
    assert cycles(m, [13], threats=[two])[0] is None
    assert cycles(m, STEPS[1:])[0] is None, "10 is not answered for"
    m = raised()
    cycles(m, [13], fate="caged")
    assert m.ext["alarm"]["up"]["foes"]["9"][1] == "caged"
    assert cycles(m, STEPS[1:], fate="here")[0] is None


@test("raised for something no id stands for (fire), or for enemies counted and not listed: the old hold")
def _():
    assert cycles(raised(why="fire 5 tiles from the dwarves"), STEPS)[0] is None
    m = Memory()
    s = fort(0, up=False, threats=[WERE])
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 3
    F.note_cycle(s, m, CFG)
    PA.note_alarm_change(m, R.abs_tick(s), True, WHY, wall=s["wall_time"])
    assert m.ext["alarm"]["up"]["blind"] is True


@test("raised for a fire, an enemy comes and dies meanwhile: still the old hold")
def _():
    m = raised(why="fire 5 tiles from the dwarves", threats=())
    assert cycles(m, [13], threats=[WERE])[0] is None and m.ext["alarm"]["up"]["foes"]
    assert cycles(m, STEPS[1:])[0] is None


@test("the alarm itself unread (failed or missing): its enemies kept, the clear reports counted from the start")
def _():
    for kw in ({"_errors": {"civ_alert": "x"}}, {"civ_alert": None}):
        m = raised()
        cycles(m, [13])
        assert m.ext["alarm"]["up"]["clear"]["n"] == 1
        F.note_cycle(fort(26, **kw), m, CFG)
        assert "clear" not in m.ext["alarm"]["up"] and m.ext["alarm"]["up"]["foes"], kw
        assert cycles(m, [39])[0] is None and cycles(m, [52])[0] == 52


@test("switched off: the old hold exactly")
def _():
    off = dict(CFG, alarm_on=False)
    assert cycles(raised(), STEPS, cfg=off, offered=True)[0] is None
    assert cycles(raised(), STEPS + [620], cfg=off, offered=True)[0] == 620


@test("down early: a far enemy is held off until the old hold's end and alarm_rehold_s; a near one raises it at once")
def _():
    def again(w, dist, cfg=CFG):
        m = raised()
        cycles(m, STEPS)
        s, p = m.last
        SW.note_switch(p, {"ok": True}, s, m)
        m.ai_alert_raised = False
        PA.note_alarm_change(m, R.abs_tick(s), False, p.reason, wall=s["wall_time"])
        x = fort(w, up=False, threats=[dict(WERE, id=11, distance_to_nearest_dwarf=dist)])
        for _i in range(3):
            SW.note_switches(x, m)
        ps = [Proposal("threat_alert", {"type": "civ_alert", "on": True}, WHY, 0)]
        PA.govern_alarm(x, m, cfg, ps, [])
        return bool(ps)
    end = CFG["alarm_off_hold_s"] + CFG["alarm_rehold_s"]
    assert not again(end - 20, 90)
    assert again(end + 20, 90)
    assert again(200, 10)
    assert not again(end + 20, 90, dict(CFG, alarm_off_hold_s=1200)), "the fort's own long hold counts"


@test("who raised it and why it came down: in memory.ext and the journal; memory under 4 KB with 40 enemies")
def _():
    pack = [dict(WERE, id=100 + i, name="Draltha of the long and winding name " + str(i), animal=True, size=5_000_000)
            for i in range(60)]
    m = Memory()
    F.note_cycle(fort(0, up=False, threats=pack), m, CFG)
    assert len(R.json.dumps(m.ext["alarm"])) < 4096
    m = raised()
    rows = F.journal({}, m)
    assert rows[0]["what"] == "raised" and rows[0]["by"][0]["id"] == 9 and rows[0]["by"][0]["layer"] == "upper_levels"
    cycles(m, STEPS)
    PA.note_alarm_change(m, R.T0 + 5000, False, m.last[1].reason, wall=1.0)
    rows = F.journal({}, m)
    assert rows[0]["what"] == "lowered" and rows[0]["foes"] == [[9, "Kad, Werejackal", "dead"]], rows
    assert "is gone (Kad, Werejackal dead)" in rows[0]["why"]
    assert m.ext["alarm"]["log"][-1]["off_why"] and "up" not in m.ext["alarm"]
    assert F.journal({}, m) == []


@test("the bridge is told whom to watch, again after it forgot, and to stop; an older bridge is told nothing")
def _():
    def ask(m, **kw):
        out = []
        F.watch_rule(fort(13, **kw), SimpleNamespace(memory=m, cfg=CFG), out, [])
        return [p.action["ids"] for p in out]
    m = raised()
    assert ask(m, fate=None) == [[9]] and ask(m) == [] and ask(m, alarm_foes=None) == [] and ask(m, alarm_foes={}) == []
    assert ask(Memory()) == [[]]


@test("a long alarm: the indoor food work let in from day 3 (day 1 when dry), once a day while not all is in, and after each redraw")
def _():
    def ask(m, day, **kw):
        out = []
        s = fort(day * TICKS_PER_DAY / 100, **kw)
        F.work_rule(s, SimpleNamespace(memory=m, cfg=CFG), out, [])
        return out[0].action if out else None
    m = raised()
    day = lambda d: R.abs_tick(fort(d * TICKS_PER_DAY / 100))
    assert ask(m, 2) is None and ask(m, 3) == {"type": "alarm_work_in", "clear": 40}
    assert ask(m, 3, threats=[dict(WERE, distance_to_nearest_dwarf=90)]) is not None and ask(m, 3, threats=[dict(WERE, distance_to_nearest_dwarf=20)]) is None
    F.record({"type": "alarm_work_in"}, {"ok": True}, m, day(3))
    assert ask(m, 3.5) is None and ask(m, 4) is not None
    m.shelter_supply = {"tick": day(3.2)}
    assert ask(m, 3.5) is not None
    m = raised()
    m.shelter_supply = {"tick": day(0), "no_water": "none"}
    assert ask(m, 1) is not None
    assert ask(m, 1, civ_alert_shelter="player") is None


@test("(0.106.2, B 23 Dec, real replies) all of the food work in: not again until a redraw or a new pile; not all in, daily; "
      "none while a changed citizen is loose")
def _():
    day = lambda d: R.abs_tick(fort(d * TICKS_PER_DAY / 100))
    piles = {"workshops": {"Still": 1, "Kitchen": 1}, "stockpiles": 6}
    act = {"type": "alarm_work_in", "clear": 40}

    def ask(m, d, **kw):
        out = []
        kw.setdefault("buildings", piles)
        F.work_rule(fort(d * TICKS_PER_DAY / 100, **kw), SimpleNamespace(memory=m, cfg=CFG), out, [])
        return bool(out)

    def done(m, d, **kw):
        F.record(act, {"ok": True, "added": 40, "already": 95, "near_enemy": 0, "outside": 25, **kw}, m, day(d))
    m = raised()
    assert ask(m, 3)
    done(m, 3)
    assert not any(ask(m, d) for d in (4, 5, 6, 7, 8, 9, 10)), "nothing new to let in"
    assert not ask(m, 10, buildings={"workshops": {}, "stockpiles": 0}), "not in this report: nothing known to be new"
    m.shelter_supply = {"tick": day(10.5)}
    F.record({"type": "refresh_shelter"}, {"ok": True, "tiles": 1361}, m, day(10.5))
    assert ask(m, 11)                                   # redrawn (13:39:32): its tiles dropped (added 40 again)
    done(m, 11)
    assert not ask(m, 12.5) and ask(m, 12.5, buildings=dict(piles, stockpiles=9))       # 3 new piles (13:39:51: 47)
    done(m, 12.5, added=47)
    assert not ask(m, 14, buildings=dict(piles, stockpiles=9))
    F.record({"type": "shelter_pick", "clear": True}, {"ok": True}, m, day(14))         # drawn afresh, no fill on record
    assert ask(m, 14, buildings=dict(piles, stockpiles=9))
    for bad in ({"near_enemy": 3}, {"added": 1500}, {"error": "x"}, {"ok": False}, {"ok": None}):
        done(m, 15, **bad)
        assert not ask(m, 15.5, buildings=dict(piles, stockpiles=9)) and ask(m, 16, buildings=dict(piles, stockpiles=9)), bad
    beast = {"berserk": [{"id": 5, "name": "Zasit", "changed": True}]}
    assert not ask(m, 16, hazards=beast) and ask(m, 16, hazards={"berserk": [{"id": 5, "name": "Zasit"}]})


@test("the weather keep-in: let out soon after the cloud is gone (0.107: on); with alarm_weather_on off its 600 s as before")
def _():
    assert F.CONFIG["alarm_weather_on"] is True
    cloud = {"evil_cloud": 50, "material": "rock"}
    calm = {"evil_cloud": 0}

    def out_at(cfg, unread=range(0)):
        m = Memory()
        for w in range(0, 900, 13):
            s = fort(w, up=False, weather=cloud if w < 40 else {"error": "x"} if w in unread else calm)
            SW.note_switches(s, m)
            ps = []
            PW._weather_rules(s, m, cfg, ps, [])
            for p in ps:
                SW.note_switch(p, {"ok": True}, s, m)
                PW.note_keep_in(m, R.abs_tick(s), p.action, True)
                if p.action == PW.LET_OUT:
                    return w
    assert out_at(dict(CFG, alarm_weather_on=False)) >= 600
    on = dict(CFG, alarm_weather_on=True)
    assert 60 <= out_at(on) <= 100
    assert out_at(on, range(40, 80)) >= 78 + F.CONFIG["alarm_weather_absent_s"], "unread time is not calm time"


@test("the keep-in counts only once it went: near-gates keeps its burrow till then; at the cap a skipped let-out is tried again")
def _():
    from planner import record
    cloud = {"evil_cloud": 50, "material": "rock"}

    def go(m, w, **kw):
        s = fort(w, up=False, weather=cloud, **kw)
        SW.note_switches(s, m)
        ps = []
        PW._weather_rules(s, m, CFG, ps, [])
        return s, [p for p in ps if p.action.get("type") == "weather_burrow"]
    m = Memory()
    s, ps = go(m, 0)
    assert ps[0].action == PW.KEEP_IN and not PW.keep_in_active(m), "proposed is not done"
    s, ps = go(m, 13)
    assert ps and ps[0].action == PW.KEEP_IN, "skipped: asked again"
    record([(ps[0], {"ok": True})], s, m)
    assert PW.keep_in_active(m) and not go(m, 13.5)[1]
    s, ps = go(m, 2000)
    assert ps[0].action == PW.LET_OUT and PW.keep_in_active(m)
    s, ps = go(m, 2013)
    assert ps and ps[0].action == PW.LET_OUT, "skipped at the cap: asked again"
    record([(ps[0], {"ok": True})], s, m)
    held = {"society": {"weather_keep_in": {"members": 7}}}
    assert not PW.keep_in_active(m) and not go(m, 2026, **held)[1], "done: an old count of members asks nothing more"
    m = Memory()                                # the keep-in forgotten (memory lost), its members in the report
    m.weather_alarm = {"since": R.abs_tick(fort(0)), "since_wall": fort(0)["wall_time"], "seen": 0, "why": "x"}
    assert go(m, 2000, **held)[1] and go(m, 2013, **held)[1][0].action == PW.LET_OUT


@test("the alarm the game's own watch raised: its beast is the raiser, though no report ever listed it")
def _():
    from features import f_arrivals as FA

    def adopted(threats=()):
        m = Memory()
        s = fort(0, threats=threats, arrivals={"watch": True, "alarm": {"tick": 5, "id": 9, "name": "Kad, Werejackal"}})
        F.note_cycle(s, m, CFG)
        assert FA.adopt_alarm(s, m)
        return m
    m = adopted()
    assert F.journal({}, m)[0]["by"][0]["id"] == 9
    assert cycles(m, STEPS)[0] is not None
    m = adopted([dict(WERE, id=12, name="Bo, Cyclops")])
    foes = {"watch": {"12": "dead", "9": "here"}, "n": 2, "lurk": 0}
    assert cycles(m, STEPS, alarm_foes=foes)[0] is None, "another enemy's death doesn't answer for the beast"


@test("5 Dec, all 30 alarms: far fewer days, none down with its enemy about that the old rule would have kept")
def _():
    old = [R.play(a, False) for a in R.ALARMS]
    new = [R.play(a, True) for a in R.ALARMS]
    days = sum(o["days"] for o in old), sum(n["days"] for n in new)
    assert days[0] > 1250 and days[1] < 0.65 * days[0], days
    more = []
    for a, o, n in zip(R.ALARMS, old, new):
        name = f"{a['fort']} {a['date']}"
        assert n["days"] <= o["days"] + 0.01, name
        if n["alive"]:
            assert n["drops"] == o["drops"], (name, n["alive"])
        if n["drops"] != o["drops"]:
            assert n["drops"][0] >= (R.last_reach(a) or 0), name     # the run's own count: nobody in reach since
        if n["raises"] > o["raises"]:
            more.append(name)
            late = [f for f in a["foes"] if f[2] == "own" and f[3] > 20 * TICKS_PER_DAY]
            assert late, name                    # another dwarf changing at the next full moon: a new danger
    assert more == ["F 8 Timber 252", "F 4 Opal 252", "F 28 Obsidian 252"], more


# --- the bridge's half ----------------------------------------------------------------

LUA_WORLD = r"""
local src, H = ...
local E = setmetatable({}, {__index = _G})
local units = {}
local function unit(id, t)
    local f1 = {caged = false, chained = false, inactive = false, incoming = false}
    for k, v in pairs(t.f1 or {}) do f1[k] = v end
    units[id] = {id = id, pos = {x = t.x or 0, y = t.y or 0, z = t.z or 10}, flags1 = H.strict('unit_flags1', f1), t = t}
end
E.unit, E.units = unit, units
E.group = {}
E.tiles, E.flags = {}, {}
local function key(p) return p.x .. ',' .. p.y .. ',' .. p.z end
E.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
E.picked = nil
E.buildings = {}
E.df = {unit = {find = function(id) return units[id] end}, building_type = {Workshop = 1, Stockpile = 2},
        workshop_type = {[7] = 'Still', [8] = 'Kitchen', [9] = 'Masons'},
        global = {plotinfo = {alerts = {civ_alert_idx = 1, list = {[1] = {burrows = {5}}}}},
                  world = {buildings = {all = E.buildings}}}}
E.dfhack = {
    units = {isDead = function(u) return u.t.dead == true end, isActive = function(u) return not u.flags1.inactive end,
             isCitizen = function(u) return u.t.citizen == true end, isDanger = function(u) return u.t.danger == true end,
             isHidden = function(u) if u.t.broken then error('x') end return u.t.hidden == true end},
    maps = {getWalkableGroup = function(p) return E.group[key(p)] or 1 end,
            getTileFlags = function(p) return E.flags[key(p)] or {hidden = false, outside = false} end},
    burrows = {isAssignedTile = function(b, p) return E.tiles[key(p)] == true end,
               setAssignedTile = function(b, p, on) E.tiles[key(p)] = on end},
    buildings = {containsTile = function(b, x, y) return true end}}
local function list(f) local o = {} for _, u in pairs(units) do if f(u) then table.insert(o, u) end end return o end
E.reqscript = function(n)
    if n == 'ai-util' then
        return {report_units = function() return list(function(u) return not u.flags1.inactive end) end,
                report_citizens = function() return list(function(u) return u.t.citizen end) end}
    elseif n == 'ai-bridge' then
        return {get_layers = function() return {} end,
                REPORT_PART_LOCALS = {layer_at = function(p) return p.z < 5 and 'Cavern1' or 'upper_levels' end}}
    elseif n == 'ai-society' then
        return {SHELTER_NAME = 'AI shelter', find_burrow = function() return {id = 5} end,
                shelter_supplies = function() return {['50,50,10'] = 'drink'}, {['50,50,10'] = 25} end}
    elseif n == 'ai-shelter-plan' then return {pick_levels = function() return E.picked end}
    elseif n == 'ai-builder' then return {deep_depot_data = function() return nil end} end
    error('reqscript ' .. n)
end
assert(load(src, 'ai-feat-alarm', 't', E))()
E.building = function(t, sub, x, y, z)
    table.insert(E.buildings, {getType = function() return t end, type = sub, x1 = x, y1 = y, x2 = x + 2, y2 = y + 2, z = z})
end
return E
"""


def lua_world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    from strict_fakes import install
    L = LuaRuntime(unpack_returned_tuples=True)
    H = L.eval("{}")
    install(L, H)
    src = (ROOT / "lua" / "ai-feat-alarm.lua").read_text(encoding="utf-8")
    return L, L.execute(LUA_WORLD, src, H)


@test("lua alarm_foes: dead, caged, left, here (hidden too), unknown; hidden hostiles above counted, cavern ones not")
def _():
    L, E = lua_world()
    L.globals().E = E
    L.execute("""
        E.unit(1, {dead = true, danger = true, f1 = {inactive = true}}); E.unit(2, {danger = true, f1 = {caged = true}})
        E.unit(3, {danger = true, f1 = {inactive = true}}); E.unit(4, {danger = true, hidden = true})
        E.unit(5, {danger = true, hidden = true, z = 2}); E.unit(6, {danger = true, f1 = {incoming = true, inactive = true}})
    """)
    f = E.FEATURE
    assert dict(f.sections.alarm_foes(None).watch) == {} and f.sections.alarm_foes(None).lurk is not None     # (0.111) looked for with nobody watched too
    r = f.actions.alarm_watch(L.table_from({"ids": L.table_from([1, 2, 3, 4, 5, 6, 77])}))
    assert r.ok and r.watching == 7
    s = f.sections.alarm_foes(None)
    assert dict(s.watch) == {"1": "dead", "2": "caged", "3": "left", "4": "here", "5": "here", "6": "unknown",
                             "77": "unknown"}
    assert s.lurk == 1 and s.lurk_unread is None
    for flag in ("incoming", "caged", "chained", "inactive"):
        L.execute("E.units[3].flags1 = {inactive = true, incoming = false, caged = false, chained = false}; "
                  f"E.units[3].flags1.{flag} = nil")
        assert f.sections.alarm_foes(None).watch["3"] == "unknown", flag
    L.execute("E.unit(8, {danger = true, broken = true})")
    assert f.sections.alarm_foes(None).lurk_unread is True
    assert f.actions.alarm_watch(L.table_from({"ids": L.table_from(["x"])})).ok is False
    f.on_unload()
    assert f.sections.alarm_foes(None).n == 0


@test("lua alarm_work_in: indoor stills, kitchens and piles in; none near a live enemy (hidden too), under the sky, or picked")
def _():
    def go(setup="", **a):
        L, E = lua_world()
        L.globals().E = E
        L.execute("E.unit(1, {citizen = true}); E.building(1, 7, 20, 20, 10); E.building(1, 9, 30, 30, 10);"
                  "E.building(2, 0, 40, 20, 10);" + setup)
        return E.FEATURE.actions.alarm_work_in(L.table_from(a)), dict(E.tiles)
    r, tiles = go()
    assert r.ok and r.stills == 1 and r.piles == 1 and "31,31,10" not in tiles and tiles["21,21,10"] is True
    r, tiles = go(dry_run=True)
    assert r.added > 0 and not tiles
    r, tiles = go("E.unit(2, {danger = true, hidden = true, x = 21, y = 21})")
    assert r.added == 0 and r.near_enemy > 0 and not tiles
    r, tiles = go("E.unit(2, {danger = true, broken = true, x = 200, y = 200, f1 = {caged = true}})")
    assert r.added > 0, "a caged one far off holds nothing back"
    r, _t = go("for x = 15, 45 do for y = 15, 45 do E.flags[x .. ',' .. y .. ',10'] = {hidden = false, outside = true} end end")
    assert r.added == 0 and r.outside > 0
    assert go("E.picked = {[9] = true}")[0].ok is False
    assert go("E.df.global.plotinfo.alerts.civ_alert_idx = 0")[0].ok is False
    r, tiles = go("E.unit(2, {danger = true, citizen = true, x = 21, y = 21})")
    assert r.added == 0 and not tiles, "a berserk or changed citizen is a danger too"


if __name__ == "__main__":
    finish()
