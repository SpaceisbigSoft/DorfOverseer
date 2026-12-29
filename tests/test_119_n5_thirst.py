"""(0.119 n5) Held fast by a meeting or a job till thirst kills (fort A, 29 Dec: four healthy dwarves, 1,100 drinks in reach, the
alarm up): lua/ai-held-thirst.lua, brain/planner_held_thirst.py and the thirst rule after its third look.

    python tests/test_119_n5_thirst.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

from digest import normalize  # noqa: E402
from planner import Memory, PLANNER_CONFIG, plan  # noqa: E402
import planner_thirst as PT  # noqa: E402

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

FAKE = r'''
local src = ...
local W = {units = {}, acts = {}, site = {}, now = 1000000, alarm = false, drink = {[1] = 1100}, food = {}, log = {}, held = {}, patient = {}}
local env = setmetatable({}, {__index = _G})
env._G = env
local jobs = {[1] = 'MakeCrafts', [2] = 'DrinkItem', [3] = 'StrangeMoodCrafter', [4] = 'Rest', [5] = 'SmoothWall'}
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.df = {unit = {find = function(id) return W.units[id] end}, job_type = jobs, unit_path_goal = {[5] = 'SeekStation'}, mood_type = {},
          building = {find = function(id) return id == 751 and {centerx = 100, centery = 150, z = 171} or nil end},
          activity_entry = {find = function() return nil end}, activity_entry_type = {},
          global = {plotinfo = {activities = W.acts}, world = {items = {other = {ANY_GOOD_FOOD = W.food}}}}}
env.dfhack = {df2utf = function(s) return s end,
  units = {isDead = function(u) return u.dead == true end, isActive = function(u) return not u.away end,
           isCitizen = function(u) return u.citizen ~= false end, isBloodsucker = function(u) return u.vamp == true end},
  burrows = {isAssignedTile = function(b, p) return p.z == 167 end},
  job = {removeWorker = function(j, c) if j.haul then return false end W.log[#W.log + 1] = 'let go ' .. c; j.of.job.current_job = nil; return true end}}
local U = {now_tick = function() return W.now end, name_of_conv = function(u, conv) return conv('Urist' .. u.id) end,
  site_get = function(k, d) return W.site[k] or d end, site_put = function(k, v) W.site[k] = v end,
  item_pos = function(it) return it.g, 0, 0 end,
  never_cancelled = function(k) return k:find('Drink') or k:find('Strange') or k == 'Rest' or false end,
  left_to_him = function(k) return k == 'SmoothWall' end,
  drop_job = function(u) W.log[#W.log + 1] = 'dropped'; u.job.current_job = nil; return true end,
  citizens = function() local o = {} for _, u in pairs(W.units) do table.insert(o, u) end return o end}
W.U = U
local none = function() return {by_group = {}} end
local T = {PART_LOCALS = {held_kind = function(u) return W.held[u.id] end, burrow_by_id = function() return {name = 'AI shelter'} end,
  civ_alert = function() return {on = W.alarm, burrows = {[7] = true}} end, group_at = function(x) return x ~= 99 and 1 or nil end,
  drink_map = function() return {groups = {[1] = {n = W.drink[1]}}} end, wells = none, water_zones = none}}
env.reqscript = function(n)
  if n == 'ai-thirst' then return T end
  if n == 'ai-patient-water' then return {fit = function(u) return W.patient[u.id] == true end} end
  return U
end
assert(load(src, 'ai-held-thirst', 't', env))()
function W.unit(id, thirst, o)
  local u = {id = id, pos = {x = o.x or 109, y = 160, z = 168}, counters = {unconscious = 0}, counters2 = {thirst_timer = thirst, hunger_timer = o.hunger or 0},
             flags1 = {caged = false, chained = false}, curse = {add_tags1 = {BLOODSUCKER = false, NO_DRINK = o.dry_curse or false, NO_EAT = false}},
             job = {}, mood = -1, military = {squad_id = -1}, path = {goal = 5, dest = {x = -30000, y = 0, z = 0}}, burrows = {},
             social_activities = {}, conversations = {}, individual_drills = {}, dead = o.dead, away = o.away, citizen = o.citizen, vamp = o.vamp}
  if o.job then u.job.current_job = {id = 9, job_type = o.job, flags = {special = false}, completion_timer = 40, of = u, haul = o.haul} end
  W.units[id] = u
  return u
end
function W.meal() table.insert(W.food, {g = 5, flags = {forbid = false, rotten = false, dump = false}}) end
function W.meet(actor, noble)
  local a = {unit_actor = actor, unit_noble = noble, place = 751, delay = 0, flags = {next_step = true, checked_building = false, add_delay = true,
             topic_discussed = false, meeting_done = false}}
  table.insert(W.acts, a)
  return a
end
return env, W
'''


def py(v):
    if not hasattr(v, "items"):
        return v
    d = {k: py(x) for k, x in v.items()}
    return [d[k] for k in sorted(d)] if d and sorted(d) == list(range(1, len(d) + 1)) else d


def world():
    need_lua()
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, w = lua.execute(FAKE, (ROOT / "lua" / "ai-held-thirst.lua").read_text(encoding="utf-8"))

    def unit(uid, thirst, **o):
        return w.unit(uid, thirst, lua.table_from(o))

    def act(*ids, dry=False):
        return py(env.act(lua.table_from({"units": lua.table_from(list(ids)), "dry_run": dry})))
    return env, w, unit, act


@test("lua: Deler's case, the alarm up: the endless meeting with the mayor is ended at 35000 by DF's own flag, the reading beside it; 50000: thirst 0")
def _():
    env, w, unit, act = world()
    w.alarm = True
    d, _mayor = unit(17756, 26000), unit(17618, 100)
    m = w.meet(17756, 17618)
    assert "held" not in py(env.report())["list"][0]
    w.now += 9700
    d.counters2.thirst_timer = 35700
    row = py(env.report())["list"][0]
    h = row["held"]
    assert row["can_end"] == ["meeting"] and h["meeting"]["age"] == 9700 and h["meeting"]["with"] == "Urist17618", row
    assert h["alarm"] is True and h["in_alarm"] is False and h["meeting"]["place_in_alarm"] is False and h["tile_age"] == 9700, h
    r = act(17756)
    assert r["ok"] and r["freed"] == 1 and r["watered"] == 0 and m.flags.meeting_done is True and len(w.acts) == 1, r
    assert d.counters2.thirst_timer == 35700 and "how" not in r
    r = act(17756)
    assert r["ok"] is False and "nothing found" in r["error"], r
    w.acts[1] = None                                        # DF takes it off its list
    w.now += 300
    assert py(env.report())["ended"][0]["gone"] == 300
    d.counters2.thirst_timer = 50010
    r = act(17756)
    assert r["watered"] == 1 and "cheat" in r["how"] and d.counters2.thirst_timer == 0, r
    d.counters2.thirst_timer = 50010
    assert act(17756)["watered"] == 0
    w.now += 600
    assert act(17756)["watered"] == 1, "as often as needed"


@test("lua: Bëmbul's case: MakeCrafts on one tile for a day is dropped, a fresh one not; a drink, a mood and a rest never; a haul cancelled whole")
def _():
    env, w, unit, act = world()
    unit(1, 30000, job=1)
    env.report()
    unit(2, 36000, job=1)
    w.now += 1200
    w.units[1].counters2.thirst_timer = 36244
    assert act(1)["freed"] == 1 and w.units[1].job.current_job is None and w.log[1] == "let go 1000"
    assert act(2)["freed"] == 0 and w.units[2].job.current_job is not None
    for i, o in ((3, {"job": 2}), (4, {"job": 3}), (5, {"job": 4}), (6, {"job": 1, "haul": True})):
        unit(i, 40000, **o)
    env.report()
    w.now += 5000
    r = act(3, 4, 5, 6)
    assert [len(q["ended"]) for q in r["units"]] == [0, 0, 0, 1] and w.log[2] == "dropped", r


@test("lua: twelve nearer to death whom nothing helps don't hide the one a meeting holds, nor the one with drink in reach")
def _():
    env, w, unit, _act = world()
    for i in range(1, 16):
        unit(i, 60000 + i, x=99)
    unit(50, 100)
    unit(20, 36000), unit(21, 50000)
    w.meet(20, 50)
    env.report()
    w.now += 2400
    r = py(env.report())
    ids = [x["id"] for x in r["list"]]
    assert 20 in ids and 21 in ids and len(ids) == 14 and r["n"] == 17, ids


@test("lua: a fresh meeting or a fresh job of the same kind is let be; two days old, on one tile, it is ended; walking about it is not")
def _():
    env, w, unit, act = world()
    u = unit(1, 36000, job=1)
    unit(2, 100)
    w.meet(1, 2)
    env.report()
    w.now += 1300
    u.job.current_job.id = 10                             # one more MakeCrafts at the same bench
    assert act(1)["freed"] == 0 and w.acts[1].flags.meeting_done is False
    w.now += 1100
    u.pos.x = 110
    assert act(1)["freed"] == 0
    w.now += 1200
    r = act(1)
    assert r["units"][0]["ended"] == ["meeting", "job"], r
    u.counters2.thirst_timer = 36000
    w.acts[1] = None
    w.meet(1, 2)                                          # the same two meet again
    assert act(1)["freed"] == 0 and w.acts[1].flags.meeting_done is False


@test("lua: a noble's meeting that is over, or with a stranger, hides not the one that holds him")
def _():
    env, w, unit, act = world()
    unit(1, 36000), unit(2, 100), unit(3, 100, citizen=False), unit(4, 100)
    w.meet(2, 1).flags.meeting_done = True
    w.meet(3, 1)
    m = w.meet(4, 1)
    env.report()
    w.now += 2400
    assert act(1)["freed"] == 1 and m.flags.meeting_done is True and w.acts[2].flags.meeting_done is False


@test("lua: an order drop_job refuses is not offered; a helper that fails costs nobody the last resort")
def _():
    env, w, unit, act = world()
    u = unit(1, 49000, job=5)
    env.report()
    w.now += 5000
    assert not py(env.report())["list"][0]["can_end"]
    w.U.never_cancelled = None
    u.counters2.thirst_timer = 51000
    row = py(env.report())["list"][0]
    assert row["drink"] is True and not row["can_end"], row
    assert act(1)["watered"] == 1 and u.counters2.thirst_timer == 0


@test("lua: one on his way to a drink is set back only at 60000; hunger from 65000 with food in reach")
def _():
    _env, w, unit, act = world()
    a = unit(1, 55000, job=2)
    assert act(1)["watered"] == 0
    a.counters2.thirst_timer = 60000
    assert act(1)["watered"] == 1
    b = unit(2, 100, hunger=66000)
    assert act(2)["fed"] == 0 and b.counters2.hunger_timer == 66000
    w.meal()
    assert act(2)["fed"] == 1 and (b.counters2.thirst_timer, b.counters2.hunger_timer) == (100, 0)


@test("lua: vampires, no-drink curses, the dead, the away, no citizens, a cell's, a patient of patient_water, no drink in reach: the timer never touched")
def _():
    env, w, unit, act = world()
    for i, (o, word) in enumerate((({"vamp": True}, "vampire"), ({"dry_curse": True}, "vampire"), ({"dead": True}, "dead"), ({"away": True}, "away"),
                                   ({"citizen": False}, "no sane citizen"), ({}, "killer"), ({}, "patient_water")), 1):
        u = unit(i, 60000, **o)
        if word == "killer":
            w.held[i] = "killer"
        if word == "patient_water":
            w.patient[i] = True
        r = act(i)
        assert r["ok"] is False and r["rejected"] is True and word in r["error"] and u.counters2.thirst_timer == 60000, (word, r)
    assert not py(env.report())["list"]
    u = unit(20, 60000, x=99)                              # out of every walk group
    r = act(20)
    assert "no drink" in r["error"] and u.counters2.thirst_timer == 60000, r
    u = unit(21, 60000)
    assert act(21, dry=True)["watered"] == 1 and u.counters2.thirst_timer == 60000


NAME = 'Deler "Pickguarded"'
SITTING = {"thirst": {"thirsty": 1, "dehydrated": 0, "deaths": [], "list": [
    {"id": 7, "name": NAME, "timer": 40000, "reason": "unknown", "x": 109, "y": 160, "z": 168, "drink_group": 1376}]}}


def fort(sec, tick):
    s = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
    return normalize({**s, **sec, "date": {"year": 258, "tick": tick, "month": "Timber", "day": 1, "season": "autumn"}, "civ_alert": True})


def cycle(sec, m, tick):
    p, n = plan(fort(sec, tick), m)
    for q in p:
        PT.note_thirst(q, {"ok": True, "acted": 0, "findings": ["nothing found in the way"]}, m, 258 * 403200 + tick)
    return [q.action for q in p if isinstance(q.action, dict)], n


def held(thirst, **o):
    return {**SITTING, "held_thirst": {"n": 1, "free_thirst": 35000, "bar_thirst": 50000, "bar_hunger": 65000, "list": [
        {"id": 7, "name": NAME, "thirst": thirst, "hunger": 4000, "bar_thirst": 50000, "bar_hunger": 65000, "can_end": ["meeting"],
         "held": {"alarm": True, "in_alarm": False, "tile_age": 40000, "meeting": {"with": "Kogan, mayor", "age": 40000, "flags": ["next_step", "add_delay"],
                  "with_at": "x1 y2 z3", "place_at": "x100 y150 z171", "place_in_alarm": False}}, **o}]}}


@test("brain: the third look is not the last: again after 5 days")
def _():
    m, asked = Memory(), []
    for d in range(12):
        a, _n = cycle(SITTING, m, 250000 + d * 1300)
        asked += [d for x in a if x["type"] == "thirst_probe"]
    assert asked[:3] == [0, 1, 2] and len(asked) >= 4 and asked[3] in (6, 7), asked


@test("brain: the last look's answer lost, or an earlier save loaded: looked at again, not given up")
def _():
    for lose, back in ((True, 0), (False, 9000)):
        m = Memory()
        for d in range(3):
            cycle(SITTING, m, 250000 + d * 1300)
        if lose:
            m.thirst_book["results"].clear()
        a, _n = cycle(SITTING, m, 254000 - back)
        assert any(x["type"] == "thirst_probe" for x in a), (lose, back)


@test("effects: a hunger set back is judged by the dwarf's own number in held_thirst.list")
def _():
    from effects.health_cheap_deaths import _drank
    act, res = {"type": "held_thirst", "units": [7]}, {"units": [{"id": 7, "fed": True, "hunger_before": 66000}]}

    def rep(n, hunger=None, **o):
        return {"thirst": {"list": [], "new_deaths": 0}, "dead": {"deaths": {"n": n, "since_year": 250}},
                "held_thirst": {"list": [] if hunger is None else [{"id": 7, "hunger": hunger}]}, **o}
    assert _drank(rep(1, 66000), rep(1, 66500), act, res) is False
    assert _drank(rep(1, 66000), rep(2, 51000), act, res) is True
    unread = rep(1)
    unread.pop("held_thirst")
    assert _drank(rep(1, 66000), rep(1), act, res) is True and _drank(rep(1, 66000), unread, act, res) is None


@test("brain, the alarm up: held_thirst asked from 35000 with the reading in its words, at 50000 to set back; off: nothing")
def _():
    def sent(sec, off=False):
        PLANNER_CONFIG["safety_held_thirst_on"] = not off
        try:
            p, n = plan(fort(sec, 250000), Memory())
        finally:
            PLANNER_CONFIG["safety_held_thirst_on"] = True
        return [q for q in p if isinstance(q.action, dict) and q.action["type"] == "held_thirst"], n
    now = 258 * 403200 + 250000
    p, _n = sent(held(35700))
    assert len(p) == 1 and p[0].action["units"] == [7], p
    assert "in a meeting with Kogan, mayor for 33 day(s) [next_step, add_delay]" in p[0].reason and "outside the alarm's burrow" in p[0].reason, p[0].reason
    assert not sent(held(35700), off=True)[0] and not sent(held(30000))[0]
    assert not sent(held(36000, tried=now - 1000))[0] and sent(held(36000, tried=now - 2500))[0]
    p, n = sent(held(40000, can_end=[]))
    assert not p and any("nothing there the AI can end; in a meeting" in str(x) for x in n), n
    p, _n = sent(held(51000, can_end=[], drink=True, tried=now - 100))
    assert len(p) == 1 and "cheat" in p[0].reason
    assert not sent(held(51000, can_end=[], drink=False))[0], "no drink in reach"
    assert not sent(held(51000, can_end=[], drink=True, set_at=now - 100))[0]

    def told(**e):
        sec = held(30000)
        sec["held_thirst"]["ended"] = [{"name": NAME, "with": "Kogan", **e}]
        return [str(x) for x in sent(sec)[1] if "ended by the AI" in str(x)]
    assert "6 hour(s) after" in told(tick=now - 400, gone=300)[0] and "does not heed it" in told(tick=now - 1300)[0]
    assert not told(tick=now - 9000, gone=300) and not told(tick=now - 400)


@test("brain: dehydrated after three looks: no call to the player while held_thirst has them; with it off, the call as before")
def _():
    for on in (True, False):
        PLANNER_CONFIG["safety_held_thirst_on"] = on
        try:
            m, sec = Memory(), held(52000, drink=True)
            sec["thirst"] = {**sec["thirst"], "list": [{**SITTING["thirst"]["list"][0], "timer": 52000}]}
            for d in range(4):
                _a, n = cycle(sec, m, 250000 + d * 1300)
        finally:
            PLANNER_CONFIG["safety_held_thirst_on"] = True
        assert any("look at them in the game" in str(x) for x in n) is (not on), (on, n)


@test("wiring: survival, an emergency, transient and critical, a cheat never the strategist's; the module on the bridge's list")
def _():
    import hold_classes as HC
    import planner_never as PN
    import planner_refusal_streak as RS
    from planner_core import EMERGENCY, LIMIT_EXEMPT, NO_COOLDOWN
    assert all("held_thirst" in x for x in (EMERGENCY, LIMIT_EXEMPT, NO_COOLDOWN, PN.CHEAT_ACTIONS, RS.TRANSIENT_RULES,
                                           RS.TRANSIENT_ACTIONS, RS.CRITICAL_RULES))
    assert HC.rule_class("held_thirst") == "survival"
    assert "'ai-held-thirst'" in (ROOT / "lua" / "ai-bridge.lua").read_text(encoding="utf-8")


finish()
