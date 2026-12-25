"""(0.112 craft, 7.4) A name of its own for every squad: by the preset, by the seed, no two alike.

    python tests/test_112_craft_names.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parent.parent
from harness import finish, test  # noqa: E402

sys.path.insert(0, str(ROOT / "brain"))
import planner  # noqa: E402,F401
import features  # noqa: E402
import planner_squad_names as N  # noqa: E402
from design_rules import PRESET_SLIDERS  # noqa: E402
from planner_core import PLANNER_CONFIG, Memory  # noqa: E402

features.load()
WORDS = re.findall(r"'([^']+)'", re.search(r"SCREEN_WORDS = \{(.*?)\}", (ROOT / "lua/ai-feat-naming.lua").read_text(encoding="utf-8"), re.S).group(1))


def squad(i, name="", **kw):
    return {"id": i, "name": name, "members": 10, "ai_uniform": "Melee, metal armor ", **kw}


def ask(squads, traits=None, seed="a", ext=None, **kw):
    m = Memory()
    m.culture = {"seed": seed}
    m.ext = {"saga": ext or {}}
    ps = []
    N.rule({"military": {"squads": squads}, **kw}, NS(memory=m, cfg=dict(PLANNER_CONFIG), traits=traits or {}), ps, [])
    return ps


def all_names(traits, seed, n=14):
    squads = [squad(i, ai_uniform="Crossbows, metal armor" if i % 4 == 3 else "Melee, metal armor ") for i in range(n)]
    for _ in range(n):
        p = ask(squads, traits, seed)[0].action
        next(q for q in squads if q["id"] == p["squad_id"])["name"] = p["name"]
    assert ask(squads, traits, seed) == []
    return [q["name"] for q in squads]


@test("25 Dec: eight squads called '' - every preset names fourteen, none like another, each one the bridge takes")
def _():
    assert not features.ERRORS, features.ERRORS
    for who, traits in PRESET_SLIDERS.items():
        for seed in ("a", "b.5003~x"):
            low = [n.lower() for n in all_names(traits, seed)]
            for i, n in enumerate(low):
                assert len(n) <= 40 and re.fullmatch(r"[a-z' -]+", n), n
                assert not any(w in n for w in WORDS), (who, n)
                assert not any(n in o or o in n for j, o in enumerate(low) if i != j), (who, n, low)


@test("two presets share no name, two forts of one preset hardly any")
def _():
    every = {who: set(all_names(t, "a", 8)) for who, t in PRESET_SLIDERS.items()}
    for a in every:
        for b in every:
            assert a == b or not every[a] & every[b], (a, b, every[a] & every[b])
    t = PRESET_SLIDERS["War-hold"]
    assert len(set(all_names(t, "a", 8)) & set(all_names(t, "b", 8))) <= 2


@test("a name once there stays; none is given in an alarm, to a squad away or empty, by a report that names nobody, or switched off")
def _():
    assert ask([squad(1, "The Player's Own")]) == []
    assert ask([squad(1)], civ_alert=True) == [] and ask([squad(1, away=3)]) == [] and ask([squad(1, members=0)]) == []
    assert ask([{"id": 1, "members": 5}]) == []
    m = Memory()
    ps = []
    N.rule({"military": {"squads": [squad(1)]}}, NS(memory=m, cfg={**PLANNER_CONFIG, "saga_squad_names_on": False}, traits={}), ps, [])
    assert ps == []


@test("a refused name is asked otherwise next time, three times at most")
def _():
    m = Memory()
    seen = []
    for i in range(4):
        ps = []
        N.rule({"military": {"squads": [squad(7)]}}, NS(memory=m, cfg=dict(PLANNER_CONFIG), traits={}), ps, [])
        if not ps:
            break
        seen.append(ps[0].action["name"])
        N.record(ps[0].action, {"ok": False, "error": "too like"}, m, 0)
    assert len(seen) == 3 and len(set(seen)) == 3, seen


if __name__ == "__main__":
    sys.exit(finish())
