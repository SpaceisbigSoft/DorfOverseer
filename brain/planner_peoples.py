"""(0.111, 4.2 and 4.3) The peoples whose caravans could come: met, asked to trade, asked for more.

Four forts, seven years each: "every nearby site the messenger can reach is in contact or said no", with two human
kingdoms of 72 and 123 sites 21 and 28 tiles away that had never heard of the fort. Make contact read only the
missions report's eight nearest sites, seven of them monuments. And of the messenger's other errands the first that
fitted won, every time: once "improve trade" fitted one people, "open trade" was never asked of any, and the elves'
trade was never spoken of while the humans' towns lay nearer.

  * contact   the peoples' own towns, halls and retreats (raid_sites) are candidates too, one a people; one every
              peoples_contact_days whatever the fort's character, unless it doesn't trade at all (the hermits);
  * errands   in turn: trade opened with a people at peace that sends no caravan, then more trade asked of the one that
              thinks worst of the fort; each people for each thing once a year, peoples_errand_days between two errands.

`peoples_on` off: as 0.110. State: memory.ext["peoples"] = {"sent": {"goal:civ": tick}, "seen": {goal: tick},
"trading": {civ: tick}} (0.117: the peoples DF said "already trading" of)."""

from __future__ import annotations

from digest import _d, _l, game_text
from planner_core import PLANNER_CONFIG, TICKS_PER_DAY, TICKS_PER_YEAR, abs_tick
from util import int_or_none as _int

CONFIG = {
    "peoples_on": True,
    "peoples_contact_days": 28,     # between two peoples made contact with
    "peoples_tiles": 40,            # no farther than this
    "peoples_errand_days": 56,      # between two of the messenger's other errands
    "peoples_again_days": 336,      # the same thing asked of the same people
}
GOALS = ("open_trade", "improve_trade", "request_peace")
OPEN = ("NoContact", "unknown", None)


def on(cfg=None) -> bool:
    return bool(opt(cfg, "peoples_on"))


def opt(cfg, key):
    """The config's; without the feature loaded (a bare planner in a test) it is off, as before."""
    for c in (_d(cfg), PLANNER_CONFIG):
        if c.get(key) is not None:
            return c[key]
    return False if key == "peoples_on" else CONFIG[key]


def _book(memory) -> dict:
    if memory is None:
        return {}
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    b = memory.ext.get("peoples")
    if not isinstance(b, dict):
        b = memory.ext["peoples"] = {}
    for k in ("sent", "seen"):
        if not isinstance(b.get(k), dict):
            b[k] = {}
    return b


def _peek(memory) -> dict:
    return _d(_d(getattr(memory, "ext", None)).get("peoples"))


def towns(s: dict) -> list:
    """The peoples' own sites that send caravans, as rows of the missions report's `sites`, nearest first."""
    from planner_errands import TRADING_SITES
    out = []
    for r in _l(_d(_d(s.get("missions")).get("raid_sites")).get("rows")):
        r = _d(r)
        if (_int(r.get("site_id")) is None or _int(r.get("civ_id")) is None or r.get("owner_kind") != "SiteGovernment"
                or str(r.get("type") or "") not in TRADING_SITES or r.get("bandit") or r.get("hostile") or r.get("at_war")):
            continue
        out.append({"id": r["site_id"], "name": r.get("site"), "dist": r.get("dist"), "owner_civ": r["civ_id"],
                    "civ": r.get("civ"), "relation": r.get("relation"), "type": r.get("type"), "people": True})
    return sorted(out, key=lambda x: (x["dist"] if _int(x.get("dist")) is not None else 999, x["id"]))


def with_towns(s: dict, rows: list, cfg=None) -> list:
    """(planner_contact._sites) the nearest sites, and the peoples' towns that are not among them."""
    if not on(cfg):
        return rows
    have = {x["id"] for x in rows}
    return rows + [x for x in towns(s) if x["id"] not in have]


def one_each(rows: list, book_sites: dict, now: int) -> list:
    """Of the towns the nearest of each people, and none of a people a messenger has been to (this year, if it came to nothing)."""
    done = {_d(e).get("c") for e in book_sites.values() if _d(e).get("st") == "made"
            or (_d(e).get("st") == "sent" and 0 <= now - (_int(_d(e).get("t")) or 0) < TICKS_PER_YEAR)}
    seen, out = set(), []
    for x in rows:
        if x.get("people"):
            if x["owner_civ"] in seen or x["owner_civ"] in done:
                continue
            seen.add(x["owner_civ"])
        out.append(x)
    return out


def contact(s: dict, cands: list, memory, cfg) -> dict | None:
    """(planner_contact.contact_plan) the next people to meet, whatever the fort's character."""
    if not on(cfg):
        return None
    from planner_trade_terms import _shut
    if _shut(s, memory):
        return None
    x = next((x for x in cands if x.get("people") and (_int(x.get("dist")) or 999) <= int(opt(cfg, "peoples_tiles"))), None)
    if x is None:
        return None
    return {"site": x, "kind": "people", "gap_days": _sooner(memory, cfg, int(opt(cfg, "peoples_contact_days"))),
            "why": f"{game_text(x.get('civ') or 'its people', 40)} never heard of the fort: after contact they may be asked to trade"}


# --- the messenger's other errands ------------------------------------------------------------------------------

def note_errands(s: dict, memory, cfg=None) -> None:
    """Each errand sent booked under its people, once (note_cycle)."""
    if memory is None or not on(cfg):
        return
    b, now = _book(memory), abs_tick(s)
    ms = _d(s.get("missions"))
    owner = {_d(r).get("site_id"): _d(r).get("civ_id") for r in _l(_d(ms.get("raid_sites")).get("rows"))}
    owner.update({_d(r).get("id"): _d(r).get("owner_civ") for r in _l(_d(ms.get("sites")).get("nearest"))})
    from planner_trade_feel import home_owner
    owner.update(home_owner(s))
    for g in GOALS:
        o = _d(_d(_d(ms.get("send")).get("last_by_goal")).get(g))
        t, civ = _int(o.get("tick")), owner.get(o.get("site_id"))
        if o.get("reason") == "unavailable" and civ is not None and t is not None and 0 <= now - t:
            # (0.117) DF's no is the people's, not that town's (the hermits, 250-251: "already trading" at three towns of
            # one kingdom, a month apart): the year's asking is used up
            k = f"{g}:{civ}"
            b["sent"][k] = max(t, _int(b["sent"].get(k)) or 0)
            if g == "open_trade" and "ALREADY_TRADING" in str(o.get("why")):
                b["trading"] = {**_d(b.get("trading")), str(civ): t}
            continue
        if o.get("result") != "sent" or t is None or t > now or b["seen"].get(g) == t:
            continue
        b["seen"][g] = t
        if civ is not None:
            b["sent"][f"{g}:{civ}"] = t
    for k in sorted(b["sent"], key=b["sent"].get)[:max(0, len(b["sent"]) - 40)]:
        del b["sent"][k]


def _sooner(memory, cfg, days: int) -> int:
    """Half the wait when nobody comes from home any more."""
    from planner_homeland import alone
    return days // 2 if alone(memory, cfg) else days


def errand_gap(cfg, days: int, memory=None) -> int:
    return min(days, _sooner(memory, cfg, int(opt(cfg, "peoples_errand_days")))) if on(cfg) else days


def _rank(memory, civ, s=None) -> int:
    """How the people feels about the fort's trade: 0 the worst; a people that never said by its visits on DF's record, else in the middle."""
    from planner_trade_wide import rank
    r = rank((_l(_d(_d(_d(getattr(memory, "ext", None)).get("tradewide")).get("feel")).get(str(civ))) or [None])[0])
    if r is None and s is not None:              # (0.118y) a fresh run on an old fort: nobody's word heard yet
        from planner_trade_feel import visits_rank
        r = visits_rank(s, civ)
    return 2 if r is None else r


def errand(s: dict, memory, cfg, rows: list, refused, peace_ok: bool, traders: dict) -> dict | None:
    """(planner_messenger.envoy_plan) {goal, site, why}: the errand whose turn it is. `rows`: the sites a messenger
    can reach, nearest first; refused(goal): None when the goal waits, else the sites DF said no at."""
    from planner_errands import TRADING_SITES
    from planner_trade_terms import _shut
    shut = _shut(s, memory)                       # (0.117) a fort that doesn't trade asks nobody to
    # (0.118) "Make contact" is DF's own row for OpenTrade: a people met trades already (open_trade, the Hermit hold of 26 Dec: all four
    # runs "already trading"). Such a people is asked for more at once, not first for what it gave
    from planner_contact import contact_book
    met = [(str(_d(e).get("c")), e.get("t")) for e in contact_book(memory)["sites"].values() if _d(e).get("st") == "made" and _d(e).get("c") is not None]
    now, again = abs_tick(s), int(opt(cfg, "peoples_again_days")) * TICKS_PER_DAY

    # (what DF said two askings ago is no news any more: a trade may have ended since. (0.118b) A meeting neither: a people met
    # once was never asked to trade again, and "ask for more" is refused for good where the trade has ended)
    def lately(rows):
        return {k: t for k, t in rows if _int(t) is not None and 0 <= now - t < 2 * again}
    met, said = lately(met), lately(_d(_peek(memory).get("trading")).items())
    from planner_trade_feel import lately_here
    traders = {**met, **said, **lately_here(s), **traders}
    sent = _d(_peek(memory).get("sent"))
    names = {_d(c).get("id"): _d(c).get("name") for c in _l(_d(s.get("world")).get("civs"))}
    names.update({_d(r).get("civ_id"): _d(r).get("civ") for r in _l(_d(_d(s.get("missions")).get("raid_sites")).get("rows"))})
    out = []
    for i, g in enumerate(GOALS):
        if shut and g != "request_peace":
            continue
        no = None if g == "request_peace" and not peace_ok else refused(g)
        if no is None:
            continue
        for n, x in enumerate(rows):
            civ, rel = x.get("owner_civ"), x.get("relation")
            t = _int(sent.get(f"{g}:{civ}"))
            if civ is None or x["id"] in no or (t is not None and 0 <= now - t < again):
                continue
            trades = str(civ) in traders
            if g == "request_peace":
                if rel not in ("TotalWar", "Skirmishing"):
                    continue
                why = "at war with the fort: an offer of peace"
            elif rel != "Peace" or trades != (g == "improve_trade") or str(x.get("type") or "") not in TRADING_SITES:
                continue                             # (a nomads' camp at peace, 15 tiles away, sends no caravan)
            elif g == "open_trade":
                why = f"{game_text(names.get(civ) or 'its people', 40)} are at peace with the fort and send no caravan: open trade"
            else:
                why = f"{game_text(names.get(civ) or 'its people', 40)} trade with the fort, and it is their turn to be asked for more"
            out.append(((i, _rank(memory, civ, s) if g == "improve_trade" else 0, t or 0, n), {"goal": g, "site": x, "why": why}))
    return min(out, key=lambda e: e[0])[1] if out else None
