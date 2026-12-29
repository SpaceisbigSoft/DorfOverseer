"""The great works on the ruler's menu (0.109 w3, brain/ruler_works.py): offered only where they can be had, one
switch for one fort under its lease, their steps in the ruler's slot, and never one dropped half done.

A real report (99 dwarves, a brook over the lowest halls) with the 0.109 sections put in as the bridge writes them.

    python tests/test_109_ruler_works.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

import digest  # noqa: E402
import planner  # noqa: E402
import planner_design as PD  # noqa: E402
import ruler_arms as A  # noqa: E402
import ruler_catalog as C  # noqa: E402
import ruler_facts as F  # noqa: E402
import ruler_gate as G  # noqa: E402
import ruler_lease as L  # noqa: E402
import ruler_loop  # noqa: E402
import ruler_place as RP  # noqa: E402
import ruler_turn as T  # noqa: E402
import ruler_works as W  # noqa: E402
from planner_core import Memory, Proposal, abs_tick  # noqa: E402

DAY = 1200
planner.PLANNER_CONFIG["ruler_mist_if_on"] = C.RULER_CONFIG["ruler_mist_if_on"] = False      # (0.111: tests/test_111_ruler_works.py)
planner.PLANNER_CONFIG["ruler_trial_works_on"] = C.RULER_CONFIG["ruler_trial_works_on"] = True      # (0.118: tests/test_118_rulermenu_choice.py)
planner.PLANNER_CONFIG["bait_on"] = False      # (0.119) on by itself now: off here, so that its lease has something to turn on
CFG = {**planner.PLANNER_CONFIG, **C.RULER_CONFIG, "ruler_mode": "scripted"}
RAW = gzip.open(ROOT / "tests" / "fixtures" / "f106" / "states" / "a-y254-summer.json.gz").read()


def raw(**over) -> dict:
    """The fort, with everything there that the seven works ask for."""
    s = json.loads(RAW)
    s["water"]["waters"].append({"kind": "magma", "magma": "pipe", "nearest": {"d": 40, "x": 100, "y": 120, "z": 150},
                                 "top": {"x": 100, "y": 120, "z": 150}, "d": 40, "tiles": 900})
    s["ambush"], s["bait"] = {"state": "none", "mechanisms": 4}, {"state": "none", "mechanisms": 4}
    s["grand_plan"] = {"step": "compose"}
    s["inner_depot"] = {"step": "plan"}
    s["founding"]["site"] = {"seed": 5, "nature": [{"kind": "cliff", "x": 90, "y": 140, "dist": 20, "dir": "west", "drop": 6}]}
    s["settings"]["traits"].update(trade=90, outsiders=90, fortification=0, caution=0)
    s["dwarves"]["idle_free"] = 9
    s["stocks"].update(boulders=400)
    for e in s["entrances"]["entrances"]:
        e["sealed"] = True
    s.update(over)
    return s


def fort(**over) -> dict:
    return digest.normalize(raw(**over))


def later(s, days) -> dict:
    s = copy.deepcopy(s)
    t = s["date"]["tick"] + days * DAY
    s["date"].update(year=s["date"]["year"] + t // 403200, tick=t % 403200)
    return s


def leased(s, kind, m=None):
    """A memory with this work's lease open."""
    m = m or Memory()
    b = L.book(m.ext)
    r = W.row(kind, s, m, CFG)
    x = C._row(kind, r["now"], r["target"], r["why"], r["block"], b, f"great:{kind}", params=r["params"], repeat=False)
    L.open_lease(b, x, {"name": "The Work", "params": {k: v[0] for k, v in r["params"].items()}}, abs_tick(s), "scripted", CFG)
    return m


def end(m, s, why="missed"):
    b = m.ext["ruler"]
    L.close(b, b["leases"][0]["id"], why, "over", abs_tick(s), CFG)


def planned(s, m, cfg=CFG):
    return ruler_loop.planned(planner.plan, s, m, cfg)[0]


def mist(stage, **more) -> dict:
    return {"works": {"mist": {"kind": "mist", "stage": stage, **more}}, "refused": {}}


# --- the rows -------------------------------------------------------------------------------

@test("rows: all seven where all is there; each with a measure read from the report, a deadline, a promise that fits")
def _():
    s, m = fort(), Memory()
    for kind in W.KINDS:
        r = W.row(kind, s, m, CFG)
        assert r and r["block"] == [], (kind, r)
        assert F.value(s, W.TABLE[kind][1], m) == r["now"] == 0 and r["target"] > 0, kind
        assert len(r["why"]) <= 100, (kind, len(r["why"]), r["why"])
    assert set(W.KINDS) < set(C.ROW_KINDS) and set(W.KINDS) < set(A.WORDS)
    rows = [r for r in C.menu(s, m, {}, {**CFG, "ruler_works_rows": 9}) if r["id"].startswith("great:")]
    assert {r["kind"] for r in rows} == set(W.KINDS) and all(r["repeat"] is (r["kind"] in W.PROVEN) and "site_lost" in r["stop_if"] for r in rows)
    for r in rows:
        assert L.can_open(L.book({}), r, abs_tick(s), CFG)[0], r


@test("rows: none without what the work needs, when the rules do it for every fort, or at the owner's word")
def _():
    def gone(kind, change, cfg=None):
        s = raw()
        change(s)
        return W.row(kind, digest.normalize(s), Memory(), {**CFG, **(cfg or {})}) is None

    def dry(s):
        s["water"]["bodies"] = [b for b in s["water"]["bodies"] if b["kind"] != "river"]
        s["water"]["waters"] = [b for b in s["water"]["waters"] if b.get("flow") != "flowing"]
        s["water"].pop("frozen_river", None)

    def low(s):
        for b in s["water"]["bodies"] + s["water"]["waters"]:
            if b["kind"] in ("river", "brook"):
                b["nearest"]["z"] = 150
    keep = lambda s: None  # noqa: E731
    assert gone("mist", dry) and gone("mist", low) and gone("mist", lambda s: s["dwarves"].update(total=39))
    assert gone("mist", lambda s: s["settings"].update(water_works=False)) and gone("mist", keep, {"mist_on": True})
    assert gone("mist", lambda s: s.update(waterworks={"refused": {"mist": {"why": "x", "tick": 1, "retired": 2}}, "works": {}}))
    assert gone("mist", lambda s: s.update(waterworks={"error": "lua"}))
    assert gone("magma", lambda s: s["water"].update(waters=[])) and gone("magma", keep, {"magma_forge_on": True})
    assert gone("magma", lambda s: s["settings"].update(magma_workshops=False))
    assert gone("nature", lambda s: s["founding"].pop("site")) and gone("nature", lambda s: s["settings"].update(landmark_pace="never"))
    assert gone("plan", lambda s: s.pop("grand_plan")) and gone("plan", lambda s: s.update(grand_plan={"step": "build", "levels": []}))
    assert gone("depot", lambda s: s["settings"]["traits"].update(fortification=90)), "its own rules dig it"
    assert gone("depot", keep, {"depot_where": "outside"}) and gone("ambush", lambda s: s["settings"].update(fortify_entrances=False))
    assert gone("ambush", lambda s: s["ambush"].update(given_up=True)) and gone("bait", lambda s: s["bait"].update(state="ready"))
    for kind in W.KINDS:
        assert gone(kind, keep, {"ruler_works_on": False}), kind


@test("rows: blocked, and it says why, in danger, without hands, shops or stone, by an open way in, and by another water work")
def _():
    def why(kind, change):
        s = raw()
        change(s)
        r = W.row(kind, digest.normalize(s), Memory(), CFG)
        return " / ".join(r["block"]) if r else None
    for kind in W.KINDS:
        assert "danger" in why(kind, lambda s: s.update(civ_alert=True)), kind
        if kind in W.PROVEN:                         # (0.118: it asks for workers and miners: test_118_rulermenu_choice)
            continue
        assert "hands" in why(kind, lambda s: s["dwarves"].update(idle_free=1)), kind
        assert "hands" in why(kind, lambda s: [s["dwarves"].pop(k) for k in ("idle_free", "idle_adults")]), "not known is not there"
    assert "stone" in why("mist", lambda s: s["stocks"].update(boulders=2, blocks=2))
    assert "mechanic" in why("ambush", lambda s: s["buildings"]["workshops"].pop("Mechanics"))
    assert "not every way in" in why("bait", lambda s: s["entrances"]["entrances"][0].update(sealed=False))
    pump = {"works": {"pump": {"kind": "pump", "stage": "digging"}}, "refused": {}}
    assert "another water work" in why("mist", lambda s: s.update(waterworks=pump)) and "another" in why("magma", lambda s: s.update(waterworks=pump))
    assert "no place" in why("mist", lambda s: s.update(waterworks={"works": {}, "refused": {
        "mist": {"why": "no rock", "tick": abs_tick(s) - 9 * DAY}}}))


@test("magma: the one-pit workshop's refusal is not the hall's: offered, and the water rule asks for the hall at once")
def _():
    s = fort()
    assert s["waterworks"]["refused"]["magma:MagmaForge"]["permanent"] and W.row("magma", s, Memory(), CFG)["block"] == []
    m = leased(s, "magma")
    a = [p.action for p in planned(s, m) if p.rule == "waterworks_magma"]
    assert a and a[0]["forge"]["shops"], a
    s["waterworks"]["refused"]["magma:MagmaForge"].update(hall=True, tick=abs_tick(s))
    assert not [p for p in planned(s, m) if p.rule == "waterworks_magma"], "its own no is waited out"
    assert W.lost(s, m, m.ext["ruler"]["leases"][0], abs_tick(s))


@test("menu: two at a time, the least tried first, and those the book holds always; the page and the save under 4,000 bytes")
def _():
    s, m = fort(), Memory()
    great = lambda b: [r["kind"] for r in C.menu(s, m, b, CFG) if r["id"].startswith("great:") and r["kind"] not in W.PROVEN]  # noqa: E731
    assert len(great({})) == 2
    b = {"counts": {k: [1, 0] for k in great({})}, "charter": {"plan": ["ambush"]}}
    assert not set(great(b)) & set(great({})) and great(b)[0] == "ambush"
    held = {"agenda": [{"row": "great:bait"}, {"row": "great:depot"}, {"row": "great:plan"}]}
    assert set(great(held)) == {"bait", "depot", "plan"}
    leased(s, "mist", m)
    book = m.ext["ruler"]
    book["agenda"] = [{"row": f"great:{k}", "name": "N" * 40, "why": "w" * 120, "params": {}} for k in ("bait", "depot", "plan")]
    for i in range(9):
        book["ledger"].append({"id": i + 20, "row": "great:mist", "name": "Å" * 40, "opened": 1, "closed": 2, "from": 0, "to": 1,
                               "got": None, "result": "missed", "why": "ü" * 60, "did": 3})
    book = L.book(m.ext)
    state = C.slice_(s, m, book, CFG, abs_tick(s))
    page = T.council_message({"ambition": ["x" * 80] * 3}, book, state, C.menu(s, m, book, CFG),
                             C.decrees(s, m, CFG, ("name_hall", "name_squad")), CFG, abs_tick(s))
    assert len(page.encode("utf-8")) <= 4000 and len(json.dumps(m.ext["ruler"], ensure_ascii=False).encode()) < 4400
    assert '"id":1,"row":"great:mist"' in page and "great:bait" in page, page


@test("scripted: the free chooser picks each of the seven when it is what the menu has")
def _():
    s, m = fort(), Memory()
    state = C.slice_(s, m, {}, CFG)
    for r in C.menu(s, m, {}, {**CFG, "ruler_works_rows": 9}):
        if r["kind"] in W.KINDS:
            got = A.scripted(L.book({}), [r], [], abs_tick(s), CFG, {}, state)["agenda"]
            assert [x["row"] for x in got] == [r["id"]] and got[0]["name"] in A.WORDS[r["kind"]][0], (r["kind"], got)


# --- the switch ---------------------------------------------------------------------------------

@test("no lease: the very same config, nothing written; a lease: its one switch, for that plan only")
def _():
    s, m = fort(), Memory()
    assert W.apply(s, m, CFG) is CFG and "ruler_slot" not in m.ext
    want = {"mist": ("mist_on", True), "magma": ("magma_forge_on", True), "plan": ("grandplan_on", True), "ambush": ("ambush_on", True),
            "bait": ("bait_on", True), "depot": ("depot_where", "inside")}
    for kind, (key, v) in want.items():
        cfg = W.apply(s, leased(s, kind), CFG)
        assert {k for k in cfg if cfg[k] != CFG.get(k)} - {"ruler_water"} == {key} and cfg[key] == v and CFG[key] != v, kind


RULE = {"mist": "waterworks_mist", "magma": "waterworks_magma", "plan": "grand_plan", "ambush": "ambush_build", "bait": "bait_room",
        "depot": "inner_depot", "nature": "landmark_sites", "landmark": "landmark_sites"}


@test("each lease makes its own rule ask for the work; without it not one of them is asked for")
def _():
    s = fort()
    none = {p.rule for p in planned(s, Memory()) 
            if p.rule != "waterworks_magma" or p.action.get("forge")} - {"landmark_sites"}      # (the fort's own pit and landmark)
    for kind, rule in RULE.items():
        assert rule not in none, rule
        got = [p for p in planned(s, leased(s, kind)) if p.rule == rule]
        assert got, (kind, rule)


@test("its steps go in the ruler's slot, beside the fort's own; held in danger; a shut gate and a rescue are the fort's")
def _():
    s = fort()
    m = leased(s, "mist")
    W.apply(s, m, CFG)
    work = Proposal("waterworks_mist", {"type": "water_work", "kind": "mist"}, "x", 7)
    shut = Proposal("waterworks_mist", {"type": "water_work", "kind": "mist", "shut": True}, "x", 2)
    held = []
    own, steps = RP.split([work, shut], s, m, CFG, held)
    assert own == [shut] and steps == [work] and work.own_slot and not held
    limit = {**CFG, "max_actions_per_cycle": 1}
    fill = [Proposal(f"r{i}", {"type": "work_order", "recipe": f"x{i}"}, "x", 1) for i in range(12)]
    alone = [p.rule for p in planner.select(copy.deepcopy(fill), s, Memory(), limit)[0]]
    got = [p.rule for p in planner.select(copy.deepcopy(fill) + [work], s, m, limit)[0]]
    assert got == [*alone, "waterworks_mist"], (alone, got)
    own, steps = RP.split([work, shut], fort(civ_alert=True), m, CFG, held)
    assert own == [shut] and not steps and "rests" in held[0]
    m2 = leased(s, "ambush")
    W.apply(s, m2, CFG)
    out = Proposal("ambush_build", {"type": "beast_ambush", "step": "build"}, "someone is shut in", 0)
    assert RP.split([out], s, m2, CFG, [])[0] == [out]


@test("done: the promise met by the lease's own steps; the waterfall stays switched on, tended, with the ruler off too")
def _():
    s = fort()
    m = leased(s, "mist")
    W.apply(s, m, CFG)
    W.record({"type": "water_work", "kind": "mist"}, {"ok": True}, m)
    W.record({"type": "water_work", "kind": "mist", "shut": True}, {"ok": True}, m)
    assert m.ext["ruler"]["leases"][0]["did"] == 1
    s["waterworks"] = mist("done", gate="open", gate2="open")
    for d in (0, 2):
        b, now = m.ext["ruler"], abs_tick(s) + d * DAY
        events = L.step(b, F.values(s, b, m), F.flags(s, m, CFG, b, now), now, CFG)
    assert [e["row"]["result"] for e in events if e["event"] == "closed"] == ["met"] and "great:mist" in b["done"]
    for cfg in (CFG, {**CFG, "ruler_mode": "off"}):
        assert W.apply(s, m, cfg)["mist_on"] is True and W.entries(m)["mist"]["state"] == "kept"
        assert not [p for p in planned(s, m, cfg) if p.action.get("shut") or p.action.get("retire")]
    del m.ext["ruler_slot"]
    assert [p for p in planned(s, m) if p.action.get("shut")], "(the test's own check: no entry, both gates shut)"


@test("over with nothing begun: forgotten at once; over half done: the switch stays until it is whole")
def _():
    s = fort()
    for kind in W.KINDS:
        m = leased(s, kind)
        W.apply(s, m, CFG)
        end(m, s)
        assert W.apply(s, m, CFG) is CFG and not W.entries(m), kind
    half = {"mist": {"waterworks": mist("digging", dig_left=30)}, "ambush": {"ambush": {"state": "building", "stage": "support"}},
            "bait": {"bait": {"state": "building", "stage": "traps"}}, "depot": {"inner_depot": {"step": "bridge", "inside": True}},
            "magma": {"waterworks": {"works": {"magma:MagmaForge": {"kind": "magma", "style": "hall", "stage": "building"}}, "refused": {}}}}
    for kind, over in half.items():
        for cfg in (CFG, {**CFG, "ruler_mode": "off"}):
            m = leased(s, kind)
            W.apply(s, m, CFG)
            if cfg is CFG:
                end(m, s, "danger")
            t = fort(**over)
            assert W.apply(t, m, cfg) is not cfg and W.entries(m)[kind]["state"] == "closing", kind
            unread = fort(**{k: {"error": "lua"} for k in over})
            assert W.apply(unread, m, cfg) is not cfg, "not read is not gone"
            assert not W.closers(t, m, cfg), kind
    m = leased(s, "plan")
    W.apply(s, m, CFG)
    end(m, s)
    assert W.apply(fort(grand_plan={"step": "void", "levels": [{"used": 1}]}), m, CFG)["grandplan_on"] and W.entries(m)["plan"]["state"] == "kept"


@test("called off: a dig still behind its rock is retired after its time, at the owner's word, and when the fort itself needs water")
def _():
    def go(stage, days, kind="mist", over=None, ended=True):
        s = fort()
        m = leased(s, kind)
        W.apply(s, m, CFG)
        if ended:
            end(m, s)
        row = mist(stage) if kind == "mist" else {"works": {"magma:MagmaForge": {
            "kind": "magma", "style": "hall", "stage": stage, "shop": "MagmaForge"}}, "refused": {}}
        t = fort(waterworks=row)
        if over:
            over(t, m)
        W.apply(t, m, CFG)
        t = later(t, days)
        return [p for p in planned(t, m) if p.action.get("retire")], t, m
    assert not go("digging", 100)[0]
    got, t, m = go("digging", 169)
    assert got[0].action["kind"] == "mist" and got[0].rule == "waterworks_shut" and not W.mine(got[0], m)
    from hold_classes import step_class
    assert step_class(got[0]) == "survival"
    assert go("digging", 169, "magma")[0][0].action["shop"] == "MagmaForge"
    for stage in ("building", "filling"):
        assert not go(stage, 400)[0], f"{stage}: its gates are being placed or stand: finished, never left"
    assert go("digging", 1, over=lambda t, m: t["settings"].update(water_works=False))[0]
    def thirsty(t, m):
        m.farm_failure = "no soil"
        t["farms"] = {"tiles": 4}
    assert go("digging", 1, over=thirsty, ended=False)[0], "one water work at a time: the fort's own first"
    def fed(t, m):                      # (0.112) the search for soil failed once, but its plots are enough: nothing is waited for
        m.farm_failure = "no soil"
        t["farms"] = {"tiles": 900}
    assert not go("digging", 1, over=fed, ended=False)[0]
    t["waterworks"] = {"works": {"mist": {"kind": "mist", "stage": "retired"}}, "refused": {}}
    assert W.apply(t, m, CFG) is CFG and not W.entries(m)


@test("called off: the ambush is disarmed, but never while someone is shut in its rooms")
def _():
    s = fort()
    for trapped in (True, None):
        m = leased(s, "ambush")
        W.apply(s, m, CFG)
        end(m, s)
        t = fort(ambush={"state": "building", "stage": "open_lids", "trapped": trapped})
        W.apply(t, m, CFG)
        got = W.closers(later(t, 200), m, CFG)
        assert bool(got) is not bool(trapped) and bool(W.entries(m)) is bool(trapped)
        assert not got or got[0].action["type"] == "ambush_disarm"


@test("the stop signs: a place the game refuses ends the lease at once, and so does the owner's switch")
def _():
    s = fort()
    m = leased(s, "mist")
    b, now = m.ext["ruler"], abs_tick(s) + DAY
    assert not F.flags(s, m, CFG, b, now)
    s["waterworks"] = {"works": {}, "refused": {"mist": {"why": "no rock", "tick": now, "later": True}}}
    assert not F.flags(s, m, CFG, b, now), "out of time: it looks again"
    s["waterworks"]["refused"]["mist"].pop("later")
    assert F.flags(s, m, CFG, b, now) == {"site_lost": True}
    assert F.flags(fort(settings={**s["settings"], "water_works": False}), m, CFG, b, now)["owner_off"]
    for kind, over in (("ambush", {"ambush": {"state": "refused", "retry_ticks": 9}}), ("plan", {"grand_plan": {"step": "none", "why": "x"}}),
                       ("depot", {"inner_depot": {"step": "none"}}), ("bait", {"bait": {"state": "refused", "retry_ticks": 9}})):
        assert F.flags(fort(**over), leased(s := fort(), kind), CFG, {"leases": [{"id": 1, "kind": kind, "opened": abs_tick(s)}]}, now)["site_lost"], kind


@test("a waterfall's dig counts as steps forward: the free chooser does not let a moving work go")
def _():
    s = fort()
    m = leased(s, "mist")
    b, now = m.ext["ruler"], abs_tick(s)
    for d, left in ((0, 90), (40, 60), (80, 30)):
        s["waterworks"] = mist("digging", dig_left=left)
        F.flags(s, m, CFG, b, now + d * DAY)
    w = F.lease_work(s, m, b["leases"][0], now + 90 * DAY)
    assert w["still_days"] == 10 and "30 tiles left" in w["work"], w


@test("nature: the hall is the ruler's, towards the cliff, by the library, past the landmarks' pace and slots; dropped with its lease")
def _():
    s = fort()
    m = leased(s, "nature")
    m.culture = None
    p = next(p for p in planned(s, m) if p.rule == "landmark_sites")
    e = PD.active_landmark(m)
    assert e["ruler"] and e["by"] == "library" and " by " in e["name"] and p.action["toward"] == {"x": 90, "y": 140}
    PD.note_design(p, {"ok": True, "sites": [{"id": "S1", "ground": "rock", "near": [], "facing": True}]}, s, m, abs_tick(s))
    s["projects"].update(open=[{"id": 1, "kind": "jail"}, {"id": 2, "kind": "temple"}], max_open=2)
    got = [p for p in planned(s, m) if p.rule == "landmark"]
    assert got and got[0].action["ruler"] is True and W.mine(got[0], m), PD.landmark_times(s, m, {}, CFG)
    end(m, s)
    planned(s, m)
    assert PD.active_landmark(m) is None and not PD.landmarks_of(m)["list"]
    # begun, it goes on to its end without the lease
    m = leased(s, "nature")
    s["projects"]["open"] = []
    planned(s, m)
    PD.active_landmark(m).update(status="building", landmark_id=4)
    end(m, s)
    planned(s, m)
    assert PD.active_landmark(m) and W.entries(m)["nature"]["state"] == "closing"


@test("lua: the ruler's landmark goes in his own place with both of the fort's taken, once; its levels are marked and take no place")
def _():
    need_lua()
    import test_d0_sites as S6
    import blueprint
    B, lt = S6.B, S6.lt
    bp = blueprint.load_library()["descent"]
    w, h, levels, ground = blueprint.env_of(bp)
    S6._reset()
    old = B.ruler_danger
    B.ruler_danger = S6.LUA.eval("function() return nil end")
    try:
        data = B.load_projects()
        for i in (1, 2):
            data.list[i] = lt({"id": i, "kind": "jail", "phase": "dig", "params": {}})
        data.next_id = 3
        B.save_projects(data)
        assert B.landmark_sites(lt({"w": w, "h": h, "levels": levels, "ground": ground}), "descent", 4).ok
        meta = {"name": "The Ruler's Descent", "purpose": "descent", "by": "library", "cap": 2500}
        r = B.build_landmark(lt(bp), "S1", lt(meta), lt(S6.NOW), False)
        assert not r.ok and "slot" in r.error, r.error
        r = B.build_landmark(lt(bp), "S1", lt({**meta, "ruler": True}), lt(S6.NOW), False)
        assert r.ok, r.error
        open_ = B.open_projects(B.load_projects())
        mine = [p for p in open_.values() if p.ruler]
        assert len(mine) == levels and B.slot_cap(open_) - len(list(open_.values())) == 0
        assert "taken" in B.ruler_refusal(open_).error
        B.ruler_danger = S6.LUA.eval("function() return 'a danger is about' end")
        assert "danger" in B.ruler_refusal(lt([])).error
    finally:
        B.ruler_danger = old


@test("the real planner, four cycles with each work's lease: no survival or defence step of the fort's is lost")
def _():
    for kind in W.KINDS:
        went, at = set(), {}

        def seen(_props, allowed, _held, cycle, lease):
            if lease:
                went.update(p.rule for p in allowed if getattr(p, "own_slot", False))
                for p in allowed:
                    at.setdefault(p.rule, cycle)
        lease = G.lease_for(raw(), kind)
        assert lease, kind
        ok, lost = G.check(G.real_plan(seen=seen), [("a", raw())], lease)
        # (a landmark step gone to the ruler's slot leaves the fort's free: the next in line goes a cycle sooner)
        late = [x for x in lost if at.get(x["rule"], 9) >= x["cycle"]]
        assert ok or kind in ("nature", "landmark") and not late, (kind, lost)
        assert RULE[kind] in went, (kind, went)


if __name__ == "__main__":
    finish()
