"""(0.118y) The brake on idle-crafting: with the workshops or the goods piles full, dwarves still craft for their own need,
but in as few shops as that need asks.

DFHack's idle-crafting gives a dwarf whose focus on "craft something" is under -500 a craft job (no order) at any marked
Craftsdwarf's workshop that has no job, one a shop. Fort B (134249-7364, two years): all 8 marked, no crafts on order, 1 to 6 such
jobs in every season's state while 286 to 464 goods lay in the shops. 2 dwarves or so craft at a time, so fewer shops alone
save little: the bridge also lets it wait till the need counts as distracted (-1,000), not from -500 on, while the brake is on.

    on      the shops hold IDLE at, or the piles are full; and there is something to sell. A fort of traders: twice as much.
    off     under both lower lines, or little left to sell. No change of on and off within `hold` days.
    shops   one for every `per` who are distracted by it, one for every `badly` civilians badly so (soldiers lack the
            time, not a shop); never none. More after a week, fewer after `hold` days.

All state is the bridge's (needs.idle_crafting: held = shops asked for, since = days since the last change), kept with the save."""

from __future__ import annotations

from digest import _d
from planner_core import Proposal
from util import is_int

RULE = "stores_idle"
CONFIG = {
    "stores_idle_on": True,
    "stores_idle_at": 100,             # finished goods in the workshops: the brake goes on...
    "stores_idle_back": 60,            # ... until fewer than this
    "stores_idle_full": 0.9,           # or so much of the goods piles used...
    "stores_idle_room": 0.8,           # ... until less than this
    "stores_idle_goods": 30,           # goods to sell: no brake with fewer (half of it lets go of it)
    "stores_idle_per": 12,             # dwarves distracted by the need to a shop...
    "stores_idle_badly": 4,            # ... or civilians badly so
    "stores_idle_hold_days": 28,
    "stores_idle_more_days": 7,        # idle-crafting looks who wants to once a week
}


def conf(cfg, k):
    if k.endswith("_on") and _d(cfg).get("stores_on") is False:
        return False
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def shops_wanted(s: dict, cfg: dict) -> int:
    row = _d(_d(_d(s.get("needs")).get("needs")).get("CraftObject"))
    n, bad, sol = (row.get(k) if is_int(row.get(k)) else 0 for k in ("distracted", "badly", "badly_soldiers"))
    return max(1, -(-n // int(conf(cfg, "stores_idle_per"))), -(-max(0, bad - sol) // int(conf(cfg, "stores_idle_badly"))))


def full(s: dict, cfg: dict, on: bool) -> bool | None:
    """Are there goods enough for the brake (on: it is on, so the lower lines count)? None: not read."""
    fg, sell = _d(_d(_d(s.get("logistics")).get("storage")).get("finished_goods")), _d(s.get("trade")).get("goods")
    if {"logistics", "trade"} & set(_d(s.get("_errors"))) or not fg or not is_int(sell):
        return None
    k = 2 if (_d(_d(s.get("settings")).get("traits")).get("trade") or 0) >= 80 else 1          # (a Merchant city lives by its crafts)
    shop = fg.get("in_workshops") if is_int(fg.get("in_workshops")) else 0
    used, tiles = (fg.get(x) if is_int(fg.get(x)) else 0 for x in ("used", "tiles"))
    least = conf(cfg, "stores_idle_goods") * k
    if on:
        return sell >= least / 2 and (shop >= conf(cfg, "stores_idle_back") * k or tiles > 0 and used >= conf(cfg, "stores_idle_room") * tiles)
    return sell >= least and (shop >= conf(cfg, "stores_idle_at") * k or tiles > 0 and used >= conf(cfg, "stores_idle_full") * tiles)


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg, nd = ctx.cfg, _d(s.get("needs"))
    ic, stand = _d(nd.get("idle_crafting")), nd.get("craft_shops")
    if "needs" in _d(s.get("_errors")) or not ic or not is_int(stand):
        return
    held, since, n = ic.get("held"), ic.get("since"), ic.get("workshops") or 0
    held = held if is_int(held) and held > 0 else None
    age = since if is_int(since) and since >= 0 else 10 ** 6

    def ask(want, why):
        a = {"type": "idle_crafting"}
        if want:
            a["shops"] = want
        proposals.append(Proposal(RULE, a, why, 5))

    if not conf(cfg, "stores_idle_on"):
        if held:
            ask(None, "the brake on crafting for themselves is switched off: every Craftsdwarf's workshop again")
        return
    if held and stand and (n < min(held, stand) or ic.get("enabled") is False):      # a shop of theirs is gone, or it was switched off
        ask(min(held, stand), f"idle dwarves craft for themselves in {n} of the {held} workshops kept for it: another in its place")
        return
    if not held and (stand < 2 or n < 2 or ic.get("enabled") is False):
        return
    much, hold = full(s, cfg, bool(held)), int(conf(cfg, "stores_idle_hold_days"))
    if much is None:
        return
    fg = _d(_d(_d(s.get("logistics")).get("storage")).get("finished_goods"))
    lie = (f"{fg.get('in_workshops') or 0} finished goods lie in the workshops, {fg.get('used') or 0} of the piles' "
           f"{fg.get('tiles') or 0} tiles are used")
    want = min(shops_wanted(s, cfg), stand)
    if not much:
        if held and age >= hold:
            ask(None, f"{lie}: idle dwarves may craft for themselves at every Craftsdwarf's workshop again")
        return
    if not held:
        if age >= hold:
            ask(want, f"{lie}: idle dwarves craft for themselves in {want} of {n} workshops, as many as the need asks")
    elif want > held and age >= conf(cfg, "stores_idle_more_days") or want < held and age >= hold:
        ask(want, f"{lie}: idle dwarves craft for themselves in {want} workshops, not {held}: as many as the need asks")
