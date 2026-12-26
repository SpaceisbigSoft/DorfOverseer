"""(0.117, 4.1) What a noble has asked for or forbidden within a year stays off the caravans' table.

Fort F, 254 (night of 24 Dec): 46 goods sold on Slate 14, the figurines among them; the mayor, who had forbidden
figurines three times before, forbade them again before the merchants were off the map, and DF wrote 29 crimes
("ExportViolation") in the instant they left, each with a dwarf to blame. A noble's wishes come back: every fort's bans
and orders were of the same two or three kinds for years (A coins, sceptres, low boots, short swords; B floodgates,
shields; C cages, figurines; F figurines, goblets). A deal can't be taken back, so the kind isn't offered at all.

`mandates_ban_memory_on` off: only the bans in force, as before. State: memory.ext["mandates"]["kinds"] = {item: tick}.
The kinds go to the bridge with the trade's terms (`ban_kinds`: lua/ai-bans.lua keeps them home), and come back in the
report's trade.terms, where planner_bans.banned_items reads them: nothing of them is made to be sold either."""

from __future__ import annotations

from digest import _d, _l

CONFIG = {
    "mandates_ban_memory_on": True,
    "mandates_ban_memory_days": 336,      # a kind no noble has named for so long is sold again
}
KINDS_MAX = 12          # lua/ai-feat-trade.lua reads no more


def on(cfg) -> bool:
    return bool(_d(cfg).get("mandates_ban_memory_on") and _d(cfg).get("mandates_on"))


def note(s: dict, memory, cfg: dict) -> None:
    """(note_cycle) each kind of thing a mandate names, and when it last did."""
    if not on(cfg) or memory is None or "mandates" in _d(s.get("_errors")):
        return
    from planner_core import TICKS_PER_DAY, abs_tick
    from planner_mandates import _ext
    now, e = abs_tick(s), _ext(memory)
    kinds = e["kinds"] = _d(e.get("kinds"))
    for m in _l(s.get("mandates")):
        m = _d(m)
        if m.get("kind") in ("Export", "Make") and m.get("item"):
            kinds[str(m["item"]).upper()] = now
    keep = int(cfg.get("mandates_ban_memory_days") or 0) * TICKS_PER_DAY
    for k in [k for k, t in kinds.items() if not isinstance(t, int) or not 0 <= now - t <= keep]:
        del kinds[k]


def terms(cfg: dict, memory) -> dict:
    """The trade terms' part (planner_trade_terms.terms_for): {} with nothing to keep home."""
    if not on(cfg):
        return {}
    kinds = _d(_d(_d(getattr(memory, "ext", None)).get("mandates")).get("kinds"))
    latest = sorted(kinds, key=lambda k: (-kinds[k], k))[:KINDS_MAX]
    return {"ban_kinds": sorted(latest)} if latest else {}


def in_terms(s: dict) -> set:
    """The kinds the bridge keeps home by the terms in force."""
    t = _d(_d(s.get("trade")).get("terms"))
    return {str(k).upper() for k in _l(t.get("ban_kinds"))}
