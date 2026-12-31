"""Budget new levels against the fort's digging and building work."""

import json
from math import ceil, sqrt

from digest import _d, _l
from planner_core import Proposal, TICKS_PER_DAY, abs_tick, young_fort
from planner_core_base import stamp_tick


CONFIG = {
    "dig_budget_on": True,
    "dig_budget_pace": 4.5,  # Guess in tiles per digger-day before hauling.
    "dig_budget_days": 28,
    "dig_budget_over": 1.25,
    "dig_budget_under": 0.85,
    "dig_budget_hold_days": 5,
    "dig_budget_most_days": 56,
    "dig_budget_rest_days": 28,
    "dig_budget_piece_days": 0.7,  # Guess for making, carrying and placing a piece.
    "dig_budget_haul_days": 0.05,  # Guess per tile, including the return trip.
    "dig_budget_hands": 0.35,  # Guess at the share of civilians free for this work.
    "dig_budget_bay_on": True,
    "dig_budget_bay_min": 4,
    "dig_budget_spare": 0.05,
    "dig_budget_spare_growth": 0.10,
}

_ESSENTIAL_KINDS = (
    "hospital", "jail", "barracks", "archery", "well", "farms", "cistern", "way_in", "were_cells", "landmark",
)
_ESSENTIAL_SHOPS = ("Still", "Kitchen", "Carpenters", "Masons", "Fishery", "Butchers", "Smelter", "MetalsmithsForge")
_MEMORY_BYTES = 4000


def _setting(cfg, name):
    key = "dig_budget_" + name
    return cfg.get(key, CONFIG[key])


def _record(value):
    record = _d(value)
    return {} if "error" in record else record


def _section(s, name):
    if name in _d(s.get("_errors")):
        return {}
    return _record(s.get(name))


def _projects(s):
    return [_record(project) for project in _l(_section(s, "projects").get("open"))]


# (0.120) kept local: whole floats count, none below 0
def _whole(value, default=0):
    if type(value) is int or isinstance(value, float) and value.is_integer():
        if value >= 0:
            return int(value)
    return default


def _suite_rooms(action):
    return _whole(action.get("rooms")) or _whole(action.get("suites")) or 1


def size_of(action):
    action = _d(action)
    kind = action.get("kind")

    # Tile and furniture counts are guesses from the level dimensions.
    if kind == "bedrooms":
        rooms = _whole(action.get("rooms"))
        if action.get("dormitory"):
            return rooms * 4 + 20, rooms
        room_size = _whole(action.get("room_size")) or 3
        return rooms * (room_size ** 2 + 1 + 6), rooms * 3
    if kind == "suites":
        rooms = _suite_rooms(action)
        return rooms * 60, rooms * 8
    if kind == "dining":
        tables = _whole(action.get("tables"))
        return tables * 5 + 25, tables * 2
    if kind == "storage":
        piles = len(_l(action.get("piles"))) or 1
        room_size = _whole(action.get("room_size")) or 5
        return piles * (room_size ** 2 + 8), 0
    if kind == "workshops":
        shops = len(_l(action.get("shops")))
        return (shops or 1) * 18, shops
    if kind == "tombs":
        coffins = _whole(action.get("coffins")) or 8
        return coffins * 5, coffins
    if kind == "farms":
        return _whole(action.get("plots")) * 12, 0
    size = _whole(action.get("size")) or 11
    return min(size ** 2, 700), 12


def _own(memory):
    return _d(memory.ext.get("dig_budget")) if memory is not None else {}


def _clean(memory):
    """This module's part of the memory, whatever an older save holds of it."""
    own = memory.ext["dig_budget"] = _d(memory.ext.get("dig_budget"))
    own["held"] = {k: v for k, v in _d(own.get("held")).items() if type(_d(v).get("since")) is int and type(_d(v).get("last")) is int}
    own["rest"] = {k: v for k, v in _d(own.get("rest")).items() if type(v) is int}
    own["pops"] = [r for r in _l(own.get("pops")) if isinstance(r, list) and len(r) == 2 and all(type(x) is int for x in r)]
    seen = _d(own.get("seen"))
    if type(seen.get("t")) is not int or not all(type(v) is int for v in _d(seen.get("dug")).values()) or not isinstance(seen.get("dug"), dict):
        own.pop("seen", None)
    for key, kinds in (("pace", (int, float)), ("first", (int,))):
        if key in own and type(own[key]) not in kinds:
            del own[key]
    return own


def _json_size(value):
    return len(json.dumps(value, ensure_ascii=True))


def _fit_entry(mapping, key, value, used):
    # Braces become a comma and space once the mapping has an entry.
    extra = _json_size({key: value}) - (0 if mapping else 2)
    if used + extra >= _MEMORY_BYTES:
        return used
    mapping[key] = value
    return used + extra


def _trim_memory(own):
    held = _d(own.get("held"))
    rest = _d(own.get("rest"))
    entries = [(entry["last"], held, kind, entry) for kind, entry in held.items()]
    entries.extend((until, rest, kind, until) for kind, until in rest.items())
    entries.sort(key=lambda entry: entry[0], reverse=True)
    for _, mapping, kind, _ in entries[20:]:
        del mapping[kind]
    if _json_size(own) < _MEMORY_BYTES:
        return

    # Keep hold and rest history ahead of per-project pace samples.
    own.pop("still", None)
    seen = _d(own.get("seen"))
    dug = _d(seen.get("dug"))
    if dug:
        seen["dug"] = {}
    held.clear()
    rest.clear()
    used = _json_size(own)
    if used >= _MEMORY_BYTES:
        own.clear()
        return
    for _, mapping, kind, value in entries[:20]:
        used = _fit_entry(mapping, kind, value, used)
    for project_id, count in dug.items():
        used = _fit_entry(seen["dug"], project_id, count, used)


def note_pace(s, memory, cfg):
    if memory is None:
        return
    now = stamp_tick(_section(s, "date"))
    if now is None:
        return
    own = _clean(memory)
    own.setdefault("first", now)

    pops = [row for row in own.get("pops", []) if row[0] <= now]
    total = _section(s, "dwarves").get("total")
    if type(total) is int and (not pops or now - pops[-1][0] >= 14 * TICKS_PER_DAY):
        pops.append([now, total])
    own["pops"] = pops[-8:]

    seen = own.get("seen")
    elapsed = now - seen["t"] if seen is not None else -1
    if elapsed < 0 or elapsed >= TICKS_PER_DAY:
        dug = {}
        for project in _projects(s):
            count = _record(project.get("dig")).get("dug")
            if project.get("phase") == "dig" and "id" in project and type(count) is int:
                dug[str(project["id"])] = count
        miners = _section(s, "labor").get("miners")
        if TICKS_PER_DAY <= elapsed <= 14 * TICKS_PER_DAY and type(miners) is int and miners > 0:
            previous = seen["dug"]
            tiles = sum(count - previous[key] for key, count in dug.items() if key in previous)
            if tiles > 0:
                rate = min(20.0, max(0.5, tiles / (miners * (elapsed / TICKS_PER_DAY))))
                old = own.get("pace") or _setting(cfg, "pace")
                own["pace"] = 0.8 * old + 0.2 * rate
        own["seen"] = {"t": now, "dug": dug}
    _note_still(s, own, now)
    _trim_memory(own)


def _left(project):
    """[tiles still to dig, pieces still to place] of an open level."""
    tiles = 0
    if project.get("phase") == "dig":
        dig = _record(project.get("dig"))
        tiles = max(0, _whole(dig.get("total")) - _whole(dig.get("dug")))
    waiting = _record(_record(project.get("furnish")).get("waiting"))
    return [tiles, sum(_whole(count) for count in waiting.values())]


def _note_still(s, own, now):
    """Since when nothing has moved on each open level: one that stands still for good is no work the fort is doing."""
    old = _d(own.get("still"))
    own["still"] = still = {}
    for project in _projects(s)[:40]:
        if "id" not in project:
            continue
        key, left = str(project["id"]), _left(project)
        row = old.get(key)
        same = isinstance(row, list) and len(row) == 3 and row[:2] == left and type(row[2]) is int and row[2] <= now
        still[key] = row if same else [*left, now]


def pace(memory, cfg):
    measured = _own(memory).get("pace")
    return _setting(cfg, "pace") if type(measured) not in (int, float) else min(12.0, max(1.5, measured))


def _hand_work(tiles, pieces, cfg):
    return pieces * _setting(cfg, "piece_days") + tiles * _setting(cfg, "haul_days")


def budget(s, memory, cfg):
    if memory is None or "projects" in _d(s.get("_errors")) or "error" in _d(s.get("projects")):
        return None
    labor = _section(s, "labor")
    miners, adults = labor.get("miners"), labor.get("adults")
    if type(miners) is not int or type(adults) is not int or miners < 1:
        return None

    days = _setting(cfg, "days")
    now, still = stamp_tick(_section(s, "date")), _d(_own(memory).get("still"))
    dig_tiles = pieces = stuck = 0
    for project in _projects(s):
        tiles, waiting = _left(project)
        row = still.get(str(project.get("id")))
        if now is not None and isinstance(row, list) and len(row) == 3 and row[:2] == [tiles, waiting] \
                and type(row[2]) is int and now - row[2] >= days * TICKS_PER_DAY:
            stuck += tiles
            continue
        dig_tiles += tiles
        pieces += waiting
    dig_open = max(_whole(labor.get("dig")) - stuck, dig_tiles)
    return {
        "dig_room": miners * pace(memory, cfg) * days,
        "dig_open": dig_open,
        "hand_room": adults * _setting(cfg, "hands") * days,
        "hand_open": _hand_work(dig_open, pieces, cfg),
    }


def load(b, tiles, pieces, cfg):
    return max(
        (b["dig_open"] + tiles) / max(1, b["dig_room"]),
        (b["hand_open"] + _hand_work(tiles, pieces, cfg)) / max(1, b["hand_room"]),
    )


def full(s, memory, cfg, tiles: int) -> bool:
    """(0.120 w2) Would this many more tiles be over the budget? False with the budget off or without its figures."""
    cfg = {**CONFIG, **_d(cfg)}
    if cfg["dig_budget_on"] is False:
        return False
    b = budget(s, memory, cfg)
    return b is not None and load(b, tiles, 0, cfg) > cfg["dig_budget_over"]


def _rooms_short(wanted, free, waiting):
    return wanted - free - waiting


def essential(p: Proposal, s, cfg):
    action = _d(p.action)
    kind = action.get("kind")
    if action.get("urgent") is True:
        return "urgent"
    need = action.get("need")
    if isinstance(need, str) and need:
        return "a need"
    if action.get("ruler") is True:
        return "the ruler's"
    if p.priority <= 3:
        return "first in line"
    if kind in _ESSENTIAL_KINDS:
        return kind

    buildings = _section(s, "buildings")
    if kind == "workshops":
        workshops = _record(buildings.get("workshops"))
        for shop in _l(action.get("shops")):
            if shop in _ESSENTIAL_SHOPS and not _whole(workshops.get(shop)):
                return shop
    if kind == "bedrooms":
        from planner_cells import housing_beds

        homes = _section(s, "homes")
        shortage = _rooms_short(
            _whole(homes.get("rooms_wanted")), _whole(homes.get("free_bedrooms")), _whole(homes.get("free_waiting")),
        )
        beds = housing_beds(s, _whole(_record(buildings.get("other")).get("Bed")), cfg)
        if shortage > 0 or beds < _whole(_section(s, "dwarves").get("total")):
            return "dwarves without a bed"
    if kind == "dining" and not _whole(_record(buildings.get("zones")).get("DiningHall")):
        return "the first dining hall"
    if kind == "storage" and not _whole(buildings.get("stockpiles")):
        return "the first stores"
    if kind == "tombs":
        dead = _section(s, "dead")
        if _whole(dead.get("unburied")) > _whole(dead.get("free_tombs")):
            return "the unburied"
    try:
        if young_fort(s, cfg):
            return "a young fort"
    except Exception:
        pass
    return None


def smaller(action, room):
    action = _d(action)
    if not 0 < room < 1:
        return None
    kind = action.get("kind")
    items = None
    if kind == "bedrooms":
        field, count, least = "rooms", _whole(action.get("rooms")), 4
    elif kind == "suites":
        field, count, least = "rooms", _suite_rooms(action), 1
    elif kind == "dining":
        field, count, least = "tables", _whole(action.get("tables")), 4
    elif kind in ("storage", "workshops"):
        field = "piles" if kind == "storage" else "shops"
        items = _l(action.get(field))
        count, least = len(items), 1
    elif kind == "tombs":
        field, count, least = "coffins", _whole(action.get("coffins")) or 8, 4
    elif kind == "farms":
        return None
    else:
        field, count, least = "size", _whole(action.get("size")) or 11, 7

    fits = count * (sqrt(room) if field == "size" else room)
    if least > 1.5 * fits:
        return None
    stage = max(least, int(fits))
    if field == "size" and count % 2 and not stage % 2:
        stage -= 1
    if stage >= count:
        return None
    return dict(action, **{field: items[:stage] if items is not None else stage})


def bay(action, s, memory, cfg, traits):
    action = _d(action)
    if action.get("kind") != "bedrooms" or action.get("dormitory") or not _setting(cfg, "bay_on"):
        return None
    homes = _section(s, "homes")
    wanted, free, waiting = (homes.get(key) for key in ("rooms_wanted", "free_bedrooms", "free_waiting"))
    from planner_cells import housing_beds

    beds = housing_beds(s, _record(_section(s, "buildings").get("other")).get("Bed"), cfg)
    total = _section(s, "dwarves").get("total")
    if any(type(count) is not int for count in (wanted, free, waiting, beds, total)):
        return None

    now = stamp_tick(_section(s, "date"))
    arrivals = 0
    if now is not None:
        cutoff = now - 84 * TICKS_PER_DAY
        for tick, population in _own(memory).get("pops", []):
            if cutoff <= tick <= now:
                arrivals = max(0, total - population)
                break

    demand = max(_rooms_short(wanted, free, waiting), total - beds, 0) + arrivals
    growth = max(0, _whole(_d(traits).get("growth")))
    spare = ceil(total * (_setting(cfg, "spare") + _setting(cfg, "spare_growth") * growth / 100))
    rooms = max(_setting(cfg, "bay_min"), demand + spare)
    if rooms < _whole(action.get("rooms")):
        return dict(action, rooms=rooms)
    return None


def _first_year(s, own, now):
    first = own.get("first")
    total = _section(s, "dwarves").get("total")
    if first is not None and 0 <= now - first < 336 * TICKS_PER_DAY and type(total) is int and total < 40:
        return "the first year"
    return None


def _room(b, tiles, pieces, cfg):
    share = 1.0
    for capacity, opened, added in (
        (b["dig_room"], b["dig_open"], tiles),
        (b["hand_room"], b["hand_open"], _hand_work(tiles, pieces, cfg)),
    ):
        free = max(1, capacity) - opened
        if free < 0:
            return 0.0
        if added > 0:
            share = min(share, free / added)
    return share


def _stage(p, b, tiles, pieces, cfg):
    action = smaller(p.action, _room(b, tiles, pieces, cfg))
    if action is None or load(b, *size_of(action), cfg) > 1.0:
        return False
    p.action = action
    p.reason += " (a smaller stage first: the diggers and hands have no more room)"
    return True


def _admit(p, kind, b, now, own, memory, cfg):
    held, rest = own["held"], own["rest"]
    if now < rest.get(kind, now):
        return True, None

    tiles, pieces = size_of(p.action)
    pressure = load(b, tiles, pieces, cfg)
    entry = held.get(kind)
    if entry is None:
        if pressure <= _setting(cfg, "over") or _stage(p, b, tiles, pieces, cfg):
            return True, None
        held[kind] = {"since": now, "last": now}
    else:
        waited = now - entry["since"]
        if waited >= _setting(cfg, "hold_days") * TICKS_PER_DAY:
            if pressure < _setting(cfg, "under"):
                del held[kind]
                return True, None
            if waited >= _setting(cfg, "most_days") * TICKS_PER_DAY:
                del held[kind]
                rest[kind] = now + _setting(cfg, "rest_days") * TICKS_PER_DAY
                return True, f"the budget let the {kind} level go after {waited // TICKS_PER_DAY} days"
            if _stage(p, b, tiles, pieces, cfg):
                del held[kind]
                return True, None

    days = _setting(cfg, "days")
    return False, (
        f"the {kind} level waits: work for {pressure * days:.0f} days is planned into {days} "
        f"(digging {pace(memory, cfg):.1f} tiles a digger a day)"
    )


def rule(s, memory, cfg, traits, proposals, notes):
    if memory is None or not _setting(cfg, "on"):
        return
    own = _clean(memory)
    held, rest = own["held"], own["rest"]
    now = abs_tick(s) if stamp_tick(_section(s, "date")) is not None else None
    if now is not None:
        for kind, entry in list(held.items()):
            if entry["since"] > now:
                del held[kind]
        for kind, until in list(rest.items()):
            if until <= now:
                del rest[kind]

    b = budget(s, memory, cfg)
    kept = []
    noted = set()
    for p in proposals:
        action = _d(p.action)
        kind = action.get("kind")
        if action.get("type") != "start_project" or action.get("dry_run") or not isinstance(kind, str) or not kind:
            kept.append(p)
            continue

        # the first migrants come in waves nobody can foresee: no bay in the first year
        if action.get("urgent") is not True and not (now is not None and _first_year(s, own, now)):
            reduced = bay(action, s, memory, cfg, traits)
            if reduced is not None:
                p.action = reduced
                p.reason += f" ({reduced['rooms']} rooms now: a bay for those who need one, not a street)"

        if now is not None and kind in held:
            held[kind]["last"] = now
        allowed = True
        if b is not None and now is not None and not essential(p, s, cfg) and not _first_year(s, own, now):
            allowed, note = _admit(p, kind, b, now, own, memory, cfg)
            if note is not None and kind not in noted:
                notes.append(note)
                noted.add(kind)
        if allowed:
            kept.append(p)
            if b is not None:
                tiles, pieces = size_of(p.action)
                b["dig_open"] += tiles
                b["hand_open"] += _hand_work(tiles, pieces, cfg)
    proposals[:] = kept

    if now is not None:
        for kind, entry in list(held.items()):
            if now - entry["last"] >= 28 * TICKS_PER_DAY:
                del held[kind]
    _trim_memory(own)
