"""(0.110 5.9) Crossbows at the cavern way's choke: lua/ai-choke.lua on a drawn map (the game faked in GAME), the
brain's side, the bench's judge. Whether a beast comes and bolts kill it only a game shows.

    python tests/test_110_caverns_choke.py
"""

from __future__ import annotations

import sys
from collections import deque
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import Proposal, abs_tick  # noqa: E402
import planner_cavern_choke as K  # noqa: E402

DAY = 1200
SIM = r"""
local src, W = ...
local env = setmetatable({}, {__index = _G})
env.dfhack = {timeout = function(n, _, f) W.timer = f; return 1 end, timeout_active = function() return W.timer and 1 or nil end}
env.reqscript = function(n) error('no ' .. n) end
assert(load(src, 'ai-choke', 't', env))()
local G = env.GAME
G.tick = function() return W.now end
G.halted = function() return W.halted == true end
G.load = function() return W.store end
G.save = function(d) W.store = d end
G.read, G.forbid = function(x, y, z) return W.read(x, y, z) end, function() end
G.jobs = function() return {} end
G.first = function() W.firsts = (W.firsts or 0) + 1 end
G.mark = function(cells, text) for _, c in ipairs(cells) do W.mark(c.x, c.y, c.z, text) end return true end
G.way = function() return W.way end
G.status = function() return {state = 'ready', bridge = {built = true}, bridge_linked = true, hatch_closed = W.hatch_closed, gate = W.hatch_closed and 'closed' or 'open'} end
G.barrier = function() return W.up end
G.drop = function() return W.drop == true end
G.dangers = function() return W.dangers end
G.pull = function() W.hatch_closed = not W.hatch_closed; return true end
G.folk = function(at) local n = 0; for _, p in pairs(W.folk) do if at[p] then n = n + 1 end end return n end
G.breathes = function() return W.breath end
W.env = env
return W
"""


class Way:
    """A stair at 10,10 (levels 5 to 20), its tunnel to the east at level 5: 12 tiles, the door the last."""

    def __init__(self, length=12):
        need_lua()
        from lupa.lua53 import LuaRuntime
        self.lua = L = LuaRuntime(unpack_returned_tuples=True)
        self.t, self.marks = {}, []
        for z in range(5, 21):
            self.t[10, 10, z] = {"shape": "STAIR_UPDOWN", "material": "STONE"}
        for i in range(1, length + 1):
            self.t[10 + i, 10, 5] = {"shape": "FLOOR", "material": "STONE"}
        tb = L.table_from
        way = tb({"started": 7, "plan": tb({"top": tb({"x": 10, "y": 10, "z": 20}), "bottom_z": 5, "dir": tb([1, 0]),
                                            "door": tb({"x": 10 + length, "y": 10, "z": 5}),
                                            "tunnel": tb([tb({"x": 10 + i, "y": 10, "z": 5}) for i in range(1, length + 1)])})})
        self.W = L.execute(SIM, (ROOT / "lua" / "ai-choke.lua").read_text(encoding="utf-8"), tb(
            {"now": 100000, "store": tb({}), "way": way, "up": True, "hatch_closed": True, "dangers": tb([]), "folk": tb([]), "breath": False,
             "read": self.read, "mark": lambda x, y, z, k: self.marks.append((x, y, z, k))}))
        self.env = self.W.env

    def read(self, x, y, z):
        t = dict(self.t.get((x, y, z), {"shape": "WALL", "material": "STONE"}))
        if any(m[:3] == (x, y, z) for m in self.marks):
            t["designated"] = True
        return self.lua.table_from(t)

    def dwarves_work(self):
        for x, y, z, k in self.marks:
            t = self.t.setdefault((x, y, z), {"shape": "WALL", "material": "STONE"})
            if k == "d":
                t["shape"] = "FLOOR"
            elif k == "s":
                t["smoothed"] = True
            else:
                assert t.get("smoothed"), "only smoothed rock takes a fortification"
                t["shape"] = "FORTIFICATION"
        self.marks = []

    def do(self, step, **kw):
        r = self.env.act(self.lua.table_from({"step": step, **kw}))
        return {k: v for k, v in r.items()}

    def build(self):
        out = []
        for _i in range(12):
            r = self.do("build")
            out.append(r.get("stage") or r["error"])
            self.dwarves_work()
            if r.get("nothing_to_do") and "built" in r["error"]:
                return out
        raise AssertionError(out)

    def beast(self, d=10, **kw):
        self.W.dangers = self.lua.table_from([self.lua.table_from({"id": 9, "name": "Fire Eye", "great": True, "d": d, **kw})])


@test("lua: built off the stair's foot behind the drawbridge, in four steps, the hatch open for it and shut after; not a tile of it can "
      "be walked to from the tunnel, and every opening looks on the tunnel")
def _():
    f = Way()
    assert f.build() == ["site", "dig", "smooth", "carve", "it is built"], f.marks
    assert f.W.hatch_closed and f.env.report()["state"] == "ready"
    walk = {k for k, t in f.t.items() if t["shape"] not in ("WALL", "FORTIFICATION")} - {(11, 10, 5)}      # B1 up
    seen, q = {(20, 10, 5)}, deque([(20, 10, 5)])
    while q:
        x, y, z = q.popleft()
        for k in [(x + a, y + b, z) for a in (-1, 0, 1) for b in (-1, 0, 1)] + [(x, y, z + 1), (x, y, z - 1)]:
            if k in walk and k not in seen:
                seen.add(k)
                q.append(k)
    assert seen == {(x, 10, 5) for x in range(12, 23)}, seen
    slits = [k for k, t in f.t.items() if t["shape"] == "FORTIFICATION"]
    assert len(slits) == 4 and all(abs(y - 10) == 1 and (x, 10, 5) in seen for x, y, _z in slits)
    p = f.env.report()["post"]
    assert f.t[p.x, p.y, p.z]["shape"] == "FLOOR"


@test("lua: the other side where one has a room, soil or water by it; no place: said, and looked for again in a month; none with a Drop there")
def _():
    f = Way()
    f.t[13, 13, 5] = {"shape": "WALL", "material": "STONE", "liquid": True}
    f.do("build")
    assert f.W.store.site.side == -1
    f.t[13, 8, 6] = {"shape": "FLOOR", "material": "STONE"}
    f.W.store = f.lua.table_from({})
    r = f.do("build")
    assert r["refused"] and f.env.report()["state"] == "refused" and f.do("build")["refused"], r
    f = Way()
    f.t[13, 11, 5] = f.t[13, 9, 5] = {"shape": "WALL", "material": "SOIL"}
    assert "hard rock" in f.do("build")["error"]
    assert "tiles long" in Way(length=7).do("build")["error"]
    f = Way()
    f.W.drop = True
    assert "Drop" in f.do("build")["error"] and f.W.store.site is None


@test("lua: the squad is let down for a great beast that can't breathe or web, the bridge proven up; not for one that does or can't be "
      "read, with another danger there, or halted")
def _():
    f = Way()
    f.build()
    assert "no great beast" in f.do("open")["error"]
    f.beast()
    assert f.env.report()["target"]["name"] == "Fire Eye"
    for breath, words in ((True, "breathe"), (None, "breathe")):
        f.W.breath = breath
        assert words in f.do("open")["error"] and f.W.hatch_closed, breath
    f.W.breath = False
    f.W.up = False
    assert "not proven up" in f.do("open")["error"]
    f.W.up = True
    f.W.dangers[2] = f.lua.table_from({"id": 3, "name": "a goblin bowman", "d": 9})
    assert "with it" in f.do("open")["error"]
    f.W.dangers[2] = None
    f.W.halted = True
    assert "halted" in f.do("open")["error"] and f.W.hatch_closed
    f.W.halted = False
    assert f.do("open")["ok"] and not f.W.hatch_closed and f.env.holds()


@test("lua: the hatch is let down on nobody: only once stair and gallery are empty; by itself when the beast is gone or nobody asks for "
      "three days; the way's own opening is not touched")
def _():
    f = Way()
    f.build()
    f.beast()
    f.do("open")
    p = f.env.report()["post"]
    f.W.folk = f.lua.table_from([f"{p.x},{p.y},{p.z}"])
    assert "still below" in f.do("shut")["error"] and not f.W.hatch_closed
    f.W.dangers = f.lua.table_from([])
    assert f.env.beat() is True and not f.W.hatch_closed
    f.W.folk = f.lua.table_from(["10,10,12"])                    # on the stair
    assert f.env.beat() is True and not f.W.hatch_closed
    f.W.folk = f.lua.table_from([])
    assert f.env.beat() is False and f.W.hatch_closed and not f.env.holds()
    f.beast()
    f.do("open")
    f.W.now += 2 * DAY
    assert f.env.beat() is True
    f.W.now += 2 * DAY
    assert f.env.beat() is False and f.W.hatch_closed
    f.do("open")
    f.W.up, f.W.way.open_for = False, "silk"
    f.env.beat()
    assert not f.W.hatch_closed and f.W.store.hatch is None
    # opened by the way for its own work: not the gallery's to use
    f.W.up, f.W.way.open_for = True, None
    assert "its own work" in f.do("open")["error"]


@test("lua: no builder with a danger near; an opening broken through to a floor: spoilt, nobody is let down")
def _():
    f = Way()
    f.do("build")
    f.beast(d=20)
    assert "danger" in f.do("build")["error"] and f.W.hatch_closed and not f.marks
    f.W.dangers = f.lua.table_from([])
    f.build()
    f.t[13, 11, 5]["shape"] = "FLOOR"
    f.beast()
    assert f.env.report()["stage"] == "spoilt" and not f.do("open")["ok"]


# ---- the brain ----------------------------------------------------------------------------------

POST = {"x": 13, "y": 12, "z": 5}
BOWS = {"id": 4, "name": "The Bolts", "members": 6, "ai_uniform": "crossbow", "power": {"armed": 6, "ranged": 6, "power": 50}}


def fort(ch, squads=(BOWS,), **kw):
    return {"date": {"year": 260, "tick": 50_000}, "dwarves": {"total": 60}, "settings": {}, "civ_alert": False, "others_on_map": {}, "deep": {},
            "threats": {}, "lures": {}, "military": {"squads": list(squads)}, "caverns": {"choke": {"post": POST, "barrier": True, "inside": 0, **ch}},
            "cavern_way": {"state": "ready", "guard": "bridge", "gate": "closed", "door": {"x": 22, "y": 10, "z": 5}, "dangers": []}, **kw}


def ask(s, fn=K.choke, before=(), **cfg):
    out = list(before)
    ctx = SimpleNamespace(cfg=dict(PLANNER_CONFIG, **{"caverns_choke_on": True, "young_fort_citizens": 0, **cfg}), memory=Memory(), now=abs_tick(s), citizens=60)
    fn(s, ctx, out, [])
    return [(p.rule, {k: v for k, v in p.action.items() if k != "type"}) for p in out]


BEAST = {"state": "ready", "target": {"id": 9, "name": "Fire Eye", "d": 12}}


@test("brain: off by default; the hatch first, then the best crossbow squad, then only kept; no crossbows: nothing is opened")
def _():
    assert PLANNER_CONFIG["caverns_choke_on"] is False and ask(fort(BEAST), caverns_choke_on=False) == []
    assert ask(fort(BEAST)) == [("caverns_choke_open", {"step": "open"})]
    down = {**BEAST, "hatch": True, "hatch_for": "fight"}
    assert [r for r, _a in ask(fort(down))] == ["caverns_choke_post", "caverns_choke_open"]
    assert ask(fort(down))[0][1] == {"squad_id": 4, **POST, "what": "the cavern gallery"}
    posted = {**BOWS, "stationed": POST, "ai_orders": 1, "orders": 1}
    assert [r for r, _a in ask(fort(down, [posted]))] == ["caverns_choke_open"]
    axes = {"id": 5, "members": 9, "power": {"armed": 9, "ranged": 0}}
    assert ask(fort(BEAST, [axes])) == []
    assert ask(fort({**BEAST, "unsafe": "it may breathe"})) == []


@test("brain: over: the squad is called up first, the hatch shut when nobody is below; with the switch off too; a player's order is left")
def _():
    posted = {**BOWS, "stationed": POST, "ai_orders": 1, "orders": 1}
    down = {"state": "ready", "hatch": True, "hatch_for": "fight"}
    for ch, cfg in ((down, {}), ({**down, **BEAST}, {"caverns_choke_on": False}), ({**down, **BEAST, "unsafe": "a goblin is with it"}, {}),
                    ({**down, **BEAST, "barrier": False}, {})):
        assert ask(fort({**ch, "inside": 5}, [posted]), **cfg) == [("caverns_choke_post", {"squad_id": 4, "clear": True})], (ch, cfg)
    assert ask(fort({**down, "inside": 2})) == [] and ask(fort({**down, "inside": None})) == []
    assert ask(fort(down))[0][0] == "caverns_choke_shut" and ask(fort(down), caverns_choke_on=False)[0][0] == "caverns_choke_shut"
    assert ask(fort(down, [{**posted, "orders": 2}])) == []
    # another way dug since: the old site is forgotten and one looked for anew; a way gone altogether crashes nothing
    f = Way()
    f.do("build")
    f.W.way.started = 8
    assert f.env.report()["state"] == "none" and f.do("build").get("waiting") and f.do("build")["stage"] == "site"
    f.build()
    f.beast()
    f.do("open")
    f.W.way = f.lua.table_from({})
    assert f.do("shut")["ok"] and f.W.store.hatch is None
    # the way itself no longer whole: the squad is called up all the same
    f = Way()
    f.build()
    f.beast()
    f.do("open")
    f.env.GAME.status = f.lua.eval("function() return {state = 'bridge'} end")
    r = f.env.report()
    f.env.GAME.status = f.lua.eval("function() return {state = 'door', bridge = {built = true}, bridge_linked = true, hatch_closed = false, gate = 'open'} end")
    assert f.env.report().state == "ready" and f.env.holds() and f.do("open")["ok"]              # (its door broken by the beast)
    lost = {"state": r.state, "hatch": r.hatch, "hatch_for": r.hatch_for, "inside": 5, "post": {k: r.post[k] for k in "xyz"}, "barrier": None}
    assert r.state == "waiting" and r.inside == 0 and ask(fort(lost, [{**posted, "stationed": lost["post"]}]))[0][1] == {"squad_id": 4, "clear": True}
    assert ask(fort({**lost, "inside": 0}))[0][0] == "caverns_choke_shut"


@test("brain: built in quiet times with the way shut and crossbows with bolts in the fort; not with a danger, an alarm, few dwarves, silk "
      "being fetched")
def _():
    new = {"state": "none"}
    assert ask(fort(new)) == [("caverns_choke_build", {"step": "build"})]
    way, dig = fort(new)["cavern_way"], {"state": "building", "stage": "dig"}      # (0.119: its place is chosen whatever is about)
    assert len(ask(fort(dig))) == 1
    for s in (fort(new, [{**BOWS, "power": {"armed": 6, "ranged": 0}}]), fort(dig, civ_alert=True), fort(dig, civ_alert=None),
              fort(dig, cavern_way={**way, "dangers": [{"id": 1, "d": 9}]}), fort(dig, cavern_way={**way, "gate": "open"}),
              fort(new, cavern_way={**way, "guard": "plug"}), fort({"state": "refused", "retry_ticks": 9, "why": "x"}), fort({"state": "building", "stage": "spoilt"})):
        assert ask(s) == [], s
    assert ask(fort(new), caverns_choke_min_citizens=99) == []


@test("brain: while the hatch is open for the squad the way's rules neither shut it nor open the way, and nobody on the stair is recalled; "
      "a citizen left beyond still has his gate")
def _():
    P = lambda step, why=None: Proposal("cavern_way_x", {"type": "cavern_way", "step": step, "why": why}, "x", 0)      # noqa: E731
    s = fort({**BEAST, "hatch": True, "hatch_for": "fight"})
    got = ask(s, K.keep, [P("shut"), P("open", "silk"), P("open", "stranded"), P("build")])
    assert [a["step"] for _r, a in got] == ["open"], got
    assert len(ask(fort({**BEAST, "hatch": True, "barrier": False}), K.keep, [P("shut")])) == 1
    from planner_cavern_ways import way_recall
    s["cavern_way"].update(gate="open", beyond=5, dangers=[{"id": 9, "d": 12, "name": "Fire Eye"}])
    s["deep"] = {"caverns": [{"name": "Cavern1", "z_top": 8, "z_bottom": 2}]}
    assert ask(s, way_recall) == []
    s["caverns"]["choke"]["hatch"] = None
    assert len(ask(s, way_recall)) == 1


@test("bench: beast_choke passes, fails and is void; the beast that left, a breather, and one dead with nobody there are no pass")
def _():
    import scenario_defs as SD
    import scenario_fake as SF
    for how in ("pass", "fail", "void"):
        r = SF.play("beast_choke", how, log=lambda *_a: None)
        assert r["outcome"] == how, (how, r["reasons"])
    assert SD.SCENARIOS["beast_choke"]["config"]["caverns_choke_on"] is True

    def judged(ch, row):
        b = {"year": 251, "tick": 3000, "citizens": [1, 2], "soldiers": [], "outside": [], "entrances": [], "staged": []}
        sc = SD.SCENARIOS["beast_choke"]
        tr = SD.Track(sc, {"units": [900]}, b)
        for i in range(1, sc["days"] * 4 + 1):
            tr.update({**b, "tick": 3000 + i * 300, "choke": {"state": "ready", **ch},
                       "staged": [{"id": 900, "found": True, "dead": False, "active": True, "reach": False, **row(i / 4)}]})
            got = SD.judge(tr, {"cycles": 5, "errors": 0, "restarts": 0}, final=i == sc["days"] * 4)
            if got:
                return got
    down = {"hatch": True, "hatch_for": "fight", "inside": 4, "manned": 4, "target": {"id": 900}}
    assert judged(down, lambda d: {"dead": d > 3, "ended_by": "archer", "ended_of": "SHOT"})[0] == "pass"
    assert judged({}, lambda d: {"dead": d > 3})[0] == "void"
    assert judged(down, lambda d: {"active": d < 3})[0] == "void"
    assert judged({"target": {"id": 900}, "unsafe": "it may web"}, lambda d: {})[0] == "void"
    assert judged(down, lambda d: {})[0] == "fail"


@test("effects: a step further, the squad down, the hatch shut; nothing read, nothing said")
def _():
    import effects.caverns_choke as E
    r = lambda **c: {"caverns": {"choke": {"state": "ready", **c}}}      # noqa: E731
    assert E.built_on(r(stage="dig"), r(stage="smooth"), {}, {}) is True and E.built_on(r(stage="dig"), r(stage="dig"), {}, {}) is False
    assert E.manned({}, r(inside=3), {}, {}) is True and E.manned({}, r(inside=0), {}, {}) is False and E.manned({}, r(), {}, {}) is None
    assert E.shut({}, r(), {}, {}) is True and E.shut({}, r(hatch=True), {}, {}) is False and E.shut({}, {}, {}, {}) is None
    assert E.left_open(r(hatch=True, barrier=True)) == 0 and E.left_open(r(hatch=True)) == 1 and E.left_open({}) is None


if __name__ == "__main__":
    finish()
