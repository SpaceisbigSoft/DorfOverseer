"""(0.111 6.4) Empty rooms are used again before new rock is dug (lua/ai-feat-reuse.lua).

The game's side looks for them (levels done or given up, a quarry's chamber, a farm hall retired before its water) and
start_project puts a store or workshops there when they are enough; here only the switch, a note and a journal line.
Never beside water, never on a level with a coffin, never behind a locked door.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal

CONFIG = {"reuse_on": True}


def _sec(s: dict) -> dict:
    v = _d(s.get("reuse"))
    return {} if "error" in v and "mode" not in v or "reuse" in _d(s.get("_errors")) else v


def rule(s, ctx, proposals, notes) -> None:
    x = _sec(s)
    if x.get("mode") is False:
        proposals.append(Proposal("reuse_mode", {"type": "reuse_mode", "on": True},
                                  "rooms that stand empty are looked for and used before new rock is dug (reuse_on)", 6))
    if x.get("ready"):
        r = _d(next(iter(_l(x.get("rooms"))), None))
        notes.append(f"{x['ready']} room(s) of {x.get('tiles')} tiles stand empty (one of {r.get('w')}x{r.get('h')} at x{r.get('x')} "
                     f"y{r.get('y')} elevation {r.get('e')}, from a {r.get('from')}): the next store or workshop goes there")


def off(s, ctx, proposals, notes) -> None:
    if _sec(s).get("mode") is True:
        proposals.append(Proposal("reuse_mode", {"type": "reuse_mode", "on": False}, "reuse_on is off", 6))


def journal(s, memory) -> list:
    """Each time rooms were used again, once."""
    last = _d(_sec(s).get("last"))
    ext = _d(getattr(memory, "ext", None)).setdefault("reuse", {})
    if not isinstance(last.get("project_id"), int) or ext.get("told") == last["project_id"]:
        return []
    ext["told"] = last["project_id"]
    return [{"kind": "level", "state": "reused", "id": last["project_id"], "level": last.get("kind"), "tiles": last.get("tiles"),
             "text": f"the {last.get('kind')} level (project {last['project_id']}) stands in {last.get('rooms')} room(s) that were empty "
                     f"({last.get('from')}): {last.get('tiles')} tiles not dug"}]


FEATURE = {
    "name": "reuse",
    "config": CONFIG,
    "rules": [("late", rule)],
    "off": off,
    "journal": journal,
    "classes": {"reuse_mode": "survival"},
    "sections": {"reuse": {}},
    "words": {"reuse_mode": "use empty rooms before digging new ones"},
    "themes": {"reuse_mode": "old rooms, new life"},
    "limit_exempt": ["reuse_mode"],
}
