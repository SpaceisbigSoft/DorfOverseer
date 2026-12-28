"""(0.118, 4.2) Why a people thinks badly of the fort's trade, by DF's own record, and what wins it back.

The caravans of the runs of 26 and 27 Dec, each beside the word its people sent a year later. Eighteen: the eight whose
people an envoy had asked for more trade ("strengthened by recent negotiations") stood at "lukewarm" to "fantastic", six of
them higher than before, two a step down from "fantastic". None of the ten others rose: our own, "lukewarm" in a fort's
second year after gains of 1 to 3%, "terrible" again in fort B after a gain of 15%. In the night of 24 Dec, before envoys,
every people's word fell year by year in four forts. No caravan of ours is known to have died in the two long runs.
Our own people gets no envoy: its halls are on no list (lua/ai-raids.lua leaves them out).

  * the record   lua/ai-trade-feel.lua: each people's caravans, how many never came home, suffered, were robbed, left offended
                 or went home with less than they brought; a line in the journal when it changes (`trade_record`);
  * gifts        while our own people's word is "terrible" or "tenuous" its caravan is given up to tradefeel_home_profit of
                 what it brought over the price (0.15 before; still no more than good_share of the goods at the depot);
  * an envoy     `tradefeel_home_envoy_on`, on trial: our own halls among the messenger's sites. Nobody has seen whether DF
                 offers diplomacy there; its no is booked like any other people's, for a year.

(0.118y) 110 arrivals of 24 to 27 Dec without an envoy, by the year of a people's coming (its first caravan: 1): cautious in 1,
lukewarm in 2 and 3, tenuous in 4 and 5, terrible from 6 on; 97 to the word (7 of the 13 others: humans' first visits, tenuous). A
fort that never traded fell as fast as one that gave 15% over; after "they agreed" the word stood about two higher. Fort B's own people
were one word lower from the start: its first caravan found no depot (250). So a people never heard is guessed by its visits
(visits_rank), and DF's own count of every visit is told (`desire`, lua/ai-trade-feel.lua).

`tradefeel_on` off: none of it. State: memory.ext["tradefeel"] = {"told": {civ: text}, "log": []}.
"""

from __future__ import annotations

from digest import _d, _l
from util import int_or_none as _int

CONFIG = {
    "tradefeel_on": True,
    "tradefeel_home_profit": 0.30,         # the bridge's own ceiling (GOOD_PROFIT_MAX)
    "tradefeel_home_envoy_on": False,      # on trial (switches_off.TRIAL)
}
WORST = 1                                  # planner_trade_wide.WORDS: terrible, tenuous
WHAT = (("lost", "never came home"), ("hard", "suffered on the way"), ("seized", "robbed"), ("offended", "left offended"),
        ("less", "home with less than they brought"))


def on(cfg) -> bool:
    return bool(_d(cfg).get("tradefeel_on"))


def _record(s: dict) -> dict:
    return _d(_d(s.get("trade")).get("feel"))


def _word(memory, civ):
    e = _d(_d(getattr(memory, "ext", None)).get("tradewide"))
    v = _l(_d(e.get("feel")).get(str(civ)))
    return v[0] if v else None


def home_profit(s: dict, cfg: dict, memory, profit: float) -> float:
    """The gain to leave our own people's caravan, while it is here and thinks the worst of the fort."""
    from planner_trade_wide import here, rank
    home = _d(s.get("trade")).get("home_civ")
    if not on(cfg) or home is None or str(home) not in here(s):
        return profit
    r = rank(_word(memory, home))
    return profit if r is None or r > WORST else max(profit, float(cfg.get("tradefeel_home_profit", CONFIG["tradefeel_home_profit"])))


def _home(s: dict) -> list:
    return [x for x in _l(_record(s).get("home_sites")) if isinstance(x, dict) and _int(x.get("id")) is not None]


def home_rows(s: dict, cfg: dict) -> list:
    """Our own halls as the messenger's sites (planner_messenger.envoy_plan)."""
    home = _int(_d(s.get("trade")).get("home_civ"))
    if not on(cfg) or not _d(cfg).get("tradefeel_home_envoy_on") or home is None:
        return []
    return [{"id": x["id"], "name": x.get("name"), "dist": x.get("dist"), "owner_civ": home, "relation": "Peace", "type": x.get("type")}
            for x in _home(s)]


def home_owner(s: dict) -> dict:
    """{site: civ} for planner_peoples.note_errands, so that an envoy home is booked."""
    home = _int(_d(s.get("trade")).get("home_civ"))
    return {x["id"]: home for x in _home(s)} if home is not None else {}


def visits_rank(s: dict, civ):
    """(0.118y) The word (planner_trade_wide.WORDS' place) a people never heard will likely have, by how often it came; None: no record."""
    n = _int(_d(_d(_record(s).get("civs")).get(str(civ))).get("n"))
    return None if not n else 2 if n < 3 else 1 if n < 5 else 0


def lately_here(s: dict) -> dict:
    """(0.118y) {civ: year} of the peoples whose caravans DF has on record in the last two years: they trade with the fort, whether the
    overseer was there to see it or not (fort B of 26 Dec: its long traders were on no list when a fresh run began)."""
    year = _int(_d(s.get("date")).get("year"))
    out = {}
    for civ, c in _d(_record(s).get("civs")).items():
        y = _int(_d(_d(c).get("last")).get("year"))
        if year is not None and y is not None and 0 <= year - y < 2:
            out[str(civ)] = y
    return out


def words(c: dict, since=None) -> str:
    """A people's record in words."""
    c = _d(c)
    bad = [f"{c[k]} {w}" for k, w in WHAT if _int(c.get(k))]
    out = f"{_int(c.get('n')) or 0} caravans" + (f" since {since}" if since is not None else "") + ": " + (", ".join(bad) or "none harmed or robbed")
    last = _d(c.get("last"))
    a, b = _int(last.get("from")), _int(last.get("to"))
    if a and b is not None and not last.get("lost"):
        gain = round(100 * (b - a) / a)
        out += f"; the last ({last.get('year')}) went home with {abs(gain)}% {'more' if gain >= 0 else 'less'} than it brought"
    d = _int(c.get("desire"))
    if d is not None:
        out += f"; DF counts these visits as {d:+d}" + (f", the last as {last['desire']:+d}" if _int(last.get("desire")) is not None else "")
    return out


def note(s: dict, memory, cfg: dict) -> None:
    """(note_cycle) A people's record told when it has changed, once the whole of the fort's years is read."""
    rec = _record(s)
    if not on(cfg) or memory is None or rec.get("done") is not True:
        return
    if not isinstance(getattr(memory, "ext", None), dict):
        memory.ext = {}
    e = memory.ext.setdefault("tradefeel", {})
    told, log = e.setdefault("told", {}), e.setdefault("log", [])
    home = _d(s.get("trade")).get("home_civ")
    names = {str(_d(c).get("id")): _d(c).get("name") for c in _l(_d(s.get("world")).get("civs"))}
    for civ, c in sorted(_d(rec.get("civs")).items()):
        text = words(c, rec.get("since"))
        if told.get(civ) == text:
            continue
        told[civ] = text
        who = "our own people" if str(home) == civ else names.get(civ) or f"civ {civ}"
        word = _word(memory, civ)
        log.append({"kind": "trade_record", "civ": civ, "name": who, "word": word, "record": c,
                    "text": f"{who}{f' ({word})' if word else ''}: {text}"})
    for civ in list(told)[:-20]:
        del told[civ]
    del log[:-12]


def journal(s: dict, memory) -> list:
    e = _d(_d(getattr(memory, "ext", None)).get("tradefeel"))
    out = _l(e.get("log"))
    if out:
        e["log"] = []
    return out
