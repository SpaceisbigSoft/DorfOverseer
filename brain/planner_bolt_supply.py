"""planner_bolt_supply (0.114 bolts): what the range shoots is bone and wood, and enough of it; metal is the fight's.

The long game of 25 Dec (fort B, ten crossbow soldiers, 254 days, 0.111): 31 lots of iron bolts and 58 of bone
ordered, some 1,120 bolts gone, the fight's reserve at 292 bolts after its split and at 283-320 in every report
after it, though 400 were asked. So:
  * DF filled the squad's training entry, never the reserve (the ten carry 25 combat-only bolts each, or more: that
    is all it hands out). Every iron lot made "for the fight" was shot at the range: here gear_bolts_sort puts metal
    on the reserve and wood and bone on the range's entry, and the reserve is what they carry (25 a soldier);
  * "short of the fight's 400" held all year, so the range was never supplied for itself: now by its own count;
  * a bone gives 5 bolts, a log or a bar 25 (stock 351, 2 lots of bone, 361): an order for a gap of 100 was 4 bones.
    The gap, the range's yearly share and the book count bolts now;
  * the wood limits (bolts_wood_share, bolts_wood_free) stand as they were; (0.115) a military fort with much wood in store
    gives the range more of it (planner_bolts.wood_rich).
`gear_bolt_supply_on` False, or a bridge that doesn't say which bolts are metal: as in 0.113."""

from __future__ import annotations

from digest import _d, _l
from planner_bolt_store import CONFIG as STORE_CONFIG, available, held
from planner_core import TICKS_PER_DAY, Proposal, _has_shop, abs_tick, is_ranged
from planner_bow_dose import CONFIG as DOSE_CONFIG, THIN, season_words, stock_lots
from planner_gear_state import on, resting
from util import int_or_none as _int

__all__ = ["CONFIG", "PER_LOT", "candidates", "journal_line", "idle_bolts", "lot_share", "note_idle", "note_shot", "sort_rule", "supplied"]

CONFIG = {
    "gear_bolt_supply_on": True,       # all of the above
    "gear_bolt_range": 25,             # practice bolts a soldier the range is filled up to
    "gear_bolt_bone_max": 20,          # lots of bone in one order (100 bolts)
    "gear_bolt_bones_keep": 5,         # bones (stacks) left for moods; the moods' own reserve when that is higher
    **STORE_CONFIG,                    # (0.119) the siege store beside the squads' own
    **DOSE_CONFIG,                     # (0.118) the range's wood by the stock (planner_bow_dose; on trial)
}
IDLE_DAYS = 14                         # (0.118t) bolts nobody can be given for so long are no supply (note_idle)
PER_LOT = {"bone_bolts": 5}            # bolts out of one job (the others 25)
FIELDS = ("units", "wanted", "reserve", "reserve_units", "reserve_metal", "train_metal")


def per_lot(recipe) -> int:
    return PER_LOT.get(recipe, 25)


def lot_share(recipe, amount: int, cfg: dict) -> float:
    """An order in lots of 25 bolts, as the range's yearly share counts."""
    return amount if not on(cfg, "gear_bolt_supply_on") else round(amount * per_lot(recipe) / 25, 2)


def _rows(s: dict, cfg: dict) -> list | None:
    """The manned crossbow squads, the oldest first (None: switched off, or the bridge doesn't say what is metal)."""
    if not on(cfg, "gear_bolt_supply_on"):
        return None
    out = [q for q in _l(_d(s.get("military")).get("squads"))
           if isinstance(q, dict) and q.get("id") is not None and is_ranged(q) and (_int(q.get("members")) or 0) > 0]
    if not out or any(_int(_d(q.get("ammo")).get(k)) is None for q in out for k in FIELDS):
        return None
    from planner_bow_range import fight_ammo              # (0.118y) metal lent to the range in a man's quiver is the fight's too
    return sorted((dict(q, ammo=fight_ammo(q, cfg)) for q in out), key=lambda q: q["id"])


def supplied(s: dict, cfg: dict) -> bool:
    return _rows(s, cfg) is not None


def _fight(q: dict, cfg: dict) -> int:
    """The bolts this squad keeps for a fight: what its soldiers carry."""
    return min(int(q["members"]) * int(cfg.get("bolts_reserve_per_soldier") or 0), int(q["ammo"]["wanted"]) // 2)


def sort_rule(s: dict, cfg: dict, proposals: list, memory=None) -> None:
    """One squad a cycle, at rest: the reserve's size, and metal on it."""
    if s.get("civ_alert") is True or any(p.rule == "bolts" for p in proposals):
        return
    per = int(cfg.get("bolts_reserve_per_soldier") or 0)
    for q in _rows(s, cfg) or []:
        a, n = q["ammo"], _fight(q, cfg)
        if n <= 0 or not q.get("ai_uniform"):
            continue
        name = q.get("name") or "a crossbow squad"
        if a["reserve"] <= 0:
            proposals.append(Proposal("bolts", {"type": "split_bolts", "squad_id": q["id"], "reserve": n},
                                      f"{name} keeps {n} of its {a['wanted']} bolts for combat only; the range has the rest", 3))
            return
        if q.get("orders") or q.get("ai_orders") or q.get("sheltering"):
            continue
        n = min(a["wanted"] // 2, max(n, a["reserve_metal"] + a["train_metal"]))     # (more metal than that: all of it kept)
        metal = a["train_metal"] > 0 and a["reserve_metal"] < n
        from planner_bow_range import lends
        lend = lends(s, memory, cfg, q)
        if metal or lend or abs(a["reserve"] - n) >= 2 * per:
            keep = {"keep": True} if on(cfg, "gear_bow_quiver_on") and _int(a.get("lent")) is not None else {}
            proposals.append(Proposal("bolts", {"type": "gear_bolts_sort", "squad_id": q["id"], "reserve": n, **keep,
                                                **({"lend": True} if lend else {})},
                                      f"{name}: " + (f"{q['range']['stocked']} of {q['members']} carry bolts to practise with, and who carries only the "
                                                     "fight's never shoots at the range: a stack he carries is lent to it; " if lend else "") + (f"{a['train_metal']} metal bolts lie with those for the range: " if metal else "")
                                      + f"{n} bolts kept for combat, metal first; wood and bone for the range", 3))
            return


def _bones(s: dict, cfg: dict) -> int:
    """The lots of bone bolts there are bones for (one bone a lot; a stack holds several)."""
    from planner_mood_kit import kit_want
    nd = _d(s.get("needs"))
    stacks, units = _int(nd.get("bones")) or 0, _int(nd.get("bone_units"))
    left = stacks - max(int(cfg.get("gear_bolt_bones_keep", 5)), kit_want(s, cfg, "bones", 2))
    return 0 if left <= 0 else left if units is None or units <= stacks else units * left // stacks


def spare_bones(s: dict, cfg: dict, left: int) -> int:
    """(0.117) What select() may let an order of bone bolts take of `left` stacks over the moods' reserve. A mood takes whole
    stacks, a job one bone. The seventh game (26 Dec, B's save): 91 bones in 6 stacks, 14 and 15 lots asked, "at most 1: the 6
    bones kept"; nine orders of five bolts in 112 days."""
    nd = _d(s.get("needs"))
    stacks, units = _int(nd.get("bones")) or 0, _int(nd.get("bone_units"))
    if left <= 0 or not on(cfg, "gear_bolt_supply_on") or units is None or units <= stacks or stacks <= 0:
        return left
    return max(left, units * min(left, stacks) // stacks)


def fight_lack(s: dict, cfg: dict) -> str | None:
    """(0.117) "" or how the bolts kept for a fight stand under half of what the armed archers carry; None: not to be told
    (planner_bolts' old way). For planner_quiet: with 0.114's split the range's bolts come and go, and are no gap."""
    rows = _rows(s, cfg)
    if rows is None:
        return None
    g = _d(_d(s.get("military")).get("gear"))
    # (every crossbow the fort has, as planner_military_squads counts them: a squad off duty holds none)
    bows = [_int(g.get(k)) for k in ("ranged_armed", "crossbows_total")]
    armed, want, kept, men = (None if bows == [None, None] else max(b or 0 for b in bows)), 0, 0, 0
    for q in rows:                                   # (the oldest first: a new squad waits for its crossbows, not for bolts)
        n = int(q["members"]) if armed is None else min(int(q["members"]), max(0, armed - men))
        if n <= 0:
            continue
        a, f = q["ammo"], _fight(q, cfg) * n // int(q["members"])
        men, want = men + n, want + f
        kept += min(f, a["reserve_units"] if a["reserve"] > 0 else a["units"])
    if kept * 2 >= want:
        return ""
    return f"{kept} bolts kept for a fight, {men} crossbow soldiers carry {want}"


def _listed(mil: dict) -> int:
    """Bolts on any squad's list, an empty squad's too."""
    return sum(_int(_d(q.get("ammo")).get("units")) or 0 for q in _l(mil.get("squads")) if isinstance(q, dict))


def note_idle(s: dict, memory) -> None:
    """(0.118t) Each cycle: the fewest bolts, of those on no squad's list, that the bridge could not hand out either (`bolts_free`), in
    this spell of IDLE_DAYS and the one before. A stack a hauler carries is back in a day; one that stays so for a whole spell
    (in a dead goblin's quiver, by what the states show) is nobody's."""
    ext, mil = getattr(memory, "ext", None), _d(s.get("military"))
    g, now = _d(mil.get("gear")), abs_tick(s)
    have, free = _int(g.get("bolts")), _int(g.get("bolts_free"))
    if not isinstance(ext, dict) or have is None or free is None or "military" in _d(s.get("_errors")):
        return
    left = max(0, have - held(g) - free - _listed(mil))
    b = _d(ext.get("bolt_idle"))
    store = _int(_d(g.get("bolt_store")).get("units")) is not None
    # The old samples may include bolts the bridge now reports separately.
    if bool(b.get("store")) != store or _int(b.get("from")) is None or not 0 <= now - b["from"] < 2 * IDLE_DAYS * TICKS_PER_DAY:
        b = {"from": now, "low": left, "was": 0}
    elif now - b["from"] >= IDLE_DAYS * TICKS_PER_DAY:
        b = {"from": now, "low": left, "was": b.get("low", 0)}
    ext["bolt_idle"] = dict(b, low=min(b["low"], left), **({"store": True} if store else {}))


def idle_bolts(memory) -> int:
    """Bolts the fort counts and no archer can be given. B, 258-259 (run 231208): 805 in all, 161 with the squad, 2 free: the other 640
    stood for the range's and the fight's supply, nothing was made in five seasons and the range had none."""
    b = _d(_d(getattr(memory, "ext", None)).get("bolt_idle"))
    return max(0, min(_int(b.get("low")) or 0, _int(b.get("was")) or 0))


def candidates(s: dict, g: dict, cfg: dict, memory, members: int, shop: bool, wood: int, low: bool,
               moving: int) -> tuple | None:
    """(what to order, the best first; why one is left out; is it for the range?); None: planner_bolts' own way."""
    rows = _rows(s, cfg)
    if rows is None:
        return None
    from planner_bolts import BOLT_RECIPES, _n, bars_first, practice_lots, wood_lots, wood_rich
    from planner_core import GEAR_METALS
    n, mine = 0, []
    for q in rows:                                   # (a second squad still without crossbows waits: `members` are the first's)
        if not mine or n + int(q["members"]) <= members:
            mine.append(q)
            n += int(q["members"])
    fight = sum(_fight(q, cfg) for q in mine)
    kept = steel = soft = 0                          # each squad by itself: one's bolts beyond its own share lie in no other's quiver
    for q in mine:
        a = q["ammo"]
        # (not split yet: its first bolts are the fight's, metal before all, and no bolt is counted twice)
        split = a["reserve"] > 0
        k = a["reserve_units"] if split else min(a["units"], _fight(q, cfg))
        m = a["train_metal"] if split else max(0, a["train_metal"] - k)
        f, rest = _fight(q, cfg), a["units"] - k - m
        k = min(k, f)
        lent = max(0, min(rest, f // 2 - k))                       # (what gear_bolts_sort fills up to the half with)
        kept, steel, soft = kept + k + lent, steel + min(m, f - k - lent), soft + rest - lent      # steel: sorted onto the reserve next
    new = max(0, available(g) - _listed(_d(s.get("military"))) - idle_bolts(memory))     # made, not handed out yet
    short, said, bars = fight - kept - steel - new, [], _d(g.get("bars"))
    can_carve = _has_shop(_d(s.get("buildings")), "Craftsdwarfs")
    bones = _bones(s, cfg) if can_carve else 0
    logs = wood - int(_n(cfg, "bolts_low_wood_keep") if low else cfg.get("bolt_wood_keep", 10))
    lots = min(wood_lots(memory, cfg, -(-fight // 25) if low else 0), max(0, logs)) if shop else 0
    if shop and logs > 0 and lots <= 0:
        said.append(f"wooden bolts: no lot(s) more, they are to stay under {float(_n(cfg, 'bolts_wood_share')):.0%} of the wood ordered")
    keep = int(_n(cfg, "bolts_low_bars_keep") if low else cfg["bolt_bars_keep"])
    metal = next((m for m in GEAR_METALS if (bars.get(m) or 0) > keep), None) if g.get("forges") else None
    if metal and not low and bars_first(s, cfg):
        metal = None
    most, bone_most = int(cfg.get("bolts_order_max", 10)), int(cfg.get("gear_bolt_bone_max", 20))

    def soft_ones(need: int) -> list:
        w = ("wooden_bolts", min(most, lots, -(-need // 25)), {}, "of wooden bolts")
        b = ("bone_bolts", min(bone_most, bones, -(-need // 5)), {}, "of bone bolts")
        out = [w, b] if b[1] * 5 < 25 and need >= 25 and soft < 25 else [b, w]     # (nearly nothing there: a log before two bones)
        return [c for c in out if c[1] > 0]

    if short >= 13 and (metal or kept < fight / 2):
        out = [("metal_bolts", min(most, -(-short // 25), int(bars[metal]) - keep), {"material": f"INORGANIC:{metal}"},
                f"in {metal.lower()}")] if metal else []
        if moving > 0:                               # an order for the range goes on: metal beside it when the fight is half bare
            busy = any(isinstance(o, dict) and o.get("recipe") == "metal_bolts" and (_int(o.get("amount_left")) or 0) > 0
                       for o in _l(s.get("orders")))
            return ([] if busy or kept >= fight / 2 else out), said, False
        return out + soft_ones(short), said, False
    if moving > 0:
        return [], said, True
    want = sum(min(int(q["members"]) * int(cfg.get("gear_bolt_range", 25)), q["ammo"]["wanted"] - _fight(q, cfg)) for q in mine)
    year = _d(s.get("date")).get("year")
    need = min(want - soft - new, int(25 * practice_lots(memory, members, cfg, year)))
    assert set(PER_LOT) <= set(BOLT_RECIPES)
    if shop and wood_rich(s, memory, cfg, wood):
        end = int(_n(cfg, "bolts_wood_rich_end"))
        more = stock_lots(cfg, wood, end)            # (0.118, on trial) what lies there, not a share of the orders
        if more is None:
            more = min(wood_lots(memory, cfg, 0, float(_n(cfg, "bolts_wood_rich_share"))), wood - end)
        if more > lots:
            lots, said = more, []                    # (`soft_ones` reads it)
    return (soft_ones(need) if need >= 5 else []), said, True


# --- the measure: bolts shot and skill gained a season ------------------------------------------------------

def _state(s: dict) -> dict | None:
    rows = [q for q in _l(_d(s.get("military")).get("squads"))
            if isinstance(q, dict) and is_ranged(q) and (_int(q.get("members")) or 0) > 0 and isinstance(q.get("ammo"), dict)]
    have = _int(_d(_d(s.get("military")).get("gear")).get("bolts"))
    if not rows or have is None or "military" in _d(s.get("_errors")):
        return None
    n = sum(int(q["members"]) for q in rows)
    bows = [(float(_d(q.get("power"))["bow"]), int(q["members"])) for q in rows
            if isinstance(_d(q.get("power")).get("bow"), (int, float))]
    marks = [(q["range"], int(q["members"])) for q in rows if isinstance(_d(q.get("range")).get("xp"), (int, float))]      # (0.118)
    men, has = ([_int(r.get(k)) for r, _ in marks] for k in ("shooting", "stocked"))
    return {"xp": round(sum(r["xp"] * m for r, m in marks) / sum(m for _, m in marks), 1) if len(marks) == len(rows) else None,
            # (0.118n) of every squad, or it is no count: one of two read as half the men at the targets
            "at": sum(men) if len(men) == len(rows) and None not in men else None,
            "has": sum(has) if has and len(has) == len(rows) and None not in has else None,     # (0.118y)
            "rest": 2 * sum(int(q["members"]) for q in rows if resting(q)) >= n,          # (0.118n2) on its month off: no archer of a mind to shoot
            "have": have, "members": n, "bow": round(sum(b * m for b, m in bows) / sum(m for _, m in bows), 2) if bows else None,
            "calm": s.get("civ_alert") is not True and not any(q.get("orders") for q in rows),
            "range": sum(max(0, (_int(q["ammo"].get("units")) or 0) - (_int(q["ammo"].get("reserve_units")) or 0)) for q in rows),
            "metal": sum(_int(q["ammo"].get("train_metal")) or 0 for q in rows)}


def note_shot(s: dict, memory, cfg: dict) -> None:
    """Each cycle: the stock's falls while no bow squad is out are the range's; its rises what was made."""
    ext, st = getattr(memory, "ext", None), _state(s)
    if not isinstance(ext, dict) or st is None or not on(cfg, "gear_bolt_supply_on"):
        return
    now = abs_tick(s)
    season = now // (84 * TICKS_PER_DAY)
    b = _d(ext.get("bolt_shot"))
    if b.get("season") != season or now < (_int(b.get("tick")) or 0):
        done = {k: b.get(k) for k in ("season", "since", "tick", "shot", "fought", "came", "dry", "looks", "metal", "bow0", "bow", "members",
                                       "thin", "rest", "at", "has", "seen", "xp0", "xp", "members0")} \
            if isinstance(b.get("season"), int) and b["season"] < season else None
        b = {"season": season, "since": now, "shot": 0, "fought": 0, "came": 0, "dry": 0, "looks": 0, "metal": 0,
             "bow0": st["bow"], "have": st["have"], "thin": 0, "rest": 0, "at": 0, "seen": 0, "xp0": st["xp"], "members0": st["members"], **({"done": done} if done else {})}
    d = st["have"] - b.get("have", st["have"])
    k = "came" if d > 0 else "shot" if st["calm"] else "fought"
    b[k] = b.get(k, 0) + abs(d)
    b["looks"] += 1
    b["dry"] += st["range"] < 5                       # looks with nothing for the range
    b["thin"] = b.get("thin", 0) + (st["range"] < THIN * st["members"])      # (0.118) fewer than five a man
    b["rest"] = b.get("rest", 0) + st["rest"]
    if st["at"] is not None:
        b["at"], b["seen"] = b.get("at", 0) + st["at"], b.get("seen", 0) + 1
        if st["has"] is not None:
            b["has"] = b.get("has", 0) + st["has"]
    b["metal"] = max(b["metal"], st["metal"])         # the most metal seen on the range's entry
    b.update(have=st["have"], bow=st["bow"], xp=st["xp"], members=st["members"], tick=now)
    ext["bolt_shot"] = b


def journal_line(memory) -> dict | None:
    """Once, when a season is over: what was shot in it, and what it taught."""
    b = _d(_d(getattr(memory, "ext", None)).get("bolt_shot"))
    r = b.pop("done", None)
    if not isinstance(r, dict) or not r.get("looks"):
        return None
    f, t = r.get("bow0"), r.get("bow")
    return {"kind": "bolts_season", "year": r["season"] // 4, "season": r["season"] % 4, "archers": r.get("members"),
            "days": round((r["tick"] - r["since"]) / TICKS_PER_DAY), "shot_at_range": r["shot"], "gone_in_fights": r["fought"],
            "made": r["came"], "range_dry_pct": round(100 * r["dry"] / r["looks"]), "metal_at_range_most": r["metal"],
            "bow_from": f, "bow_to": t, "bow_gain": round(t - f, 2) if f is not None and t is not None else None,
            **season_words(r, (r["tick"] - r["since"]) / TICKS_PER_DAY)}
