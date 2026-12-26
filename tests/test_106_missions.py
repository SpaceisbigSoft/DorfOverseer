"""(0.106 missions) The World-screen sender: a person or a squad ticked by the
row's own text and checked in the data, when "Done assigning" shows only once
somebody is ticked (the 5 Dec run: 29 of 31 runs stopped looking for it first,
no mission ever left); the leftovers of stopped runs; the planner's limits.

    python tests/test_106_missions.py
"""

from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
from harness import finish, need_lua, test  # noqa: E402

need_lua()
import test_r47_mission_send as MS  # noqa: E402  (its fake World screen)
import test_r47_raids as TR  # noqa: E402  (its fort)
from planner import Memory, PLANNER_CONFIG, Proposal, TICKS_PER_DAY, TICKS_PER_YEAR, abs_tick, note_cycle, plan  # noqa: E402,F401
import planner_messenger as ME  # noqa: E402
import planner_missions as PM  # noqa: E402
import planner_raids as PR  # noqa: E402
import planner_world as W  # noqa: E402
from strict_fakes import known  # noqa: E402

PLANNER_CONFIG["missions_on"] = True          # (test_r47_raids turns it off for its own cases)
CFG = PLANNER_CONFIG
OFF = {**CFG, "missions_on": False}
lst, clicks, send = MS.lst, MS.clicks, MS.send

# The screen as the 5 Dec run points to: no "Done assigning" until somebody is on the mission; each
# row shows its squad's name over its order; the boxes are toggles, 4 wide and 3 tall at BOX.
LIVE = r"""
G.BOX = 85
G.stray = {}
local NAMES = {[3] = 'The Oaken Shields', [4] = 'The Dull Axes', [5] = 'The Third Wall'}
for id, sq in pairs(G.squads) do sq.name = {text = NAMES[id]}; sq.alias = '' end
G.env.df.historical_figure.find = function(id)
  if id == 15 then return {unit_id = 5, name = {text = 'Led Glidedgorges', first_name = 'led'}} end
  if id > 100 then return {unit_id = id + 1000} end
end
local function holds(ac)
  return ac.goal == G.GOALS.DIPLOMACY and ac.assigned_epp_epp_id or ac.assigned_squads
end
local old = G.labels
G.labels = function()
  local s, out = G.screen, {}
  if not s or G.MODES[s.view_mode] ~= 'MISSION_DETAILS' then return old() end
  local ac = G.ac()
  for _, l in ipairs(old()) do
    if l[3] == 'Done assigning' then if #holds(ac) > 0 and not G.no_done then table.insert(out, l) end
    elseif l[1] >= 90 then table.insert(out, l) end
  end
  if ac.goal == G.GOALS.DIPLOMACY then
    for i = 0, #s.messenger_epp - 1 do table.insert(out, {38, 1 + 3 * i, (G.people or {'Led Glidedgorges'})[i + 1]}) end
  else
    for i = 0, #s.squad - 1 do
      local id, on = s.squad[i].id, false
      for j = 0, #ac.assigned_squads - 1 do if ac.assigned_squads[j] == id then on = true end end
      if not G.nameless then table.insert(out, {38, 1 + 3 * i, NAMES[id]}) end
      table.insert(out, {38, 2 + 3 * i, on and 'On this mission' or 'No specific orders'})
    end
  end
  return out
end
local react = G.react
G.react = function(x, y)
  local s = G.screen
  if s and G.MODES[s.view_mode] == 'MISSION_DETAILS' then
    if x >= 90 then table.insert(G.stray, {x, y}) end
    if x < 90 and y < 37 then
      local ac, i = G.ac(), (y - 1) // 3 + (G.shift or 0)
      if math.abs(x - G.BOX) <= 1 and not G.dead then
        local v, src = holds(ac), ac.goal == G.GOALS.DIPLOMACY and s.messenger_epp or s.squad
        if i >= 0 and i < #src then
          local id, keep, was = src[i].id, G.vec(), false
          for j = 0, #v - 1 do if v[j] == id then was = true else G.push(keep, v[j]) end end
          if not was then G.push(keep, id) end
          if ac.goal == G.GOALS.DIPLOMACY then ac.assigned_epp_epp_id = keep else ac.assigned_squads = keep end
        end
      end
      return
    end
  end
  return react(x, y)
end
"""
LOG = "/df/dfhack-config/ai-overseer/mission-send.json"


def world(setup=""):
    return MS.world(LIVE + setup)


def df_global(env):
    return getattr(env.df, "global")


# --- the sender --------------------------------------------------------------------------

@test("the old way (ROW_TICKS off) on a screen that shows \"Done assigning\" only after a tick stops as the 29 live runs did")
def _():
    for kw in ({}, {"goal": "raid", "site_id": 73, "squad_ids": [4]}):
        env, G = world()
        env.ROW_TICKS = False
        r, last = send(env, G, **kw)
        assert last.result == "stopped" and last.reason == "not_found", dict(last)
        assert '"Done assigning" is not on the screen (read 21 times over 40 frames)' in last.why, last.why


@test("Make contact on that screen: the messenger's row by his name, the box found in the row, the tick seen in "
      "assigned_epp_epp_id, then Done assigning; the World screen shut")
def _():
    env, G = world()
    r, last = send(env, G)
    assert last.result == "sent", dict(last)
    ac = G.controllers[0]
    assert ac.assigned_epp_epp_id._n == 1 and ac.assigned_epp_epp_id[0] == 77
    assert G.screen is None and not lst(G.stray) and last.stops is None and last.dump is None
    t = lst(last.tick_by)[0]
    assert t.id == 77 and abs(t.x - 85) <= 1 and t.by == "Led Glidedgorges", dict(t)


@test("a raid of two squads: each by its name; the second at the column that took the first, one click; nothing "
      "pressed in the right panel (Raze, Conquer)")
def _():
    env, G = world()
    r, last = send(env, G, goal="raid", site_id=73, squad_ids=[3, 5])
    assert last.result == "sent", dict(last)
    ac = G.controllers[0]
    assert [ac.assigned_squads[i] for i in range(ac.assigned_squads._n)] == [3, 5]
    a, b = lst(last.tick_by)
    assert b.x == a.x and b.tries == 1 and b.y == a.y + 6, (dict(a), dict(b))
    assert not lst(G.stray)
    # names not on the rows: by the "No specific orders" line at the squad's place
    env, G = world("G.nameless = true")
    r, last = send(env, G, goal="raid", site_id=73, squad_ids=[4])
    assert last.result == "sent" and G.controllers[0].assigned_squads[0] == 4, dict(last)


@test("another window: the box elsewhere in the row (x66), found by what stands out or by the sweep, never past the right panel")
def _():
    for box in (62, 66, 73, 90 - 1 - 2):
        env, G = world(f"G.BOX = {box}")
        r, last = send(env, G)
        assert last.result == "sent" and not lst(G.stray), (box, dict(last), clicks(G))
    # a box drawn as texture tiles: the first click
    env, G = world(r"""
G.BOX = 66
local rt = G.env.dfhack.screen.readTile
G.env.dfhack.screen.readTile = function(x, y)
  local t = rt(x, y)
  if t and x >= 65 and x <= 67 and y <= 3 and G.screen and G.screen.view_mode == 3 then return {ch = 0, tile = 900 + x} end
  return t
end""")
    r, last = send(env, G)
    assert last.result == "sent" and lst(last.tick_by)[0].tries == 1, (dict(last), clicks(G))


@test("the row's box belongs to another squad (the list drawn a row lower): its tick taken off, the right one ticked")
def _():
    env, G = world("G.shift = 1")
    r, last = send(env, G, goal="raid", site_id=73, squad_ids=[4])
    ac = G.controllers[0]
    assert last.result == "sent", dict(last)
    assert [ac.assigned_squads[i] for i in range(ac.assigned_squads._n)] == [4]
    assert lst(last.tick_by)[0].moved is True


@test("a box that never takes: every spot tried once, stopped in bounded time, the screen's text kept, the stops counted, "
      "the pause as it was; no second controller tick left")
def _():
    env, G = world("G.dead = true; G.env.df.global.pause_state = false; local ow = G.open_world; "
                   "G.open_world = function() ow(); G.env.df.global.pause_state = true end")
    r, last = send(env, G)
    assert last.result == "stopped" and last.step == "messenger" and "click(s) in its row" in last.why, dict(last)
    assert last.stops == 1 and last.dump is True and G.screen is None and not lst(G.stray), (dict(last), clicks(G))
    assert df_global(env).pause_state is False
    run = G.files[LOG].runs[1]
    assert any("Led Glidedgorges" in x for x in lst(run.screen.rows)) and run.screen.step == "messenger", lst(run.screen.rows)
    assert run.screen.w == 150 and run.pause_restored is True and run.clicks <= 2 * env.TICK_CLICKS
    ticks = [c for c in clicks(G) if c[1] < 5 and c[0] > 50 and c[0] < 90]
    assert len(ticks) == len(set(ticks)), ticks
    r, last = send(env, G)
    assert last.stops == 2
    # the player at the game: no stop counted
    env.NO_STOP["unexpected"] = True
    r, last = send(env, G)
    assert last.stops == 2


@test("ticked, but \"Done assigning\" never shows: the messenger taken off again, the dump kept (never a half mission)")
def _():
    env, G = world("G.no_done = true")
    r, last = send(env, G)
    assert last.step == "confirm" and last.reason == "not_found" and last.dump is True, dict(last)
    assert G.controllers[0].assigned_epp_epp_id._n == 0 and last.untick_failed is None and G.screen is None


REMOVE = r"""
G.presses = 0
local l0, r1 = G.labels, G.react
G.labels = function()
  local out = l0()
  if G.screen and G.MODES[G.screen.view_mode] == 'MISSION_DETAILS' then
    for i = 1, G.removes or 1 do table.insert(out, {20 * i, 45, 'Remove'}) end
  end
  return out
end
G.react = function(x, y)
  if y == 45 and G.screen then
    G.presses = G.presses + 1
    if G.stuck then return end
    local keep, id = G.vec(), G.ac().id
    for i = 0, #G.controllers - 1 do if G.controllers[i].id ~= id then G.push(keep, G.controllers[i]) end end
    G.controllers = keep
    G.env.df.global.world.army_controllers.all = keep
    G.screen.view_mode, G.screen.selected_ac = G.MODES.MISSIONS_LIST, -1
    return
  end
  return r1(x, y)
end
"""


@test("(fort F, 23 Dec) a stopped run's empty mission taken away with DF's own Remove, seen gone; never one with somebody "
      "on it, never where the word stands twice; a Remove that does nothing: pressed once, the leftover written down")
def _():
    for extra in ("G.dead = true", "G.no_done = true"):              # nobody ticked; ticked and taken off again
        env, G = world(REMOVE + extra)
        r, last = send(env, G)
        assert last.result == "stopped" and last.removed is True and G.presses == 1, (extra, dict(last))
        assert G.controllers._n == 0 and last.left_ids is None and last.controller_left is None and G.screen is None
    env, G = world(REMOVE + "G.dead = true; G.removes = 2")
    assert send(env, G)[1].removed is None and G.presses == 0 and G.controllers._n == 1
    env, G = world(REMOVE + "G.dead = true; G.stuck = true")
    r, last = send(env, G)
    assert last.removed is False and G.presses == 1 and lst(last.left_ids) == [G.controllers[0].id] and G.screen is None
    # the messenger can't be taken off (his box only ticks): his mission is never removed
    env, G = world(REMOVE + "G.no_done = true; local r2 = G.react; G.react = function(x, y) if G.once and x < 90 and y < 4 "
                   "then return end if x < 90 and y < 4 and G.screen and #(G.ac() or {assigned_epp_epp_id = {}})"
                   ".assigned_epp_epp_id > 0 then return end return r2(x, y) end")
    r, last = send(env, G)
    assert "still on the mission" in last.why and G.presses == 0 and G.controllers._n == 1, dict(last)
    # a run that went: nothing removed
    env, G = world(REMOVE)
    assert send(env, G)[1].result == "sent" and G.presses == 0 and G.controllers._n == 1


@test("(review) the right panel's words unread: nothing in the row is clicked")
def _():
    env, G = world("local l0 = G.labels; G.labels = function() local out = {}; for _, l in ipairs(l0()) do "
                   "if not (l[1] >= 90 and G.screen and G.screen.view_mode == 3) then table.insert(out, l) end end return out end")
    r, last = send(env, G)
    assert last.step == "messenger" and "no safe spot" in last.why and len(clicks(G)) == 3, (dict(last), clicks(G))


@test("nobody's name on the screen: nothing clicked in the panel, stopped with the dump; a name with letters the "
      "screen can't give still found")
def _():
    env, G = world("G.people = {'Someone Else'}")
    r, last = send(env, G)
    assert last.reason == "not_found" and "Led" in last.why and last.dump is True, dict(last)
    assert len(clicks(G)) == 3, clicks(G)
    # Kumil Uzolr?luk: the screen's text has a blank where the letter isn't plain
    env, G = world("G.people = {'Kumil Uzolr luk'}; local f = G.env.df.historical_figure.find; "
                   "G.env.df.historical_figure.find = function(id) if id == 15 then return {unit_id = 5, "
                   "name = {text = 'Kumil Uzolr\\149luk', first_name = 'kumil'}} end return f(id) end")
    r, last = send(env, G)
    assert last.result == "sent", dict(last)


@test("by the wall clock: a run past RUN_MS stops (timeout), its screen shut; the game's pause set back once a screen "
      "left open is left")
def _():
    env, G = world("local t = 0; G.env.dfhack.getTickCount = function() t = t + 4000; return t end")
    r, last = send(env, G, goal="raid", site_id=73, squad_ids=[3, 4, 5])
    assert last.result == "stopped" and last.reason == "timeout" and "90 s" in last.why and G.screen is None, dict(last)
    env, G = world()
    g = df_global(env)
    g.pause_state = True
    env.restore_pause(MS.LUA.table_from({"pause0": False, "pressed_world": True}), False)
    assert g.pause_state is True
    G.open_world()
    env.leave_world(False)
    G.pump()
    assert G.screen is None and g.pause_state is False


@test("the messenger's other errands: refused while ENVOY_GOALS is off; on, the topic's row pressed and read back; "
      "one DF doesn't call OKAY stops 'unavailable'; never a declaration of war")
def _():
    T = ("G.env.df.meeting_topic = G.env.df.meeting_topic; local ow = G.open_world; G.open_world = function() ow(); "
         "G.screen.diplomacy_topic = {}; for i = 0, 16 do G.screen.diplomacy_topic[i] = 0 end; "
         "if G.no_topic then G.screen.diplomacy_topic[1] = 5 end end; "
         "local r0 = G.react; G.react = function(x, y) local s = G.screen; "
         "if s and G.MODES[s.view_mode] == 'MISSION_DETAILS' and x >= 96 and y == 5 then "
         "G.ac().data.goal_diplomacy.topic = G.vec({G.chosen or 1}) return end return r0(x, y) end; ")
    env, G = world(T)
    r = env.start(MS.LUA.table_from({"goal": "request_peace", "site_id": 59}))
    assert not r.ok and "off" in r.error, dict(r)
    env.ENVOY_GOALS = True
    r, last = send(env, G, goal="request_peace")
    assert last.result == "sent" and G.controllers[0].data.goal_diplomacy.topic[0] == 1, dict(last)
    env, G = world(T + "G.no_topic = true")
    env.ENVOY_GOALS = True
    r, last = send(env, G, goal="request_peace")
    assert last.reason == "unavailable" and last.stops == 0, dict(last)
    env, G = world(T + "G.chosen = 13")
    env.ENVOY_GOALS = True
    r, last = send(env, G, goal="request_peace")
    assert last.result == "stopped" and "DeclareWar" in last.why, dict(last)
    # (review) the Rules refuse peace; whether he can walk out unread: not sent
    env, G = world(T + "G.settings.peace = 'refuse'")
    env.ENVOY_GOALS = True
    r = env.start(MS.LUA.table_from({"goal": "request_peace", "site_id": 59}))
    assert not r.ok and "refuse peace" in r.error, dict(r)
    env, G = world(T + "local rq = G.env.reqscript; G.env.reqscript = function(n) if n == 'ai-mission-way' then "
                   "error('x') end return rq(n) end")
    env.ENVOY_GOALS = True
    r = env.start(MS.LUA.table_from({"goal": "request_peace", "site_id": 59}))
    assert not r.ok and r.waiting and "could not be read" in r.error, dict(r)


@test("the DF fields the new steps read are DF 53.17's")
def _():
    # (viewscreen_worldst isn't in the generated list: its messenger_epp, scroll_position_messenger,
    # scroll_position_squad and diplomacy_topic were read in df-structures 53.17-r1, df.d_interface.xml)
    for t, f in (("army_controller", "assigned_epp_epp_id"), ("army_controller", "assigned_squads"),
                 ("squad", "alias"), ("squad", "name"), ("historical_figure", "name")):
        assert known(t, f), (t, f)


# --- the leftovers, on the 5 Dec run's own reports ------------------------------------------

def states():
    for p in sorted((ROOT / "tests" / "fixtures" / "f106" / "states").glob("*.json.gz")):
        yield p.name, json.loads(gzip.decompress(p.read_bytes()).decode("utf-8"))


def blocked(s, on):
    CFG["missions_on"] = on
    try:
        return bool(W._messenger_out(s["missions"]))
    finally:
        CFG["missions_on"] = True


@test("real reports of 5 Dec: the empty controllers of stopped runs no longer count as the messenger out (they did in "
      "most); one with a messenger on it, or unread, still does")
def _():
    was = [n for n, s in states() if blocked(s, False)]
    now = [n for n, s in states() if blocked(s, True)]
    assert len(was) >= 10 and now == [], (len(was), now)
    s = next(s for n, s in states() if n in was)
    c = next(c for c in s["missions"]["controllers"] if c["goal"] == "DIPLOMACY")
    for change in ({"epp": 1}, {"epp": None}, {"departed": True}, {"army_members": 1}, {"departed": None}):
        s2 = copy.deepcopy(s)
        s2["missions"]["controllers"] = [dict(c, id=1, **change)]
        assert blocked(s2, True), change


@test("real reports: with the leftovers forgiven the messenger is sent again, and only Make contact is sent")
def _():
    kinds = []
    for n, s in states():
        m = Memory()
        note_cycle(s, m)
        kinds += [p.action.get("goal") for p in plan(s, m)[0] if p.action.get("type") == "send_mission"]
    assert "make_contact" in kinds and set(kinds) == {"make_contact"}, kinds


# --- the planner's limits -------------------------------------------------------------------

def mem(proven=True):
    m = Memory()
    m.missions_seen = {"proven": 1} if proven else {}
    m.world_seen = {"contacts": {"sites": {}, "initial_done": 1}}
    return m


def raid(s, m, cfg=CFG):
    props, notes = [], []
    PM._mission_rule(s, cfg, props, notes, m)
    return [p for p in props if p.action["type"] == "send_mission"], notes


WORLD = {"civs": [{"id": 20, "relation": "Peace"}, {"id": 21, "relation": "Peace"}, {"id": 25, "relation": "Peace"},
                  {"id": 26, "relation": "TotalWar"}]}


def fort(rows, **kw):
    kw.setdefault("militarism", 150)
    kw.setdefault("third_squad", True)
    s = TR.fort(rows, world=WORLD, **kw)
    return s


@test("no raid on a people at peace, the War-hold's either, nor on one of unknown standing; an enemy still is")
def _():
    peace = [TR.site(3, 25, 9, pop=1), TR.site(5, 40, 9, pop=1, relation=None)]
    war = TR.site(4, 26, 12, pop=5, relation="TotalWar")
    m = mem()
    assert PR.raid_candidates(fort(peace), OFF, m)[0], "the old rule raids them"
    p, notes = raid(fort(peace), m)
    assert p == [] and any("at peace with the fort" in n for n in PR.raid_candidates(fort(peace), CFG, m)[1]), notes
    p, notes = raid(fort(peace + [war]), m)
    assert [x.action["site_id"] for x in p] == [4], notes


@test("never more than a third of the army away, those already out counted")
def _():
    s = fort([TR.site(4, 26, 12, pop=5, relation="TotalWar")])
    assert PM.sendable_squads(s, OFF)[1] == 20
    sq, sent, _r = PM.sendable_squads(s, CFG)
    assert sent == 10 and len(sq) == 1
    s["missions"]["squads"][0]["away"] = 1
    assert PM.sendable_squads(s, CFG)[1] == 0
    p, notes = raid(s, mem())
    assert not p, p


@test("until one messenger has gone and come home no squad is sent; the trip is followed by the report's count (epp), "
      "and home is seen though DF keeps the controller")
def _():
    s = fort([TR.site(4, 26, 12, pop=5, relation="TotalWar")])
    p, notes = raid(s, mem(False))
    assert not p and any("one messenger must first go out" in n for n in notes), notes
    m = mem(False)
    c = {"id": 90, "goal": "DIPLOMACY", "site": "X", "site_id": 7, "squads": [], "away": 0, "epp": 1, "departed": False,
         "since": {"year": s["date"]["year"], "tick": s["date"]["tick"] - 10}}
    s["missions"]["controllers"] = [c]
    s["missions"]["messenger"] = {"holder_hf": 15, "holder_unit": 5}

    def cycle(who=None, gone=False, **kw):
        s2 = copy.deepcopy(s)
        if who is not None:
            s2["missions"]["messenger"] = who
        s2["missions"]["controllers"] = [] if gone else [dict(c, **kw)]
        note_cycle(s2, m)
        return s2
    s2 = cycle()
    assert m.missions_seen["messenger_sent"] == 1 and W._messenger_out(s2["missions"]) and not ME.proven(m)
    assert W._messenger_out(cycle(departed=True)["missions"]) and not ME.proven(m)
    # (review) his army gone, but he isn't read home (away, unread, another holds the post): still out, nothing proven
    for who in ({"holder_hf": 15, "holder_unit": 5, "away": True}, {}, {"holder_hf": 16, "holder_unit": 6}):
        assert W._messenger_out(cycle(who, departed=False)["missions"]) and not ME.proven(m), who
    keep = copy.deepcopy(m.missions_seen)
    cycle({"holder_hf": 15, "stale": {"dead": True}}, gone=True)      # he died out there: over, not proven
    assert m.missions_seen["trips"] == {} and not ME.proven(m)
    m.missions_seen = keep
    s2 = cycle(departed=False)
    assert ME.proven(m) and m.missions_seen["messenger_back"] == 1 and W._messenger_out(s2["missions"]) == []
    cycle(departed=False)
    assert m.missions_seen["messenger_sent"] == 1
    json.dumps(m.missions_seen)
    # set up and never sent by DF: out for a season, then forgiven
    m2, s3 = mem(False), copy.deepcopy(s)
    s3["missions"]["controllers"][0]["since"]["year"] -= 1
    note_cycle(s3, m2)
    assert W._messenger_out(s3["missions"]) == [] and not ME.proven(m2)


@test("a run the screen stopped: tried again by itself 1, 3, 7, 28, 84 days on, never a \"Needs you\"; the site isn't given up")
def _():
    day = TICKS_PER_DAY
    last = {"goal": "make_contact", "result": "stopped", "step": "messenger", "reason": "not_found", "site_id": 9,
            "site": "Pantswordy", "why": '"Done assigning" is not on the screen'}
    assert [PM.retry_ticks(dict(last, stops=n), TICKS_PER_YEAR) // day for n in (None, 1, 2, 3, 4, 5, 9)] == [1, 1, 3, 7, 28, 84, 84]
    s = fort([])
    s["offices"] = {"offices": {"MESSENGER": {"held": ["Led"], "vacant": 0}}}
    s["missions"]["sites"] = {"nearest": [{"id": 9, "name": "Pantswordy", "dist": 5, "relation": "NoContact", "type": "Town"}]}
    now = abs_tick(s)

    def go(ago, **kw):
        s2 = copy.deepcopy(s)
        s2["missions"]["send"]["last_by_goal"] = {"make_contact": dict(last, tick=now - ago, **kw)}
        props, notes = [], []
        m = Memory()
        note_cycle(s2, m)
        W._contact_rule(s2, CFG, props, notes, m)
        return [p.action for p in props if p.rule == "contact"], notes
    a, notes = go(day // 2)
    assert not a and any("tried again in 1 day" in n for n in notes) and not any(n.startswith("[you]") for n in notes), notes
    assert go(day + 1)[0] and not go(day + 1, stops=2)[0] and go(3 * day + 1, stops=2)[0]
    # a raid's: the same
    s2 = fort([TR.site(4, 26, 12, pop=5, relation="TotalWar")],
              send=TR.button({"raid": dict(last, goal="raid", step="squads", tick=now - day // 2)}))
    p, notes = raid(s2, mem())
    assert not p and any("tried again in 1 day" in n for n in notes) and not any(n.startswith("[you]") for n in notes), notes
    # (review) one memory through it: the send stamps contact_said, and the retry doesn't wait out the site's 14 days
    m = Memory()
    s3 = copy.deepcopy(s)
    note_cycle(s3, m)
    p = Proposal("contact", {"type": "send_mission", "goal": "make_contact", "site_id": 9}, "", 7)
    W.note_contact_sent(p, {"ok": True, "sending": True}, s3, m)
    s3 = copy.deepcopy(s)
    s3["missions"]["send"]["last_by_goal"] = {"make_contact": dict(last, tick=now, stops=1)}
    s3["date"]["tick"] += day + 10
    if s3["date"]["tick"] >= TICKS_PER_YEAR:
        s3["date"].update(year=s3["date"]["year"] + 1, tick=s3["date"]["tick"] - TICKS_PER_YEAR)
    note_cycle(s3, m)
    props, notes = [], []
    W._contact_rule(s3, CFG, props, notes, m)
    assert [p.rule for p in props] == ["contact"], notes
    W.note_contact_sent(p, {"ok": True, "sending": True}, s3, m)      # sent again, its outcome not in the report yet: once
    s3["date"]["tick"] += 100
    props = []
    W._contact_rule(s3, CFG, props, [], m)
    assert props == [], props
    # the book's "gave up" for a stop on Mission details is taken back
    m = Memory()
    m.world_seen = {"contacts": {"sites": {"9": {"st": "failed", "tries": 3, "k": "initial", "ot": now - 5 * day, "t": now - 5 * day,
                                                 "why": "gave up after 3 stopped tries (x)"}}}}
    s["missions"]["send"]["last_by_goal"] = {"make_contact": dict(last, tick=now - 5 * day)}
    note_cycle(copy.deepcopy(s), m)
    assert m.world_seen["contacts"]["sites"]["9"]["st"] == "tried"


@test("other errands: none by default; with the switch, and once proven, trade with a people at peace, one a half year; "
      "the bridge's switches set when they differ")
def _():
    s = fort([], militarism=0)
    s["offices"] = {"offices": {"MESSENGER": {"held": ["Led"], "vacant": 0}}}
    s["missions"]["sites"] = {"nearest": [{"id": 9, "name": "Pantswordy", "dist": 5, "relation": "Peace", "owner_civ": 20,
                                           "type": "Town"}]}
    was = {**CFG, "missions_errands_on": False}          # (0.110) the errands' switch turns them on by itself: test_110
    on = {**was, "missions_other_goals": True}
    assert ME.envoy_plan(s, mem(), was) is None and ME.envoy_plan(s, mem(False), on) is None
    e = ME.envoy_plan(s, mem(), on)
    assert e["goal"] == "open_trade" and e["site"]["id"] == 9
    s["missions"]["sites"]["nearest"][0].update(relation="TotalWar", owner_civ=26)
    assert ME.envoy_plan(s, mem(), on)["goal"] == "request_peace"
    s["missions"]["send"].update(row_ticks=True, other_goals=False)
    props = []
    ME.opts_rule(s, was, props)
    assert props == []
    ME.opts_rule(s, on, props)
    assert props[0].action == {"type": "mission_opts", "row_ticks": True, "other_goals": True}
    props = []
    ME.opts_rule(s, OFF, props)
    assert props[0].action["row_ticks"] is False
    s["missions"]["send"]["other_goals"] = True
    props, notes = [], []
    W._contact_rule(s, on, props, notes, mem())
    assert props == [], "whether he can walk out is unread: he stays"
    s["missions"]["way_out"] = {"known": True, "messenger_blocked": False}
    W._contact_rule(s, on, props, notes, mem())
    assert [p.action for p in props] == [{"type": "send_envoy", "goal": "request_peace", "site_id": 9}], (props, notes)
    import bridge
    assert "send_envoy" in bridge.BATCH_NEVER


if __name__ == "__main__":
    finish()
