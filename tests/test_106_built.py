"""(0.106 built) What is ordered gets built: trap components for planned weapon
traps, the planned-to-built check, irrigation's joined plots, the magma shop
beside its pit, a cistern search that goes on, a scholar without paper.

    python tests/test_106_built.py
"""

from __future__ import annotations

import copy
import json
import sys
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import make_test, finish  # noqa: E402

import planner_built as pb  # noqa: E402
import planner_health as PH  # noqa: E402
import features  # noqa: E402
from planner import Memory, plan  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, Proposal  # noqa: E402

features.load()
test = make_test()
REAL = json.loads((ROOT / "tests" / "fixtures" / "f106" / "built-planned.json").read_text(encoding="utf-8"))
DAY = 1200


def ctx(mem=None, **cfg):
    mem = mem or Memory()
    if not isinstance(getattr(mem, "ext", None), dict):
        mem.ext = {}
    return SimpleNamespace(memory=mem, cfg={**CFG, **cfg}, traits={}, citizens=50, rules={}, now=0)


def state(day=0, wall=0.0, wood=200, shops=("Carpenters", "Mechanics"), orders=(), **kw):
    s = {"date": {"year": 250, "tick": day * DAY}, "wall_time": 1e9 + wall, "stocks": {"wood": wood},
         "buildings": {"workshops": {k: 1 for k in shops}, "furnaces": {}}, "orders": list(orders),
         "dwarves": {"total": 50}, "supplies": {"mechanisms_free": 9}}
    s.update(kw)
    return s


def waiting(n, want="1 Trapcomp", kind="Trap"):
    return {"n": n, "list": [{"id": i, "kind": kind, "x": 10 + i, "y": 5, "elevation": 3,
                              "items": [{"want": want}, {"want": "0 Mechanism"}]} for i in range(n)]}


def watch(rs, **kw):
    return {"n": len(rs), "list": [{"id": 100 + i, "x": 1, "y": 2, "z": 3, "e": 4, "own": True, "reach": True, **r}
                                   for i, r in enumerate(rs)], **kw}


def run(fn, s, c):
    p, n = [], []
    fn(s, c, p, n)
    return p, n


# --- (1) the parts ---------------------------------------------------------------------------

@test("real reports of the 5 Dec run (F 252 spring, A 254 autumn): plan() orders the part the weapon traps wait for")
def _():
    for label, s in REAL.items():
        props, _ = plan(copy.deepcopy(s), Memory())
        got = [p.action for p in props if p.rule == "built_parts"]
        assert len(got) == 1 and got[0]["type"] == "work_order", (label, got)
        assert got[0]["recipe"] == "wooden_trap_balls" and 1 <= got[0]["amount"] <= 10, (label, got)
        off = plan(copy.deepcopy(s), Memory(), {**CFG, "built_on": False})[0]
        assert not [p for p in off if p.rule.startswith("built_")], label


@test("wood first; none to spare: metal the soldiers don't use; neither: said, not ordered; on order: not twice")
def _():
    s = state(planned=waiting(4))
    p, _ = run(pb.parts_rule, s, ctx())
    assert p[0].action == {"type": "work_order", "recipe": "wooden_trap_balls", "amount": 4}, p
    metal = {"military": {"gear": {"forges": 1, "all_bars": {"SILVER": 40, "IRON": 3}, "bars": {"IRON": 3}}},
             "supplies": {"fuel": 30}}
    p, _ = run(pb.parts_rule, state(planned=waiting(4), wood=5, shops=("Carpenters", "MetalsmithsForge"), **metal), ctx())
    assert p[0].action["recipe"] == "metal_trap_blades" and p[0].action["material"] == "INORGANIC:SILVER", p
    p, n = run(pb.parts_rule, state(planned=waiting(4), shops=("Mechanics",)), ctx())
    assert not p and "no carpenter's workshop, no forge" in n[0], n
    o = [{"recipe": "wooden_trap_balls", "amount_left": 2, "by_ai": True}]
    assert not run(pb.parts_rule, state(planned=waiting(4), orders=o), ctx())[0]
    assert not run(pb.parts_rule, s, ctx(built_trap_parts=False))[0]


@test("a new weapon trap: stone-fall when no part can come, weapon when one can; none while a gate link lacks mechanisms")
def _():
    def traps():
        return [Proposal("traps", {"type": "place_traps", "entrance_id": 1, "kind": "weapon", "count": 6}, "no traps", 6)]
    p = traps()
    pb.parts_filter(state(shops=("Mechanics",)), ctx(), p, [])
    assert p[0].action["kind"] == "stonefall" and "no carpenter's workshop" in p[0].reason, p
    p = traps()
    pb.parts_filter(state(), ctx(), p, [])
    assert p[0].action["kind"] == "weapon"
    was = pb._links_short
    try:
        pb._links_short = lambda s: 2
        p, n = traps(), []
        pb.parts_filter(state(), ctx(), p, n)
        assert not p and "lever links" in n[0], (p, n)
        p = traps()
        pb.parts_filter(state(), ctx(built_links_first=False), p, [])
        assert p
    finally:
        pb._links_short = was


@test("logs behind a shut gate are none to spare: the last ones in reach stay for beds and moods")
def _():
    s = state(planned=waiting(4), wood=291)
    s["supplies"] = {**s.get("supplies", {}), "wood_reach": 12}
    p, n = run(pb.parts_rule, s, ctx())
    assert not p and any("no logs to spare" in x for x in n), (p, n)
    s["supplies"]["wood_reach"] = 60
    assert run(pb.parts_rule, s, ctx())[0][0].action["recipe"] == "wooden_trap_balls"


@test("the recipe: a wooden spiked ball at the carpenter's, known to the order check and the shop table")
def _():
    from order_check import order_needs
    src = (ROOT / "lua" / "ai-bridge-orders.lua").read_text(encoding="utf-8")
    assert "ORDER_RECIPES.wooden_trap_balls = {job = 'MakeTrapComponent', item_subtype = 'ITEM_TRAPCOMP_SPIKEDBALL'" in src
    n = order_needs("wooden_trap_balls")
    assert n["shop"] == "Carpenters" and n["input"] == ("wood", 1) and n["labour"] == "CARPENTER", n


# --- (2) planned to built --------------------------------------------------------------------

@test("an older bridge's planned list: aged in memory, overdue at 28 days, said once a season and as it passes the inbox's 56 days, over when they stand")
def _():
    c = ctx()
    lines = []
    for day in (0, 10, 27, 28, 29, 60):
        s = state(day, day * 100, planned=waiting(3, "1 Bed", "Bed"))
        run(pb.follow_rule, s, c)
        lines += [(day, x) for x in pb.journal(s, c.memory)]
    assert [(d, x["state"], x["by"], x["thing"], x["n"]) for d, x in lines] == [(d, "overdue", "parts", "bed", 3) for d in (28, 60)], lines
    s = state(61, 9000, planned={"n": 0, "list": []})
    run(pb.follow_rule, s, c)
    assert [x["state"] for x in pb.journal(s, c.memory)] == ["over"]
    assert len(json.dumps(c.memory.ext["built"])) < 4096


@test("a section not read (the digest's {}, an error) is never 'done': nothing said, nothing forgotten")
def _():
    c = ctx()
    run(pb.follow_rule, state(0, planned=waiting(2, "1 Bed", "Bed")), c)
    run(pb.follow_rule, state(30, 9e3, planned=waiting(2, "1 Bed", "Bed")), c)
    pb.journal({}, c.memory)
    for bad in ({}, {"error": "x"}, {"n": None, "list": None}):
        run(pb.follow_rule, state(31, 9e3, planned=bad, built_watch={}), c)
        assert not pb.journal({}, c.memory) and c.memory.ext["built"]["g"], bad


def tried(c, s, ok=True):
    """The rule's try this cycle, sent and answered."""
    p, _ = run(pb.follow_rule, s, c)
    p = [x for x in p if x.rule == "built_again"]
    for x in p:
        pb.record(x.action, {"ok": ok}, c.memory, 0)
    return p[0].action if p else None


@test("parts: ordered, then once in another material, then only said; the second way waits its days and real seconds")
def _():
    c = ctx()
    rs = [{"kind": "Door", "days": 40, "planned": True, "wants": ["1 Door"]}]
    assert tried(c, state(100, 0, built_watch=watch(rs))) == {"type": "work_order", "recipe": "stone_door", "amount": 1}
    assert tried(c, state(105, 9e3, built_watch=watch(rs))) is None              # 14 days not up
    assert tried(c, state(120, 60, built_watch=watch(rs))) is None               # nor the real seconds
    a = tried(c, state(120, 9e3, built_watch=watch(rs)))
    assert a and a["recipe"] == "wooden_door", a
    for day in (140, 200, 400):
        assert tried(c, state(day, day * 1e3, built_watch=watch(rs))) is None    # twice, never again


@test("a weapon trap whose part never came: placed again as a stone-fall trap; at once when none can be made")
def _():
    rs = [{"kind": "Trap", "trap": "WeaponTrap", "days": 40, "planned": True, "wants": ["1 Trapcomp"]}] * 2
    pl = waiting(2)
    c = ctx()
    s = state(100, built_watch=watch(rs), planned=pl, shops=("Mechanics",))
    assert tried(c, s) == {"type": "built_replan", "ids": [100, 101], "as": "stonefall"}
    c = ctx()
    assert tried(c, state(100, 0, built_watch=watch(rs), planned=pl)) is None    # the part can be made: ordered first
    rs = [{**x, "days": 55} for x in rs]
    assert tried(c, state(115, 9e3, built_watch=watch(rs), planned=pl))["as"] == "stonefall"
    # only the AI's own, and only where someone can walk: the player's, the cut off, the unread are left standing
    for no in ({"own": None}, {"reach": False}, {"reach": None}):
        rs = [{**x, **no} for x in rs]
        assert tried(ctx(), state(115, 9e3, built_watch=watch(rs), planned=pl)) is None, no
        rs = [{**x, "own": True, "reach": True} for x in rs]


@test("each building has its own two tries: 17 traps are all tried, eight a time, and none a second time")
def _():
    row = {"kind": "Trap", "trap": "WeaponTrap", "days": 40, "planned": True, "wants": ["1 Trapcomp"]}
    c, seen = ctx(), []
    for n in range(8):
        a = tried(c, state(100 + n, 2e3 * n, built_watch=watch([row] * 17), planned=waiting(17), shops=("Mechanics",)))
        seen += a["ids"] if a else []
    assert sorted(seen) == list(range(100, 117)), seen
    assert len(json.dumps(c.memory.ext["built"])) < 4096


@test("rows left out of the report, or not read, are not 'built'; taken away unbuilt is not 'over'")
def _():
    door = [{"kind": "Door", "days": 40, "planned": True, "wants": ["1 Door"]}]
    c = ctx()
    s = state(100, built_watch=watch(door))
    run(pb.follow_rule, s, c)
    pb.journal(s, c.memory)
    for w in ({"n": 61, "list": [], "more": [100, 7]}, {"n": 5, "list": []}, {"error": "x"}, {}):
        s = state(101, built_watch=w, planned={"n": 0, "list": []})
        run(pb.follow_rule, s, c)
        assert not pb.journal({}, c.memory) and c.memory.ext["built"]["g"], w
    s = state(102, built_watch={"n": 0, "list": [], "gone": [{"id": 100, "k": "Door", "at": 5, "days": 40}]})
    run(pb.follow_rule, s, c)
    assert [x["state"] for x in pb.journal({}, c.memory)] == ["gone"]


@test("the blocker is the game's: a way there is only said, no labour is given, a dead job is placed again once")
def _():
    c = ctx()
    s = state(100, built_watch=watch([{"kind": "Bed", "days": 50, "reach": False}]))
    assert tried(c, s) is None
    assert "no citizen can walk there" in pb.journal(s, c.memory)[0]["text"]
    s = state(100, built_watch=watch([{"kind": "Well", "days": 50, "reach": True, "labour": "MASON", "holders": 0}]))
    assert tried(ctx(), s) == {"type": "assign_labor", "job": "MASON", "count": 1}
    s = state(100, built_watch=watch([{"kind": "Bed", "days": 50, "reach": True, "suspended": True}]))
    assert tried(ctx(), s) == {"type": "built_replan", "ids": [100], "as": "again"}
    s = state(100, built_watch=watch([{"kind": "Bed", "days": 50, "reach": None}]))
    assert tried(ctx(), s) is None and "could not be read" in run(pb.follow_rule, s, ctx())[1][0]
    s = state(100, built_watch=watch([{"kind": "Bridge", "days": 50, "reach": True, "suspended": True}]))
    assert tried(ctx(), s) is None                                               # the gates' own rules keep it
    s = state(100, built_watch=watch([{"kind": "Bed", "days": 50, "worker": True}]))
    assert not run(pb.follow_rule, s, ctx())[1]


@test("what vanished unbuilt is journalled once; the inbox makes one entry of a kind and blocker")
def _():
    import built_inbox
    c = ctx()
    w = watch([])
    w["gone"] = [{"id": 1, "k": "Bed", "x": 1, "y": 1, "z": 1, "at": 1000, "days": 3}]
    s = state(400, built_watch=w)
    assert not pb.journal(s, c.memory)                       # what was there at the first look
    w["gone"].append({"id": 2, "k": "Door", "x": 1, "y": 1, "z": 1, "at": 100_800_500, "days": 9})
    assert [x["what"] for x in pb.journal(s, c.memory)] == ["Door"] and not pb.journal(s, c.memory)
    t = datetime(2026, 12, 5, 15)
    rows = [(t, {"kind": "built", "state": "overdue", "what": "WeaponTrap", "by": "parts", "thing": "trapcomp",
                 "days": d, "n": 10, "text": f"10 x weapon trap ordered {d} days ago"}) for d in (28, 112)]
    h = built_inbox.inbox_hits("A", rows)
    assert len(h) == 1 and h[0]["detector"] == "never_built" and "112 days" in h[0]["title"], h


@test("the seen ledger: an action whose building is overdue is 'not built', not 'seen'; seen again once it stands")
def _():
    import tempfile
    import seen
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        rows = [{"kind": "decision", "time": "2026-12-05T15:00:00", "action": {"type": "place_traps"}, "result": {"ok": True}},
                {"kind": "built", "time": "2026-12-05T16:00:00", "state": "overdue", "key": "WeaponTrap|parts|trapcomp",
                 "what": "WeaponTrap", "text": "10 x weapon trap ordered 40 days ago"}]

        def status():
            (d / "journal.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
            return seen.action_status(seen.read_actions([d], None)["place_traps"])
        assert status() == "not built"
        rows.append({**rows[1], "time": "2026-12-05T17:00:00", "state": "over"})
        assert status() == "seen"
        rows[-1]["state"] = "gone"
        assert status() == "not built"


# --- (6) scholars ----------------------------------------------------------------------------

@test("a library with no book and no paper still gets one scholar from 20 citizens, no scribe; off: none, as before")
def _():
    lib = {"id": 6, "type": "LIBRARY", "books": 0, "have": {"paper": 0}, "jobs": {}}
    s = {"dwarves": {"total": 56}, "locations": {"list": [lib]}}
    p = []
    PH._staff_rule(s, dict(CFG), p)
    assert [x.action for x in p] == [{"type": "add_posts", "location_id": 6, "posts": ["SCHOLAR"]}], p
    lib["jobs"] = {"SCHOLAR": {"posts": 1, "filled": 1}}
    p = []
    PH._staff_rule(s, dict(CFG), p)
    assert not p
    lib["jobs"] = {}
    PH._staff_rule(s, {**CFG, "built_scholar_without_paper": 0}, p)
    PH._staff_rule(s, {**CFG, "built_on": False}, p)
    s["dwarves"]["total"] = 19
    PH._staff_rule(s, dict(CFG), p)
    assert not p


@test("the water fixes' switch goes with the water works' actions only when off")
def _():
    import planner_water as pw
    row = {"kind": "irrigation", "stage": "finishing"}
    for cfg, want in (({}, None), ({"built_water_fixes": False}, False), ({"built_on": False}, False)):
        p = []
        pw._work_notes("irrigation", row, state(), p, [], False, 0, None, {**CFG, **cfg})
        assert p and p[0].action.get("fixes") is want, (cfg, p)
        assert pw.far_args({**CFG, **cfg}).get("fixes") is want


# --- (5) the cistern, the brain's side -------------------------------------------------------

@test("cistern: a search cut short is planned again a season on, without the scan; a new lowest level too; not twice")
def _():
    from planner_wells_water import _water_rules

    from planner_water_facts import note_water_facts

    def ask(day, wall, mem, why, bottom=161, at=0, sent=True, **cfg):
        s = {"date": {"year": 250, "tick": day * DAY}, "wall_time": 1e9 + wall, "map": {"dwarves": {"z_bottom": bottom}},
             "water": {"tick": 250 * 403200, "cistern_tick": 250 * 403200 + at * DAY, "bodies": [],
                       "cistern": {"none": True, "why": why}}}
        p = []
        _water_rules(s, {**CFG, "water_survey_ticks": 10 ** 9, **cfg}, p, [], mem)
        got = [x for x in p if x.action.get("cistern")]
        for x in got if sent else ():
            note_water_facts(x, {"ok": True, "done": False}, s, mem, 0)
        return [x.action for x in got]
    cut = "search cut short: the cistern search ran out of time"
    m = Memory()
    assert not ask(50, 0, m, cut)
    assert ask(90, 0, m, cut, sent=False) and ask(90, 1, m, cut)     # not sent: nothing spent
    assert not ask(91, 60, m, cut)            # asked: the half hour first
    assert ask(92, 1900, m, cut)
    assert not ask(200, 9e4, Memory(), cut, built_cistern_again=False)
    assert not ask(200, 9e4, Memory(), cut, built_on=False)
    # the whole survey due by game time, its real hours not up: the cistern alone meanwhile
    assert ask(90, 60, Memory(), cut, water_survey_ticks=84 * DAY)
    m = Memory()
    assert not ask(50, 0, m, "no tunnel") and ask(51, 0, m, "no tunnel", bottom=140)
    assert not ask(70, 9e4, m, "no tunnel", at=52, bottom=161)       # up again, a new plan
    assert not ask(80, 9e5, m, "no tunnel", at=52, bottom=140)       # the same depth: nothing new


# --- the Lua side ----------------------------------------------------------------------------

try:
    from lupa.lua53 import LuaRuntime
except ImportError:
    LuaRuntime = None

if LuaRuntime:
    import test_waterworks as TW

    @test("irrigation: quickfort joins touching plots into one building; asked for one a cell it never placed them")
    def _():
        env, W = TW.irrigation_world()
        TW.step(env, "irrigation")
        wk = W.saved["ai-overseer/waterworks"].works.irrigation
        r = wk.plan.room
        for x in range(r.x1 + 1, r.x2 + 1):
            W.mud[W.key(x, r.y1 + 1, r.z)] = True
        W.mud[W.key(r.x1 + 1, r.y1 + 3, r.z)] = True                # a patch of its own
        assert r.y2 >= r.y1 + 3
        wk.stage = "finishing"
        # as DFHack counts: one building for all the touching cells
        env.fake_builder = TW.LUA.execute("""return function(env, W)
            local B = {}
            function B.qf_try(mode, cells, z, ax, ay, dry, need)
                if 1 < (need or 1) then return false, 'dry' end
                -- only the first patch is taken this time
                for _, c in ipairs(cells) do
                    if c.y == cells[1].y then W.buildings[W.key(c.x, c.y, z) .. 'FarmPlot'] = {id = 1, built = false} end
                end
                return true
            end
            B.designate = function(cells, z, mode) return (B.qf_try(mode, cells, z, 0, 0, false, #cells)) end
            env.reqscript = function(n) assert(n == 'ai-builder'); return B end
        end""")
        env.fake_builder(env, W)
        TW.LUA.execute("""local env, src = ...
            local body = src:match('(function designate%(cells, z, mode.-\\nend\\n)')
            load(body, 'designate', 't', env)()""", env, TW.SRC)
        assert "would not place" in TW.step(env, "irrigation", fixes=False).error      # switched off: as before
        a = TW.step(env, "irrigation")
        assert a.waiting and "no farm plot yet" in a.error, dict(a)
        a = TW.step(env, "irrigation")
        assert a.ok and a.stage == "done" and a.muddy > 1 and a.bare is None, dict(a)

    @test("irrigation: a floor still drying is no leak; one that stops drying is")
    def _():
        env, W = TW.irrigation_world()
        TW.step(env, "irrigation")
        wk = W.saved["ai-overseer/waterworks"].works.irrigation
        r = wk.plan.room
        tiles = [(r.x1 + 1, r.y1 + 1), (r.x1 + 2, r.y1 + 1)]
        for x, y in tiles:
            W.set(x, y, r.z, TW.T(liquid=True, depth=1, shape="FLOOR"))
        wk.stage, wk.since = "drying", W.tick
        assert "2 tile(s) still wet" in TW.step(env, "irrigation").error
        W.tick += 27 * DAY
        W.set(*tiles[0], r.z, TW.T(liquid=False, depth=0))
        assert "1 tile(s) still wet" in TW.step(env, "irrigation").error
        W.tick += 20 * DAY                                          # 47 days in: it held at 28 before
        assert "still wet" in TW.step(env, "irrigation").error and wk.stage == "drying"
        W.tick += 9 * DAY
        assert TW.step(env, "irrigation").stage == "held"

    @test("magma: the pit is under an outer tile of the workshop, solid floor under its middle, the corners free")
    def _():
        env, W = TW.magma_world()
        TW.step(env, "magma", shop="MagmaForge")
        p = W.saved["ai-overseer/waterworks"].works["magma:MagmaForge"].plan
        f, pit, lv = p.finish[1], p.pit, p.lever
        assert max(abs(f.x - pit.x), abs(f.y - pit.y)) == 1, (f.x, f.y, pit.x, pit.y)
        text = {(c.x, c.y): c.text for c in p.dig.values() if c.z == p.room.z}
        shop = [(x, y) for x in range(f.x - 1, f.x + 2) for y in range(f.y - 1, f.y + 2)]
        assert text[(f.x, f.y)] == "d" and [text[t] for t in shop].count("h") == 1, text
        assert {text[t] for t in shop} == {"d", "h"}                 # no stair under it
        assert (lv.x, lv.y) not in shop
        hatch = p.builds[1]
        assert (hatch.x, hatch.y) not in shop
        assert not {(c.x, c.y) for c in p.wet.values() if c.z == p.room.z} & {(f.x, f.y)}

    SURVEY = r"""
    local src, plan = ...
    local env = setmetatable({}, {__index = _G})
    env.CALLS = {}
    env.whole_number = function(v) return math.tointeger(tonumber(v)) end
    env.map_width = function() return 192 end
    env.abs_tick = function() return 777 end
    env.reject = function(e) return {ok = false, error = e} end
    env.dfhack = {persistent = {saveSiteData = function(k, v) env.SAVED = v end}}
    local B = {CISTERN_LEVELS = 2}
    function B.plan_cistern(i, last, o)
        table.insert(env.CALLS, {i = i, resume = o.resume ~= nil, seconds = o.seconds, rs = o.resume})
        return plan(i, #env.CALLS)
    end
    local W = {scanning = function() return false end, last = function() return {ok = true, tick = 5, bodies = {}} end,
               scan_step = function() return {ok = true, done = true} end}
    env.reqscript = function(n) return n == 'ai-water' and W or B end
    local a = src:find('function far_reach_of', 1, true)
    local b = src:find('%-%- The cistern %(lua/ai%-builder.lua%)')
    assert(load(src:sub(a, b - 1), 'survey', 't', env))()
    return env
    """

    @test("cistern: a level cut short goes on (a second a call, from where it stopped) and its answer stands; "
          "again=false passes it over as before")
    def _():
        lua = LuaRuntime(unpack_returned_tuples=True)
        src = (ROOT / "lua" / "ai-bridge-actions-trade.lua").read_text(encoding="utf-8")
        fake = lua.eval("function(i, n) if i == 1 and n < 4 then return nil, 'search cut short: x', true end "
                        "if i == 1 then return {score = 3} end return nil, 'no tunnel' end")

        def go(plan_fn, **kw):
            env = lua.execute(SURVEY, src, plan_fn)
            for n in range(60):
                r = env.act_survey_water(lua.table_from({"cistern": True, **kw}))
                if r.done:
                    return env, n + 1
            raise AssertionError("never done")
        env, n = go(fake)
        assert env.SAVED.cistern.score == 3 and env.SAVED.cistern_tick == 777 and env.SAVED.tick == 5
        assert [c.i for c in env.CALLS.values()] == [1, 1, 1, 1, 2], n
        assert env.CALLS[1].seconds is None and env.CALLS[2].seconds == 1 and env.CALLS[2].resume
        env, _ = go(fake, again=False)
        assert [c.i for c in env.CALLS.values()] == [1, 2] and "cut short" in env.SAVED.cistern.why
        # never finished: given up after its calls, and still says it was cut, not "no tunnel"
        env, n = go(lua.eval("function(i) if i == 1 then return nil, 'search cut short: x', true end return nil, 'no' end"))
        assert n == env.CISTERN_AGAIN_MAX + 2 and "cut short" in env.SAVED.cistern.why, n

    @test("cistern: the search itself goes on from the site it stopped at (test_r2_h1's river fort, a clock that runs out)")
    def _():
        import test_r2_h1 as RH
        lua, B = RH.BL, RH.B
        RH.river_fort()
        lua.execute("REAL_CLOCK = os.clock; T_, STEP_ = 0, 0.002; os.clock = function() T_ = T_ + STEP_; return T_ end")
        try:
            # a call gets through some 250 looks at the clock; the river is 24 tiles past the fort's edge
            alone = [B.plan_cistern(None, None, lua.table_from({"seconds": 0.5})) for _ in range(4)]
            assert all(r[0] is None and r[2] for r in alone), "without resume every call stops at the same place"
            rs, got, at = lua.table_from({}), None, []
            for n in range(400):
                r = B.plan_cistern(1, 1, lua.table_from({"seconds": 0.5, "resume": rs}))
                if hasattr(r, "cistern"):
                    got = r
                    break
                assert r[0] is None
                at.append(rs[1].at or 0)
                if not r[2]:
                    break
            assert got is not None and got.source == "river" and n >= 1, (n, at)
            assert at == sorted(at), at                                  # never back, never stuck
            assert all(at.count(a) <= 2 for a in at if a), at            # a site cut off is looked at once more
        finally:
            lua.execute("os.clock = REAL_CLOCK")
        whole = RH.plan_of(B.plan_cistern())[0]
        assert whole.source == got.source and whole.water.x == got.water.x

    WATCH = r"""
    local src = ...
    local env = setmetatable({}, {__index = _G})
    local W = {all = {}, saved = {}, tick = 0, placed = {}, groups = {[1] = true}}
    env.W = W
    local function enum(t) local e = {}; for i, k in ipairs(t) do e[k], e[i] = i, k end; return e end
    env.df = {global = {cur_year = 250, cur_year_tick = 0, world = {buildings = {all = W.all}}},
              building_type = enum{'Trap', 'Bed', 'Bridge', 'Civzone', 'Construction'},
              trap_type = enum{'WeaponTrap', 'StoneFallTrap', 'Lever'},
              job_type = enum{'ConstructBuilding', 'DestroyBuilding'}, unit_labor = enum{'MASON'},
              building = {find = function(id) for _, b in ipairs(W.all) do if b.id == id then return b end end end}}
    function W.add(id, kind, x, trap)
      local job = {job_type = 1, flags = {suspend = false}, job_items = {elements = {}}}
      local b = {id = id, x1 = x, x2 = x, y1 = 5, y2 = 5, z = 3, centerx = x, centery = 5, name = '', stage = 0,
                 jobs = {job}, trap_type = trap and env.df.trap_type[trap]}
      function b:getType() return env.df.building_type[kind] end
      function b:getBuildStage() return self.stage end
      function b:getMaxBuildStage() return self.max or 1 end
      table.insert(W.all, b)
      return b
    end
    function W.drop(b) for i, x in ipairs(W.all) do if x == b then table.remove(W.all, i) return end end end
    env.xyz2pos = function(x, y, z) return {x = x, y = y, z = z} end
    env.dfhack = {job = {getWorker = function(j) return j.worker end},
      maps = {getWalkableGroup = function(p) return p.x < 50 and 1 or 7 end},
      units = {getCitizens = function() return {} end, isAdult = function() return true end},
      constructions = {findAtTile = function() return nil end},
      buildings = {deconstruct = function(b)          -- (Buildings.cpp, 53.17-r1: only stage 0 goes at once)
                     if b.stage > 0 then table.insert(b.jobs, {job_type = 2, flags = {}}) return false end
                     W.drop(b) return true end,
                   findAtTile = function(p) for _, b in ipairs(W.all) do if b.centerx == p.x then return b end end end}}
    local U = {now_tick = function() return env.df.global.cur_year * 403200 + env.df.global.cur_year_tick end,
               site_get = function(k, d) return W.saved[k] or d end, site_put = function(k, v) W.saved[k] = v end}
    local B = {elevation_offset = function() return -100 end, citizen_groups = function() return W.groups end}
    W.own = {}
    function B.qf_try(mode, cells, z, x, y)
      if W.refuse == cells[1].text or W.refuse == 'all' then return false end
      table.insert(W.placed, cells[1].text)
      W.next = (W.next or 900) + 1
      W.add(W.next, cells[1].text == 'b' and 'Bed' or 'Trap', x, ({Ts = 'StoneFallTrap', Tw = 'WeaponTrap'})[cells[1].text])
      return true
    end
    local L = {job_labor = function() return 1 end}
    local G = {ai_planned_building = function(b) return W.own[b.id] == true end,
               note_gate_planned = function(p) W.own[env.dfhack.buildings.findAtTile(p).id] = true end}
    env.reqscript = function(n) return ({['ai-gates'] = G, ['ai-util'] = U, ['ai-builder'] = B, ['ai-labor'] = L})[n] or {} end
    env.require = function(n)
      if n ~= 'plugins.buildingplan' then error('none') end
      return {isPlannedBuilding = function(b) return b.want ~= nil end, getDescString = function(b) return b.want end}
    end
    assert(load(src, 'ai-feat-built', 't', env))()
    return env
    """

    def lua_watch():
        lua = LuaRuntime(unpack_returned_tuples=True)
        env = lua.execute(WATCH, (ROOT / "lua" / "ai-feat-built.lua").read_text(encoding="utf-8"))
        return lua, env, env.W

    @test("lua built_watch: the age kept from the first sight, the blocker read from the game, built and gone told apart")
    def _():
        lua, env, W = lua_watch()
        trap = W.add(1, "Trap", 10, "WeaponTrap")
        trap.want = "1 Trapcomp"
        trap.jobs[1].job_items.elements = lua.table_from([1])
        far, bed = W.add(2, "Bed", 70), W.add(3, "Bed", 12)
        env.watch()
        env.df["global"].cur_year_tick = 30 * DAY
        W.add(4, "Bridge", 20)
        r = env.watch()
        rows = {x.id: x for x in r.list.values()}
        assert r.n == 4 and rows[1].days == 30 and rows[4].days == 0 and rows[1].trap == "WeaponTrap", dict(rows[1])
        assert rows[2].reach is False and rows[3].reach is True and rows[3].labour == "MASON" and rows[3].holders == 0
        bed.stage = 1
        W.drop(far)
        r = env.watch()
        assert r.more is None and r.n == 2 and r.done == 1 and [g.id for g in r.gone.values()] == [2], dict(r)
        assert r.gone[1].last == "its job waiting for a builder", dict(r.gone[1])          # (0.117)

    @test("lua built_replan: a weapon trap as a stone-fall trap, put back when refused; not a lever, a bridge, one worked on")
    def _():
        lua, env, W = lua_watch()
        act = env.FEATURE.actions.built_replan

        def go(ids, as_, **kw):
            return act(lua.table_from({"ids": lua.table_from(ids), "as": as_, **kw}))
        W.add(1, "Trap", 10, "WeaponTrap")
        assert "no record" in go([1], "stonefall").error and not len(W.placed)       # the player's
        for i in range(1, 9):
            W.own[i] = True
        assert go([1], "stonefall", dry_run=True).ok and not len(W.placed)
        r = go([1], "stonefall")
        assert r.ok and list(W.placed.values()) == ["Ts"], dict(r)
        assert [x.re for x in env.watch().list.values()] == [True]        # marked: never replanned twice
        W.add(2, "Trap", 20, "WeaponTrap")
        W.refuse = "Ts"
        r = go([2], "stonefall")
        assert not r.ok and "put back" in r.error and list(W.placed.values())[-1] == "Tw", dict(r)
        W.add(7, "Trap", 25, "WeaponTrap")
        env.watch()
        W.refuse = "all"
        r = go([7], "stonefall")
        assert not r.ok and r.lost == 1 and "nothing stands" in r.error, dict(r)
        assert [g.id for g in env.watch().gone.values()] == [7]
        W.refuse = None
        W.add(3, "Trap", 30, "Lever")
        W.add(4, "Bridge", 40)
        W.add(5, "Bed", 41).jobs[1].worker = True
        for i in (3, 4, 5):
            assert not go([i], "again").ok, i
        begun = W.add(8, "Bed", 45)                            # half built, its builder gone: deconstruct would only queue a job
        begun.stage, begun.max = 1, 3
        n = len(W.placed)
        r = go([8], "again")
        assert not r.ok and "begun" in r.error and r.lost is None and len(W.placed) == n and len(begun.jobs) == 1, dict(r)
        W.add(6, "Bed", 43)
        assert go([6], "again").ok and list(W.placed.values())[-1] == "b"


if __name__ == "__main__":
    finish()
