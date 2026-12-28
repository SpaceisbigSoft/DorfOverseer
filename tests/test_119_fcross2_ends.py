"""(0.119 round2 cross2) Read across the evening's joins of 28 Dec:

- the reserve's search went into the frames (ai-slices), and its report still looked for the search of its own: "searching" was never
  said again, so the reserve was not "coming" to the wells' rules and the bench's scene had no stage while it looked;
- a place found in the frames waits up to a day for the next call: the rock is looked at again before it is dug;
- the old stair being closed: its whole walk is due twice a day, and was walked at every look, for its tick was never kept.

    python tests/test_119_fcross2_ends.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name, *_a, **_k: (lambda f: f))
_finish, harness.finish = harness.finish, lambda *a, **k: None
import test_109_slices as SL  # noqa: E402
import test_110_water_reserve as T  # noqa: E402
import test_111_reserve_seal as S  # noqa: E402
import test_119_stairwall as ST  # noqa: E402
harness.test, harness.finish = _test, _finish
harness.RESULTS.clear()
from harness import finish, test  # noqa: E402

DAY = 1200


def searching():
    R, G, bed, _U, _ = T.rig(plan=False)
    R.SLICE = 0.0001
    Z = SL.slices(bed.lua, 0.004)
    bed.lua.execute(SL.GIVE, R, Z)
    r = S.step(R, bed)
    assert r.searching, dict(r)
    return R, G, bed, Z


@test("reserve: its report says it is searching while the frames look, and till the answer is fetched; not for ever, nor once it digs")
def _():
    from planner_lake_cistern import reserve_coming
    R, G, bed, Z = searching()
    assert R.report().searching is True and reserve_coming({"lake_cistern": dict(R.report())})
    while Z.frame():
        pass
    assert R.report().searching is True, "found, and not fetched yet"
    G.now += 15 * DAY
    assert R.report().searching is None, "nobody asks any more: no search"
    G.now -= 14 * DAY
    assert S.step(R, bed).ok and R.report().searching is None and R.report().stage == "dig"


@test("reserve: the place found in the frames was dug into before the next call: looked for anew, not dug")
def _():
    R, G, bed, Z = searching()
    while Z.frame():
        pass
    p = Z.HUNTS.lake_cistern.done[2]
    for where in ("room", "gallery"):
        c = {"x": p.x, "y": p.y, "z": p.zb or p.zr} if where == "room" else {"x": p.gallery[1].x, "y": p.gallery[1].y, "z": p.zw}
        R, G, bed, Z = searching()
        while Z.frame():
            pass
        G.set(c["x"], c["y"], c["z"], bed.lua.table_from({"shape": "FLOOR", "material": "STONE"}))
        G.now += DAY
        r = S.step(R, bed)
        assert not r.ok and r.searching, (where, dict(r))
        while Z.frame():
            pass
        r = S.step(R, bed)
        assert r.ok or r.error, dict(r)
        if r.ok:
            q = T.stat(R).plan
            assert (q.x, q.y, q.zw) != (p.x, p.y, p.zw) or where == "gallery", (where, q.x, q.y)


@test("the old stair: while its builder is awaited the whole walk is done twice a day, not at every look (the save gives a copy)")
def _():
    W = ST.fort()
    ST.hub(W)
    W.scan()
    W.lua.execute("""local W = ...
        local function copy(t) if type(t) ~= 'table' then return t end local o = {} for k, v in pairs(t) do o[k] = copy(v) end return o end
        local old, save = W.S.GAME.book, W.S.GAME.save
        W.S.GAME.book = function() return copy(old()) end
        W.S.GAME.save = function(d) return save(copy(d)) end
        W.walks = 0
        local find = W.S.GAME.folk
        W.S.GAME.folk = function() W.walks = W.walks + 1 return find() end""", W)
    assert ST.ask(W)["ok"] is True
    W.walks = 0
    W.go(2 * DAY)
    assert ST.op(W) == "down" and 3 <= W.walks <= 4, W.walks


finish()
