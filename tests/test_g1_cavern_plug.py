"""(G1, 2 Dec) The cavern way is never left guarded by its door only.

Fort A, 2 Dec 08:51 (0.105.149): a forgotten beast (a building destroyer)
came up the cavern way and killed ~29 in 3 minutes. Its last report: state
"door_building", guard "door only", door 410 at x111 y156 z137 locked, hatch
374 shut, the drawbridge spot x104 y156 z137 never built and linked; the
seal: "every door and hatch on the way down is locked already". The other
forts' last reports (2 Dec 09:15): B guard "door only" state "breach" (no
bridge_id: breaching on its door only; 21 dead on 29 Nov), E "door only" at
"dig", C and F guard "bridge" (bridge_linked, bridge_up: these held).

Tested here (lua/ai-cavern-plug.lua, lua/ai-cavern-way.lua, lua/ai-threats-
seal.lua, brain/planner_cavern_plug.py, planner_cavern_way, planner_threats):
  * a way opened into the cavern with no drawbridge built and linked: the
    plug (a constructed wall in its tunnel) proposed; walled shut, no job opens it;
  * a forgotten beast / building destroyer on the map, or the seal saying the
    way would not hold: the plug at once (an emergency: no limit, no back-off,
    no strategist hold, never "sealed in");
  * no breach before the drawbridge is built and linked (B's "breach");
  * the plug taken down only once the drawbridge is built and linked;
  * the seal's answer "NOT HELD" for the way, never "locked already".
The Lua tests need lupa (run on the PC): the ones marked "(lupa)".

    python tests/test_g1_cavern_plug.py
"""

from __future__ import annotations

import copy
import importlib.util
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
import harness  # noqa: E402
from harness import test, finish, skip  # noqa: E402

from planner import Memory, PLANNER_CONFIG  # noqa: E402
from planner_core import EMERGENCY, LIMIT_EXEMPT, STEER_PROTECTED, Proposal  # noqa: E402
import planner_cavern_way as CW  # noqa: E402
import planner_cavern_plug as PP  # noqa: E402
import planner_cavern_seal as pcs  # noqa: E402
import hold_classes  # noqa: E402
import overseer_words  # noqa: E402

LUA_DIR = ROOT / "lua"
CFG = dict(PLANNER_CONFIG)


def lua(name: str) -> str:
    return __import__("lua_modules_util").hub_src(name)   # (0.112) a hub's parts with it


# --- the forts' last reports (2 Dec), as fixtures -------------------------------------------------

DOOR_A = {"x": 111, "y": 156, "z": 137, "elevation": 137}
A_WAY = {"state": "door_building", "layer": "Cavern1", "guard": "door only", "gate": "closed", "linked": True,
         "lever_id": 300, "hatch_id": 374, "door_id": 410, "door_locked": True, "door": DOOR_A,
         "top": {"x": 104, "y": 150, "z": 166, "elevation": 166}, "out": {"x": 112, "y": 156, "z": 137},
         "bridge": {"x": 104, "y": 156, "z": 137, "elevation": 137}, "hatch_closed": True,
         "breached": True, "beyond": 0, "dangers": [], "webs": 900,
         "plug": {"x": 105, "y": 156, "z": 137, "elevation": 137, "state": "none", "needed": True}}
B_WAY = {"state": "breach", "layer": "Cavern1", "guard": "rock", "gate": "closed", "linked": True,
         "lever_id": 20, "hatch_id": 21, "door": {"x": 111, "y": 154, "z": 134, "elevation": 134},
         "bridge": {"x": 122, "y": 154, "z": 134, "elevation": 134}, "hatch_closed": True, "doors_free": 2,
         "breached": False, "beyond": 0, "dangers": [],
         "plug": {"x": 121, "y": 154, "z": 134, "elevation": 134, "state": "none"}}
E_WAY = {"state": "dig", "layer": "Cavern1", "guard": "rock", "breached": False}
C_WAY = {"state": "ready", "layer": "Cavern1", "guard": "bridge", "gate": "closed", "linked": True,
         "lever_id": 7, "hatch_id": 8, "door_id": 9, "bridge_id": 11, "bridge_lever_id": 12, "bridge_linked": True,
         "bridge_up": True, "door": {"x": 113, "y": 173, "z": 125, "elevation": 125},
         "bridge": {"x": 113, "y": 165, "z": 125, "elevation": 125}, "hatch_closed": True,
         "breached": True, "beyond": 0, "dangers": [], "webs": 0,
         "plug": {"x": 113, "y": 166, "z": 125, "elevation": 125, "state": "none"}}

BEAST = {"id": 77, "name": "Crawledace", "kind": "forgotten beast", "layer": "Cavern1"}


def state(way, **kw) -> dict:
    s = {"date": {"year": 260, "tick": 50_000, "season": "spring"}, "dwarves": {"total": 40},
         "settings": {}, "buildings": {"workshops": {"Loom": 1}}, "others_on_map": {}, "deep": {}, "threats": {},
         "supplies": {"cloth_kinds": {"silk": 0}}, "lures": {"lures": [], "candidates": []},
         "cavern_way": copy.deepcopy(way)}
    s.update(kw)
    return s


def run(s, memory=None, cfg=None):
    props, notes = [], []
    CW._cavern_way_rule(s, cfg or CFG, props, notes, memory if memory is not None else Memory())
    return props, notes


def with_beast(s):
    s["deep"] = {"dangers": [dict(BEAST)]}
    return s


# --- 1. a door-only way gets its plug --------------------------------------------------------------

@test("A (door_building, door only, no drawbridge): the plug proposed (cavern_way step plug), the words name "
      "the tile; nothing else of the way asked first; with the Rules switch off too")
def _():
    props, notes = run(state(A_WAY))
    assert len(props) == 1, props
    p = props[0]
    assert p.rule == "cavern_way_plug" and p.action == {"type": "cavern_way", "step": "plug"}, p
    assert "the cavern way has no working drawbridge" in p.reason and "walled shut at x105 y156 elevation 137 " \
        "until it does" in p.reason, p.reason
    assert p.priority == 2
    s = state(A_WAY, settings={"rules": {"cavern_way": False}})
    s["rules"] = {"cavern_way": False}
    props, _n = run(s)
    assert props and props[0].rule == "cavern_way_plug", props
    # the given-up drawbridge (the fixway path): the same, said so
    w = dict(A_WAY, state="ready", bridge_given_up={"tick": 1, "why": "its steps took over 15 days"})
    props, _n = run(state(w))
    assert props[0].rule == "cavern_way_plug" and "given up" in props[0].reason, props


@test("a citizen beyond the way and no beast about: the plug waits for them (said); a beast about: placed anyway")
def _():
    w = dict(A_WAY, beyond=1, beyond_first="Urist")
    props, notes = run(state(w))
    assert not any(p.rule.startswith("cavern_way_plug") for p in props), props
    assert any("walled shut once Urist" in n for n in notes), notes
    props, _n = run(with_beast(state(w)))
    assert props[0].rule == "cavern_way_plug_now" and props[0].action.get("urgent") is True, props


@test("walled shut (plug built, needed): no job opens it (the webs wait, said); an open gate shut; the "
      "drawbridge's steps still asked behind it")
def _():
    w = dict(A_WAY, state="bridge", guard="plug", plug=dict(A_WAY["plug"], state="built"))
    props, notes = run(state(w))
    assert len(props) == 1 and props[0].action == {"type": "cavern_way", "step": "build"}, props   # the bridge's step
    w = dict(w, state="ready")
    props, notes = run(state(w))
    assert not any(p.rule == "cavern_way_open" for p in props), props
    assert any("walled shut at x105 y156 elevation 137" in n and "jobs wait" in n for n in notes), notes
    w2 = dict(w, gate="open", open_for="silk")
    props, _n = run(state(w2))
    assert any(p.rule == "cavern_way_shut" for p in props), props


@test("the plug's opening for its builders: shut only for a danger right at the way, not for a beast elsewhere "
      "in the caverns (no flapping)")
def _():
    w = dict(A_WAY, gate="open", open_for="plug", plug=dict(A_WAY["plug"], state="planned"))
    props, notes = run(with_beast(state(w)))
    assert not any(p.rule == "cavern_way_shut" for p in props), props
    assert any("waits for its builders" in n for n in notes), notes
    # the drawbridge's steps under way (bridge_building): the gate section's own words
    props, notes = run(with_beast(state(dict(w, state="bridge_building", joined=[{"x": 1}]))))
    assert not any(p.rule == "cavern_way_shut" for p in props) and any("plug's builders" in n for n in notes), notes
    w = dict(w, dangers=[{"id": 77, "name": "Crawledace", "d": 6}])
    props, _n = run(with_beast(state(w)))
    assert any(p.rule == "cavern_way_shut" for p in props), props


@test("loud: no tunnel tile takes the plug (error) or its builders can't reach it (the seal holds the hatch, no "
      "fort level joins the column): the player is told; the seal's reason says so")
def _():
    from planner_core import NEEDS_YOU
    from planner_threats import seal_open_words
    w = dict(A_WAY, plug={"state": "none", "needed": True, "error": "no free tunnel tile on the fort side of the "
                                                                    "door takes the plug"})
    props, notes = run(with_beast(state(w)))
    assert not any(p.rule.startswith("cavern_way_plug") for p in props), props
    assert any(n.startswith(NEEDS_YOU) and "wall its tunnel by hand" in n for n in notes), notes
    assert "wall it by hand" in seal_open_words({"cavern_way": w}, [], [], 0)
    why = "no fort level reaches the way's column and the seal holds its hatch shut"
    w = dict(A_WAY, plug=dict(A_WAY["plug"], unreachable=why))
    props, notes = run(with_beast(state(w)))
    assert props[0].rule == "cavern_way_plug_now", props          # placed all the same (built once reachable)
    assert any(n.startswith(NEEDS_YOU) and why in n for n in notes), notes
    assert why in seal_open_words({"cavern_way": w}, [], [], 0)
    src = lua("ai-cavern-plug.lua")
    assert "function reach(d)" in src and "out.plug.reach, out.plug.unreachable = reach(d)" in src
    # a planned door (pending construction) locks nothing: never door_locked
    assert "if st.door and st.door.built then" in lua("ai-cavern-way.lua")


# --- 2. the emergency --------------------------------------------------------------------------------

@test("a forgotten beast on the map (deep dangers, the threats rows, a destroyer row, the seal not holding): "
      "cavern_way_plug_now at once, urgent, priority 0")
def _():
    for extra in ({"deep": {"dangers": [dict(BEAST)]}},
                  {"others_on_map": {"threats": [{"id": 77, "name": "Crawledace", "kinds": ["ForgottenBeast"]}]}},
                  {"others_on_map": {"threats": [{"id": 5, "name": "a wrecker", "destroyer": 2}]}},
                  {"threats": {"sealed": {"all caverns": {"holds": False, "destroyer": "Crawledace"}}}}):
        props, _n = run(state(A_WAY, **extra))
        assert len(props) == 1 and props[0].rule == "cavern_way_plug_now", (extra, props)
        assert props[0].action == {"type": "cavern_way", "step": "plug", "urgent": True}, props
        assert props[0].priority == 0 and "at once" in props[0].reason, props[0].reason


@test("the emergency is exempt: EMERGENCY (no action limit, no refusal back-off, no strategist hold), the "
      "attempt ledger skips it, the never gate passes it (it walls no surface way), a defence step")
def _():
    from planner_attempts import _skip
    from planner_never import gate
    assert "cavern_way_plug_now" in EMERGENCY and "cavern_way_plug_now" in LIMIT_EXEMPT
    assert "cavern_way_plug_now" in STEER_PROTECTED and "cavern_way_plug" in STEER_PROTECTED
    p = Proposal("cavern_way_plug_now", {"type": "cavern_way", "step": "plug", "urgent": True}, "x", 0)
    assert _skip(p) is True
    s = with_beast(state(A_WAY))
    s["entrances"] = {"entrances": [{"id": 1, "kind": "surface", "closed": False}]}
    passed, blocked = gate([p], s, Memory())
    assert passed == [p] and not blocked, blocked
    assert hold_classes.step_class(p) == hold_classes.DEFENCE
    assert hold_classes.step_class(Proposal("cavern_way_plug", p.action, "x", 2)) == hold_classes.DEFENCE
    assert "wall the cavern way" in overseer_words.short(p.action) and "drawbridge" in overseer_words.short(p.action)
    # the Switch holds nothing here (no Switch): the cooldown is the emergency's short one
    assert CFG["cavern_way_plug_now_cooldown_ticks"] <= 25


# --- 3. no breach before the drawbridge --------------------------------------------------------------

@test("B ('breach', no drawbridge built and linked): the breach is not asked (said); with the drawbridge linked "
      "it is; an older bridge's report (no 'breached') as before")
def _():
    props, notes = run(state(B_WAY))
    assert not any(p.action.get("step") == "build" for p in props), props
    assert any("waits: its drawbridge is not built and linked" in n for n in notes), notes
    shut = {"complete": True, "closed": True, "n_open": 0, "open": []}      # (0.106 caverns) every other way shut
    props, _n = run(state(dict(B_WAY, bridge_linked=True, bridge_id=30, guard="bridge", ways=shut)))
    assert any(p.action == {"type": "cavern_way", "step": "build", "next": "breach 30"} for p in props), props
    old = {k: v for k, v in dict(B_WAY, ways=shut).items() if k not in ("breached", "plug")}
    props, _n = run(state(old))
    assert any(p.action == {"type": "cavern_way", "step": "build"} for p in props), props
    # an older way's last tile marked before its drawbridge: the mark taken off at once
    props, _n = run(state(dict(B_WAY, state="breach_unmark")))
    assert len(props) == 1 and props[0].action == {"type": "cavern_way", "step": "build"} and props[0].priority == 1
    props, notes = run(state(dict(B_WAY, state="bridge_given_up", bridge_given_up={"why": "x"})))
    assert not props and any("not opened without it" in n for n in notes), notes
    # E at 'dig': no plug, the way's own step; the drawbridge's steps before the breach ask no job
    props, _n = run(state(E_WAY))
    assert all(not p.rule.startswith("cavern_way_plug") for p in props), props
    w = dict(B_WAY, state="bridge_building", joined=[{"x": 1, "y": 1, "z": 1}])
    props, _n = run(state(w))
    assert not props, props


@test("lua status: before the breach the drawbridge's steps (bridge_state) and only then 'breach'; a marked last "
      "tile unmarked; the breach lowers the drawbridge for the diggers (set_pieces)")
def _():
    cw = lua("ai-cavern-way.lua")
    st = cw[cw.index("function status(d)"):cw.index("-- (fb round) A drawbridge raised")]
    nb = st[st.index("if not out.breached then"):st.index("pcall(function() out.plug")]
    assert nb.index("bridge_state(d, out, bs, G)") < nb.index("'breaching' or 'breach'"), nb
    assert "'breach_unmark'" in nb and "'bridge_given_up'" in nb
    b = cw[cw.index("elseif st.state == 'breach' then"):cw.index("elseif st.state == 'breach_unmark'")]
    assert "set_pieces(st, false, false)" in b and b.index("set_pieces") < b.index("qf_try('dig'")
    assert "reqscript('ai-cavern-plug').unmark(plan.door, dry_run)" in cw


# --- 4. the plug taken down only once the drawbridge works --------------------------------------------

@test("C/F (bridge built and linked): no plug; a plug still standing then: the build step takes it down; a plug "
      "built while the drawbridge isn't linked yet: never taken down")
def _():
    props, _n = run(state(C_WAY))
    assert not any(p.rule.startswith("cavern_way_plug") for p in props), props
    w = dict(C_WAY, plug=dict(C_WAY["plug"], state="built"))
    props, _n = run(state(w))
    assert len(props) == 1 and props[0].action == {"type": "cavern_way", "step": "build"}, props
    assert "taken down" in props[0].reason and "built and linked" in props[0].reason
    # not linked yet (bridge_link): the plug stays; the way's step is the link
    w = dict(A_WAY, state="bridge_link", mechanisms=5, bridge_id=11, guard="plug",
             plug=dict(A_WAY["plug"], state="built"))
    props, _n = run(state(w))
    assert all("taken down" not in p.reason for p in props), props
    w = dict(C_WAY, gate="open", plug=dict(C_WAY["plug"], state="removing"))      # (0.110 r2: shut on its builder, it is opened again)
    props, notes = run(state(w))
    assert not props and any("being taken down" in n for n in notes), (props, notes)
    src = lua("ai-cavern-plug.lua")
    stp = src[src.index("function step("):src.index("-- The action (cavern_way step 'plug')")]
    assert "if held(st) then return remove(d, st, p, dry_run, t) end" in stp
    rm = src[src.index("local function remove("):src.index("-- build_step's plug step")]
    assert "if not st.bridge_up then return nil end" in rm and rm.index("bridge_up") < rm.index("designateRemove")
    assert "st.bridge.built == true and st.bridge_linked == true" in src


# --- 5. the seal: "NOT HELD", never "locked already" --------------------------------------------------

@test("the seal's reason: the door-only way NOT HELD and the plug named as the answer; walled shut: not open")
def _():
    from planner_threats import seal_open_words
    s = {"cavern_way": dict(A_WAY)}
    w = seal_open_words(s, [], [], 0)
    assert "NOT HELD" in w and "walled shut at x105 y156 elevation 137" in w and "only its door holds it" in w, w
    s["cavern_way"]["plug"] = dict(A_WAY["plug"], state="planned")
    assert "waits for its builders" in seal_open_words(s, [], [], 0)
    s = {"cavern_way": dict(A_WAY, guard="plug", plug=dict(A_WAY["plug"], state="built"))}
    assert seal_open_words(s, [], [], 0) == ""
    assert seal_open_words({"cavern_way": dict(E_WAY)}, [], [], 0) == ""        # rock: not opened yet


@test("the seal's reply 'NOT HELD' in the planner: the refusal dropped (the seal asked again at once), its tick "
      "kept; the plug then an emergency even with no beast row")
def _():
    m = Memory()
    m.refusals = {"seal_cavern:all caverns": {"n": 1, "at": 49_000, "until": 99_999,
                                              "why": "the way down is 1 open or lost (the cavern way NOT HELD: no "
                                                     "working drawbridge, its door alone does not hold"}}
    s = state(A_WAY)
    props, _n = run(s, m)
    assert props[0].rule == "cavern_way_plug_now", props        # on the refusal itself
    from planner_core import abs_tick
    assert pcs.not_held_refused(m, abs_tick(s)) == 1 and not m.refusals
    assert pcs.seal_book(m)["not_held"] == abs_tick(s)
    props, _n = run(s, m)
    assert props[0].rule == "cavern_way_plug_now" and "the seal said" in props[0].reason, props
    src = (ROOT / "brain" / "planner_threats.py").read_text(encoding="utf-8")
    assert "pcs.not_held_refused(memory, now)" in src


@test("lua seal: the cavern way's plug looked at with the drawbridge; a way that would not hold goes on "
      "open_or_lost (never 'locked already'), the result says way_held / way_plug, seal_holds false")
def _():
    src = lua("ai-threats-seal.lua")
    i = src.index("reqscript('ai-cavern-plug').seal_plug(dry_run, layer)")
    blk = src[i:i + 400]
    assert "table.insert(open_or_lost, {why = cw_plug.unheld, at = 'the cavern way'})" in blk, blk
    assert src.index("seal_plug(dry_run, layer)") < src.index("local lost_n = #open_or_lost")
    assert "r.way_plug = cw_plug.plug" in src and "if cw_plug.unheld then r.seal_holds = false end" in src
    pl = lua("ai-cavern-plug.lua")
    sp = pl[pl.index("function seal_plug("):pl.index("-- The last tile into the cavern unmarked")]
    assert "'NOT HELD:" in sp and "step(d, st, dry_run, now(), true, true)" in sp      # urgent, the gate left to the seal
    # the words fit the refusal book's 120 characters
    why = ("the way down is 1 open or lost (the cavern way NOT HELD: no working drawbridge, its door alone does "
           "not hold")
    assert why[:120].find(pcs.NOT_HELD) > 0


# --- wiring ---------------------------------------------------------------------------------------

@test("wiring: the module listed, the action's plug step and its dry run, the hooks in the way, sizes")
def _():
    assert "'ai-cavern-plug'," in lua("ai-bridge.lua")
    cat = lua("ai-bridge-catalog.lua") + lua("ai-bridge-dry.lua")
    assert "elseif a.step == 'plug' then" in cat and "reqscript('ai-cavern-plug').act({urgent = a.urgent == true}, " \
        "a.dry_run == true)" in cat
    from selftest_dry import ARGS
    assert {"step": "plug", "urgent": True} in ARGS["cavern_way"](None)
    cw = lua("ai-cavern-way.lua")
    assert "reqscript('ai-cavern-plug').step(d, st, dry_run, t)" in cw
    assert "reqscript('ai-cavern-plug').report(out, d, st, off)" in cw
    assert "plugged = true, error = 'the way is walled shut (the plug) until its drawbridge works'" in cw
    pl = lua("ai-cavern-plug.lua")
    assert "--@ module = true" in pl and "PLUG_TEXT = 'Cw'" in pl
    for f in ("ai-cavern-way.lua", "ai-cavern-plug.lua", "ai-threats-seal.lua", "ai-bridge-catalog.lua",
              "ai-bridge.lua"):
        assert len((LUA_DIR / f).read_bytes().replace(b"\r", b"")) < 60_000, f


# --- the Lua side (lupa: run on the PC) ------------------------------------------------------------

def _quiet(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tests" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    real = harness.test
    harness.test = lambda *_a, **_k: (lambda fn: fn)
    try:
        spec.loader.exec_module(mod)
    finally:
        harness.test = real
    return mod


SITE = "ai-overseer/cavern-way"
PLUG_LOADER = r"""
local W, src = ...
local env = W.env
local real = env.reqscript
local penv = setmetatable({}, {__index = env})
penv.reqscript = function(n)
    if n == 'ai-cavern-way' then return env end
    if n == 'ai-threats' then return {load_state = function() return {sealed = W.sealed or {}} end} end
    return real(n)
end
assert(load(src, 'ai-cavern-plug', 't', penv))()
env.reqscript = function(n) if n == 'ai-cavern-plug' then return penv end return real(n) end
W.removed = {}
env.dfhack.constructions = {designateRemove = function(p) W.removed[#W.removed + 1] = p.x; return true end}
env.dfhack.buildings.deconstruct = function(b) W.gone = b.id; return true end
env.COLOR_LIGHTRED = 12
return penv
"""


def plug_world(door_built=False, dug=True):
    """B's scaled way (tests/test_fb_stair.py: tunnel x9..x2 at z5, the drawbridge spot x9, the door x2) with
    ai-cavern-plug loaded: its plug spot is x8. door_built False: A (door_building); dug False: the last tile
    still rock (B before its breach)."""
    ST = _quiet("test_fb_stair")
    lua_rt, w = ST.cw_world()
    plan, lever, hatch, door = w.way(False)
    if door_built is not None:
        w.mk("Door", 2, 10, 5, ST.T(lua_rt, {"built": door_built}))
    if not dug:
        w.set(2, 10, 5, "WALL")
    w.site[SITE].door_id = None
    plug = lua_rt.execute(PLUG_LOADER, w, lua("ai-cavern-plug.lua"))
    return ST, lua_rt, w, plug, hatch


@test("(lupa) A: door_building on its door only: build_step's first step is the plug (dry run places nothing; "
      "then 'Cw' at the tunnel's 2nd tile, on record); the report says plug none->planned, needed, breached")
def _():
    ST, L, w, plug, hatch = plug_world()
    T, py = ST.T, ST.py
    st = py(w.env.status(w.site[SITE]))
    assert st["state"] == "door_building" and st["breached"] is True and st["plug"]["built"] is False, st
    r = py(w.env.build_step(T(L, {}), True))
    assert r["stage"] == "plug" and r["dry_run"] is True and (r["x"], r["y"], r["z"]) == (8, 10, 5), r
    assert py(w.placed) == []
    r = py(w.env.build_step(T(L, {}), False))
    assert r["stage"] == "plug_placed", r
    assert py(w.placed)[-1] == {"mode": "build", "text": "Cw", "x": 8, "y": 10, "z": 5}, py(w.placed)
    assert py(w.site[SITE].plug)["x"] == 8
    w.mk("Construction", 8, 10, 5, T(L, {"built": False}))
    rep = py(w.env.report(T(L, {"list": []})))
    assert rep["plug"]["state"] == "planned" and rep["plug"]["needed"] is True and rep["breached"] is True, rep
    assert rep["guard"] == "door only", rep


@test("(lupa) walled shut: the door's steps skipped (it stands beyond the plug), the drawbridge's go on; guard "
      "'plug'; set_gate refuses to open; the action says 'walled shut already'")
def _():
    ST, L, w, plug, hatch = plug_world()
    T, py = ST.T, ST.py
    w.site[SITE].plug = T(L, {"x": 8, "y": 10, "z": 5})
    w.set(8, 10, 5, "WALL", T(L, {"material": "CONSTRUCTION"}))
    st = py(w.env.status(w.site[SITE]))
    assert st["state"] == "bridge" and st["plug"]["built"] is True, st
    rep = py(w.env.report(T(L, {"list": []})))
    assert rep["guard"] == "plug" and rep["plug"]["state"] == "built", rep
    r = py(w.env.set_gate(True, "silk", False))
    assert r.get("plugged") is True and r["ok"] is False, r
    r = py(plug.act(T(L, {}), False))
    assert r.get("nothing_to_do") is True and "walled shut already" in r["error"], r


@test("(lupa) the plug taken down only once the drawbridge is built, linked and raised (designateRemove at x8); "
      "not before (bridge built, lever unlinked)")
def _():
    ST, L, w, plug, hatch = plug_world(door_built=True)
    T, py = ST.T, ST.py
    w.site[SITE].plug = T(L, {"x": 8, "y": 10, "z": 5})
    w.set(8, 10, 5, "WALL", T(L, {"material": "CONSTRUCTION"}))
    br = w.mk("Bridge", 9, 10, 5)
    lv2 = w.mk("Trap", 12, 12, 20, T(L, {"trap_type": "Lever"}))
    w.site[SITE].bridge_lever = T(L, {"x": 12, "y": 12, "z": 20})
    r = py(w.env.build_step(T(L, {}), False))
    assert r["stage"] == "bridge_linking" and py(w.removed) == [], (r, py(w.removed))
    # linked, built lowered: the way raises it first, the plug then
    st = py(w.env.status(w.site[SITE]))
    assert st["state"] == "ready" and st["bridge_linked"] is True, st
    r = py(w.env.build_step(T(L, {}), False))
    assert py(w.removed) == [] and br.gate_flags.raised is True, (r, py(w.removed))
    r = py(w.env.build_step(T(L, {}), False))
    assert r["stage"] == "plug_removing" and py(w.removed) == [8], (r, py(w.removed))
    assert lv2 is not None


@test("(lupa) B before its breach: the drawbridge's steps first (state bridge), the last tile's mark taken off "
      "(breach_unmark), the breach only with the drawbridge linked (the bridge lowered for the diggers)")
def _():
    ST, L, w, plug, hatch = plug_world(door_built=None, dug=False)
    T, py = ST.T, ST.py
    st = py(w.env.status(w.site[SITE]))
    assert st["state"] == "bridge" and st["breached"] is False, st
    w.set(2, 10, 5, "WALL", T(L, {"designated": True}))
    assert py(w.env.status(w.site[SITE]))["state"] == "breach_unmark"
    r = py(w.env.build_step(T(L, {}), True))
    assert r["stage"] == "breach_unmark" and r["dry_run"] is True, r
    w.set(2, 10, 5, "WALL")
    br = w.mk("Bridge", 9, 10, 5)
    lv2 = w.mk("Trap", 12, 12, 20, T(L, {"trap_type": "Lever"}))
    w.site[SITE].bridge_lever = T(L, {"x": 12, "y": 12, "z": 20})
    w.links[br.id] = T(L, [lv2.id])
    br.gate_flags.raised = True
    st = py(w.env.status(w.site[SITE]))
    assert st["state"] == "breach", st
    U = w.env.reqscript("ai-util")
    U.item_free = lambda it: True
    w.env.reqscript("ai-builder").qf_try = lambda *a: True
    w.env.df["global"].world.items = T(L, {"other": {"DOOR": [{}]}})
    # (0.106 caverns) the ways check not loaded: no breach on what isn't known; with every way shut: the breach
    r = py(w.env.build_step(T(L, {}), False))
    assert r["ok"] is False and "could not be checked" in r["error"] and br.gate_flags.raised is True, r
    L.eval("function(env) local real = env.reqscript; env.reqscript = function(n) if n == 'ai-cavern-ways' then "
           "return {breach_gate = function() return nil end, report = function() end} end return real(n) end end")(w.env)
    r = py(w.env.build_step(T(L, {}), False))
    assert r["stage"] == "breach" and br.gate_flags.raised is False and hatch.door_flags.closed is False, r
    rep = py(w.env.report(T(L, {"list": []})))
    assert rep["guard"] == "bridge", rep


@test("cell_state: the plug's constructed wall on a tunnel tile reads dug (never 'dig' again, PC run 0.105.150)")
def _():
    cw = lua("ai-cavern-way.lua")
    cs = cw[cw.index("function cell_state(read, c)"):cw.index("-- == The game side ==")]
    assert "(c.part == 'tunnel' and t.material == 'CONSTRUCTION')" in cs, cs


@test("(lupa) the seal's look: A 'NOT HELD' (placed now, urgent, the gate left alone); walled shut: held 'plug'; "
      "C: held 'bridge'; not opened yet: held 'rock'")
def _():
    ST, L, w, plug, hatch = plug_world()
    T, py = ST.T, ST.py
    w.site[SITE].open_for = None
    r = py(plug.seal_plug(False, "all caverns"))
    assert "NOT HELD" in r["unheld"] and r["plug"]["stage"] == "plug_placed" and r["plug"]["urgent"] is True, r
    assert hatch.door_flags.closed is True
    w.set(8, 10, 5, "WALL", T(L, {"material": "CONSTRUCTION"}))
    assert py(plug.seal_plug(False, "all caverns"))["held"] == "plug"
    ST, L, w, plug, hatch = plug_world(door_built=None, dug=False)
    assert py(plug.seal_plug(False, "all caverns"))["held"] == "rock"


if __name__ == "__main__":
    finish()
