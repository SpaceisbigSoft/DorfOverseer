"""(0.112 4.9) A land without open water. All six forts so far had a pond or a river, so the wells' rules wait for the
injured or the parched before they dig in haste, and a cavern nobody has found is opened only when the drink is down to
3 a dwarf. On a glacier, a rock waste or a sea coast (tests/embark_world.py) nothing but the cavern can help, its shaft
takes weeks to dig, and a fort of seven has no squad: it was told "0 armed soldiers (1 wanted)" till it died of thirst.

dry_land(s)      why this land gives no water but the caverns', "" when it does or nobody has surveyed it
short(s, cfg)    the drink is short for such a land: the well becomes urgent now, under every other rule as it stands
no_squad_yet()   too few to have a squad at all: the first cavern is opened without one (OFF until seen: dryland_small_on)
"""
from __future__ import annotations

from digest import _d, _l
from util import conf_soft

__all__ = ["CONFIG", "dry_land", "short", "no_squad_yet", "note"]

CONFIG = {
    "dryland_on": True,         # no open water on the whole land: the cavern well is urgent from dryland_drink_pd on
    "dryland_drink_pd": 8,      # drinks a dwarf: some two seasons' worth, and the shaft takes one
    "dryland_small_on": False,  # a fort too small for a squad opens its first cavern without soldiers when it dries up
}


def _drink_pd(s: dict):
    d = _d(s.get("stocks")).get("drink")
    if not isinstance(d, (int, float)) or isinstance(d, bool) or "stocks" in _d(s.get("_errors")):
        return None
    return d / max(1, int(_d(s.get("dwarves")).get("total") or 1))


def dry_land(s: dict) -> str:
    w = _d(s.get("water"))
    bodies = [b for b in _l(w.get("bodies")) if isinstance(b, dict)]
    if w.get("ok") is not True or "error" in w or "water" in _d(s.get("_errors")):
        return ""                                       # (not surveyed: nothing is known)
    if w.get("river_seen") or w.get("frozen_river"):
        return ""                                       # (a river under winter's ice comes back)
    fresh = [b for b in bodies if b.get("kind") not in ("cavern", "ice", "sea", "aquifer", "magma") and (b.get("salt_share") or 0) < 50]
    if fresh:
        return ""
    return "the sea is salt and there is no other open water" if any((b.get("salt_share") or 0) >= 50 for b in bodies) \
        else "there is no open water on this land"


def short(s: dict, cfg: dict) -> str:
    if conf_soft(cfg, "dryland_on") is not True:
        return ""
    pd = _drink_pd(s)
    if pd is None or pd >= (cfg.get("dryland_drink_pd") or CONFIG["dryland_drink_pd"]):
        return ""
    why = dry_land(s)
    return f"{why}, and {pd:.1f} drinks a dwarf are left" if why else ""


def no_squad_yet(s: dict, cfg: dict) -> bool:
    pop = int(_d(s.get("dwarves")).get("total") or 0)
    return conf_soft(cfg, "dryland_small_on") is True and 0 < pop < (cfg.get("squad_min_citizens") or 10) and bool(short(s, cfg))


def note(s: dict, ctx, proposals: list, notes: list) -> None:
    """Said once a cycle while it is so: what this land lacks, and what the fort lives on instead."""
    if conf_soft(ctx.cfg, "dryland_on") is not True:
        return
    why = dry_land(s)
    if why and not int(_d(_d(s.get("buildings")).get("other")).get("Well") or 0):
        notes.append(f"{why}: the fort lives on its drink, on what the caravans bring and on a well into a cavern")
