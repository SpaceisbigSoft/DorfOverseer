"""What DFHack's repairs, run at once, should be seen to do (plain data; read by the effect ledger)."""
PACKAGE, SWITCH, TITLE = "shorewell.2", "repairs_on", "DFHack's own repairs, known and used"


def _sec(r):
    v = r.get("repairs") if isinstance(r, dict) else None
    return v if isinstance(v, dict) and v and "error" not in v else None


def mended(before, now, action, result):
    a, b = _sec(before), _sec(now)
    if b is None:
        return None
    if action.get("fix") == "stuck-squad":
        return None if not isinstance(b.get("lost"), list) else not b["lost"]
    w, was = b.get("water"), (a or {}).get("water")
    if not isinstance(w, dict) or not isinstance(w.get("left"), int):
        return None
    # (DF fills others meanwhile: fewer than before is the promise)
    return w["left"] == 0 or isinstance(was, dict) and isinstance(was.get("left"), int) and w["left"] < was["left"]


def off_here(r):
    v = _sec(r)
    return len(v.get("off") or []) if v and v.get("known") is True else None


def clogged(r):
    w = (_sec(r) or {}).get("water")
    return w.get("clogged") if isinstance(w, dict) else None


EFFECTS = [{"action": "dfhack_repair", "what": "fewer buckets with water left in them, or no squad lost", "within_days": 1, "check": mended}]
MEASURES = [{"name": "DFHack's default repairs that are off", "read": off_here, "good": "0"},
            {"name": "wells clogged by a full bucket", "read": clogged, "good": "0"}]
DONE = "no patient waits over a day while buckets with water left in them lie about"
