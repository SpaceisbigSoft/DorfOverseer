"""(0.106 fps) The game's speed: each cycle's report noted for brain/game_speed.py
(calm or not, the cap in force) and the holds' clock kept (util.pace_note), so a
hold that stands for game time lasts as many game days at 300 ticks a second as at
100. The cap itself is moved by the overseer's loop, not by a planner rule: it must
not wait for the action limit. `fps_on` False: DF's own cap back, real-time holds,
2-second polls and the slow game judged by the session's best, as before."""

from __future__ import annotations

import game_speed
import util


def running_sample(s):
    """The simulation FPS in a fresh running report, with the cap in force."""
    from math import isfinite

    errors = util.as_dict(s.get("_errors"))
    if s.get("paused") is not False or {"paused", "perf"} & errors.keys():
        return None
    fps = util.as_dict(s.get("perf")).get("fps")
    if not util.is_num(fps) or not isfinite(fps) or fps <= 0:
        return None
    cap = util.as_dict(s.get("game_speed")).get("cap")
    if not util.is_num(cap) or not isfinite(cap) or cap <= 0:
        cap = None
    return fps, cap


def _note_cycle(s, memory, cfg):
    from planner_switch import wall_now
    game_speed.note_report(s, memory, cfg)
    own, d = memory.ext["fps"], util.as_dict(s.get("date"))
    if not (util.is_int(d.get("year")) and util.is_int(d.get("tick"))):
        return []
    tick = util.date_tick(d)
    if util.pace_behind(tick):       # an older save: what was played since is undone, its own clock holds
        util.pace_reset()
    util.pace_loaded(own.get("pace"))
    util.pace_note(wall_now(s), tick, game_speed.LAST["cap"])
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
    "note_cycle": _note_cycle,
    "journal": _journal,
}
