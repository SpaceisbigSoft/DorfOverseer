"""(0.112, 4.4 and 2.10) A private fort's hospital shut to visitors, petitions for an artifact or a service answered, guest
rooms for residents, and the guests who are more than they seem.

    python tests/test_112_open_fort.py

The reports are the night's own (tests/fixtures/f110/states); test_110_taverns_doors' Fort answers the doors.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

import planner_openfort as O  # noqa: E402
import planner_taverns as T  # noqa: E402
from digest import normalize  # noqa: E402
from effects import openfort as EO, taverns as ET  # noqa: E402
from planner import PLANNER_CONFIG as CFG, note_cycle, plan  # noqa: E402
from test_110_taverns_doors import OPEN, RES, Fort  # noqa: E402


def look(f, rule=None, cfg=CFG, days=1.0, **sec):
    """What one rule (or the whole planner) says on the fort's report with these sections laid over it."""
    f.s.update(copy.deepcopy(sec))
    f.pass_days(days)
    s = normalize(copy.deepcopy(f.s))
    note_cycle(s, f.m)
    if rule is None:
        return plan(s, f.m, cfg)[:2]
    props, notes = [], []
    rule(s, SimpleNamespace(memory=f.m, cfg=cfg), props, notes)
    return props, notes


def hospital(f):
    return next(e for e in f.s["locations"]["list"] if e["type"] == "HOSPITAL")


def done(f, a, reply):
    O.record(a, dict({"ok": True}, **reply), f.m, f.m.ext["taverns"], f.now())


# --- the hospital -------------------------------------------------------------------------

@test("a private fort: the hospital, open to all in every kept report, is shut to visitors, residents still let in; once shut, nothing more")
def _():
    f = Fort("private", outsiders=-80)
    h = hospital(f)
    assert "VISITORS_ALLOWED" in h["flags"], "as the game made it"
    a = [p.action for p in look(f)[0] if p.action.get("hospital")]
    assert a == [{"type": "location_access", "ids": [h["id"]], "visitors": False, "hospital": True, "door": "residents"}], a
    assert not look(f, O.hospital_rule, cfg=dict(CFG, taverns_hospital_on=False))[0]
    before = copy.deepcopy(f.s)
    h["flags"] = list(RES)
    done(f, a[0], {"changed": [h["id"]]})
    assert not look(f, O.hospital_rule)[0] and ET._doors(before, f.s, a[0], {}) is True and ET.private_open(before) == 1


@test("a fort open to visitors: its hospital is let be; one the AI shut is opened with the line; opened by you it stays yours")
def _():
    f = Fort("open", outsiders=60)
    assert not look(f, O.hospital_rule)[0]
    h = hospital(f)
    h["flags"] = list(RES)
    assert not look(f, O.hospital_rule)[0], "shut by you: left alone"
    f = Fort("private", outsiders=60)
    h = hospital(f)
    a = look(f, O.hospital_rule)[0][0].action
    done(f, a, {"changed": [h["id"]]})
    h["flags"] = list(OPEN)
    assert not look(f, O.hospital_rule)[0], "opened again by you"
    h["flags"] = list(RES)
    f.s["settings"]["taverns"] = "open"
    a = look(f, O.hospital_rule)[0]
    assert a and a[0].action["visitors"] is True and a[0].action["door"] == "everybody", a


# --- petitions ----------------------------------------------------------------------------

def asked(f, *rows, cfg=CFG, **more):
    return look(f, O.asks_rule, cfg=cfg, petitions=dict({"orders": {}, "pending": list(rows)}, **more))


QUESTER = {"id": 41, "type": "RetrieveArtifact", "days": 1, "artifact": 7, "artifact_name": "Nettlewalk", "here": True, "name": "Len",
           "applicant": {"unit": 5, "hf": 9, "on_map": True}}


@test("a quester's petition is refused, never agreed to, and his artifact is at risk from then on; a service: taken from one of our own only")
def _():
    f = Fort("open", outsiders=60)
    p, _n = asked(f, QUESTER)
    assert [x.action for x in p] == [{"type": "answer_petition", "id": 41, "accept": False, "sought": "Nettlewalk"}]
    done(f, p[0].action, {"declined": True})
    assert f.m.artifacts_sought == {"Nettlewalk": f.now()}
    offer = {"id": 42, "type": "OfferService", "name": "Urist", "applicant": {"unit": 6}}
    assert asked(f, offer)[0][0].action["accept"] is False and asked(f, dict(offer, own=True))[0][0].action["accept"] is True
    assert not asked(f, {"id": 43, "type": "Parley"})[0] and not asked(f, QUESTER, screen_busy="open")[0]
    assert not asked(f, QUESTER, cfg=dict(CFG, taverns_asks_on=False))[0]


# --- rooms --------------------------------------------------------------------------------

def rooms(f, free, wanted, cfg=CFG, **res):
    f.s["homes"] = dict(f.s.get("homes") or {}, free_bedrooms=free, rooms_wanted=wanted)
    r = dict({"n": 3, "rooms": 0, "taken": 0, "roomless": 3}, **res)
    p, n = look(f, O.rooms_rule, cfg=cfg, guests={"residents": r, "marked": [], "marked_n": 0})
    return (p[0].action if p else None), n


@test("a room for each resident without one, two free ones always left; back when citizens lack one; no residents, nothing asked")
def _():
    f = Fort("private", outsiders=60)
    assert rooms(f, 9, 0)[0] is None, "no tavern lets them in"
    f = Fort("open", outsiders=60, flags=OPEN)
    assert rooms(f, 9, 0)[0] == {"type": "rent_rooms", "n": 3} and rooms(f, 4, 0)[0]["n"] == 2
    a, notes = rooms(f, 2, 0)
    assert a is None and "no bedroom can be spared" in notes[0]
    assert rooms(f, 9, 0, rooms=3)[0] is None, "as many empty guest rooms as residents: DF gives them out"
    assert rooms(f, 0, 2, rooms=3, taken=1)[0] == {"type": "rent_rooms", "n": 2, "back": True}
    assert rooms(f, 9, 0, n=0, roomless=0)[0] is None and rooms(f, 9, 0, n=0, roomless=0, rooms=4)[0] == {"type": "rent_rooms", "n": 4, "back": True}
    assert rooms(f, 9, 0, cfg=dict(CFG, taverns_rooms_on=False))[0] is None
    g = lambda n: {"guests": {"residents": {"rooms": n}}}  # noqa: E731
    assert EO._rented(g(0), g(3), {}, {}) is True and EO._rented(g(3), g(3), {"back": True}, {}) is False and EO._rented({}, g(3), {}, {}) is None


# --- who is among them ----------------------------------------------------------------------

@test("a vampire among the visitors shuts the doors until a week after; a plotter's artifact is at risk; all are named; switch off: nobody")
def _():
    f = Fort("open", outsiders=60, flags=OPEN)
    who = {"marked": [{"id": 5, "name": "Inod", "kinds": ["vampire", "disguised"]},
                      {"id": 6, "name": "Len", "kinds": ["thief"], "artifact": "Nettlewalk"}], "marked_n": 2, "residents": {}}
    notes = look(f, O.marked_note, guests=who)[1]
    assert "Inod is a vampire" in notes[0] and "Len is after Nettlewalk" in notes[0]
    assert "Nettlewalk" in f.m.artifacts_sought
    s = normalize(copy.deepcopy(f.s))
    assert T.heard(s, CFG) == "vampire" and T.heard(s, dict(CFG, taverns_marked_on=False)) is None
    assert "vampire" in T.shut_cause(s, f.m, CFG)[2]
    shut = [p.action for p in look(f)[0] if p.action.get("type") == "location_access"]
    assert shut and all(a["visitors"] is False for a in shut), shut
    f.s["guests"] = {"marked": [], "marked_n": 0}
    f.pass_days(9)
    assert T.shut_cause(normalize(copy.deepcopy(f.s)), f.m, CFG) is None


# --- the game's side ------------------------------------------------------------------------

LUA = r'''
local src = ...
local W = {units = {}, zones = {}, site = {}, now = 50000, hf = {}, arts = {}, agreements = {}}
local function vec(t) local v, n = {}, #t for i = 1, n do v[i - 1] = t[i] end
  return setmetatable(v, {__len = function() return n end, __index = {insert = function(_, at, x) rawset(v, n, x) n = n + 1 end,
    erase = function(_, i) for k = i, n - 2 do rawset(v, k, rawget(v, k + 1)) end rawset(v, n - 1, nil) n = n - 1 end}}) end
W.vec = vec
local real = ipairs
local env = setmetatable({ipairs = function(t) local m = getmetatable(t) if not (m and m.__len) then return real(t) end
  local i = -1 return function() i = i + 1 if i < #t then return i, rawget(t, i) end end end}, {__index = _G})
local U = {now_tick = function() return W.now end, report_units = function() return W.units end, site_get = function(k, d) return W.site[k] or d end,
  site_put = function(k, v) W.site[k] = v end}
local is = function(k) return function(u) return u[k] == true end end
env.dfhack = {df2utf = function(s) return s end, translation = {translateName = function(n) return n end}, world = {getCurrentSite = function() return W.fort end},
  units = {isActive = function(u) return not u.gone end, isAlive = function(u) return not u.dead end, isDead = is 'dead', isVisiting = is 'visitor', isMerchant = is 'merchant',
    isDiplomat = is 'diplomat', isCitizen = is 'citizen', isResident = is 'resident', isBloodsucker = is 'vampire', getReadableName = function(u) return 'U' .. u.id end,
    getIdentity = function(u) return u.identity end},
  items = {getPosition = function(it) return it.x end}, maps = {canWalkBetween = function(a, b) return a.x < 500 end}}
local function by(list, id) for _, x in pairs(list) do if type(x) == 'table' and x.id == id then return x end end end
env.df = {historical_figure = {find = function(id) return W.hf[id] end}, unit = {find = function(id) return by(W.units, id) end},
  artifact_record = {find = function(id) return W.arts[id] end}, agreement = {get_vector = function() return vec(W.agreements) end},
  agreement_details_type = {PlotStealArtifact = 6}, building_type = {Civzone = 1, Bed = 2, Statue = 3}, civzone_type = {[1] = 'Bedroom', [2] = 'MeetingHall'},
  abstract_building_type = {[1] = 'INN_TAVERN', [2] = 'TEMPLE'}, building = {find = function(id) return by(W.zones, id) end},
  global = {world = {buildings = {other = {}}}}}
env.reqscript = function(n) if n == 'ai-util' then return U end return {held_rooms = function() return W.held or {} end} end
assert(load(src, 'ai-guests', 't', env))()
function W.zone(id, x, kind, loc, bare)
  local bed = {getType = function() return 2 end, getBuildStage = function() return 1 end, getMaxBuildStage = function() return 1 end}
  local z = {id = id, type = kind, x1 = x, y1 = 1, z = 1, centerx = x, centery = 1, assigned_unit_id = -1, location_id = loc or -1, site_id = -1,
    contained_buildings = vec(bare and {} or {bed}), getType = function() return 1 end, uncategorize = function() end}
  function z:categorize() self.sorted = self.location_id end
  W.zones[#W.zones + 1] = z
  env.df.global.world.buildings.other.ZONE_BEDROOM = W.zones
  return z
end
function W.loc(id, t, zones, lets) return {id = id, getType = function() return t end, flags = {NON_CITIZENS_ALLOWED = lets}, c = {building_ids = vec(zones)}, getContents = function(s) return s.c end} end
return env, W
'''


def world():
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    env, w = lua.execute(LUA, (ROOT / "lua" / "ai-guests.lua").read_text(encoding="utf-8"))
    return env, w, lua.table_from, lua


@test("lua rent_rooms: the nearest free bedrooms with a bed, in reach, put to the tavern that lets residents in; back again only the AI's empty ones")
def _():
    env, w, t, _l = world()
    w.zone(1, 100, 2, 7)
    for i, x in ((10, 120), (11, 110), (12, 600), (13, 105), (14, 104)):
        w.zone(i, x, 1)
    w.zone(15, 101, 1, None, True)
    w.held = t({14: True})
    w.zones[4].assigned_unit_id = 5                    # somebody's own room
    own = w.zones[4].id
    w.fort = t({"id": 3, "buildings": w.vec(t([w.loc(7, 1, t([1]), False)]))})
    assert env.rent_rooms(t({"n": 2})).ok is False, "a tavern for citizens only"
    w.fort = t({"id": 3, "buildings": w.vec(t([w.loc(7, 1, t([1]), True)]))})
    dry = env.rent_rooms(t({"n": 5, "dry_run": True}))
    got = env.rent_rooms(t({"n": 5}))
    want = [i for i in (13, 11, 10) if i != own]
    assert list(got.rooms.values()) == want == list(dry.rooms.values()), (list(got.rooms.values()), own)
    z = next(z for z in w.zones.values() if z.id == want[0])
    assert (z.location_id, z.site_id, z.sorted) == (7, 3, 7)
    assert env.report().residents.rooms == len(want) and env.rent_rooms(t({"n": 5})).ok is False
    z.assigned_unit_id = 77
    assert list(env.rent_rooms(t({"n": 5, "back": True})).rooms.values()) == want[1:] and env.report().residents.rooms == 1
    assert next(x for x in w.zones.values() if x.id == want[1]).location_id == -1


@test("lua report: of the visitors the vampire, the plotter for an artifact that lies here and the one in disguise; never a merchant, a citizen, a resident")
def _():
    env, w, t, _l = world()
    w.fort = t({"id": 3, "buildings": w.vec(t([]))})
    pos = lambda: t({"x": 1, "y": 1, "z": 1})  # noqa: E731
    w.units = t([t({"id": i, "hist_figure_id": 100 + i, "pos": pos(), "owned_buildings": t([]), **k}) for i, k in (
        (1, {"visitor": True}), (2, {"visitor": True, "vampire": True}), (3, {"visitor": True}), (4, {"visitor": True, "identity": 1}),
        (5, {"visitor": True, "merchant": True, "vampire": True}), (6, {"citizen": True, "vampire": True}), (7, {"visitor": True, "resident": True, "identity": 1}))])
    w.arts = t({9: t({"name": "Nettlewalk", "item": t({"x": 4})}), 8: t({"name": "Far", "item": t({})})})
    plot = lambda hf, art: t({"flags": t({}), "details": w.vec(t([t({"type": 6, "data": t({"PlotStealArtifact": t({"artifact_id": art, "actor_index": 1})})})])),  # noqa: E731
                              "parties": w.vec(t([t({"id": 1, "histfig_ids": w.vec(t([hf]))})]))})
    w.agreements = t([plot(103, 9), plot(101, 8)])
    r = env.report()
    got = {x.id: (list(x.kinds.values()), x.artifact) for x in r.marked.values()}
    assert got == {2: (["vampire"], None), 3: (["thief"], "Nettlewalk"), 4: (["disguised"], None)}, got
    assert (r.residents.n, r.residents.roomless, r.marked_n) == (1, 1, 3)


@test("lua petition: a quester's asker, artifact and whether it lies here; never answerable with yes; a service from a citizen is ours")
def _():
    env, w, t, _l = world()
    w.fort = t({"id": 3, "buildings": w.vec(t([]))})
    w.units = t([t({"id": 5, "visitor": True}), t({"id": 6, "citizen": True})])
    w.hf = t({9: t({"unit_id": 5, "died_year": -1}), 10: t({"unit_id": 6, "died_year": -1})})
    w.arts = t({7: t({"name": "Nettlewalk", "item": t({"x": 4})})})
    party = lambda i, hf: t({"id": i, "histfig_ids": w.vec(t([hf] if hf else []))})  # noqa: E731
    a = t({"parties": w.vec(t([party(1, 9), party(2, 10)]))})
    e = env.petition(t({"type": "RetrieveArtifact"}), a, t({"data": t({"RetrieveArtifact": t({"requesting_party": 1, "retrieving_party": 3, "artifact": 7})})}))
    assert (e.artifact_name, e.here, e.name, e.applicant.unit, e.own) == ("Nettlewalk", True, "U5", 5, None), dict(e)
    e = env.petition(t({"type": "OfferService"}), a, t({"data": t({"OfferService": t({"requesting_party": 2, "serving_party": 2})})}))
    assert e.own is True
    assert env.answerable("RetrieveArtifact", False) and not env.answerable("RetrieveArtifact", True) and env.answerable("OfferService", True)
    assert not env.answerable("Residency", True) and not env.answerable("Parley", False)


if __name__ == "__main__":
    finish()
