"""(0.111, 9.3) Potash: ash from spare wood, potash from ash, and one small field fertilized with it.

DF: a plot takes tiles // 4 + 1 potash and its stacks may then hold up to four plants more, so it goes
to the smallest sown plot whose crop is short in store, never to one at rest. Two to five logs,
once in potash_days, only with wood over what the fort keeps and hands free.
State: memory.ext["potash"] = {recipe or "fed": the tick}."""

from __future__ import annotations

from digest import _d
from planner_core import RECIPE_SHOPS, TICKS_PER_DAY, Proposal, _has_shop, abs_tick, queued, young_fort
from planner_crafts import _n, hands_free

RECIPE_SHOPS.setdefault("make_ash", "WoodFurnace")
RECIPE_SHOPS.setdefault("make_potash", "Ashery")

CONFIG = {
    "potash_on": True,
    "potash_days": 112,               # one field a season at most, counted from the last one fed
    "potash_need_max": 5,             # potash a field may take (18 tiles)
    "potash_wood_spare": 30,          # logs over the fort's own store before any is burnt for it
}


def conf(cfg, k):
    v = _d(cfg).get(k)
    return CONFIG[k] if v is None else v


def field(s: dict, memory, cfg: dict) -> dict | None:
    """The smallest sown plot of a crop to brew or eat that isn't at rest, one with few of it in store first."""
    from planner_farms import farm_plots_live
    from planner_stores import DYE_CROPS, resting
    fm = _d(s.get("farms"))
    crops, names = _d(fm.get("crops")), ("spring", "summer", "autumn", "winter")
    if fm.get("season") not in names:
        return None
    i, pop = names.index(fm["season"]), max(1, _n(_d(s.get("dwarves")).get("total")))
    rest = set(resting(s, _d(_d(getattr(memory, "ext", None)).get("stores")).get("rest"), cfg, pop))
    rows = []
    for p in farm_plots_live(s, cfg):
        c = (list(p.get("crops") or []) + [""] * 4)[i]
        if p.get("sown") is True and c and c in crops and c not in rest and c not in DYE_CROPS \
                and 0 < _n(p.get("tiles")) // 4 + 1 <= conf(cfg, "potash_need_max") and isinstance(p.get("id"), int):
            rows.append((_n(_d(crops[c]).get("stock")) > pop, p["tiles"], p["id"], c))
    if not rows:
        return None
    _full, tiles, pid, c = min(rows)
    return {"plot": pid, "need": tiles // 4 + 1, "crop": str(_d(crops[c]).get("name") or c.lower())}


def rule(s: dict, ctx, proposals: list, notes: list) -> None:
    cfg, w = ctx.cfg, _d(s.get("potash_watch"))
    if not w or w.get("error"):
        return
    if w.get("done") is True:
        proposals.append(Proposal("potash_done", {"type": "potash_done"}, "the field with the potash asks for no more", 7))
        return
    book, now = _d(_d(getattr(ctx.memory, "ext", None)).get("potash")), abs_tick(s)

    def within(k, days):
        return isinstance(book.get(k), int) and 0 <= now - book[k] < days * TICKS_PER_DAY
    if w.get("plot") is not None or within("fed", conf(cfg, "potash_days")) or young_fort(s, cfg) or s.get("civ_alert") is True \
            or _d(getattr(ctx.memory, "crisis", None)).get("since") or not hands_free(s, cfg) \
            or {"stocks", "supplies", "orders", "buildings", "farms"} & set(_d(s.get("_errors"))):
        return
    f, b, su = field(s, ctx.memory, cfg), _d(s.get("buildings")), _d(s.get("supplies"))
    if f is None or not _has_shop(b, "Ashery"):
        return
    short = f["need"] - _n(w.get("potash"))
    if short <= 0:
        proposals.append(Proposal("potash_feed", {"type": "potash_feed", "plot": f["plot"]},
                                  f"{w['potash']} potash in store: a small field of {f['crop']} is fertilized with {f['need']} "
                                  "(bigger stacks at the harvest)", 7))
        return
    if queued(s, {"make_potash", "make_ash", "make_lye"}):      # the soap maker's ash is not taken from under him
        return
    ash = _n(su.get("ash"))
    wood = _n(_d(s.get("stocks")).get("wood")) - ctx.citizens * cfg["wood_per_dwarf"]
    if ash >= short and not within("make_potash", 14):
        proposals.append(Proposal("potash_make", {"type": "work_order", "recipe": "make_potash", "amount": short},
                                  f"{ash} ash in store: {short} potash for a small field of {f['crop']}", 8, True))
    elif ash < short and wood >= conf(cfg, "potash_wood_spare") and _has_shop(b, "WoodFurnace") and not within("make_ash", 14):
        proposals.append(Proposal("potash_make", {"type": "work_order", "recipe": "make_ash", "amount": short - ash},
                                  f"{wood} logs to spare: {short - ash} burnt to ash, for potash on a small field of {f['crop']}", 8, True))


def record(action: dict, reply: dict, memory, now: int) -> None:
    if action.get("dry_run") or _d(reply).get("ok") is not True:
        return
    k = action.get("recipe") if action.get("type") == "work_order" else "fed" if action.get("type") == "potash_feed" else None
    if k in ("make_ash", "make_potash", "fed"):
        memory.ext["potash"][k] = now
