"""(0.118 9.2, 3.5) A larger home that stands: nobody came for the bed that was to go (the eighth game: 40 days at the
first stage, 22 of them in peace). After a week its jobs go before others; the note and the 28 days count it as a work.

    python tests/test_118_floors_home.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import test_110_halls_mansions as H  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

DAY = H.DAY


def begun():
    lua, W, E = H.world()
    W.first = lua.table()
    E.GAME.first = lua.eval("""function(W) return function(jobs)
        for _, j in ipairs(jobs) do table.insert(W.first, j) end return {first = #jobs, waiting = 0} end end""")(W)
    assert E.begin(lua.table()).ok
    return lua, W, E


@test("the wall is dug and the bed still stands: after seven days its job is put first, again after three, no sooner; then the home goes on")
def _():
    lua, W, E = begun()
    n = W.sites[E.KEY].now
    W.floor[f"{n.wall.x},{n.wall.y},5"] = True                  # (the miner came, the hauler did not)
    W.tick += 6 * DAY
    assert E.section().now.slow is None and not E.step(lua.table()).ok and not len(W.first)
    W.tick += DAY
    x = E.section().now
    assert x.slow is True and not x.ready and "second bed" in x.waits
    assert not E.step(lua.eval("{dry_run = true}")).ok and not len(W.first)
    r = E.step(lua.table())
    assert r.ok and r.hurried == 1 and r.stage is None and len(W.first) == 1, dict(r)
    assert E.section().now.slow is None and E.step(lua.table()).waiting and len(W.first) == 1
    W.tick += 3 * DAY
    assert E.section().now.slow is True and E.step(lua.table()).ok and len(W.first) == 2
    W.work()
    r = E.step(lua.table())
    assert r.stage == "wall" and W.sites[E.KEY].now.hurried is None and W.sites[E.KEY].now.stage == "door"


@test("nothing to put first (no job on it, or the wall tile alone is waited for): it waits as before")
def _():
    lua, W, E = begun()
    n = W.sites[E.KEY].now
    W.b[f"{n.bed.x},{n.bed.y},5"].jobs = lua.table()
    W.tick += 10 * DAY
    assert E.section().now.slow is None and E.step(lua.table()).waiting


@test("the brain asks for it, never in an alarm; the class is in the ledger of what goes first")
def _():
    now = {"name": "Urist", "stage": "wall", "days": 8, "waits": "the second bed is still to be taken down", "slow": True}
    s = H.state(mansions={"list": [], "now": now})
    assert H.asked(s, Memory()) == [{"type": "mansion_step"}]
    assert H.asked(dict(s, civ_alert=True), Memory()) == []
    assert "    mansion = {rank = 8" in (ROOT / "lua" / "ai-feat-donow.lua").read_text(encoding="utf-8")


@test("it is one of the works: its days are counted from the last stage, and 28 of them are told")
def _():
    from features import f_works_finish as F
    cfg = {**PLANNER_CONFIG, **F.CONFIG}
    now = {"name": "Urist", "stage": "wall", "waits": "the second bed is still to be taken down"}
    ext, s = {}, H.state(mansions={"list": [], "now": now})
    t = 253 * H.YEAR
    F.follow(s, ext, t, cfg)
    row = next(r for r in F.follow(s, ext, t + 29 * DAY, cfg) if r["id"] == "mansion")
    assert row["days"] == 29 and "second bed" in F.line(row), row
    from effects import dig_works
    assert dig_works.standing(s) == 1
    told = F.journal(dict(s, date=None), NS(ext={"works_finish": ext}))
    assert [r["id"] for r in told] == ["mansion"]
    s2 = H.state(mansions={"list": [], "now": dict(now, stage="door")})
    assert next(r for r in F.follow(s2, ext, t + 30 * DAY, cfg) if r["id"] == "mansion")["days"] == 0
    assert not [r for r in F.follow(H.state(), ext, t + 31 * DAY, cfg) if r["id"] == "mansion"]


if __name__ == "__main__":
    sys.exit(finish())
