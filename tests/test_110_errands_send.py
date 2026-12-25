"""(0.110 4.3, 1.13) The World-screen sender's errands on the fake World screen, with DF's own
words from fort A's real screens (24 Dec, fixtures/errands_screens.json): a citizen and an
artifact by DF's lists, a site that offers only Explore, what stops a run.

    python tests/test_110_errands_send.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import test_106_missions as T  # noqa: E402  (the screen as it was seen live)
import test_r47_mission_send as MS  # noqa: E402

lst, send = MS.lst, MS.send
SCREENS = json.loads((ROOT / "tests" / "fixtures" / "errands_screens.json").read_text(encoding="utf-8"))

# the World screen's right side, and the two lists behind "Missing citizens" and "Artifacts": a row's
# name, and a button G.PICK tiles in that makes the mission, as every other list of DF's has one
LISTS = r"""
G.PICK, G.pick_site = 80, {}
G.gone = {hf = {6012, 6013}, artifact = {31, 32}}
G.names = {[6012] = 'Urist Lostbeard', [6013] = 'Dakost Farhall', [31] = 'The Bronze Crown', [32] = 'The Last Page'}
local find = G.env.df.historical_figure.find
G.env.df.historical_figure.find = function(id)
  if G.names[id] and id > 1000 then return {id = id, name = {text = G.names[id]}} end
  return find(id)
end
local open = G.open_world
G.open_world = function()
  open()
  local s = G.screen
  s.hf, s.artifact = G.vec(), G.vec()
  for k, ids in pairs(G.gone) do for _, id in ipairs(ids) do G.push(s[k], {id = id, name = {text = G.names[id]}}) end end
  s.scroll_position_citizens, s.scroll_position_artifacts = 0, 0
end
local MODE = {CITIZENS = {'hf', G.GOALS.RESCUE_HF}, ARTIFACTS = {'artifact', G.GOALS.RECOVER_ARTIFACT}}
local labels, react = G.labels, G.react
G.labels = function()
  local s = G.screen
  local m = s and G.MODES[s.view_mode]
  local out = {}
  if m == 'NORMAL' or MODE[m] then
    for i, w in ipairs({'Center on fort', 'Missions', 'News and rumors', 'Civilizations', 'Missing citizens', 'Artifacts',
                        'Reports', 'Done'}) do table.insert(out, {130, 40 + 3 * i, w}) end
    if MODE[m] then
      local v = s[MODE[m][1]]
      for i = 0, #v - 1 do table.insert(out, {10, 4 + 3 * i, v[i].name.text}) end
    end
    return out
  end
  if m == 'MISSION_DETAILS' and G.explore_only then
    out = {{94, 1, 'Explore Findkiss'}, {96, 6, 'Free captives belonging to your civilization'}, {96, 9, 'Release other prisoners'}}
    for _, l in ipairs(labels()) do if l[1] < 90 then table.insert(out, l) end end
    return out
  end
  return labels()
end
G.react = function(x, y)
  local s = G.screen
  local m = s and G.MODES[s.view_mode]
  if m == 'NORMAL' or MODE[m] then
    if x >= 130 then
      if y == 55 then s.view_mode = G.MODES.CITIZENS; return elseif y == 58 then s.view_mode = G.MODES.ARTIFACTS; return end
      table.insert(G.stray, {x, y}); return
    end
    if MODE[m] then
      local v, i = s[MODE[m][1]], (y - 4) // 3
      if math.abs(x - G.PICK) <= 2 and (y - 4) % 3 == 0 and i >= 0 and i < #v and not G.dead_rows then
        local rec = v[G.other_row and (i + 1) % #v or i]
        G.new_ac(MODE[m][2])
        local ac = G.ac()
        ac.site_id = G.pick_site[rec.id] or 73
        ac.data = {goal_rescue_hf = {hfid = rec.id}, goal_recover_artifact = {artifact_id = rec.id}}
      end
      return
    end
  end
  return react(x, y)
end
"""


def world(setup="", errands=True):
    env, G = T.world(LISTS + setup)
    env.errands_set(errands)
    return env, G


def _rescue(env, G, goal="rescue", **kw):
    kw.setdefault("hf_id" if goal == "rescue" else "artifact_id", 6013 if goal == "rescue" else 32)
    return send(env, G, goal=goal, site_id=73, squad_ids=[4], **kw)[1]


@test("rescue: Missing citizens, the citizen's own row, the button found in it, the squad, Done assigning; the "
      "mission's data names him")
def _():
    env, G = world()
    last = _rescue(env, G)
    assert last.result == "sent", dict(last)
    ac = G.controllers[0]
    assert ac.goal == G.GOALS.RESCUE_HF and ac.data.goal_rescue_hf.hfid == 6013 and ac.site_id == 73
    assert ac.assigned_squads._n == 1 and ac.assigned_squads[0] == 4 and last.sent_ac == ac.id
    assert G.screen is None and not lst(G.stray)


@test("an artifact: the same by the list Artifacts; both on fort A's grid, where the World screen's words are DF's own")
def _():
    env, G = world()
    last = _rescue(env, G, "recover_artifact")
    assert last.result == "sent" and G.controllers[0].data.goal_recover_artifact.artifact_id == 32, dict(last)
    rows = MS.LUA.table_from({int(k): v for k, v in SCREENS["world_normal"].items()})
    for w in ("Missing citizens", "Artifacts"):
        assert len(lst(env.find_words(rows, w))) == 1, w
    assert env.side_edge(rows) == 132


@test("switched off: a rescue is refused as before, nothing pressed")
def _():
    env, G = world(errands=False)
    r = env.start(MS.LUA.table_from({"goal": "rescue", "site_id": 73, "hf_id": 6013, "squad_ids": MS.LUA.table_from([4])}))
    G.pump()
    assert r.ok is not True and len(G.controllers) == 0 and G.screen is None, dict(r)
    assert env.status().errands is False


@test("somebody else's mission is never kept: the wrong row, or DF sending them to another site than was judged; "
      "the empty mission leaves nobody assigned")
def _():
    env, G = world("G.other_row = true")
    last = _rescue(env, G)
    assert last.result == "stopped" and last.reason == "wrong_row", dict(last)
    assert G.controllers[0].assigned_squads._n == 0
    env, G = world("G.pick_site[32] = 59")
    last = _rescue(env, G, "recover_artifact")
    assert last.result == "stopped" and last.reason == "other_site" and last.site_id == 73, dict(last)
    assert last.artifact_id == 32 and G.controllers[0].assigned_squads._n == 0


@test("somebody DF doesn't list: 'not_listed'; a row that makes no mission: stopped after so many clicks in that row "
      "alone, never on the right side's own buttons")
def _():
    env, G = world()
    last = _rescue(env, G, hf_id=999)
    assert last.reason == "not_listed" and last.hf_id == 999 and not last.stops, dict(last)
    env, G = world("G.dead_rows = true")
    last = _rescue(env, G)
    assert last.result == "stopped" and last.step == "pick" and len(G.controllers) == 0, dict(last)
    pressed = [c for c in T.clicks(G) if c[1] == 7]
    assert 5 < len(pressed) <= 24 and max(c[0] for c in pressed) < 125, pressed
    assert not lst(G.stray)


@test("Findkiss as DF drew it (24 Dec): a raid there is 'not_offered', and only Explore is; an exploration is sent; "
      "with the errands off the old 'not_found'")
def _():
    only = "G.explore_only = true; G.intent0 = G.INTENT.EXPLORE"
    env, G = world(only)
    last = send(env, G, goal="raid", site_id=73, squad_ids=[4])[1]
    assert last.reason == "not_offered" and last.offers == "EXPLORE", dict(last)
    env, G = world(only, errands=False)
    last = send(env, G, goal="raid", site_id=73, squad_ids=[4])[1]
    assert last.reason == "not_found" and last.offers is None, dict(last)
    env, G = world(only)
    last = send(env, G, goal="explore", site_id=73, squad_ids=[4])[1]
    assert last.result == "sent", dict(last)
    rows = MS.LUA.table_from({int(k): v for k, v in SCREENS["findkiss_details"].items()})
    assert len(lst(env.find_words(rows, "Raid"))) == 0 and len(lst(env.find_words(rows, "Free captives"))) == 1


@test("an exploration whose squad holds no raid order: sent but unproven with the errands on; off, it waits as before")
def _():
    only = "G.explore_only = true; G.intent0 = G.INTENT.EXPLORE; G.no_order = true"
    env, G = world(only)
    last = send(env, G, goal="explore", site_id=73, squad_ids=[4])[1]
    assert last.result == "sent" and last.order_unverified is True, dict(last)
    env, G = world(only, errands=False)
    last = send(env, G, goal="explore", site_id=73, squad_ids=[4])[1]
    assert last.result == "stopped" and "has no raid order" in last.why, dict(last)


@test("tribute: its own row on the panel as DF drew it, pressed and read back")
def _():
    env, G = world()
    last = send(env, G, goal="tribute", site_id=73, squad_ids=[4])[1]
    assert last.result == "sent", dict(last)
    assert G.controllers[0].data.goal_site_invasion.invasion_intent == G.INTENT.DEMAND_TRIBUTE
    assert any("Demand one-time tribute" in v for v in SCREENS["pillage_details"].values())


if __name__ == "__main__":
    finish()
