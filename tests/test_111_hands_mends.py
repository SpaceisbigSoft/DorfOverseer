"""(0.111 hands) What the outside reader found in the hauling, labour, disposal and carrying files, mended.

    python tests/test_111_hands_mends.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402
import test_r41_hauling as RH  # noqa: E402
import test_1092_carry as RC  # noqa: E402
import test_labor as RL  # noqa: E402
import test_disposal_actions as DA  # noqa: E402
import test_disposal_brain as DB  # noqa: E402
import test_r99_bodies_dump as RD  # noqa: E402
import planner_labor as PL  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG  # noqa: E402


@test("lua: a dwarf at prayer or at rest is no idle hauler, and one at rest or of a crew is made none")
def _():
    lua, env, w = RH.world()
    RH.fort(lua, w)
    lua.execute("""local env = ...
      local was = env.reqscript
      env.reqscript = function(n)
        if n == 'ai-labor' then return {rec_member_ids = function() return {[3] = true} end, kept_miner_ids = function() return {[4] = true} end,
            is_free = function(u, rec) return not rec[u.id] end} end
        return was(n)
      end""", env)
    assert env.report().haulers.candidates == 1, "only 5: 3 rests, 4 is of a crew"


def RC_none(env):
    was = env.reqscript
    env.reqscript = lambda n: NS(citizen_groups=lambda: None) if n == "ai-builder" else was(n)


@test("lua: no walk group could be read: nothing is out of reach; another fort's list is forgotten")
def _():
    env, W, first = RC.game()
    W.add(1, "BAG", 5)
    W.add(2, "BAG", 99)
    first()
    assert env.report().away == 1
    env.forget()
    assert env.report().away == 0
    RC_none(env)
    assert first().ok and env.report().away == 0


@test("lua: the drafted on a detail hold no place of the few kept")
def _():
    units = [{"id": i, "skills": [("FISH", s)]} for i, s in ((11, 9), (12, 7), (13, 5), (14, 3))]
    units[0]["squad"] = 25
    dets = [dict(d) for d in RL.DETAILS]
    dets[3] = {**dets[3], "members": [11, 12, 13, 14]}
    g = RL.game(units, [], dets)
    assert g["env"].trim("fishing", 2, False).ok
    assert RL.members(g, 3) == [12, 13], RL.members(g, 3)


@test("lua: a piece on the game's melt list already is not taken off and put on again")
def _():
    lua, env, w = DA.world()
    old = DA.mk(lua, w, kind="WEAPON", metal=True, wear=1, flags={"forbid": False, "melt": True})
    w.furnaces[1] = lua.table_from({"type": 1})
    env.df["global"].world["items"].other.ANY_MELT_DESIGNATED = lua.table_from([old])
    r = env.mark_melt(DA.opts(lua), False)
    assert r.already == 1 and not r.relisted and r.rejected, dict(r)


@test("brain: a danger beside something to be fetched outside keeps the haulers in, however far the dump is")
def _():
    s = RD.st()
    assert "disposal_outside" in RD.disposal(s)[0]
    s["disposal"]["marked_dump_danger"] = 1
    assert "disposal_outside" not in RD.disposal(s)[0]


@test("brain: 'Yours too' reaches the dump and the smelter")
def _():
    s, m = DB.state()
    for mine in (False, True):
        t = copy.deepcopy(s)
        t["settings"] = {**(t.get("settings") or {}), "disposal_player_items": mine}
        got = DB.run(t, copy.deepcopy(m))[0]
        for r in ("disposal_melt", "disposal_dump"):
            assert r in got and (got[r].action.get("player_items") is True) is mine, (r, mine, got.get(r))


@test("brain: many longing for friends while a quarter of the fort idles: a narrowed detail goes back to everybody")
def _():
    real = PL.fort_idle_share
    try:
        PL.fort_idle_share = lambda s, c: 0.25
        s = {"needs": {"social": {"idle": 3, "citizens": 100}, "needs": {"BeWithFriends": {"badly": 40}}},
             "labor": {"narrowed": {"farming": True}, "jobs": {"gathering": {"mode": "EverybodyDoesThis"}}}}
        out = []
        PL._free_time_rule(s, 100, dict(CFG), out, [])
    finally:
        PL.fort_idle_share = real
    assert [p.action for p in out] == [{"type": "narrow_detail", "job": "farming", "widen": True}], out


if __name__ == "__main__":
    finish()
