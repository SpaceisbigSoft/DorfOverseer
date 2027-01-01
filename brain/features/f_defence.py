"""(0.110) The defence's own works and its audit (brain/planner_defence.py, brain/planner_defence_audit.py;
lua/ai-feat-defence.lua)."""
from __future__ import annotations

import planner_defence as _p
import planner_defence_audit as _a
import planner_siegecraft as _c
import planner_store_watch as _w
import planner_trap_moves as _t
from planner_ready_bolts import offer as ready_bolts, record as _record_bolts


def _note(s: dict, memory, cfg: dict) -> list:
    _a.note_audit(s, memory, cfg)
    _c.note(s, memory, cfg)
    m = memory.ext.setdefault("defence", {})
    m["say"] = ((m.get("say") or []) + _a.thrower_journal(s, memory, cfg) + _a.audit_journal(s, memory, cfg))[-12:]     # (the audit last: a season's only one)
    return []


def _journal(s: dict, memory) -> list:
    return memory.ext.setdefault("defence", {}).pop("say", None) or []


def _record(action, reply, memory, now):
    _p.posted(action, reply, memory, now)
    _record_bolts(action, reply, memory, now)


FEATURE = {
    "name": "defence",
    "config": {**_p.CONFIG, **_c.CONFIG, **_t.CONFIG},
    "rules": [("needs", _p.breach_rule), ("needs", _c.dig_rule), ("works", _p.switch_rule), ("works", _p.works_rule), ("works", _p.traps_rule), ("works", _t.rule), ("late", _a.audit_rule), ("late", _w.stores_rule),
              ("works", ready_bolts), ("filter", _p.breach_filter)],
    "classes": {"defence_line": "defence", "defence_refuge": "defence", "defence_refill": "defence", "defence_room": "defence",
                "defence_bolts": "defence", "defence_parts": "defence", "defence_breach": "defence", "defence_mend": "defence", "defence_cages": "defence",
                "defence_switch": "defence", "defence_work": "defence", "defence_traps": "defence", "defence_trapmove": "defence"},
    "sections": {"defence": {}},
    "words": {"defence_work": "the next step of a refuge, a second line or an archers' room",
              "defence_mend": "wall up the hole the enemy dug", "bolt_store": "keep bolts back for a siege", "defence_switch": "set the defence's switches",
              "defence_traps": "sprung traps loaded and cleaned first"},
    "themes": {"defence_line": "a second line behind the gates", "defence_refuge": "a refuge that holds",
               "defence_refill": "a refuge that holds", "defence_room": "an archers' room", "defence_bolts": "an archers' room",
               "defence_parts": "the defence's works", "defence_cages": "cage traps inside the gates", "defence_breach": "a wall opened from outside",
               "defence_mend": "a wall opened from outside", "defence_traps": "traps that strike again", "defence_trapmove": "traps they do not know"},
    "emergency": ["defence_breach"],
    "off": _p.off,
    "note_cycle": _note,
    "record": _record,
    "journal": _journal,
}
