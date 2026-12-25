"""What package 7.4's squads with weapons of their own should be seen to do (plain data; read by the report lane)."""
PACKAGE = "7.4"
SWITCH = "gear_kinds_on"
TITLE = "Squads with weapons of their own"


def _d(v):
    return v if isinstance(v, dict) else {}


def _squads(r):
    q = _d(_d(r).get("military")).get("squads")
    return [x for x in q if isinstance(x, dict) and (x.get("members") or 0) > 0 and not x.get("training")] \
        if isinstance(q, list) else None


def _weapon(q):
    u = str(q.get("ai_uniform") or "")
    if not u or "crossbow" in u.lower():
        return None
    return u.split("|weapon:", 1)[1] if "|weapon:" in u else ""


def _changed(before, now, action, result):
    """The squad's uniform asks for the weapon, and four in five hold one (None: not read)."""
    rows = _squads(now)
    q = next((x for x in rows or [] if x.get("id") == _d(action).get("squad_id")), None)
    if q is None:
        return None
    if _weapon(q) != _d(action).get("weapon"):
        return False
    armed = _d(q.get("power")).get("armed")
    return armed >= 0.8 * q["members"] if isinstance(armed, int) and not isinstance(armed, bool) else None


def _kinds(r):
    """Different weapons among the AI's melee squads."""
    rows = _squads(r)
    if rows is None:
        return None
    return len({w for w in map(_weapon, rows) if w is not None})


def _bare(r):
    """Unarmed men in the squads that have a weapon named for them."""
    rows, n = _squads(r), 0
    for q in rows or []:
        a = _d(q.get("power")).get("armed")
        if _weapon(q) and isinstance(a, int) and not isinstance(a, bool):
            n += max(0, q["members"] - a)
    return None if rows is None else n


EFFECTS = [
    {"action": "set_uniform_weapon", "what": "the squad's uniform has the weapon, and four in five hold one",
     "within_days": 14, "check": _changed},
]
MEASURES = [
    {"name": "kinds of weapon among the melee squads", "read": _kinds, "good": ">= 2 from four melee squads on"},
    {"name": "unarmed men in squads with a weapon named", "read": _bare, "good": "0 (never over 3 for 14 days)"},
]
DONE = ("In a fort of four melee squads or more, one in four carries another weapon within two years, and nobody "
        "in it is unarmed for over 14 days.")
