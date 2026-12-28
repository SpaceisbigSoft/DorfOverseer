"""(0.119 x-yearone) In a fort's first year rooms and goods to sell come before the metal level.

The Deep mine of 27 Dec 2026 (scn-20261227163719-99de) asked for wood furnace, smelter and forge on day 70 with seven dwarves (198 tiles, rule
`industry`). Its miners were still at it in Moonstone; five of twelve had no room when the first autumn caravan left with word of 8,300 of wealth
(13,000 to 16,000 elsewhere), and no wave came for a year. The owner, 27 Dec: rooms and trade goods first, the metal level after them.

Held back while it waits: a smelter or a forge in any workshops level (the level's other shops go on), one put on free floor, and the vein mined
for bars (rule `ore`). And, while beds are short and bedrooms are being dug or furnished, a storage level nobody presses for
(`metal_later_storage_on`): on the model its 330 tiles took the place and the miners the metal level had left to the rooms, and a Merchant
city's first hospital came 80 days later. The metal level begins, for good, with the first of:
  * a bed and a room for everyone there, a craftsdwarf's shop and `metal_later_goods` goods in store, for `metal_later_ready_days`
    (they count as there until they fall under `metal_later_goods_keep`, or somebody has no bed);
  * the first autumn caravan from home has left;
  * `metal_later_latest_day` of the year (1 Timber), the fort's second year, or more than `metal_later_people` dwarves: it can never wait longer;
  * a smelter or forge stands or is on its way (an older save, a mood's).
It does not wait at all in a fort of soldiers (Militarism `metal_later_militarism` and more: a War-hold's forge took 440 days as it was), nor
in and for `metal_later_open_days` after: a siege, a great beast, an enemy in reach for two days; soldiers with no weapon and none spare; a strange mood that waits for a bar; no pick or no axe a worker can use. A strange mood's shop is never held, nor a wood furnace asked for by itself (charcoal, ash).
A fort that doesn't trade (Trade -50 and less) waits for its rooms alone.

memory.ext["firstyear"]["metal"]: {"wait": why it waits now, "open": why it began, "ready", "enemy", "danger", "caravan": ticks}, written in note()
only. Off (`metal_later_on`): as 0.118."""

from __future__ import annotations

from digest import _d, _l
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

CONFIG = {
    "metal_later_on": True,
    "metal_later_goods": 30,             # goods in store (as trade_first_goods, what the fort makes for its first caravan)...
    "metal_later_goods_keep": 20,        # ...and still enough while the days below run
    "metal_later_ready_days": 3,
    "metal_later_latest_day": 224,       # of the year: 1 Timber. The home caravans of 27 Dec left on days 204 to 220
    "metal_later_enemy_days": 2,         # an enemy in reach so long is a danger (a thief, a wild beast is gone by then)
    "metal_later_open_days": 14,         # a danger, or soldiers unarmed: the metal level is free so long after it
    "metal_later_militarism": 100,
    "metal_later_storage_on": True,      # meanwhile a storage level lets the bedrooms under way go first, too
    "metal_later_people": 30,            # more dwarves than this: no new fort, whatever its book says
}
PLANNER_CONFIG.update({k: v for k, v in CONFIG.items() if k not in PLANNER_CONFIG})
METAL = {"Smelter", "MetalsmithsForge", "MagmaSmelter", "MagmaForge"}
AUTUMN = 168                             # day of the year


# kept local: this module's own CONFIG is the default
def _c(cfg, k: str):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def _read(s: dict, *names) -> bool:
    return not set(names) & set(_d(s.get("_errors"))) and all(isinstance(s.get(n), dict) and "error" not in s[n] for n in names)


def _book(memory) -> dict:
    return _d(_d(_d(getattr(memory, "ext", None)).get("firstyear")).get("metal"))


def waits(s: dict, memory, cfg) -> str:
    """Why the metal level waits, in words; "" when it may begin. (Read only: note() decides, once a cycle. A word of its that is older
    than three days counts for nothing: should note() ever fail, nothing waits on its last word for ever.)"""
    m = _book(memory)
    if not m.get("wait") or _c(cfg, "metal_later_on") is not True or _d(cfg).get("firstyear_on") is False:
        return ""
    at = _int(m.get("at"))
    return str(m["wait"]) if at is not None and 0 <= abs_tick(s) - at <= 3 * TICKS_PER_DAY else ""


# --- what lets it begin ---------------------------------------------------------------------

def _begun(s: dict) -> bool:
    from planner_capacity import coming, has
    b = _d(s.get("buildings"))
    return any(has(b, w) or coming(s, w) for w in ("Smelter", "MetalsmithsForge"))


def lacks(s: dict, memory, cfg, goods_line: int) -> list | None:
    """What is still missing of rooms and goods, in words; None: not read."""
    if not _read(s, "buildings", "dwarves"):
        return None
    from planner_capacity import standing
    from planner_trade_terms import _shut, kept_cups
    out, b, n = [], _d(s.get("buildings")), _int(_d(s.get("dwarves")).get("total")) or 0
    beds, none = _int(_d(b.get("other")).get("Bed")) or 0, _int(_d(s.get("homes")).get("adults_roomless")) or 0
    if n < 1 or beds < n:
        out.append(f"{beds} beds for {n} dwarves")
    elif none:
        out.append(f"{none} without a room")
    if not _shut(s, memory):
        t = _d(s.get("trade"))
        goods = max(0, (_int(t.get("goods")) or 0) - kept_cups(s, cfg)) + (_int(t.get("at_depot")) or 0)
        if not standing(b, "Craftsdwarfs"):
            out.append("no craftsdwarf's shop")
        elif goods < goods_line:
            out.append(f"{goods} of {goods_line} goods to sell")
    return out


def _caravan_left(s: dict, m: dict, now: int, day: int) -> bool:
    t = _d(s.get("trade"))
    if day < AUTUMN or not _read(s, "trade"):
        return False
    home = t.get("home_caravan")
    if home not in ("here", "gone"):                # (unread, or an older bridge: any caravan of the autumn is the one from home)
        if not isinstance(t.get("caravans"), list):
            return False
        home = "here" if t["caravans"] else "gone"
    if home == "here":
        m["caravan"] = now
    return home == "gone" and "caravan" in m


def _pressing(s: dict, cfg, m: dict, now: int) -> str:
    """What makes metal urgent now: a danger, soldiers with empty hands, no tools."""
    around = _d(s.get("others_on_map")) if _read(s, "others_on_map") else {}
    foes = [t for t in _l(around.get("threats")) if isinstance(t, dict)]
    if any(t.get("invader") or t.get("great_danger") for t in foes):
        return "a siege or a great beast is about"
    # (the alarm by itself is no word for it: a deer had it raised for four days in the War-hold of 27 Dec, day 140 and 189)
    if (_int(around.get("threats_that_can_reach_dwarves")) or 0) > 0:
        if now - m.setdefault("enemy", now) >= int(_c(cfg, "metal_later_enemy_days")) * TICKS_PER_DAY:
            return "an enemy is in reach"
    elif around:
        m.pop("enemy", None)
    if _read(s, "military"):
        g = _d(s["military"].get("gear"))
        duty, armed, spare = (_int(v) for v in (g.get("on_duty"), g.get("armed"), _d(g.get("spare")).get("weapons")))
        if "error" not in g and None not in (duty, armed, spare):
            # (0.119c) all of them off duty: the places DF gave no weapon count, crossbows apart (a bowyer makes those)
            bare = duty - armed if duty else (_int(g.get("weapon_gaps")) or 0) - (_int(g.get("weapon_gaps_ranged")) or 0)
            if bare > spare:
                return f"{bare} soldiers have no weapon"
    lb, axes = _d(s.get("labor")), _d(_d(s.get("wood")).get("axes")) if _read(s, "wood") else {}
    # (0.119c) a mood that wants a bar goes mad in weeks: its own rule places the smelter only once ore lies in store
    from planner_moods import mood_kind
    if _read(s, "moods") and any(isinstance(x, dict) and mood_kind(x) == "bar" for m_ in _l(s["moods"].get("list")) if isinstance(m_, dict) and m_.get("craft")
                                 for x in _l(m_.get("missing"))):
        return "a strange mood waits for a bar"
    # (0.119c) one in a soldier's hands or built into a trap digs no bedroom, and an axe nobody can walk to fells no tree
    if _read(s, "labor") and _int(lb.get("picks")) == 0:
        return "no pick is left for a miner"
    left = _int(axes.get("all"))
    return "no axe is left" if left is not None and not axes.get("unread") and left <= (_int(axes.get("far")) or 0) else ""


def _may_begin(s: dict, memory, cfg, m: dict, now: int, day: int) -> tuple[str, bool]:
    """(why it need not wait or "", is that for good)."""
    from planner_core import _traits
    from planner_gates import fort_years
    if fort_years(s, memory) or (_int(_d(s.get("dwarves")).get("total")) or 0) > int(_c(cfg, "metal_later_people")):
        return "this is no new fort", True          # (fort_years None: the AI's first look at it)
    if day >= int(_c(cfg, "metal_later_latest_day")):
        return "it has waited long enough", True
    if _read(s, "buildings", "projects") and _begun(s):
        return "it is begun already", True
    if _caravan_left(s, m, now, day):
        return "the first autumn caravan has left", True
    lack = lacks(s, memory, cfg, int(_c(cfg, "metal_later_goods_keep" if "ready" in m else "metal_later_goods")))
    if lack == []:
        if now - m.setdefault("ready", now) >= int(_c(cfg, "metal_later_ready_days")) * TICKS_PER_DAY:
            return "everybody has a room and there are goods to sell", True
    elif lack:
        m.pop("ready", None)
    traits = _d(_traits(s)) if isinstance(s.get("settings"), dict) else {}
    if (traits.get("militarism") or 0) >= int(_c(cfg, "metal_later_militarism")):
        return "a fort of soldiers has its forge early", False
    pressing = _pressing(s, cfg, m, now)
    if pressing:
        m["danger"] = now
        return pressing, False
    if "danger" in m and now - m["danger"] < int(_c(cfg, "metal_later_open_days")) * TICKS_PER_DAY:
        return "a danger, or a want of weapons or tools, was there of late", False
    return "", False


def note(s: dict, memory, cfg: dict) -> list:
    """(note_cycle) Does the metal level wait? The one place that decides it."""
    if memory is None or _c(cfg, "metal_later_on") is not True:
        return []
    now, day = abs_tick(s), _int(_d(s.get("date")).get("tick"))
    if day is None:
        return []
    book = memory.ext.setdefault("firstyear", {})
    m = book.get("metal") if isinstance(book.get("metal"), dict) else {}
    if any((_int(m.get(k)) or 0) > now for k in ("ready", "enemy", "danger", "caravan", "at")):      # (an older save loaded)
        m = {}
    book["metal"] = m
    if m.get("open"):
        return []
    day //= TICKS_PER_DAY
    held = m.pop("wait", None)
    m["at"] = now
    why, for_good = _may_begin(s, memory, cfg, m, now, day)
    if why:
        if for_good:
            book["metal"] = {"open": why, "at": now}
        return [f"smelter and forge may begin: {why}"] if held else []
    lack = lacks(s, memory, cfg, int(_c(cfg, "metal_later_goods"))) or ["a few days more"]
    from planner_trade_terms import _shut
    first = "rooms" if _shut(s, memory) else "rooms and goods to sell"
    m["wait"] = f"{first} come first this year ({', '.join(lack)}), until the autumn caravan has left or 1 Timber"
    return []


# --- the filter over every rule's proposals -----------------------------------------------------

def sweep(s: dict, memory, cfg: dict, proposals: list, notes: list) -> None:
    """Smelter and forge out of the levels asked for, and the vein that would feed them."""
    why = waits(s, memory, cfg)
    if not why:
        return
    from planner_firstyear import _beds_wait
    out, beds = [], _c(cfg, "metal_later_storage_on") is True and _beds_wait(s, cfg)
    for p in list(proposals):
        a, kind = p.action, p.action.get("type")
        if beds and kind == "start_project" and a.get("kind") == "storage" and not a.get("urgent"):
            proposals.remove(p)
            notes.append("a storage level waits for the bedrooms under way: fewer beds than dwarves")
            continue
        if p.rule == "mood" or a.get("mood"):
            continue
        if kind == "start_project" and a.get("kind") == "workshops" and METAL & {x for x in _l(a.get("shops")) if isinstance(x, str)}:
            off = METAL | {"WoodFurnace"}           # (asked for with them, it is there for them)
            left = [x for x in a["shops"] if x not in off]
            out += [x for x in a["shops"] if x in off]
            if left:
                p.action = dict(a, shops=left)
                p.reason += " (its smelter and forge wait: rooms and goods to sell first)"
            else:
                proposals.remove(p)
        elif kind == "place_mood_shop" and a.get("kind") in METAL:
            out.append(a["kind"])
            proposals.remove(p)
        elif kind == "mine_ore" and p.rule == "ore" and a.get("metal") != "GEM":
            out.append("the ore vein")
            proposals.remove(p)
    if out and not any(str(n).startswith("the metal level waits") for n in notes):
        notes.append(f"the metal level waits: {why}")
