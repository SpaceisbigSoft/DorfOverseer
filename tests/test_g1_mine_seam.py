"""G1 mine and inner-bridge seam in the shared game registry."""
from __future__ import annotations

import json
import sys
from types import SimpleNamespace

from harness import finish, test
from inner_world import HOME, ROOT, SITE, Inner

sys.path.insert(0, str(ROOT / "brain"))
import planner_inner_bridge as planner  # noqa: E402
from planner_core import Memory, PLANNER_CONFIG, TICKS_PER_DAY  # noqa: E402

HALL = {**SITE, "who": "neck", "home": "near"}
MINE = {**SITE, "who": "mine", "y": 51, "half": 0, "home": "near"}
SOUTH = {**HALL, "x": 40, "y": 60, "dx": 0, "dy": 1}


def tiles(w, site, row):
    span = w.W.IP.span(w.lt(site))
    return {(p.x, p.y, p.z) for p in span[row].values()}


def exit_open(w):
    home, edge = w.group(*HOME), w.group(0, 50, 100)
    return home != 0 and home == edge


def claim_in_order(first, second):
    w = Inner()
    assert tiles(w, first, "tiles") & tiles(w, second, "tiles") == {(48, 51, 100)}
    assert (first["x"], first["y"]) != (second["x"], second["y"])
    claimed = w.do("ask", first)
    assert claimed["ok"]
    w.reload()
    before = w.record()
    kept = set(w.W.kept.keys())
    assert kept == {",".join(map(str, p)) for p in tiles(w, first, "ends")}
    assert exit_open(w)
    replies = [w.do("ask", second, dry) for dry in (True, False)]
    assert all(not r["ok"] and r.get("rejected") for r in replies), (first, second, replies)
    assert w.record() == before and set(w.W.kept.keys()) == kept
    assert w.W.pulls == 0 and not list(w.W.bld.values())
    assert exit_open(w)


@test("G1 mine seam: a pending mine span excludes a different-center hall claim after reload")
def _():
    claim_in_order(MINE, HALL)


@test("G1 mine seam: a pending hall span excludes a different-center mine claim after reload")
def _():
    claim_in_order(HALL, MINE)


def two_halls():
    w = Inner()
    w.W.set(39, 41, 58, 70, 100, "FLOOR")
    w.W.set(35, 45, 71, 77, 100, "FLOOR")
    w.W.changed()
    return w


def finish_search(w, dry):
    for _ in range(24):
        result = w.do("search", dry)
        if not result.get("searching"):
            return result
    raise AssertionError(result)


def geometry(w, bridge_id):
    row = next(row for row in w.record()["list"] if row["id"] == bridge_id)
    return row["site"]["x"], row["site"]["y"], row["site"]["z"]


def two_cuts():
    w = two_halls()
    # The two recorded runs each contribute one candidate to the search.
    runs = [
        {"id": 1, "ox": 6, "oy": 0, "dx": 1, "dy": 0, "len": 2, "half": 1},
        {"id": 2, "ox": 0, "oy": 8, "dx": 0, "dy": 1, "len": 2, "half": 1},
    ]
    w.W.floors = w.lt([{"id": 1, "z": 100, "stair": {"x": 40, "y": 50}, "runs": runs}])
    return w


@test("G1 mine seam: hall search takes an equally good legal fallback around a mine span")
def _():
    w = two_cuts()
    scores = w.lua.eval("""
        function(w, east, south)
            local g = w.IG.GAME
            local ctx = {count=g.count, flood=g.flood}
            return w.IP.judge(ctx, east, {}).score, w.IP.judge(ctx, south, {}).score
        end
    """)(w.W, w.lt(HALL), w.lt(SOUTH))
    assert scores[0] is not None and scores[0] == scores[1], scores
    # A dry search reports the same next ID repeatedly and books no ground.
    before = w.record()
    options = [finish_search(w, True) for _ in range(2)]
    assert options[0] == options[1] and options[0]["ok"] and w.record() == before
    unclaimed = finish_search(w, False)
    assert unclaimed["ok"] and geometry(w, unclaimed["id"]) == (48, 50, 100), unclaimed
    assert w.do("cancel", unclaimed["id"])["ok"]

    mine = w.do("ask", MINE)["id"]
    w.reload()
    before = w.record()
    dry = finish_search(w, True)
    assert dry["ok"] and w.record() == before
    result = finish_search(w, False)
    assert result["ok"] and result["id"] == dry["id"], result
    assert geometry(w, mine) == (48, 51, 100)
    assert geometry(w, result["id"]) == (40, 60, 100), w.record()
    south_tiles = tiles(w, SOUTH, "tiles")
    assert south_tiles.isdisjoint(tiles(w, MINE, "tiles"))
    for stage in ("site", "build", "build"):
        reply = w.do("step", result["id"], {"gates": 3})
        assert reply["ok"] and reply["stage"] == stage, reply
        w.W.work()
        assert exit_open(w)
    bridge, lever = sorted(w.W.bld.values(), key=lambda b: b.id)
    assert {(x, bridge.y, bridge.z) for x in range(bridge.x, bridge.x + bridge.w)} == south_tiles
    assert all(w.W.raw(*p).shape == "WALL" for p in tiles(w, SOUTH, "ends"))
    assert w.group(lever.x, lever.y, lever.z) == w.group(*HOME)
    assert w.row(mine)["state"] == "asked" and w.W.pulls == 0


@test("G1 mine seam: an overlapping first site does not discard the rest of its hall run")
def _():
    w = Inner()
    runs = [{"id": 1, "ox": 6, "oy": 0, "dx": 1, "dy": 0, "len": 17, "half": 1}]
    w.W.floors = w.lt([{"id": 1, "z": 100, "stair": {"x": 40, "y": 50}, "runs": runs}])
    mine = w.do("ask", MINE)["id"]
    w.reload()
    found = finish_search(w, False)
    assert found["ok"], found
    assert geometry(w, found["id"]) == (49, 50, 100), w.record()
    assert geometry(w, mine) == (48, 51, 100) and exit_open(w)


@test("G1 mine seam: a mine staking the best site between search slices leaves the other hall option")
def _():
    w = two_cuts()
    first = w.do("search", False)
    assert first.get("searching") and first.get("left") == 1, first
    mine = w.do("ask", MINE)
    assert mine["ok"]
    found = finish_search(w, False)
    assert found["ok"], found
    assert geometry(w, found["id"]) == (40, 60, 100), w.record()
    assert geometry(w, mine["id"]) == (48, 51, 100) and exit_open(w)


@test("G1 mine seam: a hall link waits for an intersecting mine claim to be released")
def _():
    w = Inner()
    link = {"id": 3, "a": 1, "b": 2, "wide": 2, "bridge": True, "state": "open",
            "tiles": [[x, y] for y in range(2, 7) for x in (10, 11)]}
    floor = {"id": 1, "z": 100, "stair": {"x": 45, "y": 50}, "links": [link]}
    hall = w.ready(who="neck", floor=1, run=1)
    w.W.set(55, 56, 52, 56, 100, "FLOOR")
    w.W.set(42, 58, 57, 59, 100, "FLOOR")
    w.W.changed()
    w.W.floors = w.lt([floor])
    site = dict(w.W.IP.hall_links(w.lt(floor), 1)[1].site)
    other, = tiles(w, site, "tiles") - {(site["x"], site["y"], site["z"])}
    mine = w.do("ask", {**MINE, **dict(zip(("x", "y", "z"), other))})["id"]
    w.reload()
    assert w.row(hall)["round"] is True
    before = w.record()
    assert w.do("report")["links"] == 0
    for dry in (True, False):
        assert w.do("ask_links", dry).get("nothing_to_do")
        assert w.record() == before and exit_open(w)

    assert w.do("cancel", mine)["ok"]
    assert w.do("report")["links"] == 1
    before = w.record()
    expected = w.do("ask_links", True)
    assert expected["ok"] and w.record() == before
    linked = w.do("ask_links", False)
    assert linked["ok"] and linked["id"] == expected["id"]
    assert w.row(hall)["set"] == w.row(linked["id"])["set"] == "hall:1:1"
    assert exit_open(w)


def planner_state(w):
    return {
        "dwarves": {"total": 60, "in_squads": 0},
        "settings": {},
        "stocks": {"food": 900, "drink": 900, "mechanisms_free": w.W.mech},
        "civ_alert": False,
        "others_on_map": {"threats": [], "threats_that_can_reach_dwarves": 0},
        "entrances": {"free_mechanisms": w.W.mech,
                      "entrances": [{"id": 1800, "kind": "surface", "bridges_unworked": [1801]}]},
        "inner_bridges": w.do("report"),
    }


def proposed(s, ctx):
    proposals, notes = [], []
    planner.rule(s, ctx, proposals, notes)
    return [p.action for p in proposals], notes


def build_to_link(w, site):
    bridge = w.do("ask", site)["id"]
    for stage in ("site", "build", "build"):
        result = w.do("step", bridge, {"gates": 3})
        assert result["ok"] and result["stage"] == stage, result
        w.W.work()
        assert exit_open(w)
    assert w.row(bridge)["stage"] == "link"
    return bridge


@test("G1 mine seam: eight seasons around the shared mechanism threshold keep bridge order")
def _():
    w = two_halls()
    mine = build_to_link(w, {**HALL, "who": "mine"})
    hall = build_to_link(w, SOUTH)
    ctx = SimpleNamespace(cfg={**PLANNER_CONFIG, **planner.CONFIG}, citizens=60, now=w.W.tick,
                          memory=Memory(), traits={"fortification": 70})
    jobs = []
    trace = []
    for season in range(8):
        if season == 4:
            w.reload()
            ctx.memory = Memory.from_dict(json.loads(json.dumps(ctx.memory.to_dict())))
            assert w.do("state", mine) == "ready" and w.do("state", hall) == "building"
        pending = 2 - len(jobs)
        # Gate lever and link cost three, then two per unfinished inner link.
        threshold = 3 + 2 * pending
        free = round(threshold * (0.8 if season % 2 == 0 else 1.2))
        w.W.mech = free
        ctx.now = w.W.tick
        actions, notes = proposed(planner_state(w), ctx)
        trace.append((threshold, free, [a.get("id") for a in actions], notes))
        for a in actions:
            assert a["op"] == "step" and a["gates"] == 3, trace
            id = a["id"]
            if season == 1:
                # A gate job claims supplies between the report and the step.
                w.W.mech = 4
                before = w.record()
                result = w.do("step", id, {"gates": a["gates"]})
                assert not result["ok"] and result.get("waiting"), result
                assert w.W.linking is None and w.record() == before
                continue
            result = w.do("step", id, {"gates": a["gates"]})
            assert result["ok"] and result["stage"] == "link", (trace, result)
            jobs.append(id)
            w.W.work()
            assert w.do("step", id, {"gates": a["gates"]})["stage"] == "test"
            w.pass_(150)
            assert w.do("state", id) == "ready"
        assert exit_open(w)
        w.W.tick += 84 * TICKS_PER_DAY
    assert [row[2] for row in trace] == [[], [mine], [], [mine], [], [hall], [], []], trace
    assert jobs == [mine, hall]
    assert [w.row(id)["moves"] for id in jobs] == [2, 2]
    assert w.W.IW.LOOK_ERROR is None


@test("G1 mine seam: a missing report or a disabled bridge switch leaves both pending claims alone")
def _():
    w = two_halls()
    w.do("ask", {**HALL, "who": "mine"})
    w.do("ask", SOUTH)
    ctx = SimpleNamespace(cfg={**PLANNER_CONFIG, **planner.CONFIG}, citizens=60, now=w.W.tick,
                          memory=Memory(), traits={"fortification": 70})
    before = w.record()
    missing = planner_state(w)
    del missing["inner_bridges"]
    assert proposed(missing, ctx) == ([], []) and w.record() == before
    w.do("set_switches", {"on": False, "raise": False})
    w.reload()
    assert proposed(planner_state(w), ctx) == ([], [])
    refused = w.do("step", before["list"][0]["id"])
    assert not refused["ok"] and "switched off" in refused["error"], refused
    assert w.record()["list"] == before["list"]
    assert w.W.pulls == 0 and exit_open(w)


if __name__ == "__main__":
    finish()
