from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

from hashlib import sha1  # noqa: E402

import wonder  # noqa: E402


@test("Wonder uses the four bands at their boundaries")
def test_bands():
    assert wonder.KEY == "wonder"
    assert wonder.BANDS == ((-40, 0), (39, 1), (100, 2), (200, 3))
    cases = (
        (-200, wonder.PLAIN),
        (-41, wonder.PLAIN),
        (-40, wonder.PLAIN),
        (-39, wonder.SOME),
        (0, wonder.SOME),
        (39.5, wonder.SOME),
        (40, wonder.BOLD),
        (100, wonder.BOLD),
        (100.5, wonder.WILD),
        (101, wonder.WILD),
        (200, wonder.WILD),
    )
    for slider, expected in cases:
        traits = {"wonder": slider}
        assert wonder.value(traits) == float(slider)
        assert wonder.wonder_level(traits) == expected


@test("Wonder clamps numeric values and gives junk the default")
def test_value():
    for raw, expected in ((-201, -200.0), (10**400, 200.0), ("39.5", 39.5), (201.25, 200.0)):
        actual = wonder.value({"wonder": raw})
        assert type(actual) is float
        assert actual == expected

    junk = (None, "", "junk", [], {}, True, False, float("nan"), float("inf"), float("-inf"))
    for traits in (None, [], "wonder", {}, *({"wonder": raw} for raw in junk)):
        actual = wonder.value(traits)
        assert type(actual) is float
        assert actual == 0.0
        assert wonder.wonder_level(traits) == wonder.SOME


@test("Removing Wonder leaves a separate copy of the other traits")
def test_without():
    traits = {"wonder": 100, "trade": 20, "form": "radial"}
    assert wonder.without(traits) == {"trade": 20, "form": "radial"}
    assert traits == {"wonder": 100, "trade": 20, "form": "radial"}
    assert wonder.without(None) == {}
    no_wonder = {"trade": 20}
    result = wonder.without(no_wonder)
    assert result == no_wonder
    assert result is not no_wonder


@test("Picking indexes the values with the first eight SHA-1 hex digits")
def test_pick():
    choices = tuple(range(17))
    for seed, what in ((23, "wonder|bay"), ("reef", "wonder|homes|1"), ("é", "wonder|temple|0")):
        prefix = sha1(f"{seed}|{what}".encode("utf-8")).hexdigest()[:8]
        assert wonder.pick(seed, what, choices) == choices[int(prefix, 16) % len(choices)]
    assert wonder.pick(23, "wonder|bay", []) is None
    assert wonder.pick(23, "wonder|bay", None) is None


@test("Plain halls keep their character while losing bays and stagger")
def test_plain_hall():
    habit = {
        "node": 5, "bay": 6, "stagger": 4, "arms_max": 3, "run_min": 12, "run_max": 25,
        "sides": "alternate", "turns": "left", "dirs": ["north", "west"], "extra": "keep",
    }
    result = wonder.hall(habit, wonder.PLAIN, 0)
    assert result == dict(habit, node=3, bay=0, stagger=0)
    assert (habit["node"], habit["bay"], habit["stagger"]) == (5, 6, 4)
    result["dirs"].append("south")
    assert habit["dirs"] == ["north", "west"]


@test("Some leaves the hall grammar intact")
def test_some_hall():
    habit = {"node": 5, "bay": 4, "stagger": 3, "who": ["miners"], "turns": "alternate"}
    result = wonder.hall(habit, wonder.SOME, 0)
    assert result == habit
    assert result is not habit
    for level in (wonder.PLAIN, wonder.SOME, wonder.BOLD, wonder.WILD):
        assert wonder.hall([], level, 0) == {}


@test("Bold halls add nodes and choose only missing or zero bays")
def test_bold_hall():
    habit = {"node": 3, "bay": 6, "stagger": 0, "arms_max": 4, "turns": "alternate"}
    assert wonder.hall(habit, wonder.BOLD, 0) == dict(habit, node=5)

    for seed in range(40):
        expected = wonder.pick(seed, "wonder|bay", (3, 4, 5))
        for base in ({"arms_max": 2}, {"arms_max": 2, "bay": 0}):
            result = wonder.hall(base, wonder.BOLD, seed)
            assert result == dict(base, node=5, bay=expected)
            assert result["bay"] in (3, 4, 5)


@test("Wild halls keep one-sided stagger and vary other stagger and alternate turns")
def test_wild_hall():
    habit = {"node": 3, "bay": 0, "stagger": 6, "sides": "both", "turns": "alternate", "arms_max": 2}
    original = habit.copy()
    for seed in range(40):
        bold = wonder.hall(habit, wonder.BOLD, seed)
        result = wonder.hall(habit, wonder.WILD, seed)
        stagger = wonder.pick(seed, "wonder|stagger", (2, 3, 4))
        assert result == dict(bold, stagger=stagger, turns="both")
        assert result["stagger"] in (2, 3, 4)
        assert result["bay"] in (3, 4, 5)

        one = dict(habit, sides="one", turns="right")
        one_before = one.copy()
        assert wonder.hall(one, wonder.WILD, seed) == dict(one, node=5, bay=bold["bay"])
        assert one == one_before

    assert habit == original


@test("Plain and Some handle hall outlines and leave other room kinds alone")
def test_plain_and_some_outlines():
    kinds = ("dining", "tavern", "temple", "library", "memorial", "barracks", "garden", "hospital")
    shapes = ("plain", "rounded", "pillared", "octagonal", "round", "cruciform", "nave")
    for kind in kinds:
        for shape in shapes:
            assert wonder.outline(kind, shape, wonder.PLAIN, 9) == "plain"
            assert wonder.outline(kind, shape, wonder.SOME, 9) == shape
        assert wonder.outline(kind, "junk", wonder.SOME, 9) == "plain"

    for level in (wonder.PLAIN, wonder.SOME, wonder.BOLD, wonder.WILD):
        assert wonder.outline("workshop", "rounded", level, 9) == "rounded"
        assert wonder.outline("workshop", "custom", level, 9) == "custom"


@test("Bold alternates strong hall outlines and Wild picks one for every hall")
def test_bold_and_wild_outlines():
    strong = ("octagonal", "round", "cruciform", "nave", "pillared")
    for seed in range(8):
        for kind in ("dining", "temple"):
            for shape in strong + ("plain", "rounded"):
                alternatives = tuple(option for option in strong if option != shape)
                changed = 0
                for n in range(8):
                    expected = wonder.pick(seed, f"wonder|{kind}|{n}", alternatives)
                    bold = wonder.outline(kind, shape, wonder.BOLD, seed, n)
                    wild = wonder.outline(kind, shape, wonder.WILD, seed, n)
                    assert bold == (expected if n % 2 or shape in ("plain", "rounded") else shape)
                    assert wild in alternatives
                    assert wild == expected == wonder.outline(kind, shape, wonder.WILD, seed, n)
                    changed += bold != shape
                assert changed == (8 if shape in ("plain", "rounded") else 4)


@test("Plain and Some use bedroom rows and Bold clusters every second level")
def test_bold_homes():
    plans = ("cross", "court", "rotunda", "crescent", "honeycomb")
    for n in range(12):
        assert wonder.homes(wonder.PLAIN, 13, n) is None
        assert wonder.homes(wonder.SOME, 13, n) is None
        expected = wonder.pick(13, f"wonder|homes|{n}", plans) if n % 2 else None
        assert wonder.homes(wonder.BOLD, 13, n) == expected


@test("Wild bedroom plans are deterministic and never repeat on adjacent levels")
def test_wild_homes():
    plans = ("cross", "court", "rotunda", "crescent", "honeycomb")
    for seed in range(40):
        previous = None
        for n in range(16):
            expected = wonder.pick(seed, f"wonder|homes|{n}", plans)
            if expected == previous:
                expected = plans[(plans.index(previous) + 1) % len(plans)]
            actual = wonder.homes(wonder.WILD, seed, n)
            assert actual in plans
            assert actual != previous
            assert actual == expected == wonder.homes(wonder.WILD, seed, n)
            previous = actual


@test("Landmark site bonuses follow the band and stop at their caps")
def test_site_scores():
    site = {"district": "upper hall", "levels": 2, "near": ["well"], "elevation": 10, "facing": True}
    assert wonder.site_score(site, wonder.PLAIN) == 0.0
    assert wonder.site_score(site, wonder.SOME) == 1.5
    assert wonder.site_score(site, wonder.BOLD) == 2.0
    assert wonder.site_score(site, wonder.WILD) == 1.5

    site = {"district": "east homes", "levels": 8, "near": ["well", "bridge", "gate"]}
    assert wonder.site_score(site, wonder.BOLD) == 2.5
    assert wonder.site_score(site, wonder.WILD) == 3.0
    assert wonder.site_score({"district": "great halls"}, wonder.SOME) == 1.5
    assert wonder.site_score({"district": "shops", "near": ["well"]}, wonder.BOLD) == 0.5
    assert wonder.site_score({"levels": -4, "near": ["well"]}, wonder.WILD) == 1.0


@test("Missing and malformed site fields give no bonus")
def test_junk_sites():
    sites = (None, [], "hall", {}, {"district": ["homes"], "levels": "7", "near": "well"})
    for site in sites:
        for level in (wonder.PLAIN, wonder.SOME, wonder.BOLD, wonder.WILD):
            actual = wonder.site_score(site, level)
            assert type(actual) is float
            assert actual == 0.0


@test("Every band above Plain wants a landmark")
def test_landmark_wanted():
    assert wonder.landmark_wanted(wonder.PLAIN) is False
    for level in (wonder.SOME, wonder.BOLD, wonder.WILD):
        assert wonder.landmark_wanted(level) is True


@test("The Now text is distinct for all four bands")
def test_words():
    assert tuple(wonder.words({"wonder": slider}) for slider in (-40, 0, 40, 101)) == (
        "straight halls, plain rooms, no landmark of its own",
        "one discovery beside a daily way, once the essentials stand",
        "squares where halls turn, bays, bold homes and big halls",
        "every hall and home a shape of its own",
    )
    assert wonder.words({}) == wonder.words({"wonder": 0})


if __name__ == "__main__":
    sys.exit(finish())
