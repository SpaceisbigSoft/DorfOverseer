"""(0.115) The children: what weighs on them, and the chores they are let off (lua/ai-children.lua, child_chores).

What 68 reports of A, B, C and F, their journals of 24 Dec and the fourth game on B say:
  * needs: 1,638 citizens' thoughts of unmet needs, not one a child's; no child named a need he misses. Play, family and
    friends they have; B's 14 toys for four children eased nobody (one stood at 13,000 to 17,000 all the while);
  * what they share with the grown: bodies seen (up to 4 of 4 children at once), miasma (all 4 of F's), fights (3 of 3 of A's).
    The unhappy: 61,260 (A, three years old), 38,025, 20,650, and a baby of F at 74,160;
  * the weeks of 0.114 on B (118 child weeks): children grew happier on the whole; the one who rose three times did so each
    time on a miasma lived through again;
  * deaths of six years: three children. Two by agitated wrens, one of them bleeding 170 tiles from the stair; one went mad
    of a strange mood and struck others.
DF has no lighter days for a child, no squad, no order to play; the recreation burrow takes none. What it has is the chores: by labor,
and child by child. So no child carries bodies or refuse; past that the fort's Welfare decides:
    Welfare under -30 (War-hold)      the very unhappy are let off all chores
    in between                        the unhappy too; nobody small sent for logs, animals or the wounded
    30 and more (Garden, Monastery)   no child does chores
Each step has a margin of 10, and one let off for his stress goes back when content or four weeks in the middle.
Switch: health_children_on; off: the chores as they were."""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal
from planner_health_switch import health_on
from util import int_or_none as _whole

__all__ = ["rule", "level", "words", "off"]

BODIES = ("HAUL_BODY", "HAUL_REFUSE")
OUTSIDE = ("HAUL_WOOD", "HAUL_ANIMALS", "RECOVER_WOUNDED")
LEVELS = ("very", "unhappy", "all")
WORDS = {"very": "the very unhappy among them are let off all chores", "unhappy": "the unhappy among them are let off all chores",
         "all": "no child of this fort does chores"}
UP, MARGIN = (-30, 30), 10


def level(welfare: float, was: str | None) -> str:
    """Who is let off, by the slider; a step taken is left only MARGIN beyond where it began."""
    n = sum(welfare >= u for u in UP)
    old = LEVELS.index(was) if was in LEVELS else n
    if n < old and welfare > UP[old - 1] - MARGIN:
        n = old
    return LEVELS[n]


def _section(s: dict) -> dict:
    v = _d(s.get("children"))
    return {} if v.get("error") or "children" in _d(s.get("_errors")) else v


def off(s: dict, proposals: list) -> None:
    c = _section(s)
    if c.get("free") in LEVELS:
        proposals.append(Proposal("child_chores", {"type": "child_chores", "release": True}, "the children's chores as they were (health_children_on)", 6))


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    if not health_on(ctx.cfg, "health_children_on"):
        off(s, proposals)
        return
    c = _section(s)
    if c.get("chores") is not True or not _whole(c.get("n")):
        return
    welfare = _d(_d(s.get("settings")).get("traits")).get("welfare")
    if not isinstance(welfare, (int, float)) or isinstance(welfare, bool):
        if "settings" in _d(s.get("_errors")):
            return
        welfare = 0
    free = level(welfare, c.get("free"))
    spare = list(BODIES if free == "very" else BODIES + OUTSIDE)
    if c.get("free") == free and _l(c.get("spare")) == spare and not _whole(c.get("due")):
        return
    proposals.append(Proposal("child_chores", {"type": "child_chores", "spare": spare, "free": free},
                              f"{c['n']} children: none carries bodies or refuse (what weighs on them is what they see there), and {WORDS[free]}", 6))


def words(s: dict, cfg: dict) -> str:
    """The unhappy children by name, with the memory that weighs most."""
    c = _section(s) if health_on(cfg, "health_children_on") else {}
    rows = [r for r in _l(c.get("list")) if isinstance(r, dict)]
    if not _whole(c.get("low")) or not rows:
        return ""
    def one(r):
        m = [x for k in ("memories", "relived", "year") for x in _l(r.get(k)) if isinstance(x, str)]
        return f"{r.get('name') or r.get('id')} (stress {r.get('stress')}{', carries ' + m[0].rsplit(' ', 1)[0] if m else ''})"
    return (f"{c['low']} unhappy of {(_whole(c.get('n')) or 0) + (_whole(c.get('babies')) or 0)} children and babies: "
            + ", ".join(one(r) for r in rows[:3]))
