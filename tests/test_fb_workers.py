"""(fb-round workers, 29 Nov) The dwarves below called up before the cavern
seal locks (lua/ai-cavern-recall.lua, lua/ai-threats-seal.lua seal_cavern and
its watcher, brain/planner_threats.py _cavern_beasts, brain/planner_cavern_seal.py).

Live cases:
  D 29 Nov 18:19  Wickedguises (a building destroyer) in Cavern1: the seal locked at once
                  "no wait for the dwarves below", a miner shut out with it;
  B 29 Nov 19:06  Shoreperplex, the same: a scribe, then a diagnoser shut out;
  A/C/D (F6, before 0.105.138)  the seal refused while a doctor, a messenger, a
                  tavern keeper were in the caverns (43 refusals the first day).
Now: every citizen on a cavern tile is called up (a burrow of the fort's
inside, no whole-fort alarm), the seal waits recall_ticks (shorter when a
beast can come at them), locks at once when a beast comes near a way down,
then locks with shut_out (let back in later); the burrow holds them until
the seal opens (no new cavern work), then lets exactly them out.

    python tests/test_fb_workers.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
from harness import test, finish, skip  # noqa: E402

import test_r138_g2 as g2  # noqa: E402  (its fort, run and Lua rig)
import planner_cavern_seal as pcs  # noqa: E402
from planner_core import Memory, abs_tick  # noqa: E402

MINER = {"id": 5, "name": "Goden, miner", "x": 121, "y": 151, "z": 135}       # in Cavern1, with the beast
SCRIBE = {"id": 6, "name": "Tun, scribe", "x": 119, "y": 149, "z": 134}       # in Cavern1
WICKED = {"id": 60, "name": "Wickedguises", "kind": "forgotten beast", "layer": "Cavern1"}


# --- the brain -----------------------------------------------------------------------

@test("D 18:19 / B 19:06: a building destroyer in their layer: no lock at once; called up, waited "
      "RECALL_TICKS_NEAR, the alarm; past it: shut_out, let back in later")
def _():
    s = g2.fort(dangers=[WICKED], down=[MINER, SCRIBE], threats=[{"id": 60, "destroyer": True}])
    props, notes, m = g2.run(s)
    sl = g2.seals(props)
    assert sl and not sl[0].action.get("shut_out"), [(p.rule, p.action) for p in props]
    a = sl[0].action
    assert a["recall"] is True and a["recall_ticks"] == pcs.RECALL_TICKS_NEAR and a["recall_near"] == 25, a
    assert g2.alarm_on(props), props
    assert m.cavern_seal.get("wait") == abs_tick(s), m.cavern_seal
    # 100 ticks on: still waiting
    s["date"]["tick"] = s["date"]["tick"] + 100
    props, notes, m = g2.run(s, m)
    assert not g2.seals(props)[0].action.get("shut_out")
    # the wait over: locked with shut_out
    m.cavern_seal["wait"] = abs_tick(s) - pcs.RECALL_TICKS_NEAR
    props, notes, m = g2.run(s, m)
    sl = g2.seals(props)
    assert sl and sl[0].action.get("shut_out") is True, sl
    assert "called up and waited on 300 ticks" in sl[0].reason and "let back in by their gate" in sl[0].reason, sl[0].reason


@test("A/C/D: dwarves in another layer than the beast: no alarm, called up by the seal, waited RECALL_TICKS_FAR "
      "(not a refusal, not locked out at once)")
def _():
    s = g2.fort(down=[g2.FISHER])                     # the beast in Cavern2, Zon in Cavern1
    props, notes, m = g2.run(s)
    sl = g2.seals(props)
    assert sl and not sl[0].action.get("shut_out") and not g2.alarm_on(props), [(p.rule, p.action) for p in props]
    assert sl[0].action["recall_ticks"] == pcs.RECALL_TICKS_FAR, sl[0].action
    assert any("calls them up" in n and str(pcs.RECALL_TICKS_FAR) in n for n in notes), notes
    # the far wait over: shut_out
    m.cavern_seal["wait"] = abs_tick(s) - pcs.RECALL_TICKS_FAR - 1
    props, notes, m = g2.run(s, m)
    assert g2.seals(props)[0].action.get("shut_out") is True


@test("nobody below: no recall on the seal; a flier or destroyer with nobody below: locked as before")
def _():
    s = g2.fort(threats=[{"id": 50, "destroyer": True}])
    props, notes, m = g2.run(s)
    sl = g2.seals(props)
    assert sl and "recall" not in sl[0].action, sl[0].action


@test("the seal's 'called up;' answer: dropped from the refusals (asked again at once), no alarm from it, "
      "far-side refusals untouched")
def _():
    m = Memory()
    called = 'seal_cavern:{"type": "seal_cavern", "x": 1}'
    far = 'seal_cavern:{"type": "seal_cavern", "x": 2}'
    m.refusals = {called: {"why": "Zon and 1 other(s) in the caverns: called up; the ways down lock once they are out"},
                  far: {"why": "Kib is down in all caverns: not sealed while a dwarf is on the far side", "at": 5}}
    assert pcs.recall_refused(m) == 1
    assert called not in m.refusals and far in m.refusals
    assert pcs.recall_refused(Memory()) == 0 and pcs.recall_refused(None) == 0
    # in the planner: no alarm for a recall answer alone (nobody the beast can come at)
    s = g2.fort(down=[g2.FISHER])
    m = Memory()
    m.refusals = {called: {"why": "Zon in the caverns: called up; the ways down lock once they are out",
                           "at": abs_tick(s) - 50}}
    props, notes, m = g2.run(s, m)
    assert called not in m.refusals and not g2.alarm_on(props), props


@test("recall_ticks from the config; recall_words says who, how long, who is still below")
def _():
    assert pcs.recall_ticks(True) == 300 and pcs.recall_ticks(False) == 1200
    assert pcs.recall_ticks(True, {"seal_recall_near_ticks": 120}) == 120
    assert pcs.recall_ticks(False, {"seal_recall_far_ticks": "x"}) == 1200
    w = pcs.recall_words({"recall": {"below": 2, "names": ["Goden", "Tun"], "waited": 250,
                                     "lock_why": "Wickedguises came near a way down"}, "left_below": 1})
    assert "2 citizen(s) in the caverns called up (Goden, Tun)" in w and "waited 250 ticks" in w, w
    assert "came near a way down" in w and "1 still below at the lock" in w, w
    assert pcs.recall_words({}) == "" and pcs.recall_words({"ok": True}) == ""


# --- the bridge ----------------------------------------------------------------------

RECALL_FAKES = r"""
local src, G = ...
local R = {burrows = {}, assigned = {}, cleared = 0, filled = 0, next_id = 1}
G.recall = R
local e = setmetatable({}, {__index = _G})
local U = {site_get = function(k, d) return G.saved[k] or d end,
           site_put = function(k, v) G.saved[k] = v end,
           abs_tick = function() return G.now or 0 end,
           name_of_then = function(u) return u.name end}
local S = {find_burrow = function(n) return R.burrows[n] end,
           new_burrow = function(n) local b = {id = R.next_id, name = n}; R.next_id = R.next_id + 1; R.burrows[n] = b; return b end,
           fill_shelter = function(b) R.filled = R.filled + 1; return 40 end}
e.reqscript = function(n)
    if n == 'ai-util' then return U end
    if n == 'ai-society' then return S end
    if n == 'ai-killers' then return {is_held = function(u) return u.held == true end} end
    error('no ' .. n)
end
e.df = {unit = {find = function(id) for _, u in ipairs(G.units) do if u.id == id then return u end end end}}
e.dfhack = {burrows = {setAssignedUnit = function(b, u, on) R.assigned[u.id] = on and b.id or nil end,
                       clearTiles = function() R.cleared = R.cleared + 1 end},
            units = {getReadableName = function(u) return u.name end}}
assert(load(src, 'ai-cavern-recall', 't', e))()
return e
"""


def rig():
    L, E = g2.lua_rig()
    src = (ROOT / "lua" / "ai-cavern-recall.lua").read_text(encoding="utf-8")
    R = L.execute(RECALL_FAKES, src, E.G)
    E.G.mods["ai-cavern-recall"] = R
    return L, E, R


def citizens(L, E, rows):
    g2.place(L, E, rows)
    for i in range(1, len(E.G.units) + 1):
        u = E.G.units[i]
        if u is not None and u.citizen:
            u.military = L.table_from({"squad_id": -1})
            u.burrows = L.table_from([])
            u.mood = -1


@test("lua recall pure parts: member_verdict, near_way (a level counts 3)")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = rig()
    T = lambda v: g2.T(L, v)  # noqa: E731
    assert R.member_verdict(T({})) == "add"
    for k in ("soldier", "patient", "other", "mood", "held", "in_ours"):
        assert R.member_verdict(T({k: True})) == "skip", k
    assert R.member_verdict(T({"member": True})) == "keep"
    assert R.member_verdict(T({"member": True, "other": True})) == "out"
    ways = T([{"x": 10, "y": 10, "z": 20}])
    assert R.near_way(T({"x": 30, "y": 10, "z": 20}), ways, 25)
    assert not R.near_way(T({"x": 30, "y": 10, "z": 22}), ways, 25)        # 20 + 2*3 = 26
    assert not R.near_way(T({}), ways, 25) and not R.near_way(T({"x": 1, "y": 1, "z": 1}), T([]), 25)


@test("lua seal_cavern with recall: those below called up (burrowed), the seal waits; once out it locks; "
      "past recall_ticks: shut_out with the recall said; the seal's open lets exactly them out")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = rig()
    door = E.G.tiles["5,5,21"]
    tiles = g2.T(L, [{"x": 5, "y": 5, "z": 21}])
    opts = g2.T(L, {"beast_zs": [[2, 8]], "beast_ids": [50], "recall": True, "recall_ticks": 300, "recall_near": 25})
    beast = dict(g2.FB, x=60, y=60, z=4)                    # far from the way down (x5 y5 z21)
    citizens(L, E, [g2.DWARF1, g2.DWARF2, beast, g2.HOME])
    E.df["global"].cur_year_tick = 100
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert not r.ok and r.waiting and r.recalling and r.below == 2 and r.called_up == 2, dict(r)
    assert "called up;" in r.error and not door.door_flags.forbidden, r.error
    assert E.G.recall.assigned[1] and E.G.recall.assigned[2] and not E.G.recall.assigned[9], dict(E.G.recall.assigned)
    assert E.SEAL_WATCH.on and E.load_state().seal_plan.recall and E.load_state().seal_plan.recall_ticks == 300
    # Zon came up, Kib still below, 250 ticks on: the watcher waits on (its own recall_ticks, not SEAL_WAIT_TICKS)
    citizens(L, E, [dict(g2.DWARF1, z=30, group=1), g2.DWARF2, beast, g2.HOME])
    E.df["global"].cur_year_tick = 350
    r = E.seal_watch_beat()
    assert not r.ok and r.recalling and r.below == 1, dict(r)
    # past the wait: locked with shut_out; the recall on the result
    E.df["global"].cur_year_tick = 420
    r = E.seal_watch_beat()
    assert r.ok and r.locked == 1 and r.shut_out_who == "Kib" and door.door_flags.forbidden, dict(r)
    assert r.recall.below == 1 and r.left_below == 1 and "300 ticks is over" in r.recall.lock_why, dict(r.recall)
    # opened: exactly the called-up let out, the burrow's tiles cleared
    E.seal_cavern("all caverns", g2.T(L, []), True, False)
    assert not E.G.recall.assigned[1] and not E.G.recall.assigned[2], dict(E.G.recall.assigned)
    st = R.status()
    assert not st.on and st.members == 0 and st.last.released == 2, dict(st)


@test("lua recall: the beast near a way down locks at once; everyone up locks without shut_out; a soldier "
      "or a dwarf in a mood is not burrowed (nor waited on); a dry run burrows nobody")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = rig()
    door = E.G.tiles["5,5,21"]
    tiles = g2.T(L, [{"x": 5, "y": 5, "z": 21}])
    opts = g2.T(L, {"beast_zs": [[2, 8]], "beast_ids": [50], "recall": True, "recall_ticks": 1200, "recall_near": 25})
    near = dict(g2.FB, x=8, y=8, z=18)                      # 3 across, 3 levels: 3 + 9 = 12 tiles off
    citizens(L, E, [g2.DWARF2, near, g2.HOME])
    E.df["global"].cur_year_tick = 100
    r = E.seal_cavern("all caverns", tiles, False, True, 1, 20, False, opts)    # dry run first
    assert not E.G.recall.assigned[2] and not door.door_flags.forbidden
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.ok and r.locked == 1 and r.shut_out_who == "Kib", dict(r)
    assert "came near a way down" in r.recall.lock_why and r.recall.called_up == 1, dict(r.recall)
    E.seal_cavern("all caverns", g2.T(L, []), True, False)
    # everyone already up: locked at once, no shut_out, no recall
    citizens(L, E, [g2.HOME, dict(g2.FB, x=60, y=60)])
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.ok and r.locked == 1 and not r.shut_out and r.recall is None, dict(r)
    E.seal_cavern("all caverns", g2.T(L, []), True, False)
    # a soldier and a moody dwarf below: neither burrowed (still waited on)
    citizens(L, E, [g2.DWARF1, g2.DWARF2, dict(g2.FB, x=60, y=60), g2.HOME])
    for i in range(1, len(E.G.units) + 1):
        u = E.G.units[i]
        if u is not None and u.id == 1:
            u.military = L.table_from({"squad_id": 3})
        if u is not None and u.id == 2:
            u.mood = 2
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    # (fb-round fix) nobody the burrow can hold: no wait on them, locked with shut_out
    assert r.ok and r.recall.below == 2 and r.recall.called_up == 0 and r.recall.recallable == 0, dict(r)
    assert not E.G.recall.assigned[1] and not E.G.recall.assigned[2]


@test("lua: the files compile under Lua 5.3; the watcher's plan drop with nothing sealed lets them out")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = rig()
    tiles = g2.T(L, [{"x": 5, "y": 5, "z": 21}])
    opts = g2.T(L, {"beast_zs": [[2, 8]], "beast_ids": [50], "recall": True, "recall_ticks": 300})
    citizens(L, E, [g2.DWARF2, dict(g2.FB, x=60, y=60), g2.HOME])
    E.df["global"].cur_year_tick = 100
    r = E.seal_cavern("all caverns", tiles, False, False, 1, 20, False, opts)
    assert r.waiting and E.G.recall.assigned[2]
    E.df["global"].cur_year_tick = 100 + int(E.SEAL_PLAN_STALE) + 10
    r = E.seal_watch_beat()
    assert r.skipped == "the seal plan is stale" and not E.G.recall.assigned[2], dict(r)



@test("(0.109.1) those the work leash holds (AI near gates) are called up as anyone, and taken out of it: the seal waits for "
      "them; one in another burrow is not")
def _():
    if g2.LuaRuntime is None:
        skip("lupa not installed")
    L, E, R = rig()
    citizens(L, E, [g2.DWARF1, g2.DWARF2, dict(g2.FB, x=60, y=60, z=4), g2.HOME])
    G = E.G
    L.execute("""local G = ...; local R = G.recall
        R.burrows['AI near gates'] = {id = 70, name = 'AI near gates'}
        R.forgot = 0
        G.units[1].burrows, G.units[2].burrows = {70}, {70, 71}""", G)
    log = L.execute("""local R, G = ...; local log = {}
        R.dfhack.burrows.setAssignedUnit = function(b, u, on)
            table.insert(log, b.id .. (on and '+' or '-') .. u.id)
            G.recall.assigned[u.id] = on and b.id or nil end
        return log""", R, G)
    below = L.table_from([G.units[1], G.units[2]])
    r = R.call_up(below, True)
    assert r.recallable == 1 and r.added == 1 and not list(log.values()), dict(r)
    r = R.call_up(below, False)
    u = G.units[1].id
    assert r.recallable == 1 and r.added == 1 and r.skipped == 1 and sorted(log.values()) == sorted([f"70-{u}", f"1+{u}"]), list(log.values())
    # the seal: it waits for the leashed one
    door = G.tiles["5,5,21"]
    opts = g2.T(L, {"beast_zs": [[2, 8]], "beast_ids": [50], "recall": True, "recall_ticks": 300, "recall_near": 25})
    E.df["global"].cur_year_tick = 100
    r = E.seal_cavern("all caverns", g2.T(L, [{"x": 5, "y": 5, "z": 21}]), False, False, 1, 20, False, opts)
    assert r.waiting and r.recalling and not door.door_flags.forbidden, dict(r)


if __name__ == "__main__":
    finish()
