"""(0.119 n5) A sane dwarf up and about who dies of thirst or hunger with drink and food in reach.

Fort A, 29 Dec: four healthy dwarves stood on one tile till thirst killed them, over 1,100 drinks in reach. Three were
in a meeting with the mayor that never ended (the alarm up for months; it went the day each died), one on MakeCrafts at
every look. The thirst rule looked three times, found nothing and stopped.

`held_thirst` (lua/ai-held-thirst.lua: who may be touched is judged there, on the live unit) lists such dwarves:
  from safety_held_thirst_free (35000)   the meeting they are in is told that it is over, a job they have stood at for a day is dropped;
                                  asked only while there is something to end, again after safety_held_thirst_free_ticks
  from safety_held_thirst_bar (50000)    their thirst (hunger from safety_held_thirst_hunger) set back to 0 through DFHack, a cheat, said each
                                  time and as often as needed, while drink (food) is in their walk group
Each with the reading that tells what held them (`why`). The alarm changes nothing. The switch: safety_held_thirst_on.
Called by features/f_safety; the thirst rule asks `words` in place of its call to the player."""

from __future__ import annotations

from digest import _d, _l
from util import int_or_none as _num

RULE = "held_thirst"


def _on(cfg: dict) -> bool:
    return bool(cfg.get("safety_on", True) and cfg.get("safety_held_thirst_on", True))


def rows(s: dict) -> list:
    if RULE in _d(s.get("_errors")):
        return []
    return [r for r in _l(_d(s.get(RULE)).get("list")) if isinstance(r, dict) and _num(r.get("id")) is not None]


def _lines(s: dict, cfg: dict, r: dict | None = None) -> dict:
    """The settings', never below the bridge's own (it refuses anyone short of it)."""
    sec, r = _d(s.get(RULE)), _d(r)
    return {"free": max(int(cfg.get("safety_held_thirst_free", 35000)), _num(sec.get("free_thirst")) or 0),
            "free_hunger": _num(sec.get("free_hunger")) or 55000,
            "thirst": max(int(cfg.get("safety_held_thirst_bar", 50000)), _num(r.get("bar_thirst")) or _num(sec.get("bar_thirst")) or 0),
            "hunger": max(int(cfg.get("safety_held_thirst_hunger", 65000)), _num(r.get("bar_hunger")) or _num(sec.get("bar_hunger")) or 0)}


def _step(r: dict, s: dict, cfg: dict) -> str:
    """'set', 'free' or '' (nothing to do now)."""
    from planner_core import abs_tick
    ln, now = _lines(s, cfg, r), _num(abs_tick(s)) or 0
    th, hu = _num(r.get("thirst")) or 0, _num(r.get("hunger")) or 0

    def rests(key: str, ticks: int) -> bool:
        at = _num(r.get(key))
        return at is not None and 0 <= now - at < ticks
    if (th >= ln["thirst"] and r.get("drink") is True or hu >= ln["hunger"] and r.get("food") is True) \
            and not rests("set_at", int(cfg.get("safety_held_thirst_retry_ticks", 600))):
        return "set"
    if (th >= ln["free"] or hu >= ln["free_hunger"]) and _l(r.get("can_end")) \
            and not rests("tried", int(cfg.get("safety_held_thirst_free_ticks", 2400))):
        return "free"
    return ""


def _days(ticks) -> str:
    n = _num(ticks)
    return "" if n is None else f" for {n // 1200} day(s)" if n >= 1200 else " just now"


def why(r: dict) -> str:
    """The reading: what they are held by, as far as it can be seen."""
    h, out = _d(r.get("held")), []
    m = _d(h.get("meeting"))
    if m:
        def side(v):
            return "" if v is None else " (inside the alarm's burrow)" if v else " (outside the alarm's burrow)"
        out.append(f"in a meeting with {m.get('with') or 'somebody'}{_days(m.get('age'))} [{', '.join(str(f) for f in _l(m.get('flags')))}], "
                   f"the other at {m.get('with_at') or '?'}{side(m.get('with_in_alarm'))}, its place "
                   + (f"{m['place_at']}{side(m.get('place_in_alarm'))}" if m.get("place_at") else "not chosen"))
    out.append(f"job {h['job']}{_days(h.get('job_age'))}" if h.get("job") else "no job")
    out.append(f"on this tile{_days(h.get('tile_age'))}")
    if h.get("alarm"):
        out.append("the alarm up" + {True: ", inside its burrow", False: ", outside its burrow"}.get(h.get("in_alarm"), ""))
    for key, word in (("goal", "path goal"), ("mood", "mood"), ("social", "activities"), ("talks", "talks"), ("drills", "drills"), ("burrows", "burrows")):
        v = h.get(key)
        if v and v != "None":
            out.append(f"{word} {', '.join(str(x) for x in v) if isinstance(v, list) else v}")
    return "; ".join(out)


def words(s: dict, cfg: dict, uid) -> str:
    """For the thirst rule's note on this dwarf ("" if not one of these or switched off)."""
    r = next((x for x in rows(s) if x["id"] == uid), None)
    if r is None or not _on(cfg):
        return ""
    ln = _lines(s, cfg, r)
    if (_num(r.get("thirst")) or 0) >= ln["thirst"] and r.get("drink") is not True:
        return ""                       # no drink they can walk to, as this look has it: the timer is left alone
    return (f"what holds them is ended from {ln['free']}, at {ln['thirst']} the AI sets their thirst back to 0 directly through "
            f"DFHack (a cheat; safety_held_thirst_on)")


def rule(s: dict, cfg: dict, proposals: list, notes: list) -> None:
    from planner_core import abs_tick
    now = _num(abs_tick(s)) or 0
    for e in _l(_d(s.get(RULE)).get("ended")):
        at, gone = (_num(_d(e).get(k)) for k in ("tick", "gone"))
        if at is None:
            continue
        head = f"the meeting of {e.get('name') or 'a dwarf'} with {e.get('with') or 'a noble'}, ended by the AI for their thirst, "
        if gone is not None and 0 <= now - at - gone < 2400:
            notes.append(head + f"was gone from the game's list {gone // 50} hour(s) after")
        elif gone is None and 1200 <= now - at < 12000:
            notes.append(head + "still stands a day later: the game does not heed it")
    if not _on(cfg):
        return
    from planner_core import Proposal
    ask = {"set": [], "free": []}
    for r in rows(s):
        step = _step(r, s, cfg)
        if step:
            ask[step].append(r)
        elif r.get("held"):
            th = _num(r.get("thirst")) or 0
            notes.append(f"{r.get('name') or 'a dwarf'} goes without drink or food (thirst over {th // 5000 * 5000}): "
                         + ("the AI ends it" if _l(r.get("can_end")) else "nothing there the AI can end") + "; " + why(r))
    for step, need in ask.items():
        if not need:
            continue
        who = "; ".join(f"{r.get('name') or 'a dwarf'} (thirst {r.get('thirst')}, hunger {r.get('hunger')}: {why(r)})" for r in need[:3]) \
            + (f" and {len(need) - 3} more" if len(need) > 3 else "")
        if step == "set":
            text = (f"{len(need)} dwarf(s) near death of thirst or hunger with drink and food in reach: {who}: what holds them is ended "
                    "and the timer set back to 0 directly through DFHack, not by a job of the game: a cheat that can be turned off "
                    "(safety_held_thirst_on)")
        else:
            text = f"{len(need)} dwarf(s) held fast and not going to drink or eat: {who}: the meeting is ended, the job dropped"
        proposals.append(Proposal(RULE, {"type": RULE, "units": [r["id"] for r in need]}, text, 0))
