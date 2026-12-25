"""(0.111, 2.7) In danger the fort is looked at more often because each look costs less (report_keep's early
report, the bridge's tier "more", urgent_pace's share).

    python tests/test_111_speed_danger.py
"""

from __future__ import annotations

import copy
import re
import sys
from types import SimpleNamespace as NS

import test_1072_pace as P
import test_110_speed_reports as R
from harness import ROOT, finish, make_test

sys.path.insert(0, str(ROOT / "brain"))
import game_speed  # noqa: E402
import overseer  # noqa: E402
import report_keep as rk  # noqa: E402
import urgent_pace as U  # noqa: E402
from planner_core import PLANNER_CONFIG  # noqa: E402


def _before():
    R._before()
    PLANNER_CONFIG.update(faster_turns_on=True, early_report_on=True)
    rk.EARLY_SEEN.clear()


test = make_test(before=_before)
MORE = ("bridge_version", "paused", "fort", "date", "dwarves")


class Game(R.Game):
    """... that knows the tier `more` too."""
    knows = True

    def state(self, include_units=True, tier=None, sections=None):
        if tier != "more":
            return super().state(include_units, tier, sections)
        self.calls.append((tier, sections))
        if not self.knows:
            raise TypeError
        extra = [n for n in sections if n in self.s["perf"]["sections"]]
        out = {k: v for k, v in copy.deepcopy(self.s).items() if k in MORE or k in extra}
        out.update(tier="more", sections_extra=extra, perf={"total_ms": 90, "sections": {k: 5.0 for k in extra}, "cached": {}})
        return out


def begin(**kw):
    overseer.LAST_FULL.clear()
    g = Game(R.report(**R.SLOW, siege_x={"n": 1}, smooth_x={"n": 1}, **kw))
    g.day()
    return g


def danger(g, ticks=300, early=True):
    game_speed.LAST["why"] = "an enemy"
    g.s["civ_alert"] = True
    g.s["date"]["tick"] += ticks
    if early:
        overseer.LAST_FULL["early"] = True
    return overseer.get_state(g, "pulse")


@test("between the days: of what the actions changed only what danger's answers are made from; the rest by the day's report")
def _():
    g = begin()
    acted = [(R.rule("civ_alert", ["threats", "smooth_x"]), {"ok": True})]
    left = rk.after_actions(overseer.LAST_FULL, acted, calm=False)
    assert {"supplies", "health", "smooth_x"} <= set(left)
    for k in ("supplies", "health", "smooth_x"):
        g.s[k] = {"n": 2}
    s = danger(g)
    tier, names = g.calls[-1]
    assert tier == "pulse" and {"supplies", "health"} <= set(names) and "smooth_x" not in names, names
    assert s["supplies"] == {"n": 2} and s["smooth_x"] == {"n": 1}
    assert "smooth_x" in overseer.LAST_FULL["stale"] and "supplies" not in overseer.LAST_FULL["stale"]
    tier, s = g.day(1000)
    assert tier == "day" and s["smooth_x"] == {"n": 2}
    # an event's cycle in calm days plans everything: it reads everything that changed
    game_speed.LAST["why"] = ""
    g.s["civ_alert"] = False
    rk.after_actions(overseer.LAST_FULL, acted, calm=True)
    g.s["date"]["tick"] += 300
    overseer.get_state(g, "pulse")
    assert "smooth_x" in g.calls[-1][1] and "stale" not in overseer.LAST_FULL


@test("what danger's answers were seen to read is read for them from then on, a leaf too")
def _():
    g = begin()
    rk.note_urgent([NS(rule="threat_alert", action={"type": "civ_alert"}, priority=0, reads=frozenset({"smooth_x"})),
                    NS(rule="crafts", action={"type": "work_order"}, priority=9, reads=frozenset({"new_section"}))])
    assert "smooth_x" in rk.EARLY_SEEN and "new_section" not in rk.EARLY_SEEN, rk.EARLY_SEEN
    rk.after_actions(overseer.LAST_FULL, [(R.rule("civ_alert", ["threats"]), {"ok": True})], calm=False)
    danger(g)
    assert "smooth_x" in g.calls[-1][1] and "new_section" not in g.calls[-1][1]


@test("the first sight of a danger: the sections over a day old are read alone; it was a second, full report")
def _():
    g = begin()
    g.day()
    g.s["civ_alert"], g.s["killzones"], g.s["siege_lane"] = True, {"n": 9}, {"n": 9}
    n = len(g.calls)
    g.s["date"]["tick"] += 1300
    s = overseer.get_state(g, "day")
    assert [c[0] for c in g.calls[n:]] == ["pulse", "more"], g.calls[n:]
    assert s["siege_lane"] == s["killzones"] == {"n": 9} and s["tier"] == "day"
    assert not {"siege_lane", "killzones"} & set(rk.over_day(overseer.LAST_FULL, {"date": s["date"]}))
    assert s["perf"]["total_ms"] >= 90 and s["perf"]["sections"]["siege_lane"] == 5.0
    # a bridge that can't, or the switch off: the full report, as before
    for how in ("old", "off"):
        g = begin()
        g.day()
        g.knows, PLANNER_CONFIG["early_report_on"] = how != "old", how != "off"
        g.s["civ_alert"], g.s["siege_lane"] = True, {"n": 9}
        assert g.day()[1]["siege_lane"] == {"n": 9} and g.calls[-1] == (None, None), how


@test("off: every changed section at each cycle, as before; a lost answer clears the kept report with it on too")
def _():
    PLANNER_CONFIG["early_report_on"] = False
    g = begin()
    acted = [(R.rule("civ_alert", ["threats"]), {"ok": True})]
    rk.after_actions(overseer.LAST_FULL, acted, calm=False)
    danger(g)
    assert "smooth_x" in g.calls[-1][1] and "stale" not in overseer.LAST_FULL
    PLANNER_CONFIG["early_report_on"] = True
    assert rk.after_actions(overseer.LAST_FULL, [(acted[0][0], {"ok": None, "error": "no reply"})], calm=False) is None
    assert not overseer.LAST_FULL


@test("loop: an enemy about, cycles of 1.2 s: looked at every 400 ticks or sooner; calm days cost nothing more; hurt keeps its share")
def _():
    gaps = {}
    for name, kw, urgent in (("new", {}, {"danger": 5}), ("old", {"urgent_pace_danger_share": 0.2}, {"danger": 5}),
                             ("hurt", {}, {"hurt": 1})):
        with P.off(**kw):
            c, _said = P.loop(100, urgent=lambda t: urgent, cost=lambda tier: 1.2)
        g = sorted(b[0] - a[0] for a, b in zip(c, c[1:]))
        gaps[name] = sum(g) / len(g)
    assert gaps["new"] <= 3.6 < 4.2 < gaps["old"] and abs(gaps["hurt"] - gaps["old"]) < 0.6, gaps
    c, _said = P.loop(130, cost=lambda tier: 1.2)
    assert len(c) <= 11, len(c)


@test("loop: an event while an enemy is about is one more look at him; the fort's own work waits for the day")
def _():
    c, _said = P.loop(60, urgent=lambda t: {"danger": 5}, events=lambda t: 1, cost=lambda tier: 0.5)
    mid = [x for x in c if x[1] == "pulse"]
    assert mid and all(x[2] == ["danger"] for x in mid), mid
    c, _said = P.loop(60, urgent=lambda t: {"hurt": 5}, events=lambda t: 1, cost=lambda tier: 0.5)
    assert any(x[1] == "pulse" and not x[2] for x in c)
    c, _said = P.loop(40, events=lambda t: 1, cost=lambda tier: 0.5)
    assert any(x[1] == "pulse" and not x[2] for x in c)


@test("a slice of the water survey is no answer to a danger; the well is")
def _():
    ps = [NS(rule="water", action={"type": t}, priority=3) for t in ("survey_water", "place_well")]
    assert U.only_urgent(ps) == ps[1:]


@test("the seed names sections there are, none the pulse carries anyway counts; the lua tier `more` has its own short list")
def _():
    lua = "".join(f.read_text(encoding="utf-8") for f in (ROOT / "lua").glob("*.lua"))
    missing = {n for n in rk.EARLY_SEED if not re.search(r"\b" + n + r"\s*=", lua)}
    assert not missing, missing
    src = R.LUA
    assert all(f"'{n}'" in src[src.index("MORE_SECTIONS = {"):src.index("TIERS = {")] for n in MORE)
    assert "more = true" in src[src.index("TIERS = {"):][:90]


if __name__ == "__main__":
    finish()
