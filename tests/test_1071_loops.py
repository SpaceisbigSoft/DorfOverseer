"""(0.107.1) Rules that repeat without effect: the staircase down to a level never raised,
levels begun and left, goals already met called refusals, asks the report itself answers.

    python tests/test_1071_loops.py

Numbers are from the runs of 23 Dec (evid b2-b4 and the six forts' night).
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from harness import test, finish  # noqa: E402
from lua_modules_util import whole_src  # noqa: E402

import planner  # noqa: E402
import planner_society  # noqa: E402
import planner_upkeep as UP  # noqa: E402
from planner import Memory, record  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, TICKS_PER_DAY, Proposal, _refused_wait  # noqa: E402

try:
    import test_r37_dig_jobs as D37  # noqa: E402  (its fake map and jobs; its own tests run only when it is run)
    LUA, B, W = D37.LUA, D37.B, D37.W
except ImportError:
    LUA = B = W = None

RULE = planner._dig_stall_rule


def day(n, year=251):
    return {"year": year, "tick": int(n * TICKS_PER_DAY), "season": "spring"}


# --- the staircase down (lua) ------------------------------------------------------------

def lower_level():
    """A 3-tile level at z 20 under a stair at x55 y55 that ends at z 22 (an up stair)."""
    W.reset()
    g = D37.lua_setup()
    p = D37.level(pri="")
    p["stair"] = LUA.table_from({"x": 55, "y": 55})
    p["stairs"] = LUA.table_from({i + 1: LUA.table_from({"z": z, "text": t})
                                  for i, (z, t) in enumerate(((22, "i"), (21, "i"), (20, "u")))})
    W.set(55, 55, 22, LUA.table_from({"shape": "STAIR_UP", "designated": True, "dig_text": "i"}))
    for z, t in ((21, "i"), (20, "u")):
        W.set(55, 55, z, LUA.table_from({"designated": True, "dig_text": t}))
    return g


def need_lua():
    assert LUA is not None, "lupa is not installed"


@test("lua: raising a level under the main stair raises the staircase to it, and renews its unworked job")
def _():
    need_lua()
    g = lower_level()
    g.set_jobs(LUA.table_from({1: D37.job(55, 55, 22)}))
    r = B.prioritize_project(1, 2)
    assert r.ok and r.tiles == 6 and r.way == 3 and r.renewed == 1, dict(r)      # (old code: 3 tiles, the stair untouched)
    assert len(g.JOBS) == 0
    assert W.get(55, 55, 22).dig_text == "i2" and W.get(55, 55, 21).dig_text == "i2", dict(W.get(55, 55, 22))
    assert W.get(55, 55, 20).dig_text == "u2" and W.get(50, 50, 20).dig_text == "d2"


@test("lua: a raise asked again renews the staircase's job, and first of all when asked at 1")
def _():
    need_lua()
    g = lower_level()
    B.prioritize_project(1, 2)
    g.set_jobs(LUA.table_from({1: D37.job(55, 55, 22)}))
    r = B.prioritize_project(1, 2)
    assert r.already and r.renewed == 1 and W.get(55, 55, 22).dig_text == "i2", dict(r)     # (old code: renewed 0)
    r = B.prioritize_project(1, 1)
    assert r.priority == 1 and W.get(55, 55, 22).dig_text == "i1", dict(r)


@test("lua: free_dig_jobs renews the staircase's job; a stair carved already is left alone")
def _():
    need_lua()
    g = lower_level()
    W.set(55, 55, 22, LUA.table_from({"shape": "STAIR_UPDOWN", "designated": False}))
    g.set_jobs(LUA.table_from({1: D37.job(55, 55, 21), 2: D37.job(55, 55, 22)}))
    r = B.free_dig_jobs(1)
    assert r.ok and r.renewed == 1 and len(g.JOBS) == 1, dict(r)                  # (old code: renewed 0, 47 days long)
    assert W.get(55, 55, 21).designated and not W.get(55, 55, 22).designated


@test("lua: a well's stairs and gallery are renewed, its channel and a step held undug are not")
def _():
    need_lua()
    W.reset()
    g = D37.lua_setup()
    p = D37.level(dig_done="open")
    p["shaft_stairs"] = LUA.table_from({1: LUA.table_from({"x": 60, "y": 50, "z": 19, "key": "i"}),
                                        2: LUA.table_from({"x": 60, "y": 50, "z": 18, "key": "u"})})
    p["gallery"] = LUA.table_from({1: LUA.table_from({"x": 59, "y": 50})})
    p["held"] = LUA.table_from({"z": 18, "stair": LUA.table_from({"x": 60, "y": 50})})     # (0.109.5) held by its record
    W.set(60, 50, 19, LUA.table_from({"designated": True, "dig_text": "i"}))
    W.set(59, 50, 20, LUA.table_from({"designated": True, "dig_text": "d"}))
    g.set_jobs(LUA.table_from({1: D37.job(60, 50, 19), 2: D37.job(59, 50, 20), 3: D37.job(50, 50, 20),
                               4: D37.job(60, 50, 18)}))
    r = B.free_dig_jobs(1)
    assert r.renewed == 2 and len(g.JOBS) == 2, dict(r)
    assert W.get(60, 50, 19).dig_text == "i" and W.get(59, 50, 20).dig_text == "d"


# --- a level begun and left (brain) ------------------------------------------------------

def asks(m, proj, d, cfg=CFG):
    out = []
    RULE({"date": day(d)}, m, cfg, [proj], out, [])
    return out


def barracks(dug=87, **dig):
    """b2 67cb, 1 Granite 251: the barracks as reported (87 of 159, 12 jobs with no worker)."""
    return {"id": 16, "kind": "barracks", "phase": "dig",
            "dig": dict({"dug": dug, "total": 159, "digging": 0, "queued": 12,
                         "waiting": ["x121 y165 z168: Dig, no worker (dessource, priority 4)"]}, **dig)}


@test("a level begun with nothing dug for a week is dug first, first of all a week later, and rests once it moves")
def _():
    m, p = Memory(), barracks()
    assert asks(m, p, 0) == [] and asks(m, p, 6) == []
    got = [q for q in asks(m, p, 7) if q.rule == "dig_first"]
    assert len(got) == 1 and got[0].action == {"type": "prioritize_dig", "project_id": 16, "priority": 2}, got
    record([(got[0], {"ok": True, "tiles": 72, "priority": 2})], {"date": day(7)}, m)
    assert asks(m, p, 10) == []
    got = [q for q in asks(m, p, 14) if q.rule == "dig_first"]
    assert len(got) == 1 and got[0].action["priority"] == 1, got
    record([(got[0], {"ok": True, "tiles": 72, "priority": 1})], {"date": day(14)}, m)
    assert asks(m, barracks(90), 15) == [] and asks(m, barracks(90), 20) == []


@test("off with upkeep_dig_finish_days 0: as before, nothing until the 28 days' renewal")
def _():
    m, cfg = Memory(), dict(CFG, upkeep_dig_finish_days=0)
    for d in (0, 7, 14, 27):
        assert asks(m, barracks(), d, cfg) == [], d
    assert [q.rule for q in asks(m, barracks(), 28, cfg)] == ["dig_jobs"]


@test("a well's channel: renewed at priority 1 after a renewal for nothing, and no free_dig_jobs beside it")
def _():
    m = Memory()
    well = {"id": 8, "kind": "well", "phase": "dig",
            "dig": {"dug": 0, "total": 1, "queued": 1, "renewed": 1, "well_check": {"cause": "unworked"}}}
    asks(m, well, 0)
    got = asks(m, well, 30)
    assert [(q.rule, q.action.get("priority")) for q in got] == [("well_dig", 1)], got


# --- water already restricted ------------------------------------------------------------

def restrict(rule="ice_traffic", x=115, y=147):
    return Proposal(rule, {"type": "restrict_water", "levels": [172, 171, 170], "x": x, "y": y, "radius": 60}, "", 2)


@test("restrict_water: done, or done long since, rests that water for both rules; other water is asked at once")
def _():
    for said in ({"ok": True, "marked": 54, "water_tiles": 54}, {"ok": True, "already": True, "marked": 0}):
        m, s = Memory(), {"date": day(10)}
        record([(restrict(), said)], s, m)
        now = planner.abs_tick(s)
        for rule in ("ice_traffic", "water_traffic"):
            assert _refused_wait(m, restrict(rule), now + 7 * TICKS_PER_DAY), rule
            allowed, held = planner.select([restrict(rule)], {"date": day(20)}, m)
            assert not allowed and "all restricted" in held[0] and "refused" not in held[0], held
        assert _refused_wait(m, restrict(x=124), now + 1) is None
        assert _refused_wait(m, restrict(x=117, y=149), now + 1)      # (0.111) the middle moved by two tiles: no other water
        assert _refused_wait(m, restrict(), now + 85 * TICKS_PER_DAY) is None


@test("lua: all tiles restricted already is an ok answer, not a refusal")
def _():
    src = whole_src("ai-bridge-actions-civic.lua")
    part = src[src.index("function act_restrict_water"):src.index("function act_free_slabs")]
    assert "return {ok = true, already = true" in part and "if seen == 0 then return reject(" in part


# --- asks the report answers itself --------------------------------------------------------

def cups(piles, forbidden=0):
    out, notes = [], []
    planner_society._cups_home_rule({"free_cups_detail": {"why": {"pile_refuses": 20}, "piles": piles,
                                                          "forbidden_in_halls": forbidden}}, 3, out, notes)
    return out, notes


@test("cups_home: with no pile it could set nothing is asked (30 of 30 refused); with one, or a forbidden cup, it is")
def _():
    out, notes = cups({"finished_goods": 0, "take_goblets": 0})
    assert out == [] and any("wait for a finished goods pile" in n for n in notes), notes
    assert cups({"finished_goods": 1, "take_goblets": 0, "open": 0})[0] == []         # the caravans' pile alone
    assert len(cups({"finished_goods": 1, "take_goblets": 0, "open": 1})[0]) == 1
    assert len(cups({"finished_goods": 1, "take_goblets": 0})[0]) == 1                # an older bridge
    assert len(cups({"finished_goods": 0}, forbidden=2)[0]) == 1


@test("miasma in the caverns is no 'rot lying indoors'; near the dwarves, or unread, it is")
def _():
    from planner_military_threats import _hazard_rules
    for living, words in ((0, "none where the dwarves live"), (9, "9 of them where the dwarves live: rot"),
                          (None, "in 112 places: rot lying indoors")):
        notes = []
        _hazard_rules({"miasma": {} if living is None else {"tiles": 112, "living": living}, "date": day(1),
                       "hazards": {"miasma": 112}, "dwarves": {"total": 11}, "others_on_map": {}, "stocks": {},
                       "buildings": {}, "threats": {}, "military": {}, "orders": []}, Memory(), CFG, [], notes, {})
        assert [n for n in notes if "miasma" in n and words in n], notes


def soldiers(n, **more):
    from planner_military_squads import crossbows_wanted
    return crossbows_wanted({"date": day(1), "others_on_map": {}, **more}, Memory(), CFG, {"militarism": 150}, [{"id": 1, "members": n}])


@test("crossbow shop: not for a squad of one or two; from four, or once a flier or fire breather was met")
def _():
    assert soldiers(1) == "" and soldiers(3) == ""
    assert "Militarism 150" in soldiers(4)
    from planner_military_squads import crossbows_wanted
    m = Memory()
    m.ranged_need = {"tick": planner.abs_tick({"date": day(1)}), "why": "a flier (a roc)"}
    assert "a flier" in crossbows_wanted({"date": day(2), "others_on_map": {}}, m, CFG, {}, [])


# --- a gate the game says is not stuck -------------------------------------------------------

def split_fort(d, scanned):
    pc = {"id": 6, "kind": "hatch", "x": 108, "y": 149, "z": 171, "split": True, "state": "open"}
    e = {"id": 1, "kind": "surface", "x": 108, "y": 149, "z": 171, "equipment": [pc]}
    return {"date": day(d), "entrances": {"list": [e], "scanned_tick": scanned,
                                          "stranded": [{"id": 3, "name": "Zasit", "cause": "gate_stuck", "stuck_gate": 6}]},
            "others_on_map": {}, "map": {"elevation_offset": -129}}


@test("unstick_gate: 'not stuck now' is not asked again until a later look still finds it split a day on")
def _():
    import planner_gates_stuck as GS
    m, real = Memory(), GS.split_pieces
    GS_rows = GS.stuck_rows
    try:
        GS.split_pieces = lambda s: {6: (s["entrances"]["list"][0]["equipment"][0], s["entrances"]["list"][0])}
        GS.stuck_rows = lambda s: {6: s["entrances"]["stranded"]}

        def go(d, scanned):
            out = []
            GS._gate_stuck_rule(split_fort(d, scanned), m, CFG, out, [])
            return [p for p in out if p.rule == "gate_stuck"]
        t = lambda d: planner.abs_tick({"date": day(d)})       # noqa: E731
        first = go(1, t(1))
        assert len(first) == 1 and first[0].action["step"] == 1, first
        GS.note_gate_stuck(first[0], {"ok": False, "split_after": False, "error": "it is not stuck now"},
                           split_fort(1, t(1)), m, t(1))
        assert m.rescan_entrances is True                      # the map read again: the strays' cause with it
        assert go(1.5, t(1)) == [] and go(1.5, t(1.4)) == [] and go(3, t(1)) == []
        assert len(go(3, t(2.9))) == 1
    finally:
        GS.split_pieces, GS.stuck_rows = real, GS_rows


# --- links, meals, the kept cook ---------------------------------------------------------------

@test("link_lever: with under 2 free mechanisms they are made, the bridge isn't asked (18 of 28 refused)")
def _():
    import test_planner as TP
    for free, want in ((0, "mechanisms"), (1, "mechanisms"), (2, "gate_lever"), (None, "gate_lever")):
        s = TP.lever_state(lever_linked=0)
        s["entrances"]["free_mechanisms"] = free
        out = []
        planner._lever_rule(s, Memory(), CFG, s["entrances"]["entrances"], planner.abs_tick(s), out)
        assert [p.rule for p in out] == [want], (free, out)


def fort(**more):
    return {"date": day(60), "dwarves": {"total": 11}, "buildings": {"workshops": {"Kitchen": 1}}, "orders": [], **more}


@test("lavish meals: none while under 4 worthy ingredients are in store, and no more than they make")
def _():
    from order_check import order_gate
    def gate(kept, rule="needs_meal"):
        p = Proposal(rule, {"type": "work_order", "recipe": "prepare_lavish_meal", "amount": 5}, "", 5, True)
        s = fort(farms_kitchen={} if kept is None else {"cheap_kept": kept})
        return order_gate(p, s, Memory(), CFG, planner.abs_tick(s)), p.action["amount"]
    assert "2 of the 4" in gate(2)[0]
    assert gate(9) == (None, 2) and gate(80) == (None, 5) and gate(None) == (None, 5)
    assert gate(2, "food")[0] is None


@test("a meal order stuck at the kept cook's kitchen opens it, and no new trainee for 56 days")
def _():
    import planner_welfare as PW
    from features import f_upkeep
    s = fort(welfare={"cook": {"unit": 5, "name": "Onul", "free": True, "skill": 2}},
             supplies={"cooks": {"best": 2}, "good_meals": 0}, needs={"needs": {"EatGoodMeal": {"distracted": 8}}},
             orders=[{"id": 34, "job": "PrepareMeal", "by_ai": True, "recipe": "prepare_lavish_meal",
                      "jobs": {"permitted": 1, "working": 0, "n": 1}}])
    m, now = Memory(), planner.abs_tick(s)
    m.ext = {}
    m.order_watch = {"34": {"since": now - 6 * TICKS_PER_DAY}}
    assert PW.cook_train_due(s, CFG, m) == ""
    m.order_watch["34"].update(since=now - 8 * TICKS_PER_DAY, worked=now - 2 * TICKS_PER_DAY)
    assert PW.cook_train_due(s, CFG, m) == ""                       # he works at it
    m.order_watch["34"]["worked"] = now - 8 * TICKS_PER_DAY
    out = []
    PW._cook_rule(s, CFG, out, m)
    assert out[0].action == {"type": "train_cook", "release": True, "stuck": True}, out
    f_upkeep.record(out[0].action, {"ok": True, "released": 1}, m, now)
    s["welfare"]["cook"] = {}
    assert PW.cook_train_due(s, CFG, m) == ""
    s["date"] = day(60 + 57)
    assert PW.cook_train_due(s, CFG, m) == "train"


# --- recreation, the survey's slot -----------------------------------------------------------

@test("recreation: 'unchanged' and nobody moved are held 15 real minutes, then longer; ended by one more unhappy")
def _():
    m = Memory()
    m.ext = {}
    p = Proposal("recreation", {"type": "recreation", "max": 3, "days": 28, "friends": 1}, "", 4)
    s = {"date": day(6), "wall_time": 1000.0, "dwarves": {"adults": 11, "stress": {"very_unhappy": 0}}}
    # b2 67cb, 6 Granite: the answer as it came
    r = {"action": "recreation", "added": [], "burrow_id": 1, "members": 0, "ok": True, "released": [], "tiles": 154}
    for said in (r, {"ok": True, "unchanged": True, "members": 0}):
        assert UP.note_answer(m, p, said, planner.abs_tick(s), s, CFG) == "none"
    assert UP.noop_held(m, p, dict(s, wall_time=1000.0 + 1700), CFG)           # the second hold: 1800
    assert not UP.noop_held(m, p, dict(s, wall_time=1000.0 + 1900), CFG)
    assert not UP.noop_held(m, p, dict(s, dwarves={"adults": 11, "stress": {"very_unhappy": 1}}), CFG)


@test("the water survey's slices ride in the upkeep lane: never an ordinary slot somebody waits for")
def _():
    m = Memory()
    m.ext = {}
    ps = [Proposal("water", {"type": "survey_water"}, "", UP.SURVEY_AGAIN)]
    ps += [Proposal(f"r{i}", {"type": "noop", "n": i}, "", 6) for i in range(4)]
    allowed, _held = planner.select(ps, {"date": day(1), "wall_time": 5000.0}, m)
    assert sum(p.rule.startswith("r") for p in allowed) == CFG["max_actions_per_cycle"], [p.rule for p in allowed]
    assert UP.is_upkeep(ps[0]) and not UP.is_upkeep(Proposal("water", {"type": "survey_water"}, "", 7))


# --- the werebeast watcher's log ---------------------------------------------------------------

@test("weres: each line of the game watcher's log reaches the journal once")
def _():
    from features import f_weres
    m = Memory()
    m.ext = {}
    log = [{"tick": 101230000, "phase": 26, "what": "put_in", "text": "Stakud walled in"},
           {"tick": 101230000, "phase": 26, "what": "put_in", "text": "Zasit walled in"}]
    s = {"werewatch": {"armed": True, "log": log}}
    got = f_weres.journal(s, m)
    assert [e["text"] for e in got] == ["Stakud walled in", "Zasit walled in"] and got[0]["kind"] == "weres", got
    assert f_weres.journal(s, m) == []
    log.append({"tick": 101230000, "phase": 26, "what": "put_in", "text": "Bembul walled in"})
    assert [e["text"] for e in f_weres.journal(s, m)] == ["Bembul walled in"]
    log.append({"tick": 101236000, "phase": 2, "what": "let_out", "text": "Stakud let out"})
    assert [e["what"] for e in f_weres.journal(s, m)] == ["let_out"]
    assert f_weres.journal(s, m) == [] and json.dumps(m.ext)
    old = {"werewatch": {"armed": True, "log": [dict(log[0], tick=100000000)]}}      # an older save loaded
    assert len(f_weres.journal(old, m)) == 1
    assert f_weres.journal({"werewatch": {"armed": True, "log": {}}}, m) == []


# --- farms -----------------------------------------------------------------------------------------

@test("farm crops: a plot DF emptied when it was finished gets the same crops back")
def _():
    import test_106_farms as F106
    _lua, Wf = F106.world()
    plots = [Wf.plot(6) for _i in range(3)]
    for k, n in ((1, 9), (2, 7), (3, 8), (4, 5)):
        Wf.seeds[k] = n
    Wf.set_seeds()
    Wf.env.set_farm_crops(_lua.table(), False)
    before = [[b.plant_id[k] for k in range(4)] for b in plots]
    for k in range(4):
        plots[0].plant_id[k] = -1
    Wf.seeds[1], Wf.seeds[4] = 3, 30                      # the seeds counted another way round by now
    Wf.set_seeds()
    Wf.env.set_farm_crops(_lua.table(), False)
    assert [[b.plant_id[k] for k in range(4)] for b in plots] == before


# --- tools/log_loops.py -----------------------------------------------------------------------------

LOG = """[2026-12-23 14:24:11]   [14:24:11] Connected: bridge 0.106.2, DFHack 53.17-r1
[2026-12-23 14:24:44]   [14:24:44] 1 Granite y251: 3 proposal(s), 2 allowed
[2026-12-23 14:24:44]   [14:24:44]   held: water: action limit for this cycle reached
[2026-12-23 14:24:44]   [14:24:44]   ice_traffic: cold: go round -> {"type": "restrict_water", "x": 1} [refused: all 7 tiles]
[2026-12-23 14:24:44]   [14:24:44]   recreation: rest -> {"type": "recreation", "max": 2} [done]
[2026-12-23 14:25:44]   [14:25:44] 2 Granite y251: 3 proposal(s), 1 allowed
[2026-12-23 14:25:44]   [14:25:44]   recreation: rest -> {"type": "recreation", "max": 2} [done]
"""


@test("log_loops: counts done, refused, the same again, and what filled a crowded cycle")
def _():
    import log_loops as LL
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "unattended.log").write_text(LOG, encoding="utf-8")
        t = LL.read([d])
        rows = {r["rule"]: r for r in t.table()}
        assert rows["ice_traffic"]["refused"] == 1 and rows["ice_traffic"]["score"] == 2, rows
        assert rows["recreation"]["done"] == 2 and rows["recreation"]["same"] == 1 and rows["recreation"]["crowded"] == 1
        assert t.limited["water"] == 1 and "all # tiles" in LL.show(t, 5)
        assert not LL.read([d], "0.107").rows
        assert LL.main([d]) == 0 and LL.main([str(Path(d) / "nothing")]) == 1


if __name__ == "__main__":
    finish()
