import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))

from war_answers import NEAR, SEASON, choose, due, options, wants


def always(_part, _spot):
    return True


def test_each_answer_can_be_chosen():
    expected = {
        "breach_open": [("cages", 0.60), ("barracks", 0.55), ("archers", 0.50)],
        "breach_dug": [("barracks", 0.65), ("hospital", 0.45), ("storage", 0.40)],
        "gate_dead": [("archers", 0.65), ("thrower", 0.60), ("memorial", 0.50), ("barracks", 0.45)],
        "long_siege": [("storage", 0.70), ("hospital", 0.50)],
        "flyer": [("archers", 0.60), ("barracks", 0.40)],
        "thief": [("cages", 0.70)],
        "victory": [("memorial", 0.60), ("garden", 0.55)],
        "quiet": [("garden", 0.60), ("storage", 0.40)],
    }
    for kind, rows in expected.items():
        event = {"k": kind, "why": kind}
        assert [(option["id"], option["score"]) for option in options(event, {}, always)] == rows
        for part, _ in rows:
            work = choose([event], {}, lambda candidate, _spot: candidate == part)
            assert work["part"] == part
            assert work["event"] is event


def test_each_lean_applies_at_full_and_half_strength():
    cases = {
        "meet": [("gate_dead", "barracks", 0.20), ("breach_dug", "hospital", 0.10), ("victory", "memorial", 0.05)],
        "lure": [("thief", "cages", 0.20), ("flyer", "barracks", 0.10)],
        "shoot": [("flyer", "archers", 0.20), ("gate_dead", "thrower", 0.20)],
        "outlast": [("long_siege", "storage", 0.20), ("thief", "cages", 0.10)],
        "see": [("quiet", "garden", 0.10), ("long_siege", "hospital", 0.10), ("thief", "cages", 0.05)],
        "under": [("flyer", "barracks", 0.10), ("quiet", "storage", 0.10)],
    }
    for way, rows in cases.items():
        for kind, part, bonus in rows:
            event = {"k": kind}

            def can(candidate, _spot):
                return candidate == part

            base = options(event, {}, can)[0]["score"]
            assert options(event, {"first": way}, can)[0]["score"] == round(base + bonus, 4)
            assert options(event, {"second": way}, can)[0]["score"] == round(base + bonus / 2, 4)


def test_war_hold_and_merchant_city_both_choose_archers():
    event = {"k": "gate_dead", "spot": "west gate", "why": "The west gate lost its guard"}
    war_hold = {"first": "meet", "second": "shoot"}
    merchant_city = {"first": "shoot", "second": None}

    # War-hold: archers .65 + .10 = .75, thrower .60 + .10 = .70,
    # barracks .45 + .20 = .65, memorial .50 + .05 = .55.
    # Merchant city: archers .65 + .20 = .85, thrower .60 + .20 = .80,
    # memorial .50 and barracks .45. Archers lead in both forts.
    assert [option["score"] for option in options(event, war_hold, always)] == [0.75, 0.70, 0.65, 0.55]
    assert [option["score"] for option in options(event, merchant_city, always)] == [0.85, 0.80, 0.50, 0.45]
    for ways in (war_hold, merchant_city):
        work = choose([event], ways, always)
        assert work == {
            "event": event,
            "part": "archers",
            "spot": "west gate",
            "label": "an archers' room",
            "why": "The west gate lost its guard: an archers' room",
        }
        assert work["event"] is event


def test_ties_follow_parts_order():
    event = {"k": "breach_open"}
    choices = options(event, {"second": "shoot"}, always)
    assert [(option["id"], option["score"]) for option in choices] == [
        ("archers", 0.60), ("cages", 0.60), ("barracks", 0.55),
    ]


def test_blocked_gate_work_falls_to_the_next_part():
    event = {"k": "breach_open", "spot": "east gate"}
    calls = []

    def can(part, spot):
        calls.append((part, spot))
        return (part, spot) != ("cages", "east gate")

    work = choose([event], None, can)
    assert work["part"] == "barracks"
    assert work["spot"] == ""
    assert sorted(calls) == [("archers", "east gate"), ("barracks", ""), ("cages", "east gate")]
    assert options({"k": "thief"}, None, always)[0]["spot"] == ""


def test_events_are_answered_in_order_when_possible():
    thief = {"k": "thief"}
    quiet = {"k": "quiet"}
    siege = {"k": "long_siege"}
    work = choose([thief, quiet, siege], None, lambda part, _spot: part != "cages")
    assert work["event"] is quiet
    assert work["part"] == "garden"
    assert choose([thief, quiet, siege], None, lambda _part, _spot: False) is None


def test_draw_gets_only_options_strictly_within_near():
    assert NEAR == 0.15
    event = {"k": "gate_dead", "why": "The gate fell"}

    def draw(close, current_event):
        assert current_event is event
        assert [(option["id"], option["score"]) for option in close] == [
            ("thrower", 0.60), ("archers", 0.53), ("memorial", 0.50),
        ]
        return close[1], "the militia asked for it"

    work = choose([event], None, always, draw=draw, given={"archers": 1})
    assert work["part"] == "archers"
    assert work["why"] == "The gate fell: an archers' room, the militia asked for it"


def test_draw_is_skipped_when_only_the_best_is_close():
    def draw(_choices, _event):
        raise AssertionError("draw called with only one close option")

    work = choose([{"k": "breach_dug"}], None, always, draw=draw)
    assert work["part"] == "barracks"


def test_given_reduces_scores_and_caps_the_penalty():
    thief = {"k": "thief"}
    for times, score in [(0, 0.70), (1, 0.58), (2, 0.46), (3, 0.34), (20, 0.34)]:
        assert options(thief, None, always, given={"cages": times})[0]["score"] == score

    event = {"k": "gate_dead"}
    assert choose([event], None, always, given={"archers": 1})["part"] == "thrower"


def test_wants_preserves_order_and_removes_duplicates():
    events = [{"k": kind} for kind in ("gate_dead", "flyer", "victory", "quiet")]
    assert wants(events, None) == ["archers", "memorial", "garden"]
    assert wants(events, None, given={"archers": 1}) == ["thrower", "archers", "memorial", "garden"]


def test_due_on_both_sides_of_the_season_boundary():
    assert SEASON == 84 * 1200
    assert due(None, 500)
    assert due(500, 499)
    assert not due(500, 500)
    assert not due(500, 500 + SEASON - 1)
    assert due(500, 500 + SEASON)
    assert due(500, 500 + SEASON + 1)


def test_broken_inputs_are_treated_as_absent():
    for events in (None, "thief", {"k": "thief"}, [None, "thief", {}, {"k": []}, {"k": "unknown"}]):
        assert choose(events, None, always) is None
        assert wants(events, None) == []

    assert options(None, None, always) == []
    event = {"k": "thief", "spot": [], "why": {}}
    expected = [{"id": "cages", "score": 0.70, "label": "cage traps inside the gate", "spot": ""}]
    for given in ([], {"cages": True}, {"cages": None}, {"cages": "2"}, {"cages": -1}):
        assert options(event, {"first": [], "second": {}}, always, given=given) == expected
    assert choose([event], None, always)["why"] == ": cage traps inside the gate"
    assert due(True, 500)
    assert due("500", 500)
    assert not due(500, None)
    assert not due(500, True)


if __name__ == "__main__":
    fns = [fn for name, fn in sorted(globals().copy().items()) if name.startswith("test_") and callable(fn)]
    for fn in fns:
        fn()
    print(f"{len(fns)} passed, 0 failed")
