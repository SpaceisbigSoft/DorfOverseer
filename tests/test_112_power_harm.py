"""(0.112, 8.1 to 8.3) Every water work against what goes wrong: its gate stuck, nobody at the levers, the power lost, winter,
a dwarf in the channel, the overseer gone at any stage, a step broken off in the middle. Each must end safe: water only
on the work's own tiles, the fort's floors and the works' dry side dry, and the work done, given up or waiting shut.

    python tests/test_112_power_harm.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
for _p in (ROOT / "tests", ROOT / "brain"):
    sys.path.insert(0, str(_p))
try:
    import lupa.lua53  # noqa: F401
except ImportError:
    print("SKIPPED: these tests need the lupa package (pip install lupa)")
    sys.exit(0)
import brook_world as B  # noqa: E402
import power_world as P  # noqa: E402

MAKE = {"moat": lambda: P.with_machines(B.river()), "irrigation": lambda: P.with_machines(B.pond()), "pump": lambda: P.stack(1, river=False)}
FLOORS = {"moat": (100, (41, 30, 60, 51)), "irrigation": (90, B.HALL), "pump": (90, (30, 30, 100, 95))}


def unsafe(g, kind):
    """Water where none may be: the fort's floor, or off the work's own tiles."""
    z, box = FLOORS[kind]
    out = [("floor", c) for c in g.wet(z, box)]
    wk = g.wk(kind)
    if wk is not None:
        p = wk.plan
        out += [("dry side", (c.x, c.y, c.z)) for c in (p.dry.values() if p.dry else []) if g.W.depth(c.x, c.y, c.z) > 0]
        if kind != "moat":
            own = {(c.x, c.y, c.z) for c in p.tiles.values()}
            x, y, gz = p.gate.x, p.gate.y, p.gate.z
            for a in range(x - 9, x + 10):
                for b in range(y - 9, y + 10):
                    t = g.W.raw(a, b, gz)
                    if g.W.depth(a, b, gz) > 0 and (a, b, gz) not in own and t.shape != "WALL" and not t.depth:
                        out.append(("off its tiles", (a, b, gz)))
    return out


def go(g, kind, days, each=lambda d, stage: None, asked=lambda d: True):
    """A day after the other; safe at every tenth of each. The stages gone through."""
    seen = []
    for d in range(days):
        if asked(d):
            try:
                g.step(kind)
            except Exception as e:  # noqa: BLE001
                assert "killed in" in str(e), e
        wk = g.wk(kind)
        stage = wk.stage if wk is not None else None
        if stage and (not seen or seen[-1] != stage):
            seen.append(stage)
        if wk is not None:
            g.W.room = wk.plan.room
        each(d, stage)
        g.W.work()
        for _ in range(10):
            g.W.advance(120)
            bad = unsafe(g, kind)
            assert not bad, (kind, d, stage, bad[:4])
        if stage in ("held", "retired") or stage == "done" and d > 40:
            break
    return seen


def gate_state(g, kind):
    p = g.wk(kind).plan
    return g.env.gate_state(g.env.building(p.gate.x, p.gate.y, p.gate.z, "Floodgate"))


@test("the gate stuck open for good (something on its tile that nobody can move): the water stays in the work's own tiles")
def _():
    for kind, make in MAKE.items():
        g = make()
        g.env.gate_clear = lambda *_a: 0

        def jam(d, stage, g=g, kind=kind):
            if stage == "filling" and g.W.gate() and g.W.gate()[0].closed is False:
                g.W.lying[g.W.gate()[0].pos] = True
        seen = go(g, kind, 80, jam)
        assert seen[-1] in ("done", "held", "drying", "filling"), (kind, seen)


@test("nobody comes to the lever: never opened, given up after four weeks, its gate shut")
def _():
    for kind, make in MAKE.items():
        g = make()
        g.W.no_man = True
        g.env.pull = (lambda f, W: lambda i, now=None: True if not now else f(i, now))(g.env.pull, g.W)
        seen = go(g, kind, 80)
        assert seen[-1] == "held" and "not opened" in g.wk(kind).why and gate_state(g, kind) == "closed", (kind, seen, g.wk(kind).why)


@test("a dwarf in the channel as it fills: the gate shut within 300 ticks, by no brain")
def _():
    for kind in ("moat", "pump"):
        g = MAKE[kind]()
        found = {}

        def wade(d, stage, g=g, kind=kind):
            if stage == "filling" and "at" not in found:
                for _ in range(100):
                    deep = [c for c in g.wk(kind).plan.wet.values() if g.W.depth(c.x, c.y, c.z) >= 4 and (c.x, c.y) != (g.wk(kind).plan.plug.x, g.wk(kind).plan.plug.y)]
                    if deep and gate_state(g, kind) == "open":
                        c = deep[0]
                        old = g.W.citizens
                        g.W.citizens = g.rows([dict(x=c.x, y=c.y, z=c.z)])
                        g.W.advance(300)
                        found["at"], found["gate"] = (c.x, c.y), gate_state(g, kind)
                        g.W.citizens = old
                        return
                    g.W.advance(20)
        go(g, kind, 30, wade)
        assert found.get("gate") == "closed", (kind, found, g.wk(kind).shut)


@test("winter over the work: what stands under the sky freezes and thaws again; nothing gets out in either, the work goes on or is given up shut")
def _():
    for first in (6, 12):
        g = MAKE["moat"]()

        def cold(d, stage, g=g, first=first):
            if d == first:
                g.W.freeze(True)
            if d == first + 50:
                g.W.freeze(False)
        seen = go(g, "moat", 90, cold)
        assert seen[-1] in ("done", "held"), (first, seen)
        if seen[-1] == "held":
            assert gate_state(g, "moat") == "closed", g.wk("moat").why


@test("the overseer killed at any stage and gone for forty days: the game goes on without it, nothing gets out; back again, the work ends")
def _():
    for kind, make in MAKE.items():
        for gone_at in (("filling", "done") if kind != "irrigation" else ("filling",)):
            g = make()
            away = {}

            def note(d, stage, away=away, gone_at=gone_at):
                if stage == gone_at:
                    away.setdefault("from", d)
            seen = go(g, kind, 110, note, lambda d, away=away: "from" not in away or d - away["from"] in (0,) or d - away["from"] > 40)
            assert "from" in away and seen[-1] in ("done", "held"), (kind, gone_at, seen)


@test("a step broken off at any of the game's hands: the next steps end the work, or give it up with its gate shut")
def _():
    for kind, make in MAKE.items():
        g = make()
        g.W.arm()
        go(g, kind, 60)
        total = g.W.calls
        assert total > 10, (kind, total)
        for n in range(2, total + 1, max(1, total // 9)):
            g = make()
            g.W.arm()
            g.W.kill = n
            seen = go(g, kind, 90)
            assert g.W.killed, (kind, n)
            assert seen[-1] in ("done", "held"), (kind, n, g.W.killed, seen, g.wk(kind).stage)
            assert seen[-1] == "done" or gate_state(g, kind) in ("closed", None), (kind, n, g.W.killed, g.wk(kind).why)


@test("the stack's wall between a pump's water and the walkway opened: seen on the dry side, its gate shut and its pumps stopped at once, no brain")
def _():
    g = P.stack(3)
    seen, r = g.run("pump", days=60)
    assert seen[-1] == "done"
    seen, r = g.run("power", days=90, until=("running",), source="wheel")
    assert seen[-1] == "running", dict(r)
    p = g.wk("pump").plan
    top = max(b.z for b in p.builds.values() if b.kind == "ScrewPump")
    pump = [b for b in g.W.all.values() if b.kind == "ScrewPump" and b.z == top][0]
    side = [c for c in p.dry.values() if c.z == top and (c.x, c.y) not in ((pump.input.x, pump.input.y), (pump.output.x, pump.output.y))]
    c = min(side, key=lambda c: abs(c.x - pump.input.x) + abs(c.y - pump.input.y))
    dx, dy = pump.output.x - pump.input.x, pump.output.y - pump.input.y
    g.set(c.x + dx, c.y + dy, top, shape="FLOOR")              # (beside the output, a corner from the pumped water)
    g.W.advance(300)
    wk = g.wk("pump")
    assert wk.stage == "held" and "got out" in wk.why and gate_state(g, "pump") == "closed", (wk.stage, wk.why)
    assert g.env.gear_engaged(g.wk("power").gate_id) is False
    g.W.advance(1200)
    assert g.W.running == 0 and not g.wet(90, (30, 30, 100, 95))
    g.step("power")
    assert g.wk("power").stage == "held" and g.env.gear_engaged(g.wk("power").gate_id) is False


@test("the power lost, and its lever man with it: a still wheel, a dead wind; the pumps by hand or at rest, nothing on by itself, nothing out")
def _():
    for source, lift in (("wheel", 3), ("windmill", 1)):
        g = P.stack(lift)
        g.run("pump", days=60)
        seen, r = g.run("power", days=90, until=("running",), source=source)
        assert seen[-1] == "running", dict(r)
        gear = g.wk("power").gate_id
        g.step("power")
        g.W.freeze(True)
        g.W.wind, g.W.no_man = 0, True
        for d in range(20):
            g.step("pump"), g.step("power")
            g.W.advance(1200)
            assert not unsafe(g, "pump"), (source, d)
        w = g.wk("power")
        if source == "wheel":
            assert w.stage == "running" and "frozen" in w.paused and g.env.gear_engaged(gear) is False, (w.stage, w.paused)
            hands = [b.id for b in g.W.all.values() if b.kind == "ScrewPump" and b.id in g.W.hand]
            assert hands and all(g.W.hand[i] for i in hands)
            g.W.freeze(False)
            g.W.no_man = False
            for _ in range(4):
                g.step("power")
                g.W.advance(1200)
            assert g.wk("power").paused is None
        else:
            assert w.stage == "held" and "not turned" in w.why and g.env.gear_engaged(gear) is False, (w.stage, w.why)


@test("the power's steps broken off or left alone for forty days with its gear engaged: the reservoir full, no drop over it")
def _():
    g = P.stack(3)
    g.run("pump", days=60)
    g.W.arm()
    g.W.kill = g.W.calls + 14
    for _ in range(90):
        try:
            r = g.step("power", source="wheel")
        except Exception as e:  # noqa: BLE001
            assert "killed in" in str(e), e
        g.W.work()
        g.W.advance(300)
        if g.wk("power") is not None and g.wk("power").stage in ("running", "held"):
            break
    assert g.W.killed and g.wk("power").stage == "running", (g.W.killed, g.wk("power").stage, dict(r))
    for _ in range(10):
        g.W.advance(4800)
        assert not unsafe(g, "pump")


if __name__ == "__main__":
    finish()
