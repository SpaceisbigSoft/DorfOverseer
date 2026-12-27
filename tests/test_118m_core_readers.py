"""(0.118, core) What the outside readers found in the joined 0.118 and the code bore out.

    python tests/test_118m_core_readers.py
"""

from __future__ import annotations

import copy
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain"), str(ROOT / "tools")]
import harness  # noqa: E402
from harness import finish, test  # noqa: E402


def borrow(name):
    """A test file's helpers; its own results are not ours."""
    had, end = list(harness.RESULTS), harness.finish
    harness.finish = lambda: None
    try:
        return __import__(name)
    finally:
        harness.finish = end
        harness.RESULTS[:] = had


CW = borrow("test_118_core_whole")
GB = borrow("test_118_ground_barren")
CF = borrow("test_118_care_folk")
HW = borrow("test_118_hands_work")
import idle_rules as I  # noqa: E402
import planner_barren as PB  # noqa: E402
from actuator_claims import urgent_alone  # noqa: E402
from effects.ledger_118 import _depot_step  # noqa: E402
from planner_core import PLANNER_CONFIG as CFG, Memory, Proposal  # noqa: E402

DAY = 1200


@test("another danger than the one the strategist waited for goes first too; the same one again: the strategist is asked")
def _():
    asked, now = [], []

    def review(*a, **k):
        asked.append(1)
        raise ValueError("enough")
    alarm = Proposal("threat_alert", {"type": "civ_alert", "on": True}, "enemies", 0)
    gates = Proposal("gates", {"type": "close_threatened_gates"}, "enemies at the gate", 0)
    assert {alarm.rule, gates.rule} <= set(CW.OC.EMERGENCY)
    g = CW.RP.Game(CW.RP.base(mode="autopilot"))
    CW.OC.REVIEW_WAITED.clear()
    with CW.patched(CW.OC, maybe_review=review), CW.patched(CW.OC.ruler_loop, planned=lambda *a: (copy.deepcopy(now), [])):
        for ps, want in (([alarm], 0), ([gates], 0), ([alarm, gates], 1)):
            now[:] = ps
            CW.RP.cycle(g, backend=object())
            assert len(asked) == want, (ps, asked)
            g.base["date"]["tick"] += DAY


@test("an odd answer to danger (a squad id that is no id) stops neither the limits nor the other answers")
def _():
    odd = Proposal("threat_alert", {"type": "squad_orders", "squad_ids": [{"x": 1}], "squad_id": {"x": 1}, "kill": [4]}, "odd", 0)
    alarm = Proposal("gates", {"type": "close_threatened_gates"}, "enemies", 0)
    assert [p.rule for p in urgent_alone([odd, alarm])] == ["gates"]
    s = CW.quiet()
    allowed, held = CW.PS.select([odd, alarm], s, Memory(), dict(CFG))
    assert "gates" in [p.rule for p in allowed], (allowed, held)


def _barren(day, m, errors=None, others=(), **society):
    s = GB.fort(day=day, food=0)
    s["others_on_map"]["tame_animals"] = 5
    s["_errors"] = errors or {}
    if errors:
        s["society"] = {}
    s["society"].update(society)
    PB.known(s, m, CFG)
    out = list(others)
    PB.herd_rule(s, NS(cfg=CFG, memory=m), out, [])
    return [p.action for p in out if p.rule.startswith("barren")]


def _grassless():
    m = GB.remembers(GB.fort())
    m.pasture_failure = "no living grass the dwarves can walk to near the fort's surface entrances"
    return m


@test("grazers without grass: a report that failed doesn't begin their fourteen days anew; none waiting any more does")
def _():
    m = _grassless()
    _barren(130, m, grazers_unpastured=4)
    began = m.ext["barren"]["grass"]
    _barren(137, m, {"society": "failed"})
    assert m.ext["barren"]["grass"] == began
    _barren(138, m, grazers_unpastured=0)
    assert "grass" not in m.ext["barren"]


@test("a grazer refused by the butcher costs no six days, and the dwarves who starve get another animal; an animal on its way: asked again")
def _():
    m, one = _grassless(), {"type": "slaughter_one", "starving": True}
    now = 250 * 403200 + 145 * DAY
    _barren(130, m, grazers_unpastured=1)
    assert _barren(145, m, grazers_unpastured=1) == [one]
    PB.record(one, {"ok": False, "rejected": True, "waiting": True, "error": "1 animal(s) already wait for the butcher"}, m, now)
    assert _barren(145, m, grazers_unpastured=1) == [one]
    PB.record(one, {"ok": False, "rejected": True, "error": "no grazing animal without a pasture that may go to the butcher"}, m, now)
    assert _barren(146, m, grazers_unpastured=1) == [dict(one, any=True)]
    assert _barren(160, m, grazers_unpastured=1) == [one], "the grazers are asked about again"
    PB.record(one, {"ok": True}, m, now + 15 * DAY)
    assert _barren(161, m, grazers_unpastured=1) == []


@test("a wish for soap that is refused every time doesn't stand before the starving herd")
def _():
    m = _grassless()
    _barren(130, m, grazers_unpastured=4)
    soap = Proposal("slaughter", {"type": "slaughter_one"}, "soap", 4)
    assert _barren(145, m, others=[soap], grazers_unpastured=4) == [{"type": "slaughter_one", "starving": True}]


@test("(lua) beast-folk at grips have their row though twenty wild animals filled the list")
def _():
    g = CF.Game()
    m = g.man(1)
    g.W.fight(g.coyote(10), m)
    out = g.L.eval("(function() local o = {wild = {}, wild_total = 20} for i = 1, 20 do o.wild[i] = {id = 500 + i, attacking = i == 20 or nil} end return o end)()")
    near = g.L.eval("function() return 1 end")
    g.W.K.field(out, g.L.eval("{}"), g.L.eval("{}"), g.L.eval("{}"), near, g.L.eval("function(u) return u.name end"))
    ids = [r.id for r in out.wild.values()]
    assert len(ids) == 20 and 10 in ids and 520 in ids and out.wild_total == 21, ids


@test("cook: the trainee of the only kitchen can't cook for days: it opens to everybody, no other is kept for it; two kitchens: the next one")
def _():
    def ask(kitchens, bench=(), cfg=CFG):
        s = HW.cook_state(cook={"unit": 3, "name": "Urist", "free": False}, kitchens=kitchens, bench=bench)
        s.setdefault("_errors", {})
        ps = []
        with CW.patched(HW.PW, _has_shop=lambda b, k: True, cook_unfree_long=lambda *a: True):
            HW.PW._cook_rule(s, cfg, ps, Memory())
        return [(p.action.get("release"), "grown" in p.reason) for p in ps]
    assert ask(1) == [(True, False)], ask(1)
    assert ask(2) == ask(1, ("cook",)) == ask(1, cfg=dict(CFG, orders_cook_lone_on=False)) == [(None, False)]


@test("the ledger: the depot inside thrown back a step is no step done")
def _():
    def went(was, now):
        return _depot_step({}, {"inner_depot": {"step": now}}, {}, {"ok": True, "step": was})
    assert went("open", "scan") is True and went("door", "done") is True
    assert went("open", "door") is False and went("lower", "passage") is False and went("scan", "raise") is None and went("open", "open") is False
    assert went("open", "none") is None and went("open", "something new") is None


@test("the table of idle rules: one only ever refused hasn't acted, whatever list it stands on")
def _():
    x = I.sort({"calm_burrow": [0, 1], "slaughter": [2, 4]})
    assert {"calm_burrow", "mission_way", "cave_in_dig_out"} <= x["refused"] and "slaughter" not in x["refused"]
    assert "gate_dogs" not in x["idle"]
    t = I.md({"calm_burrow": [0, 1]}).split("## Acted since")
    assert "| `calm_burrow` | 1 |" in t[0] and "`calm_burrow`" not in t[1]


@test("the watchdog: the marker looked at again before the keeper is ended (another one may have begun meanwhile)")
def _():
    t = (ROOT / "tools" / "launch" / "keeper-watchdog.ps1").read_text(encoding="utf-8")
    a, b = t.index("if (-not (Test-MarkerIs $f"), t.index("$end = Stop-KeeperTree $f")
    assert "if ((Get-WantedAge $f) -lt $HangMin) { continue }" in t[a:b]


if __name__ == "__main__":
    finish()
