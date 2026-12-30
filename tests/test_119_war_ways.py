import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))

import json

from war_ways import keep, pick, scores, words


CLOSE_SLIDERS = {"militarism": 100, "fortification": 100, "trade": 100, "mining": 150, "verticality": 50}
SHOOT_AT_MARGIN = {"militarism": 10, "trade": 66}


def _unexpected_draw(options):
    raise AssertionError(f"Unexpected draw with {options}")


def _choose_meet(options):
    assert options == [
        {"id": "under", "score": 1.2, "label": "go under and close every level"},
        {"id": "meet", "score": 1.1, "label": "meet them in the field"},
    ]
    return options[1], "the militia knows the ground"


def test_presets():
    presets = [
        ("War-hold", {"militarism": 124, "fortification": 120, "caution": 60, "engineering": 60, "outsiders": -80}, "meet"),
        ("Merchant city", {"trade": 120, "outsiders": 100, "militarism": 25}, "shoot"),
        ("Hermit hold", {"outsiders": -150, "trade": -100, "caution": 60, "surface": -60, "fortification": 100}, "outlast"),
        ("Monastery", {"piety": 150, "welfare": 80, "outsiders": 60, "militarism": -60, "trade": -30}, "see"),
        ("Garden fort", {"agriculture": 120, "husbandry": 80, "welfare": 40, "piety": 20, "mining": -60, "militarism": -30}, "see"),
        ("Deep mine", {"mining": 150, "verticality": 120, "surface": -100, "engineering": 60, "caution": -40, "militarism": 45}, "under"),
    ]
    for name, sliders, expected in presets:
        assert pick(sliders)["first"] == expected, name


def test_plain_fort():
    assert pick({}, draw=_unexpected_draw) == {"first": "meet", "second": None, "why": ""}


def test_lure_requires_true():
    sliders = {"engineering": 150, "fortification": 100}
    assert tuple(scores(sliders)) == ("meet", "shoot", "outlast", "see", "under")
    assert tuple(scores(sliders, lure_ok=True)) == ("meet", "lure", "shoot", "outlast", "see", "under")
    assert "lure" not in scores(sliders, lure_ok=1)
    assert pick(sliders)["first"] == "shoot"
    assert pick(sliders, lure_ok=True)["first"] == "lure"


def test_scores_clamp_and_ignore_broken_values():
    sliders = {
        "militarism": 10**400,
        "caution": -300,
        "welfare": True,
        "verticality": "100",
        "mining": float("nan"),
        "surface": None,
        "agriculture": [],
    }
    assert scores(sliders) == {"meet": 2.7, "shoot": 0.4, "outlast": -1.0, "see": -0.52, "under": 0.0}
    assert scores([]) == scores(None) == scores({})


def test_pick_breaks_first_ties_in_way_order_and_draws_only_second():
    assert pick(CLOSE_SLIDERS) == {"first": "shoot", "second": "under", "why": ""}
    assert pick(CLOSE_SLIDERS, draw=_choose_meet) == {
        "first": "shoot",
        "second": "meet",
        "why": "the militia knows the ground",
    }


def test_pick_second_must_score_above_point_two():
    sliders = {"mining": 60, "trade": 40}
    assert pick(sliders)["second"] is None
    assert pick({**sliders, "trade": 40.02})["second"] == "shoot"


def test_pick_second_can_score_exactly_forty_percent():
    sliders = {"militarism": 70, "welfare": 112.5}
    assert scores(sliders)["see"] == 0.32
    assert pick(sliders)["second"] == "see"
    assert pick({**sliders, "welfare": 112.475})["second"] is None


def test_pick_does_not_draw_at_a_gap_of_point_fifteen():
    sliders = {"militarism": 100, "trade": 80, "mining": 75}
    assert pick(sliders, draw=_unexpected_draw) == {"first": "meet", "second": "shoot", "why": ""}


def test_pick_ignores_broken_draw():
    expected = {"first": "shoot", "second": "under", "why": ""}
    assert pick(CLOSE_SLIDERS, draw="draw") == expected
    assert pick(CLOSE_SLIDERS, draw=lambda options: ({"id": "shoot"}, "wrong option")) == expected
    assert pick(CLOSE_SLIDERS, draw=lambda options: None) == expected


def test_keep_picks_when_there_is_no_valid_book():
    for book in (None, [], {}, {"first": "unknown"}, {"first": ["meet"]}):
        assert keep(book, {}, 120, "new fort") == {"first": "meet", "second": None, "since": 120, "why": ""}
    assert keep({}, CLOSE_SLIDERS, 120, None, draw=_choose_meet) == {
        "first": "shoot",
        "second": "meet",
        "since": 120,
        "why": "the militia knows the ground",
    }


def test_keep_changes_at_exactly_one_year_and_point_fifteen():
    book = {"first": "meet", "second": None, "since": 119, "why": ""}
    assert keep(book, SHOOT_AT_MARGIN, 120, "built the walls") == {
        "first": "shoot",
        "second": None,
        "since": 120,
        "why": "built the walls",
        "was": "meet",
    }


def test_keep_records_cause_and_draw_reason_on_change():
    book = {"first": "see", "second": None, "since": 119, "why": ""}
    assert keep(book, CLOSE_SLIDERS, 120, "built the walls", draw=_choose_meet) == {
        "first": "shoot",
        "second": "meet",
        "since": 120,
        "why": "built the walls; the militia knows the ground",
        "was": "see",
    }


def test_keep_waits_a_year_before_changing():
    book = {"first": "meet", "second": "see", "since": 120, "why": ""}
    assert keep(book, SHOOT_AT_MARGIN, 120, "built the walls") == book


def test_keep_requires_an_integer_year_to_change():
    book = {"first": "meet", "second": None, "since": 0, "why": ""}
    for year in (True, 1.0, "1", [], None):
        assert keep(book, SHOOT_AT_MARGIN, year, "built the walls") == book


def test_keep_requires_a_nonempty_string_cause_to_change():
    book = {"first": "meet", "second": None, "since": 119, "why": ""}
    for cause in ("", None, 1, ["built the walls"]):
        assert keep(book, SHOOT_AT_MARGIN, 120, cause) == book


def test_keep_requires_a_different_first_and_keeps_the_second():
    book = {"first": "shoot", "second": "see", "since": 119, "why": "built the walls", "was": "meet"}
    assert keep(book, CLOSE_SLIDERS, 120, "trained the militia", draw=_unexpected_draw) == book


def test_keep_requires_a_gain_of_at_least_point_fifteen():
    book = {"first": "meet", "second": "see", "since": 119, "why": ""}
    sliders = {**SHOOT_AT_MARGIN, "trade": 65.98}
    assert pick(sliders)["first"] == "shoot"
    assert keep(book, sliders, 120, "built the walls") == book


def test_keep_drops_an_unavailable_lure_immediately():
    book = {"first": "lure", "second": "see", "since": 120, "why": "prepared the lane"}
    for year in (119, None):
        assert keep(book, CLOSE_SLIDERS, year, None, draw=_choose_meet) == {
            "first": "shoot",
            "second": "meet",
            "since": year,
            "why": "no enemy walks into an open lane here",
            "was": "lure",
        }


def test_keep_available_lure_as_first():
    book = {"first": "lure", "second": "shoot", "since": 120, "why": "prepared the lane"}
    assert keep(book, {}, 120, "built the walls", lure_ok=True) == book


def test_keep_preserves_lure_as_second_when_it_holds():
    book = {"first": "meet", "second": "lure", "since": 120, "why": ""}
    assert keep(book, {}, 121, None) == book


def test_keep_clears_second_equal_to_first():
    book = {"first": "meet", "second": "meet", "since": 120, "why": ""}
    assert keep(book, {}, 120, None) == {**book, "second": None}


def test_keep_clears_invalid_second():
    for second in ("unknown", [], None):
        book = {"first": "meet", "second": second, "since": 120, "why": ""}
        assert keep(book, {}, 120, None) == {**book, "second": None}


def test_keep_rewinds_since_when_loading_an_older_save():
    book = {"first": "meet", "second": "see", "since": 121, "why": "trained the militia", "was": "lure"}
    assert keep(book, SHOOT_AT_MARGIN, 119, "built the walls", draw=_unexpected_draw) == {**book, "since": 119}


def test_keep_handles_missing_and_broken_book_fields():
    # (a book without its year is given this one, else it could never follow moved sliders)
    expected = {"first": "meet", "second": None, "since": 120, "why": ""}
    assert keep({"first": "meet"}, SHOOT_AT_MARGIN, 120, "built the walls") == expected
    book = {"first": "meet", "second": {}, "since": False, "why": [], "was": 1}
    assert keep(book, SHOOT_AT_MARGIN, 120, "built the walls") == expected
    assert keep(None, None, [], None) == {**expected, "since": None}


def test_keep_returns_new_book_without_mutating_input():
    book = {"first": "meet", "second": "meet", "since": 120, "why": ""}
    original = book.copy()
    held = keep(book, {}, 119, None)
    changed = keep(book, SHOOT_AT_MARGIN, 121, "built the walls")
    assert held is not book
    assert changed is not book
    assert book == original


def test_words_handles_missing_and_invalid_ways():
    assert words(None) == words({}) == words({"first": []}) == ""
    for second in ("meet", "unknown", [], None):
        assert words({"first": "meet", "second": second}) == "Way of war: meet them in the field"


def test_book_survives_json_round_trip():
    old = {"first": "see", "second": None, "since": 119, "why": ""}
    book = keep(old, CLOSE_SLIDERS, 120, "built the walls")
    loaded = json.loads(json.dumps(book))
    assert loaded == book
    assert keep(loaded, {}, 121, None) == book
    assert words(loaded) == "Way of war: shoot them from the walls, leaning to: go under and close every level"


if __name__ == "__main__":
    fns = [fn for name, fn in sorted(globals().copy().items()) if name.startswith("test_") and callable(fn)]
    for fn in fns:
        fn()
    print(f"{len(fns)} passed, 0 failed")
