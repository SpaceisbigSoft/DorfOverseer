"""(0.118 water) What Codex and Gemini found in the whole part (wells, cisterns, thirst), mended.
    python tests/test_118_water_whole.py"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
import harness  # noqa: E402

_test, harness.test = harness.test, (lambda name: (lambda f: f))
import test_111_reserve_wells as R  # noqa: E402
import test_r1_g2 as G  # noqa: E402
import test_r33b_cistern_pull as P  # noqa: E402
import test_x1_thirst_way as X  # noqa: E402
harness.test = _test
from harness import finish, test  # noqa: E402

T = R.T


@test("a dwarf outside a sealed fort, the drink inside: its wall is not opened to them (either end's exposure is asked)")
def _():
    lua, env, w = X.map_fort(X.BYPASS)
    T_ = lua.table_from
    seen = []
    # the drink's side (x >= 6) closed, the dwarf's under the sky
    env.WAY_EXPOSURE = lambda seed, *a: (seen.append(seed.x), "the outside" if seed.x < 6 else None)[1]
    r = X.py(env.open_way(1, False))
    assert r["rejected"] and "outside" in r["error"] and not list(w.dug.values()), r
    env.WAY_EXPOSURE = lambda seed, *a: None
    r = X.py(env.open_way(1, False))
    assert r["ok"] and r["dug"] == 1, r
    env.WAY_EXPOSURE = lua.eval("function() return 'cut short', true end")
    assert X.py(env.open_way(1, False))["rejected"]
    del T_


@test("an ordinary well in the hall: never over the AI's own bucket cistern")
def _():
    T.W.reset()
    T.LUA.execute("local W = ...; W.set(70, 58, 71, {shape = 'FLOOR'}); W.set(70, 58, 70, {shape = 'EMPTY'}); "
                  "W.set(70, 58, 69, {shape = 'FLOOR', liquid = true, depth = 7})", T.W)
    R.zones()
    assert T.well(dry=True).ok
    R.zones((70, 58, 71))
    r = T.well(dry=True)
    assert not r.ok, (r.x, r.y)
    R.zones()


@test("a way marked to dig is the miners' for two days, and no try; a danger near passes, 'no way found' does not")
def _():
    m = G.Memory()
    row, cycle, state = G.row, G.cycle, G.state
    cycle(state([row(1, "no_path")]), m, {"join_levels": {"ok": True, "dead_ends": 0}})
    p, _n = cycle(state([row(1, "no_path")], tick=1900), m, {"thirst_way": {"ok": True, "dug": 12}})
    assert [x.action["type"] for x in p] == ["thirst_way"]
    for t in (2600, 3300, 4000):
        p, n = cycle(state([row(1, "no_path")], tick=t), m)
        assert not p and any("being opened" in x for x in n) and not any(x.startswith("[you] ") for x in n), (t, n)
    p, _n = cycle(state([row(1, "no_path")], tick=4400), m,
                  {"thirst_way": {"ok": False, "rejected": True, "error": "a danger is near x3 y3 z100"}})
    assert [x.action["type"] for x in p] == ["thirst_way"]
    p, _n = cycle(state([row(1, "no_path")], tick=5100), m,
                  {"thirst_way": {"ok": False, "rejected": True, "error": "no way to drink found on their level"}})
    assert [x.action["type"] for x in p] == ["thirst_way"]
    # drank, and thirsty again: the old answer is not this one's
    cycle(state([], tick=5800), m)
    cycle(state([row(1, "no_path")], tick=90000), m, {"join_levels": {"ok": True, "dead_ends": 0}})
    p, _n = cycle(state([row(1, "no_path")], tick=90700), m)
    assert [x.action["type"] for x in p] == ["thirst_way"]


@test("a get_up refused before anything was counted keeps the last count of carriers and buckets")
def _():
    m = G.Memory()
    prop = G.PT.Proposal("thirst", {"type": "thirst_patient", "unit_id": 5}, "x", 0)
    up = G.PT.Proposal("thirst", {"type": "thirst_patient", "unit_id": 5, "get_up": True}, "x", 0)
    G.PT.note_thirst(prop, {"ok": True, "missing": ["carriers", "buckets"], "carriers": 1, "carriers_free": 0, "buckets_free": 0}, m, 100)
    G.PT.note_thirst(up, {"ok": False, "rejected": True, "error": "get_up: not resting", "resting": False}, m, 700)
    last = G.PT._last(G.PT._book(m), "thirst_patient:5")
    assert last["missing"] == ["carriers", "buckets"] and last["carriers_free"] == 0 and last["get_up"] is True, last


@test("a lever job from before a restart that nobody ever does: paced from then on, and pulled in the end")
def _():
    m = P.Memory()
    asks, _n = P.run(30, m, pending=lambda i: True)
    assert asks and asks[0][0] > 0, asks
    assert any(p.action.get("shut") or p.action.get("instant") for _, p in asks), asks


@test("the first well takes the needs' own place when the building slots are full")
def _():
    import planner_wells as PW
    s = {"date": {"year": 250, "tick": 5000, "season": "summer"}, "dwarves": {"total": 20}, "settings": {}, "orders": [],
         "buildings": {"other": {}, "zones": {}, "workshops": {}},
         "projects": {"max_open": 2, "open": [{"id": 1, "kind": "bedrooms", "phase": "dig"}, {"id": 2, "kind": "dining", "phase": "dig"}]}}

    def ask():
        p, n = [], []
        PW._well_rule(s, P.Memory(), {}, P.CFG, p, n)
        return [x for x in p if x.action.get("type") == "place_well"], n
    p, n = ask()
    assert not p and any("free building slot" in x for x in n), (p, n)
    s["projects"]["need_slots_free"] = 1
    assert ask()[0], ask()


def cistern_rock():
    for x in range(42, 51):
        for y in range(55, 62):
            for z in (69, 70):
                T.W.set(x, y, z, T.LUA.table_from({"shape": "WALL"}))


@test("a chamber tile the game refuses: all taken back, no project, the old cisterns still filled")
def _():
    T.W.reset()
    cistern_rock()
    now = T.LUA.table_from({"year": 148, "tick": 100})
    act = T.LUA.table_from({"filled": True, "tiles": 3, "fill_first": True, "replace": True})
    T.LUA.execute("""local B = ...; STOPPED, REAL_QF, REAL_STOP = 0, B.quickfort_apply, B.filled_well_stop_old
        B.filled_well_stop_old = function() STOPPED = STOPPED + 1 return 1 end
        B.quickfort_apply = function(mode, cells, z, x, y, cmd, ...)
            if mode == 'dig' and cells[1].text == 'd2' and z == 70 and not cmd then return {} end
            return REAL_QF(mode, cells, z, x, y, cmd, ...) end""", T.B)
    try:
        r = T.B.place_well(act, now, False)
        assert not r.ok and "chamber" in r.error and T.LUA.eval("STOPPED") == 0, r.error
        assert len(T.B.load_projects().list) == 0 and T.designated_count() == 0
    finally:
        T.LUA.execute("local B = ...; B.quickfort_apply, B.filled_well_stop_old = REAL_QF, REAL_STOP", T.B)
    T.W.reset()
    cistern_rock()
    assert T.B.place_well(act, now, False).ok


@test("a gallery well's last channel, still rock: renewed; an ordinary well's rock top is not")
def _():
    T.W.reset()
    data = T.B.load_projects()
    base = {"id": 5, "kind": "well", "phase": "dig", "dig_done": "open", "z": 71}
    L = T.LUA.table_from
    T.W.set(70, 58, 71, L({"shape": "WALL"}))
    for gallery, ok in ((None, False), (L([L({"x": 69, "y": 58})]), True)):
        p = L(dict(base, stair=L({"x": 70, "y": 58}), anchor=L({"x": 70, "y": 58}), **({"gallery": gallery} if gallery else {})))
        data.list = L([p])
        T.B.save_projects(data)
        r = T.B.renew_well_dig(5, 2, True)
        assert bool(r.ok) is ok, (ok, r.error)
    T.W.reset()


if __name__ == "__main__":
    finish()
