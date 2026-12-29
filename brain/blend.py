"""Share a fort's choices among its types so a mixed fort keeps its character."""

from __future__ import annotations

from util import as_dict, as_list, is_int, num_or_none


def _number(value):
    number = num_or_none(value)
    if number is None:
        return None
    try:
        number = float(number)
    except OverflowError:
        return None
    return number if abs(number) < float("inf") else None


def _vector(data):
    return {
        name: number
        for name, value in as_dict(data).items()
        if isinstance(name, str) and (number := _number(value))
    }


def _dot(left, right):
    return sum(value * right.get(name, 0) for name, value in left.items())


def _fit(target, vectors):
    gram = [[_dot(left, right) for right in vectors] for left in vectors]
    projections = [_dot(vector, target) for vector in vectors]
    weights = [0.0] * len(vectors)
    for _ in range(2000):
        change = 0.0
        for i, row in enumerate(gram):
            if row[i] == 0:
                continue
            other = sum(dot * weights[j] for j, dot in enumerate(row) if j != i)
            weight = max(0.0, (projections[i] - other) / row[i])
            change = max(change, abs(weight - weights[i]))
            weights[i] = weight
        if change < 1e-9:
            break
    return weights


def parts(sliders, types, least=0.15, most=3) -> list[tuple[str, float]]:
    least = _number(least)
    if least is None:
        least = 0.15
    most = most if is_int(most) else 3
    target = _vector(sliders)
    if not target or most <= 0:
        return []

    profiles = [
        (name, vector)
        for name, data in as_dict(types).items()
        if isinstance(name, str) and (vector := _vector(data))
    ]
    weights = _fit(target, [vector for _, vector in profiles])
    total = sum(weights)
    if not 0 < total < float("inf"):
        return []

    shares = [(name, weight / total) for (name, _), weight in zip(profiles, weights)]
    kept = [entry for entry in shares if entry[1] >= least]
    # Treat differences below the fit's precision as ties.
    kept.sort(key=lambda entry: round(entry[1], 8), reverse=True)
    kept = kept[:most]
    if not kept:
        return []

    total = sum(share for _, share in kept)
    units = [round(share / total * 10_000) for _, share in kept]
    units[0] += 10_000 - sum(units)
    return [(name, unit / 10_000) for (name, _), unit in zip(kept, units)]


def strength(sliders, types) -> float:
    vector = _vector(sliders)
    return round(min(1.0, _dot(vector, vector) ** 0.5 / 200), 4)


def _entries(parts):
    entries = []
    for row in as_list(parts):
        if isinstance(row, (tuple, list)) and len(row) == 2:
            name, value = row
            share = _number(value)
            if isinstance(name, str) and share is not None and 0 <= share <= 1:
                entries.append((name, share))
    return entries


def _schedule(entries):
    shares = [share for _, share in entries]
    units = [round(share * 10_000) for share in shares]
    # Use integer scores for four-place shares so ties stay exact.
    if all(unit / 10_000 == share for unit, share in zip(units, shares)):
        return units, 10_000
    return shares, 1


def _winner(eligible, weights, scale, counts, step):
    return max(eligible, key=lambda i: (weights[i] * step - counts[i] * scale, weights[i]))


def assign(items, parts, own=None, start=0) -> dict:
    entries = _entries(parts)
    if not entries:
        return {}

    result = {}
    for item in as_list(items):
        if item is not None:
            try:
                result[item] = None
            except TypeError:
                continue

    own = as_dict(own)
    owned_items = [as_list(own.get(name)) for name, _ in entries]
    indices = range(len(entries))
    counts = [0] * len(entries)
    remaining = []
    for item in result:
        owners = [i for i in indices if item in owned_items[i]]
        if len(owners) == 1:
            i = owners[0]
            result[item] = entries[i][0]
            counts[i] += 1
        else:
            remaining.append(item)

    if remaining:
        offset = start % len(remaining) if is_int(start) else 0
        weights, scale = _schedule(entries)
        next_step = len(result) - len(remaining) + 1
        for step, item in enumerate(remaining[offset:] + remaining[:offset], next_step):
            i = _winner(indices, weights, scale, counts, step)
            result[item] = entries[i][0]
            counts[i] += 1
    return result


def turn(n, parts) -> str | None:
    entries = _entries(parts)
    if not entries or not is_int(n) or n < 0:
        return None
    if len(entries) == 1:
        return entries[0][0]

    weights, scale = _schedule(entries)
    indices = range(len(entries))
    counts = [0] * len(entries)
    for step in range(1, n + 2):
        i = _winner(indices, weights, scale, counts, step)
        counts[i] += 1
    return entries[i][0]


def weigh(values, parts) -> float | None:
    values = as_dict(values)
    total = weight = 0.0
    for name, share in _entries(parts):
        value = _number(values.get(name))
        if value is not None:
            total += share * value
            weight += share
    return total / weight if weight else None


def interleave(lists, parts, most) -> list:
    if not is_int(most) or most <= 0:
        return []

    entries = _entries(parts)
    lists = as_dict(lists)
    sources = [iter(as_list(lists.get(name))) for name, _ in entries]
    active = list(range(len(entries)))
    weights, scale = _schedule(entries)
    counts = [0] * len(entries)
    result = []
    end = object()
    while active and len(result) < most:
        i = _winner(active, weights, scale, counts, len(result) + 1)
        item = next(sources[i], end)
        if item is end:
            active.remove(i)
        elif item is not None and item not in result:
            result.append(item)
            counts[i] += 1
    return result


def words(parts) -> str:
    entries = _entries(parts)
    if len(entries) == 1:
        return f"a {entries[0][0]}"
    return ", ".join(f"part {name} ({share:.0%})" for name, share in entries)
