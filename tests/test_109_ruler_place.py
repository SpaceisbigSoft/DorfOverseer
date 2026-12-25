"""(0.109) The ruler's own building place and action slot: the bridge's side in a real Lua engine
(test_builder's fake fort), the planner's side through the real select().

    python tests/test_109_ruler_place.py
"""

from __future__ import annotations

import copy
import gzip
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

import digest  # noqa: E402
import planner  # noqa: E402
import planner_slots  # noqa: E402
import ruler_catalog as C  # noqa: E402
import ruler_place as RP  # noqa: E402
from planner_core import Memory, Proposal  # noqa: E402

LUA_DIR = ROOT / "lua"
HARNESS = re.search(r'HARNESS = r"""(.*?)"""', (ROOT / "tests" / "test_builder.py").read_text(encoding="utf-8"),
                    re.S).group(1)
CFG = {**planner.PLANNER_CONFIG, **C.RULER_CONFIG, "ruler_mode": "scripted"}


def report(name="b-y252-winter") -> dict:
    return json.loads(gzip.open(ROOT / "tests" / "fixtures" / "f106" / "states" / f"{name}.json.gz").read())


def builder(danger="function() return nil end"):
    need_lua()
    from lupa.lua53 import LuaRuntime
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.globals().LUA_DIR = str(LUA_DIR)
    B, W = lua.execute(HARNESS, (LUA_DIR / "ai-layouts.lua").read_text(encoding="utf-8"),
                       (LUA_DIR / "ai-builder.lua").read_text(encoding="utf-8"))
    if danger:
        B.ruler_danger = lua.eval(danger)
    start = lua.eval("function(B, p, dry) return B.start_project(p, {year = 252, tick = 100}, dry) end")
    return lua, B, W, lambda text, dry=False: start(B, lua.eval(text), dry)


def full_house(B, go):
    """The fort's own two places taken."""
    for cells in (2, 3):
        r = go("{kind = 'jail', cells = %d}" % cells)
        assert r.ok, r.error
    r = go("{kind = 'library', bookcases = 6}")
    assert not r.ok and "already 2 unfinished building projects" in r.error, r.error


# ---- the bridge ------------------------------------------------------------------------------

@test("lua: with the fort's two places taken the ruler's start goes, once; the fort's own count is as before")
def _():
    lua, B, W, go = builder()
    full_house(B, go)
    r = go("{kind = 'library', bookcases = 6, ruler = true}")
    assert r.ok and r.ruler is True, r.error
    marked = [p for p in B.load_projects().list.values() if p.ruler]
    assert len(marked) == 1 and marked[0].kind == "library"
    again = go("{kind = 'temple', size = 'shrine', ruler = true}")
    assert not again.ok and again.waiting and "own building place is taken" in again.error, again.error
    fort = go("{kind = 'temple', size = 'shrine'}")
    assert not fort.ok and "already 3 unfinished" in fort.error, fort.error
    assert B.slot_cap(B.open_projects(B.load_projects())) == 3


@test("lua: the ruler's project never takes a place of the fort's: with it open both of the fort's are free")
def _():
    lua, B, W, go = builder()
    assert go("{kind = 'library', bookcases = 6, ruler = true}").ok
    full = [go("{kind = 'jail', cells = 2}"), go("{kind = 'jail', cells = 3}")]
    assert all(r.ok for r in full), [r.error for r in full]
    assert not go("{kind = 'jail', cells = 4}").ok


@test("lua: refused in danger, and when the danger can't be read; nothing is designated or saved")
def _():
    for danger, words in (("function() return 'a danger is about' end", "a danger is about"),
                          ("function() error('no such field') end", "could not be judged"),
                          (None, "could not be read")):             # (the fake fort has no plotinfo at all)
        lua, B, W, go = builder(danger)
        r = go("{kind = 'library', bookcases = 6, ruler = true}")
        assert not r.ok and r.waiting and words in r.error, r.error
        assert len(list(B.load_projects().list.values())) == 0 and len(list(W.calls.values())) == 0
        assert go("{kind = 'library', bookcases = 6}").ok           # the fort's own start is asked nothing


@test("lua: ruler_danger: the alarm, an invader, a danger the dwarves can meet, one that flies, a berserk dwarf; "
      "not a sealed beast, a caged one, a hidden one or a quiet fort; a unit it can't read is a danger")
def _():
    lua, B, W, go = builder(None)
    run = lua.execute("""
      df = {global = {plotinfo = {alerts = {civ_alert_idx = 0}}, world = {units = {active = {}}}},
            mood_type = {Berserk = 6}}
      dfhack.units = {isDead = function(u) return u.dead end, isCitizen = function(u) return u.citizen end,
        isInvader = function(u) return u.invader end, isHidden = function(u) return u.hidden end,
        isDanger = function(u) return u.danger end, getPosition = function(u) return u.x, u.y, u.z end}
      return function(B, unit, alert)
        B.walk_group = function(x) return x < 100 and 1 or 2 end
        df.global.plotinfo.alerts.civ_alert_idx = alert and 1 or 0
        if unit then
          if not unit.broken then
            unit.flags1 = unit.flags1 or {}
            unit.enemy = {normal_race = -1, race = 1, caste_flags = {FLIER = unit.flier}}
            if unit.were then unit.enemy.normal_race = 1; unit.race = 2 end
          end
          df.global.world.units.active = {unit}
        else df.global.world.units.active = {} end
        return B.ruler_danger()
      end""")

    def ask(unit=None, alert=False):
        return run(B, lua.eval(unit) if unit else None, alert)
    assert ask() is None and "alert" in ask(alert=True)
    for u in ("{invader = true, x = 200, y = 1, z = 1}", "{danger = true, x = 5, y = 1, z = 1}",
              "{danger = true, flier = true, x = 200, y = 1, z = 1}", "{citizen = true, mood = 6}",
              "{citizen = true, were = true}", "{danger = true}", "{broken = true}"):
        assert ask(u) == "a danger is about", u
    for u in ("{danger = true, x = 200, y = 1, z = 1}", "{danger = true, x = 5, y = 1, z = 1, flags1 = {caged = true}}",
              "{danger = true, hidden = true, x = 5, y = 1, z = 1}", "{citizen = true}", "{x = 5, y = 1, z = 1}",
              "{danger = true, dead = true, x = 5, y = 1, z = 1}"):
        assert ask(u) is None, (u, ask(u))


@test("lua: the mark survives a save and a reload of the scripts, and the report names it")
def _():
    lua, B, W, go = builder()
    r = go("{kind = 'jail', cells = 2, ruler = true}")
    assert len(list(W.persist.items())) > 0                          # (all the reload has)
    fresh = lua.execute("""local src, W = ...
      local env = setmetatable({}, {__index = _G}); assert(load(src, 'ai-builder', 't', env))(); return env""",
                        (LUA_DIR / "ai-builder.lua").read_text(encoding="utf-8"), W)
    fresh.ruler_danger = lua.eval("function() return nil end")
    rows = [p for p in fresh.load_projects().list.values()]
    assert [(p.id, p.ruler) for p in rows] == [(r.project_id, True)]
    no = lua.eval("function(B) return B.ruler_refusal(B.open_projects(B.load_projects())) end")(fresh)
    assert no and "taken" in no.error
    B.dig_progress = lua.eval("function() return {total = 10, dug = 0, stuck = 0, marked = 0, digging = 0} end")
    rep = B.projects_report()
    assert rep.open[1].ruler is True and rep.max_open == 3, (rep.open[1].ruler, rep.max_open)


@test("lua: its digging comes after the fort's (priority 6, a hall 5), and dig_first raises it to 4 at most")
def _():
    lua, B, W, go = builder()
    go("{kind = 'jail', cells = 2, ruler = true}")
    p = B.load_projects().list[1]
    texts = {c.text for c in p.cells.dig.values()}
    assert texts <= {"d5", "d6"}, texts
    assert {t.dig_text for t in W.tiles.values() if t.designated and str(t.dig_text).startswith("d")} == texts
    out = lua.eval("function(B) return B.ruler_dig({{x=1,y=1,text='d1'},{x=2,y=2,text='d(2x2)'},{x=9,y=9,text='i'}}) end")(B)
    assert sorted((c.x, c.y, c.text) for c in out.values()) == [
        (1, 1, "d5"), (2, 2, "d6"), (2, 3, "d6"), (3, 2, "d6"), (3, 3, "d6"), (9, 9, "i")]
    B.renew_dig_jobs = lua.eval("function() return 0 end")
    B.way_tiles = lua.eval("function() return {} end")
    r = B.prioritize_project(p.id, 1, False)
    assert r.ok and r.priority == 4, (r.error, r.priority)


@test("lua: shops that join a level still being dug leave that level the fort's; an added part of its own is marked")
def _():
    lua, B, W, go = builder()
    mark = lua.eval("function(B, r) return B.mark_ruler(r), r end")
    data = B.load_projects()
    data.list[1] = lua.eval("{id = 7, kind = 'workshops', phase = 'dig', cells = {}}")
    B.save_projects(data)
    assert mark(B, lua.eval("{ok = true, project_id = 7, joined = 7}"))[0] is False
    assert B.load_projects().list[1].ruler is None
    assert mark(B, lua.eval("{ok = true, project_id = 7, joined = 3}"))[0] is True
    assert B.load_projects().list[1].ruler is True


@test("lua: the bridge's start_project hands `ruler` on and drops every other claim to a place")
def _():
    src = ((LUA_DIR / "ai-bridge-actions.lua").read_text(encoding="utf-8") + "\n"
            + (LUA_DIR / "ai-bridge-actions-lore.lua").read_text(encoding="utf-8"))
    body = src[src.index("if a.ruler == true then"):]
    line = body[:body.index("end")]
    assert all(x in line for x in ("p.ruler", "p.urgent", "p.mood", "p.crossbows", "p.need"))


# ---- the planner -------------------------------------------------------------------------------

def order(rule, recipe, pr=4):
    return Proposal(rule, {"type": "work_order", "recipe": recipe, "amount": 1}, rule, pr, True)


def hall(kind="library", **kw):
    return Proposal("ruler", dict({"type": "start_project", "kind": kind, "bookcases": 6, "ruler": True}, **kw), "x", 9)


def pick(props, s=None, m=None, cfg=CFG):
    if s is None:                        # (0.109.2) its 3 slots are full: room for the fort's two starts below
        s = report()
        s["projects"]["max_open"] += 2
    s = digest.normalize(s)
    return planner.select([copy.deepcopy(p) for p in props], s, m or Memory(), cfg)


FORT = [Proposal("needs_shops", {"type": "start_project", "kind": "tombs", "coffins": 4}, "a", 1),
        Proposal("homes_dig", {"type": "start_project", "kind": "bedrooms", "rooms": 4, "room_size": 3}, "b", 2),
        Proposal("polish", {"type": "polish"}, "c", 3), Proposal("traffic_paint", {"type": "paint_traffic"}, "d", 4),
        Proposal("gather", {"type": "gather_plants", "max": 5}, "e", 5), Proposal("quarry", {"type": "quarry"}, "f", 6),
        Proposal("labor", {"type": "assign_labor", "job": "MINER", "count": 1}, "g", 7),
        Proposal("crossing", {"type": "build_crossing"}, "h", 8)]


@test("select: the ruler's step goes beside the cycle's own, whatever its priority; the fort's are the same without it")
def _():
    plain, held = pick(FORT)
    assert any("action limit" in h for h in held), held              # (the cycle is full)
    for pr in (0, 9):
        mine = hall()
        mine.priority = pr
        got, _ = pick([mine, *FORT])
        assert [p.rule for p in got] == [p.rule for p in plain] + ["ruler"], [p.rule for p in got]
        assert [p.action for p in got[:-1]] == [p.action for p in plain]


@test("select: one step of the ruler's a cycle, and every second cycle")
def _():
    m = Memory()
    s = report()
    got, held = pick([hall(), hall("temple", size="shrine")], s, m)
    assert [p.action["kind"] for p in got] == ["library"], held
    s["date"]["tick"] += 3 * 1200
    got, held = pick([hall()], s, m)
    assert not got and any("rests" in h for h in held), held
    got, _ = pick([hall()], s, m)
    assert len(got) == 1


@test("select: held in danger, in a crisis, with an unread report, with its place taken, with its switches off, and "
      "when it is not a step of the ruler's")
def _():
    def alarm(s): s["civ_alert"] = True
    def unread(s): s["others_on_map"] = {"error": "x"}
    def taken(s): s["projects"]["open"].append({"id": 99, "kind": "temple", "phase": "furnish", "ruler": True})
    def blind(s): s["projects"] = {"error": "x"}
    for change in (alarm, unread, taken, blind):
        s = report()
        change(s)
        got, held = pick([hall()], s)
        assert not got and any(h.startswith("ruler:") for h in held), (change.__name__, held)
    m = Memory()
    m.crisis = {"why": ["many dead"]}
    assert not pick([hall()], None, m)[0]
    for key in ("ruler_place_on", "ruler_slot_on"):
        assert not pick([hall()], cfg=dict(CFG, **{key: False}))[0]
    for bad in (hall(urgent=True), hall(need="well"), hall(ruler=None),
                Proposal("ruler", {"type": "civ_alert", "on": False, "ruler": True}, "x", 1),
                Proposal("ruler", {"type": "squad_orders", "squad_id": 1, "kill": [2], "ruler": True}, "x", 1)):
        assert not pick([bad])[0], bad


@test("select: ruler_mode off: nothing of the ruler's goes and the fort's steps are untouched")
def _():
    for mode in ("off", None, "typo", True):
        got, _ = pick([hall(), *FORT], cfg=dict(CFG, ruler_mode=mode))
        assert "ruler" not in [p.rule for p in got] and got == pick(FORT, cfg=planner.PLANNER_CONFIG)[0]


@test("select: the same work the fort does this cycle is not done twice; a copied step goes only when the limit held it")
def _():
    same = Proposal("build", {"type": "start_project", "kind": "library", "bookcases": 6}, "x", 1)
    got, held = pick([same, hall()])
    assert [p.rule for p in got] == ["build"] and any("fort does the same" in h for h in held)
    copied = Proposal("ruler", {"type": "polish_room", "zone_id": 3, "ruler": True}, "x", 9)
    copied.copy_of = "noble_value"
    own = Proposal("noble_value", {"type": "polish_room", "zone_id": 3}, "x", 9)
    more = [Proposal(r, {"type": t}, "x", 4) for r, t in (("tame_wild", "tame_wild"), ("fortify", "x1"), ("gems", "x2"),
                                                           ("export", "x3"), ("glass", "x4"), ("paper", "x5"))]
    got, held = pick([*FORT, *more, own, copied])
    assert "noble_value: action limit for this cycle reached" in held and got[-1].rule == "ruler", held
    m = Memory()
    m.last_fired["noble_value"] = planner.abs_tick(report()) - 1           # its cooldown holds the fort's own
    got, held = pick([own, copied], None, m)
    assert not got and any("waits for something else" in h for h in held), held


@test("select: the steps of the ruler's own level go beside the slots too, and never before the fort's digging")
def _():
    s = report()
    s["projects"]["open"].append({"id": 99, "kind": "temple", "phase": "dig", "ruler": True})
    dig = Proposal("dig_first", {"type": "prioritize_dig", "project_id": 99, "priority": 2}, "x", 1)
    ready = Proposal("project", {"type": "furnish_project", "project_id": 99}, "x", 1)
    theirs = Proposal("project", {"type": "finish_project", "project_id": 5}, "x", 3)
    got, held = pick([dig, ready, theirs, *FORT], s)
    plain, _ = pick([theirs, *FORT], s)
    assert [p.rule for p in got] == [p.rule for p in plain] + ["ruler_step"], (got, held)
    step = got[-1]
    assert step.action["type"] != "prioritize_dig" or step.action["priority"] == 4
    assert "project" in [p.rule for p in got]


@test("the full cap holds the fort's new level as before and lets the ruler's through to its own place")
def _():
    s = digest.normalize(report())
    s["projects"].update(max_open=2, need_slots_free=0,
                         open=[{"id": i, "kind": "jail", "phase": "dig"} for i in (1, 2)])
    props = [hall(), Proposal("build", {"type": "start_project", "kind": "tavern", "tables": 8}, "x", 6)]
    planner_slots.cap_full_pass(s, props, [])
    assert [p.rule for p in props] == ["ruler"]


@test("split: whatever fails inside, the fort's own proposals come back whole")
def _():
    held = []
    fort, own = RP.split([*FORT, hall()], {"projects": 3, "date": "x"}, object(), CFG, held)
    assert fort == FORT and own == [] and held


if __name__ == "__main__":
    finish()
