from digest import _d


def protect_approach(s, ctx, proposals, notes):
    if ctx.cfg.get("prayer_access_on", True) is False:
        return
    if not _d(_d(s.get("shrines")).get("home_route")):
        return
    for p in proposals:
        a = p.action
        if a.get("type") in ("social_places", "repair_rooms") or (a.get("type") == "place_in_zone" and a.get("what") == "statue"):
            p.action = dict(a, prayer_access=True)


FEATURE = {"name": "prayer_access", "config": {"prayer_access_on": True}, "rules": [("filter", protect_approach)]}
