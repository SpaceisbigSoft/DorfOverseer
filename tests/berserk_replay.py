"""(0.109.2) The bench's berserk runs of 24 Dec 16:41 and 16:43 played on with the real ai-berserk.lua, from
the places their logs give (hunt.log `men`, the journal's deaths). Not a test file: test_1092_berserk_near
uses it; by itself it prints the table for many seeds:

    python tests/berserk_replay.py [seeds]

The floor is a corridor on each level with the stair at x108 y149. Known from the logs: where he, the
soldiers and the two dead civilians were, some 11 ticks a tile walked, 5 run by him. Guessed: where
the others stood (random), that he goes for the nearest and stays after him, and the blows (about 200 ticks for an armed one
alone with him, as in those runs). So it compares rules; it foretells no run.
"""

from __future__ import annotations

import random
import sys
from collections import deque
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_109_berserk as TB  # noqa: E402
import test_1091_berserk_together as T  # noqa: E402

ROOT = T.ROOT
STUBS = r"""
local W, src = ...
local env = W.env
W.N = setmetatable({}, {__index = env})
env.df.global.plotinfo.alerts.civ_alert_idx = 0
assert(load(src, 'ai-berserk-near', 't', W.N))()
W.mods['ai-berserk-near'] = W.N
W.mods['ai-threats'].drop_path = function(u) u.path = nil end
W.mods['ai-util'].drop_job = function(u) u.dropped = (u.dropped or 0) + 1 return true end
"""
RUNS = {        # who went berserk; id: (place, weapon, mining): the first `men` line
    "16:41": (16782, {16782: ((109, 149, 168), "pick", 9), 16786: ((111, 151, 171), "axe", 0), 16787: ((138, 146, 169), "pick", 8),
                      16785: ((92, 141, 169), "pick", 7), 16964: ((124, 149, 168), None, 0), 16788: ((108, 149, 169), None, 0)}),
    "16:43": (16787, {16787: ((138, 146, 169), "pick", 8), 16786: ((119, 137, 168), "axe", 0), 16782: ((112, 145, 169), "pick", 9),
                      16785: ((81, 132, 168), "pick", 7), 16965: ((121, 149, 169), None, 0)}),
}
ARMS = {"pick": T.PICK, "axe": T.AXE, None: None}
SOLDIER = 16786


class Replay(T.Game):
    def __init__(self, run, seed=0, near=True, together=True):
        super().__init__(squad=(), room=False, skill=0)
        self.rnd, W = random.Random(seed), self.W
        self.lua.execute(STUBS, W, (ROOT / "lua" / "ai-berserk-near.lua").read_text(encoding="utf-8"))
        for z in range(166, 172):
            W.tile(108, 149, z, True)
            for x in range(78, 142):
                for y in (148, 149, 150):
                    if (x, y) != (108, 149):
                        W.tile(x, y, z)
        self.floor = {tuple(map(int, k.split(","))) for k in W.floor.keys()}
        self.stairs = {tuple(map(int, k.split(","))) for k in W.stairs.keys()}
        self.madman, men = RUNS[run]
        for uid in list(W.units.keys()):
            u = W.units[uid]
            if uid in men:
                (x, y, z), arm, skill = men[uid]
            else:
                x, y, z, arm, skill = self.rnd.randint(80, 140), 149, self.rnd.choice((166, 167, 168)), None, 0
            self.move(uid, x, min(150, max(148, y)), z)
            TB.give(self, uid, ARMS[arm])
            u.mining, u.axe = (skill, 0) if arm == "pick" else (0, 0)
        W.units[TB.POT].dead = True
        self.squad(SOLDIER)
        W.places(192)
        self.B.set_together(together)
        self.B.state().near_off = None if near else True
        self.prey, self.fields = None, {}

    def at(self, uid):
        return super().at(getattr(self, "madman", uid) if uid == T.MAD else uid)

    def way(self, a, goal, reach=0):
        """Game.way with the steps to each goal counted once (no door here is ever locked)."""
        far = self.fields.get(goal)
        if far is None:
            far, q = self.fields.setdefault(goal, {goal: 0}), deque([goal])
            while q:
                c = q.popleft()
                for n in self.beside(c):
                    if n not in far:
                        far[n] = far[c] + 1
                        q.append(n)
        if a not in far or far[a] == 0 or far[a] <= reach and a[2] == goal[2]:
            return a if a in far else None
        return min(self.beside(a), key=lambda n: (far.get(n, 9999), n))

    def beside(self, c):
        out = [(c[0] + x, c[1] + y, c[2]) for x in (-1, 0, 1) for y in (-1, 0, 1) if x or y]
        if c in self.stairs:
            out += [(c[0], c[1], c[2] - 1), (c[0], c[1], c[2] + 1)]
        return [n for n in out if n in self.floor]

    def tick(self):
        """As Game.tick, but he runs at the nearest, and blows vary."""
        W, me = self.W, self.madman
        self.t += 1
        W.t = W.t + 1
        if self.t % 25 == 0 or self.t < 30 and self.t % 3 == 0:
            W.B.look(False)
        live = [i for i in W.units.keys() if not W.units[i].dead and i != me]
        here = T.Game.at(self, me)
        d = lambda i: max(abs(self.at(i)[0] - here[0]), abs(self.at(i)[1] - here[1])) + 3 * abs(self.at(i)[2] - here[2])  # noqa: E731
        near = sorted(live, key=lambda i: (d(i), i))
        reach = [i for i in near if d(i) <= 1]
        if near and (self.prey not in live or d(near[0]) <= 5):        # (after one until he has him, or another is close)
            self.prey = near[0]
        if not reach and self.t % 5 == 0 and near:
            step = self.way(here, self.at(self.prey), 1)
            if step:
                self.move(me, *step)
        if self.t % 11 == 0:
            for uid in live:
                to = uid not in reach and self.order(uid)
                step = to and self.way(self.at(uid), *to)
                if step:
                    self.move(uid, *step)
        if self.t % 10 == 0 and reach:
            power = lambda i: float(T.TB_power(self, i))  # noqa: E731
            hit, bite = reach[0], lambda p: 2 * p * self.rnd.random()  # noqa: E731
            armed = self.armed(hit)
            self.hp[hit] = self.hp.get(hit, 80.0 if armed else 40.0) - bite(power(me))
            sent = lambda i: any(o.units for o in T.squad_orders(self)) if W.units[i].military.squad_id != -1 else False  # noqa: E731
            self.hp[me] = self.hp.get(me, 80.0) - sum(bite(power(i)) * (1 if sent(i) else 0.4) for i in reach)
            if self.hp[hit] <= 0:
                W.units[hit].dead = True
                self.dead.append((self.t, hit))
            if self.hp[me] <= 0:
                W.units[me].dead = True
                self.killed_at = self.t

    def play(self, ticks=2400):
        self.mad(self.madman)
        while self.t < ticks and self.killed_at is None:
            self.tick()
        return self


def table(seeds, runs=RUNS, rules=((False, False), (False, True), (True, True))):
    out = {}
    for run in runs:
        for near, together in rules:
            got = [Replay(run, s, near, together).play() for s in range(seeds)]
            out[run, near, together] = {"dead": sum(len(g.dead) for g in got) / seeds, "two": sum(len(g.dead) > 1 for g in got),
                                        "killed": sum(g.killed_at is not None for g in got),
                                        "at": sorted(g.killed_at or 9999 for g in got)[seeds // 2], "first": got[0]}
    return out


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    for (run, near, together), r in ((k, v) for w in RUNS for k, v in table(n, [w]).items()):
        name = "0.109.2" if near else "0.109.1" if together else "0.109.0"
        print(f"{run} {name}: {r['dead']:.2f} dead a run, two or more in {r['two']} of {n}, he killed in {r['killed']}, median tick {r['at']}")
        if "-v" in sys.argv:
            print(r["first"].dead, r["first"].killed_at, *r["first"].log(), sep="\n   ")
