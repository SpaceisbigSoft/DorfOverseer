"""(0.110, 1.4) What a raised speed cap must show (plain data: the ledger reads it)."""

PACKAGE = "1.4"
SWITCH = "fps_fights_on"
TITLE = "Speed measured, and fights at 100"


def _raised(report):
    c = (report.get("game_speed") or {}).get("cap") if isinstance(report, dict) else None
    return c > 100 if isinstance(c, (int, float)) else None


def _out(report):
    """Squads with a kill order that names somebody not known dead or spared."""
    m = report.get("military") if isinstance(report, dict) else None
    rows = m.get("squads") if isinstance(m, dict) else None
    if not isinstance(rows, list):
        return None
    return sum(1 for q in rows if isinstance(q, dict)
               and set(q.get("kill_ids") or []) - set(q.get("kill_dead") or []) - set(q.get("kill_spared") or []))


def _lowered(before, now, action, result):
    """A cap asked for is the cap in force."""
    c, cap = (now.get("game_speed") or {}).get("cap"), action.get("cap")
    if not isinstance(c, (int, float)) or not isinstance(cap, (int, float)):
        return None
    return abs(c - cap) < 0.5 or c < cap        # (lower: the game's watcher saw a danger since)


def fights_fast(report):
    fast, n = _raised(report), _out(report)
    return None if fast is None or n is None else (n if fast else 0)


def speed_cap(report):
    c = (report.get("game_speed") or {}).get("cap") if isinstance(report, dict) else None
    return c if isinstance(c, (int, float)) else None


EFFECTS = [{"action": "game_speed", "what": "DF's cap is the one asked for, or lower", "within_days": 5, "check": _lowered}]
MEASURES = [
    {"name": "squads out to kill at a raised cap", "read": fights_fast, "good": "0"},
    {"name": "DF's speed cap", "read": speed_cap, "good": "over 100 on calm days when config.json asks for it"},
]
DONE = "tools/measure_speed.py names the fastest safe cap alone and beside three games (at most 2.5 game days between looks)"
