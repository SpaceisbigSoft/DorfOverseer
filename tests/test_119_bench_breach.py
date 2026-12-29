"""(0.119) The bench's judging of a breach, after 28 Dec 2026 (army 13 of the groups' game failed falsely): a broken gate that
waits for its new map leaves the bench its old one; an inside not known is neither cleared nor "not answered"; each breach has
its own clock. And no looser for it: a breach nobody answers still fails.

    python tests/test_119_bench_breach.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

import scenario_defs as SD  # noqa: E402
import scenario_siegerun as SR  # noqa: E402
import test_1092_real_siege as RS  # noqa: E402
import test_112_siege_ground as TG  # noqa: E402

DAY = 1200
OUT, IN = 1, 500


class Siege:
    """The bench's own Lua over the made-up fort, and its rule over what that Lua tells, looked at every 300 ticks."""

    def __init__(self, men=6):
        need_lua()
        self.lua, self.W, stage, _k, _h = RS.hold_world()
        assert stage()["ok"]
        self.W.alarm = True
        self.W.invade(True)
        self.men = [self.W.unit(i, 2, 1, OUT) for i in range(1, men + 1)]
        self.GT = self.W.gates.GATES
        zero = self.W.tick
        base = {"year": 0, "tick": zero, "citizens": list(range(1, 101)), "soldiers": [], "outside": [], "staged": [], "entrances": []}
        self.base, self.tr, self.told, self.got = base, SD.Track(SD.SCENARIOS["siege"], {"what": "siege", "units": []}, base), [], None
        self.run(0.25)

    def facts(self):
        return json.loads(json.dumps(RS.py(self.W.env.facts())))

    def run(self, days, final=False):
        for i in range(int(days * 4)):
            self.W.run(300)
            f = self.facts()
            assert "errors" not in f, f
            if f.get("breach") and not self.told:
                self.told = [{"kind": "siege", "what": "siege_breach", "tick": f["breach"]["tick"]}]
            self.tr.update({**self.base, "tick": self.W.tick, "siege": f})
            self.got = self.got or SD.judge(self.tr, {**RS.GOOD, **SR.from_journal(self.told)}, final=final and i == int(days * 4) - 1)
        return self.got

    def go(self, n, x):
        for u in self.men[:n]:
            u.pos.x = x

    def order(self, *ids):
        self.W.orders = self.lua.table_from(list(ids))

    def broken(self, gone=True):
        """The watcher finds a gate gone (or the map is asked anew for another reason)."""
        self.GT.scanned = False
        if gone:
            self.GT.gone_ids = self.lua.table_from({11: True})

    def leave(self):
        for u in self.men:
            u.active = False


@test("a gate broken, its map not made yet: those inside and the squads on them are seen by the old map")
def _():
    s = Siege()
    s.broken()
    s.go(3, IN)
    s.order(2)
    s.run(0.5)
    f = s.facts()
    assert f["inside"] == 3 and f["breach"]["ordered"] and "cleared" not in f["breach"] and not f["unread_for"], f


@test("army 13 of the groups: answered under a broken gate, cleared, one man in again a week later: no fail; its own three days")
def _():
    s = Siege()
    s.go(4, IN)
    s.run(0.25)
    s.broken()
    s.order(1, 2, 3, 4)
    s.run(1)
    s.go(4, OUT)
    s.order()
    s.GT.scanned = True
    s.run(6)
    assert s.got is None, s.got
    s.go(1, IN)
    s.run(2.5)
    f = s.facts()
    assert s.got is None and f["breaches"] == 2 and [bool(b.get("ordered")) for b in f["breach_log"]] == [True, False], (s.got, f)
    s.order(1)
    s.run(1)
    assert s.got is None, s.got
    s.leave()
    assert s.run(3)[0] == "pass", s.got


@test("cleared with no squad ordered, in again days later: the second breach is not reckoned from the first")
def _():
    s = Siege()
    s.go(1, IN)
    s.run(0.25)
    s.go(1, OUT)
    s.run(5)
    s.go(1, IN)
    s.run(1)
    assert s.got is None, s.got


@test("no looser: a first breach nobody answers fails; so does a second after one answered, reckoned from its own day, in true words")
def _():
    s = Siege()
    s.go(2, IN)
    got = s.run(4)
    assert got[0] == "fail" and "not answered within 3 days: no squad ordered on them, and 2 still inside" in got[1][0], got
    s = Siege()
    s.go(2, IN)
    s.order(1)
    s.run(1)
    s.go(2, OUT)
    s.order()
    s.run(4)
    s.go(3, IN)
    s.run(2.5)
    assert s.got is None, s.got
    got = s.run(1.5)
    day = s.tr.day(s.facts()["breach_log"][1]["tick"])
    assert got[0] == "fail" and f"a breach on day {day} not answered" in got[1][0] and "3 still inside" in got[1][0] and day > 5, got


@test("no looser: under a broken gate, too, a breach nobody answers fails; in and out of a doorway is one breach on one clock")
def _():
    s = Siege()
    s.broken()
    s.go(2, IN)
    got = s.run(4)
    assert got and got[0] == "fail" and "2 still inside" in got[1][0], got
    s = Siege()
    for _i in range(8):
        s.go(1, IN)
        s.run(0.25)
        s.go(1, OUT)
        s.run(0.25)
    s.go(1, IN)
    got = s.run(0.5)
    assert s.facts()["breaches"] == 1 and got and got[0] == "fail" and "not answered" in got[1][0], (got, s.facts())


@test("an order given too late is a fail that says so, and not 'no squad ordered'")
def _():
    s = Siege()
    s.go(1, IN)
    s.run(2.75)
    s.W.run(300)                                             # (no look of the bench's just then)
    s.W.run(100)
    s.order(1)
    got = s.run(0.25)
    assert got and got[0] == "fail" and "the first squad was ordered on them after 3." in got[1][0] and "no squad" not in got[1][0], got


@test("no map at all: neither cleared nor 'not answered'; its ticks are not counted, those before and after are")
def _():
    s = Siege()
    s.go(2, IN)
    s.run(1)
    s.broken(gone=False)
    s.run(4)
    f = s.facts()
    assert s.got is None and "cleared" not in f["breach"] and f["inside"] == 2 and f["unread"] >= 4 * DAY - 200, (s.got, f)
    s.GT.scanned = True
    s.run(1.5)
    assert s.got is None, s.got
    got = s.run(1)
    assert got and got[0] == "fail" and "in which the inside was not read are not counted" in got[1][0], got


@test("no map at the end, or the answer given in the dark: not known, so void; never a pass")
def _():
    s = Siege()
    s.go(2, IN)
    s.order(1)
    s.run(1)
    s.broken(gone=False)
    got = s.run(4, final=True)
    assert got[0] == "void" and "whether anybody is still inside is not known" in got[1][0], got
    s = Siege()
    s.go(2, IN)
    s.run(1)
    s.broken(gone=False)
    s.run(4)
    s.leave()
    got = s.run(3)
    assert got and got[0] == "void" and "was answered within 3 days is not known" in got[1][0], got


@test("before a gate held shut nobody is in the fort, by the old map too")
def _():
    s = Siege()
    s.lua.execute("local G = ... G.before_shut = function(p) return p.x == 500 end", s.W.G)
    s.broken()
    s.go(2, IN)
    s.run(1)
    assert "breach" not in s.facts() and s.facts()["inside"] == 0


@test("over a save and a load the breach keeps its clock, and an answered one its answer")
def _():
    s = Siege()
    s.go(2, IN)
    s.order(1)
    s.run(1)
    s.go(2, OUT)
    s.run(1)
    f, n = s.facts(), Siege()
    n.W.tick = s.W.tick
    to = lambda v: n.lua.table_from({k: to(x) for k, x in v.items()} if isinstance(v, dict) else [to(x) for x in v]) if isinstance(v, (dict, list)) else v  # noqa: E731
    assert n.W.env.resume(to(f), n.W.tools).ok
    n.W.run(100)
    assert n.facts()["breach_log"] == f["breach_log"] and n.facts()["breaches"] == 1
    n.go(1, IN)
    n.W.run(100)
    g = n.facts()
    assert g["breaches"] == 2 and g["breach_log"][1]["n"] == 2 and "ordered" not in g["breach_log"][1], g


@test("the siege ground: an army with a breach left in the dark is void, not 'breached'")
def _():
    def dark(f, _a, _n):
        g = f["siege"]
        if g.get("breach"):
            b = g["breach"]
            b["ordered"] = None
            b["cleared"] = b["tick"] + 5 * DAY
            g["breach_log"] = [{"n": 1, "tick": b["tick"], "cleared": b["cleared"], "unread": 4 * DAY}]
    p = TG.ground(TG.Slot(change=dark), armies=1, variants=("plain",))["parts"][0]
    assert p["kind"] == "void" and any("is not known" in x for x in p["reasons"]), (p["kind"], p["reasons"])

    def lit(f, a, n):
        dark(f, a, n)
        if f["siege"].get("breach_log"):
            f["siege"]["breach_log"][0].pop("unread")
    p = TG.ground(TG.Slot(change=lit), armies=1, variants=("plain",))["parts"][0]
    assert p["kind"] == "fail" and "gone from inside after 5.0 days" in p["reasons"][0], p["reasons"]


@test("Lua: how: a kill under a broken gate is put down by the old map; with no map it is not read")
def _():
    need_lua()
    src = (ROOT / "lua/ai-scenario-how.lua").read_text(encoding="utf-8")
    from lupa.lua53 import LuaRuntime
    f = LuaRuntime(unpack_returned_tuples=True).execute("""local env = setmetatable({}, {__index = _G})
      assert(load(..., 'how', 't', env))()
      return function(gone, x) return env.credit({pos = {x = x, y = 0, z = 0}}, 'soldier', 'STRUCK_DOWN', nil,
        {key = function(p) return p end, GATES = {scanned = false, inside = {[7] = true}, entrances = {}, gone_ids = gone and {[3] = true} or nil}}) end""", src)
    assert (f(True, 7), f(True, 8), f(False, 7)) == ("inside", "field", "not_read")


if __name__ == "__main__":
    finish()
