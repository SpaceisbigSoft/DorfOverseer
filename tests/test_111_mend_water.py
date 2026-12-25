"""(0.111, the outside reader's list on water) The reserve: a gate on its way shut is not pulled again, no stair opened over a
wall's tile too wet to build on, its way down closed when it is switched off half way, a dry one with no gate closed for good
under "never", its placed well's parts ordered when buildingplan's list can't tell; a magma glass furnace is one.
    python tests/test_111_mend_water.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_111_reserve_seal as X  # noqa: E402
harness.test = _test
from harness import finish, test  # noqa: E402

T, P, world, ROW = X.T, X.P, X.world, X.ROW


def full():
    R, G, bed, U, p = X.rig()
    X.on(R, G, bed, "filling")
    X.fill(R, G, bed, p)
    G.water(p)
    return R, G, bed, U, p


def close(R, bed, **o):
    return R.step(bed.lua.table_from({"close": True, **o}))


def asked_off(R):
    """What the brain asks when the reserve is switched off, of the game's own row."""
    r = R.report()
    return X.rule(world({k: r[k] for k in ("stage", "gate", "depth", "off", "seal")}), on=False)[0]


@test("(1, was right already) a gate on its way shut is pulled by nobody again: not by a beat, a step or a close")
def _():
    R, G, bed, U, p = X.rig()
    X.on(R, G, bed, "filling")
    G.danger = "a beast"
    T.gate(G, p).closing = True
    n = len(G.pulls)
    for _i in range(3):
        G.beat()
        X.step(R, bed)
        close(R, bed)
    T.stat(R).stage = "drain"
    X.step(R, bed)
    assert len(G.pulls) == n


@test("(4) 2/7 on the wall's own tile after the 14 days: the stair stays shut, the game would take no wall there; 1/7: it goes on")
def _():
    R, G, bed, U, p = full()
    seal = lambda v: G.set(p.seal.x, p.seal.y, p.zr, bed.lua.table_from({"liquid": True, "depth": v}))  # noqa: E731
    G.now += 20 * 1200
    seal(2)
    assert X.step(R, bed).wet == 2 and T.stat(R).stage == "drain" and X.at(bed, p.stair, p.zw).shape == "FLOOR"
    seal(1)
    X.step(R, bed)
    assert T.stat(R).stage == "down"


@test("(6) switched off with the way down open: masons called off, whoever is below comes up, the stair is closed; then nothing; "
      "on again it goes on")
def _():
    for at in ("down", "wall", "unwall"):
        R, G, bed, U, p = full()
        X.orders_back(R, G, bed)
        X.on(R, G, bed, "done" if at == "unwall" else at)
        if at == "unwall":
            G.room(p, 3)
            X.on(R, G, bed, at)
        X.step(R, bed)                                  # the masons have their order
        before = T.stat(R).stage, len(list(G.removed.values())), T.stat(R).off
        close(R, bed, dry_run=True)
        assert before == (T.stat(R).stage, len(list(G.removed.values())), T.stat(R).off), at
        G.units[1] = bed.lua.table_from({"x": p.stair.x, "y": p.stair.y, "z": p.zr})
        pulls = len(G.pulls)
        close(R, bed)
        assert T.stat(R).stage == "floor" and not list(G.removed.values()), at
        if at != "down":
            close(R, bed)
            G.work()
            assert X.at(bed, p.stair, p.zw).shape == "STAIR_DOWN", "not over somebody's head"
        G.units[1] = None
        for _i in range(12):
            if not asked_off(R):
                break
            close(R, bed)
            G.work()
        assert T.stat(R).stage == ("done" if at == "unwall" else "drain"), (at, T.stat(R).stage)
        assert X.at(bed, p.stair, p.zw).shape == "FLOOR" and T.gate(G, p).closed and len(G.pulls) == pulls
        assert R.report().off is True
        if at != "unwall":
            X.on(R, G, bed, "done")
            assert R.report().sealed and not R.report().off


@test("(6) switched off while the shaft of a well given up is being closed: closed to the end")
def _():
    R, G, bed, U, p = full()
    G.blds[f"{p.gate.x},{p.gate.y},{p.zr}"] = None
    X.step(R, bed)
    assert T.stat(R).stage == "capping"
    for _i in range(6):
        if not asked_off(R):
            break
        close(R, bed)
        G.work()
    assert T.stat(R).stage == "capped" and bed.W.peek(p.x, p.y, p.zw).shape == "FLOOR"


@test("(6) the brain: a dry reserve's first floor, a full one's last steps with its stair closed: no word when switched off")
def _():
    off = lambda **k: X.rule(world({**ROW, **k}), on=False)[0]  # noqa: E731
    assert off(stage="floor") and off(stage="wall") == [{"type": "lake_cistern", "close": True}]
    assert not off(stage="floor", depth=None) and not off(stage="drain") and not off(stage="done") and not off(stage="capped")


@test("(5) walled up, its gate gone and run dry, the Rules never open a cavern: still stepped on, to be closed for good")
def _():
    row = {**ROW, "stage": "done", "sealed": True, "cavern": "Cavern2", "lake_z": 115}
    never = lambda **k: X.rule(world({**row, **k}, rule="never", found=False))[0]  # noqa: E731
    assert never(gate="none", depth=1) == [{"type": "lake_cistern", "seal": True}]
    assert not never(gate="none", depth=3) and not never(gate="shut", depth=1)


@test("(2) the placed well's parts: by the stock when buildingplan's list is cut short or the switch is off; a whole list: by it")
def _():
    from planner import PLANNER_CONFIG, Memory

    def recipes(planned, **cfg):
        s = world({"stage": "well", "cavern": "Cavern1", "gate": "shut", "seal": True, "well_placed": True}, planned=planned)
        s.update(orders=[], buildings={"workshops": {"Masons": 1, "Mechanics": 1, "Carpenters": 1, "Clothiers": 1}},
                 supplies={"buckets": 0, "ropes": 0}, stocks={"mechanisms": 5, "blocks": 3, "wood": 9, "cloth": 3})
        p = []
        old = {k: PLANNER_CONFIG[k] for k in cfg}
        PLANNER_CONFIG.update(cfg)
        try:
            P.reserve_rule(s, T.SimpleNamespace(cfg={**PLANNER_CONFIG, "water_reserve_on": True}, memory=Memory()), p, [])
        finally:
            PLANNER_CONFIG.update(old)
        return {x.action["recipe"] for x in p if x.rule == "water_reserve_parts"}
    assert recipes({"n": 40, "list": []}) == {"wooden_bucket", "cloth_rope"}
    assert recipes({"n": 0, "list": []}, water_well_parts_on=False) == {"wooden_bucket", "cloth_rope"}
    assert recipes({"n": 0, "list": []}) == set()
    assert recipes({"n": 1, "list": [{"kind": "Well", "items": [{"want": "1 Bucket"}]}]}) == {"wooden_bucket"}


@test("(3, was right already) a magma glass furnace alone is a glass furnace")
def _():
    from planner_core import _has_shop
    assert _has_shop({"furnaces": {"MagmaGlassFurnace": 1}}, "GlassFurnace")


@test("(between branches) the reserve's ground, landing and wall's tile too, is a work of the AI's; its search keeps its well room and gallery "
      "off another work's ground")
def _():
    R, G, bed, U, p = X.rig()
    src = (ROOT / "lua" / "ai-feat-works_finish.lua").read_text(encoding="utf-8")
    src = src[src.index("SOURCES = {"):src.index("HAD = HAD or nil")]
    got = bed.lua.execute("""local src, L = ...
      local out = {}
      local env = setmetatable({reqscript = function() return L end, key = function(x, y, z) return x .. ',' .. y .. ',' .. z end}, {__index = _G})
      env.put = function(o, id, c) o[env.key(c.x, c.y, c.z)] = id end
      load(src, 'works', 't', env)()
      env.SOURCES.lake_cistern(out)
      return out""", src, R)
    for c in [p.seal, *p.land.values(), p]:
        assert got[f"{c.x},{c.y},{p.zr}"] == "lake_cistern", (c.x, c.y)
    R, G, bed, U, _ = T.rig(plan=False)
    bed.lua.execute("""local B, p = ...
      B.add_work_boxes = function(l) table.insert(l, {x1 = p.x, y1 = p.y, x2 = p.x, y2 = p.y, z = p.zw}) return l end""", bed.B, p)
    R.SEAL = True
    q = R.find_place()
    q = q[0] if isinstance(q, tuple) else q
    assert q is None or (q.x, q.y, q.zw) != (p.x, p.y, p.zw)


if __name__ == "__main__":
    finish()
