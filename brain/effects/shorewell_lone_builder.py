"""What one builder called to a building should be seen to do (plain data; read by the effect ledger)."""
PACKAGE, SWITCH, TITLE = "shorewell.1", "lone_builder_on", "One builder for what nobody builds"
VITAL = ("Well", "Bridge", "Floodgate", "Hatch", "TradeDepot", "Furnace", "Workshop")


def _watch(r):
    v = r.get("built_watch") if isinstance(r, dict) else None
    return v if isinstance(v, dict) and "error" not in v and isinstance(v.get("n"), int) else None


def stands(before, now, action, result):
    v = _watch(now)
    if action.get("stop"):
        x = now.get("lone_builder") if isinstance(now, dict) else None
        return None if not isinstance(x, dict) or not x or "error" in x else not x.get("now")
    if v is None or action.get("id") is None:
        return None
    k = str(action["id"])
    if any(isinstance(g, dict) and str(g.get("id")) == k for g in v.get("gone") or []):
        return False
    return not (any(isinstance(x, dict) and str(x.get("id")) == k for x in v.get("list") or []) or k in {str(i) for i in v.get("more") or []})


def waiting(r):
    v = _watch(r)
    return None if v is None else sum(1 for x in v.get("list") or [] if isinstance(x, dict) and (x.get("days") or 0) >= 28
                                      and (x.get("kind") in VITAL or x.get("trap") == "Lever") and not x.get("planned") and not x.get("worker"))


EFFECTS = [{"action": "lone_builder", "what": "the building stands", "within_days": 3, "check": stands}]
MEASURES = [{"name": "wells, gates, levers and shops with their parts, unbuilt for 28 days", "read": waiting, "good": "0"}]
DONE = "what the fort lives by stands within three days of the call, in 8 of 10; nobody called was hurt or left outside"
