"""(0.117) The 25 dead of 24 Dec 2026 one by one (0.109.0, 29.5 fort-years: 0.85 a fort-year; seven of ten to agitated birds): each where
and how he died, against the step that closes that door now. The cases: tests/fixtures/f117/deaths.json (no names).

    python tests/test_117_deaths_doors.py

test_110_replay_deaths asks whether anything is sent; here it is the step itself, at that place. What these can't show: that DF obeys.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tools"))
from harness import finish, need_lua, test  # noqa: E402

import death_cases as D  # noqa: E402
import test_106_arrivals as TA  # noqa: E402
import test_1092_birdwatch as BW  # noqa: E402
import test_110_birds_answered as TB  # noqa: E402
from deaths117_util import HERE, kinds, report, sent  # noqa: E402

CASES = json.loads((HERE / "deaths.json").read_text(encoding="utf-8"))
BIRDS = [c for c in CASES if c["kind"] == "bird"]
FAR = [c for c in BIRDS if c["gate_tiles"] > 25]


@test("the 25: 17 to birds (13 with the alarm down, 12 more than 25 tiles from a gate), 3 to weres, 3 after failed moods, 2 of thirst")
def _():
    n = lambda k: sum(1 for c in CASES if c["kind"] == k)  # noqa: E731
    assert (len(CASES), n("bird"), n("were"), n("glass"), n("silk"), n("thirst")) == (25, 17, 3, 2, 1, 2)
    assert sum(1 for c in BIRDS if c["alarm"] == "down") == 13 and len(FAR) == 12


# --- the birds: the leash (109 asks on 24 Dec, all refused by DFHack; 61 on 26 Dec, all done), the watch, the open gates -----------

for _name in ("a-y256-autumn", "b-y253-winter", "b-y255-summer", "f-y256-autumn"):
    @test(f"{_name}, a giant cardinal 45 tiles from the nearest dwarf: at the first look the leash at 25 tiles, soldiers too; no gate shut")
    def _(name=_name):
        s = report(name)
        s["arrivals"] = {**(s.get("arrivals") or {}), "leash": {"on": False, "v": 2}, "birds_watch": {"v": 2, "mode": "wide"}}
        D._threat(s, name="Agitated Giant Cardinal", race="BIRD_CARDINAL_GIANT", agitated=True, flier=True, can_reach_dwarves=None,
                  distance_to_nearest_dwarf=45, layer="upper_levels", size=17667)
        # (0.118p; these ran never till then, a bare finish() in test_1092_birdwatch) what the fort does without the bird: another of its
        # threats has the gates watched in two of the four
        bare = kinds(sent(report(name)))
        rows = sent(s)
        leash = [a for d, a, _r in rows if d == 0 and a["type"] == "arrivals_leash"]
        assert leash and leash[0]["on"] and leash[0]["radius"] <= 25 and leash[0]["soldiers"] and leash[0]["guard"], leash
        assert not (kinds(rows) - bare) & {"close_threatened_gates", "close_gates", "close_entrance", "arm_gates"}, kinds(rows)


for _c in FAR:
    @test(f"{_c['fort']} {_c['year']} day {_c['day']}, a {_c['who']} {_c['gate_tiles']} tiles from the gate: in the leash, a civilian's job out there dropped")
    def _(c=_c):
        need_lua()
        L, W, unit = TA.world(1000)
        L.eval(TB.SQUADS)(W)
        x, y, z = c["at"]
        u = unit(id=1, citizen=True, x=x, y=y, z=z, busy=True, squad=4 if c["who"] == "soldier" else None, isChild=c["who"] == "child")
        if c["who"] == "soldier":
            u.military.squad_position = 0
        W.arm()
        r = W.F.FEATURE.actions.arrivals_leash(L.table_from({"on": True, "radius": 25, "birds": True, "guard": True, "soldiers": True}))
        # (an armed soldier ends his job and stays in then: call_in takes it from civilians and the unarmed)
        assert r.ok and len(u.burrows) == 1 and (u.job.current_job is None or c["who"] == "soldier"), (r.error, len(u.burrows))


@test("each civilian and child of them with a bird 28 tiles off, and with one at him indoors in the birds' rest: the alarm within 100 ticks")
def _():
    for c in [c for c in BIRDS if c["who"] != "soldier"]:
        x, _y, z = c["at"]
        g = BW.Game("wide")
        g.man(1, x=x, z=z, isChild=c["who"] == "child")
        g.bird(9, x + 28, z=z)
        g.W.run(1100)
        assert g.W.alarms == 1, c
        g = BW.Game("attack")
        g.man(1, x=x, z=z, isChild=c["who"] == "child")
        g.W.G.GATES.inside[(z * 4096 + 100) * 4096 + x] = True           # (indoors where he is: Game's men stand at y100)
        g.bird(9, x + 1, z=z, at=1)
        g.W.run(1100)
        assert g.W.alarms == 1 and g.rep().alarm.attack is True, c


# --- the weres ------------------------------------------------------------------------------------

@test("F 253 day 155: the werellama 86 tiles off, 50 soldiers of 66 wanted: nobody is drafted while it is there; recruits stay in")
def _():
    s = report("f-y253-summer")
    D._threat(s, name='"Dreadfulscrap", Werellama Child', race="WERELLAMA", animal=False, were=True, werebeast=True, invader=True, hidden=True,
              kinds=["NightCreature"], size=48419, strength=9000, layer="upper_levels", distance_to_nearest_dwarf=86)
    s["military"]["squads"][0]["members"] = 5                           # (room in a squad: 0.109.0 drafted three into it)
    rows = sent(s, (0, 1, 2, 3))
    assert "civ_alert" in kinds(rows) and not kinds(rows) & {"squad_fill", "make_squad", "squad_swap"}, kinds(rows)
    kill = [a for _d, a, _r in rows if a["type"] == "squad_orders" and a.get("kill")]
    assert kill and all((a.get("stay_at") or {}).get("green") for a in kill), kill
# (B 254 day 335, the raving dwarf outside: walled in at the next beat, tests/test_110_beasts_weres.py "B, winter of 254")


# --- thirst ---------------------------------------------------------------------------------------

@test("B 255 days 291 and 309: unconscious in bed at 50,198 and 50,355: their thirst set back at that look (0.109.0 asked 21 times for carriers)")
def _():
    for thirst in (50198, 50355):
        s = report("b-y255-summer")
        s["patient_water"] = {"n": 1, "list": [{"id": 17580, "name": "a patient", "thirst": thirst, "hunger": 3000}], "bar_thirst": 50000, "bar_hunger": 65000}
        assert [a["units"] for d, a, _r in sent(s, (0,)) if a["type"] == "patient_water"] == [[17580]]


if __name__ == "__main__":
    finish()
