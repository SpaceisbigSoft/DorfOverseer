"""brain/rule_writer.py: the offline rule-writer's prompt and the answer
checked into experiment specs; no tokens without the player's switch.

    python tests/test_rule_writer.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import rule_writer as RW  # noqa: E402
import experiment as X  # noqa: E402

NOISE = {"deaths_insane_brawl": {"24": 3}}


@test("an adjust proposal becomes a spec with control, guards and the reading rule; within bounds it checks clean")
def _():
    ans = {"proposals": [{"kind": "adjust", "why": "insane deaths lead", "adjust": {"drink_per_dwarf": 25},
                          "primary": {"measure": "deaths_insane_brawl", "better": "lower", "min_effect": 2},
                          "hypothesis": "more drink, fewer tantrums"}]}
    r = RW.specs_from(json.dumps(ans), noise=NOISE)
    assert len(r) == 1 and r[0]["kind"] == "adjust", r
    spec = r[0]["spec"]
    assert r[0]["problems"] == [], r[0]["problems"]
    assert spec["arms"]["control"] == {} and list(spec["arms"].values())[1] == {"adjust": {"drink_per_dwarf": 25}}
    assert {"measure": "deaths_thirst", "better": "lower"} in spec["guards"]
    assert X.check(spec) == []


@test("out of bounds, two numbers, an unknown measure, a missing noise: each said")
def _():
    ans = {"proposals": [
        {"kind": "adjust", "adjust": {"drink_per_dwarf": 99}, "primary": {"measure": "deaths_all", "better": "lower"}},
        {"kind": "adjust", "adjust": {"drink_per_dwarf": 20, "meals_per_dwarf": 10},
         "primary": {"measure": "deaths_insane_brawl", "better": "lower"}},
        {"kind": "adjust", "adjust": {"idle_share": 0.2}, "primary": {"measure": "happiness", "better": "up"}}]}
    r = RW.specs_from(ans, noise=NOISE)
    assert any("outside its bounds" in p for p in r[0]["problems"])
    assert "one number per proposal" in r[1]["problems"]
    assert any("unknown" in p for p in r[2]["problems"]) and any("lower or higher" in p for p in r[2]["problems"])
    assert any("noise" in p for p in RW.specs_from(ans)[0]["problems"])


@test("ideas kept as words for a chat to build; at most MAX_PROPOSALS; a non-JSON answer refused; empty is fine")
def _():
    ans = "Here you go: " + json.dumps({"proposals": [
        {"kind": "idea", "rule": "traps", "idea": "never trap the cavern way's tiles", "why": "C"}] * 5})
    r = RW.specs_from(ans, noise=NOISE)
    assert len(r) == RW.MAX_PROPOSALS and r[0]["kind"] == "idea" and r[0]["problems"] == []
    assert RW.specs_from({"proposals": []}) == []
    try:
        RW.specs_from("no json here")
        raise AssertionError("refused")
    except ValueError:
        pass


@test("no tokens without config.json rule_writer_tokens: ask refuses; the instructions name the measures and the never list")
def _():
    RW._allowed = lambda: False
    try:
        RW.ask({}, "x")
        raise AssertionError("refused")
    except PermissionError:
        pass
    ins = RW.instructions()
    assert "deaths_failed_mood" in ins and "deaths_insane_brawl" in RW.instructions(2)
    assert "deaths_were" in ins and "keeps dwarves alive" in ins and "create units" in ins


if __name__ == "__main__":
    finish()
