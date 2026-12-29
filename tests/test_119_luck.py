"""History and close calls in fortress culture.

    python tests/test_119_luck.py
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "brain")]
from harness import finish, test  # noqa: E402

import culture  # noqa: E402
import fort_seed  # noqa: E402
import leanings  # noqa: E402
import lots  # noqa: E402
import weights  # noqa: E402
from util import DAY_TICKS, YEAR_TICKS  # noqa: E402


def resolve(history, year=250, traits=None):
    profile = culture.profile_from(traits or {}, history)
    culture.update_eras(history, profile, year)
    return profile


@test("only close options draw, higher scores win more, and distant options cannot widen the band")
def _():
    options = [{"id": "first", "score": 0.15}, {"id": "second", "score": 0.10},
               {"id": "third", "score": 0.05}, {"id": "far", "score": -30.0}]
    draws = Counter()
    for seed in range(300):
        pick, why = lots.draw(options, str(seed), {}, "halls")
        draws[pick["id"]] += 1
        assert why == "drawn among 3 close choices (first, second, third)"
        assert lots.draw(options[:3], str(seed), {}, "halls") == (pick, why)
        assert lots.draw([options[0], options[-1]], str(seed), {}, "halls") == (options[0], "")
    assert draws["first"] > draws["second"] > draws["third"] > draws["far"] == 0, draws


@test("copies use the same number until their lasting stories differ")
def _():
    a = {"seed": "The same fort", "culture_lots_on": True}
    b = json.loads(json.dumps(a))
    number = lots._number
    assert number(a["seed"], a, "halls") == number(b["seed"], b, "halls")
    culture.note_events(a, [{"kind": "invasion", "year": 250}])
    culture.note_events(b, [{"kind": "invasion", "year": 251}])
    assert a["sieges"] == b["sieges"] == 1
    assert number(a["seed"], a, "halls") != number(b["seed"], b, "halls")
    a["sieges"] += 1
    a["explore"] = {"rate": 0.15, "turn": 252}
    c = json.loads(json.dumps(a))
    c["sieges"] = 999
    c["explore"]["turn"] += 1
    assert number(a["seed"], a, "halls") == number(c["seed"], c, "halls")


@test("a written runner-up holds over a year of daily reads, then an age opens one new draw")
def _():
    area = next(a for a, d in weights.areas().items() if d["key"] == "hall")
    real_score, real_setting = weights.score_area, weights._setting
    ranked = real_score(area, {}, {})
    for i, row in enumerate(ranked):
        row["score"] = (0.10, 0.09)[i] if i < 2 else -1.0
    seed = next(str(n) for n in range(300)
                if lots.draw(ranked, str(n), {}, area)[0]["id"] == ranked[1]["id"])
    history = {"seed": seed, "culture_lots_on": True}

    def score(a, *args):
        return ranked if a == area else real_score(a, {}, {})

    def setting(name, quirks):
        return 0 if name == "stickiness" else real_setting(name, quirks)

    with patch.object(weights, "score_area", side_effect=score), \
            patch.object(weights, "_setting", side_effect=setting), \
            patch.object(lots, "draw", wraps=lots.draw) as draws:
        def hall_draws():
            return sum(call.args[3] == area for call in draws.call_args_list)

        before = json.dumps(history)
        assert culture.profile_from({}, history)["hall"] == ranked[1]["value"]
        assert json.dumps(history) == before
        resolve(history)
        opening = history["lot_choices"][area].copy()
        assert opening["id"] == ranked[1]["id"] and opening["why"].startswith("drawn among 2")
        for day in range(YEAR_TICKS // DAY_TICKS):
            if day % 13 == 0:
                culture.note_events(history, [{"kind": "invasion", "year": 250}])
            if day == 168:
                history = json.loads(json.dumps(history))
            assert resolve(history)["hall"] == ranked[1]["value"]
            assert history["choices"][area] == opening["id"]
            assert history["lot_choices"][area] == opening
            line = next(row for row in culture.explain({}, history) if row["area"] == area)
            assert opening["why"] in line["why"]
        assert hall_draws() == 1

        # An age needs a score change. The runner-up has drawn level.
        ranked[1]["score"] = ranked[0]["score"]
        history["eras"].append({"year": 251, "title": "The Siege Age", "event": "siege",
                                "style": history["eras"][-1]["style"]})
        resolve(history, 251)
        assert hall_draws() == 2
        after_age = history["lot_choices"][area].copy()
        assert after_age["age"] == ["age/siege", 251]
        culture.note_events(history, [{"kind": "invasion", "year": 251}])
        resolve(history, 251)
        assert hall_draws() == 2 and history["lot_choices"][area] == after_age

        ranked[0]["score"] = 1.0
        assert resolve(history, 251, {"grandeur": 1})["hall"] == ranked[0]["value"]
        assert history["choices"][area] == ranked[0]["id"]


@test("older events still weigh after the event list fills and the visible ages are trimmed")
def _():
    a = {"seed": "Old", "culture_lots_on": True}
    b = dict(a)
    lots.note(a, "siege", 200)
    lots.note(b, "siege", 201)
    for h in (a, b):
        for i in range(3 * lots.MAX_EVENTS):
            lots.note(h, "citizen death", 202 + i // 10)
            assert len(h["lot_events"]) <= lots.MAX_EVENTS
        h["eras"] = [{"year": 250, "event": "siege"}]
        before = lots._number(h["seed"], h, "halls")
        lots.keep(h, {})
        assert len(h["lot_events"]) == lots.MAX_EVENTS
        assert lots._number(h["seed"], h, "halls") == before
        h["eras"].clear()
        assert lots._number(h["seed"], h, "halls") == before
        assert lots._number(h["seed"], json.loads(json.dumps(h)), "halls") == before
    assert lots._number("Old", a, "halls") != lots._number("Old", b, "halls")

    old = {"seed": "Old", "lot_events": [["siege", i] for i in range(200)]}
    lots.configure(old, True)
    assert len(old["lot_events"]) == lots.MAX_EVENTS and old["lot_digest"]


@test("an age opens only the closest changed call, once in five years, with kept records intact")
def _():
    data = weights.areas()
    hall, finish_area = (next(a for a, d in data.items() if d["key"] == key)
                         for key in ("hall", "smooth"))
    rows = {a: weights.score_area(a, {}, {}) for a in data}
    for a in (hall, finish_area):
        for i, row in enumerate(rows[a]):
            row["score"] = (0.1, 0.08)[i] if i < 2 else -1.0
    h = {"seed": "Steady", "culture_lots_on": True}

    def age(year):
        h["eras"].append({"year": year, "title": "The Siege Age", "event": "siege",
                          "style": h["eras"][-1]["style"]})

    with patch.object(weights, "score_area", side_effect=lambda a, *args: rows[a]), \
            patch.object(lots, "draw", wraps=lots.draw) as draws:
        resolve(h)
        original = json.loads(json.dumps(h["lot_choices"]))
        draws.reset_mock()
        age(251)
        resolve(h, 251)
        assert draws.call_count == 0 and h["lot_choices"] == original

        rows[hall][1]["score"] = 0.099
        rows[finish_area][1]["score"] = 0.095
        age(252)
        before = json.dumps(h)
        one = weights.choose(hall, {}, h)
        every = weights.choose_all({}, h)
        assert one == every[hall] and json.dumps(h) == before
        assert every[finish_area]["lot"] == original[finish_area]
        draws.reset_mock()
        resolve(h, 252)
        assert [c.args[3] for c in draws.call_args_list] == [hall]
        assert h["lot_redraw_year"] == 252
        assert h["lot_choices"][finish_area] == original[finish_area]

        h = json.loads(json.dumps(h))
        draws.reset_mock()
        for year in (253, 254, 255, 256):
            age(year)
            resolve(h, year)
        assert draws.call_count == 0
        age(257)
        resolve(h, 257)
        assert [c.args[3] for c in draws.call_args_list] == [finish_area]
        assert h["lot_redraw_year"] == 257

        traditional = next(q for q, d in weights.data()["quirks"].items()
                           if d["name"].casefold() == "traditionalist")
        h["quirks"] = {traditional: {}}
        rows[hall][1]["score"] = 0.1
        kept = json.loads(json.dumps(h["lot_choices"]))
        draws.reset_mock()
        age(262)
        resolve(h, 262)
        assert draws.call_count == 0 and h["lot_choices"] == kept
        assert h["lot_redraw_year"] == 257


@test("old choices are taken up, safety keeps its rules, and twins and seedless histories use legacy choices")
def _():
    data = weights.areas()
    area = next(a for a, d in data.items() if d["key"] == "hall")
    old = weights.score_area(area, {}, {})[-1]["id"]
    history = {"seed": "Old#7", "choices": {area: old}}
    with patch("dfhack.read_config", return_value={}):
        assert fort_seed.settle(history, "Old#7", "copy") == "Old#7"
    assert history["culture_lots_on"] is True
    assert weights.choose(area, {}, history)["id"] == old
    resolve(history)
    assert history["choices"][area] == old and not history["lot_choices"][area]["why"]

    safety = {a for a, d in data.items() if d["key"] == "entry_doors"} | {"defence", "traps"}
    assert len(safety) == 3 and safety <= data.keys()
    legacy = {"seed": "Twins#7", "explore": {"rate": 0.3, "turn": 250}}
    active = {**legacy, "culture_lots_on": True}
    for a in safety:
        assert weights.choose(a, {}, active) == weights.choose(a, {}, legacy)

    with patch("dfhack.read_config", return_value={"fort_seed": 0, "culture_lots_on": True}):
        for run in ("first", "second"):
            twin = {}
            assert fort_seed.settle(twin, f"Twins@{run}#7", run) == "Twins#7"
            assert weights.choose_all({}, twin) == weights.choose_all({}, {"seed": "Twins#7"})
    with patch("dfhack.read_config", return_value={"culture_lots_on": False}):
        fort_seed.settle(active, "Twins#7", "first")
    assert weights.choose_all({}, active) == weights.choose_all({}, legacy)
    assert weights.choose_all({}, {"culture_lots_on": True}) == weights.choose_all({}, {})


@test("300 forts of one setting keep its leading choices, yet any two differ in 2 to 3 of 6 matters of taste")
def _():
    taste = [a for a, d in weights.areas().items() if a not in weights.EXPLORE_AREAS and lots.taste(d)]
    assert len(taste) == 6, taste
    presets = (("Monastery", {"piety": 100, "welfare": 40}),
               ("Merchant city", {"trade": 80, "outsiders": 50}))
    n = 300
    pairs = n * (n - 1) // 2
    for name, traits in presets:
        counts = {a: Counter() for a in taste}
        for i in range(n):
            seed = f"Fort-{i}#7"
            history = {"seed": seed, "culture_lots_on": True, "leanings": {"own": leanings.own_leanings(seed)}}
            choices = weights.choose_all(traits, history)
            for area in taste:
                counts[area][choices[area]["id"]] += 1
        for area, seen in counts.items():
            leading = weights.score_area(area, traits)[0]["id"]
            assert seen[leading] >= 0.85 * max(seen.values()), (name, area, seen)
        different = sum(pairs - sum(v * (v - 1) // 2 for v in seen.values()) for seen in counts.values())
        assert 2 * pairs <= different and 2 * different <= len(taste) * pairs, (name, different / pairs, counts)


if __name__ == "__main__":
    finish()
