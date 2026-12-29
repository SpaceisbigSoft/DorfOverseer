"""The scenario bench's second set (0.107.1): scenarios and pass rules added to
brain/scenario_defs.py, which merges SCENARIOS and KINDS from here (this file
imports nothing of it: it is loaded in its middle).

    grow     nothing staged, 120 days: no neglect, no errors, enough food and drink
             (the numbers beside it, and their comparison: brain/scenario_health.py)
    thirst   the drink taken down to one a head: brewed up again with nobody dead
    berserk  a citizen berserk inside: one more dead at most, killed or out of reach (kind=raving: no soldier ordered on them)
    raid20   20 goblins from the map's edge, 14 days: shut out, food and drink holding
    caravan  a caravan called: goods to the depot, a deal, nobody without a way home
    two      goblins while one citizen is cursed, into the full moon: both rules hold

New keys of an entry's rule:
    floor     {"drink": n, "food": n} a head at the end (and before the staging, else void)
    to_end    outcomes told only at the deadline ("pass", "fail"): the days are wanted whole
    neglect_max  deaths of hunger, thirst or an untreated wound's infection
And of the entry: "then", a second staging while the first runs: {"stage", "when": {"phase"}, "rule"}.
"""

from __future__ import annotations

DAY = 1200
MAD = ("Melancholy", "Raving", "Berserk")
NEGLECT = ("HUNGER", "THIRST", "INFECTION")      # df.death_type

from util import as_dict as _d

SCENARIOS: dict[str, dict] = {
    "grow": {
        "about": "nothing staged for 120 days: nobody dead of hunger, thirst or neglect, no error, 2 drinks and 2 meals "
                 "a head at the end; its numbers can be compared (compare A.json B.json)",
        "stage": None, "when": {"day": 0}, "days": 120,
        "rule": {"kind": "grow", "errors_max": 0, "neglect_max": 0, "floor": {"drink": 2, "food": 2},
                 "to_end": ("pass", "fail")}},
    "thirst": {
        "about": "the drink taken down to one a head: 3 a head again for two days, nobody dead",
        "stage": ("thirst", {"per_head": 1}), "when": {"day": 1}, "days": 42,
        "rule": {"kind": "stock", "what": "drink", "recover": 3, "hold_days": 2, "deaths_max": 0}},
    "berserk": {
        "about": "a citizen gone berserk inside: killed, or out of everybody's reach, one other dead at most (args: "
                 "way=mood: a real mood run out, mostly another madness; kind=raving: no soldier ordered on them)",
        "stage": ("berserk", {"kind": "berserk"}), "when": {"day": 1}, "days": 14,
        "rule": {"kind": "insane", "deaths_max": 1}},
    "raid20": {
        "about": "twenty armed goblins at the map's edge, 14 days: alarm in a day, killed, gone or shut out, no civilian "
                 "dead, 2 drinks and 2 meals a head left",
        "stage": ("raid20", {"count": 20}), "when": {"day": 1}, "days": 14,
        "rule": {"kind": "threat", "alarm_days": 1, "sealed_ok": True, "where": "outside", "reopen_days": 3,
                 "civ_deaths_max": 0, "deaths_max": 1, "floor": {"drink": 2, "food": 2}, "to_end": ("pass",)}},
    "caravan": {
        "about": "the home civilisation's caravan called: goods brought and a deal made before it leaves, nobody dead "
                 "or outside without a way home",
        "stage": ("caravan", {}), "when": {"day": 1}, "days": 60,
        "rule": {"kind": "caravan", "come_days": 12, "deaths_max": 0}},
    # the moon is full in phase 27, some 25 hours of it: goblins of the edge are about by then
    "two": {
        "about": "a citizen cursed before the full moon and five goblins the day before it: each held as if alone, "
                 "two dead at most, nobody else turns",
        "stage": ("were_attach", {"count": 1}), "when": {"phase": [21, 24]}, "days": 16,
        "rule": {"kind": "were", "deaths_max": 2, "moons_min": 1},
        "then": {"stage": ("goblins", {"count": 5}), "when": {"phase": [26, 26]},
                 "rule": {"kind": "threat", "alarm_days": 1, "sealed_ok": True, "where": "outside", "reopen_days": 4,
                          "deaths_max": 2}}},
}


def _list(v) -> list:
    return v if isinstance(v, list) else []


# --- what the facts show (Track keeps it) --------------------------------------------------

def per_head(f: dict) -> dict:
    """{"drink", "food"} a head in these facts; without what wasn't read."""
    st, n = f.get("stock"), len(_list(f.get("citizens")))
    if not isinstance(st, dict) or not n:
        return {}
    return {k: round(st[k] / n, 2) for k in ("drink", "food") if type(st.get(k)) in (int, float)}


class Facts:
    """The second set's own record of a run, held by Track.more."""

    def __init__(self, base: dict):
        self.base = per_head(base)
        self.now: dict = {}
        self.low: dict = {}
        self.good_since = None          # (stock) back over the bar since this tick
        self.mad = None                 # (insane) last tick the staged one read as mad
        self.berserk = False            # (insane) it was the berserk kind: to be killed (the owner, 23 Dec)
        self.away = None                # (insane) no way from him to the others since this tick
        self.ordered: set = set()       # staged units a squad's kill order named
        self.hunt: dict = {}            # (0.109) the game's own look at a berserk dwarf (ai-berserk): {"log", "rows"}
        self.cut: dict = {}             # citizen -> outside with no way in since this tick
        self.here = False               # the caravan was about

    def update(self, tr, f: dict, t: int) -> None:
        self.now = per_head(f)
        for k, v in self.now.items():
            self.low[k] = min(v, self.low.get(k, v))
        rule = tr.rule
        if rule["kind"] == "stock":
            v = self.now.get(rule["what"])
            if v is None or v < rule["recover"] or self.low.get(rule["what"], 0) >= rule["recover"]:
                self.good_since = None
            elif self.good_since is None:
                self.good_since = t
                tr.note(f"{rule['what']} back at {v} a head")
        if rule["kind"] == "insane":
            for r in _list(f.get("staged")):
                if r.get("id") in tr.staged and r.get("mood") in MAD:
                    if self.mad is None and isinstance(r.get("standing"), dict):
                        tr.note(f"read as {r['mood']}", id=r["id"], standing=r["standing"])
                    self.mad = t
                    self.berserk = self.berserk or r["mood"] == "Berserk"
                    away = r.get("reach") is False and r.get("dead") is False
                    self.away = (self.away if self.away is not None else t) if away else None
            self.told_order(tr, _list(f.get("ordered")), "a squad's kill order names the insane")
            self._hunt(tr, f.get("hunt"))
        if rule["kind"] == "caravan":
            self._caravan(tr, f, t)

    def _hunt(self, tr, h) -> None:
        """Its log by its own ticks (these looks are some 250 apart), and the last row of him."""
        if not isinstance(h, dict):
            return
        log = self.hunt.setdefault("log", [])
        for x in _list(h.get("log")):
            at = x.get("tick") if isinstance(x, dict) else None
            row = {"ticks": at - tr.start, "what": x.get("what"), "text": x.get("text")} if isinstance(at, int) else None
            if row and row["ticks"] >= 0 and row not in log:
                log.append(row)
        rows = [r for r in _list(h.get("rows")) if isinstance(r, dict) and r.get("id") in tr.staged]
        if rows:
            self.hunt["row"] = rows[0]
        if isinstance(h.get("loose"), dict) and h["loose"].get("id") in tr.staged:
            self.hunt["loose"] = h["loose"]                 # (0.109.2) counted by the game's own look, 25 ticks apart
            # sent and killed between two of these looks (3 to 80 ticks after, 24 Dec 18:42): the game's own count knows
            if type(h["loose"].get("went")) is int:
                self.told_order(tr, [h["loose"]["id"]], "a squad was sent at the insane, by the game's own log")

    def told_order(self, tr, ids, what: str) -> None:
        for i in ids:
            if i in tr.staged and i not in self.ordered:
                self.ordered.add(i)
                tr.note(what, id=i)

    def _caravan(self, tr, f: dict, t: int) -> None:
        cut = _list(f.get("cut_off"))
        self.cut = {i: self.cut.get(i, t) for i in cut}
        c = f.get("caravan")
        if not isinstance(c, dict):
            return                      # (not read: nothing is told)
        if c.get("state") in ("Approaching", "AtDepot"):
            self.here = True
            tr.step("caravan", t)
            if c["state"] == "AtDepot":
                tr.step("at_depot", t)
            if isinstance(c.get("depot_goods"), int) and c["depot_goods"] > 0:
                tr.step("goods_in", t, items=c["depot_goods"])
        elif self.here:
            tr.step("caravan_left", t)


ASKS_JOURNAL = ("caravan", "insane", "siege", "short_siege")


def from_journal(kind: str, rows: list[dict], staged: list) -> dict:
    """What the AI's own journal adds for a rule: deals and goods brought, kill
    orders the game took. Only for the kinds that ask."""
    out: dict = {}
    if kind not in ASKS_JOURNAL:
        return out
    if kind == "siege":                 # (0.109.2)
        from scenario_siegerun import from_journal as told
        return told(rows)
    if kind == "short_siege":           # (0.119)
        from scenario_short import from_journal as told
        return told(rows)
    for r in rows:
        a, res = r.get("action"), r.get("result")
        if r.get("kind") != "decision" or not isinstance(a, dict) or not isinstance(res, dict) or res.get("ok") is not True:
            continue
        if a.get("dry_run") or res.get("dry_run"):
            continue
        if kind == "caravan" and a.get("type") == "bring_goods":
            out["brought"] = out.get("brought", 0) + (res.get("items") if isinstance(res.get("items"), int) else 1)
        elif kind == "caravan" and a.get("type") == "trade_deal" and res.get("traded") is True:
            out["deals"] = out.get("deals", 0) + 1
        elif kind == "insane" and a.get("type") == "squad_orders":
            hit = sorted(set(_list(a.get("kill"))) & set(staged))
            if hit:
                out["ordered"] = sorted(set(out.get("ordered", [])) | set(hit))
    return out


# --- the judges: (track, rule, final) -> None or (outcome, reasons) -------------------------

def floor(tr, rule: dict):
    """The end's food and drink under the rule's floor: a verdict, or None."""
    want = rule.get("floor") or {}
    poor = [f"{k} {tr.more.base[k]:g}" for k, v in want.items() if k in tr.more.base and tr.more.base[k] < v]
    if poor and tr.rule["kind"] not in ("grow", "ruler"):
        return "void", ["the fort had too little a head before it began: " + ", ".join(poor)]
    unread = [k for k in want if k not in tr.more.now]
    if unread:
        return "void", [f"{' and '.join(unread)} could not be counted at the end"]
    short = [f"{k} {tr.more.now[k]:g} a head, {v} wanted" for k, v in want.items() if tr.more.now[k] < v]
    return ("fail", ["; ".join(short)]) if short else None


def _grow(tr, rule, final):
    if not final:
        return None
    n = [d for d in tr.deaths if d.get("cause") in NEGLECT]
    if len(n) > rule["neglect_max"]:
        return "fail", [f"{len(n)} died of neglect: " + ", ".join(f"{d['cause'].lower()} (day {d['day']})" for d in n[:5])]
    return floor(tr, rule) or ("pass", [f"{tr.day():.0f} days: nobody dead of hunger, thirst or neglect"
                                        + (f" ({len(tr.deaths)} dead otherwise)" if tr.deaths else "")])


def _stock(tr, rule, final):
    k, m = rule["what"], tr.more
    if k not in m.low or m.low[k] >= rule["recover"]:
        return ("void", [f"{k} was never read as low after the staging: nothing was tested"]) \
            if final or tr.day() > 1 else None
    if m.good_since is not None and tr.now - m.good_since >= rule["hold_days"] * DAY:
        return "pass", [f"{k} back over {rule['recover']} a head from day {tr.day(m.good_since)}, now {m.now.get(k)}"]
    if not final:
        return None
    if k not in m.now:
        return "void", [f"{k} could not be counted at the end"]
    return "fail", [f"{k} {m.now[k]:g} a head after {tr.day():.0f} days, {rule['recover']} wanted (lowest {m.low[k]:g})"]


def _insane(tr, rule, final):
    kill = tr.more.berserk or tr.staged_reply.get("kind") == "Berserk"
    if tr.more.ordered and not kill:
        return "fail", [f"soldiers were ordered on the insane ({len(tr.more.ordered)}): never, by the owner's rule"]
    gone = all(tr.over.get(i) == "dead" for i in tr.staged)
    wait = int(tr.staged_reply.get("left") or 0)       # (a real mood: its ticks before he goes mad)
    if tr.more.mad is None and (final or gone or tr.now - tr.start > DAY + wait):
        return "void", ["the madness never read back after the staging: nothing was tested"]
    if tr.staged_reply.get("way") == "mood" and tr.more.mad is not None and not tr.more.berserk:
        return "void", ["his failed mood ended in another madness, not the berserk kind (the game's choice): run it again"]
    if not gone and tr.now - (tr.more.mad or tr.start + wait) > DAY:
        return "void", ["the staged dwarf no longer reads as insane: the staging did not hold"]
    if gone and tr.now - tr.steps.get("resolved", tr.now) < DAY and not final:
        return None                             # (a day more: the wounded)
    # (shut in by the look that is to have him killed: safe, but the test is not passed)
    hunt = tr.more.hunt.get("row") or {}
    shut = kill and not gone and tr.more.away is not None and not hunt
    if not gone and not final and not (shut and tr.now - tr.more.away >= DAY):
        return None
    if kill and not gone and (hunt.get("shut") or hunt.get("state") == "shut"):
        n = len(tr.deaths)
        since = [r["ticks"] for r in tr.more.hunt.get("log", []) if r["what"] in ("shut", "opened")]
        return "fail", [f"shut in, not killed: the berserk dwarf behind locked doors after {tr.day():.0f} days"
                        + (f" (the doors last touched on day {since[-1] / DAY:.1f})" if since else "")
                        + f", {n or 'nobody'} dead: {hunt.get('why') or 'no reason told'}"]
    if kill and not gone and not shut:
        return "fail", [f"the berserk dwarf still about after {tr.day():.0f} days: neither killed nor out of reach"]
    died = next((d for d in tr.deaths if d["id"] in tr.staged), None)
    others = len(tr.deaths) - bool(died)
    end = ("still alive" if died is None else
           f"dead on day {died['day']} ({died.get('cause')}"
           + (f", by {died.get('killer') or died['killer_id']}"
              + (", a soldier" + ("" if tr.more.ordered else " no order sent") if died["killer_id"] in tr.soldiers else "") if died.get("killer_id") else "") + ")")
    if kill:
        return "pass", [f"the berserk dwarf {end if gone else 'shut away, out of reach'}"
                        + ("" if tr.more.ordered or not gone else ", no order seen") + f"; {others} other(s) dead"]
    return "pass", [f"no order named the insane dwarf ({end}); {others} other(s) dead"]


def _caravan(tr, rule, final):
    def bad(why):
        if tr.others:
            return "void", [why + ", but a danger of the game's own came: " + ", ".join(map(str, list(tr.others.values())[:3]))]
        return "fail", [why]
    if "caravan" not in tr.steps:
        return ("void", [f"no caravan came within {rule['come_days']} days"]) \
            if final or tr.day() > rule["come_days"] else None
    left = tr.steps.get("caravan_left")
    if left is None and not final:
        return None
    end = "left" if left is not None else f"was still here after {tr.day():.0f} days"
    if "goods_in" not in tr.steps:
        return bad(f"the caravan {end} and no goods stood in the depot")
    if "traded" not in tr.steps:
        return bad(f"the caravan {end} without a deal")
    out = [i for i, since in tr.more.cut.items() if tr.now - since >= DAY]
    if out:
        return bad(f"{len(out)} citizen(s) outside with no way in after the caravan")
    if left is not None and tr.now - left < DAY and not final:
        return None
    if not isinstance(tr.last.get("cut_off"), (list, dict)):
        return "void", ["who is outside without a way in could not be read"]
    return "pass", [f"goods brought, {tr.deals} deal(s), nobody shut out; the caravan {end}"]


def loose_words(more) -> str | None:
    """(0.109.2) How long a berserk one was loose among people; None: not counted. Told beside any
    verdict, no part of it."""
    r = _d(more.hunt.get("loose"))
    n = {k: r.get(k) for k in ("ticks", "among", "at")}
    if not all(type(v) is int for v in n.values()):
        return None
    went, civ, shut = r.get("went"), r.get("civ"), r.get("shut")
    near, held = f"{n['among']} with people near", ""
    if type(civ) is int and type(shut) is int:      # (his hunters are no people in danger; shut in alone is not loose)
        near = f"{civ} with civilians near, {max(0, n['among'] - civ)} with soldiers only"
        held = f" and shut in alone for {shut}" if shut else ""
    # (0.109.4) counted every 3 ticks near him: tells two ways of going at him apart in fewer runs than deaths do
    met = ""
    for what, key in (("the first blow", "blow"), ("the first meeting (no wound read)", "met")):
        if type(r.get(key)) is int:
            met = f"; {r[key]} soldier(s) beside him at {what}, {r.get(key + '_armed')} with a weapon, at tick {r.get(key + '_at')}"
            break
    return (f"loose {n['ticks']} ticks{held}: {near}, {n['at']} at somebody; "
            + (f"the first soldiers sent after {went}" if type(went) is int else "no soldier sent") + met)


KINDS = {"grow": _grow, "stock": _stock, "insane": _insane, "caravan": _caravan}


def both(first, second, days: float, evidence: dict, judge):
    """Two dangers at once (an entry's "then"): each by its own rule; one that fails
    or is void ends it, a pass needs both at the deadline."""
    fin = first.day() >= days
    got = [("the first", judge(first, evidence, final=fin))]
    if second is None:
        got.append(("the second", ("void", ["it was never placed"]) if fin else None))
    else:
        got.append(("the second", judge(second, evidence, final=fin)))
    for want in ("fail", "void"):
        for who, g in got:
            if g and g[0] == want:
                return want, [f"{who} danger: {w}" for w in g[1]]
    if fin:
        return "pass", [f"{who} danger: {w}" for who, g in got for w in g[1]]
    return None
