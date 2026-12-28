"""0.115 lostfar: somebody lost on a cavern's floor far from any well comes up through a lock of two barriers, one always
shut; a mission's traveller down there is said to be travelling.

    python tests/test_115_lostfar_rescue.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import features  # noqa: E402
features.load()
import test_112_apart as A  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

C6 = A.C6
A.NAMES = (*A.NAMES, "ai-far-rescue")
DAY = 1200


class Lock(A.Well):
    """B's well 18 with its gallery; Fikod 45 tiles off on the same floor. The door stands."""

    def __init__(self, on=True, **kw):
        super().__init__(gallery=True, **kw)
        for x in range(150, 185):
            self.tile(x, 131, 137, "FLOOR", 5, True)
        self.far = self.w.stub and self.L.eval("function(w) local e = w.F.reqscript('ai-far-rescue') e.HOLD_FN = function(t, i, y) w.held = y and i or nil end return e end")(self.w)
        self.w.C.set_switches(C6.T(self.L, {"far": on}), False)
        self.door = C6.T(self.L, {"type": "Door", "id": 500, "built": True, "locked": False})
        self.w.bld["127,131,166"] = self.door
        self.at(("Fikod", 180, 131, 137))
        self.p = self.w.list[1]
        self.seen: list = []

    def start(self):
        return self.far.start(180, 131, 137, False)

    def dig_new(self):
        shape = {"d": "FLOOR", "j": "STAIR_DOWN", "i": "STAIR_UPDOWN", "u": "STAIR_UP"}
        new = [(g.x, g.y, g.z, g.key[0]) for g in self.w.digs.values()][len(self.seen):]
        for x, y, z, key in new:
            self.tile(x, y, z, shape[key], 1 if key == "d" else 5)
        self.seen += new
        return new

    def hatch(self):
        d = self.p.rescue_far.deep                                   # (0.118) the second one, on the step below: self.low
        if d is not None:
            self.low = C6.T(self.L, {"type": "Hatch", "id": 778, "built": True, "locked": False})
            self.w.bld[f"{d.x},{d.y},{d.z}"] = self.low
        h = self.p.rescue_far.shut_by
        b = C6.T(self.L, {"type": "Hatch", "id": 777, "built": True, "locked": False})
        self.w.bld[f"{h.x},{h.y},{h.z}"] = b
        return b

    def beat(self, ticks=10):
        self.w.now += ticks
        self.far.beat()
        r = self.far.report(self.data())
        assert r is None or r.both is False, dict(r)
        return r

    def to_break(self):
        r = self.start()
        assert r.ok, dict(r)
        first = self.dig_new()
        assert self.beat().stage == "hatch"
        h = self.hatch()
        assert self.beat().stage == "break"
        return first, h


@test("(lua) 45 tiles off: the stair by the well is ordered but for the steps that touch the cavern; those only once the hatch stands; "
      "the miner is locked in before he opens it; the lost comes in, the hatch is locked, then the door opened, then the wall")
def _():
    f = Lock()
    first, h = f.to_break()
    assert first[0][3] == "d" and first[1][3] == "j" and all(z > 137 for _x, _y, z, _k in first), first
    lead = [(g.x, g.y, g.z) for g in list(f.w.digs.values())[len(f.seen):]]
    assert len(lead) == 1 and lead[0][2] > 137 and not f.door.locked and not h.locked, lead
    f.at(("Fikod", 180, 131, 137), ("Momuz, Miner", 134, 131, 150))
    f.w.cits[2].digs = True                                              # (past the door, his job is the last step)
    f.beat()
    assert f.door.locked and list(f.p.rescue_far.lost.values()) == [1, 2]
    rest = [(g.x, g.y, g.z) for g in list(f.w.digs.values())[len(f.seen):]]
    assert rest[0] == lead[0] and len(rest) > 1 and rest[-1][2] == 137, rest           # (the door shut behind him: now the rest)
    f.dig_new()
    assert f.beat().stage == "open" and f.door.locked and not h.locked and list(f.w.held.values()) == [1, 2]
    for x, y, z in ((150, 131, 137), rest[-1]):
        f.at(("Fikod", x, y, z), ("Momuz, Miner", 134, 131, 150))
        assert f.beat().stage == "open" and f.door.locked
    f.at(("Fikod", 134, 131, 143), ("Momuz, Miner", 134, 131, 150))
    assert f.beat().stage == "over" and h.locked and not f.door.locked and f.w.held is None
    assert "2 up" in f.p.rescue_far_last.result
    f.at()
    assert f.w.F.step(f.data(), False).stage == "plug"


@test("(lua) a danger at 20 tiles shuts the hatch and it opens again only with none within 30; two days: shut again whoever is out, the "
      "miner not kept in; a great beast that turns up shuts it too")
def _():
    f = Lock()
    _first, h = f.to_break()
    f.at(("Fikod", 180, 131, 137), ("Momuz", *f.seen[1][:3]))
    f.beat()
    f.dig_new()
    f.beat()
    f.at(("Fikod", 180, 131, 137), ("Momuz", 134, 131, 150))
    foot = f.p.rescue_far.foot
    for d, shut in ((40, False), (19, True), (25, True), (31, False), (25, False)):
        f.w.dangers = C6.T(f.L, [{"name": "Crundle", "x": foot.x + d, "y": foot.y, "z": 137}])
        f.beat()
        assert h.locked is shut and f.door.locked, d
    f.w.dangers = C6.T(f.L, [])
    f.w.beasts = C6.T(f.L, [{"name": "Smoxspu", "cavern": True, "x": 1, "y": 1, "z": 137}])
    f.beat()
    assert h.locked
    f.w.beasts = C6.T(f.L, [])
    f.beat()
    assert not h.locked
    r = f.beat(2 * DAY + 20)
    assert r.stage == "over" and h.locked and not f.door.locked and "1 of 2" in r.result, dict(r)
    assert f.w.WS.rescue_close_due(f.p) is None or h.locked


@test("(lua) not begun: switched off, a great beast alive, a danger at 30, no door at the fort's end, no corridor tile in rock, nobody "
      "there; the well's own rescue keeps off while it runs; switched off or halted midway: shut")
def _():
    f = Lock(on=False)
    assert f.start().off and not list(f.w.digs.values())
    f = Lock()
    f.w.beasts = C6.T(f.L, [{"name": "Alu", "cavern": True, "x": 278, "y": 262, "z": 117}])
    assert f.start().waiting and f.start().danger == "Alu"
    f = Lock()
    f.w.dangers = C6.T(f.L, [{"name": "Olm", "x": 160, "y": 131, "z": 137}])
    assert f.start().waiting
    f = Lock()
    f.w.bld["127,131,166"] = None
    assert f.start().no_way
    f = Lock(rock=[(133, 130), (133, 132), (135, 130), (135, 132)])
    assert f.start().no_way
    f = Lock()
    f.at()
    assert f.start().waiting and not list(f.w.digs.values())
    for how in ("off", "halted"):
        f = Lock()
        _first, h = f.to_break()
        assert f.w.WS.rescue(131, 135, 137, 18, False).digging and f.far.start(180, 131, 137, False).digging
        f.at(("Fikod", 180, 131, 137), ("Momuz", *f.seen[1][:3]))
        f.beat()
        f.dig_new()
        if how == "off":
            f.w.C.set_switches(C6.T(f.L, {}), False)
        else:
            f.w.halted = True
        assert f.beat().stage == "over" and h.locked and not f.door.locked, how


@test("(lua) both hatches broken with the cavern open: the door stays locked, danger or none, until the corridor tile is walled")
def _():
    f = Lock()
    _first, h = f.to_break()
    f.at(("Fikod", 180, 131, 137), ("Momuz", *f.seen[1][:3]))
    f.beat()
    f.dig_new()
    f.beat()
    for s in (f.p.rescue_far.shut_by, f.p.rescue_far.deep):
        f.w.bld[f"{s.x},{s.y},{s.z}"] = None
    foot = f.p.rescue_far.foot
    f.w.dangers = C6.T(f.L, [{"name": "Troll", "x": foot.x + 28, "y": foot.y, "z": 137}])
    assert f.beat().stage == "damaged" and f.door.locked
    f.beat(2 * DAY)
    assert f.door.locked
    f.w.dangers = C6.T(f.L, [])
    f.beat(10 * DAY)
    assert f.beat().stage == "damaged" and f.door.locked
    f.wall("{},{},{}".format(*f.seen[0][:3]))
    assert f.beat().stage == "over" and not f.door.locked


@test("(lua) lost again on the same ground later: the wall down first, the same stair, no new hole")
def _():
    f = Lock()
    _first, h = f.to_break()
    f.at(("Fikod", 180, 131, 137), ("Momuz", *f.seen[1][:3]))
    f.beat()
    f.dig_new()
    f.beat()
    f.at(("Fikod", 134, 131, 143), ("Momuz", 134, 131, 150))
    f.beat()
    f.at()
    f.w.F.step(f.data(), False)
    key = "{},{},{}".format(*f.seen[0][:3])
    f.wall(key)
    n = len(list(f.w.digs.values()))
    f.w.now += 50 * DAY
    f.at(("Fikod", 180, 131, 137))
    r = f.start()
    assert r.ok and r.unwall and h.locked and list(f.w.removed.values()) == [key], dict(r)
    f.tile(*f.seen[0][:3], "FLOOR", 1)
    r = f.start()
    assert r.ok and r.again and len(list(f.w.digs.values())) == n, dict(r)
    assert f.beat().stage == "open" and f.door.locked and not h.locked


def stranded(**row):
    s = {"date": {"year": 257, "tick": 201079}, "map": {"elevation_offset": -129}, "others_on_map": {}, "threats": {},
         "deep": {"caverns": []}, "well_safety": {"wells": [{"project_id": 18, "x": 135, "y": 131, "hz": 143}]},
         "entrances": {"stranded": [{"id": 17400, "name": 'Kel Lunoslan "Cloudwound", messenger', "x": 201, "y": 41, "z": 137, "in_cavern": True,
                                     "cause": "no_path", "out_days": 5, "out_ticks": 6265, **row}]}}
    return s


def told(s, memory=None, **cfg):
    from planner_gates_stranded import _stranded_rule
    p, notes = [], []
    _stranded_rule(s, {**PLANNER_CONFIG, **cfg}, p, notes, memory or Memory(), any_reach=False)
    return p, notes


@test("the messenger of 28 Galena 257: on a mission, not lost; by the bridge's word or the mission's own list; ten days: lost like any other")
def _():
    waits = {"missions": {"controllers": [{"goal": "diplomacy", "waiting": [{"unit_id": 17400}]}]}}
    for s in (stranded(mission=True), {**stranded(), **waits}):
        p, notes = told(s, caverns_far_rescue_on=True)
        assert not [x for x in p if x.action["type"] == "well_rescue"], [x.action for x in p]
        assert any("on a mission" in str(n) for n in notes) and not any("no way up" in str(n) or "is gone" in str(n) for n in notes), notes
    _p, notes = told(stranded(mission=True, out_days=10, out_ticks=12000))
    assert any("can't reach them" in str(n) for n in notes), notes


@test("one truly lost: off as shipped, said; on: asked for after two days, once, and its steps told")
def _():
    p, notes = told(stranded())
    assert not [x for x in p if x.action["type"] == "well_rescue"] and any("can't reach them" in str(n) for n in notes)
    p, notes = told(stranded(), caverns_far_rescue_on=True)
    acts = [x.action for x in p if x.action["type"] == "well_rescue"]
    assert acts == [{"type": "well_rescue", "x": 201, "y": 41, "z": 137, "far": True}], acts
    p, _n = told(stranded(out_days=1, out_ticks=1300), caverns_far_rescue_on=True)
    assert not [x for x in p if x.action["type"] == "well_rescue"]
    s = stranded()
    s["well_safety"]["far"] = {"project_id": 18, "stage": "break", "both": False}
    p, notes = told(s, caverns_far_rescue_on=True)
    assert not [x for x in p if x.action["type"] == "well_rescue"] and any("'break'" in str(n) for n in notes)
    from effects.cavern_far import both_open
    assert both_open(s) == 0 and both_open(stranded()) is None


@test("(lua) the row of a mission's man who has stood a day on one spot says he is on a mission; anybody else's does not")
def _():
    ns: dict = {"__file__": str(ROOT / "tests" / "test_114_treefall_pickers.py"), "__name__": "rig"}
    src = (ROOT / "tests" / "test_114_treefall_pickers.py").read_text(encoding="utf-8")
    exec(compile(src[:src.index("\n@test(")], "rig", "exec"), ns)
    for who, says in (([1], True), ([77], None)):
        E, G, _F, _u = ns["up"]()
        ns["errand"](E, who)
        E.stranded_citizens()
        G.advance(DAY)
        assert E.stranded_citizens().list[1].mission is says, who


if __name__ == "__main__":
    finish()
