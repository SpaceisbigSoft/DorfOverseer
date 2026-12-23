"""(0.106 fps) The game's speed: each cycle's report noted for brain/game_speed.py
(calm or not, the cap in force) and the holds' clock kept (util.pace_note), so a
hold that stands for game time lasts as many game days at 300 ticks a second as at
100. The cap itself is moved by the overseer's loop, not by a planner rule: it must
not wait for the action limit. `fps_on` False: DF's own cap back, real-time holds,
2-second polls and the slow game judged by the session's best, as before."""

from __future__ import annotations

import game_speed
import util


def _note_cycle(s, memory, cfg):
    from planner_switch import wall_now
    game_speed.note_report(s, memory, cfg)
    own = memory.ext["fps"]
    util.pace_loaded(own.get("pace"))
    util.pace_note(wall_now(s), util.date_tick(s.get("date")), game_speed.LAST["cap"])
    pace = util.pace_saved()
    if pace:
        own["pace"] = pace
    return []


def _journal(s, memory):
    """One line when the cap in force changes (and why), for the run's record."""
    own = memory.ext["fps"]
    cap = game_speed.LAST["cap"]
    if cap is None or cap == own.get("cap"):
        return []
    before, own["cap"] = own.get("cap"), cap
    return [{"kind": "game_speed", "cap": cap, "before": before, "why": game_speed.LAST["why"] or "calm",
             "owner": game_speed.LAST["owner"]}]


FEATURE = {
    "name": "fps",
    "config": dict(game_speed.FPS_CONFIG),
    "sections": {"game_speed": {}},
    "words": {"game_speed": "game speed"},
    "note_cycle": _note_cycle,
    "journal": _journal,
}
