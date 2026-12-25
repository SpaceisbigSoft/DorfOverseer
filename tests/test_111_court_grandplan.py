"""(0.111 court, 9.2) The grand plan beside everything else: on drawn maps it keeps off water, caverns and what is dug;
what the fort can't wait for comes before its ground; on saved reports it changes no step but the levels it may hold.

    python tests/test_111_court_grandplan.py
"""

from __future__ import annotations

import gzip
import json
import sys
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, need_lua, test  # noqa: E402
from planner import Memory, PLANNER_CONFIG, note_cycle, plan  # noqa: E402

try:
    import test_109_grandplan as T
    from test_109_grandplan import GROWTH, composed, cut_voids, grow, py
    g = T.boot()
except (ImportError, SystemExit):
    g = None

TILES = """function() local o = {} for k, t in pairs(S.W.tiles) do
    o[k] = t.shape .. (t.liquid and '~' or '') .. (t.feature and '^' or '') end return o end"""


def tiles():
    out = {}
    for k, v in g.lua.eval(TILES)().items():
        x, y, z = (int(n) for n in str(k).split(","))
        out[x, y, z] = v
    return out


def start(a, dig=True):
    r = py(g.S.start(g.t(a)))
    if dig:
        g.S.dig()
    return r


def _apart(old):
    """The plan's own tiles, not only its boxes, keep off what stood before."""
    d = py(g.W.persist["ai-overseer/grandplan"])
    for k, lv in enumerate(d["plan"]["levels"]):
        for part in list(lv["segs"]) + list(lv["units"]):
            for y, x1, x2 in ((r[0], r[1], r[2]) for r in part["runs"]):
                for o in old:
                    if o["z"] == d["z"] - k and o["y1"] <= y + d["stair"]["y"] <= o["y2"] and x1 + d["stair"]["x"] <= o["x2"] \
                            and x2 + d["stair"]["x"] >= o["x1"]:
                        return False
    return True


@test("twelve forts beside a cavern and water, with floors of their own dug before: no tile dug touches water, a cavern or an older level")
def _():
    need_lua()
    seen = two = 0
    for seed in range(201, 213):
        g.S.begin("edge")
        old = []
        for a in GROWTH[0]:                                  # (a fort of today: its first levels are no plan's)
            r = py(g.B.start_project(g.t(a), g.t({"year": 250, "tick": 0}), False))
            assert r["ok"], r
            g.S.dig()
        old = [b for p in T.rows(py(g.B.load_projects()["list"])) for b in [p["area"]]]
        before = tiles()
        r = py(g.S.compose(g.t({"seed": seed, "n": 60, "room": 3, "lean": {}})))
        if not r["ok"]:
            assert "no" in r["error"], r
            continue
        two += bool(py(g.W.persist["ai-overseer/grandplan"])["plan"].get("twin"))
        assert _apart(old), seed
        for a in GROWTH[1] + GROWTH[2] + GROWTH[3]:
            assert start(a)["ok"], a
        for _i in range(60):
            v = py(g.B.grand_step(False))
            if not v.get("ok") or v["step"] == "done":
                break
            g.S.dig()
        now = tiles()
        wet = {t for t, v in before.items() if "~" in v or "^" in v}
        assert wet and all(now[t] == before[t] for t in wet), "water and cavern stay as they are"
        new = {t for t, v in now.items() if v != "WALL" and before.get(t, "WALL") == "WALL"}
        assert len(new) > 300
        for x, y, z in new:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    assert (x + dx, y + dy, z) not in wet, (seed, x, y, z)
            assert "~" not in before.get((x, y, z + 1), ""), (seed, "under water", x, y, z)
        seen += 1
    assert seen >= 8 and two >= 1, (seen, two)


@test("two levels of the plan under way at once: neither shuts the other out")
def _():
    need_lua()
    composed(g, "open", 1)
    a = dict(kind="bedrooms", rooms=6, room_size=3)
    r1, r2 = start(a, dig=False), start(a, dig=False)
    assert r1.get("grand") and r2.get("grand") and r1["z"] == r2["z"], (r1, r2)


@test("an urgent level or a hospital with no other place gets the plan's ground; bedrooms wait; the plan goes on round it")
def _():
    need_lua()
    composed(g, "open", 1)
    real = g.B.choose_site
    g.B.choose_site = g.lua.eval("""function() local real = S.B.choose_site; return function(L, stairs, reserved, plan, ceil)
        for _, r in ipairs(reserved) do if r.grand then return nil, 'no sound rock' end end
        return real(L, stairs, reserved, plan, ceil) end end""")()
    try:
        ask = lambda **a: py(g.B.start_project(g.t(a), g.t({"year": 250, "tick": 0}), False))  # noqa: E731
        assert not ask(kind="bedrooms", rooms=6, room_size=3)["ok"]
        r = ask(kind="hospital", beds=4)
        assert r["ok"], r
        g.S.dig()
        assert ask(kind="workshops", shops=["Still"], urgent=True)["ok"]
        g.S.dig()
    finally:
        g.B.choose_site = real
    got = [start(a) for a in GROWTH[0]]
    assert all(r["ok"] for r in got) and any(r.get("grand") for r in got), got


@test("a ring being cut is reported as cutting, not asked for again; a ring the game refused is not booked as dug")
def _():
    need_lua()
    composed(g, "open", 9, lean=T.WELLS if hasattr(T, "WELLS") else {"heart": {"well": 9, "terraces": 9, "street": 0, "grove": 0, "nave": 0, "cloister": 0}})
    for a in GROWTH[0] + GROWTH[1] + [dict(kind="bedrooms", rooms=20, room_size=3)] * 2:
        start(a)
    own = lambda: sum(1 for lv in py(g.W.persist["ai-overseer/grandplan"])["plan"]["levels"] for s in lv["segs"] if s.get("p") == 0)  # noqa: E731
    was, real = own(), g.B.qf_try
    assert py(g.B.grand_report())["step"] == "void"
    g.B.qf_try = g.lua.eval("function() return false, 'dry' end")
    try:
        g.B.grand_step(False)
        assert own() == was
    finally:
        g.B.qf_try = real
    assert py(g.B.grand_step(False))["ok"]
    r = py(g.B.grand_report())
    assert (r["step"], r["void"]) == ("build", "cutting"), r
    g.S.tick += 11 * 1200
    assert py(g.B.grand_report())["step"] == "void", "ten days and not cut: asked for again"


def reports():
    for f in sorted((ROOT / "tests/fixtures/f110/states").glob("*.json*")) + sorted((ROOT / "tests/fixtures/f110").glob("ruler-*.json.gz")):
        raw = gzip.decompress(f.read_bytes()) if f.suffix == ".gz" else f.read_bytes()
        s = json.loads(raw)
        s = s if "date" in s else s.get("state") or s.get("s")
        if isinstance(s, dict) and "date" in s:
            yield f.name, s


@test("on the saved reports of real forts: with the plan on, every step is the same but the plan's own and where a level goes")
def _():
    n = levels = 0
    for name, s in reports():
        for step in ("compose", "none", "build", "void"):
            out = []
            for on in (False, True):
                r, m = deepcopy(s), Memory()
                r["grand_plan"] = {"step": step, "why": "no sound rock"}
                cfg = dict(PLANNER_CONFIG, grandplan_on=on)
                note_cycle(r, m, cfg)
                out.append([(p.rule, p.priority, dict(p.action)) for p in plan(r, m, cfg)[0]])
            off, on = out
            for _r, _p, a in on:
                if a.pop("grand", None):
                    levels += 1
                    assert step in ("build", "void") and not any(a.get(k) for k in ("urgent", "mood", "need", "crossbows", "ruler"))
            mine = [r for r in on if r[0] == "grand_plan"]
            assert [r for r in on if r[0] != "grand_plan"] == off and len(mine) <= 1, (name, step)
            assert all(r[1] >= 6 for r in mine), "after what keeps the fort alive"
            n += 1
    assert n >= 8, n
    beds = NS(action={"type": "start_project", "kind": "bedrooms", "rooms": 8, "ruler": True})
    import planner_grandplan as PG
    PG.offer({"grand_plan": {"step": "build"}}, None, [beds], [])
    assert "grand" not in beds.action, "the ruler's own place is his"


if __name__ == "__main__":
    finish()
