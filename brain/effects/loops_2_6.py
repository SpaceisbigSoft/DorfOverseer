"""(0.112, 2.6) What a replay that answers "ok" and changes nothing found asked every other day for half a year, with no check
to see it by: switches sent to the bridge, a level's lost digging, a squad's bolts and uniform, books for the library.

What is asked in vain rests by the effect ledger (HOLD there); arrivals_set never does: it starts the watch after a load."""

PACKAGE = "2.6"
SWITCH = "loops_rest_on"
TITLE = "A replay that answers back"


def _d(v):
    return v if isinstance(v, dict) else {}


def _at(s, *way):
    for k in way:
        s = _d(s).get(k)
    return s


def _open(s, a):
    rows = _at(s, "projects", "open")
    return next((_d(p) for p in rows if _d(p).get("id") == a.get("project_id")), {}) if isinstance(rows, list) else None


def _squad(s, a):
    rows = _at(s, "military", "squads")
    return next((q for q in rows if _d(q).get("id") == a.get("squad_id")), None) if isinstance(rows, list) else None


def _switches(*way):
    """What was sent and stands in the report, all of it."""
    def check(before, now, a, r):
        have = _at(now, *way)
        want = a["switches"] if isinstance(a.get("switches"), dict) else a
        want = {k: v for k, v in want.items() if isinstance(v, bool)}
        if not isinstance(have, dict) or not want or not set(want) <= set(have):
            return None                                       # (a bridge that does not name them all)
        return all(have[k] is v for k, v in want.items())
    return check


def _arrivals(before, now, a, r):
    q = _at(now, "arrivals")
    return q.get("on") is True if isinstance(q, dict) and "on" in q and (a.get("watch") or a.get("curfew")) else None


def _finished(before, now, a, r):
    v = _at(now, "finished", "mode")
    return v is bool(a.get("on")) if isinstance(v, bool) else None


def _redug(before, now, a, r):
    rows = _at(now, "projects", "open")
    if not isinstance(rows, list):
        return None
    return not any(isinstance(_at(p, "dig", "redig_due"), int) and _at(p, "dig", "redig_due") > 0 for p in rows)


def _real(before, now, a, r):
    p = _open(now, a)
    n = _at(p, "dig", "marked") if p else 0 if p == {} else None        # (off the list: finished or given up)
    return n == 0 if isinstance(n, int) else None


def _split(before, now, a, r):
    q = _squad(now, a)
    n = _at(q, "ammo", "reserve")
    return n >= (a.get("reserve") or 1) if isinstance(n, int) and not isinstance(n, bool) else None


def _dressed(before, now, a, r):
    q = _squad(now, a)
    if q is None:
        return None
    u = str(q.get("ai_uniform") or "").lower()
    return bool(u) and str(a.get("kind") or "") in u and ("crossbow" in u) is bool(a.get("ranged"))


def _carried(before, now, a, r):
    was, n = _at(before, "paper", "to_carry"), _at(now, "paper", "to_carry")
    if not isinstance(was, dict) or not isinstance(n, dict):
        return None
    left = sum(v for v in n.values() if isinstance(v, int))
    return left == 0 or left < sum(v for v in was.values() if isinstance(v, int))


def _e(action, what, days, check, cls="works"):
    return {"action": action, "what": what, "within_days": days, "check": check, "class": cls}


EFFECTS = [
    _e("caverns_switches", "the cavern rules' switches stand as sent", 2, _switches("caverns", "switches")),
    _e("defence_switch", "the defence's switches stand as sent", 2, _switches("defence", "switches")),
    _e("arrivals_set", "the watch for beasts runs", 2, _arrivals, "defence"),
    _e("finished_mode", "the bridge judges levels as asked", 2, _finished),
    _e("redig_projects", "no lost tile waits to be designated", 2, _redug),
    _e("unmark_project_dig", "no tile of it is a blueprint any more", 2, _real),
    _e("split_bolts", "the squad keeps that many bolts for combat", 2, _split),
    _e("set_uniform", "the squad has that uniform", 2, _dressed),
    _e("library_first", "fewer books and sheets wait to be carried", 14, _carried),
]
MEASURES = []
DONE = "no rule asks for the same thing over six times in half a year while the game answers ok and nothing changes"
