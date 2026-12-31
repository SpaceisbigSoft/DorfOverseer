"""Selection and reload of several library plans for one landmark kind."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "brain"))

import planner_design as PD
from harness import test, finish


KIND = "chronicle_hall"
SMALL = {"ground": "rock", "levels": [{"grid": ["#@#", "#.#"]}]}
WIDE = {"ground": "rock", "levels": [{"grid": ["##@##", "#...#"]}]}
DRAWINGS = {KIND: SMALL, KIND + "_2": dict(WIDE, likes={"wonder": 60}, requires={"verticality": 20}),
            KIND + "_3": dict(WIDE, likes={"wonder": 60}, requires={"verticality": 20})}
SURFACE_DRAWINGS = {KIND: SMALL, KIND + "_2": dict(WIDE, ground="surface", likes={"wonder": 60})}
ENTRY = {"id": 1, "kind": KIND, "by": "library", "status": "sites", "env": [5, 2, 1, "rock"]}
SITES = [{"id": "S1", "ground": "rock", "w": 3, "h": 2, "levels": 1},
         {"id": "S2", "ground": "rock", "w": 5, "h": 2, "levels": 1}]
TRAITS = {"wonder": 60, "verticality": 20}


@test("ground fit precedes trait preference and minimum sliders apply")
def _():
    with patch.object(PD, "_LIBRARY", {KIND: DRAWINGS}):
        assert PD._library_choice(ENTRY, TRAITS, 42, SITES[:1]) == KIND
        assert PD._library_choice(ENTRY, dict(TRAITS, verticality=19), 42, SITES) == KIND
        assert PD._library_choice(ENTRY, TRAITS, 42, SITES) in (KIND + "_2", KIND + "_3")
        assert PD._library_choice(ENTRY, TRAITS, 42, [dict(SITES[0], ground="surface")]) is None


@test("a seed settles ties reproducibly and some forts pick each drawing")
def _():
    with patch.object(PD, "_LIBRARY", {KIND: DRAWINGS}):
        choices = [PD._library_choice(ENTRY, TRAITS, seed, SITES) for seed in range(30)]
    with patch.object(PD, "_LIBRARY", {KIND: dict(reversed(list(DRAWINGS.items())))}):
        assert choices == [PD._library_choice(ENTRY, TRAITS, seed, SITES) for seed in range(30)]
    assert set(choices) == {KIND + "_2", KIND + "_3"}


@test("an unstarted rock kind surveys only rock at Surface -80")
def _():
    e = dict(ENTRY, status="due", name="The Hall")
    m = SimpleNamespace(atlas={"landmarks": {"list": [e]}}, culture={"seed": 42})
    with patch.object(PD, "_LIBRARY", {KIND: SURFACE_DRAWINGS}):
        proposals = []
        PD.run_landmarks({}, dict(TRAITS, surface=-79), {}, proposals, [], m, "guided", 20)
        assert proposals.pop().action["env"]["ground"] == "surface"
        PD.run_landmarks({}, dict(TRAITS, surface=-80), {}, proposals, [], m, "guided", 21)
        assert proposals.pop().action["env"]["ground"] == "rock"


@test("surface sites are passed over at Surface -80 unless the drawing already started")
def _():
    sites = [SITES[0], dict(SITES[1], ground="surface")]
    e = dict(ENTRY)
    traits = dict(TRAITS, surface=-80)
    with patch.object(PD, "_LIBRARY", {KIND: SURFACE_DRAWINGS}):
        assert PD._library_choice(e, traits, 42, sites) == KIND
        saved = json.loads(json.dumps(dict(e, status="building", drawing=KIND + "_2")))
        assert PD._library_choice(saved, traits, 42, sites) == KIND + "_2"


@test("the started drawing survives reloading and changed preferences")
def _():
    e = dict(ENTRY)
    m = SimpleNamespace(atlas={"landmarks": {"list": [e]}}, culture={"seed": 42})
    action = {"type": "build_blueprint", "purpose": KIND, "by": "library", "site": "S2",
              "bp": DRAWINGS[KIND + "_2"], "drawing": KIND + "_2"}
    PD.note_design(SimpleNamespace(action=action), {"ok": True, "landmark_id": 7}, {}, m, 10)
    lm = json.loads(json.dumps(m.atlas))["landmarks"]
    saved = lm["list"][0]
    assert saved["status"] == "building" and saved["drawing"] == KIND + "_2"
    with patch.object(PD, "_LIBRARY", {KIND: DRAWINGS}):
        assert PD._library_choice(saved, {}, 10, SITES) == KIND + "_2"


@test("switching to scripts holds sites and building actions")
def _():
    m = SimpleNamespace(atlas={"landmarks": {"list": [dict(ENTRY, status="due")]}}, culture={"seed": 42})
    proposals = []
    PD.run_landmarks({}, TRAITS, {}, proposals, [], m, "scripts", 20)
    assert proposals == []


@test("a failed search for the wider drawing falls back to an envelope with ground")
def _():
    e = dict(ENTRY, status="due", name="The Hall")
    m = SimpleNamespace(atlas={"landmarks": {"list": [e]}}, culture={"seed": 42})
    with patch.object(PD, "_LIBRARY", {KIND: DRAWINGS}), patch.object(PD, "_landmark_waits", return_value=False):
        proposals = []
        PD.run_landmarks({}, TRAITS, {}, proposals, [], m, "guided", 20)
        assert proposals[0].action["env"]["w"] == 5
        with patch("planner_core._traits", return_value=TRAITS):
            PD.note_design(proposals[0], {"ok": True, "sites": []}, {}, m, 21)
        proposals.clear()
        PD.run_landmarks({}, TRAITS, {}, proposals, [], m, "guided", 22)
        assert proposals[0].action["env"]["w"] == 3
        PD.note_design(proposals[0], {"ok": True, "sites": SITES[:1]}, {}, m, 23)
        proposals.clear()
        PD.run_landmarks({}, TRAITS, {}, proposals, [], m, "guided", 24)
        assert proposals[0].action["drawing"] == KIND
        assert proposals[0].action["bp"] == SMALL


@test("a sliced survey keeps its envelope through slider changes and reload until its sites are gone")
def _():
    from memstore import join, split
    from planner_core import Memory
    from tokens import TokenBank

    e = dict(ENTRY, status="due", name="The Hall",
             nature={"kind": "river", "name": "The Brook", "toward": {"x": 50, "y": 60}})
    m = Memory(atlas={"landmarks": {"list": [e]}}, culture={"seed": 42})
    narrow = dict(TRAITS, verticality=19)
    with patch.object(PD, "_LIBRARY", {KIND: DRAWINGS}), patch.object(PD, "_landmark_waits", return_value=False):
        proposals = []
        PD.run_landmarks({}, TRAITS, {}, proposals, [], m, "guided", 20)
        first = proposals.pop()
        assert first.action["env"]["w"] == 5
        searching = {"ok": False, "searching": True}
        PD.note_design(first, searching, {}, m, 21)
        for now, traits in enumerate((narrow, TRAITS, narrow), 22):
            m, _bank = join(json.loads(json.dumps(split(m, TokenBank()))))
            PD.run_landmarks({}, traits, {}, proposals, [], m, "guided", now)
            survey = proposals.pop()
            assert survey.action == first.action, survey.action
            PD.note_design(survey, searching, {}, m, now)
        assert PD.active_landmark(m).get("tries", 0) == 0
        PD.note_design(survey, {"ok": True, "sites": SITES[1:]}, {}, m, 25)
        assert PD.landmarks_of(m)["sites"]["env"] == [5, 2, 1, "rock"]
        PD.run_landmarks({}, narrow, {}, proposals, [], m, "guided", 26)
        build = proposals.pop()
        assert build.action["drawing"] == KIND
        PD.note_design(build, {"ok": False, "reasons": [{"code": "SITE_GONE"}]}, {}, m, 27)
        PD.run_landmarks({}, narrow, {}, proposals, [], m, "guided", 28)
        assert proposals.pop().action["env"]["w"] == 3


@test("a terminal survey refusal releases the envelope")
def _():
    e = dict(ENTRY, status="due", name="The Hall")
    m = SimpleNamespace(atlas={"landmarks": {"list": [e]}}, culture={"seed": 42})
    with patch.object(PD, "_LIBRARY", {KIND: DRAWINGS}):
        proposals = []
        PD.run_landmarks({}, TRAITS, {}, proposals, [], m, "guided", 20)
        survey = proposals.pop()
        assert survey.action["env"]["w"] == 5
        PD.note_design(survey, {"ok": False, "searching": True}, {}, m, 21)
        PD.note_design(survey, {"ok": False, "error": "the ground changed meanwhile"}, {}, m, 22)
        assert e["tries"] == 1
        PD.run_landmarks({}, dict(TRAITS, verticality=19), {}, proposals, [], m, "guided", 23)
        assert proposals.pop().action["env"]["w"] == 3


@test("a drawing refused on exact terrain leaves the same site open to another drawing")
def _():
    e = dict(ENTRY, name="The Hall")
    m = SimpleNamespace(atlas={"landmarks": {"list": [e],
                                            "sites": {"for": 1, "asked": 20, "list": SITES[1:]}}},
                        culture={"seed": 42})
    variants = {KIND: SMALL, KIND + "_2": DRAWINGS[KIND + "_2"]}
    with patch.object(PD, "_LIBRARY", {KIND: variants}), patch.object(PD, "_landmark_waits", return_value=False):
        proposals = []
        PD.run_landmarks({}, TRAITS, {}, proposals, [], m, "guided", 21)
        assert proposals[0].action["drawing"] == KIND + "_2"
        refusal = {"ok": False, "reasons": [{"code": "DAMP", "words": "damp rock just outside its edge"}]}
        PD.note_design(proposals[0], refusal, {}, m, 22)
        proposals.clear()
        PD.run_landmarks({}, TRAITS, {}, proposals, [], m, "guided", 23)
        assert proposals and proposals[0].action["site"] == "S2"
        assert proposals[0].action["drawing"] == KIND


if __name__ == "__main__":
    finish()
