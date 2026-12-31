"""(0.110 1.12, 2.9, 6.1, 6.2) Mood goods put by, patients judged by thirst, the bleeding first, the care judged by the
need, the squads away counted, the soldiers' rest by their worst need. A's report of summer 258: fixtures/f110/health_run200.json.

    python tests/test_110_health_people.py
"""

from __future__ import annotations

import copy
import importlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

from planner import PLANNER_CONFIG, Memory  # noqa: E402
from planner_core import Proposal  # noqa: E402
from features import f_health as FH  # noqa: E402
import planner_care_effect as CE  # noqa: E402

DAY = 1200
REAL = json.loads((ROOT / "tests" / "fixtures" / "f110" / "health_run200.json").read_text(encoding="utf-8"))


def real(**sec):
    s = copy.deepcopy(REAL)
    s.update(sec)
    return s


def ctx(memory=None, now=10**6, **cfg):
    return SimpleNamespace(cfg=dict(PLANNER_CONFIG, **cfg), memory=memory or SimpleNamespace(ext={"health": {}}), now=now)


def ask(rule, s, **kw):
    props, notes = [], []
    rule(s, ctx(**kw), props, notes)
    return [p.action for p in props], notes


# --- the game's side --------------------------------------------------------------------

LUA = r'''
local src, name = ...
local W = {units = {}, items = {}, site = {}, now = 100000, jobs = {}, hosp = {}}
local env = setmetatable({}, {__index = _G})
local function copy(value)
  if type(value) ~= 'table' then return value end
  local out = {}
  for k, v in pairs(value) do out[k] = copy(v) end
  return out
end
local U = {now_tick = function() return W.now end, site_get = function(k, d) return copy(W.site[k]) or d end,
  site_put = function(k, v) if W.nosave then return false end W.site[k] = v end, citizens = function() local o = {} for _, u in pairs(W.units) do if not u.dead then o[#o + 1] = u end end return o end}
env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
env.dfhack = {df2utf = function(s) return s end, units = {getReadableName = function(u) return 'U' .. u.id end, isDead = function(u) return u.dead == true end},
  buildings = {findAtTile = function(p) return p.x >= 60 and {getType = function() return 1 end} or nil end, findCivzonesAt = function(p) return p.x >= 50 and {{id = 9}} or {} end},
  job = {getWorker = function(j) return j.worker end, getGeneralRef = function(j) return j.patient and {getUnit = function() return j.patient end} or nil end},
  items = {getPosition = function(it) return it.x or 1, 1, 1 end}, maps = {getWalkableGroup = function(p) return p.x >= 200 and 9 or 1 end},
  matinfo = {decode = function(it) return {getToken = function() return it.tok end} end}}
env.df = {unit = {find = function(id) return W.units[id] end}, item = {find = function(id) for _, l in pairs(W.items) do for _, it in ipairs(l) do if it.id == id then return it end end end end},
  building_type = {Bed = 1, TractionBench = 2}, mood_type = {Fell = 4}, general_ref_type = {UNIT_PATIENT = 1}, job_type = {'RecoverWounded', 'Suture', 'Sleep'},
  global = {world = {items = {other = W.items}, jobs = {list = {}}}}}
env.reqscript = function(n)
  if n == 'ai-util' then return U end
  if n == 'ai-health' then return {hospital_zones = function() return {[9] = true} end} end
  if n == 'ai-feat-donow' then return {held = function() return W.held or {} end, want = function(c, js) if c == 'wounded' then W.first = {} else W.first[#W.first + 1] = '|' end for _, j in ipairs(js) do W.first[#W.first + 1] = j.id end return {first = #js, waiting = 0, already = 0} end} end
  if n == 'ai-feat-moods' then return {fort_group = function() return 1 end} end
  if n == 'ai-moods' then return {CLOTH_DIM = 10000, cloth_kind = function(it) return it.cloth end, item_standing = function(it) return it.flags.forbid and 'forbidden' or 'free' end} end
end
W.items.CLOTH, W.items.ROUGH = {}, {}
assert(load(src, name, 't', env))()
function W.unit(id, x, o)
  local u = {id = id, pos = {x = x, y = 1, z = 1}, mood = o.mood or -1, body = {wounds = {}, blood_count = o.blood or 100, blood_max = 100},
             health = {flags = {needs_healthcare = o.care == true}}}
  if o.bleeds then u.body.wounds = {{parts = {{bleeding = 5}}}} end
  W.units[id] = u
  return u
end
function W.job(id, t, patient, worker)
  local l = env.df.global.world.jobs.list
  while l.next do l = l.next end
  l.next = {item = {id = id, job_type = t, patient = patient, worker = worker, flags = {}}}
  return l.next.item
end
function W.cloth(id, kind, dim) local it = {id = id, cloth = kind, flags = {}, getTotalDimension = function() return dim or 10000 end}
  table.insert(W.items.CLOTH, it) return it end
function W.glass(id, tok) local it = {id = id, tok = tok, flags = {}} table.insert(W.items.ROUGH, it) return it end
return env, W
'''


def world(name):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, w = lua.execute(LUA, (ROOT / "lua" / f"{name}.lua").read_text(encoding="utf-8"), name)
    return env, w, lua.table_from


@test("lua wounded: a wait runs from the first look hurt to the first in the hospital; the dead while waiting counted; well again without a bed: no wait")
def _():
    env, w, t = world("ai-wounded")
    a, b, c = w.unit(1, 5, t({"care": True, "bleeds": True, "blood": 40})), w.unit(2, 5, t({"care": True})), w.unit(3, 5, t({"care": True}))
    r = env.report()
    assert r.waiting == 3 and r.bleeding == 1 and r.list[1].id == 1 and r.list[1].blood == 40 and r.n == 0
    a.pos.x = 55                         # on the hospital's floor: no bed yet
    assert env.report().waiting == 3
    w.now += 500
    a.pos.x, b.dead, c.health.flags.needs_healthcare = 60, True, False
    r = env.report()
    assert (r.waiting, r.n, r.mean_hours, r.died, r.healed) == (0, 1, 10, 1, 1), dict(r)
    assert r.waits[1].bled is True and r.worst_hours == 10


@test("lua wounded_first: the emptiest of blood first, carried before stitched, then the fallen; a sleeper's job or a taken one never")
def _():
    env, w, t = world("ai-wounded")
    a, b, c = w.unit(1, 5, t({"care": True, "bleeds": True, "blood": 70})), w.unit(2, 5, t({"care": True, "bleeds": True, "blood": 30})), w.unit(3, 5, t({"care": True}))
    w.job(10, 1, c), w.job(11, 1, a), w.job(12, 2, b), w.job(13, 1, b), w.job(14, 3, b), w.job(15, 1, a, "Urist"), w.job(16, 2, c)
    assert env.report().first == 4
    assert env.first(t({})).ok and list(w.first.values()) == [13, 12, 11, "|", 10], list(w.first.values())
    w.held = t({"13": True, "12": True, "11": True})           # waiting their turn: not asked for again
    assert env.report().first == 1


@test("lua donow: those who only can't walk don't take the cells' places; of the bleeding the emptiest goes before one marked earlier")
def _():
    from test_109_donow import Fort, on
    f = Fort(workers=4)
    old, cells = f.jobs(2), f.jobs(2)
    f.ask("fallen", old, whole=True)
    f.ask("cells", cells)
    assert (on(cells), on(old)) == (2, 0)
    f.finish(*cells)
    a, b, c = f.jobs(3)
    f.ask("wounded", [a, b], whole=True)
    assert a.flags.do_now and b.flags.do_now
    f.ask("wounded", [c, b, a], whole=True)
    assert c.flags.do_now and b.flags.do_now and not a.flags.do_now


@test("lua mood_keep: whole silk and green glass forbidden up to the number, counted once, let go when a mood begins, by the look itself")
def _():
    env, w, t = world("ai-mood-keep")
    s = [w.cloth(i, "silk") for i in range(1, 6)]
    part, plant, clear, green = w.cloth(7, "silk", 4000), w.cloth(8, "plant"), w.glass(9, "GLASS_CLEAR:X"), w.glass(10, "GLASS_GREEN:X")
    dwarf = w.unit(1, 5, t({}))
    r = env.keep(t({"silk": 3, "glass": 2}))
    assert r.ok and (r.silk, r.glass) == (3, 1) and sum(bool(x.flags.forbid) for x in s) == 3 and green.flags.forbid
    assert not (part.flags.forbid or plant.flags.forbid or clear.flags.forbid)
    assert env.keep(t({"silk": 3, "glass": 2})).ok is False and env.ids()["10"] == "glass"
    dwarf.mood = 7                       # insane: no strange mood
    env.ensure()
    assert green.flags.forbid
    dwarf.mood = 0
    env.ensure()
    assert not any(x.flags.forbid for x in s) and not green.flags.forbid and env.report().silk == 0


@test("lua mood_keep: what lies shut off doesn't count, the next in reach is put by; a record not saved forbids nothing")
def _():
    env, w, t = world("ai-mood-keep")
    s = [w.cloth(i, "silk") for i in range(1, 7)]
    w.nosave = True
    assert env.keep(t({"silk": 3})).ok is False and not any(x.flags.forbid for x in s)
    w.nosave = None
    assert env.keep(t({"silk": 3})).kept == 3
    for x in s[:3]:
        x.x = 250
    r = env.report()
    assert (r.silk, r.far) == (0, 3)
    r = env.keep(t({"silk": 3}))              # those shut off let go: none stays forbidden for good, none is hoarded
    assert (r.kept, r.let_go) == (3, 3) and [bool(x.flags.forbid) for x in s] == [False] * 3 + [True] * 3
    assert env.keep(t({"release": True})).released == 3 and not any(x.flags.forbid for x in s)


@test("lua mood_keep: a refused reserve swap keeps the original silk reserved for a retry")
def _():
    env, w, t = world("ai-mood-keep")
    old, replacement = w.cloth(1, "silk"), w.cloth(2, "silk")
    assert env.keep(t({"silk": 1})).kept == 1 and old.flags.forbid
    old.x = 250
    trial = env.keep(t({"silk": 1, "dry_run": True}))
    assert (trial.kept, trial.let_go) == (1, 1) and old.flags.forbid and not replacement.flags.forbid
    w.nosave = True
    refused = env.keep(t({"silk": 1}))
    assert refused.ok is False and old.flags.forbid and not replacement.flags.forbid
    assert dict(env.ids()) == {"1": "silk"} and env.report().far == 1
    w.nosave = False
    retry = env.keep(t({"silk": 1}))
    assert (retry.kept, retry.let_go) == (1, 1) and not old.flags.forbid and replacement.flags.forbid
    assert dict(env.ids()) == {"2": "silk"}


@test("lua patient_water: whoever lies unconscious in traction is a patient too")
def _():
    src = (ROOT / "lua" / "ai-patient-water.lua").read_text(encoding="utf-8")
    assert "t == 'TractionBench'" in src


# --- 1.12 ---------------------------------------------------------------------------------

@test("mood_keep: put by when there is more to be had, let go in a mood or switched off; the caravans asked for 5 silk and 4 glass")
def _():
    st = {"silk": 2, "glass": 0}
    assert ask(FH.mood_keep_rule, real(mood_keep={"silk": 0, "glass": 0, "moody": False}, mood_stock=st))[0] == [
        {"type": "mood_keep", "silk": 3, "glass": 2}]
    assert ask(FH.mood_keep_rule, real(mood_keep={"silk": 2, "glass": 0, "moody": False}, mood_stock=st))[0] == []
    for kw in ({"moody": True}, {}):
        off = {} if kw else {"health_moods_on": False}
        assert ask(FH.mood_keep_rule, real(mood_keep={"silk": 2, "glass": 0, "moody": False, **kw}, mood_stock=st), **off)[0] == [
            {"type": "mood_keep", "release": True}]
    import planner_mood_kit as MK
    assert MK.kit_want(REAL, PLANNER_CONFIG, "silk_cloth", 3) == 5 and MK.kit_want(REAL, PLANNER_CONFIG, "green_glass", 3) == 4
    assert MK.kit_want(REAL, dict(PLANNER_CONFIG, health_moods_on=False), "silk_cloth", 3) == 3
    assert MK.kit_want(REAL, PLANNER_CONFIG, "yarn_cloth", 3) == 3


@test("a failed mood is told with what it lacked; a finished one is no failure")
def _():
    book = {}
    lack = [{"item": "CLOTH", "flags": ["silk"], "quantity": 1}]
    m = {"unit_id": 5, "name": "Asen", "craft": True, "missing": lack, "workshop": "Jewelers", "mood": "Fey"}
    FH.mood_ends(real(moods={"list": [m, dict(m, unit_id=6, missing=[]), dict(m, unit_id=7)]}), book, 0)
    out = FH.mood_ends(real(moods={"list": [{"unit_id": 5, "craft": False, "mood": "Raving"}]}), book, 30 * DAY)
    assert [(r["failed"], r["days"]) for r in out] == [(True, 30), (False, 30), (True, 30)]
    assert "silk" in out[0]["missing"][0].lower(), out
    assert FH.mood_ends(real(moods={"list": []}), book, 31 * DAY) == []


@test("patients: a job asked is no drink: only the lower number counts; three days higher after two askings is said")
def _():
    m = SimpleNamespace(ext={"health": {}})

    def s(t):
        return real(thirst={"list": [{"id": 7, "name": "Sigun", "timer": t, "can_stand": False}]})
    for i, t in enumerate((40000, 42000, 44000)):
        assert FH.patients(s(t), m.ext["health"], i) == []
        FH.record({"type": "thirst_patient", "unit_id": 7}, {"ok": True}, m, 0)
    assert "has not drunk" in ask(FH.patient_note, s(44000), memory=m)[1][0]
    got = FH.patients(s(900), m.ext["health"], 9)
    assert got[0]["drank"] and got[0]["asked"] == 3 and ask(FH.patient_note, s(900), memory=m)[1] == []


# --- 2.9 ---------------------------------------------------------------------------------

@test("wounded: the jobs first while there are any; old infections are left alone; many infected: soap counted once; no diagnoser: one named past the give-up")
def _():
    sec = {"first": 2, "waiting": 1, "list": [{"name": "Urist", "hours": 9, "bleeding": True, "blood": 55}], "n": 0}
    acts, notes = ask(FH.wounded_rule, real(wounded=sec))
    assert acts == [{"type": "wounded_first"}] and "55% of the blood" in notes[0]
    assert ask(FH.wounded_rule, real(wounded=sec), health_wounded_on=False) == ([], [])
    from planner_bedrest import rediag_allowed
    assert rediag_allowed({"stats": {}}, PLANNER_CONFIG)      # three tries a fort (bed_rest_rediag_give_up), then left alone
    assert not rediag_allowed({"stats": {"rediag_failed": 3}}, PLANNER_CONFIG)
    from planner_care import _infection_rule
    props = []
    _infection_rule({"infection": {"infected": 4, "untreated": 4, "hospital_zones": 1, "diagnosers": 0, "failed": 99, "helped": 0}},
                    PLANNER_CONFIG, props, [])
    assert [p.rule for p in props] == ["care_diagnose"], props
    from planner_industry import _soap_rule

    def soap(**cfg):
        s = {"supplies": {"ash": 5, "soap": 3, "lye": 0, "tallow": 4, "fat": 0, "buckets": 3}, "stocks": {"wood": 50}, "projects": {"open": []},
             "locations": {"list": [{"type": "HOSPITAL", "id": 1, "have": {"soap": 450}, "want": {"soap": 750}}]},
             "buildings": {"workshops": {"Ashery": 1, "SoapMaker": 1, "Kitchen": 1}, "furnaces": {"WoodFurnace": 1}},
             "health": {"infected": 40}, "orders": []}
        p = []
        _soap_rule(s, dict(PLANNER_CONFIG, soap_keep=5, soap_keep_max=5, **cfg), p, [], lambda *_: None, SimpleNamespace(fat_ban=False))
        return {x.rule for x in p}
    assert "fat_ban" in soap() and "fat_ban" not in soap(health_wounded_on=False), (soap(), soap(health_wounded_on=False))


# --- 6.1 ---------------------------------------------------------------------------------

def with_need(badly, soldiers, need="BeWithFriends"):
    s = real()
    s["needs"]["needs"][need] = {"badly": badly, "badly_soldiers": soldiers, "distracted": badly, "have": 90}
    return s


@test("care: judged on the group it serves 28 days on; two that changed nothing and it rests 84 days, then is tried again")
def _():
    book = {}
    s = with_need(56, 37)                       # A: 19 of 36 civilians
    CE.judge(book, s, 0)
    now = 0
    for turn in (1, 2):
        assert CE.opened(book, {"type": "recreation", "max": 8}, now) and not CE.opened(book, {"type": "recreation"}, now)
        assert CE.judge(book, s, now + 27 * DAY) == []
        now += 28 * DAY
        r = CE.judge(book, with_need(46, 27), now)      # ten soldiers better off: not the burrow's doing
        assert r[0]["verdict"] == "none" and r[0]["whom"] == "civilians", r
        s = with_need(46, 27)
    p = Proposal("recreation", {"type": "recreation", "max": 8}, "x", 4)
    assert r[0]["rests_days"] == 84 and "rests 84 days" in CE.held(book, p, now)
    assert CE.held(book, Proposal("recreation", {"type": "recreation", "release": True}, "x", 4), now) == ""
    assert CE.held(book, p, now + 84 * DAY) == ""
    assert CE.verdict(30, 20) == "helped" and CE.verdict(30, 36) == "hurt" and CE.verdict(1, 0) == "met"


@test("care: nothing to better is no failure; trinkets for one breaking down go on while the general giving rests")
def _():
    book, now = {}, 0
    s = with_need(1, 0, "AcquireObject")
    CE.judge(book, s, now)
    for _i in range(3):
        CE.opened(book, {"type": "give_trinkets"}, now)
        now += 28 * DAY
        assert CE.judge(book, s, now)[0]["verdict"] == "met"
    assert not book["rest"]
    book["rest"] = {"give_trinkets": now + DAY}
    book["wants"] = True
    a = {"type": "give_trinkets"}
    assert CE.held(book, Proposal("needs_trinkets", a, "x", 5), now) and not CE.held(book, Proposal("stress_care", a, "x", 5), now)


@test("care: trinkets for one breaking down open no trial of the whole fort's need (r3), the general giving does")
def _():
    import features
    for rule, n in (("stress_care", 0), ("needs_trinkets", 1)):
        m = SimpleNamespace(ext={"health": {"care": {"now": {"AcquireObject/all": 20.0}}}})
        features.record({"type": "give_trinkets", "max": 3}, {"ok": True}, m, 1000, PLANNER_CONFIG, rule)
        assert len(m.ext["health"]["care"].get("open") or {}) == n, rule


@test("care: a rested burrow lets its members out; trinkets only from 3 badly on until nobody is; off: nothing touched")
def _():
    m = SimpleNamespace(ext={"health": {"care": {"rest": {"recreation": 10**6 + 9 * DAY}, "wants": False}}})
    props = [Proposal("recreation", {"type": "recreation", "max": 8, "days": 28}, "x", 4), Proposal("needs_trinkets", {"type": "give_trinkets"}, "x", 5),
             Proposal("stress_care", {"type": "give_trinkets"}, "x", 5)]
    got = list(props)
    FH.care_filter(real(), ctx(memory=m), got, [])
    assert [(p.rule, p.action.get("release")) for p in got] == [("recreation", True), ("stress_care", None)], got
    got = list(props)
    FH.care_filter(real(), ctx(memory=m, health_care_on=False), got, [])
    assert got == props
    book = {}
    for badly, some, want in ((0, 7, None), (3, 7, True), (1, 7, True), (0, 5, False), (2, 9, False)):
        s = real()
        s["needs"]["needs"]["AcquireObject"] = {"badly": badly, "distracted": some}
        CE.judge(book, s, 0)
        assert book.get("wants") is want, (badly, some, book.get("wants"))


@test("care: through the loader's hooks: a reply opens it, the verdict comes to the journal and the notes; an older save drops it")
def _():
    m = SimpleNamespace(ext={"health": {}})
    s = with_need(56, 37)
    now = FH.abs_tick(s)
    FH.note_cycle(s, m, PLANNER_CONFIG)
    FH.record({"type": "recreation", "max": 8}, {"ok": True}, m, now)
    m.ext["health"]["care"]["open"]["recreation"]["at"] -= 28 * DAY
    notes = FH.note_cycle(with_need(38, 37), m, PLANNER_CONFIG)
    assert any("recreation helped" in n for n in notes), notes
    assert FH.journal(s, m)[0]["kind"] == "care" and FH.journal(s, m) == []
    m.ext["health"]["care"]["open"]["recreation"] = {"at": now + 5, "was": 50}
    FH.note_cycle(s, m, PLANNER_CONFIG)
    assert not m.ext["health"]["care"]["open"]
    json.dumps(m.ext)


@test("social places: a raid of 30 away shuts no tavern (it did: 26 of 33 closings); the fort really smaller does")
def _():
    from planner_social_places import social_places_plan
    s = {"dwarves": {"total": 75, "away": 30}, "society": {"recreation": {}}, "locations": {"list": [
        {"id": i, "type": k, "zones": [i], "any_deity": True} for i, k in enumerate(["INN_TAVERN"] * 3 + ["TEMPLE"] * 3)]}}
    assert social_places_plan(s, PLANNER_CONFIG) is None
    assert social_places_plan(s, dict(PLANNER_CONFIG, health_care_on=False))["taverns"] == 2
    s["dwarves"]["away"] = 0
    assert social_places_plan(s, PLANNER_CONFIG)["taverns"] == 2


# --- 6.2 ---------------------------------------------------------------------------------

def rest(**cfg):
    from planner_leisure import war_leisure_rule
    s = real()
    s["others_on_map"], s["civ_alert"] = {"threats": []}, False
    s["dwarves"]["stress"] = {"unhappy": 30, "miserable": 5}
    for q in s["military"]["squads"]:
        q.update(ai_uniform=True, ai_orders=None, orders=0, sheltering=None, routine="Constant training")
    props = []
    war_leisure_rule(s, dict(PLANNER_CONFIG, **cfg), props, Memory())
    return props


@test("soldiers: A's own summer 258: 26 long to train, more lack friends, drink or prayer: a squad rests (it never did)")
def _():
    got = rest()
    assert [p.rule for p in got] == ["war_leisure"], got
    assert rest(health_soldiers_on=False) == []


def three(*routines, **more):
    s = real()
    s["military"]["squads"] = [{"id": i, "name": f"S{i}", "members": 5, "routine": r, **more.get(f"q{i}", {})} for i, r in enumerate(routines, 1)]
    return s


def order(sid, routine, prio=4):
    return Proposal("train", {"type": "squad_routine", "squad_id": sid, "routine": routine}, "x", prio)


@test("soldiers: crafting missed by most, no squad short of company: the one longest without a month off rests, one in three")
def _():
    import planner_off_duty as OD
    s = real()
    assert OD.worst_need(s) == ("CraftObject", 40)
    for row in s["society"]["recreation"]["squads"].values():
        row.update(short=0, short_np=0)
    s["needs"]["needs"]["MartialTraining"]["badly_soldiers"] = 0
    global REAL
    keep, REAL = REAL, s
    try:
        got = rest()
        assert len(got) == 1 and "badly miss CraftObject" in got[0].reason and "another squad trains" in got[0].reason, got
        assert rest(health_soldiers_on=False) == []
        s["needs"]["needs"]["MartialTraining"]["badly_soldiers"] = 41        # more long to train
        assert rest() == []
    finally:
        REAL = keep


@test("off duty, one owner: one routine a squad, no rest under an order or in a danger, the last squad trains on; back to training always")
def _():
    import planner_off_duty as OD
    con = "Constant training"

    def left(s, *ps, **kw):
        ps, notes = list(ps), []
        OD.settle(s, PLANNER_CONFIG, ps, notes, kw.get("danger", False), kw.get("all_may", False))
        assert bool(notes) == kw.get("said", True), notes
        return [(p.action.get("squad_id"), p.action.get("routine")) for p in ps]
    assert left(three(con, con), order(1, "Ready"), order(1, con, 2)) == [(1, con)]
    assert left(three("Ready", con), order(1, "Ready", 3), order(1, con, 4), danger=True) == [(1, con)]
    # a pair is no guard, nor is a squad out under an order: the one squad of five trains on
    assert left(three("Ready", con, con, q3={"members": 2}), order(2, "Ready"), order(3, "Ready", 5)) == [(3, "Ready")]
    assert left(three(con, con, q2={"orders": 1}), order(1, "Ready")) == []
    assert left(three(con, con, con, con, q1={"orders": 1}, q2={"sheltering": True}), *[order(i, "Ready") for i in (1, 2, 3)]) == [(3, "Ready")]
    assert left(three(con, "Ready"), order(1, "Ready"), order(2, con), danger=True) == [(2, con)]
    assert left(three(con, "Ready"), order(1, "Ready")) == []
    assert left(three(con, "Ready"), order(1, "Ready"), order(2, con), said=False) == [(1, "Ready"), (2, con)]
    assert left(three(con, con), order(1, "Off duty"), order(2, "Off duty"), all_may=True, said=False) == [(1, "Off duty"), (2, "Off duty")]
    assert OD.off_squads(three("Ready", con, "Off duty", q3={"ai_orders": "x"}), PLANNER_CONFIG) == {1: 5}


@test("no shell, water to fish in and no fishery: one is built, once, in its turn; a mood that asks for a shell gets it at once")
def _():
    def ask_shell(shops=None, water=5, raw=0, props=(), **cfg):
        s = real(mood_stock={"shells": 0}, labor={"fish_water": water}, stocks={"raw_fish": raw}, projects={"open": []},
                 buildings={"workshops": {"Still": 1, **(shops or {})}}, civ_alert=False)
        out, notes = list(props), []
        c = ctx(**cfg)
        c.citizens = 60
        FH.shells_rule(s, c, out, notes)
        return [p.rule for p in out], notes
    assert ask_shell() == (["mood_shells"], []) and ask_shell(water=0) == ([], [])
    assert ask_shell({"Fishery": 1}, raw=9)[0] == [] and "9 raw fish" in ask_shell({"Fishery": 1}, raw=9)[1][0]
    assert ask_shell(health_moods_on=False) == ([], [])
    p = Proposal("fishery", {"type": "start_project", "kind": "workshops", "shops": ["Fishery"]}, "x", 3)
    assert ask_shell(props=[p]) == (["fishery"], [])
    import planner_moods as PM

    def make(water, **cfg):
        s = real(labor={"fish_water": water}, stocks={}, projects={"open": []}, buildings={"workshops": {"Still": 1}})
        return PM._mood_make(s, {"item": "CORPSEPIECE", "flags": ["shell"], "quantity": 1}, "shell", Memory(), dict(PLANNER_CONFIG, **cfg),
                             mood={"unit_id": 5})
    acts, why = make(5)
    assert "Fishery" in str(acts) and why is None, (acts, why)
    for acts, why in (make(0), make(5, health_moods_on=False)):
        assert acts == [] and "no shell" in why, (acts, why)


@test("the effect files: every action known to the bridge or the planner, checks and measures answer None on nothing")
def _():
    lua = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in (ROOT / "lua").glob("ai-*.lua"))
    for name in ("health_bodies", "health_cheap_deaths", "health_wounded", "health_care", "health_soldiers"):
        e = importlib.import_module(f"effects.{name}")
        assert e.SWITCH in FH.CONFIG and e.DONE and e.PACKAGE
        for x in e.EFFECTS:
            assert x["action"] in lua and x["check"]({}, {}, {"type": x["action"]}, {}) is None, x
        for x in e.MEASURES:
            assert x["read"]({}) is None, x
            v = x["read"](REAL)
            assert v is None or isinstance(v, (int, float)), x
    from effects import health_cheap_deaths as H, health_care as C
    a, b = ({"thirst": {"list": [{"id": 7, "timer": t}]}} for t in (40000, 41000))
    act = {"type": "thirst_patient", "unit_id": 7}
    assert H._drank(a, b, act, {}) is False and H._drank(b, a, act, {}) is True
    assert C.badly("BeWithFriends")(REAL) == 53.3

    # patient_water: whom the bridge passed by is not credited; gone from the list is alive only where nobody died
    def rep(rows, **o):
        return {"patient_water": {"list": rows}, "thirst": {"list": [], **o}}
    act = {"type": "patient_water", "units": [7, 8]}
    res = {"ok": True, "units": [{"id": 7, "watered": True, "thirst_before": 50000}], "skipped": [{"id": 8}]}
    assert H._drank({}, rep([{"id": 7, "thirst": 900}]), act, res) is True
    dead = lambda n, y=250: {"dead": {"deaths": {"n": n, "since_year": y}}}  # noqa: E731
    gone = lambda before, after, thirsted=0: H._drank(before, dict(rep([], new_deaths=thirsted), **after), act, res)  # noqa: E731
    assert gone(dead(1), dead(1)) is True and gone(dead(1), dead(1), thirsted=1) is None
    # (r3) off every list with one more dead, of whatever: no word that the patient drank; nor where the dead are not read
    assert gone(dead(1), dead(2)) is None and gone({}, {}) is None and gone(dead(3), dead(1, 251)) is None
    fed = {"units": [{"id": 7, "fed": True, "hunger_before": 60000}]}
    assert H._drank({}, rep([{"id": 7, "thirst": 1, "hunger": 61000}]), act, fed) is False
    assert H._drank({}, rep([], new_deaths=0), act, fed) is None           # (nobody died of thirst: of hunger?)
    m = SimpleNamespace(ext={"health": {"thirst": {"7": {"n": 0}, "8": {"n": 0}}}})
    FH.record(act, res, m, 0)
    assert [m.ext["health"]["thirst"][k]["n"] for k in "78"] == [1, 0]
    from effects import health_wounded as HW

    def w(ids, waits=()):
        return {"wounded": {"waiting": len(ids), "died": 0, "list": [{"id": i, "bleeding": True} for i in ids],
                            "waits": [{"id": i, "at": t} for i, t in waits]}}
    assert HW._fetched(w([1, 2]), w([2]), {}, {}) is False             # one pushed off the list of twelve: no admission
    assert HW._fetched(w([1]), w([]), {}, {}) is None
    assert HW._fetched(w([1], [(1, 5)]), w([], [(1, 5)]), {}, {}) is None
    assert HW._fetched(w([1], [(1, 5)]), w([], [(1, 5), (1, 90)]), {}, {}) is True


if __name__ == "__main__":
    finish()
