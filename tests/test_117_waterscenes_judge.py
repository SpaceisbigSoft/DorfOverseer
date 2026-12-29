"""(0.117, waterscenes) The water, power and magma scenes made ready to be played: what would have voided one or judged it wrongly.

    python tests/test_117_waterscenes_judge.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import test, finish  # noqa: E402
for _p in (ROOT / "tests", ROOT / "brain"):
    sys.path.insert(0, str(_p))
sys.argv = sys.argv[:1]
import scenario_bench as SB  # noqa: E402
import scenario_defs as SD  # noqa: E402
import scenario_scenes as SC  # noqa: E402
import scenario_times as ST  # noqa: E402

DAY = 1200


class Tr:
    def __init__(self, scene, days, deaths=()):
        self.last, self.start, self.now, self.deaths = {"scene": {"scene": scene}}, 0, int(days * DAY), list(deaths)
        self.staged, self.expected, self.rule = [], set(), {}

    def day(self, t=None):
        return round(((self.now if t is None else t) - self.start) / DAY, 2)


def said(name, scene, days, final=False, deaths=()):
    rule = SD.SCENARIOS[name]["rule"]
    return SC.KINDS[rule["kind"]](Tr(scene, days, deaths), rule, final)


def rows(*names):
    return [{"stage": s, "at": i * DAY} for i, s in enumerate(names)]


@test("a map with no place for the reserve ends the scene in days, not after 120 of them; one still searching goes on")
def _():
    none = "Cavern1: no 5x5 room of solid rock within 30 tiles of its shore"
    out = said("reserve", {"stage": "none", "none": none, "stages": rows("search", "none")}, 6)
    assert out and out[0] == "void" and "no 5x5 room" in out[1][0], out
    assert said("reserve", {"stage": "none", "none": none, "stages": []}, 3) is None
    assert said("reserve", {"stage": "search", "none": none, "stages": rows("none", "search")}, 9) is None


@test("a reserve begun and given up is a fail with its reason, no void 'no reserve was begun'")
def _():
    s = {"stage": "none", "none": "its gate did not answer its lever in 3 pulls", "stages": rows("search", "dig", "gate", "link", "try_open", "none")}
    for final in (False, True):
        out = said("reserve", s, 40, final)
        assert out and out[0] == "fail" and "did not answer" in out[1][0], out


@test("a refill is judged by how full it was made, not by what the well had drawn by the time the wall stood")
def _():
    s = {"stage": "done", "done_at": 30 * DAY, "most": 5, "depth": 4, "left_done": True, "stages": rows("done", "filling", "done")}
    assert said("reserve_low", s, 30)[0] == "pass"
    assert said("reserve_low", {**s, "most": 4}, 30)[0] == "fail"


@test("deaths that no water or magma work can have caused are told, not counted; the work's own and unknown ones are")
def _():
    for name in ("works_power", "works_forge", "reserve_beasts", "reserve_destroyer"):
        rule = SD.SCENARIOS[name]["rule"]
        tr = Tr({}, 9)

        def why(**d):
            tr.deaths = [{"id": 5, "staged": False, "soldier": False, **d}]
            return SD._deaths(tr, rule)
        assert why(cause="BLEED", killer_id=77) is None and why(cause="OLD_AGE") is None, name
        assert why(cause="DROWN") and why(cause="MAGMA") and why(cause=None) and why(cause="COLLISION"), name
        tr.staged = [77]
        assert why(cause="STRUCK_DOWN", killer_id=77), name
        tr.staged = []


@test("whom a beast of the reserve's scene killed is a fail, though it was set down after the staging")
def _():
    s = {"stage": "filling", "stages": rows("dig", "filling"), "beasts": [{"id": 77, "stage": "filling"}]}
    dead = {"id": 5, "name": "Urist", "cause": "STRUCK_DOWN", "killer_id": 77}
    assert said("reserve_beasts", s, 9, deaths=[dead])[0] == "fail"
    assert said("reserve_beasts", s, 9, deaths=[{**dead, "killer_id": 78}]) is None


@test("the works bench has a minute to answer (its search alone takes up to 12 s), every other question what it had")
def _():
    asked = []

    class DF:
        def run_json(self, *a, **kw):
            asked.append(kw)
            return {}
    s = SB.Slot.__new__(SB.Slot)
    s.bridge, s.run_id = type("B", (), {"df": DF()})(), "x"
    s.ask("works", args={"kind": "magma"}, dry=True)
    s.ask("watch", units=[])
    assert asked == [{"timeout": SB.WORKS_S}, {}] and SB.WORKS_S >= 30, asked


@test("the reserve that the two later scenes wait for is hurried on, alone and in the gauntlet, and its time told as such")
def _():
    for n in ("reserve_destroyer", "reserve_low"):
        assert SD.SCENARIOS[n]["when"]["hurry"] == "reserve"
        assert ST.estimate(n, SD.SCENARIOS[n], None, [])[0] == round(ST.START_MIN + ST.DAY_MIN * (45 + SD.SCENARIOS[n]["days"]), 1)
    assert 'for w in when.values() if w.get("hurry")})' in (ROOT / "brain/scenario_gauntlet.py").read_text(encoding="utf-8")


@test("a scene's switches are off as shipped until it has passed; the reserve did, and is on")
def _():
    import overseer  # noqa: F401
    from planner_core import PLANNER_CONFIG
    for n in ("water_brook_on", "works_step_on", "magma_forge_on", "moat_banks_on", "pump_stack_on", "magma_pit_on", "mist_on"):
        assert PLANNER_CONFIG[n] is False, n
    assert PLANNER_CONFIG["water_reserve_on"] is True       # (29 Dec)


if __name__ == "__main__":
    finish()
