"""(0.118e) Work that burns fuel goes to the magma shop of its kind.

An order of no shop is handed out by the game's manager to any forge or smelter there is. order_check lets an order go
without fuel where a magma shop of its kind stands, but nothing told the game to make it there. The action names the
kind (`magma`); the bridge (lua/ai-magma-orders.lua) looks which such shop can work now and makes the order that shop's.
`share`: there is fuel to spare, so the magma shop takes a few orders and the others work beside it. An order of one
shop is worked by that shop alone: a fort whose shops of the kind are all magma's keeps the game's own way (it burns
nothing), and so does a big order while there is fuel to spare.

`magma_orders_on` False: as before."""

from __future__ import annotations

from digest import _d
from util import int_or_none as _int

SPARE_FUEL = 20            # as orders_fuel_share_below: under it every bar counts
BIG = 5                    # pieces: more than this are for several shops, while there is fuel


def at_magma(action: dict, s: dict, cfg: dict) -> dict:
    from order_check import FUEL_SHOPS, order_needs
    if _d(cfg).get("magma_orders_on", True) is not True:
        return action
    n = order_needs(action.get("recipe"), action, cfg)
    kind = FUEL_SHOPS.get(n["shop"] or "") if n["fuel"] else None
    b = _d(s.get("buildings"))
    have = {**_d(b.get("workshops")), **_d(b.get("furnaces"))}
    magma, all_ = _int(have.get(kind)) or 0, _int(have.get(n["shop"])) or 0
    burning = all_ - (magma if s.get("_magma_aliased") else 0)        # (digest counts a magma shop as its plain twin too)
    if magma <= 0 or burning <= 0:
        return action
    fuel = _int(_d(s.get("supplies")).get("fuel"))
    spare = fuel is not None and fuel > SPARE_FUEL
    if spare and (_int(action.get("amount")) or 1) > BIG:
        return action
    return dict(action, magma=kind, **({"share": True} if spare else {}))
