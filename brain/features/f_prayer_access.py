from digest import _d


def protect_approach(s, ctx, proposals, notes):
    if ctx.cfg.get("prayer_access_on", True) is False:
        return
    route = _d(_d(s.get("shrines")).get("home_route"))
    for p in proposals:
        a = p.action
        kind = a.get("type")
        if kind == "social_places" or (route and (kind == "repair_rooms" or kind == "place_in_zone" and a.get("what") == "statue")):
            p.action = dict(a, prayer_access=True)


FEATURE = {"name": "prayer_access", "config": {"prayer_access_on": True}, "rules": [("filter", protect_approach)]}
