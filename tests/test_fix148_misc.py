"""(fix148, builder 10) Small loops from the 0.105.147 triage.

  * X6 artifact_display: the ledger keeps 24 records, so M artifacts on N
    displays pushed each other's pair holds out. The ITEM is held in the
    rule's own record (Memory.repeat_book["artifact_items"]): while the
    report names an item-side cause (in a container, out of reach, near a
    danger), and once its no-effect streak held it on two displays. The
    report now reads the item's side without a try (a refused one leaves
    none), the display's side apart (display_unreachable / display_near_danger).
  * cavern_way_build: not asked while Cavern1 is undiscovered and the AI may
    not open it (the bridge waits "the first cavern is not found yet").
  * dig_first: never a way in (its stairs and channels: "nothing left to dig").
  * cavern_farm: the refused spots kept (several, a real-time expiry), so two
    refused junctions don't take turns.
  * burial: burial_assign counts the report's why.assignable (entomb_dead's
    own test); burial_corner not asked at the corner coffins' cap, a
    Needs-you line only when no tomb level can come.

    python tests/test_fix148_misc.py
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import test, finish, need_lua  # noqa: E402

from planner import (PLANNER_CONFIG, Memory, plan, record, select, note_cycle, abs_tick,  # noqa: E402
                     TICKS_PER_DAY, TICKS_PER_YEAR)
import planner_artifacts as PA  # noqa: E402
import planner_attempts as A  # noqa: E402
import digest  # noqa: E402

CFG = dict(PLANNER_CONFIG, artifacts_on=False)   # (0.106) the old way, artifacts_on off
BASE = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
LUA = ROOT / "lua"
WALL0 = 1_800_000_000.0


# --- X6 artifact_display ------------------------------------------------------------------

def art(iid, **kw):
    a = {"id": iid, "item_id": iid, "mine": True, "state": "loose", "kind": "WEAPON", "name": f"Art{iid}"}
    a.update(kw)
    return a


def afort(days=0.0, arts=None, displays=(493, 494, 495), wall=None):
    s = copy.deepcopy(BASE)
    s["date"] = dict(s["date"], year=250, tick=200000, season="summer")
    t = abs_tick(s) + int(days * TICKS_PER_DAY)
    s["date"] = dict(s["date"], year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
    arts = arts if arts is not None else [art(100)]
    s["artifacts"] = {
        "artifacts": [dict(a) for a in arts],
        "rooms": [{"zone_id": 11, "type": "LIBRARY", "secure": True, "visitors": False, "displays": len(displays),
                   "outside": False, "doors": 1, "openings": 0}],
        "displays": [{"id": d, "zone_id": 11, "kind": "pedestal", "items": 0, "ai": True, "built": True}
                     for d in displays],
        "free": {"pedestal": 0, "case": 0}, "api": {"display_job": True}, "counts": {"total": len(arts)},
        "read_at": t}
    s = digest.normalize(s)
    s["wall_time"] = WALL0 if wall is None else wall
    return s


def acycle(s, m, job=1):
    notes = note_cycle(s, m, CFG)
    props, pnotes = plan(s, m, CFG)
    notes = notes + pnotes
    props = [p for p in props if p.rule == "artifact_display"]
    allowed, _ = select(props, s, m, CFG)
    for p in allowed:
        record([(p, {"ok": True, "job_id": job, "item_id": p.action["item_id"],
                     "building_id": p.action["building_id"], "kind": "pedestal"})], s, m, CFG)
    return allowed, notes


@test("X6: an item-side cause in the report (out of reach, in a container, near a danger): not asked, the item "
      "held in the rule's own record, a game day and an hour of real time")
def _():
    for code in ("unreachable", "in_container", "near_danger"):
        m = Memory()
        allowed, _ = acycle(afort(0, [art(100, why_not=[code])]), m)
        assert not allowed, (code, allowed)
        rec = PA._item_book(m)["100"]
        assert rec["k"] == "side" and rec["why"] == code, rec
        # the cause gone from the report: still held (its real hour not past), though the game day is
        allowed, _ = acycle(afort(2, [art(100)], wall=WALL0 + 600), m)
        assert not allowed, (code, allowed)
        allowed, _ = acycle(afort(3, [art(100)], wall=WALL0 + 3700), m)
        assert [p.action["item_id"] for p in allowed] == [100], (code, allowed)
    # a display-side cause holds nothing on the item
    m = Memory()
    allowed, _ = acycle(afort(0, [art(100, why_not=["display_unreachable"])]), m)
    assert allowed and "100" not in PA._item_book(m), allowed


@test("X6: the other artifacts go on while one is held on its own side")
def _():
    m = Memory()
    allowed, _ = acycle(afort(0, [art(100, why_not=["unreachable"]), art(101)]), m)
    assert [p.action["item_id"] for p in allowed] == [101], allowed


@test("X6: the no-effect streak held on two displays holds the item itself: not asked again on a third display "
      "even with the ledger's records gone (pruned: 24 kept); said once")
def _():
    m = Memory()
    asked, said = [], []
    for i in range(30):
        allowed, notes = acycle(afort(i * 1.05), m, 1000 + i)
        asked += [(i, p.action["building_id"]) for p in allowed]
        said += [n for n in notes if "the artifact itself is held" in n]
    bids = [b for _, b in asked]
    assert bids[:3] == [493] * 3 and set(bids) == {493, 494}, asked     # never the third display
    assert len(asked) <= 7 and asked[-1][0] <= 6, asked                 # without: about every other cycle, for ever
    assert len(said) == 1 and "Art100" in said[0], said
    rec = PA._item_book(m)["100"]
    assert rec["k"] == "streak" and rec["n"] == 1, rec
    # the ledger's records evicted (M artifacts x N displays): the item stays held
    A.ledger_book(m).clear()
    for i in range(30, 36):
        allowed, _ = acycle(afort(i * 1.05), m, 2000 + i)
        assert not allowed, allowed
    # a week of game time and 6 real hours past: asked again
    allowed, _ = acycle(afort(60, wall=WALL0 + 7 * 3600), m, 3000)
    assert [p.action["item_id"] for p in allowed] == [100], allowed


@test("X6: the item hold's longer side wins (game days or real minutes); the record stays small")
def _():
    m = Memory()
    s = afort(0)
    PA.hold_item(m, s, 7, "streak")
    assert PA.item_held(m, afort(8, wall=WALL0 + 60), 7) is not None        # real minutes left
    assert PA.item_held(m, afort(1, wall=WALL0 + 7 * 3600), 7) is not None  # game days left
    assert PA.item_held(m, afort(8, wall=WALL0 + 7 * 3600), 7) is None
    rec = PA.hold_item(m, afort(8, wall=WALL0 + 7 * 3600), 7, "streak")
    assert rec["n"] == 2 and rec["tu"] - abs_tick(afort(8)) == 14 * TICKS_PER_DAY, rec      # doubled
    for i in range(PA.ITEM_KEEP + 10):
        PA.hold_item(m, s, 1000 + i, "side")
    assert len(PA._item_book(m)) <= PA.ITEM_KEEP


def _artifacts_fake():
    src = (ROOT / "tests" / "test_artifacts.py").read_text(encoding="utf-8")
    ns = {"__name__": "test_artifacts_fake", "__file__": str(ROOT / "tests" / "test_artifacts.py")}
    exec(compile(src[:src.index("# --- 1. the report")], "test_artifacts_head", "exec"), ns)
    return ns


@test("X6 lua: the report reads the item's side with no try made (a refused one leaves none): out of reach, "
      "near a danger; the display's side apart once a try names one")
def _():
    need_lua()
    ns = _artifacts_fake()
    T, py = ns["T"], ns["py"]
    lua, env, w = ns["world"]()
    ns["first"](env, w, lua, 0)
    ns["temple"](lua, w, kind="LIBRARY")
    d = w.display(T(lua, {"x": 11, "y": 11}))
    w.with_jobs(d)
    reg = env.registry()
    reg.displays[1] = d.id
    w.site["ai-overseer/artifacts"] = reg
    it = w.art(T(lua, {"id": 3}))                       # at (1, 1, 100)

    def row():
        return [a for a in py(env.report())["artifacts"] if a["item_id"] == it.id][0]
    assert "why_not" not in row()
    env.citizen_groups = lua.eval("function() return {[1] = true} end")
    env.walk_group = lua.eval("function(x, y, z) if x < 5 then return 2 end return 1 end")
    r = py(env.display_artifact(T(lua, {"item_id": it.id, "building_id": d.id}), False))
    assert r.get("rejected") and "reach" in r["error"], r
    assert row()["why_not"] == ["unreachable"] and "out of the citizens' reach" in row()["why"], row()
    env.walk_group = lua.eval("function(x, y, z) return 1 end")
    env.danger_spots = lua.eval("function() return {{x = 2, y = 2, z = 100}} end")
    assert row()["why_not"] == ["near_danger"], row()
    env.danger_spots = lua.eval("function() return {} end")
    assert "why_not" not in row()
    # a try made, then the display cut off: the display's side
    r = py(env.display_artifact(T(lua, {"item_id": it.id, "building_id": d.id}), False))
    assert r["ok"], r
    d.jobs[1] = None
    it.flags.in_job = False
    env.walk_group = lua.eval("function(x, y, z) if x >= 10 then return 0 end return 1 end")
    assert row()["why_not"] == ["job_gone", "display_unreachable"], row()


# --- cavern_way_build -----------------------------------------------------------------------

def way_state(discovered, mode="ai"):
    import planner_cavern_way as CW  # noqa: F401
    s = {"date": {"year": 260, "tick": 50_000, "season": "spring"}, "dwarves": {"total": 40},
         "settings": {"open_caverns": mode}, "buildings": {"workshops": {}}, "others_on_map": {}, "deep": {},
         "threats": {}, "lures": {"lures": [], "candidates": []}, "cavern_way": {"state": "none"},
         "map": {"layers": [{"name": "Cavern1", "discovered": discovered, "z_top": 80, "z_bottom": 70},
                            {"name": "Cavern2", "discovered": True, "z_top": 50, "z_bottom": 40}]}}
    return s


def way_run(s):
    import planner_cavern_way as CW
    props, notes = [], []
    CW._cavern_way_rule(s, CFG, props, notes, Memory())
    return [p for p in props if p.rule == "cavern_way_build"]


@test("cavern_way_build: Cavern1 undiscovered and the AI may not open it: not asked (the bridge only waits); "
      "found, or open_caverns always, or no layer list: asked")
def _():
    assert not way_run(way_state(False, "never"))
    assert not way_run(way_state(False, "ai"))          # the AI's own test says no here (no shortage)
    assert way_run(way_state(True, "never"))
    got = way_run(way_state(False, "always"))
    assert got and got[0].action["unfound_ok"] is True, got
    s = way_state(False, "never")
    del s["map"]
    assert way_run(s)


# --- dig_first ------------------------------------------------------------------------------

@test("dig_first: never a way in (its stairs at its own priority: 'nothing left to dig'); other levels raised")
def _():
    from planner_building import _dig_stall_rule
    for kind, want in (("way_in", False), ("dig_way_in", False), ("well", False), ("hospital", True)):
        s = copy.deepcopy(BASE)
        s["projects"] = dict(s.get("projects") or {}, open=[{"id": 5, "kind": kind, "phase": "dig", "urgent": True,
                                                             "dig": {"total": 12, "dug": 0, "digging": 0}}])
        m = Memory()
        m.dig_seen = {"5": {"dug": 0, "tick": abs_tick(s) - 20 * TICKS_PER_DAY}}
        props = []
        _dig_stall_rule(s, m, CFG, s["projects"]["open"], props)
        assert bool([p for p in props if p.rule == "dig_first"]) == want, (kind, props)


# --- cavern_farm ----------------------------------------------------------------------------

def farm_state(refused=None, days=0, wall=WALL0):
    s = copy.deepcopy(BASE)
    s["date"]["season"] = "spring"
    cav = {"plots": 0, "tiles": 0}
    if refused:
        cav["refused_at"] = dict(refused, why="unreached")
    s["provisions"] = {"hunting": {"game": 0, "danger": 0, "hunters": 0, "ai_hunters": 0},
                       "butchery": {"standing": {}, "corpses": 0, "hides": 0, "ai_set": {}},
                       "meals": {"by_kind": {}, "servings": 0}, "fruit": {"zones": 0, "ai_zones": 0, "trees": 0},
                       "cavern": cav}
    s["dwarves"]["total"] = 30
    t = abs_tick(s) + days * TICKS_PER_DAY
    s["date"] = dict(s["date"], year=t // TICKS_PER_YEAR, tick=t % TICKS_PER_YEAR)
    s = digest.normalize(s)
    s["wall_time"] = wall
    s["others_on_map"]["threats"] = []
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 0
    s["deep"] = {"caverns": [{"name": "Cavern1", "discovered": True, "open": True, "z_top": 80, "z_bottom": 70,
                              "junctions": [{"x": 20, "y": 20, "z": 81, "cave": {"x": 20, "y": 21, "z": 80}},
                                            {"x": 50, "y": 20, "z": 81, "cave": {"x": 50, "y": 21, "z": 80}}]}],
                 "dangers": [], "cursed": []}
    s["farms"]["crops"] = {"MUSHROOM_HELMET_PLUMP": {"seeds": 40, "underground": True, "seasons": [0, 1, 2, 3]}}
    s["farms"]["plot_list"] = [{"tiles": 20, "underground": False}]
    return s


def farm_run(s, m):
    import planner_provisions as PP
    m.farm_failure = "no soil or muddy floor"
    props, notes = [], []
    PP._provisions_rules(s, CFG, 30, props, notes, m)
    return [p.action["at"]["x"] for p in props if p.rule == "cavern_farm"]


@test("cavern_farm: two refused junctions no longer take turns: each refused spot kept and passed over until "
      "its game week and 6 real hours pass")
def _():
    A_, B_ = {"x": 20, "y": 21, "z": 80}, {"x": 50, "y": 21, "z": 80}
    m = Memory()
    assert farm_run(farm_state(), m) == [20]
    assert farm_run(farm_state(A_), m) == [50]          # A refused: the next junction
    assert farm_run(farm_state(B_), m) == []            # B refused: A is still remembered (it was: A, B, A, B)
    assert farm_run(farm_state(None, days=1, wall=WALL0 + 600), m) == []
    # a game week on but not 6 real hours: still held; both past: asked again
    assert farm_run(farm_state(None, days=8, wall=WALL0 + 3600), m) == []
    assert farm_run(farm_state(None, days=8, wall=WALL0 + 7 * 3600), m) == [20]
    import planner_backoff
    assert len(planner_backoff.repeat_book(m, "cavern_farm")["refused"]) <= 6


# --- burial ---------------------------------------------------------------------------------

def dead_state(**why):
    return {"date": {"year": 271, "tick": 230593}, "_errors": {},
            "dead": {"unburied": 6, "free_tombs": 4, "why": dict(why)}, "projects": {"open": []}}


@test("burial_assign: counts the report's why.assignable (entomb_dead's own test), else why.free (older bridge)")
def _():
    import planner_welfare as PW
    assert PW.burial_assign_due(dead_state(free=3, assignable=0), CFG) == 0
    assert PW.burial_assign_due(dead_state(free=3, assignable=2), CFG) == 2
    assert PW.burial_assign_due(dead_state(free=3), CFG) == 3


@test("burial lua: the dead report counts why.assignable with ai-welfare's entomb_takes (the action's own test)")
def _():
    rep = (LUA / "ai-bridge-report-dead.lua").read_text(encoding="utf-8")
    assert "pcall(W.entomb_takes, it, side_ctx, owners)" in rep and "why.assignable = 0" in rep
    wel = (LUA / "ai-welfare.lua").read_text(encoding="utf-8")
    i = wel.index("function entomb_takes(it, ctx, owned)")
    body = wel[i:wel.index("\nend\n", i)]
    for bit in ("f.forbid", "f.dump", "f.in_job", "f.in_inventory", "on_ground", "owned[u.id]", "isDead"):
        assert bit in body, bit
    assert "function tomb_owners()" in wel


def corner_state(placed, tombs_open=False):
    s = {"date": {"year": 271, "tick": 230593}, "_errors": {}, "settings": {},
         "dead": {"unburied": 6, "free_tombs": 0, "why": {"free": 6}},
         "welfare": {"corner": {"placed": placed, "built": placed, "waiting": 0}, "coffin_items": 0},
         "projects": {"open": [{"id": 1, "kind": "tombs", "phase": "dig"}] if tombs_open else []},
         "buildings": {"workshops": {}}, "stocks": {}}
    return s


def corner_run(s, m):
    import planner_welfare as PW
    props, notes = [], []
    PW._burial_rules(s, CFG, props, notes, m, {})
    return [p for p in props if p.rule == "burial_corner"], [n for n in notes if n.startswith("[you]")]


@test("burial_corner: at the bridge's cap (40 corner coffins) not asked; a Needs-you line only when no tomb level "
      "can come (its search refused lately), never while one is under way")
def _():
    import planner_welfare as PW
    assert PW.CORNER_CAP == 40
    lua_cap = [ln for ln in (LUA / "ai-welfare.lua").read_text(encoding="utf-8").splitlines()
               if ln.startswith("CORNER_MAX")][0]
    assert "= 40" in lua_cap, lua_cap
    m = Memory()
    props, you = corner_run(corner_state(10), m)
    assert props and not you, (props, you)
    props, you = corner_run(corner_state(40), Memory())
    assert not props and not you, (props, you)           # a tomb level may still come
    s = corner_state(40)
    m = Memory()
    m.refusals['build:{"kind":"tombs"}'] = {"at": abs_tick(s) - TICKS_PER_DAY, "days": 2}
    props, you = corner_run(s, m)
    assert not props and len(you) == 1 and "6 dead unburied" in you[0], (props, you)
    props, you = corner_run(corner_state(40, tombs_open=True), m)
    assert not props and not you, (props, you)


if __name__ == "__main__":
    finish()
