"""(0.111, packages 2.10 and 4.4) The guests of an open fort, counted wherever the fort's stores, guard and doors are sized.

Every rule was made on closed War-holds: drink, meals and the guard were sized by the citizens alone, petitions to stay
were taken without end by a welcoming fort, and nothing but a danger ever shut its doors. What a guest costs (DF wiki,
Visitor): one passing through neither eats, drinks nor sleeps of itself but is served drink in a tavern; a resident
(long-term) eats, drinks and sleeps as a dwarf does. DF lets 100 visitors in, residents not counted.

  mouths       the citizens, the residents, and a part of the visitors for the drink of a tavern open to them
  full         why no more residents are taken: a share of the citizens, or drink or food too low
  trouble      why the doors shut to visitors a while: the taverns while drink runs low ("dry"), all but the library while
               the guests are nearly as many as the fort's own ("crowd"); each with a line to shut and another to open
  guard        the guard of 3 grows by the visitors about (a tavern full of armed strangers), six at most
  cursed       a known werebeast among them: nobody's petition is taken by DF's own standing order then

One switch, `taverns_guests_on`. The keys stand in planner_taverns' feature; where that isn't loaded, or is off, every
function answers as if there were no guests. Pure: only planner_taverns.note keeps the hysteresis (ext["taverns"]["guests"])."""

from __future__ import annotations

import math

from digest import _d, _l
from planner_core import TICKS_PER_DAY, abs_tick, food_per_dwarf
from util import int_or_none as _int

__all__ = ["CONFIG", "counts", "cursed", "full", "guard", "mouths", "note", "on", "quiet_gate", "trouble"]

CONFIG = {
    "taverns_guests_on": True,          # off: guests are counted nowhere, as before 0.111
    "taverns_company_on": True,         # the recreation burrow's empty places for friends go to those with no close friend
    "taverns_guest_drink": 0.34,        # drink kept for a visitor, of a dwarf's (served by the keeper, never of need)
    "taverns_residents_share": 0.25,    # residents taken in, of the citizens...
    "taverns_residents_min": 4,         # ...and so many in the smallest fort
    "taverns_full_drink_pd": 3.0,       # no new resident under so much drink a mouth...
    "taverns_full_food_pd": 5.0,        # ...or food a dwarf
    "taverns_dry_pd": 2.0,              # drink a mouth: the taverns shut to visitors under it...
    "taverns_dry_over_pd": 5.0,         # ...and open again over this
    "taverns_crowd_share": 0.75,        # visitors, of the citizens: the doors shut from it...
    "taverns_crowd_over": 0.4,          # ...and open again under this
    "taverns_crowd_min": 25,            # never for fewer
    "taverns_guests_a_guard": 12,       # one soldier more for so many visitors...
    "taverns_guard_max": 6,             # ...up to so many soldiers in all
}

MOST_DAYS = 84


def _opt(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def on(cfg) -> bool:
    c = _d(cfg)
    return bool(c.get("taverns_on") and c.get("taverns_guests_on"))


def _bad(s: dict, name: str) -> bool:
    return name in _d(s.get("_errors")) or bool(_d(s.get(name)).get("error"))


def counts(s: dict) -> dict:
    """{visitors, residents}: those on the map; None where the report doesn't say."""
    o, p = _d(s.get("others_on_map")), _d(s.get("petitions"))
    v, r = _int(o.get("visitors")), _int(p.get("residents_n"))
    return {"visitors": None if v is None or v < 0 or _bad(s, "others_on_map") else v,
            "residents": None if r is None or r < 0 or _bad(s, "petitions") else r}


def _served(s: dict) -> bool:
    """A tavern lets visitors in."""
    return not _bad(s, "locations") and any(
        _d(e).get("type") == "INN_TAVERN" and "VISITORS_ALLOWED" in _l(_d(e).get("flags"))
        for e in _l(_d(s.get("locations")).get("list")))


def mouths(s: dict, citizens, cfg, drink: bool = False):
    """How many the stores are for: `citizens` itself without the switch, without guests, or on an odd report."""
    try:
        if not on(cfg):
            return citizens
        c = counts(s)
        n = c["residents"] or 0
        if drink and c["visitors"] and _served(s):
            n += math.ceil(c["visitors"] * float(_opt(cfg, "taverns_guest_drink")))
        return citizens + n
    except Exception:  # noqa: BLE001  (read before the rules' own guard: never the cycle's end)
        return citizens


def _people(s: dict) -> int:
    from fort_people import fort_people
    return int(_int(fort_people(s)) or 0)


def _drink_a_mouth(s: dict, cfg):
    n = _int(_d(s.get("dwarves")).get("total"))
    d = _d(s.get("stocks")).get("drink")
    if _bad(s, "stocks") or _bad(s, "dwarves") or not n or not isinstance(d, (int, float)) or isinstance(d, bool):
        return None
    return d / mouths(s, n, cfg, True)


# --- who may stay --------------------------------------------------------------------------------

def cap(s: dict, cfg) -> int:
    return max(int(_opt(cfg, "taverns_residents_min")), int(_people(s) * float(_opt(cfg, "taverns_residents_share"))))


def full(s: dict, cfg, taking: bool = True) -> str | None:
    """Why no more residents are taken in, or None. `taking`: they are being taken now (stopped at the line; begun again
    a fifth under the cap and over the store lines, so that DF's standing orders don't go to and fro)."""
    if not on(cfg):
        return None
    r, slack = counts(s)["residents"], 1.0 if taking else 0.8
    if r is not None and r >= max(1, cap(s, cfg) * slack):
        return f"{r} residents live here, {cap(s, cfg)} for {_people(s)} citizens at most" + (
            "" if taking or r >= cap(s, cfg) else f", taken in again under {math.ceil(cap(s, cfg) * slack)}")
    more, d = 1.0 if taking else 1.5, _drink_a_mouth(s, cfg)
    if d is not None and d < float(_opt(cfg, "taverns_full_drink_pd")) * more:
        return f"drink {d:.1f} a mouth"
    if not _bad(s, "stocks") and _int(_d(s.get("dwarves")).get("total")) and s.get("stocks"):
        f = food_per_dwarf(s)
        if f < float(_opt(cfg, "taverns_full_food_pd")) * more:
            return f"food {f:g} a dwarf"
    return None


def _cursed_rows(s: dict) -> list:
    return [x for x in _l(_d(_d(s.get("threats")).get("were")).get("outsiders"))
            if isinstance(x, dict) and x.get("trader") is not True]


def cursed(s: dict, cfg, applicant=None) -> bool:
    """A known werebeast among the guests, or, with `applicant` (a petition's), that this is the one."""
    if not on(cfg):
        return False
    rows = _cursed_rows(s)
    if applicant is None:
        return any(not x.get("caged") for x in rows)
    a = _d(applicant)
    return any(a.get("unit") is not None and x.get("id") == a["unit"] or a.get("hf") is not None and x.get("hfid") == a["hf"]
               for x in rows)


# --- the doors ------------------------------------------------------------------------------------

def _dry(s, cfg, was):
    d = _drink_a_mouth(s, cfg)
    if d is None:
        return was
    return d < float(_opt(cfg, "taverns_dry_over_pd" if was else "taverns_dry_pd"))


def _crowd(s, cfg, was):
    v, n = counts(s)["visitors"], _people(s)
    if v is None or not n:
        return was
    return v >= max(int(_opt(cfg, "taverns_crowd_min")) * (0.5 if was else 1),
                    n * float(_opt(cfg, "taverns_crowd_over" if was else "taverns_crowd_share")))


def _held(memory) -> dict:
    return _d(_d(_d(getattr(memory, "ext", None)).get("taverns")).get("guests"))


def trouble(s: dict, memory, cfg):
    """("dry" | "crowd", words) or None."""
    if not on(cfg):
        return None
    held = _held(memory)
    if _crowd(s, cfg, bool(held.get("crowd"))):             # (first: it shuts the temples too, a low drink only the taverns)
        return "crowd", f"{counts(s)['visitors'] or 'too many'} visitors are about, for {_people(s)} citizens"
    if _dry(s, cfg, bool(held.get("dry"))):
        d = _drink_a_mouth(s, cfg)
        return "dry", "the drink runs low" + (f" ({d:.1f} a mouth)" if d is not None else "")
    return None


def note(s: dict, x: dict, memory, cfg) -> None:
    """Which of the two holds now, kept in planner_taverns' own memory `x`."""
    if not on(cfg):
        x.pop("guests", None)
        x.pop("most", None)
        return
    held = _held(memory)
    v, now, was = counts(s)["visitors"], abs_tick(s), _most(x)
    if v is not None and isinstance(now, int) and (was is None or v >= was[0] or not 0 <= now - was[1] < MOST_DAYS * TICKS_PER_DAY):
        x["most"] = [v, now]
    new = {k: True for k, fn in (("dry", _dry), ("crowd", _crowd)) if fn(s, cfg, bool(held.get(k)))}
    if new:
        x["guests"] = new
    else:
        x.pop("guests", None)


# --- the guard and the gates ------------------------------------------------------------------------

def _most(x: dict):
    v = _l(_d(x).get("most"))
    return v if len(v) == 2 and all(_int(i) is not None for i in v) else None


def guard(s: dict, cfg, adults, least: int, memory=None) -> int:
    """The least soldiers while visitors walk in and out: `least`, one more for every dozen of them, six at most and
    never past one adult in eight. By the most seen this season: nobody is drafted and sent home as guests come and go."""
    try:
        if not on(cfg) or not _served(s):
            return least
        most = _most(_d(_d(getattr(memory, "ext", None)).get("taverns")))
        v = max(counts(s)["visitors"] or 0, most[0] if most else 0)
        if not v:
            return least
        more = least + v // max(1, int(_opt(cfg, "taverns_guests_a_guard")))
        return max(least, min(more, int(_opt(cfg, "taverns_guard_max")), int(adults) // 8))
    except Exception:  # noqa: BLE001
        return least


def quiet_gate(cfg, visitors: int) -> int:
    """Visitors shut out who count as a reason to open the gates early after an enemy hid: none (the owner: never a
    reason to keep a gate open for the enemy). Citizens shut out count as before."""
    return 0 if on(cfg) else visitors
