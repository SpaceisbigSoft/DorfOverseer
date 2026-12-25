"""(0.109.4) The six berserk hunts of 24 Dec (bench-0.109.2/E, bench-0.109.3/F; berserk_hunts.json: the places, weapons
and jobs their logs give) played on with the real Lua. Not a test file: test_1094_berserk_coming uses it; by itself:

    python tests/berserk_hunts.py [seeds]

From the logs: his way, everybody's place until he has an order, the jobs that outlast an order (DrinkItem, Sleep), who
had no weapon until when, the powers. Guessed: open floors with one stair at x108 y149, 4 to 12 ticks a tile (the logs
show both), the blows. He keeps to his logged way unless somebody is beside him. So it compares rules; it foretells no run.
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_109_berserk as TB  # noqa: E402
import test_1091_berserk_together as T  # noqa: E402

ROOT = T.ROOT
HUNTS = json.loads((ROOT / "tests" / "berserk_hunts.json").read_text(encoding="utf-8"))
SKILL = {16782: 9, 16787: 8, 16785: 7}
ARMS = {16786: T.AXE, 16782: T.PICK, 16787: T.PICK, 16785: T.PICK, 16965: T.PICK, 16784: T.AXE}
BARE = {("9.3/1", 16786): 81, ("9.3/3", 16786): 298}
BUSY = {("9.3/2", 16782): (200, 1060, "DrinkItem"), ("9.3/2", 16787): (391, 9999, "Sleep"), ("9.3/3", 16787): (300, 9999, "Sleep")}
THIRSTY = {"9.2/1", "9.3/2"}                         # 16782 drafted thirsty (35104 in 9.3/2's journal): no `gather` line in either log
SHUT = {"9.2/2": (8, 333), "9.3/3": (23, 98)}           # a room with a door while nobody was sent
STUBS = r"""
local W, near, wake, coming, room = ...
local env = W.env
local function load_(name, src)
  if not src then return end
  local E = setmetatable({}, {__index = env})
  assert(load(src, name, 't', E))()
  W.mods[name] = E
end
env.df.global.plotinfo.alerts.civ_alert_idx = 0
load_('ai-berserk-near', near) load_('ai-berserk-wake', wake) load_('ai-berserk-coming', coming)
W.mods['ai-threats'].drop_path = function() end
W.mods['ai-util'].drop_job = function() return true end
W.mods['ai-health'] = {is_patient = function() return false end}
env.df.job_type = {[1] = 'Sleep', [2] = 'DrinkItem', Sleep = 1, DrinkItem = 2}
env.dfhack.maps.getWalkableGroup = function(p) return p.x >= 55 and p.x <= 145 and p.y >= 130 and p.y <= 170 and p.z >= 166 and p.z <= 172 and 1 or 0 end
W.door(59, 113, 154, 168)
W.B.room_doors = function() if room() then return {[59] = {x = 113, y = 154, z = 168}} end return nil, 'a hall' end
"""


def read(name, base=None):
    p = Path(base or ROOT / "lua") / name
    if base is None and p.is_file():
        return __import__("lua_modules_util").hub_src(name)   # (0.112) a hub's parts with it
    return p.read_text(encoding="utf-8") if p.is_file() else None


class Hunt(T.Game):
    def __init__(self, run, seed=0, coming=True, wakes=True):
        super().__init__(squad=(), room=False, skill=0)
        self.run, self.rnd, W, data = run, random.Random(seed), self.W, HUNTS[run]
        self.madman, self.places = data["mad"], {int(k): v for k, v in data["pos"].items() if k != "he"}
        self.places[self.madman] = data["pos"]["he"]
        self.lua.execute(STUBS, W, read("ai-berserk-near.lua"), read("ai-berserk-wake.lua"), read("ai-berserk-coming.lua"), self.room)
        for z in range(166, 173):
            W.stairs[f"108,149,{z}"] = True
        self.wakes, self.pace, self.left, self.reached = wakes, {}, set(), None
        for uid in list(W.units.keys()):
            u = W.units[uid]
            TB.give(self, uid, None if (run, uid) in BARE else ARMS.get(uid))
            u.mining, u.axe = SKILL.get(uid, 0), 0
            self.pace[uid] = self.rnd.randint(4, 12)
            self.move(uid, *self.logged(uid))
        self.squad(16786, 16990)
        W.places(192)
        W.M.members_state = lambda *_: self.lua.table_from({"parched": int(self.run in THIRSTY and self.t < 1060 and 16782 != self.madman
                                                                          and W.units[16782].military.squad_id != -1)})
        self.t0 = self.t = min(r[0] for rows in self.places.values() for r in rows) - 1
        self.sleep(16990)
        if not coming:
            self.B.state().coming_off = True

    def room(self):
        a, b = SHUT.get(self.run, (0, 0))
        return a <= self.t <= b if self.reached is None else False

    def order(self, uid):
        """Game.order names 16782 as the one berserk; here it is whoever this run had. (Not by `at`: 16782 is a soldier too.)"""
        u, sid = self.W.units[uid], self.W.units[uid].military.squad_id
        if sid == -1 or self.W.squads[sid] is None:
            return None
        pos = self.W.squads[sid].positions[u.military.squad_position]
        n = self.lua.eval("function(p) return p.orders and #p.orders or 0 end")(pos)
        for o in ([pos.orders[n - 1]] if n else []) + T.squad_orders(self, sid):
            return (self.at(self.madman), 1) if o.units else ((o.pos.x, o.pos.y, o.pos.z), 2)
        return None

    def logged(self, uid):
        rows = self.places.get(uid)
        if not rows:
            return (141, 141, 168)
        old = [r for r in rows if r[0] <= self.t] or rows[:1]
        new = [r for r in rows if r[0] > self.t]
        a = old[-1]
        if not new or a[0] > self.t or new[0][3] != a[3]:
            return tuple(a[1:4])
        k = (self.t - a[0]) / (new[0][0] - a[0])
        return tuple(round(a[i] + k * (new[0][i] - a[i])) for i in (1, 2, 3))

    def job(self, uid, kind):
        u = self.W.units[uid]
        u.job = self.lua.table_from({"current_job": self.lua.table_from({"job_type": 1 if kind == "Sleep" else 2, "completion_timer": 300}) if kind else None})

    def sleep(self, uid):
        self.job(uid, "Sleep")
        self.W.units[uid].counters.unconscious = 40

    def step(self, a, goal):
        if a[2] != goal[2]:
            if a[:2] == (108, 149):
                return (108, 149, a[2] + (1 if goal[2] > a[2] else -1))
            goal = (108, 149, a[2])
        sign = lambda d: (d > 0) - (d < 0)  # noqa: E731
        return (a[0] + sign(goal[0] - a[0]), a[1] + sign(goal[1] - a[1]), a[2])

    def tick(self):
        W, me = self.W, self.madman
        self.t += 1
        W.t = W.t + 1
        for (run, uid), (a, b, kind) in BUSY.items():
            if run == self.run and uid != me:
                if self.t == a:
                    self.sleep(uid) if kind == "Sleep" else self.job(uid, kind)
                if self.t == b:
                    self.job(uid, None)
        for (run, uid), t in BARE.items():
            if run == self.run and t == self.t:
                TB.give(self, uid, ARMS[uid])
        if self.t - self.t0 == 1 or self.t - self.t0 >= 4 and (self.t - self.t0 - 4) % 25 == 0:
            W.B.look(False)
            if W.B.report().loose and W.B.report().loose.went is not None and self.reached is None:
                self.reached = self.t
        live = [i for i in W.units.keys() if not W.units[i].dead and i != me]
        here = self.at(me)
        near = lambda i: self.at(i)[2] == here[2] and max(abs(self.at(i)[0] - here[0]), abs(self.at(i)[1] - here[1])) <= 1  # noqa: E731
        reach = [i for i in live if near(i) and W.units[i].military.squad_id != -1]
        if not reach:
            self.move(me, *self.logged(me))
        for uid in live:
            u = W.units[uid]
            j = u.job and u.job.current_job
            if j and j.job_type == 1 and j.completion_timer == 0 and self.wakes:
                self.job(uid, None)
                u.counters.unconscious = 0
            busy = u.counters.unconscious > 0 or j and u.job.current_job and u.job.current_job.job_type == 2
            to = self.order(uid)
            if to:
                self.left.add(uid)
            if busy or uid in reach:
                continue
            if uid not in self.left:
                self.move(uid, *self.logged(uid))
            elif to and self.t % self.pace[uid] == 0:
                a, (goal, r) = self.at(uid), to
                if a[2] != goal[2] or max(abs(a[0] - goal[0]), abs(a[1] - goal[1])) > r:
                    self.move(uid, *self.step(a, goal))
        if self.t % 10 == 0 and reach:
            power = lambda i: float(T.TB_power(self, i))  # noqa: E731
            hit, bite = reach[0], lambda p: 2 * p * self.rnd.random()  # noqa: E731
            self.hp[hit] = self.hp.get(hit, 80.0) - bite(power(me))
            self.hp[me] = self.hp.get(me, 80.0) - sum(bite(power(i)) for i in reach)
            if self.hp[hit] <= 0:
                W.units[hit].dead = True
                self.dead.append((self.t, hit))
            if self.hp[me] <= 0:
                W.units[me].dead = True
                self.killed_at = self.t

    def play(self, ticks=3600):
        self.mad(self.madman)
        while self.t < ticks and self.killed_at is None:
            self.tick()
        return self


def table(seeds, runs=HUNTS, **kw):
    out = {}
    for run in runs:
        got = [Hunt(run, s, **kw).play() for s in range(seeds)]
        at = sorted(g.killed_at or 9999 for g in got)
        out[run] = {"dead": sum(len(g.dead) for g in got) / seeds, "first": sorted(g.reached or 9999 for g in got)[seeds // 2],
                    "at": at[seeds // 2], "last": at[-1], "back": sum(len(g.log("back")) for g in got) / seeds, "runs": got}
    return out


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    for wakes in (False, True):
        for run in HUNTS:
            for coming in (False, True):
                r = table(n, [run], coming=coming, wakes=wakes)[run]
                print(f"{run} {'woken' if wakes else 'sleep on'} {'new' if coming else 'old'}: {r['dead']:.2f} dead, first sent {r['first']}, "
                      f"killed {r['at']} (last {r['last']}), called back {r['back']:.1f}")
                if "-v" in sys.argv:
                    print(*r["runs"][0].dead, *r["runs"][0].log(), sep="\n     ")
