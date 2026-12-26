"""The game's word on stock (0.110, 1.10): a heap DF refuses is no stock.

The night of 24 Dec: 24 magnetite boulders were counted in fort A for years while each of 17 smelting orders came to
nothing; the largest heap of the best metal always won, so it was asked for again and its hematite and limonite waited.
The same with hematite in B (10 of 19), limonite in F (7 of 11), picture jasper in A (19 of 20: "Cut picture jasper:
Needs gem rough picture jaspers", 7 on the books), plant thread (22 weaves never touched), animals to shear.

One book (memory.ext["stock_word"]) of heaps, each "kind:what" (ore:MAGNETITE, rough:INORGANIC:ONYX, cut:, coal:, thread:plant,
cloth:yarn, hides, wool, milk, bars:IRON). A heap is written off when the dwarves dropped its job for want of it twice
within a fortnight ("Needs ..."; the open order for it had not moved meanwhile), or when an order for it was given up
untouched though it had a job somebody could have taken. What was counted then is left out for a while (DAYS, twice as
long each time in a row, 112 days at most); what comes after counts, so new ore is smelted at once. The next heap is
taken in the same cycle and the order for the dead one goes, without holding the recipe.

Not while the civilians are kept in or shortly after: then "needs" says only that the goods lie outside. Never logs: the
report counts those in reach already (wood_reach). The masons' stone has its own rule (planner_stone_word).

apply() writes the report the rules read: industry.ore_stock_by, ore_stock, the coal, trade.rough_gem and cut_gem lose
the dead heaps (the bridge's count stays in `counted`); the rest is left out by the order check (`dead`).
`orders_stock_word_on` False: every count as the bridge gives it, a stuck order holds its recipe in any material.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core_base import TICKS_PER_DAY, abs_tick
from util import int_or_none as _int

BOOK = "stock_word"
CONFIG = {
    "orders_stock_word_on": True,
    "orders_stock_word_min": 2,             # refusals within orders_stock_word_window days that write a heap off
    "orders_stock_word_window": 14,
    "orders_stock_word_max_days": 112,
}
DAYS = {"ore": 28, "coal": 28, "rough": 28, "cut": 28, "bars": 7}      # the first time; 14 for the rest (made anew all the time)
AGAIN_DAYS = 90                 # refused again so soon after a heap's time was over: twice as long
SHUT_DAYS = 3                   # the bridge's rows of refusals reach so far back
KEEP = 60
COAL = {"coke_bituminous": "COAL_BITUMINOUS", "coke_lignite": "LIGNITE"}
MOOT = ("ore", "coal", "rough", "cut")      # heaps that stand for one another: the write-off is the whole hold
OWN = ("mood", "mandate")       # a life, or a noble's patience, hangs on these orders: never held or taken off for a heap
BY_MATERIAL = {"smelt_ore": "ore", "cut_gems": "rough", "encrust_goods": "cut", "encrust_furniture": "cut"}
SUPPLY = {"tan_hide": "hides", "shear_creature": "wool", "milk_creature": "milk"}


def on(cfg) -> bool:
    return _d(cfg).get("orders_stock_word_on", True) is not False


def heap_of(recipe, material=None) -> str | None:
    """The heap an order takes from; None: not one this book keeps (logs, stone, seeds)."""
    r, mat = str(recipe or ""), str(material or "")
    if r in BY_MATERIAL:
        kind = BY_MATERIAL[r]
        name = mat.split(":", 1)[1] if kind == "ore" and mat.startswith("INORGANIC:") else mat
        return f"{kind}:{name}" if name else None
    if r in COAL:
        return f"coal:{COAL[r]}"
    if r in SUPPLY:
        return SUPPLY[r]
    from order_check import order_needs
    need = order_needs(r, {"material": material})["input"]
    if need and need[0].split(":", 1)[0] in ("thread", "cloth", "bars") and ":" in need[0]:
        return need[0]
    return None


def counted(heap: str, s: dict) -> int | None:
    """What the bridge counts of it, dead or not."""
    kind, _, name = heap.partition(":")
    if kind == "ore":
        ind = _d(s.get("industry"))
        by = ind.get("counted") if "counted" in ind else ind.get("ore_stock_by")
        return None if not isinstance(by, dict) else _int(_d(by.get(name)).get("n")) or 0
    if kind == "coal":
        su = _d(s.get("stone_use"))
        by = su.get("counted_coal") if "counted_coal" in su else su.get("economic")
        return None if not isinstance(by, dict) else _int(_d(by.get(name)).get("n")) or 0
    if kind in ("rough", "cut"):
        by = _d(s.get(BOOK)).get(kind)
        if isinstance(by, dict) and (name in by or _gem_row(s, kind).get("token") != name):     # (0.111) else one the trade
            # section counts and this one leaves out (in a forbidden bin): its count, or it could never be written off
            return _int(_d(by.get(name)).get("n")) or 0
        g = _gem_row(s, kind)
        return _int(g.get("n")) if g.get("token") == name else None
    sup = _d(s.get("supplies"))
    if kind == "wool":
        return _int(sup.get("shearable_ready"))
    if kind == "milk":
        return _int(_d(s.get("herd")).get("milk_now"))
    if kind == "hides":
        return _int(sup.get("hides"))
    from order_check import _gross
    return _gross(heap, s)


def _gem_row(s: dict, kind: str) -> dict:
    tr = _d(s.get("trade"))
    return _d(tr.get("counted_" + kind) if "counted_" + kind in tr else tr.get(kind + ("_gem")))


def _words(heap: str) -> tuple:
    """(words that must all stand in the refusal's reason, words of which one must stand in the job's name; () any job)"""
    kind, _, name = heap.partition(":")
    mat = name.rsplit(":", 1)[-1].lower().replace("_", " ").split()
    if kind == "ore":
        return mat, ("smelt",)
    if kind == "coal":
        return (["bituminous"] if "bituminous" in mat else mat), ("coke",)
    if kind == "rough":
        return [*mat, "rough"], ("cut ",)
    if kind == "cut":
        return mat, ("encrust",)
    if kind == "wool":
        return [], ("shear",)
    if kind == "milk":
        return [], ("milk ",)
    if kind == "hides":
        return [], ("tan ",)
    if kind == "bars":
        return [*mat, "bars"], ()
    return [name, kind], ()


def refused(heap: str, row: dict) -> bool:
    """DF's cancel row ("Cut picture jasper", "Needs gem rough picture jaspers") names this heap."""
    job, why = str(row.get("job")).lower(), str(row.get("why")).lower()
    if not why.startswith("needs") and not why.startswith("no creature") or heap == "milk" and "bucket" in why:
        return False
    must, one = _words(heap)
    # the goods in the reason: "Smelt magnetite ore: Needs refined coal" is a word on the fuel, not on the ore
    return all(w in why for w in must) and (not one or any(w in f"{job} " for w in one))


def write_off(memory, heap: str, s: dict, now: int, why: str, cfg: dict, seen: int | None = None) -> dict | None:
    """The heap as it is counted now is no stock for a while."""
    n = counted(heap, s)
    if not n:
        return None
    dead = min(n, seen) if seen else n
    heaps = memory.ext.setdefault(BOOK, {}).setdefault("heaps", {})
    old = _d(heaps.get(heap))
    times = 1
    if _int(old.get("until")) is not None and 0 <= now - old["until"] <= AGAIN_DAYS * TICKS_PER_DAY:
        times = (_int(old.get("times")) or 1) + 1
    elif _int(old.get("until")) is not None and now < old["until"]:
        times = _int(old.get("times")) or 1
    first = DAYS.get(heap.split(":", 1)[0], 14)
    days = min(int(_d(cfg).get("orders_stock_word_max_days", 112)), first * 2 ** (times - 1))
    heaps[heap] = {"dead": dead, "at": now, "until": now + days * TICKS_PER_DAY, "times": times, "why": why[:90]}
    for k in sorted(heaps, key=lambda k: _int(_d(heaps[k]).get("at")) or 0)[:-KEEP]:
        del heaps[k]
    return heaps[heap]


def _dead(memory, now: int) -> dict:
    return {k: r for k, r in _d(_d(_d(getattr(memory, "ext", None)).get(BOOK)).get("heaps")).items()
            if _int(_d(r).get("until")) is not None and _int(r.get("at")) is not None and r["at"] <= now < r["until"]}


def _open(s: dict) -> list:
    return [o for o in _l(s.get("orders")) if isinstance(o, dict) and o.get("by_ai") and not o.get("repeats")
            and (_int(o.get("amount_left")) or 0) > 0]


def _shut_in(s: dict, book: dict, now: int) -> bool:
    kept = _int(_d(_d(s.get("society")).get("weather_keep_in")).get("members")) or 0
    if s.get("civ_alert") is True or kept > 0:
        book["shut_in"] = now
    at = _int(book.get("shut_in"))
    return at is not None and 0 <= now - at <= SHUT_DAYS * TICKS_PER_DAY


def note(s: dict, state: dict, memory, cfg: dict) -> list:
    """Once a report, before planning: refusals read, the counts written. Returns notes."""
    if memory is None:
        return []
    if not on(cfg):
        memory.ext.pop(BOOK, None)
        _restore(s, state)
        return []
    from planner_stone_word import reach_on
    now, notes = abs_tick(s), []
    book = memory.ext.setdefault(BOOK, {})
    said = book.setdefault("said", {})
    if not _shut_in(s, book, now) and "orders" not in _d(s.get("_errors")):
        rows = [r for r in _l(_d(s.get("mood_help")).get("cancels")) if isinstance(r, dict) and _int(r.get("tick")) is not None
                and r["tick"] <= now]
        dead = _dead(memory, now)
        for o in _open(s) if rows else ():
            heap = heap_of(o.get("recipe"), o.get("material"))
            if not heap or heap in dead and (not reach_on(cfg)
                                             or (counted(heap, s) or 0) <= (_int(dead[heap].get("dead")) or 0)):
                continue                                # (0.111: what came to a dead heap since can be turned down too)
            since = _int(_d(_d(getattr(memory, "order_watch", None)).get(str(o.get("id")))).get("since"))
            hits = [r for r in rows if refused(heap, r) and since is not None and r["tick"] >= since
                    and (heap not in dead or r["tick"] > dead[heap]["at"])]
            if not hits:
                continue
            last, e = max(r["tick"] for r in hits), _d(said.get(heap))
            if (_int(e.get("tick")) is None or e["tick"] < since        # (it made something since, or is another order)
                    or not 0 <= now - e["tick"] <= CFG(cfg, "window") * TICKS_PER_DAY):
                e = {}
            if last > (_int(e.get("tick")) or -1):
                # the bridge's row sums three days of refusals: at its first sight all of them, then one each time it moves
                n = (_int(e.get("n")) or 0) + (1 if e else max(1, sum(_int(r.get("n")) or 1 for r in hits)))
                said[heap] = e = {"tick": last, "n": n}
            if (_int(e.get("n")) or 0) >= CFG(cfg, "min"):
                r = write_off(memory, heap, s, now, max(hits, key=lambda r: r["tick"])["why"], cfg)
                if r:
                    said.pop(heap, None)
                    dead[heap] = r
                    notes.append(f"the dwarves dropped the jobs on {words(heap)} ({r['why']}) though {r['dead']} are on the "
                                 f"books: left out for {(r['until'] - now) // TICKS_PER_DAY} days, the next heap is tried")
        for k in [k for k, e in said.items() if not 0 <= now - (_int(_d(e).get("tick")) or 0) <= CFG(cfg, "window") * TICKS_PER_DAY]:
            del said[k]
    apply(s, state, memory, now, cfg)
    return notes


def CFG(cfg, k):
    k = "orders_stock_word_" + k
    return int(_d(cfg).get(k, CONFIG[k]))


def words(heap: str) -> str:
    kind, _, name = heap.partition(":")
    name = name.rsplit(":", 1)[-1].lower().replace("_", " ")
    return {"ore": f"{name} ore", "coal": name, "rough": f"rough {name}", "cut": f"cut {name}", "wool": "animals to shear",
            "milk": "animals to milk", "hides": "hides"}.get(kind, f"{name} {kind}")


def _put(s: dict, state: dict, section: str, value: dict) -> None:
    s[section] = state[section] = value


def _restore(s: dict, state: dict) -> None:
    """The counts as the bridge gave them (the switch off, or the same report read again)."""
    ind, su, tr = _d(s.get("industry")), _d(s.get("stone_use")), _d(s.get("trade"))
    if "counted" in ind:
        by = ind["counted"]
        _put(s, state, "industry", {k: v for k, v in ind.items() if k not in ("counted", "counted_all")}
             | {"ore_stock_by": by, "ore_stock": ind.get("counted_all")})
    if "counted_coal" in su:
        _put(s, state, "stone_use", {k: v for k, v in su.items() if k != "counted_coal"} | {"economic": su["counted_coal"]})
    if any(k in tr for k in ("counted_rough", "counted_cut")):
        new = {k: v for k, v in tr.items() if k not in ("counted_rough", "counted_cut")}
        for kind in ("rough", "cut"):
            if "counted_" + kind in tr:
                new[kind + "_gem"] = tr["counted_" + kind]
        _put(s, state, "trade", new)
    ind = _d(s.get("industry"))
    if "counted_flux" in ind:
        _put(s, state, "industry", {k: v for k, v in ind.items() if k != "counted_flux"} | {"flux_stock": ind["counted_flux"]})
    su = _d(s.get("supplies"))
    if "counted_thread" in su:
        _put(s, state, "supplies", {k: v for k, v in su.items() if k != "counted_thread"} | {"thread_kinds": su["counted_thread"]})
    st = _d(s.get("stocks"))
    if "counted_rough_gems" in st:
        _put(s, state, "stocks", {k: v for k, v in st.items() if k != "counted_rough_gems"} | {"rough_gems": st["counted_rough_gems"]})
    if "counted_cloth" in _d(s.get("supplies")):
        su = s["supplies"]
        _put(s, state, "supplies", {k: v for k, v in su.items() if k != "counted_cloth"} | {"cloth_kinds": su["counted_cloth"]})
    mil = _d(s.get("military"))
    if "counted_bars" in _d(mil.get("gear")):
        g = mil["gear"]
        _put(s, state, "military", {**mil, "gear": {k: v for k, v in g.items() if k != "counted_bars"} | g["counted_bars"]})
    if "dead" in _d(s.get(BOOK)):
        _put(s, state, BOOK, {k: v for k, v in s[BOOK].items() if k not in ("dead", "out")})


def _reach_totals(s: dict, state: dict) -> None:
    """(0.111) Flux and the rough gems' total by what a citizen can walk to, thread by what a loom takes. The bridge's flux counted the walls too: B's
    pig iron and steel waited for 12 blocks of dolomite and chalk of which none could be had."""
    sw, ind, st = _d(s.get(BOOK)), _d(s.get("industry")), _d(s.get("stocks"))
    reach, have = _int(_d(sw.get("flux")).get("reach")), _int(ind.get("flux_stock"))
    if reach is not None and have is not None and reach < have:
        _put(s, state, "industry", {**ind, "flux_stock": reach, "counted_flux": have})
    # thread a suture was cut from: no loom takes it (25 Dec, B: 3 plant threads, all 3 short, "Needs 1 unused collected
    # plant thread", the order dropped and placed again)
    su = _d(s.get("supplies"))
    kinds, short = _d(su.get("thread_kinds")), _d(su.get("thread_short"))
    whole = {k: max(0, v - (_int(short.get(k)) or 0)) if _int(v) is not None else v for k, v in kinds.items()}
    if whole != kinds:
        _put(s, state, "supplies", {**su, "thread_kinds": whole, "counted_thread": kinds})
    _made_away(s, state, _d(sw.get("away")))
    rows, have = [_d(v) for v in _d(sw.get("rough")).values()], _int(st.get("rough_gems"))
    if have is not None and rows and all(_int(v.get("reach")) is not None and _int(v.get("n")) is not None for v in rows):
        out = sum(max(0, v["n"] - v["reach"]) for v in rows)
        if out:
            _put(s, state, "stocks", {**st, "rough_gems": max(0, have - out), "counted_rough_gems": have})


def _less(kinds: dict, away: dict) -> dict:
    """The counts without those no job gets (by how many are away, not how many are in reach: what is made after the look counts)."""
    new = {k: max(0, v - (_int(away.get(k)) or 0)) if _int(v) is not None else v for k, v in kinds.items()}
    return new if new != kinds else kinds


def _made_away(s: dict, state: dict, away: dict) -> None:
    """(0.118) One count for all who ask: bars, cloth and thread in a forbidden bin, or where nobody walks, are none (games 7 and 8, fort B:
    a zinc bar was asked for in each of five runs, "Needs 1 zinc bars")."""
    su = _d(s.get("supplies"))
    for kind, key in (("cloth", "counted_cloth"), ("thread", "counted_thread")):
        kinds = _d(su.get(kind + "_kinds"))
        new = _less(kinds, _d(away.get(kind)))
        if new is not kinds:
            su = {**su, kind + "_kinds": new, key: su.get(key, kinds)}
            _put(s, state, "supplies", su)
    mil, gone = _d(s.get("military")), _d(away.get("bars"))
    g = _d(mil.get("gear"))
    was = {k: g[k] for k in ("bars", "all_bars") if isinstance(g.get(k), dict)}
    now = {k: {m: n for m, n in _less(v, gone).items() if n} for k, v in was.items()}
    if _int(g.get("pig_iron")) and _int(gone.get("PIG_IRON")):
        was["pig_iron"], now["pig_iron"] = g["pig_iron"], max(0, g["pig_iron"] - gone["PIG_IRON"])
    if gone and now != was:
        _put(s, state, "military", {**mil, "gear": {**g, **now, "counted_bars": was}})


def apply(s: dict, state: dict, memory, now: int, cfg: dict | None = None) -> None:
    _restore(s, state)
    from planner_stone_word import reach_on
    by_reach = reach_on(cfg)
    if by_reach:
        _reach_totals(s, state)
    dead = _dead(memory, now)
    sw = _d(s.get(BOOK))
    ind = _d(s.get("industry"))
    by = ind.get("ore_stock_by")
    if isinstance(by, dict) and by:
        new, gone = {}, 0
        for ore, v in by.items():
            n = _int(_d(v).get("n"))
            if n is None:
                new[ore] = v
                continue
            d = min(n, _int(_d(dead.get(f"ore:{ore}")).get("dead")) or 0)
            left = n - d
            row = _d(_d(sw.get("ore")).get(ore))        # in reach; else free by its own flags and its bin's
            reach = _int(row.get("reach")) if "reach" in row else _int(row.get("n"))
            if by_reach and not row and isinstance(sw.get("ore"), (dict, list)):
                reach = 0                               # (0.111) the bridge saw all and none free: in a forbidden bin (none at all: [])
            gone += d                                   # (what only lies out of reach is still the fort's: no more of it is mined)
            if reach is not None:
                if by_reach:                            # (0.111) ore nobody can walk to keeps no vein from being mined
                    gone += max(0, left - reach)
                left = min(left, reach)
            if left > 0:
                new[ore] = {**v, "n": left}
        if new != by:
            all_ = _int(ind.get("ore_stock"))
            _put(s, state, "industry", {**ind, "ore_stock_by": new, "counted": by, "counted_all": ind.get("ore_stock"),
                                        "ore_stock": max(0, all_ - gone) if all_ is not None else ind.get("ore_stock")})
    su = _d(s.get("stone_use"))
    econ = su.get("economic")
    if isinstance(econ, dict) and any(k.startswith("coal:") for k in dead):
        new = {}
        for k, v in econ.items():
            n, d = _int(_d(v).get("n")), _int(_d(dead.get(f"coal:{k}")).get("dead")) or 0
            if n is None or not d:
                new[k] = v
            elif n > d:
                new[k] = {**v, "n": n - d}
        if new != econ:
            _put(s, state, "stone_use", {**su, "economic": new, "counted_coal": econ})
    tr = s.get("trade")
    if isinstance(tr, dict):
        new = dict(tr)
        for kind in ("rough", "cut"):
            _gems(new, kind, sw.get(kind), dead, by_reach)
        if new != tr:
            _put(s, state, "trade", new)
    if isinstance(s.get(BOOK), dict) or dead:
        _put(s, state, BOOK, {**{k: v for k, v in sw.items()}, "dead": {k: _int(r.get("dead")) or 0 for k, r in dead.items()},
                              "out": sorted(dead)})


def _gems(tr: dict, kind: str, by, dead: dict, strict: bool = True) -> None:
    """The commonest gem a dwarf takes, not the commonest counted."""
    key, row = kind + "_gem", _d(tr.get(kind + "_gem"))
    if isinstance(by, dict) and by:
        best = None
        for tok, v in by.items():
            n = _int(_d(v).get("n")) or 0
            left = n - min(n, _int(_d(dead.get(f"{kind}:{tok}")).get("dead")) or 0)
            reach = _int(_d(v).get("reach"))
            left = left if reach is None else min(left, reach)
            if left > 0 and (best is None or (left, tok) > (best[1], best[0])):
                best = (tok, left)
        own = _d(by.get(row.get("token")))
        if (best and row and (own or not strict) and not _d(dead.get(f"{kind}:{row.get('token')}")) and best[1] <= (_int(row.get("n")) or 0)
                and (_int(own.get("reach")) is None or own["reach"] >= best[1])):
            return                                      # (none better than the bridge's own: its choice stands)
        new = {**row, "token": best[0], "n": best[1]} if best and row else None
    else:
        d = _int(_d(dead.get(f"{kind}:{row.get('token')}")).get("dead")) or 0
        if not row or not d:
            return
        n = (_int(row.get("n")) or 0) - d
        new = {**row, "n": n} if n > 0 else None
    if not row:
        return
    tr["counted_" + kind] = row
    if new is None:
        tr.pop(key, None)
    else:
        tr[key] = new


def left_of(heap: str | None, s: dict) -> int | None:
    """What an order may take of it now; None: not a heap written off (the other checks decide)."""
    d = _int(_d(_d(s.get(BOOK)).get("dead")).get(heap)) if heap else None
    if not d:
        return None
    n = counted(heap, s)
    return None if n is None else max(0, n - d)


def _spoken(heap: str, recipe, s: dict, cfg: dict, extra=()) -> int:
    """What the AI's open orders (and this cycle's) take of it."""
    from order_check import _claimed
    if heap.startswith("bars:"):
        from planner_gear_now import bars_yield
        return _claimed(heap, s, cfg, extra, None, bars_yield(str(recipe or ""), s, cfg))
    return (sum(_int(o.get("amount_left")) or 0 for o in _open(s) if heap_of(o.get("recipe"), o.get("material")) == heap)
            + sum(_int(a.get("amount")) or 0 for a in extra if heap_of(a.get("recipe"), a.get("material")) == heap))


def order_held(p, s: dict, cfg: dict, extra=()) -> str | None:
    """Why this order would come to nothing: its heap is written off. Not a mood's own order (a life hangs on it)."""
    a = p.action
    if not on(cfg) or p.rule in OWN:
        return None
    heap = heap_of(a.get("recipe"), a.get("material"))
    left = left_of(heap, s)
    if left is None:
        return None
    if left > 0:
        from order_check import order_needs             # (two bars a weapon; what other orders take is theirs)
        need = order_needs(a.get("recipe"), a, cfg)["input"]
        per = max(1, need[1]) if need and need[0] == heap else 1
        n = (left - _spoken(heap, a.get("recipe"), s, cfg, extra)) // per
        if n < 1:
            return (f"{p.rule}: no {a.get('recipe')} order: {left} {words(heap)} are left that the dwarves didn't turn down, "
                    f"spoken for or fewer than one takes ({per})")
        if isinstance(a.get("amount"), int) and a["amount"] > n:
            p.action = dict(a, amount=n)
        return None
    return (f"{p.rule}: no {a.get('recipe')} order: the dwarves turned down the {words(heap)} there is; "
            "ordered again when more comes or its time is over")


def drop_rule(s: dict, ctx, proposals: list, notes: list) -> None:
    """The open order for a heap just written off goes now, not at 28 days, and its recipe is not held. And once a heap,
    a look at what holds it (stock_look, reads only)."""
    from planner_core import Proposal
    m, cfg = ctx.memory, ctx.cfg
    if m is None or not on(cfg) or "orders" in _d(s.get("_errors")):
        return
    taken = {p.action.get("order_id") for p in proposals if p.action.get("type") == "cancel_work_order"}
    own = {str(i) for i in _l(_d(m.ext.get(BOOK)).get("own"))}
    for o in _open(s):
        heap = heap_of(o.get("recipe"), o.get("material"))
        if left_of(heap, s) != 0 or _int(_d(o.get("jobs")).get("working")) or o.get("id") in taken \
                or str(o.get("id")) in own:
            continue
        proposals.append(Proposal("stock_word", {"type": "cancel_work_order", "order_id": o.get("id")},
                                  f"the {o.get('recipe')} order waits for {words(heap)} the dwarves turned down: taken off, "
                                  "so that the next heap has its turn", 3))
        break
    book = _d(m.ext.get(BOOK))
    if not isinstance(_d(s.get(BOOK)).get("ore"), dict):
        return                                          # an older bridge: no stock_look
    bars_too = _d(s.get(BOOK)).get("bars_look") is True       # (0.118)
    for heap, r in sorted(_dead(m, abs_tick(s)).items()):
        kind, _, name = heap.partition(":")
        if kind == "coal":
            kind = "ore"
        if kind in ("ore", "rough", "cut", *(("bars",) if bars_too else ())) and _d(book.get("looked")).get(heap) != r.get("at"):
            proposals.append(Proposal("stock_look", {"type": "stock_look", "list": kind, "material": name},
                                      f"{r.get('dead')} {words(heap)} counted and turned down ({r.get('why')}): "
                                      "see where they lie and what holds them", 7))
            return


def record(action: dict, reply: dict, memory, now: int) -> None:
    if (action.get("type") != "stock_look" or action.get("dry_run") or memory is None or _d(reply).get("ok") is not True
            or _d(reply).get("dry_run")):
        return                                          # (refused: the refusals' own waits see to the next try)
    book = memory.ext.setdefault(BOOK, {})
    for heap, r in _d(book.get("heaps")).items():
        kind, _, name = heap.partition(":")
        if name == action.get("material") and ("ore" if kind == "coal" else kind) == action.get("list"):
            book.setdefault("looked", {})[heap] = _d(r).get("at")
    book["looked"] = {k: v for k, v in _d(book.get("looked")).items() if k in _d(book.get("heaps"))}


def note_own(p, reply: dict, s: dict, memory, cfg: dict) -> None:
    """record(): a mood's or a mandate's order was placed. The report doesn't say whose an order is; drop_rule must know."""
    if p.rule not in OWN or p.action.get("type") != "work_order" or _d(reply).get("order_id") is None or not on(cfg):
        return
    book, open_ = memory.ext.setdefault(BOOK, {}), {str(o.get("id")) for o in _open(s)}
    book["own"] = [i for i in _l(book.get("own")) if i in open_][-40:] + [str(reply["order_id"])]


# --- holds by recipe and material -----------------------------------------------------

def note_stuck(memory, recipe, material, order: dict | None, s: dict, now: int, cfg: dict) -> None:
    """An order given up as stuck: which material it was in, and its heap written off when nothing of it was ever taken
    though somebody could have (a labour nobody has says nothing of the stock)."""
    if memory is None or not on(cfg):
        return
    book = memory.ext.setdefault(BOOK, {})
    mats = book.setdefault("stuck", {}).setdefault(str(recipe), {})
    prev = _d(mats.get(_mat(material)))
    again = _int(prev.get("tick")) is not None and 0 <= now - prev["tick"] < int(_d(cfg).get("stuck_again_days", 90)) * TICKS_PER_DAY
    oid = _d(order).get("id")
    mats[_mat(material)] = {"tick": now, "id": oid, "n": (_int(prev.get("n")) or 1) + (oid is None or prev.get("id") != oid) if again else 1}
    for r in list(book["stuck"]):
        book["stuck"][r] = {k: v for k, v in _d(book["stuck"][r]).items() if now - (_int(v.get("tick")) or 0) < 336 * TICKS_PER_DAY}
        if not book["stuck"][r]:
            del book["stuck"][r]
    o, j = _d(order), _d(_d(order).get("jobs"))
    heap = heap_of(recipe, material)
    if (heap and heap.split(":", 1)[0] != "bars" and _int(o.get("amount_left")) and o.get("amount_left") == o.get("amount_total")
            and (_int(j.get("n")) or 0) > 0 and (_int(j.get("holders")) or 0) > 0 and not _int(j.get("working"))
            and not _int(j.get("suspended")) and not (j.get("permitted") or j.get("min_skill") or j.get("max_skill"))
            and (heap.split(":", 1)[0] in MOOT or _d(s.get("order_hands")).get("luxury_waits") is not True)  # (nobody had time;
            # an ore is left out all the same: the next one takes its place)
            and not _shut_in(s, book, now) and _nothing_else(recipe, material, o, s, cfg)):
        write_off(memory, heap, s, now, "an order for it was given up with nothing made", cfg)


def _nothing_else(recipe, material, o: dict, s: dict, cfg: dict) -> bool:
    """No fuel, bench or worker was missing: then the goods are what the dwarves passed over."""
    from order_check import order_feasible
    return order_feasible(recipe, s, {"material": material}, cfg, exclude_id=o.get("id")).get("missing") in (None, "inputs")


def heap_frees(memory, action: dict, tick, s: dict, cfg: dict) -> bool:
    """The heap of the order that got stuck at `tick` was written off for it, and there is some again (new ore came, or
    its time is over): the write-off was the hold. A second one on the recipe would keep the best heap chosen and
    never smelted, and the next heap waiting behind it."""
    if not on(cfg) or _int(tick) is None:
        return False
    heap = heap_of(action.get("recipe"), action.get("material"))
    if not heap or heap.split(":", 1)[0] not in MOOT:
        return False
    r = _d(_d(_d(_d(getattr(memory, "ext", None)).get(BOOK)).get("heaps")).get(heap))
    return _int(r.get("at")) is not None and r["at"] >= tick and left_of(heap, s) != 0


def _mat(material) -> str:
    m = str(material or "").upper()
    return m if m.startswith("INORGANIC:") else ""


def hold_for(memory, action: dict, sc: dict, s: dict, cfg: dict) -> dict:
    """select()'s hold after a stuck order (`sc`: {tick, n} of the recipe), for this material alone; and smelting is not
    held longer and longer while the fort is short of metal."""
    if not sc or not on(cfg):
        return sc
    recipe, mat = str(action.get("recipe")), _mat(action.get("material"))
    mats = _d(_d(_d(_d(getattr(memory, "ext", None)).get(BOOK)).get("stuck")).get(recipe))
    if any(_int(_d(v).get("tick")) == sc.get("tick") for v in mats.values()):
        sc = dict(mats[mat]) if mat in mats else {}
        if sc and heap_frees(memory, action, sc.get("tick"), s, cfg):
            sc = {}
    if sc and recipe in ("smelt_ore", "pig_iron", "steel") and metal_short(s, cfg):
        sc = dict(sc, n=1)
    return sc


def metal_short(s: dict, cfg: dict) -> bool:
    bars = _d(_d(s.get("military")).get("gear")).get("bars")
    return isinstance(bars, dict) and sum(v for v in bars.values() if _int(v)) < int(_d(cfg).get("smelt_when_bars_below", 20))
