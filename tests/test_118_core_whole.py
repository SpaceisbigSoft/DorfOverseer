"""(0.118) The core loop read whole (Codex and Gemini, 26 Dec): what was true and could hurt a fort.

    python tests/test_118_core_whole.py
"""

from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402

_keep, _end = list(harness.RESULTS), harness.finish
harness.finish = lambda: None
import test_1074_review_pace as RP  # noqa: E402  (its one-cycle game, and a logs folder of its own)
harness.finish = _end
harness.RESULTS[:] = _keep

import actuator_claims as AC  # noqa: E402
import effect_ledger as EL  # noqa: E402
import ledger  # noqa: E402
import memstore  # noqa: E402
import overseer  # noqa: E402
import overseer_cycle as OC  # noqa: E402
import planner_cycle as PC  # noqa: E402
import planner_select as PS  # noqa: E402
from order_check import order_feasible  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, Memory, Proposal, TICKS_PER_DAY as DAY, abs_tick, queued, stuck_days  # noqa: E402
from tokens import TokenBank  # noqa: E402


def on(s, days):
    s = copy.deepcopy(s)
    s["date"]["tick"] += int(days * DAY)
    return s


def quiet():
    s = RP.base()
    s["date"]["tick"] = 1200 * 20
    s["orders"], s["civ_alert"] = [], False
    return s


def patched(obj, **kw):
    class P:
        def __enter__(self):
            self.was = {k: getattr(obj, k) for k in kw}
            for k, v in kw.items():
                setattr(obj, k, v)

        def __exit__(self, *a):
            for k, v in self.was.items():
                setattr(obj, k, v)
    return P()


# --- the orders ---------------------------------------------------------------------------

@test("queued: a job on the bench is one of amount_left's, not one more; an order at 0 with its job out still counts")
def _():
    o = {"recipe": "wooden_bed", "by_ai": True, "amount_left": 1, "amount_total": 1, "jobs": {"n": 1}}
    assert queued({"orders": [o]}, {"wooden_bed"}) == 1
    assert queued({"orders": [dict(o, amount_left=3, amount_total=5, jobs={"n": 2})]}, {"wooden_bed"}) == 3
    assert queued({"orders": [dict(o, amount_left=0)]}, {"wooden_bed"}) == 1


@test("an order's days under the alarm are taken off once: not again after its days began anew")
def _():
    m, s0 = Memory(), quiet()
    first = {"id": 1, "recipe": "mechanisms", "by_ai": True, "active": True, "validated": True, "amount_left": 3,
             "amount_total": 3, "repeats": False, "jobs": {"n": 1}}
    s0["orders"] = [first, dict(first, id=2, jobs={})]          # the second waits behind its twin
    s0["civ_alert"] = True
    for d in range(0, 21, 2):
        PC.note_cycle(on(s0, d), m)
    s0["civ_alert"], s0["orders"] = False, [dict(first, id=2, jobs={})]
    PC.note_cycle(on(s0, 21), m)
    s = on(s0, 41)
    PC.note_cycle(s, m)
    assert stuck_days(m.order_watch["2"], abs_tick(s)) >= 19, m.order_watch["2"]
    # and one that stood still through the alarm: those days still don't count
    m = Memory()
    s0["civ_alert"] = True
    for d in range(0, 21, 2):
        PC.note_cycle(on(s0, d), m)
    assert stuck_days(m.order_watch["2"], abs_tick(on(s0, 20))) == 0


# --- the notes before the plan ------------------------------------------------------------

@test("a switch-off without an answer, still on in the next report, off in the one after: the AI's, not the player's")
def _():
    m, s = Memory(tools_seen_on=["autochop"]), quiet()
    m.tool_off_asked = {"autochop": abs_tick(s)}
    for d, state in ((0.25, True), (0.5, False)):
        r = on(s, d)
        r["tools"] = {"autochop": state}
        PC.note_cycle(r, m)
    assert "autochop" not in m.tools_player_disabled and not m.tool_off_asked
    m = Memory(tools_seen_on=["autochop"], tool_off_asked={"autochop": abs_tick(s)})       # a day later: his
    for d, state in ((1.5, True), (2, False)):
        r = on(s, d)
        r["tools"] = {"autochop": state}
        PC.note_cycle(r, m)
    assert "autochop" in m.tools_player_disabled


@test("the AI gate's lever pulled only on the fifth day: the gate is still the AI's to open again")
def _():
    m, s = Memory(), quiet()
    gate = {"id": 9, "name": "AI gate", "linked": True, "state": 0, "shut": False, "pending": False}

    def look(day, **kw):
        r = on(s, day)
        r["military"] = dict(r["military"], gates=[dict(gate, **kw)])
        PC.note_gate_lever(r, m)
    look(0)
    m.gate_pull_asked = abs_tick(s)
    for d in range(1, 6):
        look(d, pending=True)
    look(5.5, state=1, shut=True)
    assert m.gate_closed_by_ai is True
    m = Memory(gate_pull_asked=abs_tick(s))          # nothing pending all that time: the player's
    look(5.5, state=1, shut=True)
    assert m.gate_closed_by_ai is False


# --- the limits ---------------------------------------------------------------------------

@test("the thirsty's half day without an alarm: kept, but not one from a later save")
def _():
    s = quiet()
    p = lambda: [Proposal("civ_alert", {"type": "civ_alert", "on": True}, "enemies", 0)]   # noqa: E731
    for ahead, goes in ((DAY // 4, False), (30 * DAY, True)):
        m = Memory(thirst_alarm_off_until=abs_tick(s) + ahead)
        assert bool(PS.select(p(), copy.deepcopy(s), m, CFG)[0]) is goes, ahead


@test("the buildings unread: drink is ordered all the same; read and no still: not")
def _():
    s = quiet()
    s["buildings"] = {"workshops": {}, "furnaces": {}}
    for err, ok in (({}, False), ({"buildings": "failed"}, True)):
        s["_errors"] = err
        assert (order_feasible("wooden_bucket", s, {}, CFG).get("missing") != "workshop") is ok, err
        with patched(PS, order_gate=lambda *a, **k: None):
            got, held = PS.select([Proposal("drink", {"type": "work_order", "recipe": "wooden_bucket", "amount": 1}, "x", 1, True)],
                                  copy.deepcopy(s), Memory(), CFG)
        assert bool(got) is ok, (err, held)


@test("what goes in a stuck order's place doesn't take the mood's material either")
def _():
    s, m = quiet(), Memory()
    m.stuck_cancelled = {"stone_door": {"tick": abs_tick(s) - DAY, "n": 1}}
    alt = {"type": "work_order", "recipe": "wooden_door", "amount": 1}
    for moods, goes in (({}, True), ({"wooden_door": "wood"}, False)):
        with patched(PS, order_gate=lambda *a, **k: None, hold_lifted=lambda *a: False, stuck_fallback=lambda *a: dict(alt),
                     mood_blocked=lambda st: (moods, {}), _has_shop=lambda *a: True):
            got, held = PS.select([Proposal("furniture", {"type": "work_order", "recipe": "stone_door", "amount": 1}, "x", 3, True)],
                                  copy.deepcopy(s), copy.deepcopy(m), CFG)
        assert bool(got) is goes, (held, [p.action for p in got])


@test("a second kill order whose stand-in is another rule's: its target joins the first squad's order")
def _():
    s = quiet()
    for owned in (False, True):
        ps = [Proposal("berserk", {"type": "squad_orders", "squad_id": 1, "kill": [7]}, "a", 0),
              Proposal("thieves", {"type": "squad_orders", "squad_id": 1, "kill": [8]}, "b", 0)]
        real = AC.actuator_claim
        with patched(PS, free_squad_for=lambda p, cl, *a: {"id": 2, "name": "B"} if p.action["squad_id"] in cl else None), \
                patched(AC, actuator_claim=lambda p, *a: "held: another's" if owned and p.action["squad_id"] == 2 else real(p, *a)):
            got, held = PS.select(ps, copy.deepcopy(s), Memory(), CFG)
        kills = sorted((p.action["squad_id"], p.action["kill"]) for p in got)
        assert kills == ([(1, [7, 8])] if owned else [(1, [7]), (2, [8])]), (owned, kills, held)


@test("the limits failing, on one step or whole: danger's answers go, one order a squad, the first in rank")
def _():
    def ps():
        return [Proposal("squad_recall", {"type": "squad_orders", "squad_id": 1, "clear": True}, "b", 1),
                Proposal("squad_attack", {"type": "squad_orders", "squad_id": 1, "kill": [7]}, "a", 0),
                Proposal("crafts", {"type": "work_order", "recipe": "crafts"}, "c", 5)]
    assert [p.rule for p in AC.urgent_alone(ps())] == ["squad_attack"]

    def broken(*a, **k):
        raise KeyError("odd")
    with patched(PS, free_squad_for=broken):
        got, held = PS.select(ps(), quiet(), Memory(), CFG)
    assert [p.rule for p in got] == ["squad_attack"], ([p.rule for p in got], held)


# --- the cycle ----------------------------------------------------------------------------

@test("under the keeper a pin check that fails: nothing is done on that fort; without a pin as before")
def _():
    import pin

    def broken(*a, **k):
        raise OSError("no")
    os.environ.pop("DFAI_PIN", None)
    with patched(pin, refusal=broken):
        assert RP.cycle(RP.Game(RP.base(mode="autopilot")))[0]
        os.environ["DFAI_PIN"] = "1"
        try:
            g = RP.Game(RP.base(mode="autopilot"))
            g.base["date"]["tick"] += DAY
            assert not RP.cycle(g)[0] and overseer.pin_hold() is True
        finally:
            os.environ.pop("DFAI_PIN")


@test("settings that come empty or not at all: the mode last read stands")
def _():
    for gone in ([], None):
        OC.MODE_READ.clear()
        g = RP.Game(RP.base(mode="advisor"))
        assert not RP.cycle(g)[0]
        g.base["settings"] = gone
        g.base["date"]["tick"] += DAY
        assert not RP.cycle(g)[0], gone
    OC.MODE_READ.clear()


@test("a dry run beside a running autopilot leaves it the game's events")
def _():
    asked = []

    class G(RP.Game):
        def events(self):
            asked.append(1)
            return []
    real = overseer.say
    overseer.say = lambda *a: None
    try:
        lock = overseer.folder_lock(overseer.LOG_DIR)
        overseer.one_cycle(G(RP.base()), False, None, controls={"halted": False, "decisions": {}})
        assert not asked
        lock.close()
        overseer.one_cycle(G(on(RP.base(), 1)), False, None, controls={"halted": False, "decisions": {}})
        assert asked
    finally:
        overseer.say = real


@test("the strategist is asked after danger's ready answers, a cycle later at most")
def _():
    asked = []

    def review(*a, **k):
        asked.append(1)
        raise ValueError("enough")
    alarm = Proposal("threat_alert", {"type": "civ_alert", "on": True}, "enemies", 0)
    g = RP.Game(RP.base(mode="autopilot"))
    OC.REVIEW_WAITED.clear()
    with patched(OC, maybe_review=review), patched(OC.ruler_loop, planned=lambda *a: ([copy.deepcopy(alarm)], [])):
        RP.cycle(g, backend=object())
        assert not asked
        g.base["date"]["tick"] += DAY
        RP.cycle(g, backend=object())
        assert asked == [1]


# --- what is kept -------------------------------------------------------------------------

@test("the save's ledger unread: not written over, and read back when it can be, but for what the AI did since")
def _():
    sent = []

    class B:
        def act(self, a):
            sent.append(a)
            return {"ok": True}
    overseer.MEMORY_CACHE.clear()
    s = quiet()
    s["ledger"] = {"error": "failed"}
    m, _b = overseer.load("L#1", None, state=s)
    overseer.normalize(s) if hasattr(overseer, "normalize") else OC.normalize(s)
    m.kitchen_ban = True                                # the AI's own, this cycle
    overseer.write_ledger(B(), s, m)
    assert not sent
    s2 = on(quiet(), 1)
    s2["ledger"] = dict(ledger.snapshot(Memory()), ai_alert_raised=True, kitchen_ban=False)
    m2, _b = overseer.load("L#1", None, state=s2)
    assert m2 is m and m.ai_alert_raised is True and m.kitchen_ban is True
    overseer.write_ledger(B(), s2, m)
    assert sent and sent[0]["values"]["ai_alert_raised"] is True
    overseer.MEMORY_CACHE.clear()


@test("a kind of memory the save didn't take is still to go, not done for a week")
def _():
    class B:
        version = {"bridge_version": "0.118.0"}
        ok = False

        def save_memory(self, d):
            return self.ok
    b, m = B(), Memory()
    m._texts = {"save": {}}
    n = len(memstore.save("S#1", m, TokenBank(), None) and memstore.texts_of(m, TokenBank(), "S#1"))
    assert memstore.save("S#1", m, TokenBank(), b).get("save_left") == n
    b.ok = True
    assert not memstore.save("S#1", m, TokenBank(), b).get("save_left")


@test("an older save after a restart: what the effect ledger saw on days that never were is forgotten")
def _():
    key = "E#1"
    s = quiet()
    day = EL._day_of(s)
    f = EL._fort(key, CFG, day)
    e = next(e for q in f["packs"] for e in q["effects"] if e["hold_days"] > 0)
    q = next(q for q in f["packs"] if e in q["effects"])
    row = {"file": q["file"], "package": q["package"], "action": e["action"], "what": e["what"], "target": "t", "a": {"type": e["action"]},
           "r": {}, "rule": "x", "at": day, "tick": abs_tick(s), "asked": 1, "next": day + 90, "told": True, "took": 1, "back": 1, "no": 2, "e": e}
    for back, took in ((False, 1), (True, None)):
        f = EL._FORTS[key]
        f["snaps"], f["open"], f["day"] = {day: EL._pack(s)}, [dict(row)], day + 5
        EL.save(key)
        EL._FORTS.clear()
        with patched(EL, _look=lambda *a: None):
            EL.cycle(on(s, 1 if back else 6), key, CFG, None)
        x = EL._FORTS[key]["open"]
        assert x and x[0]["took"] == took, (back, x and {k: x[0][k] for k in ("took", "back", "told")})


if __name__ == "__main__":
    finish()
