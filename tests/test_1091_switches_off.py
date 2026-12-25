"""(0.109.1) config.json `switches_off`: this fort's own off switches (brain/switches_off.py), and the
two switches no test turned off (gear_rescue_on, smooth_on) through the whole plan.

    python tests/test_1091_switches_off.py
"""

from __future__ import annotations

import ast
import contextlib
import json
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(ROOT / "tests"))
TMP = Path(tempfile.mkdtemp())
os.environ["DFAI_LOG_DIR"] = str(TMP / "logs")
(TMP / "logs").mkdir()
from harness import finish, test  # noqa: E402

import dfhack  # noqa: E402
dfhack.CONFIG_PATH = TMP / "config.json"
import bridge_safety  # noqa: E402
import features  # noqa: E402
import planner  # noqa: E402
import report  # noqa: E402
import switches_off as so  # noqa: E402
from planner import Memory, PLANNER_CONFIG  # noqa: E402

features.load()


@contextlib.contextmanager
def config(**cfg):
    """config.json with these; the settings put back after."""
    before = dict(PLANNER_CONFIG)
    dfhack.CONFIG_PATH.write_text(json.dumps(cfg), encoding="utf-8")
    so._ASKED = None
    try:
        yield so.apply()
    finally:
        dfhack.CONFIG_PATH.unlink(missing_ok=True)
        PLANNER_CONFIG.clear()
        PLANNER_CONFIG.update(before)
        so.APPLIED.clear()
        so._ASKED = None


def types(**sections) -> list:
    s: dict = {}
    s.update({"date": {"year": 255, "tick": 40000, "day": 6, "month": "Slate", "season": "spring"},
              "dwarves": {"total": 40}, "labor": {"adults": 30}}, **sections)
    m = Memory()
    import digest
    s = digest.normalize(s)
    planner.note_cycle(s, m)
    return [p.action for p in planner.plan(s, m)[0]]


@test("the listed are off, the rest as they were; said in one line; a name twice counts once")
def _():
    want = ["wild_fliers_on", "smooth_on", "second_crossbow_squad_on", "smooth_on"]
    was = dict(PLANNER_CONFIG)
    with config(switches_off=want) as said:
        assert said == ["Switched off for this fort (config.json switches_off): wild_fliers_on, smooth_on, second_crossbow_squad_on."], said
        assert {k for k in PLANNER_CONFIG if PLANNER_CONFIG[k] != was.get(k)} == set(want)
        assert "smooth" not in features.active(PLANNER_CONFIG) and "marks" in features.active(PLANNER_CONFIG)


@test("no such name, a number setting, one that is no *_on, no text: a warning, nothing changed; the good ones go; no list at all: a warning")
def _():
    was = dict(PLANNER_CONFIG)
    bad = ["wild_flier_on", "smooth_per_hand", "safety_berserk_kill", 5, None, ["x"], "restart_backup_on"]
    with config(switches_off=bad) as said:
        assert len(said) == 1 and said[0].startswith("Warning") and "wild_flier_on" in said[0] and "own in config.json" in said[0], said
        assert PLANNER_CONFIG == was and not so.APPLIED
    with config(switches_off=["nonsense_on", "marks_on"]) as said:
        assert len(said) == 2 and PLANNER_CONFIG["marks_on"] is False, said
    for v in ("marks_on", {"marks_on": False}, True):
        with config(switches_off=v) as said:
            assert len(said) == 1 and "no list" in said[0] and PLANNER_CONFIG == was, (v, said)
    for cfg in ({}, {"switches_off": []}, {"switches_off": None}):
        with config(**cfg) as said:
            assert said == [] and PLANNER_CONFIG == was


@test("every *_on setting written in the brain can be named: in PLANNER_CONFIG, or in ELSEWHERE with its module's default")
def _():
    import importlib
    found = set()
    for f in [*(ROOT / "brain").glob("*.py"), *(ROOT / "brain" / "features").glob("*.py")]:
        for n in ast.walk(ast.parse(f.read_text(encoding="utf-8"))):
            for k, v in zip(n.keys, n.values) if isinstance(n, ast.Dict) else ():
                if isinstance(k, ast.Constant) and isinstance(k.value, str) and k.value.endswith("_on") \
                        and isinstance(v, ast.Constant) and isinstance(v.value, bool):
                    found.add(k.value)
    left = {k for k in found if not isinstance(PLANNER_CONFIG.get(k), bool)}
    assert left == set(so.ELSEWHERE), left ^ set(so.ELSEWHERE)
    for k, mod in so.ELSEWHERE.items():
        assert k in Path(importlib.import_module(mod).__file__).read_text(encoding="utf-8")
    import planner_fliers
    bird = {"id": 1, "agitated": True, "flier": True, "animal": True, "size": 90000, "attacking": True, "distance_to_nearest_dwarf": 3}
    assert planner_fliers.counts(bird, PLANNER_CONFIG) is True
    with config(switches_off=["wild_fliers_on"]):
        assert planner_fliers.counts(bird, PLANNER_CONFIG) is None


@test("the season's report names them; none: no such line")
def _():
    s = {"date": {"year": 255, "tick": 40000, "day": 6, "month": "Slate", "season": "spring"}}
    with config(switches_off=["marks_on"]):
        assert "- **Switched off (config.json):** marks_on\n" in report.text_for(s, Memory(), [], None)
    with config():
        assert "Switched off" not in report.text_for(s, Memory(), [], None)


@test("the overseer says it as it starts, before it plans")
def _():
    src = (ROOT / "brain" / "overseer_loop.py").read_text(encoding="utf-8")
    run = src[src.index("def _run(args)"):]
    assert run.index("switches_off.apply()") < run.index("while True:")


@test("a safety switch the keeper's own process asks (nothing applied there)")
def _():
    with config(switches_off=["safety_versions_on"]):
        PLANNER_CONFIG["safety_versions_on"] = True          # as in the keeper: not applied
        assert bridge_safety.on("safety_versions_on") is False and bridge_safety.on("safety_window_on") is True
    assert bridge_safety.on("safety_versions_on") is True


@test("gear_rescue_on, gear_far_on, smooth_on and marks_on off reach the game's side through the plan; once it has them, nothing")
def _():
    on = {"gear_far": {"far": True, "rescue": True}, "smoothing": {"mode": True, "open": 20, "later": 9, "ready": 5}, "marks": {"mode": True}}
    kinds = ("gear_far_mode", "smooth_tidy", "marks_mode")

    def sent(sections):
        return sorted((a for a in types(**sections) if a["type"] in kinds), key=lambda a: a["type"])
    assert sent({**on, "smoothing": {"mode": True, "open": 100, "later": 0, "ready": 0}}) == []
    with config(switches_off=["gear_rescue_on"]):
        assert [a for a in sent(on) if a["type"] == "gear_far_mode"] == [{"type": "gear_far_mode", "far": True, "rescue": False}]
        assert not [a for a in sent({**on, "gear_far": {"far": True, "rescue": False}}) if a["type"] == "gear_far_mode"]
    with config(switches_off=["gear_rescue_on", "gear_far_on", "smooth_on", "marks_on"]):
        assert sent(on) == [{"type": "gear_far_mode", "far": False, "rescue": False}, {"type": "marks_mode", "on": False},
                            {"type": "smooth_tidy", "all": True}], sent(on)
        assert sent({"gear_far": {"far": False, "rescue": False}, "smoothing": {"mode": False, "open": 900, "later": 2, "ready": 0},
                     "marks": {"mode": False}}) == []


@test("arrivals_leash_on: its own line still turns it on, and the list wins over it")
def _():
    from features import f_arrivals as A
    with config(arrivals_leash_on=True, switches_off=[]):
        assert A._own_word({"arrivals_leash_on": False})["arrivals_leash_on"] is True
    with config(arrivals_leash_on=True, switches_off=["arrivals_leash_on"]):
        assert PLANNER_CONFIG["arrivals_leash_on"] is False


@test("(0.110) switches_on: a package on trial goes on in this fort alone; off wins; no other switch can be put on by it")
def _():
    names = [n for n in so.TRIAL]
    assert all(PLANNER_CONFIG.get(n) is False for n in names), "off as shipped"
    with config(switches_on=[names[0], "ruler_mode", "missions_peace_envoy", names[1]], switches_off=[names[1]]) as said:
        assert PLANNER_CONFIG[names[0]] is True and PLANNER_CONFIG[names[1]] is False
        assert PLANNER_CONFIG.get("missions_peace_envoy") is False and so.TRIED == [names[0]]
        assert sum("no package on trial" in x for x in said) == 2 and any("On trial" in x and names[0] in x for x in said), said
    with config(switches_on="water_reserve_on") as said:
        assert "no list" in said[0] and PLANNER_CONFIG["water_reserve_on"] is False
    with config() as said:
        assert said == [] and so.TRIED == []


if __name__ == "__main__":
    finish()
