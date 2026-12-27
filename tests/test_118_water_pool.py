"""(0.118 water) The first winter's cistern let full from a small surface pool (water_pool_cistern_on, on trial), and no
second bucket cistern (water_bucket_once_on). Seven new forts of 26 Dec 2026: none of ten bucket cisterns stayed over 3/7,
beside a pool of 85 tiles, all 7/7, refused in three of the seven as "too small (it dries up and freezes)".
    python tests/test_118_water_pool.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
_make, harness.make_test = harness.make_test, (lambda **k: (lambda name: (lambda f: f)))
_finish, harness.finish = harness.finish, (lambda *a: None)      # test_1072_water ends itself on import
import test_1072_water as D  # noqa: E402
import test_r2_h1 as T  # noqa: E402
harness.test, harness.make_test, harness.finish = _test, _make, _finish
from harness import finish, test  # noqa: E402

POOL = r"""
local W, depth, wide = ...
for y = 0, 119 do for x = 104, 107 do W.set(x, y, 81, {shape = 'WALL', material = 'STONE'}); W.set(x, y, 82, {shape = 'EMPTY', material = 'AIR', outside = true}) end end
for y = 52, 68 do for x = 88, 87 + wide do
  W.set(x, y, 81, {shape = 'FLOOR', material = 'POOL', liquid = true, depth = depth, outside = true, stagnant = true})
  W.set(x, y, 82, {shape = 'EMPTY', material = 'AIR', outside = true})
end end
FAKEW.waters = {}
FAKEW.bodies = {{kind = 'surface', tiles = 17 * wide, z1 = 81, z2 = 81, stagnant_share = 100, salt_share = 0,
                 nearest = {x = 88, y = 60, z = 81, d = 20}}}
"""


def plan(pool, depth=7, wide=5):
    T.river_fort()
    T.BL.execute(POOL, T.BW, depth, wide)
    T.B.CISTERN_POOL = pool
    try:
        p, why = T.plan_of(T.B.plan_cistern(1, 6, T.BL.table_from({"seconds": 600})))
        return p, why, (T.B.cistern_plan_valid(p) if p else None)
    finally:
        T.B.CISTERN_POOL = False


@test("the pool of 85 tiles at 7/7: refused as too small before; it fills a cistern now, sealed and sound")
def _():
    p, why, _v = plan(False)
    assert p is None and "too small" in why, why
    p, why, valid = plan(True)
    assert p and p.source == "surface pool" and p.extent == 85 and valid is True, (why, valid)
    assert T.B.cistern_sealed(p) is True
    assert (85 * 7) / (85 + 25 + p.tunnel + p.rise) >= 4.3
    # switched off again: the plan kept in the save is no plan
    ok, why = T.B.cistern_plan_valid(p)
    assert ok is False and "no longer holds" in why


@test("half dry, or smaller: it could not fill the room, so it is refused as before")
def _():
    for kw in ({"depth": 4}, {"wide": 2}):
        p, why, _v = plan(True, **kw)
        assert p is None and "too small" in why, (kw, why)


@test("a plan fed on its own level: water come over its pool since makes it no plan")
def _():
    p, _w, valid = plan(True)
    assert valid is True
    p.shaft = None
    T.B.CISTERN_POOL = True
    try:
        T.BL.execute("local W, x, y, z = ...; W.set(x, y, z + 1, {shape = 'FLOOR', material = 'POOL', liquid = true, depth = 3, outside = true})",
                     T.BW, p.water.x, p.water.y, p.intake_z)
        ok, why = T.B.cistern_plan_valid(p)
    finally:
        T.B.CISTERN_POOL = False
    assert ok is False and "goes on up a level" in why, why


ON = {**D.CFG, "water_pool_cistern_on": True}
PLAN = {"elevation": 40, "source": "surface pool", "tunnel": 21, "v": 2}


def young(cistern, **frost):
    s = D.on(D.fixture("a_250_autumn"), "spring", "Slate", 40000, 6)
    s["projects"]["open"] = []
    s["water"]["cistern"] = cistern
    s["water"].pop("cistern_status", None)
    s["env_hazards"]["frost"].update(frost)
    return s


@test("the brain: a small fort with a plan asks for that cistern, not for a bucket's; off as shipped, as before")
def _():
    p, n = D.winter(young(PLAN), cfg=ON)
    st = D.by(p, "cistern_step")
    assert st and st[0].action["pool"] is True and not D.by(p, "place_well"), ([x.action for x in p], n)
    p, n = D.winter(young(PLAN))
    assert D.by(p, "place_well") and not D.by(p, "cistern_step"), [x.action for x in p]
    # no site: the bucket one, as before; not surveyed yet: waited for
    assert D.by(D.winter(young({"none": True, "why": "x"}), cfg=ON)[0], "place_well")
    p, n = D.winter(young({}), cfg=ON)
    assert not p and "survey first" in n[0], (p, n)


@test("the brain: one that is filling does not hold it back; a threat does")
def _():
    s = young(PLAN)
    s["projects"]["open"] = [D.filling(2)]
    assert D.by(D.winter(s, cfg=ON)[0], "cistern_step") and not D.by(D.winter(s)[0], "cistern_step")
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 1
    assert not D.by(D.winter(s, cfg=ON)[0], "cistern_step")
    s["others_on_map"]["threats_that_can_reach_dwarves"] = 0
    # in the ice it is the last resort it was before, behind the cavern well
    late = D.by(D.winter(D.on(s, "winter", "Moonstone", 310000, -3), cfg=ON)[0], "cistern_step")
    assert all("no cavern well" in x.reason for x in late), [x.reason for x in late]


@test("a small bucket cistern that had its weeks and never filled: no second one (three forts dug one in vain)")
def _():
    def second(cfg):
        s, m = D.on(D.fixture("b2_251_spring"), "spring", "Slate", 40000, 16), D.Memory()
        s["projects"]["open"] = [D.filling(2)]
        D.winter(s, m, cfg)
        s["projects"]["open"] = []
        D.winter(s, m, cfg)
        s["date"]["tick"] += 22 * D.TICKS_PER_DAY
        return [x for x in D.by(D.winter(s, m, cfg)[0], "place_well") if x.action.get("filled")]
    assert second(dict(D.CFG, water_bucket_once_on=False)) and not second(D.CFG)


@test("the switches: the pool on trial, its field sent by the survey and the steps, and taken back when not sent")
def _():
    import switches_off
    from planner_wells_caverns import brook_arg
    assert D.CFG["water_pool_cistern_on"] is False and "water_pool_cistern_on" in switches_off.TRIAL
    assert brook_arg(D.CFG) == {} and brook_arg(ON) == {"pool": True}
    assert "B.CISTERN_POOL = a.brook == true, a.pool == true" in (ROOT / "lua/ai-bridge-actions-trade.lua").read_text()


if __name__ == "__main__":
    finish()
