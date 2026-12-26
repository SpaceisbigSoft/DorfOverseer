"""(0.114 unhappy) What makes dwarves unhappy, counted dwarf by dwarf and week by week (lua/ai-minds-moves.lua).

What the season reports could say (A, B, C, F, years 250 to 257: 552 rows, 124 dwarves; the four games on fort B):
  * fights: 14 of the 27 first seen above 20,000 stood in the 7 of 82 seasons whose thoughts named one, 8 of them soldiers;
    birds and beasts. Of the twelve read on B five carry "Attacked", three "Trauma", three "Argument";
  * no cause named: 401 of 552 rows, 77% of the stress gained. A child of A rose from 11,000 to 75,660 in a year so;
  * children: 11 dwarves, 47 rows, two past 50,000; every cure passes them over;
  * newcomers: 43 of 117 stood on the list in the year they came, all but three at 10 to 20,000.
Only the week itself tells what the 77% are. `note` takes each new week once: a journal line for each who moved
(`mind_move`: the feelings, what was done for him, whether an alarm or a siege was on), and a ranking by dwarves and stress.
A dwarf's rise goes to its heaviest bad feeling; one that only came back from memory is named so ("again: Attacked").

ext["health"]["moves"] = {day, causes: {name: {ids: [...], n, sum, groups: {group: n}}}, eased: {same}}"""

from __future__ import annotations

from digest import _d, _l
from planner_health_switch import health_on

__all__ = ["note", "cause", "ranking", "words"]

KEEP, IDS = 24, 40
NOTHING = "nothing he felt"


def _movesn(v) -> int:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else 0


def _feeling(rows) -> str:
    rows = [f for f in _l(rows) if isinstance(f, dict) and f.get("t")]
    if not rows:
        return NOTHING
    # "needs unfulfilled" stands at 0 or 1 on nearly everyone: named only when nothing else is there
    rows.sort(key=lambda f: (-_movesn(f.get("v")), f["t"] == "NeedsUnfulfilled", -_movesn(f.get("n"))))
    return ("again: " if rows[0].get("from") else "") + str(rows[0]["t"])


def _account(row, sign: int) -> str:
    """(0.118) By DF's own account of the week (lua/ai-minds-ledger.lua): the thought that weighed (1) or eased (-1) most, "" unread.
    By strength 0 every feeling had stood alike, and the oftenest was named: "needs unfulfilled" for a man an axe had hit."""
    rows = [r for r in _l(_d(row).get("sums")) if isinstance(r, dict) and r.get("t") and sign * _movesn(r.get("v")) > 0]
    if not rows:
        return ""
    r = max(rows, key=lambda r: abs(_movesn(r["v"])))
    return ("again: " if 2 * sign * _movesn(r.get("again")) > sign * _movesn(r["v"]) else "") + str(r["t"])


def cause(row: dict) -> str:
    """The heaviest of what added stress in his week."""
    return _account(row, 1) or _feeling(_d(row).get("bad"))


def _cures(s: dict, memory, uid) -> list:
    """What is being done for him now."""
    from planner_people_effect import KINDS
    out = ["lighter days"] if any(_d(r).get("id") == uid for r in _l(_d(s.get("minds")).get("list"))) else []
    e = _d(_d(_d(_d(getattr(memory, "ext", None)).get("health")).get("people")).get("open")).get(str(uid))
    kind = _d(e).get("kind")
    if kind in KINDS and kind not in ("alone", "squad", "quiet"):
        out.append(KINDS[kind])
    return out


def _add(book: dict, key: str, r: dict) -> None:
    e = book.setdefault(key, {"ids": [], "n": 0, "sum": 0, "groups": {}})
    if r["id"] not in e["ids"]:
        e["ids"] = (e["ids"] + [r["id"]])[-IDS:]
    g = str(r.get("who") or "?")
    e["n"], e["sum"], e["groups"][g] = e["n"] + 1, e["sum"] + abs(_movesn(r.get("moved"))), e["groups"].get(g, 0) + 1
    while len(book) > KEEP:
        del book[min(book, key=lambda k: book[k]["sum"])]


def note(s: dict, memory, cfg: dict) -> list[dict]:
    """A new week's movers, once: the journal's lines, and the ranking's sums."""
    sec, ext = s.get("minds_moves"), getattr(memory, "ext", None)
    if not health_on(cfg, "health_moves_on") or not isinstance(sec, dict) or sec.get("error") or not isinstance(ext, dict) or "minds_moves" in _d(s.get("_errors")):
        return []
    day = sec.get("day")
    if not isinstance(day, int) or isinstance(day, bool):
        return []
    book = ext.setdefault("health", {}).setdefault("moves", {})
    if book.get("day") == day:
        return []
    book["day"], lines = day, []
    around = [w for w, on in (("alarm", s.get("civ_alert") is True), ("siege", bool(_d(s.get("disposal")).get("siege")))) if on]
    for way, part in (("up", "causes"), ("down", "eased")):
        for r in _l(sec.get(way)):
            if not isinstance(r, dict) or not isinstance(r.get("id"), int):
                continue
            what = cause(r) if way == "up" else _account(r, -1) or _feeling(r.get("good"))
            _add(book.setdefault(part, {}), what, r)
            row = {k: r.get(k) for k in ("name", "who", "from", "to", "was", "stress", "moved", "bad", "good", "carries", "df", "sums", "arrived", "hard", "nerve") if r.get(k) not in (None, [], {})}
            lines.append({"kind": "mind_move", "way": way, "cause": what, "unit": r["id"], "days": sec.get("days"), **row,
                          **({"done": d} if (d := _cures(s, memory, r["id"])) else {}), **({"around": around} if around else {})})
    if _d(sec.get("groups")):
        lines.append({"kind": "mind_move", "way": "all", "days": sec.get("days"), "groups": sec["groups"]})
    return lines


def ranking(memory, part: str = "causes") -> list:
    """[(name, dwarves, rises, stress in all, groups)], the most dwarves first, then the most stress."""
    book = _d(_d(_d(_d(getattr(memory, "ext", None)).get("health")).get("moves")).get(part))
    rows = [(k, len(_l(e.get("ids"))), _movesn(e.get("n")), _movesn(e.get("sum")), _d(e.get("groups"))) for k, e in book.items() if isinstance(e, dict)]
    return sorted(rows, key=lambda r: (-r[1], -r[3], r[0]))


def words(memory, cfg: dict) -> str:
    """The ranking in a line, once ten rises are read."""
    rows = ranking(memory) if health_on(cfg, "health_moves_on") else []
    if sum(r[2] for r in rows) < 10:
        return ""
    return "what made dwarves unhappier: " + ", ".join(
        f"{k} ({n} dwarves, +{total}{', most a ' + max(sorted(g), key=g.get) if g else ''})" for k, n, _m, total, g in rows[:4])
