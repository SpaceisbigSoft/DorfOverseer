"""(0.107.4) An outside review of the pace and work changes: what was real of it.

    python tests/test_1074_review_pace.py
"""

from __future__ import annotations

import copy
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402
import test_1073_clash_work as CW  # noqa: E402  (B's real state)
import memstore  # noqa: E402
import overseer  # noqa: E402
import planner_firstyear as FY  # noqa: E402
import planner_minds as PM  # noqa: E402
import planner_trade_terms as TT  # noqa: E402
from order_check import order_feasible  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, Memory, Proposal, TICKS_PER_DAY, abs_tick, note_refusal  # noqa: E402
from planner_select import select  # noqa: E402
from planner_switch import Switch, note_switch, note_switches  # noqa: E402
from real_hold import switch_hold_s  # noqa: E402
from urgent_pace import Pace  # noqa: E402

TMP = Path(tempfile.mkdtemp(prefix="review"))
overseer.LOG_DIR = memstore.LOG_DIR = TMP
overseer.STOP_FILE = TMP / "STOP"
overseer.memstore.FORTS_DIR = TMP / "forts"
overseer.memstore.LEGACY_FILE = TMP / "memory.json"
overseer.JOURNAL, overseer.learning.PLAYER_FILE = TMP / "decisions.jsonl", TMP / "player.json"
order = CW.order


# --- the cycle ------------------------------------------------------------------------------

class Game:
    version = {"recipes": [], "tools": []}

    def __init__(self, base):
        self.base, self.acted = base, []

    def state(self, include_units=True, tier=None, sections=None):
        return copy.deepcopy(self.base)

    def events(self):
        return []

    def act(self, a):
        if a["type"] != "report_status":
            self.acted.append(a["type"])
        return {"ok": True, "order_id": 5}


def base(**settings):
    b = json.loads((ROOT / "tests" / "fixtures" / "test_fort.json").read_text(encoding="utf-8"))
    b["dwarves"]["needs_medical_care"] = 1
    b["settings"] = dict(b.get("settings") or {}, **settings)
    return b


def cycle(game, backend=None, **ctl):
    said, real = [], overseer.say
    overseer.say = said.append
    game.acted.clear()
    try:
        overseer.one_cycle(game, True, backend, controls=dict({"halted": False, "decisions": {}}, **ctl))
    finally:
        overseer.say = real
    return list(game.acted), said


@test("settings that fail to read: an advisor's fort is still only advised; an autopilot's goes on; never read: nothing done, unless nobody is there")
def _():
    import overseer_cycle as OC
    for mode, acts in (("advisor", False), ("autopilot", True)):
        g = Game(base(mode=mode))
        assert bool(cycle(g)[0]) is acts, mode
        g.base["settings"] = {"error": "read failed"}
        g.base["date"]["tick"] += TICKS_PER_DAY
        assert bool(cycle(g)[0]) is acts, (mode, "unread")
    OC.MODE_READ.clear()
    g = Game(dict(base(), settings={"error": "read failed"}))
    acted, said = cycle(g)
    assert not acted and any("couldn't be read: not acting" in str(x) for x in said), said
    assert cycle(g, unattended=True)[0]


@test("between the days the strategist is not asked: danger's answers don't wait for it")
def _():
    import overseer_cycle as OC
    asked, real = [], (OC.maybe_review, OC.maybe_tell)

    def no(*a, **k):
        asked.append(1)
        raise RuntimeError("asked")
    OC.maybe_review = OC.maybe_tell = no
    try:
        g = Game(base(mode="autopilot"))
        cycle(g, backend=object())
        assert asked
        asked.clear()
        cycle(g, backend=object(), urgent_pace=["hurt"])
        assert not asked
    finally:
        OC.maybe_review, OC.maybe_tell = real


# --- holds ----------------------------------------------------------------------------------

def st(fps, day, wall):
    return {"perf": {"fps": fps}, "date": {"year": 250, "tick": 100_000 + int(day * TICKS_PER_DAY)}, "wall_time": wall}


def flip(m, on, s, key="gate"):
    sw = Switch(m, key, cfg=CFG)
    sw.state = on
    sw.expect("r", {"type": "x"})
    note_switch(Proposal("r", {"type": "x"}, "", 1), {"ok": True}, s, m)


@test("a hold of ten game days is ten when the game's speed changed meanwhile, never fewer than both its measures")
def _():
    m = Memory()
    flip(m, True, st(20, 0, 1000))
    for _i in range(5):
        note_switches({}, m)
    s = st(100, 2.2, 1130)                         # 130 s at 20 ticks a second; now at 100
    sw = Switch(m, "gate", cfg=CFG, hold_s=switch_hold_s(600, s, CFG))
    assert sw.decide(False, s, observed=True) is True and sw.held and sw.wait_s > 80, sw.wait_s
    s = st(20, 10.1, 1400)                         # slow again, but the ten days have passed
    sw = Switch(m, "gate", cfg=CFG, hold_s=switch_hold_s(600, s, CFG))
    assert sw.decide(False, s, observed=True) is False
    s = st(5, 3, 1601)                             # or the 600 s
    assert Switch(m, "gate", cfg=CFG, hold_s=switch_hold_s(600, s, CFG)).decide(False, s, observed=True) is False


@test("a pull asked again while the lever waits keeps the first one's time; the same state long after is a new flip")
def _():
    m = Memory()
    for wall in (0, 60, 119):
        note_switches({}, m)
        flip(m, True, {"wall_time": wall})
    sw = Switch(m, "gate", cfg=CFG)
    assert sw.decide(False, {"wall_time": 121}, observed=True) is False and not sw.held
    flip(m, True, {"wall_time": 900})
    assert sw.decide(False, {"wall_time": 950}, observed=True) is True and sw.held


@test("the watch: an unread poll forgets nothing; another fort's counts are not compared")
def _():
    p = Pace()
    for w in ({"foes": 0}, None, {"foes": None}, {"foes": 1}):
        p.watch({"watch": w})
    assert p.rose == ["foes"], p.rose
    p = Pace()
    p.watch({"watch": {"foes": 0}})
    p.leave()
    p.watch({"watch": {"foes": 3}})
    assert not p.rose


@test("a reason that wore off begins anew when it grows after a day of less, not when it flickers")
def _():
    p, now = Pace(), 100_000
    for d in range(12):
        p.end(0.0, now + d * TICKS_PER_DAY, {"thirst": 3})
    assert p.every == 0
    at = now + 12 * TICKS_PER_DAY
    p.end(0.0, at, {"thirst": 1})
    p.end(0.0, at + 300, {"thirst": 3})
    assert p.every == 0
    for t in (600, 1200, 1800):
        p.end(0.0, at + t, {"thirst": 1})
    assert p.every == 0
    p.end(0.0, at + 2100, {"thirst": 2})
    assert p.every == 300, p.book


# --- the work -------------------------------------------------------------------------------

def stone(usable, *rows):
    s = CW.rich()
    s["stone_use"]["usable"] = usable
    s["orders"] = [{"id": i + 1, "by_ai": True, "recipe": r, "amount_left": n, "validated": True} for i, (r, n) in enumerate(rows)]
    return s


OLD = dict(CFG, finished_guard_on=False)      # (0.114: else the first three mechanisms of a fort with a gate wait for no claim)


def sent(props, s, m=None, cfg=OLD):
    ok, held = select(props, s, m or Memory(), cfg)
    return [p.action for p in ok], held


@test("a needed mechanism and the last boulders on a craft order: that order is taken off first, then the mechanism goes")
def _():
    need = lambda: order("planned_parts", "mechanisms", 2)  # noqa: E731
    s = stone(3, ("stone_crafts", 3))
    got, held = sent([need()], s)
    assert [(a["type"], a.get("order_id")) for a in got] == [("cancel_work_order", 1)], got
    assert any("no mechanisms order" in h for h in held), held
    got, _h = sent([need()], stone(3))
    assert [a["recipe"] for a in got] == ["mechanisms"], got
    # the smallest order that is enough; none where there is stone for both
    got, _h = sent([need()], stone(12, ("stone_crafts", 9), ("stone_mugs", 3)))
    assert [a["order_id"] for a in got if a["type"] == "cancel_work_order"] == [2], got
    got, _h = sent([need()], stone(12, ("stone_crafts", 9)))
    assert [a["type"] for a in got] == ["work_order"], got


@test("(0.114) a gate's first three mechanisms wait for no claim: the craft order still goes, the mechanisms the same cycle, no more than three")
def _():
    need = lambda n=2: order("planned_parts", "mechanisms", n)  # noqa: E731
    kinds = lambda got: [(a["type"], a.get("order_id"), a.get("amount")) for a in got]  # noqa: E731
    got, _h = sent([need()], stone(3, ("stone_crafts", 3)), cfg=CFG)
    assert kinds(got) == [("cancel_work_order", 1, None), ("work_order", None, 2)], got
    got, _h = sent([need(9)], stone(12, ("stone_blocks", 12)), cfg=CFG)
    assert kinds(got) == [("work_order", None, 3)], got
    s = stone(3, ("stone_crafts", 3))                            # the reserve is there: claims hold it, the craft gives way first
    s["stocks"] = dict(s["stocks"], mechanisms=3, mechanisms_free=3)
    got, held = sent([need()], s, cfg=CFG)
    assert kinds(got) == [("cancel_work_order", 1, None)] and any("no mechanisms order" in h for h in held), (got, held)
    s = stone(3, ("stone_crafts", 3))
    del s["buildings"]["workshops"]["Mechanics"]
    assert sent([need()], s, cfg=CFG)[0] == [], "no bench: nothing is taken off for it"
    m = Memory()
    m.last_fired["planned_parts"] = abs_tick(s)
    assert sent([need()], stone(3, ("stone_crafts", 3)), m, cfg=CFG)[0] == []
    s = stone(3, ("stone_mugs", 3))
    s["mandates"] = [{"kind": "Make", "item": "GOBLET", "remaining": 1}]
    assert kinds(sent([need()], s, cfg=CFG)[0]) == [("work_order", None, 2)], "a noble's mugs are never taken off"


@test("no craft is taken off for an order that can't go anyway, nor one a noble has ordered; crafts beside a need get what is left")
def _():
    need = lambda: order("planned_parts", "mechanisms", 2)  # noqa: E731
    s = stone(3, ("stone_crafts", 3))
    del s["buildings"]["workshops"]["Mechanics"]
    assert sent([need()], s)[0] == []
    assert sent([need()], stone(3, ("stone_crafts", 3), ("stone_blocks", 9)))[0] == []
    m = Memory()
    m.last_fired["planned_parts"] = abs_tick(s)
    assert sent([need()], stone(3, ("stone_crafts", 3)), m)[0] == []
    s = stone(3, ("stone_mugs", 3))
    s["mandates"] = [{"kind": "Make", "item": "GOBLET", "remaining": 1}]
    assert sent([need()], s)[0] == []
    got, _h = sent([order("trinket_orders", "stone_ring", 9, 1), need()], stone(5))
    assert {a["recipe"]: a["amount"] for a in got} == {"stone_ring": 3, "mechanisms": 2}, got
    got, held = sent([order("trinket_orders", "stone_ring", 9, 1), need()], stone(2))
    assert [a["recipe"] for a in got] == ["mechanisms"] and any("no stone_ring this cycle" in h for h in held), held


@test("the autumn caravan's mugs, taken off or made fewer, are still known as its order")
def _():
    m, now = Memory(), 1000
    mugs = {"type": "work_order", "recipe": "stone_mugs", "amount": 4, "of": TT.FIRST_ORDER}
    TT.record_first_goods(mugs, {"ok": True}, m, now)
    assert TT.ext(m)["first_goods"] == [now]
    TT.record_first_goods({"type": "cancel_work_order", "order_id": 1, "sale": "stone_mugs"},
                          {"ok": True, "cancelled": True}, m, now + 5)
    assert TT.ext(m)["first_goods"] == []


@test("a memorial's slab may take the blocks' stone, not a full bench nor a worker the fort hasn't")
def _():
    s = stone(4, ("stone_blocks", 30))
    s["buildings"]["workshops"]["Masons"] = 1
    act = {"type": "work_order", "recipe": "stone_slab", "amount": 2}
    assert order_feasible("stone_slab", s, act, CFG)["ok"]
    assert order_feasible("stone_slab", s, dict(act, amount=5), CFG)["missing"] == "inputs"
    s["order_desk"] = {"workshops": [{"type": "Masons", "built": True, "jobs": 10}]}
    assert order_feasible("stone_slab", s, act, CFG).get("missing") == "workshop"


@test("the bench refused the slab lately: the manager's order stays the way")
def _():
    s = stone(9)
    s["buildings"]["workshops"]["Masons"] = 1
    s["dead"], s["supplies"] = {"memorial_orders": 1}, {"slabs": 0, "ghosts_unslabbed": 1}
    m = Memory()
    m.ext["homes"] = {"slab_since": abs_tick(s) - 9 * TICKS_PER_DAY}

    def rules():
        ps = []
        PM.slabs(s, m, CFG, ps)
        return ps
    first = rules()
    assert [p.action["type"] for p in first] == ["bench_jobs"]
    note_refusal(m, first[0], {"ok": False, "error": "no bench"}, abs_tick(s), s.get("bridge_version"))
    assert [p.action.get("recipe") for p in rules()] == ["stone_slab"]


@test("two rules' tables in one order: the one rule's own stone only for as many as it asked in it")
def _():
    a = lambda n, **k: order("furniture", "stone_table", n, **k)  # noqa: E731
    lime = {"material": "INORGANIC:LIMESTONE"}
    for one, two, want in ((order("hospital", "stone_table", 4), a(2, **lime), (6, None)),
                           (a(2, **lime), order("hospital", "stone_table", 4), (6, None)),
                           (order("planned_parts", "stone_table", 2), a(4, **lime), (4, lime["material"]))):
        ok, _h = select([one, two], CW.rich(), Memory(), CFG)
        assert [(p.action["amount"], p.action.get("material")) for p in ok] == [want], ok


@test("a full workshops level, or one being dug without it, does not keep the mechanic's from a well")
def _():
    def asked(shops=None, dug=None, well=True):
        s, m = CW.fort(), Memory()
        s["buildings"]["workshops"].pop("Mechanics", None)
        s["projects"] = dict(s["projects"], open=([{"id": 1, "kind": "well", "phase": "dig"}] if well else []) + (
            [{"id": 2, "kind": "workshops", "phase": "dig", "summary": {"workshops": dug}}] if dug else []))
        ps = [Proposal("industry", {"type": "start_project", "kind": "workshops", "shops": shops}, "", 3)] if shops else []
        FY.basics_rule(s, m, CFG, ps)
        FY.order_filter(s, m, CFG, ps, [])
        return sum("Mechanics" in p.action["shops"] for p in ps)
    full = ["Loom", "Clothiers", "Tanners", "Leatherworks", "Farmers", "Fishery"]
    assert asked(full) == 1 and asked(full[:3]) == 1
    assert asked(dug=["Fishery"]) == 1 and asked(dug=["Mechanics"]) == 0
    assert asked(dug=["Fishery"], well=False) == 0


@test("the water restricted lately is looked at again once the survey sees more of it")
def _():
    s, m = CW.fort(), Memory()
    p = lambda: Proposal("ice_traffic", {"type": "restrict_water", "levels": [170], "x": 1, "y": 1, "radius": 60}, "", 2)  # noqa: E731
    note_refusal(m, p(), {"ok": True, "marked": 4}, abs_tick(s), s.get("bridge_version"), state=s)
    s["date"]["tick"] += TICKS_PER_DAY
    assert select([p()], s, m, CFG)[0] == []
    s["water"]["waters"][1]["tiles"] += 9
    assert len(select([p()], s, m, CFG)[0]) == 1


if __name__ == "__main__":
    finish()
