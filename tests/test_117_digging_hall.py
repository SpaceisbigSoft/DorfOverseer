"""(0.117) The hall other levels hang on keeps its digging: smoothing never lands on rock still to be dug
(ai-builder undug_unsmoothed), and marks lost there are put back (ai-builder-floors-keep hall_lost).

The Hermit hold of 26 Dec: a bedrooms level cut short on day 49 was smoothed 13 seconds later, over the next row of its
floor's hall. Quickfort takes the dig job off a tile it marks to be smoothed. Three levels behind that row, 469 tiles,
stood in nobody's reach for 57, 61 and 126 days.

    python tests/test_117_digging_hall.py
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, have_lua, make_test, skip  # noqa: E402

E = None
if have_lua():
    import test_b16_floors_end_to_end as E  # noqa: E402  (the real floor modules on test_builder's fake fort)
    LUA, B, W = E.LUA, E.B, E.W
    LUA.execute("""
      df = df or {}
      df.job_type = df.job_type or {}
      df.job_type.Dig, df.job_type[3] = 3, 'Dig'
      df.job_type.SmoothWall, df.job_type[70] = 70, 'SmoothWall'
    """)
    # as Quickfort does (internal/quickfort/dig.lua): the job on a tile is taken off before the tile is marked
    LUA.execute("""local W, qf = ..., reqscript('quickfort')
      local run = qf.apply_blueprint
      qf.apply_blueprint = function(p)
        if p.mode == 'dig' and not p.dry_run then
          for z, grid in pairs(p.data) do for y, row in pairs(grid) do for x in pairs(row) do
            W.jobs[(x + p.pos.x) .. ',' .. (y + p.pos.y) .. ',' .. (z + p.pos.z)] = nil
          end end end
        end
        return run(p)
      end""", W)


def _reset():
    if E is None:
        skip("needs the lupa package (pip install lupa)")
    E._reset()


test = make_test(before=_reset)
HINT = {"elevs": [63], "tag": "homes", "dirs": ["east"]}


def job(x, y, z, kind=3):
    W.jobs[f"{x},{y},{z}"] = LUA.table_from({"job_type": kind, "pos": LUA.table_from({"x": x, "y": y, "z": z})})


def two_levels():
    """A bedrooms level, all dug but its hall's last two columns; the first of them with jobs, as DF makes them
    where a dwarf can stand. Behind it a second level."""
    r1 = E.start(kind="bedrooms", rooms=4, room_size=3, floor=dict(HINT))
    first = {(t[0], t[1]) for t in E.proj_links(E.project(r1.project_id))}
    E.dig_all()
    r2 = E.start(kind="bedrooms", rooms=4, room_size=3, floor=dict(HINT))
    assert r1.ok and r2.ok, (r1.error, r2.error)
    far = max(x for x, _ in first)
    near, last = ({t for t in first if t[0] == far - k} for k in (1, 0))
    for x, y in near | last:
        W.set(x, y, 63, LUA.table_from({"shape": "WALL", "designated": (x, y) in last}))
    for x, y in near:
        job(x, y, 63)
    E.project(r1.project_id).phase = "done"            # (cut short: it waits for its hall no more)
    return r1.project_id, r2.project_id, near, last


@test("smoothing leaves rock with a dig job or a dig mark alone, and still smooths the wall beside it")
def _():
    W.set(90, 90, 63, LUA.table_from({"designated": True}))
    job(91, 90, 63)
    job(92, 90, 63, 70)
    cells = E.tbl([{"x": x, "y": 90, "text": "s"} for x in (90, 91, 92, 93)])
    s = B.quickfort_apply("dig", cells, 63, 0, 0)
    assert s.dig_designated.value == 2, s.dig_designated.value
    assert W.jobs["91,90,63"] is not None, "the dig job is off the list"
    assert not W.get(90, 90, 63).smoothing and W.get(92, 90, 63).smoothing and W.get(93, 90, 63).smoothing
    one = E.tbl([{"x": 91, "y": 90, "text": "e"}])
    assert B.quickfort_apply("dig", one, 63, 0, 0).dig_designated.value == 0
    # digging itself is not held up by it
    assert B.quickfort_apply("dig", E.tbl([{"x": 90, "y": 90, "text": "d1"}]), 63, 0, 0).dig_designated.value == 1


@test("a hall row that lost its marks between the stair and a level nobody can start on: counted, put back three times at most")
def _():
    _a, b, near, last = two_levels()
    p = E.project(b)
    d = B.dig_progress(p)
    assert d.dug == 0 and d.redig_due is None, dict(d)        # (its marks and jobs stand)
    for x, y in near:
        W.jobs[f"{x},{y},63"] = None
        W.get(x, y, 63).smoothing = True
    assert B.dig_progress(p).redig_due == 3, B.dig_progress(p).redig_due
    for n in range(4):
        r = B.redig_projects()
        assert bool(r.ok) is (n < 3), (n, dict(r))
        assert all(bool(W.get(x, y, 63).designated) is (n < 3) for x, y in near), n
        for x, y in near:
            W.get(x, y, 63).designated = False
    assert B.dig_progress(E.project(b)).redig_due is None


@test("not put back: wet rock, a hall no live level hangs on, a level somebody can dig at already")
def _():
    _a, b, near, last = two_levels()
    for x, y in near:
        W.jobs[f"{x},{y},63"] = None
    x, y = sorted(near)[0]
    W.get(x, y, 63).aquifer = True
    assert B.dig_progress(E.project(b)).redig_due == 1      # (117b: the tile beside it is damp: DF calls that digging off too)
    W.get(x, y, 63).aquifer = False
    t = sorted(E.proj_tiles(E.project(b)))[0]
    job(t[0], t[1], 63)
    assert B.dig_progress(E.project(b)).redig_due is None, "a job of its own waits: the way is open"


if __name__ == "__main__":
    sys.exit(finish())
