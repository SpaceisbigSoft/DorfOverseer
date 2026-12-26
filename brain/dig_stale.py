"""(0.114) Marked digging that nobody touches (lua/ai-dig-stale.lua finds it; asked by features/f_works_finish.py).

The fourth game (25 Dec, fort B): the refuge's 147 tiles lay untouched for 28 days. They were marked at DF's own level 4,
one tile wide where they begin; two quarries and a storage level at the same level lay nearer the miners. Nothing watched
a dig that is neither a level (dig_owner) nor a water work.

  waits, no_job, taken   (0.116e: no_job at level 2: that level again, for DF to make its jobs)
                         after works_finish_touch_days one level sooner (4, 3, 2) and its jobs made anew, or let go by the
                         dwarf who holds them; after that two of its tiles "do now"
                         (0.116) no place free for it: a day later one tile with a place before the orders' and the
                         furniture's (`turn`), one patch in TURN_DAYS
  unreached, stone       a defence work of which nothing is dug: another place after works_finish_move_days; others: said
  marker, burrow         said: a plan somebody drew, and the burrow that keeps the miners safe, are not undone
While hands, food or picks are short, or the alarm sounds, that is the cause, and nothing is asked.
"""
from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, Proposal
from util import int_or_none as _int

SAID_DAYS = 7
MAKE_WORK = 5                       # from this level on it is make-work (lua LOW), or somebody meant it to wait
HOLD_DAYS = (3, 28)                 # make-work waits for wanted digging untouched so long, and no longer
SOONEST = 2
NEVER_DAYS = 28                     # what the bridge leaves to its own rules (water, magma, a channel) is not asked for again so long
# (0.116) The five forts of 26 Dec: 171 of 288 "two of its tiles before all other work" marked none. The class has only the
# places nobody else wants, of 2 to 4, and orders and ponds stood in them. Of those asked again 91 of 104 were untouched still,
# 6 days on (one tile lay 72 days, asked for 12 times); of those that got a place 3 of 25.
TURN_DAYS = 3                       # one patch in so many days takes a place before the orders (the mark's own lease)
NO_PLACE_DAYS = 28
WORDS = {"waits": "other digging lies nearer or goes before it", "no_job": "the game has made no job of it",
         "taken": "a dwarf holds its job and digs nothing", "unreached": "no dwarf can get to it",
         "stone": "warm or damp stone, where the game calls digging off", "burrow": "every miner is kept to a burrow it lies outside of",
         "marker": "it is marked as a plan only (marker mode): dwarves don't dig that"}
KINDS = {"refuge": "the refuge", "line": "the second line", "room": "the archers' room", "bolts": "the bolt thrower"}


def rows(s: dict) -> list:
    v = _d(s.get("works_finish")).get("stale")
    return [r for r in _l(v) if isinstance(r, dict) and isinstance(r.get("at"), str)
            and all(_int(r.get(k)) is not None for k in ("tiles", "days", "pri"))]


def name(r: dict) -> str:
    of = str(r.get("of") or "")
    if of.startswith("defence:"):
        return f"the digging of {KINDS.get(of.split(':')[1], 'a defence work')}"
    if of.startswith("project:"):
        return f"the digging of project {of[8:]}"
    if of.startswith("work:"):
        return f"the digging of {of[5:].replace('_', ' ')}"
    return f"the digging at x{r.get('x')} y{r.get('y')} z{r.get('z')}"


def waits_for_miners(s: dict, cfg: dict) -> dict | None:
    """The wanted digging in reach that has waited longest for a miner."""
    if cfg.get("works_finish_on", True) is False or cfg.get("works_finish_stale_on", True) is False:
        return None
    got = [r for r in rows(s) if r.get("cause") in ("waits", "no_job") and r["pri"] < MAKE_WORK and HOLD_DAYS[0] <= r["days"] <= HOLD_DAYS[1]]
    return max(got, key=lambda r: r["days"]) if got else None


def _ask(r: dict, cfg: dict, turn: bool = False) -> tuple[dict, str] | None:
    """What is done about one patch, and why."""
    of, cause = str(r.get("of") or ""), r.get("cause")
    if of and not of.startswith("defence:"):
        return None                                  # (its own watch: dig_owner, the works' `first`)
    if cause in ("waits", "no_job", "taken") and r["days"] >= int(cfg["works_finish_touch_days"]) and r["pri"] < MAKE_WORK \
            and not r.get("channel") and not r.get("wet") and not r.get("fresh"):       # (fresh: a miner has just taken it)
        if r["pri"] > SOONEST:
            return {"type": "dig_stale", "at": r["at"], "pri": r["pri"] - 1}, f"dug sooner now (level {r['pri'] - 1})"
        if cause == "no_job":
            # (0.116e) at the soonest level nothing was asked any more (War-hold, 26 Dec: 198 tiles without a job for 28 days);
            # the same level again has DF look the ground over and make the jobs it lacks (lua set_level)
            return {"type": "dig_stale", "at": r["at"], "pri": r["pri"]}, "marked again, for the game to make its jobs"
        if cause == "taken" and (_int(r.get("jobs")) or 0) <= (_int(r.get("held")) or 0):
            # (no job of it is free to be done now; a level given lets go of the held ones and makes them anew)
            return {"type": "dig_stale", "at": r["at"], "pri": r["pri"]}, "taken from the dwarf who holds it"
        if r.get("jobs") and turn:
            return {"type": "dig_stale", "at": r["at"], "first": True, "turn": True}, "no place was free for it: one of its tiles goes before the orders now"
        if r.get("jobs"):
            return {"type": "dig_stale", "at": r["at"], "first": True}, "two of its tiles before all other work"
    if cause in ("unreached", "stone") and of and r["days"] >= int(cfg["works_finish_move_days"]):
        kind, _, spot = of[8:].partition(":")
        return {"type": "defence_work", "kind": kind, **({"spot": spot} if spot else {}), "move": True}, "another place is looked for"
    return None


def rule(s: dict, memory, cfg: dict, now: int, proposals: list, notes: list, hands: str) -> None:
    """One patch a cycle, each asked for again only after works_finish_touch_days. hands: why nobody digs, as
    f_works_finish.why_no_digging tells it."""
    short = "" if hands.startswith(("no miner has", "no dig job")) else hands
    ext = memory.ext.setdefault("works_finish", {})
    wait = int(cfg["works_finish_touch_days"]) * TICKS_PER_DAY
    none = ext["stale_none"] = {k: t for k, t in _d(ext.get("stale_none")).items() if isinstance(t, int) and 0 <= now - t < NO_PLACE_DAYS * TICKS_PER_DAY}
    asked = {k: t for k, t in _d(ext.get("stale")).items() if isinstance(t, int) and 0 <= now - t < (TICKS_PER_DAY if none.get(k) == t else wait)}
    last = _int(ext.get("stale_turn"))
    resting = last is not None and 0 <= now - last < TURN_DAYS * TICKS_PER_DAY
    # (0.116c) stone by water, a channel: no level helps in five days either (Monastery asked three times)
    never = ext["stale_never"] = {k: t for k, t in _d(ext.get("stale_never")).items() if isinstance(t, int) and 0 <= now - t < NEVER_DAYS * TICKS_PER_DAY}
    said, done = 0, False
    ext.pop("stale_ask", None)
    for r in sorted(rows(s), key=lambda r: -r["days"]):
        cause = r.get("cause")
        ask = None if short or r["at"] in asked or r["at"] in never or done else _ask(r, cfg, r["at"] in none)
        if ask and ask[0].get("turn") and resting:
            ask = None                               # (another patch has the place)
        why = short or WORDS.get(cause, "why could not be read")
        line = f"{name(r)}: {r['tiles']} tile(s) marked and not touched for {r['days']} days: {why}"
        if ask:
            done, ext["stale_ask"] = True, r["at"]
            proposals.append(Proposal("dig_stale", ask[0], f"{line}; {ask[1]}", 4))
        elif r["days"] >= SAID_DAYS and said < 3 and r["pri"] < MAKE_WORK and not str(r.get("of") or "").startswith(("project:", "work:")):
            said += 1
            notes.append(line)
    ext["stale"] = asked


def record(action: dict, reply: dict, memory, now: int) -> None:
    """The patch's wait begins when the game has answered (a no counts too), not when the step is only planned."""
    ext = _d(_d(getattr(memory, "ext", None)).get("works_finish"))
    if _d(reply).get("_rule") != "dig_stale" or action.get("dry_run") or reply.get("dry_run") or not isinstance(ext.get("stale_ask"), str):
        return
    at, reply = ext.pop("stale_ask"), _d(reply)
    ext["stale"] = {**_d(ext.get("stale")), at: int(now)}
    if reply.get("ok") is False and "left to its own rules" in str(reply.get("error")):
        ext["stale_never"] = {**_d(ext.get("stale_never")), at: int(now)}
    none = ext["stale_none"] = _d(ext.get("stale_none"))
    if action.get("turn"):
        if reply.get("ok"):
            ext["stale_turn"] = int(now)
        if _int(reply.get("on")):
            none.pop(at, None)
    elif action.get("first") and reply.get("ok") and not _int(reply.get("first")) and _int(reply.get("waiting")):
        none[at] = int(now)                          # (no place: not five days more for nothing; `rule` asks again tomorrow)
