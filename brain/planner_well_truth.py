"""(0.110 1.13) One truth for "a well": it gives water, it isn't only built.

Night of 24 Dec, forts A and B: every season's report from spring 251 on said "ready: a well" while all three
cavern wells of A stood shut from 18 Sandstone 255 to 258, and both of B's from Timber 255 to Slate 256, when two
patients died of thirst. The reports counted Well buildings; planner_wells_caverns.usable_wells knew better and
was not asked. Everybody who asks "has the fort a well" asks here.
"""

from __future__ import annotations

from digest import _d

__all__ = ["wells_built", "wells_giving", "well_truth", "well_words"]


def truth_on(cfg: dict | None = None) -> bool:
    from util import conf_soft
    return conf_soft(cfg, "water_well_truth_on") is not False and conf_soft(cfg, "water_on") is not False


def wells_built(s: dict) -> int:
    n = _d(_d(s.get("buildings")).get("other")).get("Well", 0)
    return n if isinstance(n, int) and not isinstance(n, bool) else 0


def wells_giving(s: dict, cfg: dict | None = None) -> int:
    """The wells a dwarf can draw water from now (switched off: every one that stands)."""
    if not truth_on(cfg):
        return wells_built(s)
    from planner_wells_caverns import usable_wells
    return usable_wells(s)


def well_truth(s: dict) -> dict:
    """{built, giving, shut, dry, ice}: why the others give none."""
    from planner_wells_caverns import bad_wells, shut_wells
    return {"built": wells_built(s), "giving": wells_giving(s), "shut": shut_wells(s),
            "dry": bad_wells(s, ("dry",)), "ice": bad_wells(s, ("ice",))}


def well_words(s: dict) -> tuple[str, bool]:
    """The readiness line's words and whether it is met."""
    t = well_truth(s)
    if t["giving"] > 0 or not truth_on():
        return ("a well" if t["built"] else "no well"), bool(t["built"])
    if not t["built"]:
        return "no well", False
    why = ", ".join(w for w in (f"{t['shut']} shut against a danger" if t["shut"] else "",
                                f"{t['dry']} dry" if t["dry"] else "", f"{t['ice']} frozen" if t["ice"] else "") if w)
    return f"no well that gives water ({t['built']} built: {why or 'none draws'})", False
