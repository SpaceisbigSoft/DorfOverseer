"""(0.109 s1) The season's hall takes the next building place that comes free. On the 124 reports of
5 Dec a season's `raise:<hall>` changed the plan of none (docs/ruler-catalog.md, question 2). Built
on the f106 reports: real ones of that run, a place freed as a finished level frees it."""
import copy
import gzip
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "brain")]
from harness import finish, test  # noqa: E402

import planner  # noqa: E402
import planner_season_place as place  # noqa: E402
import season  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory, Proposal, abs_tick  # noqa: E402

STATES = Path(__file__).resolve().parent / "fixtures" / "f106" / "states"
OFF = dict(PLANNER_CONFIG, seasons_place_on=False)
DAY = 1200


def report(name, places=1):
    """A saved report with this many ordinary building places free."""
    s = json.loads(gzip.open(STATES / f"{name}.json.gz", "rt", encoding="utf-8").read())
    op, cap = s["projects"]["open"], s["projects"].get("max_open") or 2
    op.sort(key=lambda p: (p.get("phase") != "furnish", -((p.get("furnish") or {}).get("days") or 0)))
    while len(op) > cap - places:
        op.pop(0)                             # the level waiting longest is finished
    s["projects"]["max_open"] = len(op) + places
    return s


def planned(s, choice, cfg=PLANNER_CONFIG, m=None):
    m = m or Memory()
    m.culture = m.culture if isinstance(m.culture, dict) else {}
    s = copy.deepcopy(s)
    if choice:
        season.apply({"choice": choice}, s, m, m.adjust, cfg)
    planner.note_cycle(s, m)
    props, notes = planner.plan(s, m, cfg)
    return props, notes, m


def ordinary(props):
    return [p.action.get("set_piece") or p.action["kind"] for p in props
            if p.action.get("type") == "start_project" and not p.action.get("urgent")]


def starts(name, choice, cfg=PLANNER_CONFIG, traits=None):
    s = report(name)
    if traits is not None:
        s["settings"]["traits"], s["settings"]["levels"] = dict(traits), {}
    props, notes, _ = planned(s, choice, cfg)
    return [p.action.get("set_piece") or p.action["kind"] for p in props if p.rule == "build"
            and p.action.get("type") == "start_project" and not p.action.get("urgent")], notes


@test("a place freed in a real report: the hall the season chose has it, whichever it is; off: storage or suites, as before")
def _():
    for name, other in (("a-y254-summer", "storage"), ("f-y254-summer", "storage"), ("f-y253-winter", "storage")):
        for hall in ("archery", "jail"):
            assert starts(name, f"raise:{hall}")[0] == [hall], (name, hall, starts(name, f"raise:{hall}")[0])
            assert starts(name, f"raise:{hall}", OFF)[0] == [other], (name, starts(name, f"raise:{hall}", OFF)[0])
    assert starts("f-y252-summer", "raise:barracks")[0] == ["barracks"]
    assert starts("f-y252-summer", "raise:barracks", OFF)[0] == ["suites"]
    got, notes = starts("a-y254-summer", "raise:library")
    assert got == ["library"] and any("ahead of the storage level, which is only ahead of need" in n for n in notes), notes


@test("no place free: nothing is dropped or added, the plan says whose the next one is")
def _():
    s = report("a-y254-summer", places=0)
    steps = [[(p.rule, p.action) for p in planned(s, c)[0]] for c in ("keep", "raise:library")]
    assert steps[0] == steps[1]
    assert any(n == "the next building place that comes free is the season's: library" for n in planned(s, "raise:library")[1])


@test("what the fort needs goes first: beds, a hospital, the alarm, drink")
def _():
    for name, what in (("b-y252-winter", "bedrooms"), ("e-y253-spring", "hospital")):
        assert starts(name, "raise:archery")[0] == [what]
    for name in ("c-y254-spring", "e-y254-summer"):          # the alarm is up; 44 drinks for 87 dwarves
        got, notes = starts(name, "raise:barracks")
        assert got == starts(name, "keep")[0] and any("the season's barracks waits:" in n for n in notes), (got, notes)


@test("a hospital the ladder names only after more storage is a need all the same: the season's hall waits for it")
def _():
    s = report("a-y254-summer")
    assert planned(s, "raise:library")[0] and "library" in ordinary(planned(s, "raise:library")[0])
    s["locations"]["count"].pop("HOSPITAL")
    props, notes, _ = planned(s, "raise:library")
    assert "library" not in ordinary(props), ordinary(props)
    assert any("the season's library waits: the hospital level is needed first" in n for n in notes), notes


def held(s, props, sc=None, cfg=PLANNER_CONFIG):
    m = Memory()
    m.culture = {}
    season.apply({"choice": "raise:library"}, s, m)
    m.culture["season_choice"].update(sc or {})
    notes = []
    from digest import normalize
    n = normalize(s)
    place.hold(n, SimpleNamespace(cfg=cfg, memory=m, traits=n["settings"]["traits"]), props, notes)
    return props, notes


@test("the last place is kept: other rules' expansion levels wait (28 days at most), what is needed goes first, a ruler's is let be")
def _():
    s = report("a-y254-summer")
    P = lambda rule, prio, **a: Proposal(rule, dict({"type": "start_project"}, **a), "x", prio)
    mine, kiln = P("build", 6, kind="library"), P("bottleneck", 4, kind="workshops", shops=["Kiln"])
    ghosts, homes = P("tombs_ghosts", 2, kind="tombs", urgent=True), P("homes_dig", 7, kind="bedrooms", rooms=4)
    ruler, mood = P("ruler", 6, kind="jail", ruler=True), P("mood", 1, kind="workshops", mood=True)
    farms = P("bottleneck", 5, kind="farms")
    got, notes = held(s, [mine, kiln, ghosts, homes, ruler, mood, farms])
    assert kiln not in got and all(p in got for p in (ghosts, homes, ruler, mood, farms, mine)), got
    assert mine.priority == 7 and got.index(mine) > got.index(homes), "the needed rooms take the place first"
    assert any("the last building place is the season's (library): workshops (bottleneck) wait" in n for n in notes), notes
    long_ago = {"free_since": abs_tick(s) - 29 * DAY}
    assert kiln in held(s, [mine, kiln], long_ago)[0]
    assert kiln in held(s, [mine, kiln], cfg=OFF)[0]
    assert kiln in held(s, [mine, kiln], {"met": 1})[0]
    assert kiln in held(report("a-y254-summer", places=2), [mine, kiln])[0], "two places: one each"


@test("a hall that can't be built now is no choice: barracks being built give way, and the reason says so; off: as before")
def _():
    s = report("a-y254-summer", places=0)
    s["projects"]["open"][0]["kind"] = "barracks"
    m = Memory()
    m.culture = {}
    old, new = season.pick(s, m, OFF), season.pick(s, m)
    assert old["choice"] == "raise:barracks" != new["choice"], (old, new)
    assert "barracks to train in can't come now (one is being built)" in new["why"], new
    s["projects"]["open"][0]["kind"] = "bedrooms"
    s["buildings"]["zones"]["Barracks"] = 9
    assert "9 stand already" in place.cannot(s, m)["barracks"]


@test("one hall a season: under way, its wish is met and the next place is anyone's; a new season asks again")
def _():
    s = report("a-y254-summer")
    _, _, m = planned(s, "raise:jail")
    sc = m.culture["season_choice"]
    assert sc["free_since"] == abs_tick(s) and "met" not in sc
    s["projects"]["open"][0]["kind"] = "jail"
    planner.note_cycle(s, m)
    assert sc["met"] == abs_tick(s) and place.wish(s, PLANNER_CONFIG, m) is None
    season.apply({"choice": "raise:archery"}, s, m)
    assert place.wish(s, PLANNER_CONFIG, m)["choice"] == "raise:archery"


@test("the action limit holds it three cycles, then it goes beside the others: no other step is put off")
def _():
    def cycles(wait):
        s, m = report("a-y254-summer"), Memory()
        m.culture = {}
        season.apply({"choice": "raise:library"}, s, m)
        cfg = dict(PLANNER_CONFIG, max_actions_per_cycle=1, years_slots=False, seasons_place_wait=wait)
        out = []
        for _ in range(6):
            planner.note_cycle(s, m)
            out.append(planner.select(planner.plan(s, m, cfg)[0], s, m, cfg)[0])
        return [[(p.rule, p.action.get("type"), p.action.get("kind")) for p in al] for al in out]
    new, old = cycles(3), cycles(999)
    hall = ("build", "start_project", "library")
    at = next(i for i, al in enumerate(new) if hall in al)
    assert at == 3 and not any(hall in al for al in old[:4]), (at, old)
    assert new[:3] == old[:3] and [x for x in new[3] if x != hall] == old[3], (new[3], old[3])


@test("forts of other character build other halls into the same freed place")
def _():
    built = {}
    for who, traits in {"War-hold": {"militarism": 150, "justice": 80, "welfare": -40, "piety": -30, "grandeur": -40},
                        "Monastery": {"piety": 150, "welfare": 80, "grandeur": 60, "justice": -60, "militarism": -60},
                        "Garden fort": {"grandeur": 60, "agriculture": 120, "welfare": 40, "militarism": -30}}.items():
        s = report("a-y254-summer")
        s["settings"]["traits"], s["settings"]["levels"] = traits, {}
        m = Memory()
        m.culture = {}
        built[who] = (season.pick(s, m)["choice"], starts("a-y254-summer", season.pick(s, m)["choice"], traits=traits)[0])
    assert len({c for c, _ in built.values()}) == 3 and len({b[0] for _, b in built.values()}) == 3, built
    assert all(b == [c.split(":")[1]] for c, b in built.values()), built


if __name__ == "__main__":
    finish()
