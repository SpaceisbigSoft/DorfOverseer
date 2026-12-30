from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import json  # noqa: E402
from copy import deepcopy  # noqa: E402
from hashlib import sha1  # noqa: E402
from itertools import combinations  # noqa: E402

import habits  # noqa: E402


COMPASS = {"north", "east", "south", "west"}


@test("Every trait produces a valid hall grammar for forty seeds")
def grammar_ranges():
    forms = dict(zip(habits.TRAITS, ("guarded_cross", "cloister", "street", "bends", "crosscuts", "courts")))
    for trait in habits.TRAITS:
        for seed in range(40):
            grammar = habits.of(trait, seed)
            assert set(grammar) - {"lead_more"} == {
                "who", "form", "run_max", "run_min", "arms_max", "sides", "stagger",
                "bay", "node", "grow", "turns", "balance", "dirs",
            }
            assert grammar["who"] == trait
            assert grammar["form"] == {"name": forms[trait], "wide": 3, "spur": 1 if trait == "solitude" else 3}
            assert 12 <= grammar["run_max"] <= 80
            assert 4 <= grammar["run_min"] <= 30
            assert 1 <= grammar["arms_max"] <= 4
            assert grammar["sides"] in ("both", "one", "alternate")
            assert 0 <= grammar["stagger"] <= 6
            assert grammar["bay"] in (0, 3, 4, 5, 6)
            assert grammar["node"] in (3, 5)
            assert isinstance(grammar["grow"], list)
            assert 1 <= len(grammar["grow"]) <= 2
            assert set(grammar["grow"]) <= {"arm", "turn"}
            assert grammar["turns"] in ("left", "right", "alternate", "both")
            assert isinstance(grammar["balance"], bool)
            assert isinstance(grammar["dirs"], list)
            assert len(grammar["dirs"]) == 4
            assert set(grammar["dirs"]) == COMPASS


@test("Each pair of traits differs in at least three hall rules with a shared seed and plan")
def different_grammars():
    seed = next(seed for seed in range(40) if habits.pick(seed, "war|turns", ["alternate", "both"]) == "alternate")
    dirs = ("south", "east", "north", "west")
    grammars = [habits.of(trait, seed, dirs) for trait in habits.TRAITS]
    keys = ("run_max", "arms_max", "sides", "turns", "balance", "dirs")
    for first, second in combinations(grammars, 2):
        assert sum(first[key] != second[key] for key in keys) >= 3, (first["who"], second["who"])


@test("Seeds vary each trait while preserving its growth order, room sides, arm count, and form")
def seeded_variation():
    for trait in habits.TRAITS:
        grammars = [habits.of(trait, seed) for seed in range(20)]
        first = grammars[0]
        assert any(grammar != first for grammar in grammars[1:]), trait
        for grammar in grammars[1:]:
            for key in ("grow", "sides", "arms_max", "form"):
                assert grammar[key] == first[key], (trait, key)


@test("The hash picks by its first eight hex digits and identical inputs give identical grammars")
def deterministic_picks():
    values = tuple(range(11))
    index = int.from_bytes(sha1(b"granite|trade|run").digest()[:4], "big") % len(values)
    assert habits.pick("granite", "trade|run", values) == values[index]
    assert habits.pick("granite", "trade|run", []) is None

    args = ("trade", "granite", ["west", "south"], {"size": 60})
    first = habits.of(*args, kind="tavern")
    assert habits.of(*args, kind="tavern") == first
    assert habits.of(*args, kind="storage") == first
    assert habits.of("unknown") is None
    assert habits.of([]) is None


@test("Changing a returned grammar leaves HABITS and subsequent answers alone")
def fresh_grammar():
    original = deepcopy(habits.HABITS)
    expected = habits.of("war")
    grammar = habits.of("war")
    grammar["form"]["wide"] = 99
    grammar["grow"].clear()
    grammar["dirs"].reverse()
    grammar["run_max"] = 1
    assert habits.HABITS == original
    assert habits.of("war") == expected


@test("Prayer always turns right and life follows its seeded mirror choice")
def mirror_choices():
    prayer_mirrors = []
    life_turns = set()
    for seed in range(40):
        prayer_mirrors.append(habits.pick(seed, "prayer|mirror", [False, True]))
        prayer = habits.of("prayer", seed)
        assert prayer["sides"] == "one"
        assert prayer["turns"] == "right"

        life = habits.of("life", seed)
        mirror = habits.pick(seed, "life|mirror", [False, True])
        assert life["turns"] == ("right" if mirror else "left")
        life_turns.add(life["turns"])
    assert any(prayer_mirrors)
    assert life_turns == {"left", "right"}


@test("Ways drops junk and duplicates, starts ahead on the plan axis, and seeds the other axes")
def direction_orders():
    dirs = ["up", [], "north", "north", None, "west", "west"]
    assert habits.ways("ahead", dirs, "fort") == ["north", "south", "west", "east"]
    assert habits.ways("ahead", ["up", None], "fort") == ["east", "west", "north", "south"]

    for axis in ("side", "cross"):
        first_ways = set()
        for seed in range(20):
            directions = habits.ways(axis, dirs, seed)
            assert set(directions[:2]) == {"west", "east"}
            assert directions[2:] == ["north", "south"]
            assert habits.ways(axis, dirs, seed) == directions
            first_ways.add(directions[0])
        assert first_ways == {"west", "east"}


@test("Only a valid size slider changes run length, with half-up rounding and bounds")
def size_changes_run():
    expected_dig = {50: (58, 43), 60: (69, 51), 70: (80, 60)}
    expected_solitude = {12: 12, 13: 12, 15: 13}
    for seed in range(20):
        base = habits.of("dig", seed)
        longer, shorter = expected_dig[base["run_max"]]
        assert habits.of("dig", seed, traits={"size": 50}) == {**base, "run_max": longer}
        assert habits.of("dig", seed, traits={"size": -50}) == {**base, "run_max": shorter}
        assert habits.of("trade", seed, traits={"size": 50})["run_max"] == 80

        solitude = habits.of("solitude", seed)
        assert habits.of("solitude", seed, traits={"size": -50})["run_max"] == expected_solitude[solitude["run_max"]]

    base = habits.of("dig")
    for sliders in (None, [], "size", {"size": "100"}, {"size": True}, {"size": float("nan")}, {"size": float("inf")},
                    {"size": 49}, {"size": -49}, {"wealth": 100}):
        assert habits.of("dig", traits=sliders) == base


@test("Mix parts keep their order, combine repeated types, normalize shares, and use the nearest fallback")
def mix_parts():
    mix = [
        ["War-hold", 6], None, ("Monastery", 4), ("Unknown", 8), ("Garden fort", True),
        ("Deep mine", -2), ("Hermit hold", 0), ("Merchant city", float("inf")),
        ("Garden fort", "5"), ("Deep mine", float("nan")), ([], 3), ("Merchant city",),
    ]
    assert habits.parts_of(mix, "Garden fort") == [("war", 0.6), ("prayer", 0.4)]
    assert habits.parts_of((("Monastery", 4), ("War-hold", 3), ("War-hold", 1))) == [("prayer", 0.5), ("war", 0.5)]
    assert habits.parts_of(None, "Garden fort") == [("life", 1.0)]
    assert habits.parts_of([("War-hold", 0)]) == []
    assert habits.parts_of([], []) == []


@test("Cleaning a record keeps extra keys and drops junk counts")
def clean_record():
    empty = {"v": 1, "begun": {}, "refused": {}, "row": {}}
    for junk in (None, False, 4, "save", []):
        assert habits.clean(junk) == empty

    source = {
        "v": 10,
        "begun": {"war": 2, "dig": 0, "life": -1, "trade": True, "prayer": 2.0, "solitude": "4", "other": 9},
        "refused": [1, 2],
        "row": {"life": 2, "dig": False},
        "extra": {"keep": ["this"]},
    }
    original = deepcopy(source)
    cleaned = habits.clean(source)
    assert cleaned == {"v": 1, "begun": {"war": 2, "dig": 0}, "refused": {}, "row": {"life": 2}, "extra": source["extra"]}
    cleaned["begun"]["war"] = 100
    assert source == original


@test("Ten begun floors in a sixty-forty mix split six and four")
def proportional_turns():
    parts = habits.parts_of([("War-hold", 60), ("Monastery", 40)])
    record = {}
    for _ in range(10):
        assert habits.begun(record, habits.turn(parts, record)) is record
    assert record == {"v": 1, "begun": {"war": 6, "prayer": 4}, "refused": {}, "row": {}}


@test("Three refusals pass the turn until a floor is begun")
def refused_turns():
    parts = [("war", 0.6), ("prayer", 0.4)]
    record = {"extra": "keep"}
    assert habits.turn(parts, record) == "war"
    for count in (1, 2):
        assert habits.refused(record, "war") is record
        assert record["row"] == {"war": count}
        assert habits.turn(parts, record) == "war"

    assert habits.turn(parts, record, tries=2) == "prayer"
    habits.refused(record, "war")
    assert habits.turn(parts, record) == "prayer"
    assert habits.turn(parts, {**record, "row": {"war": 3, "prayer": 3}}) == "war"
    habits.begun(record, "prayer")
    assert record == {"v": 1, "begun": {"prayer": 1}, "refused": {"war": 3}, "row": {}, "extra": "keep"}
    assert habits.turn(parts, record) == "war"

    incomplete = {"row": {"war": 2}}
    assert habits.begun(incomplete, "unknown") is incomplete
    assert habits.refused(incomplete, "unknown") is incomplete
    assert incomplete == {"row": {"war": 2}}


@test("The voice wins at or within three quarters of the best eligible score")
def nearby_voice():
    parts = [("war", 0.875), ("prayer", 0.125)]
    assert habits.turn(parts, {}) == "war"
    assert habits.turn(parts, {}, voice="prayer") == "prayer"
    assert habits.turn([("war", 0.625), ("prayer", 0.375)], {}, voice="prayer") == "prayer"
    assert habits.turn([("war", 0.9), ("prayer", 0.1)], {}, voice="prayer") == "war"
    assert habits.turn(parts, {"row": {"prayer": 3}}, voice="prayer") == "war"
    assert habits.turn(parts, {}, voice="life") == "war"


@test("Tied scores use the larger share, then the order of the parts")
def tied_turns():
    assert habits.turn([], {"begun": {"war": 3}}, voice="war") is None
    assert habits.turn([("prayer", 0.25), ("war", 0.75)], {"begun": {"war": 1}}) == "war"
    assert habits.turn([("prayer", 0.5), ("war", 0.5)], {}) == "prayer"
    assert habits.turn([("war", 0.5), ("prayer", 0.5)], {}) == "war"


@test("Each trait offers room placements and one line describing its habit and refusal")
def rooms_and_words():
    examples = {
        "war": ("hospital", ("guard", "far")),
        "prayer": ("bedrooms", ("worship", "any")),
        "trade": ("storage", ("crafts", "near")),
        "solitude": ("temple", ("crypt", "far")),
        "dig": ("tavern", ("crafts", "mid")),
        "life": ("garden", ("common", "near")),
    }
    for trait, (kind, placement) in examples.items():
        assert habits.room(trait, kind) == placement
        line = habits.words(trait)
        habit, never = line.split("; never ")
        assert habit == habits.HABITS[trait]["habit"]
        assert never == habits.HABITS[trait]["never"]
        assert line.splitlines() == [line]
    assert habits.room("war", "garden") is None
    assert habits.room("unknown", "garden") is None
    assert habits.words("unknown") == ""


@test("The save record survives JSON and can continue the same turn")
def json_record():
    record = {"extra": {"note": "keep"}}
    habits.begun(record, "trade")
    habits.refused(record, "dig")
    parts = [("trade", 0.5), ("dig", 0.5)]
    loaded = json.loads(json.dumps(record))
    assert loaded == habits.clean(loaded) == record
    assert habits.turn(parts, loaded) == habits.turn(parts, record) == "dig"
    habits.begun(loaded, "dig")
    assert loaded["begun"] == {"trade": 1, "dig": 1}
    assert loaded["row"] == {}
    assert loaded["refused"] == {"dig": 1}


if __name__ == "__main__":
    sys.exit(finish())
