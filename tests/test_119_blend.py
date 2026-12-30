import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))

from blend import assign, interleave, parts, strength, turn, weigh, words


TYPES = {
    "War-hold": {
        "militarism": 124, "fortification": 120, "caution": 60, "engineering": 60, "justice": 80,
        "deference": 40, "outsiders": -80, "grandeur": -40, "welfare": -40, "piety": -30,
        "spacing": -60, "mining": 40,
    },
    "Monastery": {
        "piety": 150, "welfare": 80, "outsiders": 60, "grandeur": 60, "craftsmanship": 40,
        "militarism": -60, "justice": -60, "greed": -60, "trade": -30, "industriousness": -20, "size": -50,
    },
    "Merchant city": {
        "trade": 120, "greed": 80, "outsiders": 100, "craftsmanship": 60, "stockpile": 40,
        "growth": 60, "surface": 40, "deference": 40, "militarism": 25, "size": 50,
    },
    "Hermit hold": {
        "outsiders": -150, "trade": -100, "growth": -60, "caution": 60, "surface": -60,
        "fortification": 100, "deference": -60, "greed": 40, "stockpile": 60,
    },
    "Deep mine": {
        "mining": 150, "verticality": 120, "surface": -100, "engineering": 60, "industriousness": 60,
        "caution": -40, "spacing": -30, "agriculture": -20, "militarism": 45,
    },
    "Garden fort": {
        "agriculture": 120, "husbandry": 80, "surface": 80, "welfare": 40, "grandeur": 40,
        "piety": 20, "mining": -60, "militarism": -30,
    },
}

MIX = [("War-hold", 0.6), ("Monastery", 0.4)]


def _mix(weights):
    sliders = {}
    for name, weight in weights.items():
        for slider, value in TYPES[name].items():
            sliders[slider] = sliders.get(slider, 0) + weight * value
    return sliders


def _check_parts(actual, expected):
    assert [name for name, _ in actual] == [name for name, _ in expected]
    assert all(type(share) is float and share == round(share, 4) for _, share in actual)
    assert round(sum(share for _, share in actual), 4) == 1.0
    for (_, share), (_, wanted) in zip(actual, expected):
        assert abs(share - wanted) <= 0.01


def test_every_pair():
    names = list(TYPES)
    for i, left in enumerate(names):
        for right in names[i + 1:]:
            for left_share in (0.3, 0.5, 0.6):
                weights = {left: left_share, right: 1 - left_share}
                expected = sorted(weights.items(), key=lambda entry: entry[1], reverse=True)
                _check_parts(parts(_mix(weights), TYPES), expected)


def test_three_types_and_limits():
    weights = {"War-hold": 0.5, "Merchant city": 0.3, "Garden fort": 0.2}
    sliders = _mix(weights)
    _check_parts(parts(sliders, TYPES), list(weights.items()))
    assert parts(sliders, TYPES, least=0.25) == [("War-hold", 0.625), ("Merchant city", 0.375)]
    assert parts(sliders, TYPES, most=1) == [("War-hold", 1.0)]
    assert parts(sliders, TYPES, least=0.9) == []

    equal = _mix({name: 1 / 3 for name in weights})
    assert parts(equal, TYPES) == [("War-hold", 0.3334), ("Merchant city", 0.3333), ("Garden fort", 0.3333)]


def test_pure_halved_and_middle():
    for name, sliders in TYPES.items():
        assert parts(sliders, TYPES) == [(name, 1.0)]
        assert parts(_mix({name: 0.5}), TYPES) == [(name, 1.0)]
    assert parts({}, TYPES) == []
    assert parts({"militarism": 0, "piety": 0}, TYPES) == []
    assert strength({}, TYPES) == 0.0
    assert strength({"militarism": 60, "another slider": -80}, TYPES) == 0.5
    assert strength({"militarism": 50, "piety": 50}, TYPES) == 0.3536
    assert strength({"militarism": 200, "fortification": 200}, TYPES) == 1.0


def test_assign_shares_and_rotation():
    items = list(range(10))
    original = assign(items, MIX)
    shifted = assign(items, MIX, start=13)
    assert list(original) == list(shifted) == items
    assert list(original.values()).count("War-hold") == 6
    assert list(original.values()).count("Monastery") == 4
    assert [shifted[item] for item in items[3:] + items[:3]] == list(original.values())
    assert assign(items, []) == {}


def test_assign_ownership():
    items = list(range(10))
    own = {"War-hold": [2, 3], "Monastery": [3, 4], "Garden fort": [0]}
    original = assign(items, MIX, own)
    shifted = assign(items, MIX, own, start=1)
    for result in (original, shifted):
        assert list(result) == items
        assert result[2] == "War-hold"
        assert result[4] == "Monastery"
        assert list(result.values()).count("War-hold") == 6
        assert list(result.values()).count("Monastery") == 4
    remaining = [0, 1, 3, 5, 6, 7, 8, 9]
    assert [shifted[item] for item in remaining[1:] + remaining[:1]] == [original[item] for item in remaining]
    assert assign([0, 1], MIX, {"War-hold": [1]}) == {0: "Monastery", 1: "War-hold"}


def test_turn():
    shares = [("Monastery", 0.3), ("War-hold", 0.7)]
    turns = [turn(n, shares) for n in range(10)]
    assert turns.count("War-hold") == 7
    assert turns.count("Monastery") == 3
    assert all(len(set(turns[i:i + 4])) > 1 for i in range(7))
    assert turn(4, shares) == "War-hold"
    assert turn(0, [("Monastery", 0.5), ("War-hold", 0.5)]) == "Monastery"
    assert turn(100, [("Monastery", 1.0)]) == "Monastery"
    assert turn(0, []) is None


def test_weigh():
    assert weigh({"War-hold": 10, "Monastery": 20}, MIX) == 14.0
    assert weigh({"War-hold": 10}, MIX) == 10.0
    assert weigh({"Monastery": 0, "War-hold": True}, MIX) == 0.0
    assert weigh({"Garden fort": 100}, MIX) is None


def test_interleave():
    lists = {
        "War-hold": ["shared", "a2", "a3"],
        "Monastery": ["shared", "b2", "b3", "b4"],
        "Garden fort": ["garden"],
    }
    expected = ["shared", "b2", "a2", "b3", "a3", "b4"]
    assert interleave(lists, MIX, 10) == expected
    assert interleave(lists, MIX, 4) == expected[:4]
    assert interleave({"War-hold": [[1], [1], [2]]}, MIX, 5) == [[1], [2]]
    assert interleave(lists, [], 10) == []


def test_words():
    assert words([]) == ""
    assert words([("War-hold", 1.0)]) == "a War-hold"
    assert words(MIX) == "part War-hold (60%), part Monastery (40%)"
    assert words([("War-hold", 0.625), ("Monastery", 0.375)]) == "part War-hold (62%), part Monastery (38%)"


def test_broken_input():
    malformed = [None, True, "War-hold", ["War-hold"], ["Monastery", True], [None, 1.0]]
    assert parts(None, TYPES) == []
    assert parts(True, TYPES) == []
    assert parts({"piety": 60}, ["Monastery"]) == []
    assert parts({"piety": True, "welfare": None, "trade": "50"}, TYPES) == []
    assert parts({"piety": 100}, {"Bad": True, "Empty": {"piety": False}, "Valid": {"piety": 100}}) == [("Valid", 1.0)]
    assert parts(TYPES["War-hold"], TYPES, least=True, most=None) == [("War-hold", 1.0)]
    assert strength({"piety": True, "welfare": [], "trade": None}, None) == 0.0
    assert assign(None, MIX) == {}
    assert assign(["room"], malformed) == {}
    assert assign([None, [], {}, "room"], MIX, own=True, start=True) == {"room": "War-hold"}
    assert turn(0, malformed) is None
    assert turn(True, MIX) is None
    assert turn(-1, MIX) is None
    assert weigh(None, MIX) is None
    assert weigh({"War-hold": [], "Monastery": True}, MIX) is None
    assert interleave(None, MIX, 10) == []
    assert interleave({"War-hold": "room", "Monastery": [None, "hall"]}, MIX, 10) == ["hall"]
    assert interleave({"War-hold": ["room"]}, MIX, True) == []
    assert words(malformed) == ""
    assert words(malformed + [["War-hold", 1.0]]) == "a War-hold"


def test_inputs_unchanged_and_repeatable():
    sliders = _mix(dict(MIX))
    saved_parts = [list(entry) for entry in MIX]
    calls = [
        (parts, (sliders, TYPES)),
        (strength, (sliders, TYPES)),
        (assign, (["hall", "temple", "cellar"], saved_parts, {"Monastery": ["temple"]}, 1)),
        (turn, (8, saved_parts)),
        (weigh, ({"War-hold": 10, "Monastery": 20}, saved_parts)),
        (interleave, ({"War-hold": ["hall"], "Monastery": ["hall", "temple"]}, saved_parts, 4)),
        (words, (saved_parts,)),
    ]
    for function, args in calls:
        before = repr(args)
        first = function(*args)
        assert repr(args) == before
        assert function(*args) == first
        assert repr(args) == before


if __name__ == "__main__":
    test_every_pair()
    test_three_types_and_limits()
    test_pure_halved_and_middle()
    test_assign_shares_and_rotation()
    test_assign_ownership()
    test_turn()
    test_weigh()
    test_interleave()
    test_words()
    test_broken_input()
    test_inputs_unchanged_and_repeatable()
    print("11 passed, 0 failed")
