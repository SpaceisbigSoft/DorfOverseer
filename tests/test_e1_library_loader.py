"""Read every valid drawing and name the files that fail checks."""

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from harness import finish, need_lua, test

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))
import blueprint  # noqa: E402


@test("the library keeps three valid variants and names each rejected file")
def _():
    drawing = json.loads((ROOT / "brain/landmarks/chronicle_hall.json").read_text(encoding="utf-8"))
    messages = []

    class Capture(logging.Handler):
        def emit(self, record):
            messages.append(record.getMessage())

    log = logging.getLogger("blueprint")
    capture = Capture()
    log.addHandler(capture)
    try:
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            first = dict(drawing, name="The Quiet Hall")
            second = dict(drawing, name="The Stone Hall", likes={"wonder": 40})
            third = dict(drawing, name="The Long Hall")
            third.pop("kind")
            third.pop("purpose")
            for stem, bp in (("chronicle_hall", first), ("chronicle_hall_2", second), ("chronicle_hall_3", third),
                             ("chronicle_hall_4", dict(drawing, levels=[]))):
                (folder / f"{stem}.json").write_text(json.dumps(bp), encoding="utf-8")
            (folder / "chronicle_hall_5.json").write_text("{bad json", encoding="utf-8")

            assert blueprint.load_library_variants(folder) == {
                "chronicle_hall": {"chronicle_hall": first, "chronicle_hall_2": second, "chronicle_hall_3": third}
            }
            assert any("chronicle_hall_4.json" in line and "FORMAT" in line for line in messages), messages
            assert any("chronicle_hall_5.json" in line for line in messages), messages
            assert blueprint.load_library(folder) == {"chronicle_hall": first}
            assert blueprint.load_library_variants(folder / "missing") == {}
    finally:
        log.removeHandler(capture)


@test("bad JSON values and an unreadably deep file leave other drawings available")
def _():
    bp = json.loads((ROOT / "brain/landmarks/chronicle_hall.json").read_text(encoding="utf-8"))
    depth = 10 * sys.getrecursionlimit()
    bad_files = {
        "chronicle_hall_1.json": b"false",
        "chronicle_hall_2.json": json.dumps(dict(bp, legend={"s": {"item": "Statue"}})).encode("utf-8"),
        "chronicle_hall_3.json": json.dumps(dict(bp, levels=[{"grid": [["@"]]}])).encode("utf-8"),
        "chronicle_hall_4.json": b"\xff",
        "chronicle_hall_5.json": json.dumps(dict(bp, name="\ud800")).encode("utf-8"),
        "chronicle_hall_6.json": b"[" * depth + b"0" + b"]" * depth,
    }
    with TemporaryDirectory() as tmp:
        folder = Path(tmp)
        for filename, contents in bad_files.items():
            (folder / filename).write_bytes(contents)
        for stem in ("chronicle_hall", "chronicle_hall_9"):
            (folder / f"{stem}.json").write_text(json.dumps(bp), encoding="utf-8")
        with TestCase().assertLogs("blueprint", level="WARNING") as captured:
            variants = blueprint.load_library_variants(folder)
        assert variants == {"chronicle_hall": {"chronicle_hall": bp, "chronicle_hall_9": bp}}, variants
        for filename in bad_files:
            assert any(filename in warning for warning in captured.output), (filename, captured.output)


@test("the bridge reports the drawing after the landmark record is saved and loaded")
def _():
    need_lua()
    import test_d0_merge as fort

    for drawing in ("descent_2", None):
        fort.S6._reset()
        bp = fort.S6.descent()
        site = fort.BRIDGE_PART.act_blueprint_sites(fort.lt({
            "purpose": "descent", "env": {"w": 7, "h": 7, "levels": 2, "ground": "rock"}, "n": 4
        }))
        assert site.ok and len(site.sites), fort.py(site)
        action = {"bp": bp, "site": site.sites[1].id, "name": bp["name"], "purpose": "descent",
                  "cap": 2500, "by": "library"}
        if drawing is not None:
            action["drawing"] = drawing
        result = fort.BRIDGE_PART.act_build_blueprint(fort.lt(action))
        assert result.ok, fort.py(result)
        assert result.drawing == drawing, fort.py(result)

        key = "ai-overseer/landmarks"
        saved = json.loads(json.dumps(fort.py(fort.W.persist[key])))
        fort.W.persist[key] = fort.lt(saved)
        report = fort.B.landmarks_report().list[1]
        assert report.id == result.landmark_id and report.drawing == drawing, fort.py(report)


if __name__ == "__main__":
    finish()
