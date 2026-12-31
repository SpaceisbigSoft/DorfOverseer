"""(0.117) What a fort's type is for, once its first level stands (docs/fort-types.md, "What held each type's purpose back").

In the six first years played on 26 Dec 2026 the types looked different, but their purpose had hardly begun. "Young" ends at 20 dwarves or 40 meals a
dwarf; the six had 12 to 29 a dwarf and 15 to 20 dwarves at the year's end, and since 0.116 a small fort stores less on purpose. So whatever waits for
"no longer young" waits for the 20th dwarf. planner_type_first brought the type's first level forward, not the work done there, nor a second level.

  herd      Agriculture +100: milk, cheese, wool and cloth begin with the farmer's workshop and the loom. In 0.116 both could stand by autumn and
            idle until the 20th dwarf (each of the six had 2 to 5 animals in milk all year; no cheese was made).
  cloth     Outsiders -100: after its stores a closed fort gets a farmer's and a loom. It trades with nobody, and had 5 cloth from
            spring to winter, with 17 dwarves in the end.
  library   Piety +100: after its first temple a library, ahead of spare tombs, after full stores. Its shrine stood on day 99, its next own
            level was asked for on day 297, the library on day 334: no sooner than the others'.
  spare beds   the type's own level goes before bedrooms for dwarves still to come, two of whom have a bed already. At the year's end the Garden fort
            had 20 beds for 16 and would still have dug one more bedroom before its loom.
  metal     Mining +100: ore is smelted up to the line it is mined for (141 bars at Mining +150, others 50), with ten fuel left to the forge.
  fuel      every fort: coal makes five or nine coke a piece, but burns one itself. The Deep mine had no fuel for some 50 days with 24 pieces of coal
            (about 150 coke) and 80 iron ore in store: charcoal waited for 20 logs in reach. Now two logs do while coal lies there, and the last piece of
            fuel is the coke's, not the smelter's.
            Militarism or Mining +100: the charcoal burner leaves the beds still missing their logs and ten more, not 30.

All but `fuel` ask planner_growth.first_basics (rooms, hall, benches, food, drink; nobody dead or hurt) every time, as the first level did.
Off (`type_work_on`, `type_fuel_on`): as 0.116."""

from __future__ import annotations

from digest import _d, _l
from planner_core import PLANNER_CONFIG, factor

CONFIG = {"type_work_on": True, "type_fuel_on": True,
          "type_drink_share": 1.5,         # (0.119) the drink a grown farming fort brews for, times everybody's
          "type_beds_spare": 2,            # beds over the dwarves there, with which further bedrooms wait for the type's own level
          "type_metal_fuel_keep": 10,      # fuel the smelter leaves to the forge past the usual line of bars
          "type_charcoal_logs": 2,         # logs in reach that will do for charcoal while coal waits for its first fuel
          "type_charcoal_keep": 10}        # a metal fort's logs kept from the charcoal burner, beside one for each bed still missing
COAL = ("COAL_BITUMINOUS", "LIGNITE")
CLOTH_SHOPS = {"Farmers": 1, "Loom": 1}


def _opt(cfg, k: str):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def _traits_of(s: dict) -> dict:
    from planner_core import _traits
    return _d(_traits(s)) if isinstance(s.get("settings"), dict) else {}


def _leans(s: dict, cfg, slider: str, sign: int = 1) -> bool:
    from planner_type_first import _slider
    return sign * _slider(_traits_of(s), slider) >= _d(cfg).get("type_first_slider", 100)


def on(cfg) -> bool:
    return _opt(cfg, "type_work_on") is True


# --- the work at the type's own benches -----------------------------------------------

def _early(s: dict, cfg, memory, rows) -> bool:
    from planner_type_first import ready
    return on(cfg) and any(ready(s, _traits_of(s), cfg, memory, k, sign) for k, sign in rows)


def herd_early(s: dict, cfg, memory=None) -> bool:
    """Milk, cheese and wool in a young farming fort."""
    return _early(s, cfg, memory, (("agriculture", 1),))


def cloth_early(s: dict, cfg, memory=None) -> bool:
    """Thread and cloth in a young farming or closed fort, once both benches stand (they come as a level of its own)."""
    from planner_core import _has_shop
    b = _d(s.get("buildings"))
    return all(_has_shop(b, w) for w in CLOTH_SHOPS) and _early(s, cfg, memory, (("agriculture", 1), ("outsiders", -1)))


def drink_share(s: dict, cfg) -> float:
    """(0.119) A grown farming fort brews for half as much drink again (docs/fort-types.md promised three times as much, and nothing in
    the code did it: 13.5 a head in the Garden fort of 28 Dec, 12.2 in the War-hold). Its brew orders alone go by it: what counts as
    short of drink, and all that waits for drink, stays as for the others. Not in a young fort, whose plants are food first."""
    from planner_core import food_per_dwarf, young_fort
    if not on(cfg) or not _leans(s, cfg, "agriculture") or young_fort(s, cfg) or food_per_dwarf(s) < _d(cfg).get("trade_food_plenty_per_dwarf", 6):
        return 1.0
    return float(_opt(cfg, "type_drink_share"))


# --- the type's second level ------------------------------------------------------------

def library_next(s: dict, traits: dict, cfg, memory) -> bool:
    """A devout fort whose temple stands (not the corner of the dining hall), that has a stockpile and no library."""
    from planner_core import _real_locations
    from planner_type_first import _slider
    loc = _d(s.get("locations"))
    count = _d(loc.get("count"))
    return (on(cfg) and _slider(traits, "piety") >= cfg["character_piety_bend"] and "locations" not in _d(s.get("_errors"))
            and _d(s.get("buildings")).get("stockpiles") and not count.get("LIBRARY") and _real_locations(count, "TEMPLE", memory, _l(loc.get("list"))) > 0)


def after_stores(slider: str, kind: str, cfg) -> tuple | None:
    """What a closed fort's own level is once its stores are there or under way."""
    return ("workshops", CLOTH_SHOPS) if on(cfg) and slider == "outsiders" and kind == "storage" else None


def stores_first(action, own, traits: dict) -> bool:
    """Full piles (food among them) go before a type's second level; before its first one they waited already in 0.116."""
    return bool(action and own and action["kind"] == "storage"
                and (own[0]["kind"] == "library" or own[0]["kind"] == "workshops" and (_d(traits).get("outsiders") or 0) <= -100))


def beds_to_spare(action: dict, cfg, citizens: int, beds: int) -> bool:
    """The bedrooms asked for are only for dwarves still to come, and two of those have theirs: the type's own level first."""
    return on(cfg) and action["kind"] == "bedrooms" and beds >= citizens + int(_opt(cfg, "type_beds_spare"))


# --- metal and fuel ------------------------------------------------------------------------

def smelt_line(s: dict, cfg) -> int:
    """Weapon-grade bars up to which ore is smelted: a mining fort's own line, the one its veins are dug for."""
    line = cfg["smelt_when_bars_below"]
    if not on(cfg) or not _leans(s, cfg, "mining"):
        return line
    return max(line, int(line * factor(_traits_of(s), "mining")))


def fuel_free(s: dict, cfg, fuel: int, coke: bool) -> int:
    """The fuel ore and steel may burn: all but the last piece while coke is to be made of the coal in store."""
    return max(0, fuel - 1) if coke and _opt(cfg, "type_fuel_on") is True else fuel


def smelt_fuel(cfg, fuel: int, total: int) -> int:
    """...and past the usual line of bars the forge's ten."""
    return max(0, fuel - int(_opt(cfg, "type_metal_fuel_keep"))) if total >= cfg["smelt_when_bars_below"] else fuel


def coal_waits(s: dict) -> bool:
    e = _d(_d(s.get("stone_use")).get("economic"))
    return any(int(_d(e.get(k)).get("n") or 0) > 0 for k in COAL)


def charcoal_logs(s: dict, cfg, line: int) -> int:
    """The logs in reach that charcoal waits for: `line`, two while there is coal and no fuel at all to make the first coke with."""
    fuel = _d(s.get("supplies")).get("fuel")
    if _opt(cfg, "type_fuel_on") is True and isinstance(fuel, int) and fuel <= 0 and coal_waits(s):
        return min(line, int(_opt(cfg, "type_charcoal_logs")))
    return line


def charcoal_keep(s: dict, cfg, line: int) -> int:
    """The logs planner_tree keeps from the charcoal burner."""
    if _opt(cfg, "type_fuel_on") is not True or not (_leans(s, cfg, "militarism") or _leans(s, cfg, "mining")):
        return line
    beds, people = _d(_d(s.get("buildings")).get("other")).get("Bed"), _d(s.get("dwarves")).get("total")
    if not isinstance(beds, int) or not isinstance(people, int):
        return line
    from planner_cells import housing_beds

    beds = housing_beds(s, beds, cfg)
    return min(line, int(_opt(cfg, "type_charcoal_keep")) + max(0, people - beds))


PLANNER_CONFIG.update({k: v for k, v in CONFIG.items() if k not in PLANNER_CONFIG})
