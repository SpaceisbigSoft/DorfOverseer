"""(0.109.5) A hall of the ruler's that the fort itself needs is dug as the fort's own would be.

His level of a kind being open, the fort began none of that kind, and his was dug last: on fort B's report of
summer 252 (one tavern for 44 dwarves, 12 upset by arguments) the fort's own urgent tavern went away the day his
was begun. Played through the whole real cycle: the scripted ruler, plan,
select, record; the game is a small stand-in that digs the lowest priority number first.

    python tests/test_1095_ruler_hurry.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from harness import finish, need_lua, test  # noqa: E402
from test_109_ruler_catalog import raw  # noqa: E402
from test_109_ruler_place import builder  # noqa: E402

import planner  # noqa: E402
import ruler_arms  # noqa: E402
import ruler_hurry as H  # noqa: E402
import ruler_lease as lease  # noqa: E402
import ruler_loop as L  # noqa: E402
import ruler_place as place  # noqa: E402
from digest import normalize  # noqa: E402
from planner_core import Memory  # noqa: E402
from ruler_gate import _clock  # noqa: E402

D, Y = 1200, 403200
# what a report of today has and those of 5 Dec lack: no water work, cavern way, stair or walled cell being dug
QUIET = {"werewatch": {"armed": True, "digging": 0}, "descent": {"state": "none"}, "cavern_way": {"state": "none"},
         "waterworks": {"works": []}}
STORE = {"id": 5, "kind": "storage", "phase": "dig", "pri": 4, "dig": {"dug": 0, "total": 400}}


class Play:
    """One fort, a cycle a day. `own`: the fort's levels; `mine`: the ruler's; each with the priority it is dug at."""

    def __init__(self, name="b-y252-summer", kind="tavern", rate=8, own=(STORE,), **cfg):
        self.base, self.kind, self.rate = raw(name), kind, rate
        self.base.update(copy.deepcopy(QUIET))
        self.base["water"] = dict(self.base.get("water") or {}, cistern_status=None)
        self.base["projects"].pop("ruler_danger", None)
        self.base["projects"]["open"] = []
        self.own, self.mine, self.pid = copy.deepcopy(list(own)), None, 9000
        self.memory, self.day, self.sent, self.steps, self.notes, self.lines = Memory(), 0, [], [], [], []
        self.memory.fort_run = "r"
        self.cfg = {"ruler_mode": "scripted", "ruler_max_open": 1, **cfg}
        self.change = lambda s, day: None

    def run(self, days):
        kept, real = dict(planner.PLANNER_CONFIG), ruler_arms.scripted

        def pick(book, menu, offers, now, cfg, needs=None, state=None):
            rows = [r for r in ruler_arms.feasible(book, menu, now, cfg) if r["kind"] == self.kind and not book["ledger"]]
            return ruler_arms._answer(book, [{"row": r["id"], "name": "The Work", "why": "x", "params": {}} for r in rows], [],
                                      now, ruler_arms.dead(book, state, now, cfg))
        ruler_arms.scripted = pick
        planner.PLANNER_CONFIG.update(self.cfg)
        try:
            with _clock() as clock:
                clock[0] += self.day * 40
                for _ in range(days):
                    clock[0] += 40
                    self.cycle()
        finally:
            ruler_arms.scripted = real
            planner.PLANNER_CONFIG.clear()
            planner.PLANNER_CONFIG.update(kept)
        return self

    def cycle(self):
        s, m = copy.deepcopy(self.base), self.memory
        now = s["date"]["year"] * Y + s["date"]["tick"] + self.day * D
        s["date"]["year"], s["date"]["tick"] = divmod(now, Y)
        rows = [{k: v for k, v in p.items() if k != "pri"} for p in copy.deepcopy(self.own + ([self.mine] if self.mine else []))]
        s["projects"].update(open=rows, max_open=2 + bool(self.mine))
        self.change(s, self.day)
        s = normalize(s)
        notes = planner.note_cycle(s, m) or []
        props, more = L.planned(planner.plan, s, m, planner.PLANNER_CONFIG)
        go, _held = planner.select(props, s, m, planner.PLANNER_CONFIG)
        assert not [n for n in [*notes, *more] if "failed (" in n], (self.day, notes, more)
        self.notes.append([n for n in more if n.startswith("the ruler's " + self.kind)])
        done = [(p, self.game(p)) for p in go]
        planner.record(done, s, m)
        self.lines += L.drain()
        self.sent.append([(p.rule, p.action["type"], p.action.get("kind")) for p in go if p.rule not in place.RULES])
        self.dig()
        self.day += 1

    def game(self, p):
        a = p.action
        if a["type"] == "start_project":
            self.pid += 1
            q = {"id": self.pid, "kind": a["kind"], "phase": "dig", "pri": 6 if a.get("ruler") else 2 if a.get("urgent") else 4,
                 "dig": {"dug": 0, "total": 60, "queued": 1, "digging": 1}}
            if a.get("ruler"):
                self.mine = dict(q, ruler=True)
            elif a["kind"] == self.kind:
                self.own.append(dict(q, urgent=a.get("urgent")))
            else:
                return {"ok": False, "rejected": True, "waiting": True, "error": "not in this play"}
            return {"ok": True, "project_id": self.pid, "ruler": a.get("ruler")}
        if a["type"] == "prioritize_dig":
            q = next((x for x in [*self.own, self.mine] if x and x["id"] == a["project_id"]), None)
            if q is None:                    # (a level the test only shows)
                return {"ok": True, "priority": a["priority"], "tiles": 9}
            if q.get("ruler"):
                self.steps.append((self.day, a["priority"], a.get("hurry"), a.get("lower"), p.rule))
                want = 2 if a.get("hurry") else a["priority"] if a.get("lower") else 4
            else:
                want = a["priority"]
            if a.get("lower") or want < q["pri"]:
                q["pri"] = want
            return {"ok": True, "priority": want, "tiles": 9}
        return {"ok": True}

    def dig(self):
        left = self.rate
        for q in sorted([*self.own, *([self.mine] if self.mine else [])], key=lambda x: x["pri"]):
            n = min(left, q["dig"]["total"] - q["dig"]["dug"])
            q["dig"]["dug"] += n
            left -= n

    def book(self):
        return self.memory.ext["ruler_slot"].get("hurry") or {}


def done_on(p, days=60):
    """The day the ruler's level is dug out."""
    for _ in range(days):
        p.run(1)
        if p.mine and p.mine["dig"]["dug"] >= 60:
            return p.day
    return None


@test("fort B's one tavern for 44: the ruler's tavern is begun, and dug before the fort's store, not after it")
def _():
    off, on = Play(ruler_hurry_on=False), Play()
    late, soon = done_on(off), done_on(on)
    assert late is None or late > 45, late
    assert soon is not None and soon <= 14, (soon, on.steps, on.notes[-3:])
    assert [x[1:] for x in on.steps] == [(2, True, None, "ruler_step")], on.steps
    assert not any(k == ("build", "start_project", "tavern") for c in on.sent[1:] for k in c)
    line = [x for x in on.lines if x["what"] == "hurried"]
    assert len(line) == 1 and line[0]["priority"] == 2 and "tavern(s) for 44 dwarves" in line[0]["why"], line
    assert on.memory.ext["ruler"]["leases"][0]["did"] == 1, "his promise, his one step: the hurry is not counted as his"


@test("the need gone for a week: back to last, once; a need that comes and goes changes nothing")
def _():
    def quiet(days):
        def change(s, day):
            if days(day):
                s["needs"]["needs"].pop("BeWithFriends", None)
                s["needs"]["stress_causes"] = {"causes": []}
        return change
    p = Play(rate=0)
    p.change = quiet(lambda day: day % 3 == 1 and day > 6)
    p.run(40)
    assert [x[1] for x in p.steps if x[1] != 2] == [] and p.mine["pri"] == 2, p.steps
    p.change = quiet(lambda day: True)
    p.run(6)
    assert p.mine["pri"] == 2
    p.run(8)
    # (then at 4, as any level of his with nothing dug for weeks)
    assert p.mine["pri"] >= 4 and [x[1:4] for x in p.steps if x[1] != 2][0] == (6, None, True), p.steps
    assert len([x for x in p.steps if x[3]]) == 1, p.steps


@test("it yields to water, a walled cell, danger and the fort's own urgent level, and comes back three days after")
def _():
    def well(s):
        s["projects"]["open"].append({"id": 6, "kind": "well", "phase": "dig", "dig": {"dug": 0, "total": 9}})
    cases = {"water": lambda s: s["waterworks"].update(works=[{"kind": "irrigation", "stage": "dig"}]), "well": well,
             "cell": lambda s: s["werewatch"].update(digging=2),
             "danger": lambda s: s["projects"].update(ruler_danger="a danger is about"),
             "unread": lambda s: s.update(waterworks={"error": "x"}),
             "urgent": lambda s: s["projects"]["open"].append({"id": 6, "kind": "workshops", "urgent": True, "phase": "dig",
                                                               "dig": {"dug": 0, "total": 9}})}
    for name, put in cases.items():
        p = Play(rate=0)
        p.run(9)
        assert p.mine["pri"] == 2, (name, p.steps)
        p.change = lambda s, day: put(s)
        p.run(1)                                # at once, whatever step of his went the day before
        assert p.mine["pri"] == 6, (name, p.steps)
        n = len(p.steps)
        p.change = lambda s, day: put(s) if day % 2 else None       # comes and goes: no swinging
        p.run(12)
        # (4: the raise of any level of his left lying for weeks, as before)
        assert {x[1:4] for x in p.steps[n:]} <= {(4, None, None)} and p.mine["pri"] >= 4, (name, p.steps[n:])
        p.change = lambda s, day: None
        p.run(7)
        assert p.mine["pri"] == 2, (name, p.steps)


@test("a level the fort would only begin as an ordinary one: at 4, no more")
def _():
    real, H.asked = H.asked, lambda *a: (4, "no dining hall")
    try:
        p = Play(rate=0).run(9)
    finally:
        H.asked = real
    assert p.mine["pri"] == 4 and {x[1:4] for x in p.steps} == {(4, None, None)}, p.steps


@test("asking what the fort would do leaves the report, the memory and the fort's own steps as they were")
def _():
    seen, real = [], H.asked

    def spy(s, traits, cfg, can_use, memory, p, proposals=()):
        a = copy.deepcopy((s, vars(memory), [x.action for x in proposals]))
        out = real(s, traits, cfg, can_use, memory, p, proposals)
        assert a == (s, vars(memory), [x.action for x in proposals])
        seen.append(out[0])
        return out
    H.asked = spy
    try:
        on = Play(rate=0).run(20)
    finally:
        H.asked = real
    off = Play(rate=0, ruler_hurry_on=False).run(20)
    assert 2 in seen and on.sent == off.sent, [(i, a, b) for i, (a, b) in enumerate(zip(on.sent, off.sent)) if a != b][:2]
    # an unread water work holds his level back, not the fort's building rules (brain/read_guard.py)
    for p in (on, off):
        p.change = lambda s, day: s.update(waterworks={"error": "x"})
        p.run(8)
    assert on.sent == off.sent and on.mine["pri"] >= 4, on.steps


@test("the ruler off: a level left from his time is not looked at and nothing is written")
def _():
    s = normalize(dict(raw("b-y252-summer"), **copy.deepcopy(QUIET)))
    s["projects"].update(open=[{"id": 7, "kind": "tavern", "ruler": True, "phase": "dig", "dig": {"dug": 0, "total": 60}}], max_open=3)
    real, H.asked = H.asked, lambda *a: 1 / 0
    try:
        m = Memory()
        _p, notes = planner.plan(s, m, dict(planner.PLANNER_CONFIG, ruler_mode="off"))
    finally:
        H.asked = real
    assert "ruler_slot" not in (getattr(m, "ext", None) or {}) and not [n for n in notes if "ruler" in n], notes


@test("miners are kept for it as for the fort's own, not only the spare ones")
def _():
    from planner_building_rooms import _dig_stall_rule
    from planner_core import PLANNER_CONFIG, TICKS_PER_DAY
    for want, spare in ((2, None), (4, True)):
        m = Memory()
        m.ext = {"ruler_slot": {"hurry": {"id": 7, "at": 2, "rest": 6, "want": want}}}
        lv = {"id": 7, "kind": "temple", "ruler": True, "phase": "dig",
              "dig": {"dug": 0, "total": 60, "queued": 1, "digging": 0, "waiting": ["x1 y1 z1: Dig, no worker (dessource, priority 2)"]}}
        cfg, got = dict(PLANNER_CONFIG, ruler_mode="scripted"), []
        for day in (0, 30):
            ps = []
            s = dict(copy.deepcopy(QUIET), date={"year": 250, "tick": day * TICKS_PER_DAY}, labor={"miners": 6}, water={"done": True},
                     stocks={"drink": 900, "prepared_meals": 900}, projects={"open": [lv]}, dwarves={"total": 40})
            real, place.danger = place.danger, lambda *a: ""
            try:
                _dig_stall_rule(s, m, cfg, [lv], ps, [])
            finally:
                place.danger = real
            got += [p.action for p in ps if p.action["type"] == "prioritize_dig"]
        assert got[-1].get("miners") == 2 and got[-1].get("spare") is spare, (want, got)


@test("switched off in mid-hurry, or the ruler with it: the level goes back to last, once, and the book is closed")
def _():
    for off in ({"ruler_hurry_on": False}, {"ruler_mode": "off"}, {"ruler_slot_on": False}):
        p = Play(rate=0).run(9)
        assert p.mine["pri"] == 2, p.steps
        n = len(p.steps)
        p.cfg.update(off)
        p.run(4)
        back = [x for x in p.steps[n:] if x[3]]
        assert p.mine["pri"] == 6 and [x[1:4] for x in back] == [(6, None, True)] and not p.book(), (off, p.steps[n:], p.book())


@test("the ledger: met by his promise, and it says that the fort hurried it")
def _():
    p = Play().run(6)
    b, e = p.memory.ext["ruler"], p.memory.ext["ruler"]["leases"][0]
    assert H.hurried(p.memory, e["id"]) and not H.hurried(p.memory, e["id"] + 1)
    now = e["opened"] + 20 * D
    for day in (0, 2):
        lease.step(b, {e["measure"]: e["target"]}, {"hurried": [e["id"]]}, now + day * D, planner.PLANNER_CONFIG)
    row = b["ledger"][-1]
    assert (row["result"], row["why"], row["did"]) == ("met", "target held; the fort hurried it", 1), row


@test("lua: his level at 4 by a plain raise, at 2 with hurry, back at 6 with lower; the fort's own as before")
def _():
    need_lua()
    lua, B, W, go = builder()
    his, own = go("{kind = 'temple', size = 'shrine', ruler = true}"), go("{kind = 'jail', cells = 2}")
    assert his.ok and own.ok

    def pri(i):
        return next(p for p in B.load_projects().list.values() if p.id == i).dig_pri
    assert B.prioritize_project(his.project_id, 2, False).priority == 4
    assert B.prioritize_project(his.project_id, 2, False, False, True).priority == 2 and pri(his.project_id) == 2
    r = B.prioritize_project(his.project_id, 6, False, True)
    assert pri(his.project_id) == 6, r.error
    assert B.prioritize_project(own.project_id, 2, False).priority == 2


if __name__ == "__main__":
    finish()
