"""(0.113 nobles) May wagons come to this fort at all?

The wiki (Wagon, Baron, Caravan) and two players: since 50.05 a caravan brings wagons only to a fort where a baron or
higher, or the monarch, lives. What our forts show (docs/community.md): B, C and F had none in six years and no wagon was
ever counted; fits, proves nothing. A had the queen from summer 253 and no wagon either: its depot's way was never read.
So the claim is held for likely, and corrected by what is seen: a wagon on the map, or DF's own word that wagons turned
back (lua/ai-feat-depot.lua wagons_seen), counts as the right to them for a year.

Without that right nothing is cleared for wagons (trees felled, boulders smoothed, the road dug again) and the reason is
said. The depot inside is still dug: it puts merchants, goods and haulers behind a gate, wagons or not. And while the
depot outside waits for the move, the clearing goes on: the move asks for a clear way.

`depot_wagon_right_on` off: as before. State: memory.ext["depot"]["wagons_seen"] (tick).
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick

CONFIG = {"depot_wagon_right_on": True}
YEAR = 336 * TICKS_PER_DAY


def _seen(memory):
    ext = getattr(memory, "ext", None)
    return _d(_d(ext).get("depot")).get("wagons_seen")


def note(s: dict, memory, cfg: dict) -> None:
    """(note_cycle) A wagon here, or turned back: they do come to this fort."""
    w = _d(_d(s.get("trade")).get("wagons"))
    if memory is not None and cfg.get("depot_wagon_right_on") and (w.get("bypassed") is True or (w.get("here") or 0) > 0):
        memory.ext.setdefault("depot", {})["wagons_seen"] = abs_tick(s)


def right(s: dict, memory=None):
    """True, False, or None: not read."""
    t = _seen(memory)
    if isinstance(t, int) and 0 <= abs_tick(s) - t < YEAR:
        return True
    nd = s.get("noble_demands")
    if not isinstance(nd, dict) or "capital" not in nd or "error" in nd or "noble_demands" in _d(s.get("_errors")):
        return None
    return bool(nd["capital"] or _l(nd.get("land_holders")))


def _how(cfg: dict, s: dict | None = None) -> str:
    """The way to a title: the goods sold that it asks for (planner_barony), then the answer to the offer."""
    from planner_barony import lacks
    miss = (lacks(s) if s else None) or {}
    asks = f"; it asks for goods sold first, worth {miss['exports']:,} more" if miss.get("exports") else ""
    if cfg.get("mandates_on"):
        return ("the liaison offers a grown fort a barony in autumn, and the AI takes it when nobody is at the game "
                "(it costs rooms and mandates)" + asks)
    return ("proposed: take the barony when the liaison offers one in autumn (`mandates_on` is off, so the AI leaves it "
            "to you; it costs rooms and mandates)" + asks)


def held(s: dict, memory, cfg, dd: dict):
    """The note said instead of any work for the wagons' way, or None: as before."""
    if not _d(cfg).get("depot_wagon_right_on") or right(s, memory) is not False:
        return None
    blk = _d(dd.get("wagon_block"))
    if _d(s.get("inner_depot")).get("old") and dd.get("wagon_check") == "blocked" and blk.get("fix"):
        return None                          # the depot outside goes only once the way in here is clear
    way = f"; in their way: {blk.get('text') or blk.get('what')}, left till then" if dd.get("wagon_check") == "blocked" and blk else ""
    return ("no wagons come to this fort, only pack animals: most likely because no baron or higher, nor the monarch, lives "
            f"here. Nothing is cleared for them{way}. {_how(cfg, s)}")
