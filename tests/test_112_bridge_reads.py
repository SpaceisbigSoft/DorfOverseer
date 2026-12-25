"""(0.112 4.8) What the brain read under a name the bridge never wrote (found by tests/test_112_bridge_both_sides.py).

    python tests/test_112_bridge_reads.py
"""

from __future__ import annotations

import sys

from harness import ROOT, finish, test

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
from planner_config import PLANNER_CONFIG as CFG  # noqa: E402


@test("bones are in `needs`: the ruler's craft and arms stances use them")
def _():
    import ruler_stance as R
    s = {"buildings": {"workshops": {"Craftsdwarfs": 1}}, "stocks": {"wood": 0, "boulders": 0}, "needs": {"bones": 40}, "supplies": {},
         "stone_use": {}, "military": {"gear": {"bolts": 10}, "squads": [{"id": 1, "members": 10, "ai_uniform": "leather crossbow"}]}}
    assert "bone_bolts" in [x[0] for x in R._arm(s, 60)] and "bone_crafts" in [x[0] for x in R._craft(s, 60)]


@test("a siege is `disposal.siege`: nothing is given up as stuck in one")
def _():
    import fresh_start
    why, threat = fresh_start.calm_verdict({"others_on_map": {"threats": []}, "disposal": {"siege": True}})
    assert "a siege" in why and threat is True, (why, threat)
    import thinking
    assert "under siege" in str(thinking.danger({"others_on_map": {"threats": []}, "disposal": {"siege": True}}))


@test("a hospital is in `locations.count`: a peaceful fort of 50 with one wants water in it")
def _():
    from planner_wells_caverns import cavern_well_need
    s = {"dwarves": {"total": 50}, "stocks": {"drink": 900}, "locations": {"count": {"HOSPITAL": 1}}}
    assert "hospital" in cavern_well_need(s, dict(CFG), 0)
    s["locations"]["count"] = {"TEMPLE": 1}
    assert cavern_well_need(s, dict(CFG), 0) == ""


@test("thirst deaths are rows: counted")
def _():
    import calibrate
    import inspect
    f = next(f for n, f in vars(calibrate).items() if callable(f) and "a fort in a pinch" in (inspect.getdoc(f) or ""))
    a, b = f({"thirst": {"deaths": []}}), f({"thirst": {"deaths": [{"id": 1}, {"id": 2}]}})
    assert a != b, (a, b)


@test("levers at a gate are ids: counted, and whose they are is not guessed")
def _():
    from scorecard import lever_counts
    ents = [{"equipment": [{"id": 5, "levers": [7, 8]}, {"id": 6, "levers": [8]}]}]
    assert lever_counts({}, ents, True) == (2, None)
    assert lever_counts({}, [{"equipment": [{"levers": [{"id": 7, "name": "AI gate lever"}, {"id": 9}]}]}], True) == (2, 1)


@test("a lever's link job is `link`: the audit says that its place can't be walked to")
def _():
    from planner_defence_audit import rows
    s = {"date": {"year": 1, "tick": 0}, "entrances": {"entrances": [], "unlinked_levers": [{"id": 9, "x": 1, "y": 2, "z": 3, "link": {"reach": False}}]}}
    row = next(r for r in rows(s, {}, 0) if r["key"] == "l9")
    assert row["reach"] is False and "walked" in row["why"], row


@test("a cursed dwarf's own squad is known: it never guards his door")
def _():
    src = (ROOT / "lua/ai-threats.lua").read_text(encoding="utf-8")
    assert "squad_id = squad_of(u)" in src


@test("nobody free for a post: not asked, and said; an older bridge is asked as before")
def _():
    from types import SimpleNamespace as NS
    from planner_core import Proposal
    from planner_known import known_rule

    def go(known, **cfg):
        ps, notes = [Proposal("staff", {"type": "staff_location", "location_id": 1, "post": "TAVERN_KEEPER"}, "", 5),
                     Proposal("staff", {"type": "add_posts", "location_id": 1, "posts": ["SCHOLAR"]}, "", 5)], []
        known_rule({"known": known} if known is not None else {}, NS(cfg=cfg), ps, notes)
        return [p.action["type"] for p in ps], notes
    ps, notes = [Proposal("squad_make", {"type": "make_squad"}, "", 3), Proposal("cook", {"type": "train_cook", "release": True}, "", 3)], []
    known_rule({"known": {"refused": {"make_squad": "no dwarf fit to lead a squad", "train_cook": "nobody free"}}}, NS(cfg={}), ps, notes)
    assert [p.action["type"] for p in ps] == ["train_cook"] and "fit to lead" in notes[0], (ps, notes)      # (a release always goes)
    left, notes = go({"staff_free": 0})
    assert left == ["add_posts"] and "nobody is free" in notes[0]
    for k in ({"staff_free": 2}, {}, None, {"error": "x"}):
        assert len(go(k)[0]) == 2 and not go(k)[1], k
    assert len(go({"staff_free": 0}, idle_known_on=False)[0]) == 2


@test("who was taken off lighter days is not asked back while the game keeps him off")
def _():
    import planner_minds as M
    from planner_core import Memory
    row = {"id": 7, "name": "Sazir", "stress": "very_unhappy", "longterm": 45000}
    s = {"date": {"year": 257, "tick": 1000}, "needs": {"stressed": [row]}, "dwarves": {"total": 90}, "minds": {"list": []}}
    ps = []
    M.quiet(s, Memory(), dict(CFG), 90, ps)
    assert [p.action.get("unit_id") for p in ps] == [7], ps
    s["minds"]["out"], ps = [7], []
    M.quiet(s, Memory(), dict(CFG), 90, ps)
    assert ps == []


@test("paper waits for the library only when a citizen can walk to it, and nobody free is counted by the post's own test")
def _():
    try:
        from lupa.lua53 import LuaRuntime
    except ImportError:
        return
    lua = LuaRuntime(unpack_returned_tuples=True)
    src = (ROOT / "lua/ai-paper.lua").read_text(encoding="utf-8")
    a = src.index("function in_reach(jobs)")
    lua.execute("""
        xyz2pos = function(x, y, z) return x end
        dfhack = {items = {getPosition = function(it) return it, 0, 0 end}, maps = {getWalkableGroup = function(x) return x end}}
        reqscript = function() return {citizen_groups = function() return {[5] = true} end} end
    """ + src[a:src.index("\nfunction library_first", a)])
    job = "{items = {[0] = {item = %d}}}"
    assert lua.eval(f"#in_reach({{{job % 5}, {job % 6}}})") == 1 and lua.eval("#in_reach({})") == 0
    posts = (ROOT / "lua/ai-society-posts.lua").read_text(encoding="utf-8")
    body = posts[posts.index("function staff_free"):posts.index("function staff_location")]
    assert "can_staff(u, T, ledger) and u.hist_figure_id ~= -1" in body


@test("the section `known`: what the dry runs refuse, read again after half a day, a wait or a throw told as nothing")
def _():
    try:
        from lupa.lua53 import LuaRuntime
    except ImportError:
        return
    lua = LuaRuntime(unpack_returned_tuples=True)
    lua.execute("""
        NOW, ASKS = 1000, {}
        local M = {['ai-util'] = {now_tick = function() return NOW end, fort_id = function() return 'f' end},
                   ['ai-society'] = {staff_free = function() return 0 end},
                   ['ai-bridge'] = {run_action = function(a)
                       table.insert(ASKS, a)
                       if a.type == 'make_squad' then return {ok = false, rejected = true, error = 'no dwarf fit to lead a squad'} end
                       return {ok = false, rejected = true, waiting = true, error = 'later'}
                   end}}
        reqscript = function(n) return M[n] end
        function break_it() M['ai-bridge'].run_action, M['ai-society'].staff_free = function() error('x') end, function() error('y') end end
    """)
    lua.execute((ROOT / "lua/ai-feat-idle.lua").read_text(encoding="utf-8"))
    k = lua.eval("FEATURE.sections.known()")
    assert k.staff_free == 0 and dict(k.refused) == {"make_squad": "no dwarf fit to lead a squad"}
    assert lua.eval("ASKS[1].dry_run and ASKS[2].dry_run") is True and lua.eval("#ASKS") == 2
    lua.eval("FEATURE.sections.known()")
    assert lua.eval("#ASKS") == 2
    lua.execute("NOW = NOW + 600; break_it()")
    k = lua.eval("FEATURE.sections.known()")
    assert k.staff_free is None and k.refused is None and "y" in k.staff_error


finish()
