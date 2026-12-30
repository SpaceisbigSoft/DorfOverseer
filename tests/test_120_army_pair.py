from __future__ import annotations
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import io
import json
from contextlib import redirect_stdout
from tempfile import TemporaryDirectory

from army_pair import gates_from, load, main, place, read, rule, table, tally


def _battle(number, **fields):
    return {
        "name": f"{number} goblin", "kind": "held", "variant": "plain",
        "army": 10, "killed": 2, "lost": 0, "soldiers": 8, "days_shut": 1.25,
        "deaths": [], **fields,
    }


def _game(night, name, parts, *, again=False, outcome="pass", stopped=None, reasons=()):
    folder = night / (f"{name}-again" if again else name)
    folder.mkdir()
    game_file = folder / f"{name}.json"
    game_file.write_text(json.dumps({"outcome": outcome, "reasons": reasons, "parts": parts}), encoding="utf-8")
    exit_code = {"pass": 0, "fail": 1, "void": 2}[outcome]
    (folder / "beside.json").write_text(json.dumps({"exit": exit_code, "stopped": stopped}), encoding="utf-8")
    return game_file


# (0.120) Seven fought battles qualify even when the game is void.
@test("a void game is read and reports why it ended")
def void_game_is_read():
    with TemporaryDirectory() as temp:
        night = Path(temp)
        parts = [_battle(i) for i in range(1, 8)] + [_battle(8, kind="parley")]
        _game(night, "armies", parts, outcome="void", stopped="night ended", reasons=["game reason"])
        _game(night, "armies_late", [_battle(i) for i in range(1, 9)], outcome="fail")
        game = load(night, "armies")
        assert game["ended"] == "no verdict: night ended"
        assert len(game["fought"]) == 7
        assert game["left_out"] == ["8 goblin (parley)"]
        lines = read(night)
        assert "armies ended without a verdict: night ended; its 7 battles fought are read" in lines
        assert "left out: 8 goblin (parley)" in lines
        assert "armies_late: failed" in lines
        assert lines[-1].startswith("NOT SHOWN:")


@test("a readable second go is preferred and a broken one falls back")
def second_go():
    with TemporaryDirectory() as temp:
        night = Path(temp)
        _game(night, "armies", [_battle(1)])
        second = _game(night, "armies", [_battle(2, kind="breached")], again=True, outcome="void", reasons=["cut short"])
        game = load(night, "armies")
        assert game["folder"] == second.parent
        assert game["ended"] == "no verdict: cut short"
        assert [part["name"] for part in game["fought"]] == ["2 goblin"]

        for broken in ("{", "null"):
            second.write_text(broken, encoding="utf-8")
            game = load(night, "armies")
            assert game["folder"] == night / "armies"
            assert game["ended"] == "passed"
            assert [part["name"] for part in game["fought"]] == ["1 goblin"]


@test("the rule applies the minimum, death margins, and shut-out threshold")
def rule_cases():
    cases = [
        (5, 5, 33, 0, 5, "VOID", ("5", "6")),
        (6, 5, 0, 20, 0, "VOID", ("5", "6")),
        (6, 6, 33, 0, 0, "AGAINST", ("33",)),
        (6, 6, 15, 0, 0, "AGAINST", ("15",)),
        (6, 6, 0, 0, 5, "AGAINST", ("5 shut out",)),
        (6, 6, 0, 20, 0, "FOR", ("20",)),
        (6, 6, 0, 15, 4, "FOR", ("15", "4 shut out")),
        (6, 6, 0, 20, 5, "AGAINST", ("5 shut out",)),
        (6, 6, 17, 3, 4, "NOT SHOWN", ("17", "3", "4 shut out", "enemies inside the fort was not read")),
        (6, 6, 3, 17, 0, "NOT SHOWN", ("3", "17", "enemies inside the fort was not read")),
    ]
    for new_n, late_n, new_dead, late_dead, shut_out, expected, passages in cases:
        new = {"n": new_n, "dead": new_dead, "shut_out": shut_out}
        late = {"n": late_n, "dead": late_dead, "shut_out": 0}
        sign, words = rule(new, late)
        assert sign == expected, (new, late, sign, words)
        assert all(passage in words for passage in passages), words
        assert words.endswith("One pair settles nothing by itself: gates_first_on stays on.")


@test("death places use cause, last known side, and distance to either gate")
def death_places():
    gates = [[137, 123, 165], [142, 123, 163]]
    part = {"how": {"lost": [
        {"id": 1, "last": {"out": False}},
        {"id": 2, "last": {"out": True}},
        {"id": 3, "last": None},
    ]}}
    near = [137, 117, 171]
    cases = [
        ({"class": "thirst_inside"}, "not in the siege"),
        ({"cause": "THIRST"}, "not in the siege"),
        ({"cause": "HUNGER"}, "not in the siege"),
        ({"class": "stress_insanity", "killer": None}, "not in the siege"),
        ({"id": 1, "cause": "DRAWBRIDGE", "where": near}, "own bridge"),
        ({"id": 1, "where": near}, "inside"),
        ({"id": 2, "where": near}, "at a gate"),
        ({"id": 3, "where": near}, "at a gate"),
        ({"where": [148, 129, 169]}, "at a gate"),
        ({"where": [148, 130, 169]}, "in the field"),
        ({"where": [137, 123, 172]}, "in the field"),
        ({"id": 2, "where": [0, 0, 0]}, "in the field"),
        ({"class": "stress_insanity", "killer": "goblin", "where": [0, 0, 0]}, "in the field"),
        ({"id": 1, "where": None}, "not read"),
        ({"where": [137, 123]}, "not read"),
    ]
    for death, expected in cases:
        assert place(death, part, gates) == expected, death
    assert place({"id": 2, "where": near}, part, []) == "in the field"


@test("tally and table report losses, places, and eligible holds")
def tally_and_table():
    first = _battle(1, army=12, killed=4, lost=4, soldiers=9, deaths=[
        {"id": 1, "soldier": True, "where": [137, 123, 165]},
        {"id": 2, "soldier": False, "class": "stranded", "where": [0, 0, 0]},
        {"id": 3, "soldier": False, "cause": "DRAWBRIDGE"},
    ])
    inside = _battle(2, variant="inside", army=5, killed=2, days_shut=0.75)
    reload = _battle(3, variant="reload", kind="fail", army=2, killed=1, lost=None, days_shut=None, deaths=[
        {"id": 4, "soldier": True},
    ])
    gates = [[137, 123, 165]]
    assert tally([first, inside, reload], gates) == {
        "n": 3, "came": 19, "killed": 7, "dead": 5, "soldiers_dead": 2, "civilians_dead": 2,
        "shut_out": 1, "days_shut": 2.0, "held": 1, "of": 2,
        "places": {"at a gate": 1, "in the field": 1, "own bridge": 1, "not read": 1},
    }
    lines = table({"fought": [first, inside, reload], "left_out": []}, gates)
    assert len(lines) == 3
    assert "1 goblin | plain | held | came 12 | killed 4 | soldiers at start 9" in lines[0]
    assert "dead 4 (1 soldiers, 2 civilians, 1 unclassified)" in lines[0]
    assert all(f"{location} 1" in lines[0] for location in ("at a gate", "in the field", "own bridge"))


@test("both tables include every fight but the comparison uses only the first matched fights")
def matched_fights():
    with TemporaryDirectory() as temp:
        night = Path(temp)
        early = [_battle(i) for i in range(1, 7)]
        early += [_battle(7, lost=33), _battle(8, lost=5, deaths=[{"class": "stranded"} for _ in range(5)])]
        late = [_battle(1, lost=20)] + [_battle(i) for i in range(2, 7)]
        _game(night, "armies", early)
        _game(night, "armies_late", late)
        lines = read(night)
        assert any(line.startswith("7 goblin |") and "dead 33" in line for line in lines)
        assert any(line.startswith("8 goblin |") and "dead 5" in line for line in lines)
        assert any(line.startswith("armies (first 6 battles):") and "dead 0" in line for line in lines)
        assert any(line.startswith("armies_late (first 6 battles):") and "dead 20" in line for line in lines)
        assert lines[-1].startswith("FOR:")


@test("junk parts, death entries, and missing fields can be read")
def junk_and_missing():
    with TemporaryDirectory() as temp:
        night = Path(temp)
        parts = [None, "junk", [], {},
                 {"name": "1 goblin", "kind": "held", "army": [], "days_shut": "junk",
                  "deaths": [None, [], {"where": None}], "how": {"lost": [None]}}]
        path = _game(night, "armies", parts, outcome="void")
        (path.parent / "beside.json").write_text("broken", encoding="utf-8")
        game = load(night, "armies")
        assert game["ended"] == "no verdict: reason not recorded"
        assert game["left_out"] == ["unknown (unknown)"]
        assert len(game["fought"]) == 1
        total = tally(game["fought"], [])
        assert total["came"] == total["killed"] == total["days_shut"] == 0
        assert total["dead"] == 1
        assert total["soldiers_dead"] == total["civilians_dead"] == 0
        assert total["places"] == {"not read": 1}
        assert any("1 goblin | unknown | held" in line for line in read(night))

        path.write_text('{"parts": null}', encoding="utf-8")
        assert load(night, "armies")["fought"] == []


@test("gate text accepts integer triples and rejects malformed triples")
def gate_text():
    assert gates_from("137,123,165; 142,123,163") == [[137, 123, 165], [142, 123, 163]]
    assert gates_from(" -1, +2, 0 ") == [[-1, 2, 0]]
    assert gates_from("") == []
    for junk in ("gate", "1,2", "1,2,3,4", "1.5,2,3", "1,2,3;", "1,,3"):
        try:
            gates_from(junk)
        except ValueError as error:
            assert "gate" in str(error)
        else:
            raise AssertionError(f"accepted malformed gate coordinates {junk!r}")


@test("main exits 2 without either game and 0 with one or both games")
def main_status():
    with TemporaryDirectory() as temp:
        night = Path(temp)
        output = io.StringIO()
        with redirect_stdout(output):
            assert main([temp]) == 2
        assert output.getvalue().splitlines() == [
            "armies: no readable game file",
            "armies_late: no readable game file",
        ]

        _game(night, "armies_late", [_battle(1, deaths=[{"where": [137, 123, 165]}], lost=1)])
        output = io.StringIO()
        with redirect_stdout(output):
            assert main([temp, "--gates", "137,123,165"]) == 0
        lines = output.getvalue().splitlines()
        assert "armies: no readable game file" in lines
        assert any(line.startswith("1 goblin |") and "where: at a gate 1" in line for line in lines)

        _game(night, "armies", [_battle(1)])
        output = io.StringIO()
        with redirect_stdout(output):
            assert main([temp]) == 0
        assert output.getvalue().splitlines()[-1].startswith("VOID:")


if __name__ == "__main__":
    sys.exit(finish())
