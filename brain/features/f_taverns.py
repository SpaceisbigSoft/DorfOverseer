"""(0.110) Who may come into the taverns, and one more dug for visitors: brain/planner_taverns.py, lua/ai-feat-taverns.lua."""

from __future__ import annotations

import planner_openfort as _o
import planner_petition_code as _pc
import planner_study as _s
import planner_taverns as _t
from planner_working_halls import dance_layout
from planner_core import MULTI_PER_CYCLE

MULTI_PER_CYCLE.add("taverns_doors")        # shut one kind and open another in the same cycle


def _note(s, memory, cfg):
    _t.note(s, memory, cfg)
    _s.note(s, memory.ext["taverns"])
    _o.note(s, memory.ext["taverns"], memory, cfg)
    said = _pc.note(s, memory, cfg)                     # (0.118) which number DF's petition orders accept by
    if said:
        memory.ext["taverns"]["code_said"] = said


def _journal(s, memory):
    said = memory.ext["taverns"].pop("code_said", None)
    return [{"kind": "petition_code", "text": said}] if said else []


def _record(action, reply, memory, now):
    _t.record(action, reply, memory, now)
    if not action.get("dry_run") and isinstance(reply, dict):
        _s.record(action, reply, memory.ext["taverns"], now)
        _o.record(action, reply, memory, memory.ext["taverns"], now)


FEATURE = {
    "name": "taverns",
    "config": {**_t.CONFIG, **_s.CONFIG, **_o.CONFIG, **_pc.CONFIG},
    "rules": [("needs", _t.door_rule), ("needs", _o.hospital_rule), ("needs", _o.asks_rule), ("needs", _o.rooms_rule),
              ("needs", _o.marked_note), ("works", _s.study_rule), ("works", _t.public_rule),
              ("filter", _t.private_deep), ("filter", dance_layout)],
    "classes": {"taverns_doors": "survival", "taverns_public": "expansion", "taverns_drink": "expansion",
                "taverns_goblets": "expansion", "public_tavern": "expansion", "tavern_drink": "expansion",
                "taverns_study": "expansion", "study_term": "expansion", "taverns_hospital": "survival", "taverns_asks": "expansion",
                "taverns_rooms": "expansion", "rent_rooms": "expansion"},
    "sections": {"taverns": {}, "guests": {}},
    "words": {"public_tavern": "dig a tavern for visitors by the way in", "tavern_drink": "a drink pile in the visitors' tavern",
              "study_term": "time for the scholars to write", "rent_rooms": "guest rooms for those who live here"},
    "themes": {"taverns_doors": "guests and doors", "taverns_public": "a tavern for visitors", "taverns_drink": "a tavern for visitors",
               "taverns_goblets": "a tavern for visitors", "taverns_study": "books and paper",
               "taverns_hospital": "guests and doors", "taverns_asks": "guests and doors", "taverns_rooms": "guests and doors"},
    "limit_exempt": ["taverns_doors"],
    "note_cycle": _note,
    "record": _record,
    "journal": _journal,
}
