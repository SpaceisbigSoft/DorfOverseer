"""(0.112 old) What only grows or goes wrong with a fort's age: the newest artifacts cut from the report (a fort's copy, year 258:
75 on the map, 60 listed), the first gate's record dropped as "the oldest", deaths of old age counted as a crisis, and
twelve made-up years on a real late report (tools/play_forward.py) that must stay within bounds.

    python tests/test_112_old_years.py
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))
from harness import finish, need_lua, test  # noqa: E402
sys.path.insert(0, str(ROOT / "brain"))

import atlas  # noqa: E402
import crisis  # noqa: E402
import death_ledger  # noqa: E402
import ledger  # noqa: E402
from planner import Memory  # noqa: E402


def _fakes(name: str, cut: str) -> dict:
    src = (ROOT / "tests" / name).read_text(encoding="utf-8")
    ns = {"__name__": name[:-3] + "_fake", "__file__": str(ROOT / "tests" / name)}
    exec(compile(src[:src.index(cut)], name, "exec"), ns)
    return ns


@test("artifacts: 75 on the map are 75 in the report, the newest too; reasons in words only for the first 60")
def _():
    need_lua()
    ns = _fakes("test_artifacts.py", '@test("report: the first id')
    lua, env, w = ns["world"]()
    ns["first"](env, w, lua)
    for i in range(75):
        w.art(ns["T"](lua, {"id": 10 + i, "item_id": 5000 + i, "pos": {"x": 5, "y": 5, "z": 100}}))
    rep = ns["py"](env.report())
    ids = {r["id"] for r in rep["artifacts"]}
    assert len(ids) == 75 and 84 in ids, (len(ids), max(ids))
    assert all("why" not in r for r in rep["artifacts"][60:])


@test("artifacts: past 300 the oldest shown or built in go, never a new, loose or claimed one")
def _():
    need_lua()
    ns = _fakes("test_artifacts.py", '@test("report: the first id')
    lua, env, _ = ns["world"]()
    rows = [{"id": 1, "mine": True, "state": "loose"}, {"id": 2, "claimed_by": ["the elves"], "state": "displayed"}]
    rows += [{"id": 10 + i, "mine": True, "state": "displayed", "why": "x"} for i in range(310)]
    t = ns["T"](lua, rows)
    env.cut_list(t)
    ids = [r["id"] for r in t.values()]
    assert len(ids) == 300 and ids[:2] == [1, 2] and ids[-1] == 319 and 10 not in ids, ids[:4]


@test("atlas: at its limit the oldest level goes, never the first gate, its traps or its lever")
def _():
    reg = {"gate:1,2,3": {"kind": "gate", "status": "built", "tick": 1}, "traps:1,2,3": {"kind": "traps", "status": "built", "tick": 2},
           "lever:9": {"kind": "lever_link", "status": "linking", "tick": 3}, "gate:7,7,7": {"kind": "gate", "status": "taken down", "tick": 4}}
    reg.update({f"project:{i}": {"kind": "bedrooms", "status": "built", "tick": 10 + i} for i in range(420)})
    reg["project:999"] = {"kind": "farms", "status": "digging", "tick": 5}
    a = {"registry": reg}
    atlas._trim_registry(a)
    assert len(reg) == atlas.MAX_REGISTRY
    assert {"gate:1,2,3", "traps:1,2,3", "lever:9", "project:999", "project:419"} <= set(reg) and "gate:7,7,7" not in reg


@test("ledger: the save's gate records drop a gate taken down before one that stands")
def _():
    m = Memory()
    m.atlas = {"registry": {f"gate:{i},0,0": {"kind": "gate", "status": "taken down" if i else "built", "tick": i} for i in range(60)}}
    got = ledger._extra_snapshot(m)["gate_records"]
    assert "gate:0,0,0" in got and len(got) == ledger.GATE_RECORDS_MAX


def _death(cause, i=1):
    return {"kind": "death", "own_civ": True, "unit_id": i, "name": f"Urist {i}, Mason", "cause": cause, "year": 265, "tick": 1200 * i}


@test("old age: no crisis from it, a class of its own in the ledger; a death by thirst still counts")
def _():
    s = {"date": {"year": 265, "tick": 12000}}
    m = Memory()
    assert crisis.note_deaths(s, m, [_death("OLD_AGE", i) for i in range(6)]) == 0 and not m.deaths_seen
    assert crisis.note_deaths(s, m, [_death("THIRST")]) == 1
    assert death_ledger.classify(_death("OLD_AGE"))["class"] == "old_age" and "old_age" in death_ledger.CLASSES


@test("twelve years more on fort F's report of winter 254, all ids and names changing: each kind of memory in bounds, no step fails")
def _():
    import json
    sys.path.insert(0, str(ROOT / "tools"))
    import play_forward
    rows = play_forward.play(play_forward.read(ROOT / "tests/fixtures/f106/states/f-y254-winter.json.gz"),
                             events=[_death("OLD_AGE"), dict(_death("BLEED", 2), killer="Goblin", killer_id=900)], years=12, every=48)
    assert len(rows) == 12
    first, last = rows[5], rows[-1]
    assert not last["fails"], json.dumps(last["fails"])[:600]
    assert last["kinds"]["working"] <= 1.25 * first["kinds"]["working"] + 4000, (first["kinds"], last["kinds"])
    assert last["kinds"]["atlas"] <= 96_000 and last["kinds"]["chronicle"] <= 64_000, last["kinds"]
    grew = {k: v for k, v in play_forward.grown(rows).items() if k.split(".")[0] in ("working", "knowledge")}
    # (0.118) the last 30 judged entries: full from the first years on, and their words (hall and squad names, drawn by the
    # folder's name) are longer or shorter; in a folder named v118-long that read as growth
    recent = grew.pop("knowledge.outcomes.recent", (0, 0))[1]
    if recent:
        grew.pop("knowledge.outcomes", None)
    assert recent <= 30 * 600, recent
    assert not grew, grew


if __name__ == "__main__":
    finish()
