"""(0.114) The stores kept for bad days, said once a game day: what came into the refuge's and the cells' piles, what went out
of them and why, and what became of each load the AI ordered there (the books: lua/ai-store-watch.lua, `defence.stores`).

The fourth game's refuge lost 42 drinks between two days and the log could not say to whom. Words only: nothing is ordered here.
"""
from __future__ import annotations

from digest import _d, _l, game_text
from util import int_or_none as _int

__all__ = ["stores_rule", "day_words", "alarm_words", "ways_words"]

VAIN_DAYS = 28                # a pile whose loads come to nothing day after day: said once in so many
SAID_MAX = 8                 # piles kept in mind
UNIT = {"DRINK": "drink", "FOOD": "meals"}
CAME = {"ordered": "by loads ordered", "own": "by the game's own hauling", "hand": "by the bench's hand", "set": "set down there by the AI"}
OUT = {"drunk": "drunk there", "eaten": "eaten there", "pile": "carried to another pile", "trade": "taken to the depot",
       "kitchen": "taken by the kitchen", "flasks": "into flasks", "provisions": "as soldiers' provisions", "patients": "for patients",
       "location": "taken to a tavern or another place", "dump": "to the dump", "forbidden": "forbidden", "rotten": "rotten", "floor": "left on the floor elsewhere"}


def _parts(t, words: dict) -> str:
    rows = sorted(((n, k) for k, n in _d(t).items() if (_int(n) or 0) > 0), key=lambda r: (-r[0], str(r[1])))
    return ", ".join(f"{n} {words.get(k) or game_text(str(k), 40)}" for n, k in rows)


def _names(t) -> str:
    return ", ".join(f"{game_text(str(k), 40)} {n}" for n, k in sorted(((n, k) for k, n in _d(t).items() if _int(n)), key=lambda r: (-r[0], str(r[1])))[:3])


def _ways(d: dict) -> str:
    """(0.115) Which way the loads got their carrier: told only where one had any."""
    given, taken = _int(d.get("given")) or 0, _int(d.get("taken")) or 0
    n = _int(d.get("anew")) or 0
    anew = f", {n} hauled by a job of DF's own instead" if n else ""
    return f" ({given} given to a hauler by the AI, {taken} taken off DF's own job board{anew})" if given or taken or anew else ""


def _went(f: dict) -> str:
    """(0.116) How he was sent and where he went: to the thing, or empty-handed to the pile."""
    near, off = _int(f.get("near")), _int(f.get("off"))
    how = f"sent by '{game_text(str(f['how']), 20)}', " if f.get("how") else ""
    return how + (f"came within {near} of it, ended {off} from its place in the pile (going: {game_text(str(f.get('goal')), 40)}), " if near is not None and off is not None else "")


def ways_words(ways) -> str:
    """(0.116) The two ways a hauler is sent for a load, and what each brought."""
    rows = [(k, _int(_d(w).get("n")) or 0, _int(_d(w).get("came")) or 0) for k, w in sorted(_d(ways).items())]
    return "; ".join(f"'{game_text(str(k), 20)}' {came} of {n} came" for k, n, came in rows if n)


def _fate(row: dict, d: dict) -> list:
    """(0.115) The newest load of that day that was in a hand and did not come: who, how long, DF's word, the job's flags the tick before."""
    day = _int(d.get("day"))
    f = next((f for f in _l(row.get("fates")) if isinstance(f, dict) and _int(f.get("tick")) is not None and f["tick"] // 1200 == day), None)
    if not f:
        return []
    said = game_text(str(f["said"]), 120) if f.get("said") else "DF said nothing"
    return [f"the last that did not come: {game_text(str(f.get('by')), 40)} had it for {_int(f.get('ticks')) or 0} ticks, "
            f"{'in the hands' if f.get('held') else 'not yet picked up'} at ({f.get('x')}, {f.get('y')}, {f.get('z')}), "
            f"{_went(f)}{game_text(str(f.get('why')), 40)}; {said}; flags {game_text(str(f.get('flags') or 'none'), 80)}"]


def day_words(row: dict) -> str:
    """The last whole day of a pile in one line; "" when nothing moved."""
    d = _d(row.get("last"))
    start, end = _int(d.get("start")), _int(_d(row.get("today")).get("start"))
    came, out, lost = _parts(d.get("came"), CAME), _parts(d.get("out"), OUT), _parts(d.get("lost"), {})
    if start is None or end is None or not (came or out or lost or _int(d.get("arrived"))):
        return ""
    said = [f"{game_text(str(row.get('pile')), 40)}: {start} to {end} {UNIT.get(row.get('kind'), 'units')} in a day"]
    if came:
        said.append("came " + came)
    if out:
        more = [w for w in (f"to {_names(d.get('to'))}" if _d(d.get("to")) else "", f"by {_names(d.get('by'))}" if _d(d.get("by")) else "",
                            f"{d['back']} of it back to the pile that still claimed the barrel" if _int(d.get("back")) else "",
                            f"{d['alarm']} of it under the alarm" if _int(d.get("alarm")) else "",
                            f"{d['unseen']} with nobody seen taking it" if _int(d.get("unseen")) else "") if w]
        said.append("went " + out + (f" ({'; '.join(more)})" if more else ""))
    if _int(d.get("asked")) or _int(d.get("arrived")) or lost:
        said.append(f"loads: {_int(d.get('asked')) or 0} ordered, {_int(d.get('arrived')) or 0} came" + _ways(d) + (f", lost: {lost}" if lost else "")
                    + (" (none of them ever stood on DF's job board)" if _int(_d(d.get("lost")).get("nobody took it")) and not _int(d.get("posted")) and not _int(d.get("arrived")) else ""))
        said += _fate(row, d)
    return "; ".join(said)


def alarm_words(a) -> str:
    """(0.116) What an alarm put away of the refuge's stores (lua/ai-refuge-alarm.lua); "" for nothing."""
    last = _d(_d(a).get("last"))
    links, loads = _int(last.get("links")) or 0, _int(last.get("loads")) or 0
    if not (links or loads):
        return ""
    return (f"the alarm: {links} link(s) of the refuge's piles taken off and {loads} load(s) on their way there cancelled"
            + ("; the links go back a day after it" if links else ""))


def in_vain(row: dict) -> bool:
    """(0.119) A day of a cell's pile on which nothing came, nothing went and the loads were lost."""
    d = _d(row.get("last"))
    return str(row.get("pile")).startswith("AI cell ") and not (_d(d.get("came")) or _d(d.get("out")) or _int(d.get("arrived")))


def stores_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    stores = _d(_d(s.get("defence")).get("stores"))
    a = _d(stores.get("alarm"))
    m = ctx.memory.ext.setdefault("defence", {}) if a else {}
    if a.get("error"):
        notes.append(f"the refuge's links under the alarm: {game_text(str(a['error']), 120)}")
    if _d(a.get("last")).get("tick") not in (None, m.get("links_told")):
        m["links_told"] = a["last"]["tick"]
        if alarm_words(a):
            notes.append(alarm_words(a))
    rows = [r for r in _l(_d(_d(s.get("defence")).get("stores")).get("rows")) if isinstance(r, dict)]
    if not rows:
        return
    told = ctx.memory.ext.setdefault("defence", {}).setdefault("stores_told", {})
    vain = ctx.memory.ext["defence"].setdefault("stores_vain", {})
    for r in rows[:SAID_MAX]:
        day, key = _int(_d(r.get("last")).get("day")), str(r.get("id"))
        if day is None or told.get(key) == day:
            continue
        told[key] = day
        words = day_words(r)
        # (0.119) old fort A, 28 Dec 2026: the same line for the two piles of one cell on 129 days
        if words and in_vain(r):
            d = _d(r.get("last"))
            sign = ",".join(sorted(_d(d.get("lost"))) + [k for k in ("given", "taken", "posted") if _int(d.get(k))])      # (another way to fail: said at once)
            first, n, signs = vain.get(key) or (day, 0, [])
            if n and 0 <= day - first < VAIN_DAYS and sign in signs:
                vain[key] = [first, n + 1, signs]
                continue
            fresh = not 0 <= day - first < VAIN_DAYS
            if n > 1:
                words += f"; nothing came on {n} days since {'it was last said' if fresh else 'the first of them'}"
            vain[key] = [day, 1, [sign]] if fresh or not n else [first, n + 1, [*signs, sign]]
        elif words:
            vain.pop(key, None)
        if words:
            notes.append(words)
            if (_int(_d(r.get("last")).get("given")) or 0) and ways_words(stores.get("ways")):
                notes.append(f"the refuge's loads by the way the hauler was sent: {ways_words(stores.get('ways'))}")
    for key in [k for k in told if k not in {str(r.get("id")) for r in rows}]:
        del told[key]
        vain.pop(key, None)
