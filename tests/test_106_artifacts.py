"""(0.106 artifacts) The fort's artifacts really on display, and the camera's
second version with its log.

Evidence, six forts, 5 Dec (tests/fixtures/f106/artifacts_6forts.json: the
last season's `artifacts` section of each): 47 of the AI's artifacts, 27 loose,
every one of the 27 in a container, 0 shown; A's 37 put-on-display jobs all
answered ok and all gone. A had 69 legendary dwarves.

The game played here (DF) is DFHack's own reading of it (its pedestal window,
internal/caravan/pedestal.lua at 53.17-r1): it hauls what is ASSIGNED to a
display and drops a put-on-display job for anything else. That one belief is
what the live probe must confirm; the rest of the loop is the real code.

    python tests/test_106_artifacts.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402
from lua_modules_util import module_src  # noqa: E402

need_lua()
from planner import PLANNER_CONFIG, Memory, note_cycle, plan, record, select  # noqa: E402
import digest  # noqa: E402
import features  # noqa: E402
import overseer_words  # noqa: E402
import planner_artifacts as PA  # noqa: E402
from planner_core import TICKS_PER_DAY, TICKS_PER_YEAR, abs_tick  # noqa: E402

features.load()
import features.f_artifacts as FA  # noqa: E402

CFG = dict(PLANNER_CONFIG)
REAL = json.loads((ROOT / "tests" / "fixtures" / "f106" / "artifacts_6forts.json").read_text(encoding="utf-8"))
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
WALL0 = 1_800_000_000.0
RULES = ("artifact_show", "artifact_takeout", "artifact_unshow", "artifact_furniture", "artifact_pedestals",
         "artifact_display")


def _head(name: str, cut: str) -> dict:
    """The fakes of another test file, without its tests."""
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    ns = {"__name__": name[:-3] + "_fake", "__file__": str(ROOT / "tests" / name)}
    exec(compile(src[:src.index(cut)], name, "exec"), ns)
    return ns


# --- the game: lua/ai-artifacts.lua in a fake fort whose haulers do as DF's --------------------

DF = r"""
local env, W, feat = ...
local function vec(list)
    local t, n = {}, 0
    for i, v in ipairs(list or {}) do t[i - 1] = v; n = i end
    return setmetatable(t, {__len = function() return n end, __index = {
        insert = function(self, _, v) rawset(self, n, v); n = n + 1 end,
        erase = function(self, i) for k = i, n - 1 do rawset(self, k, rawget(self, k + 1)) end; n = n - 1 end}})
end
W.vec = vec
env.ipairs = function(t)
    local mt = type(t) == 'table' and getmetatable(t)
    if mt and mt.__len then local i = -1; return function() i = i + 1; if i < #t then return i, t[i] end end end
    return ipairs(t)
end
local REF = 'BUILDING_DISPLAY_FURNITURE'
env.df.general_ref_type.BUILDING_DISPLAY_FURNITURE = REF
env.df.specific_ref_type = {JOB = 'JOB'}
env.df.general_ref_building_display_furniturest = {new = function()
    return {getType = function() return REF end, delete = function() end}
end}
local old = env.dfhack.items.getGeneralRef
env.dfhack.items.getGeneralRef = function(it, t)
    if t == REF then for i = 0, #it.general_refs - 1 do if it.general_refs[i]:getType() == REF then return it.general_refs[i] end end return nil end
    return old(it, t)
end
env.dfhack.items.getContainer = function(it) return it.bin end
env.dfhack.items.moveToGround = function(it) W.taken = (W.taken or 0) + 1; it.bin = nil; it.flags.in_inventory = false; return true end
env.dfhack.items.getSpecificRef = function(it) return it.job and {data = {job = it.job}} end
env.dfhack.job.removeJob = function(j) W.removed = (W.removed or 0) + 1 end
function W.put(t)                                     -- an artifact, in a bin unless on_ground
    local it = W.art(t)
    it.general_refs = vec({})
    if not t.on_ground then
        it.bin = {id = 9000 + it.id, flags = {on_ground = true}, general_refs = vec({})}
        it.flags.in_inventory, it.flags.on_ground = true, false
    end
    return it
end
function W.stand(b) b.displayed_items = vec({}); b.jobs = vec({}); return b end
-- a day of the game: a job for an unassigned item dropped; an assigned one shown (W.no_bins: not
-- from a bin; W.never: not at all)
function W.day()
    for _, b in ipairs(W.displays) do
        for i = #b.jobs - 1, 0, -1 do b.jobs:erase(i) end
        for k = 0, #b.displayed_items - 1 do
            local it = W.all_items[b.displayed_items[k]]
            if it and not it.holder_b and not W.never and not (W.no_bins and it.bin) then
                it.bin, it.holder_b = nil, b
                it.flags.in_inventory = false
            end
        end
    end
    for _, it in ipairs(W.items) do it.flags.in_job = false end
end
"""


class Game:
    def __init__(self, traits=None, room="DiningHall", secure=True, pedestals=1, visitors=False, cfg=None):
        self.ns = _head("test_artifacts.py", "# --- 1. the report")
        self.T, self.py = self.ns["T"], self.ns["py"]
        self.lua, self.env, self.w = self.ns["world"]()
        self.lua.execute(DF, self.env, self.w, None)
        self.env.danger_spots = self.lua.eval("function() return {} end")
        self.env.citizen_groups = self.lua.eval("function() return {[1] = true} end")
        self.env.walk_group = self.lua.eval("function() return 1 end")
        self.cfg = cfg or CFG
        self.ns["first"](self.env, self.w, self.lua, 0)
        kind = room if room in PA.ARTIFACT_LOCATIONS else "TEMPLE"
        self.zone = self.ns["temple"](self.lua, self.w, kind=kind, gap=not secure, visitors=visitors)
        self.shows = [self.display(11 + i) for i in range(pedestals)]
        self.m, self.day, self.wall, self.asked, self.notes, self.lines = Memory(), 0, WALL0, [], [], []
        self.traits = traits

    def display(self, x):
        d = self.w.stand(self.w.display(self.T(self.lua, {"x": x, "y": 11})))
        reg = self.env.registry()
        reg.displays[len(reg.displays) + 1] = d.id
        self.w.site["ai-overseer/artifacts"] = reg
        return d

    def art(self, i, **kw):
        return self.w.put(self.T(self.lua, {"id": i, **kw}))

    def report(self):
        s = copy.deepcopy(BASE)
        t = 250 * TICKS_PER_YEAR + 200000 + self.day * (TICKS_PER_DAY + 60)
        s["date"] = dict(s["date"], year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
        s["artifacts"] = dict(self.py(self.env.report()), read_at=t)
        s["orders"] = [{"recipe": "stone_pedestal", "amount_left": 1}]
        if self.traits:
            s.setdefault("settings", {})["traits"] = self.traits
        s = digest.normalize(s)
        s["wall_time"] = self.wall
        return s

    def cycle(self, days=1, minutes=5):
        """One keeper cycle against the real Lua, then a game day."""
        s = self.report()
        self.notes += note_cycle(s, self.m, self.cfg)
        props, pn = plan(s, self.m, self.cfg)
        self.notes += pn
        allowed, _ = select([p for p in props if p.rule in RULES], s, self.m, self.cfg)
        for p in allowed:
            a = p.action
            fn = getattr(self.env, a["type"], None)
            self.asked.append((self.day, a["type"], a.get("item_id")))
            r = self.py(fn(self.T(self.lua, {k: v for k, v in a.items() if k != "type"}), False)) if fn else {"ok": True}
            record([(p, r)], s, self.m, self.cfg)
        self.lines += features.journal(s, self.m, self.cfg)
        self.w.day()
        self.day += days
        self.wall += 60 * minutes

    def run(self, n, **kw):
        for _ in range(n):
            self.cycle(**kw)
        return self

    def shown(self):
        return self.py(self.env.report())["counts"]["displayed"]

    def count(self, kind):
        return sum(1 for _, t, _i in self.asked if t == kind)


@test("the 5 Dec sections: 27 loose artifacts in six forts, all in a bin; the old rule proposes nothing for any, "
      "the new one shows A's on its pedestal and orders or places one in the others, nothing for the rest")
def _():
    n, old, new = 0, {}, {}
    for fort, d in REAL.items():
        s = copy.deepcopy(BASE)
        s["date"], s["artifacts"] = d["date"], copy.deepcopy(d["artifacts"])
        for r in s["artifacts"]["rooms"]:
            r.setdefault("outside", False)                         # the old bridge left a roofed room's false out
        s.setdefault("settings", {})["traits"] = d["traits"]
        s = digest.normalize(s)
        loose = [r for r in s["artifacts"]["artifacts"] if r["state"] == "loose"]
        n += len(loose)
        assert all("in_container" in r["why_not"] for r in loose), fort
        assert s["artifacts"]["counts"]["displayed"] == 0
        for cfg, out in ((dict(CFG, artifacts_on=False), old), (CFG, new)):
            props, _notes = plan(copy.deepcopy(s), Memory(), cfg)
            out[fort] = [p.rule for p in props if p.rule in RULES]
    assert n == 27, n
    assert old == {k: [] for k in REAL}, old                       # why nothing was ever shown
    assert new["A"] == ["artifact_show"], new
    assert all(new[f] == ["artifact_pedestals"] for f in "BCDEF"), new


@test("the old way on the real Lua: 40 days, the job made again and again (A), nothing shown; the new way: each "
      "artifact assigned once, shown, one at a time")
def _():
    g = Game(pedestals=3, cfg=dict(CFG, artifacts_on=False))
    for i in range(3):
        g.art(i + 1, on_ground=True)                               # not even in a bin
    g.run(12)
    assert g.count("display_artifact") >= 3 and g.shown() == 0, (g.asked, g.shown())
    g = Game(pedestals=3)
    for i in range(3):
        g.art(i + 1)                                               # in bins
    g.run(12)
    assert g.shown() == 3 and g.count("show_artifact") == 3 and len(g.asked) == 3, (g.asked, g.shown())
    days = [d for d, _t, _i in g.asked]
    assert len(set(days)) == 3, days                               # one at a time
    assert not g.py(g.w.jobs), "no job of the AI's own is made"
    said = [x for x in g.lines if x["kind"] == "artifact_display"]
    assert len(said) == 3 and all(x["what"] == "shown" and x["from_bin"] and not x["taken_out"] for x in said), said
    g.run(20)
    assert len(g.asked) == 3, g.asked                              # done: nothing asked again


@test("a hauler that won't fetch from a bin: after three days and six real minutes it is laid beside it once, then shown")
def _():
    g = Game()
    g.w.no_bins = True
    g.art(1)
    g.run(10)
    assert [t for _d, t, _i in g.asked] == ["show_artifact", "takeout_artifact"] and g.shown() == 1, g.asked
    assert g.asked[1][0] - g.asked[0][0] >= 3 and g.w.taken == 1, g.asked
    assert [x["taken_out"] for x in g.lines if x["kind"] == "artifact_display"] == [True], g.lines


@test("a game that never shows one: each tried once, taken back, held; after three the rule rests half a year; "
      "300 cycles ask at most a dozen things")
def _():
    g = Game()
    g.w.never = True
    for i in range(6):
        g.art(i + 1)
    g.run(300, days=1, minutes=1)
    assert g.shown() == 0 and len(g.asked) <= 12, (len(g.asked), g.asked)
    assert g.count("show_artifact") == g.count("unshow_artifact") == 3, g.asked
    assert sum("left alone for half a year" in x for x in g.notes) == 1, g.notes
    assert all(r.get("assigned") is None for r in g.py(g.env.report())["artifacts"])      # nothing left standing
    assert len(json.dumps(g.m.ext["artifacts"])) < 2000


@test("Lua: an artifact only assigned stays 'loose' in the report (assigned, in_container said); already assigned: ok, "
      "nothing twice; a full pedestal, the player's display, the player's artifact, a dry run change nothing")
def _():
    g = Game(pedestals=2)
    a, b = g.art(1), g.art(2)
    T, py, env = g.T, g.py, g.env
    bid = g.shows[0].id

    def show(it, bld, dry=False):
        return py(env.show_artifact(T(g.lua, {"item_id": it.id, "building_id": bld}), dry))
    assert show(a, bid, True)["dry_run"] and env.assigned_to(a) is None
    assert show(a, bid)["ok"] and show(a, bid)["already"]
    size = g.lua.eval("function(t) return #t end")
    assert size(g.shows[0].displayed_items) == 1 and size(a.general_refs) == 1
    row = [r for r in py(env.report())["artifacts"] if r["item_id"] == a.id][0]
    assert row["state"] == "loose" and row["assigned"] == bid and row["in_container"] == a.bin.id, row
    assert "assigned" in row["why_not"], row
    assert "holds 1" in show(b, bid)["error"]
    theirs = g.w.stand(g.w.display(T(g.lua, {"x": 30, "y": 11})))
    assert "no display furniture the AI placed" in show(b, theirs.id)["error"]
    # moved to another display of the AI's: one assignment, never two
    assert show(a, g.shows[1].id)["ok"] and size(g.shows[0].displayed_items) == 0 and size(a.general_refs) == 1
    # an artifact in someone's hands, or one of the player's: left
    b.holder_u = T(g.lua, {"id": 5})
    assert "carried" in show(b, bid)["error"] and env.assigned_to(b) is None


@test("Lua: takeout only for an assigned one in a bin nobody uses; unshow leaves one that stands on its display, "
      "removes only DF's display job, not another job")
def _():
    g = Game(pedestals=1)
    a = g.art(1)
    T, py, env = g.T, g.py, g.env
    o = T(g.lua, {"item_id": a.id, "building_id": g.shows[0].id})
    assert py(env.takeout_artifact(o, False))["rejected"]            # assigned to nothing
    env.show_artifact(o, False)
    a.bin.flags.in_job = True
    assert "in use" in py(env.takeout_artifact(o, False))["error"] and a.bin is not None
    a.bin.flags.in_job = False
    assert py(env.takeout_artifact(o, True))["dry_run"] and a.bin is not None
    assert py(env.takeout_artifact(o, False))["ok"] and a.bin is None
    a.flags.in_job, a.job = True, T(g.lua, {"job_type": "StoreItemInBin"})
    assert "another job" in py(env.unshow_artifact(o, False))["error"] and env.assigned_to(a) is not None
    assert not py(env.unshow_artifact(o, False)).get("gone")
    a.job = T(g.lua, {"job_type": "PutItemOnDisplay"})
    assert py(env.unshow_artifact(o, False))["ok"] and env.assigned_to(a) is None and g.w.removed == 1
    a.flags.in_job = False
    env.show_artifact(o, False)
    g.w.day()
    assert py(env.unshow_artifact(o, False))["shown"] and env.assigned_to(a) is not None


def ctx(m, traits=None, cfg=None):
    return SimpleNamespace(memory=m, cfg=cfg or CFG, traits=traits or {}, citizens=60,
                           rules={"display_artifacts": True}, now=1000 * TICKS_PER_DAY)


def sect(arts, rooms, displays=(), free=None):
    return {"civ_alert": False, "artifacts": {"artifacts": arts, "rooms": rooms, "displays": list(displays),
                          "free": free or {"pedestal": 1, "case": 1}, "read_at": 5}}


def room(z, t, secure=True, visitors=False):
    return {"zone_id": z, "type": t, "secure": secure, "visitors": visitors, "displays": 0, "outside": False}


def loose(i, **kw):
    return {"id": i, "item_id": i, "mine": True, "state": "loose", "kind": "AMULET", "why_not": ["in_container"], **kw}


def asked(s, traits=None, cfg=None):
    m = Memory()
    FA.ext(m)
    props, notes = [], []
    FA.show_rule(s, ctx(m, traits, cfg), props, notes)
    return props[0].action if props else None, notes


@test("the place by the fort's character: a pious one's temple, a war-hold's hall, a welcoming one's tavern; never an "
      "open room before a shut one; a case for the proud, a pedestal for the plain")
def _():
    rooms = [room(1, "TEMPLE"), room(2, "DiningHall"), room(3, "INN_TAVERN")]
    s = sect([loose(1)], rooms)
    assert asked(s, {"piety": 80})[0]["zone_id"] == 1
    assert asked(s, {"militarism": 150, "piety": -30})[0]["zone_id"] == 2
    assert asked(s, {"outsiders": 90})[0]["zone_id"] == 3
    rooms[2]["visitors"] = True
    assert asked(s, {"outsiders": 90})[0]["zone_id"] != 3
    assert asked(s, {"grandeur": 60})[0]["kind"] == "case" and asked(s, {"grandeur": -40})[0]["kind"] == "pedestal"


@test("no room behind doors (C): an unclaimed one in a hall closed to visitors; a claimed or sought one stays in store; "
      "the switch off: none")
def _():
    s = sect([loose(1, sought=1), loose(2, claimed_by=["the Elves"])], [room(1, "DiningHall", secure=False)])
    act, notes = asked(s)
    assert act is None and any("wait in store" in n for n in notes)
    s["artifacts"]["artifacts"].append(loose(3))
    assert asked(s)[0]["type"] == "place_display"
    assert asked(s, cfg=dict(CFG, artifacts_open_halls=False))[0] is None
    s["artifacts"]["rooms"][0]["visitors"] = True
    assert asked(s)[0] is None
    # doors not asked for: still no claimed one in an open room; a roof or a wall unread is no roof, no wall
    s = sect([loose(1, claimed_by=["the Elves"])], [room(1, "DiningHall", secure=False)])
    nodoors = dict(CFG, artifact_display_need_doors=False, artifacts_open_halls=False)
    assert asked(s, cfg=nodoors)[0] is None
    s["artifacts"]["artifacts"] = [loose(3)]
    assert asked(s, cfg=nodoors)[0]["type"] == "place_display"
    del s["artifacts"]["rooms"][0]["outside"]
    assert asked(s)[0] is None
    s = sect([loose(3)], [dict(room(1, "DiningHall"), unread=True)])
    assert asked(s)[0] is None


@test("nothing new while the alarm is on; the Rules switch off; an unread section: nothing judged, the job kept")
def _():
    s = sect([loose(1)], [room(1, "DiningHall")])
    assert asked(dict(s, civ_alert=True))[0] is None and asked(dict(s, _errors={"civ_alert": "x"}))[0] is None
    m = Memory()
    FA.ext(m)["job"] = {"item": 1, "b": 2, "at": 0, "wu": 0.0, "name": "X"}
    assert FA.note_cycle({"date": BASE["date"]}, m, CFG) == [] and FA.ext(m)["job"]["item"] == 1


# --- the review's cases -------------------------------------------------------------------

@test("a fort upgraded with a full AI pedestal and an artifact on it: the next one gets furniture (the memory empty)")
def _():
    ped = {"id": 9, "zone_id": 1, "kind": "pedestal", "items": 1, "ai": True, "built": True}
    on = {"id": 7, "item_id": 7, "mine": True, "state": "displayed", "building_id": 9}
    assert asked(sect([on, loose(1)], [room(1, "TEMPLE")], [ped]))[0]["type"] == "place_display"
    assert asked(sect([loose(1)], [room(1, "TEMPLE")], [ped]))[0] is None       # full, none seen shown: wait


@test("a step decided but not taken is not sent once the alarm is on or the report is stale")
def _():
    m = Memory()
    s = sect([loose(1)], [room(1, "TEMPLE")])
    job = FA.ext(m)["job"] = {"item": 1, "b": 9, "at": 100, "wu": 0.0, "name": "X", "do": "takeout"}
    props = []
    FA.show_rule(dict(s, civ_alert=True), ctx(m), props, [])
    assert not props
    FA.show_rule(s, ctx(m), props, [])
    assert props[0].action == {"type": "takeout_artifact", "item_id": 1, "building_id": 9}
    FA.note_cycle(dict(s, date=BASE["date"]), m, CFG)                # read at 5, older than the step at 100
    assert "do" not in job


@test("Lua: dangers or the reach unread, or the display gone: nobody is sent, nothing leaves its bin")
def _():
    g = Game()
    a = g.art(1)
    o = g.T(g.lua, {"item_id": a.id, "building_id": g.shows[0].id})
    good_d, good_g = g.env.danger_spots, g.env.citizen_groups
    bad_d, bad_g = g.lua.eval("function() error('x') end"), g.lua.eval("function() return nil end")
    for d, gr in ((bad_d, good_g), (good_d, bad_g)):
        g.env.danger_spots, g.env.citizen_groups = d, gr
        r = g.py(g.env.show_artifact(o, False))
        assert r["rejected"] and "could not be read" in r["error"] and g.env.assigned_to(a) is None, r
    g.env.danger_spots, g.env.citizen_groups = good_d, good_g
    assert g.py(g.env.show_artifact(o, False))["ok"]
    g.env.danger_spots = bad_d
    assert g.py(g.env.takeout_artifact(o, False))["rejected"] and a.bin is not None
    g.env.danger_spots = good_d
    g.w.displays[1] = None
    assert g.py(g.env.takeout_artifact(o, False))["rejected"] and a.bin is not None


@test("the player's own assignment to the AI's pedestal: never adopted, moved or taken back; the AI's is, after a lost memory")
def _():
    g = Game()
    g.w.never = True
    a = g.art(1)
    bid = g.shows[0].id
    o = g.T(g.lua, {"item_id": a.id, "building_id": bid})
    g.py(g.env.show_artifact(o, False))
    row = g.py(g.env.report())["artifacts"][0]
    assert row["assigned_by_ai"] is True
    g.run(2)                                                         # no record in the memory: taken up
    assert g.m.ext["artifacts"]["job"]["item"] == a.id
    reg = g.env.registry()
    reg.shows[str(a.id)] = None                                      # as if the player had made it
    g.w.site["ai-overseer/artifacts"] = reg
    assert not g.py(g.env.report())["artifacts"][0].get("assigned_by_ai")
    r = g.py(g.env.unshow_artifact(o, False))
    assert r["rejected"] and r["gone"] and g.env.assigned_to(a) == bid, r
    assert "the player" in g.py(g.env.show_artifact(o, False))["error"]
    g.m = Memory()
    g.asked.clear()
    g.run(12)
    assert not g.asked and "job" not in g.m.ext["artifacts"], g.asked


@test("an unshow refused by another job, a row missing from the report, an unshow that did not take: no failure counted, "
      "the job kept; released once the report shows the assignment gone")
def _():
    m = Memory()
    st = FA.ext(m)
    d0 = abs_tick({"date": BASE["date"]})
    job = st["job"] = {"item": 1, "b": 9, "at": d0 - 9 * TICKS_PER_DAY, "wu": WALL0 - 9e5, "name": "X", "do": "unshow"}
    act = {"type": "unshow_artifact", "item_id": 1, "building_id": 9}

    def cyc(rows, after):
        s = sect(rows, [room(1, "TEMPLE")])
        t = d0 + after * TICKS_PER_DAY
        s["date"] = {"year": t // TICKS_PER_YEAR, "tick": t % TICKS_PER_YEAR}
        s["artifacts"]["read_at"], s["wall_time"] = t, WALL0 + after * 3600
        return FA.note_cycle(s, m, CFG)
    FA.record(act, {"ok": False, "rejected": True, "error": "another job"}, m, d0)
    cyc([loose(1, assigned=9)], 1)
    assert st["job"] is job and not st.get("fails") and "undone" not in job
    cyc([], 2)
    assert st["job"] is job and not st.get("fails")
    cyc([], 8)
    assert job["do"] == "unshow"                                     # the game is asked
    FA.record(act, {"ok": True}, m, d0 + 8 * TICKS_PER_DAY)
    cyc([loose(1, assigned=9)], 9)                                   # said undone, still standing
    assert st["job"] is job and not st.get("fails")
    FA.record(act, {"ok": False, "rejected": True, "gone": True}, m, d0 + 13 * TICKS_PER_DAY)
    cyc([loose(1)], 14)
    assert "job" not in st and st["fails"] == 1


@test("a display that refuses: the pair waits, the next display is tried")
def _():
    m = Memory()
    peds = [{"id": i, "zone_id": 1, "kind": "pedestal", "items": 0, "ai": True, "built": True} for i in (8, 9)]
    s = dict(sect([loose(1)], [room(1, "TEMPLE")], peds), date=BASE["date"], wall_time=WALL0)
    got = []
    for _i in range(3):
        props = []
        FA.show_rule(s, ctx(m), props, [])
        got.append(props[0].action["building_id"] if props else None)
        if props:
            FA.record(props[0].action, {"ok": False, "rejected": True, "error": "reach"}, m, abs_tick(s))
    assert got == [8, 9, None], got


@test("switched off after failed trials: the old rule finds no hold of the new one's in its book")
def _():
    g = Game()
    g.w.never = True
    for i in range(4):
        g.art(i + 1)
    g.run(80)
    assert g.m.ext["artifacts"]["holds"] and "rest" in g.m.ext["artifacts"]
    assert PA._item_book(g.m) == {}


# --- the camera ---------------------------------------------------------------------------

CAM = _head("test_camera.py", '@test("camera (0.104.88): the tour')


def cam():
    lua, env, w = CAM["fresh"]()
    w.T = 100000
    env.CAM.run = 7
    return lua, env, w


def tab(lua, d):
    if isinstance(d, dict):
        return lua.table_from({k: tab(lua, v) for k, v in d.items()})
    return lua.table_from([tab(lua, v) for v in d]) if isinstance(d, list) else d


def ev(lua, **kw):
    return lua.table_from({"x": 1, "y": 1, "z": 1, "prio": 45, "kind": "event", "key": kw.get("cat"), **kw})


def shots(env):
    r = env.shots()
    return [dict(h) for h in r.shots.values()]


@test("every shot logged: when, what, why chosen, how long, what ended it; the brain journals each once and the game "
      "lets go of what the brain has")
def _():
    lua, env, w = cam()
    CAM["citizens"](lua, w, [(5, 5, 5)])
    CAM["buildings"](lua, w)
    env.ensure()
    env.step()
    env.add_event(ev(lua, cat="caravan", prio=60, label="A caravan arrives"))
    w.T += 9
    assert env.step() == "moved"                                     # news cuts the tour's 20 s short
    w.T += 41
    env.step()
    w.G.pause_state = True
    w.T += 4
    env.step()
    got = shots(env)
    assert [h["secs"] for h in got] == [9, 41, 4], got
    assert got[0]["ended"] == "cut short by: caravan" and got[0]["why"].startswith("nothing new"), got[0]
    assert got[1]["what"] == "A caravan arrives" and "biggest news waiting (60 of 1" in got[1]["why"], got[1]
    assert got[2]["ended"] == "the player: paused", got[2]
    m = Memory()
    FA.ext(m)
    s = {"camera_shots": {"run": 7, "seq": 3, "shots": got}}
    lines = FA.journal(s, m)
    assert [x["kind"] for x in lines] == ["camera"] * 3 and lines[1]["shot"] == "event", lines
    assert FA.journal(s, m) == []                                    # once
    feed = overseer_words.camera_feed(m)
    assert (feed["director"], feed["log_run"], feed["log_seq"]) == (True, 7, 3), feed
    env.set_brain(lua.table_from({"log_run": 7, "log_seq": 2}))
    assert [h["seq"] for h in shots(env)] == [3]
    env.set_brain(lua.table_from({"log_run": 6, "log_seq": 99}))     # another run's number: nothing dropped
    assert len(shots(env)) == 1


def legends(lua, w, ids, skill):
    for i in ids:
        w.units[i].status.current_soul.skills = w.vecof(lua.table_from([lua.table_from({"id": skill, "rating": 15})]))


@test("70 dwarves turn legendary: the old director queues 20 captions, the new one shows the fort's first only, "
      "never a migrant who came with the skill")
def _():
    for new in (False, True):
        lua, env, w = cam()
        lua.execute("local e = ...; e.df.job_skill[6] = 'AXE'; e.df.job_skill.attrs[6] = {caption_noun = 'Axedwarf'}", env)
        env.set_brain(lua.table_from({"director": new}))
        CAM["citizens"](lua, w, [(i, 5, 5) for i in range(70)])
        env.ensure()
        env.find_slow()
        legends(lua, w, [100], 5)
        env.find_slow()
        legends(lua, w, range(101, 170), 6)
        w.T += 60
        env.find_slow()
        labels = [e.label for e in env.CAM.queue.values()]
        if not new:
            assert len(labels) == 20, labels
            continue
        assert labels == ["unit 100 is now a legendary miner"], labels
        w.units[900] = w.unit(900, 3, 3, 5, lua.table_from({"citizen": True}))
        legends(lua, w, [900], 7)
        lua.execute("local W = ...; W.cits[#W.cits + 1] = W.units[900]", w)
        w.T += 4000
        env.find_slow()
        assert len(env.CAM.queue) == 1, "a migrant is no news"


@test("the line under a caption: who the dwarf is (the saga's word, the office, what they slew or made) and what is "
      "at stake; nobody special: the stakes alone")
def _():
    lua, env, w = cam()
    CAM["citizens"](lua, w, [(5, 5, 5), (30, 5, 5)])
    lua.execute("""local e, W = ...
        e.dfhack.units.getNoblePositions = function(u) return u.id == 100 and {{position = {name = {[0] = 'militia commander'}}}} or nil end
        e.dfhack.units.getKillCount = function(u) return u.id == 100 and 7 or 0 end""", env, w)
    env.CAM.slew["100"] = "the cyclops Carminewandered"
    w.units[100].mood = 1
    env.ensure()
    env.step()
    c = env.status().caption
    assert c.text == "unit 100 is in a strange mood", c.text
    assert c.sub.startswith("the militia commander, slew the cyclops Carminewandered; ") and "go mad" in c.sub, c.sub
    env.set_brain(tab(lua, {"cast": {"101": "founder, slew two wolves in 251"}}))
    assert env.matters(w.units[101]) == "founder, slew two wolves in 251"
    env.set_brain(tab(lua, {}))
    assert env.matters(w.units[101]) is None


def fight(lua, w, spots):
    for i, (x, y) in spots.items():
        w.units[i] = w.unit(i, x, y, 5, lua.table_from({"danger": True, "name": f"goblin {i}"}))
    w.set_units()


@test("two fights at once: the old camera swings between them every step, the new one stays on the first; the view "
      "never leaves a shot of news within 5 s; a danger nobody bleeds from gives way after two minutes")
def _():
    for new in (False, True):
        lua, env, w = cam()
        env.set_brain(lua.table_from({"director": new}))
        CAM["citizens"](lua, w, [(10, 10, 5), (12, 10, 5), (90, 90, 5), (92, 90, 5)])
        CAM["buildings"](lua, w)
        fight(lua, w, {900: (11, 11), 901: (91, 91)})
        env.ensure()
        far, last = 0, None
        for i in range(30):
            # a dwarf steps up to one fight, then to the other
            w.units[102].pos.x, w.units[102].pos.y = ((90, 90) if i % 2 else (10, 12))
            env.step()
            w.T += 2
            mv = w.moves[len(w.moves)]
            if last is not None and abs(mv.x - last) > 30:
                far += 1
            last = mv.x
        assert (far <= 3) if new else (far >= 20), (new, far)
    # the standing danger: the tour goes on after two minutes, the fight is looked at again later
    kinds = []
    for _i in range(150):
        env.step()
        w.T += 2
        kinds.append(env.status().kind)
    assert "tour" in kinds and "fight" in kinds, set(kinds)


@test("news waits 5 s for news, a live fight cuts the tour at once; a beast (85) ends a wedding; the switch off: a beast "
      "waits its turn as before")
def _():
    for new in (False, True):
        lua, env, w = cam()
        env.set_brain(lua.table_from({"director": new}))
        CAM["citizens"](lua, w, [(5, 5, 5)])
        env.ensure()
        env.add_event(ev(lua, cat="wedding", label="married"))
        env.step()
        env.add_event(ev(lua, cat="beast", prio=85, label="A titan"))
        w.T += 3
        env.step()
        assert env.status().showing == "married"
        w.T += 3
        env.step()
        assert env.status().showing == ("A titan" if new else "married"), (new, env.status().showing)
        if new:
            assert "it comes for the fort" in env.status().caption.sub


@test("the list of what it showed, the slayers and the makers come back after a fresh start (kept with the save)")
def _():
    lua, env, w = cam()
    lua.execute("""local e, S = ...
        e.dfhack.persistent = {getSiteData = function(k, d) local v = S[k]; if v == nil then return d end return v end,
                               saveSiteData = function(k, v) S[k] = v end}""", env, (site := lua.table_from({})))
    CAM["citizens"](lua, w, [(5, 5, 5)])
    env.ensure()
    env.add_event(ev(lua, cat="death", prio=70, label="A death: Tobul"))
    env.step()
    kept = site["ai-overseer/camera"]
    assert kept.history[1].label == "A death: Tobul"
    lua.execute("local e = ...; e.CAM.history = {}; e.CAM.slew = {}; e.CAM.restored = false", env)
    kept.slew = lua.table_from({"100": "the titan"})
    env.ensure()
    assert env.status().history[1].label == "A death: Tobul" and env.CAM.slew["100"] == "the titan"


@test("the camera off (the AI halted): a death notes nothing; the map unloaded: both callbacks gone")
def _():
    lua, env, w = cam()
    CAM["citizens"](lua, w, [(5, 5, 5)])
    lua.execute("SC_MAP_UNLOADED = 7")
    env.ensure()
    w.halted = True
    env.step()
    w.handlers.death["ai-camera"](100)
    assert len(env.CAM.queue) == 0 and env.CAM.blood_at == 0
    env.dfhack.onStateChange["ai-camera"](7)
    assert w.handlers.death["ai-camera"] is None and w.handlers.active["ai-camera"] is None
    w.halted = False
    env.ensure()
    assert w.handlers.death["ai-camera"] is not None


@test("the bridge file: its three actions pass the ids and the dry run on, refuse without them; the shots section")
def _():
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua" / "ai-feat-artifacts.lua").read_text(encoding="utf-8")
    env, seen = lua.execute("""local src = ...
        local seen, env = {}, setmetatable({}, {__index = _G})
        local function f(n) return function(o, dry) seen[#seen + 1] = {n, o.item_id, o.building_id, dry}; return {ok = true} end end
        env.reqscript = function(n) return n == 'ai-camera' and {shots = function() return {run = 1} end}
            or {show_artifact = f('show'), takeout_artifact = f('takeout'), unshow_artifact = f('unshow')} end
        assert(load(src, 'feat', 't', env))()
        return env, seen""", src)
    A = env.FEATURE.actions
    assert A.show_artifact(lua.table_from({"item_id": 3})).rejected
    assert A.takeout_artifact(lua.table_from({"item_id": 3})).rejected
    assert A.show_artifact(lua.table_from({"item_id": 3, "building_id": 4, "dry_run": True})).ok
    assert A.unshow_artifact(lua.table_from({"item_id": 3, "building_id": 4})).ok
    assert list(seen[1].values()) == ["show", 3, 4, True] and seen[2][1] == "unshow" and seen[2][4] is False
    assert env.FEATURE.sections.camera_shots().run == 1
    for n in ("ai-artifacts", "ai-camera", "ai-feat-artifacts"):
        assert (ROOT / "lua" / f"{n}.lua").stat().st_size < 60000, n      # (0.110) the limit of every Lua file


if __name__ == "__main__":
    finish()
