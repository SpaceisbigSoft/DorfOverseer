"""Give each fort a way of war that stays steady across saves."""

from __future__ import annotations

from util import as_dict, is_int, num_or_none

WAYS = ("meet", "lure", "shoot", "outlast", "see", "under")
WORDS = {
    "meet": "meet them in the field",
    "lure": "let them in and strike",
    "shoot": "shoot them from the walls",
    "outlast": "shut and outlast them",
    "see": "see them first and shelter",
    "under": "go under and close every level",
}

WEIGHTS = {
    "meet": {"militarism": 1.0, "caution": -0.3},
    "lure": {"militarism": 0.5, "engineering": 0.4, "fortification": 0.3},
    "shoot": {"fortification": 0.5, "trade": 0.5, "militarism": 0.2},
    "outlast": {"caution": 0.5, "outsiders": -0.7, "fortification": 0.2, "trade": -0.2},
    "see": {"agriculture": 0.5, "husbandry": 0.5, "welfare": 0.4, "piety": 0.2, "militarism": -0.3},
    "under": {"mining": 0.6, "verticality": 0.6, "surface": -0.3},
}
BASE = {"meet": 0.10, "see": 0.08}


def _slider(value) -> float:
    value = num_or_none(value)
    if value is None or value != value:
        return 0.0
    return max(-200, min(200, value)) / 100


def scores(sliders, lure_ok=False) -> dict[str, float]:
    sliders = as_dict(sliders)
    return {
        way: round(
            BASE.get(way, 0.0) + sum(weight * _slider(sliders.get(name)) for name, weight in WEIGHTS[way].items()),
            4,
        )
        for way in WAYS
        if way != "lure" or lure_ok is True
    }


def _pick(rating: dict[str, float], draw) -> dict:
    ranked = sorted(rating, key=rating.__getitem__, reverse=True)
    first = ranked[0]
    # Four-place scores can produce a five-place cutoff.
    cutoff = round(0.4 * rating[first], 5)
    candidates = [way for way in ranked[1:] if rating[way] > 0.2 and rating[way] >= cutoff]
    if not candidates:
        return {"first": first, "second": None, "why": ""}

    best = candidates[0]
    near = [way for way in candidates if round(rating[best] - rating[way], 4) < 0.15]
    if len(near) > 1 and callable(draw):
        options = [{"id": way, "score": rating[way], "label": WORDS[way]} for way in near]
        result = draw(options)
        if isinstance(result, tuple) and len(result) == 2:
            option, reason = result
            selected = as_dict(option).get("id")
            if selected in near:
                return {"first": first, "second": selected, "why": reason if isinstance(reason, str) else ""}

    return {"first": first, "second": best, "why": ""}


def pick(sliders, lure_ok=False, draw=None) -> dict:
    return _pick(scores(sliders, lure_ok), draw)


def _second(book: dict) -> str | None:
    second = book.get("second")
    return second if second in WAYS and second != book.get("first") else None


def keep(book, sliders, year, cause, lure_ok=False, draw=None) -> dict:
    book = as_dict(book)
    old = book.get("first")
    year = year if is_int(year) else None
    if old not in WAYS:
        return {**pick(sliders, lure_ok, draw), "since": year}

    if old == "lure" and lure_ok is not True:
        return {
            **pick(sliders, lure_ok, draw),
            "since": year,
            "why": "no enemy walks into an open lane here",
            "was": old,
        }

    since = book.get("since")
    since = since if is_int(since) else None
    if year is not None and since is not None:
        if year < since:
            since = year
        elif year > since and isinstance(cause, str) and cause:
            rating = scores(sliders, lure_ok)
            first = max(rating, key=rating.__getitem__)
            if first != old and round(rating[first] - rating[old], 4) >= 0.15:
                chosen = _pick(rating, draw)
                reason = chosen["why"]
                why = f"{cause}; {reason}" if reason else cause
                return {**chosen, "since": year, "why": why, "was": old}

    saved = book.copy()
    why = book.get("why")
    saved.update(second=_second(book), since=since, why=why if isinstance(why, str) else "")
    if saved.get("was") not in WAYS:
        saved.pop("was", None)
    return saved


def words(book) -> str:
    book = as_dict(book)
    first = book.get("first")
    if first not in WAYS:
        return ""
    second = _second(book)
    wording = f"Way of war: {WORDS[first]}"
    return wording if second is None else f"{wording}, leaning to: {WORDS[second]}"
