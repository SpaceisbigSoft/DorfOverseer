"""Count the bench's furniture and supplies on one side of a bridge."""
from __future__ import annotations

_BUILDINGS = {"Bed": "beds", "Chair": "seats", "Well": "wells", "FarmPlot": "field"}
_ROOMS = {"temple": "prayer", "hospital": "hospital"}
_FOOD = ("prepared_meals", "meat", "fish", "plants", "cheese")
_GOODS = ("beds", "seats", "wells", "field", "prayer", "hospital", "food", "drink")


def goods(marks, stocks, has, at=None):
    """Count marks by their middle and divide supplies by stockpile area."""
    result = dict.fromkeys(_GOODS, 0)
    total_area = side_area = 0
    for mark in marks:
        kind = mark["kind"]
        x, y, z = mark["x1"], mark["y1"], mark["z"]
        on_side = has((x + mark["x2"]) // 2, (y + mark["y2"]) // 2, z)       # (its middle: a room's corners may be rock)
        if kind == "Stockpile":
            area = (mark["x2"] - x + 1) * (mark["y2"] - y + 1)
            total_area += area
            if on_side:
                side_area += area
        elif on_side:
            key = _ROOMS.get(mark.get("room")) if kind == "Room" else _BUILDINGS.get(kind)
            if key is not None:
                result[key] += 1

    supplies = {"food": sum(stocks.get(key, 0) for key in _FOOD), "drink": stocks.get("drink", 0)}
    if side_area:
        for key, amount in supplies.items():
            if amount > 0:
                result[key] = max(1, amount * side_area // total_area)
    elif total_area == 0 and at is not None and has(*at):
        result.update(supplies)
    return result


def _marks(fort):
    seen = set()
    for mark in fort.furniture:
        key = mark["kind"], mark["x1"], mark["y1"], mark["z"]
        if key not in seen:
            seen.add(key)
            yield mark

    for building in fort.E.W.buildings.values():
        kind, x, y, z = building.kind_, building.x1, building.y1, building.z
        key = kind, x, y, z
        if key not in seen:
            seen.add(key)
            yield {"kind": kind, "x1": x, "y1": y, "x2": building.x2, "y2": building.y2, "z": z}


def _position(unit):
    pos = unit.pos
    return pos.x, pos.y, pos.z


def join(fort):
    """Install both count hooks once and read current fort data on each call."""
    if getattr(fort, "_goods", False):
        return
    E = fort.E

    def count(side, *, inner):
        has = side.has
        units = iter(E.W.units.values())
        first = next(units, None)
        at = _position(first) if first is not None else None
        row = goods(_marks(fort), fort.w["stocks"], has, at)
        if inner:
            folk = int(at is not None and bool(has(*at)))
            folk += sum(bool(has(*_position(unit))) for unit in units)
            row = {"beds": row["beds"], "food": row["food"], "drink": row["drink"] + 20 * row["wells"], "folk": folk}
        return E.lua.table_from(row)

    try:
        E.mod("ai-inner-game").GAME.count = lambda side: count(side, inner=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        E.mod("ai-core").GAME.count = lambda side: count(side, inner=False)
    except Exception:  # noqa: BLE001
        pass
    fort._goods = True
