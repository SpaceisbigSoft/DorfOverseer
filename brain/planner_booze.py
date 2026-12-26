"""(0.109.1) Drinks of several kinds in fact, not one with a drop of another.

The night of 24 Dec: A, B and C held 1,000-1,400 drinks, 97-100% of it plump helmet
wine, and 43-63 citizens were upset by "the same old booze" for years, while
booze_variety asked the bridge for a second crop 65 times and 52 of them changed
nothing. Four causes:
  * one unit of strawberry wine counted as a kind (kinds_real: a kind is one
    there is enough of to be drunk);
  * the seeds that could give other drinks were surface crops' (A: 200 of them)
    and the fort's surface plots lay on the mountain's side, where nothing grows,
    or grew hemp (surface_field: a field where they do);
  * the second underground crop got one plot at most, so its seeds never
    multiplied (the bridge's crop_kinds; crop_swap: asked only when a plot can change);
  * the brewers take the nearest plant, a plump helmet (kinds_rule: some waiting
    brews are asked for another plant by name).
farms_booze_on = False: the rules as before."""

from __future__ import annotations

from digest import _d, _l
from planner_core import Proposal

DEFAULTS = {
    "farms_booze_on": True,
    "farms_booze_kind_pd": 0.25,             # a kind of drink counts from this many a dwarf (5 at least)
    "farms_booze_seeds": 20,         # seeds of brewable surface crops before a field is laid out for them
    "farms_booze_tiles": 30,         # that field's tiles, the plots that grow something counted
}


def conf(cfg, k):
    v = _d(cfg).get(k)
    return DEFAULTS[k] if v is None else v


def _n(v) -> int:
    return v if isinstance(v, int) and not isinstance(v, bool) else 0


def on(cfg) -> bool:
    return bool(conf(cfg, "farms_booze_on"))


def citizens(s: dict) -> int:
    return max(1, _n(_d(s.get("dwarves")).get("total")))


def upset(s: dict, cfg: dict) -> int:
    """The citizens upset by the same booze, 0 when too few to act on."""
    from planner_society import _cause_citizens
    n = _cause_citizens(s, "SameBooze")
    return n if n >= max(cfg["booze_variety_min"], citizens(s) * cfg["booze_variety_share"]) else 0


def kinds_real(s: dict, cfg: dict):
    """The kinds of drink there is enough of to go round (None: unread). The report
    gives the five largest by amount; an older one, or the switch off: every kind."""
    su = _d(s.get("supplies"))
    by = su.get("drink_by_kind")
    if not on(cfg) or not isinstance(by, dict) or not by:
        return su.get("drink_kinds")
    return sum(1 for v in by.values() if _n(v) >= max(5, citizens(s) * conf(cfg, "farms_booze_kind_pd")))


def wanted(s: dict, cfg: dict) -> int:
    """Citizens upset by the same booze while the kinds in store are too few."""
    n, k = upset(s, cfg), kinds_real(s, cfg)
    return 0 if n and isinstance(k, int) and k >= cfg["booze_kinds_enough"] else n


def crop_swap(s: dict, cfg: dict | None = None) -> tuple | None:
    """(the commonest brewable crop, another one that can take a plot of it over now),
    from the plots one by one; None when no plot can change. An older report (no
    brew_options): ()."""
    from planner_farms import farm_plots_live
    fm = _d(s.get("farms"))
    crops = {k: v for k, v in _d(fm.get("crops")).items() if isinstance(v, dict)}
    season = str(fm.get("season") or "")
    seasons = ("spring", "summer", "autumn", "winter")
    live = [p for p in farm_plots_live(s, cfg) if not p.get("dead")]
    if season not in seasons or not any("brew_options" in p for p in live):
        return ()
    i = seasons.index(season)
    rows = [(p, _l(p.get("crops"))[i]) for p in live if len(_l(p.get("crops"))) > i]
    count: dict = {}
    for _p, c in rows:
        if _d(crops.get(c)).get("brews"):
            count[c] = count.get(c, 0) + 1
    if not count:
        return None
    main = max(count, key=lambda k: (count[k], k))
    if (count[main] - 1) * 2 < sum(count.values()):
        return None
    for p, c in rows:
        if c != main or not p.get("ai_now") or _n(p.get("brew_options")) < 1:
            continue
        for k, v in sorted(crops.items(), key=lambda kv: (count.get(kv[0], 0), -_n(kv[1].get("seeds")), kv[0])):
            if (k != main and v.get("brews") and season in _l(v.get("seasons"))
                    and bool(v.get("underground")) == bool(p.get("underground"))
                    and count.get(k, 0) < max(1, _n(v.get("seeds")) // max(1, _n(p.get("tiles"))))
                    and _n(v.get("seeds")) > 0):
                return main, k
    return None


def surface_field(s: dict, memory, cfg: dict) -> dict | None:
    """The farm_plots action for a field under the sky where the brewable surface
    crops the fort has seeds of grow, or None."""
    from planner_farms import crops_owned, farm_plots_live
    fm = _d(s.get("farms"))
    if not on(cfg) or not crops_owned(s, memory, cfg):
        return None
    # a crop of this season or the next (the bridge's own test, surface_grows)
    names = ("spring", "summer", "autumn", "winter")
    i = names.index(fm["season"]) if fm.get("season") in names else 0
    soon = {names[i], names[(i + 1) % 4]}
    seeds = sum(_n(v.get("seeds")) for v in _d(fm.get("crops")).values()
                if isinstance(v, dict) and v.get("brews") and not v.get("underground") and soon & set(_l(v.get("seasons"))))
    have = sum(_n(p.get("tiles")) for p in farm_plots_live(s, cfg) if not p.get("underground") and not p.get("dead"))
    want = min(int(conf(cfg, "farms_booze_tiles")), seeds) - have
    if seeds < conf(cfg, "farms_booze_seeds") or want < 9:
        return None
    return {"type": "farm_plots", "tiles": want, "dig": False, "outside": True, "surface": True}


def field_danger(s: dict) -> str:
    """What keeps the farmers from a field under the sky now ("": nothing)."""
    if s.get("civ_alert") is True:
        return "the alarm"
    birds = [t for t in _l(_d(s.get("others_on_map")).get("threats"))
             if isinstance(t, dict) and t.get("agitated") and t.get("flier") and not t.get("caged")]
    return str(birds[0].get("name") or "an agitated flier") if birds else ""      # they come for whoever works out there


def field_rule(s, ctx, proposals, notes) -> None:
    n = wanted(s, ctx.cfg)
    a = surface_field(s, ctx.memory, ctx.cfg) if n else None
    if a is None or s.get("civ_alert") is True or any(p.rule == "surface_farm" for p in proposals):
        return
    danger = field_danger(s)
    if danger:
        notes.append(f"a field for other drinks waits: {danger} is about")
        return
    proposals.append(Proposal("farms_field", a, f"{n} citizens are upset at drinking the same booze and the seeds of "
                              "brewable surface crops have too few plots where they grow: a field of "
                              f"{a['tiles']} tiles under the sky for other drinks", 4))


def kinds_rule(s, ctx, proposals, notes) -> None:
    """Some of the waiting brews asked for another plant than the commonest."""
    from planner_farms_supply import conf as farm_conf, drink_pd, kinds_rest
    from planner_stores import lopsided
    n = wanted(s, ctx.cfg)
    if not (n or lopsided(s, ctx.cfg)) or not on(ctx.cfg) or _n(_d(s.get("farms_watch")).get("brew_waiting")) < 1:
        return
    pd = drink_pd(s)
    if pd is None or pd < farm_conf(ctx.cfg, "farms_brew_line"):       # thin: whatever is nearest
        return
    kinds = [k for k, v in _d(_d(s.get("farms_kitchen")).get("brew_kinds")).items() if _n(v) > 0]
    why = kinds_rest(s, ctx.memory, ctx.cfg) if kinds else ""
    if why:
        notes.append(why)
        return
    if kinds:
        a = {"type": "farms_brew_kinds"}
        if farm_conf(ctx.cfg, "farms_kinds_follow_on") and lopsided(s, ctx.cfg):
            a["all"] = True                 # (0.111) no waiting brew makes more of what fills the store
            if not farm_conf(ctx.cfg, "farms_kinds_stand_on"):
                a["stand"] = False          # (0.117) on: the bridge names those made in the next week too (ai-feat-farms stand_named)
        left = _d(_d(s.get("farms_kitchen")).get("brew_open")).get("all" if a.get("all") else "some")
        if isinstance(left, int) and left < 1:
            return                          # (0.113) every waiting brew is begun or named already
        proposals.append(Proposal("farms_kinds", a,
                                  (f"{n} citizens are upset at drinking the same booze" if n else
                                   "most of the drink is of one kind") + " and the brewers take the nearest "
                                  "plant: some waiting brews asked for "
                                  + ", ".join(k.lower().replace("_", " ") for k in kinds[:4]) + " by name", 4))
