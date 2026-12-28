"""(0.118w) The messenger sent twice: the errand (send_envoy) leaves the `missions` section to be read again, as Make contact does.

    python tests/test_118w_messenger_twice.py

Games of 26 and 27 Dec: improve_trade stopped 8 times with "the messenger is not on the controller after 12 click(s) in its row".
Each time the same errand had been started 25-38 s before; in every run log still kept, DF had him locked on a mission already. send_envoy named no section to read again,
so the planner saw the cached `missions` of before the send: nobody out, no run.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, test  # noqa: E402

import planner_world as W  # noqa: E402
import test_106_missions as T6  # noqa: E402
import test_bridge_memory as TBM  # noqa: E402

LUA, H, t = TBM.LUA, TBM.H, TBM.t


@test("send_envoy that starts clears the cached missions section and names it to the brain, as send_mission; a refusal or a dry run doesn't")
def _():
    TBM.reset()
    M = H.module()
    H.scripts = LUA.eval("{['ai-status'] = {is_halted = function() return false end}}")
    src = (ROOT / "lua" / "ai-feat-missions.lua").read_text(encoding="utf-8")
    for kind in ("send_mission", "send_envoy"):
        LUA.execute("""local M, kind, src = ...
          local start = function(a) return {ok = a.site_id == 9, sending = a.site_id == 9 or nil} end
          M.ACTIONS[kind] = start
          if kind == 'send_envoy' then                 -- the feature's own action, the sender faked
              local env = setmetatable({reqscript = function() return {GOALS = {improve_trade = {envoy = true}}, start = start} end}, {__index = _G})
              assert(load(src, 'ai-feat-missions', 't', env))()
              M.ACTIONS[kind] = env.FEATURE.actions.send_envoy
          end
          M.DRY_OK[kind] = true""", M, kind, src)
        for more in ({"site_id": 8}, {"site_id": 9, "dry_run": True}):
            M.SECTION_CACHE.missions = t({"x": 1})
            M.run_action(t({"type": kind, "goal": "improve_trade", **more}))
            assert M.SECTION_CACHE.missions is not None, (kind, more)
        r = M.run_action(t({"type": kind, "goal": "improve_trade", "site_id": 9}))
        assert r.ok is True and M.SECTION_CACHE.missions is None, (kind, "the old copy is still sent")
        assert r.invalidates is not None and list(r.invalidates.values()) == ["missions"], kind


@test("the missions section read after the send keeps him from being asked for again; the old copy asks for him twice")
def _():
    on = {**T6.CFG, "missions_errands_on": False, "missions_other_goals": True}
    s = T6.fort([], militarism=0)
    s["offices"] = {"offices": {"MESSENGER": {"held": ["Led"], "vacant": 0}}}
    s["missions"]["sites"] = {"nearest": [{"id": 9, "name": "Pantswordy", "dist": 5, "relation": "TotalWar", "owner_civ": 26, "type": "Town"}]}
    s["missions"]["send"].update(row_ticks=True, other_goals=True)
    s["missions"]["way_out"] = {"known": True, "messenger_blocked": False}

    def asked(state):
        props = []
        W._contact_rule(state, on, props, [], T6.mem())
        return [p.action["type"] for p in props]
    assert asked(s) == ["send_envoy"]
    fresh = copy.deepcopy(s)
    fresh["missions"]["send"]["running"] = {"goal": "request_peace", "site_id": 9, "step": "site"}
    assert asked(fresh) == []


if __name__ == "__main__":
    finish()
