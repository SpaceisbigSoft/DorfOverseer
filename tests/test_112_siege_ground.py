"""(0.112, 5.1) The siege ground walked through with the made-up game: every command of the bench broken at every call,
and the ways a long night of armies ran dry. One broken thing costs one army, never the night.

    python tests/test_112_siege_ground.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402

import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_fake as SF  # noqa: E402
import scenario_ground as SGR  # noqa: E402

DAY = SD.DAY


class Slot(SF.LongFake):
    """breaks(op, n, slot): an exception, a reply, or None (the made-up game's own), at the n-th call of a command.
    `change(facts, args, army)`: the siege's facts as they are read."""

    def __init__(self, breaks=None, change=None, **kw):
        super().__init__(**kw)
        self.breaks, self.change, self.n = breaks, change, {}

    def broken(self, op):
        self.n[op] = self.n.get(op, 0) + 1
        got = self.breaks(op, self.n[op], self) if self.breaks else None
        if isinstance(got, BaseException):
            raise got
        return got

    def ask(self, op, **q):
        got = self.broken(op)
        if got is not None:
            if op == "siege" and not q.get("dry"):
                self.siege_args.append(q["args"])
            return got
        r = super().ask(op, **q)
        if op == "watch" and isinstance(r.get("siege"), dict) and self.change:
            self.change(r, self.siege_args[-1], len(self.siege_args))
        return r

    def save_now(self, label):
        self.broken("save_now")
        return super().save_now(label)

    def drop(self, folder, closed=False):
        self.broken("drop")
        return super().drop(folder, closed)

    def journal(self):
        self.broken("journal")
        return super().journal()


def ground(slot, **kw):
    said = []
    g = SGR.Ground(SB, slot, clock=slot.clock, sleep=slot.sleep, log=said.append, **kw)
    r = g.run()
    r["said"] = said
    return r


def held(f, _a=None, _n=None, **more):
    g = f["siege"]
    if g.get("arrived"):
        g.pop("breach", None)
        g.update(inside=0, **more)


@test("any command broken once, at any of its first calls: the night still fights its armies")
def _():
    bad = []
    for op in ("siege", "watch", "save_now", "tidy", "fate", "drop", "journal"):
        for at in (1, 2, 3, 5, 9):
            for err in (OSError("the disk"), RuntimeError("no answer"), KeyError("x")):
                s = Slot(lambda o, n, _s, op=op, at=at, err=err: err if o == op and n == at else None)
                r = ground(s, armies=3, gap=10)
                n = sum(1 for p in r["parts"] if p["kind"] in SGR.COUNTS)
                if n != 3 or r["outcome"] != "pass" or s.calls[-1] != "release":
                    bad.append((op, at, repr(err), n, r["outcome"], r["reasons"]))
    assert not bad, bad[:4]


@test("a command broken for good: the night ends by itself, says why, and closes the game")
def _():
    for op in ("siege", "watch", "save_now", "tidy", "journal"):
        r = ground(s := Slot(lambda o, n, _s, op=op: RuntimeError("no answer") if o == op and n > 1 else None), armies=3, gap=10)
        assert s.calls[-1] == "release" and len(r["parts"]) <= 10, (op, len(r["parts"]))
        if op in ("save_now", "tidy"):            # (told, and the armies fought all the same)
            assert r["outcome"] == "pass", (op, r["reasons"])
        else:
            assert r["outcome"] == "void" and any("no answer" in str(x) for x in r["reasons"] + [y for p in r["parts"] for y in p["reasons"]]), (op, r["reasons"])


@test("a fort worn down under sixty people is still sent armies")
def _():
    s = Slot()
    r = ground(s, armies=2)
    assert r["outcome"] == "pass" and all(a["min_citizens"] == SGR.MIN_CITIZENS <= 30 for a in s.siege_args), s.siege_args


@test("an army that sat outside to the end, nobody ever in: held, a line that counts; seen for a few days only: not")
def _():
    def sits(f, a, n):
        held(f, a, n)
        g = f["siege"]
        if g.get("arrived"):
            g.update(state="here", alive=40, last_seen=f["year"] * SD.YEAR + f["tick"])
    r = ground(Slot(change=sits), armies=1, variants=("plain",))
    p = r["parts"][0]
    assert p["kind"] == "held" and r["outcome"] == "pass" and p["on_map_days"] > 60, p

    def late(f, a, n):
        sits(f, a, n)
        if f["siege"].get("arrived"):
            f["siege"]["last_seen"] = f["siege"]["arrived"] + 3 * DAY
    assert ground(Slot(change=late), armies=1, variants=("plain",))["parts"][0]["kind"] == "void"


def sends(which):
    """which(civ, how many asked of it before): does it send?"""
    asked = {}

    def change(f, a, n):
        g = f["siege"]
        if n not in asked:
            asked[n] = a["civ"]
        had = sum(1 for k, c in asked.items() if c == a["civ"] and k < n)
        if not which(a["civ"], had):
            for k in ("arrived", "breach", "siege_at", "alarm_at", "army_at"):
                g.pop(k, None)
            g.update(state="no_army", inside=0, total=0)
    return change


@test("two armies that never came, with others between, are no reason to give a civilisation up")
def _():
    r = ground(Slot(change=sends(lambda civ, had: civ == 294 and had % 2 == 1)), armies=4, gap=10)
    assert r["outcome"] == "pass" and sum(p["kind"] == "held" or p["kind"] == "breached" for p in r["parts"]) == 4, r["reasons"]


@test("none of them sends one: all are asked once more a season later, and then the night says why it ends")
def _():
    r = ground(Slot(change=sends(lambda civ, had: had in (0, 3))), armies=4, gap=10)
    n = sum(p["kind"] in SGR.COUNTS for p in r["parts"])
    assert n == 4 and r["outcome"] == "pass", [(p["name"], p["kind"]) for p in r["parts"]]
    r = ground(Slot(change=sends(lambda civ, had: had == 0)), armies=4, gap=10)
    assert r["outcome"] == "void" and "no civilisation sends an army any more" in r["reasons"], r["reasons"]


@test("a variant that gives no line twice makes room for the plain one; a night of parleys says how many it asked")
def _():
    s = Slot(change=lambda f, a, n: f["siege"].update(errors=20, error="x") if a.get("hold") else None)
    r = ground(s, armies=3, gap=10)
    assert r["outcome"] == "pass" and [a.get("hold") for a in s.siege_args] == [None, "inside", "inside", None, None], s.siege_args

    def talks(f, a, n):
        held(f, a, n)
        if f["siege"].get("arrived"):
            f["siege"].update(parley=f["siege"]["arrived"], state="here")
    r = ground(Slot(change=talks), armies=2, gap=10)
    assert r["outcome"] == "void" and len(r["parts"]) == 8 and any("8 armies asked for" in x for x in r["reasons"]), r["reasons"]


@test("the game gone again and again, an army fought between: opened again each time, more often than three")
def _():
    class Falls(Slot):
        down = 0

        def broken(self, op):
            if op == "siege" and self.n.get(op, 0) >= 1 and self.n.get(op, 0) % 2 == 1:
                self.down += 1
                self.gone = True
                self.n[op] += 1
                raise SB.Void("the game this run started has ended")
            return super().broken(op)
        gone = False

        def game_ok(self):
            return not self.gone

        def reload(self, folder, step=None):
            self.gone = False
            super().reload(folder, step)
    s = Falls()
    r = ground(s, armies=6, gap=10)
    assert r["outcome"] == "pass" and len(s.reloaded) >= 5, (r["reasons"], len(s.reloaded))


@test("before and after each army the hidden ones are taken off too; lua: invaders in hiding, never the caged or one's own")
def _():
    s = Slot()
    ground(s, armies=1)
    assert [q["args"].get("invaders") for op, q in s.said if op == "tidy"][:2] == [True, True], s.said[:3]
    need_lua()
    from lupa.lua53 import LuaRuntime
    src = (ROOT / "lua/ai-scenario-dangers.lua").read_text(encoding="utf-8")
    body = src[src.index("local function tidy"):src.index("local function saving")]
    got = LuaRuntime(unpack_returned_tuples=True).execute("""local body = ...
      local function u(id, inv, f) f = f or {}; return {id = id, invasion_id = inv, flags1 = {caged = f.caged or false, chained = false}, f = f, pos = {}} end
      local list = {u(1, 5, {hidden = true}), u(2, 5, {caged = true}), u(3, -1, {citizen = true}), u(4, 5, {own = true}), u(5, -1, {hidden = true, danger = true}), u(6, 5, {dead = true})}
      df = {global = {world = {units = {active = list}}}, unit = {find = function() end}}
      dfhack = {units = {isActive = function() return true end, isDead = function(x) return x.f.dead == true end, isDanger = function(x) return x.f.danger == true end,
        isHidden = function(x) return x.f.hidden == true end, isCitizen = function(x) return x.f.citizen == true end, isOwnCiv = function(x) return x.f.own == true end,
        isTame = function() return false end, isMerchant = function() return false end, isDiplomat = function() return false end}}
      reqscript = function() return {end_run = function() end} end
      local gone = {}
      local T = {plain_name = function() return 'x' end, vanish = function(x) table.insert(gone, x.id) end, outside = function() return true end}
      local tidy = load('local S\\n' .. body .. '\\nreturn tidy')()
      tidy({all = true}, false, T)
      local before = #gone
      tidy({all = true, invaders = true}, false, T)
      return before .. ':' .. table.concat(gone, ',')
    """, body)
    assert got == "0:1", got


if __name__ == "__main__":
    finish()
