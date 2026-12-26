"""(0.114 barony) What the first title asks of the fort, what lacks of it, and the goods sold that would reach it.

DF keeps the numbers in the fort's difficulty settings (land_holder_*_trigger; lua/ai-barony.lua asked), the wiki's Noble
page gives them as 20 dwarves, 100,000 made and 10,000 sold. Our four forts bear it out (tools/caravan_rows.py, the goods
given to the caravans added up): B stood at 7,794 in autumn 254 and got no offer, at 10,442 in autumn 255 and got one; A
(9,280 in 257), C (8,851) and F (7,253) never got there and were never asked, at the same size and wealth. So what lacks
is goods sold, and what is given over the price counts as sold too.

`mandates_barony_goods_on` (on): while only the goods sold lack, a deal gives that much of the crafts at the depot (`export_lack`,
at most 70% of them: lua/ai-feat-trade.lua), and crafts for so much are kept in store. Never an artifact or a banned good:
the trade's own rules choose them. Not in a fort with a title or the monarch, one whose settings leave the barony alone
(`mandates_on` off: nobody would take it), nor in a grasping one (Greed +50). Off: the trade as before.
"""

from __future__ import annotations

from digest import _d, _l

CONFIG = {"mandates_barony_goods_on": True}
WIKI = {"pop": 20, "wealth": 100_000, "exports": 10_000}
SPARE = 1.05                     # DF's sum and what the trade screen showed differ a little (B: 11,024 counted, 11,045 in DF)
GREEDY = 50
MOST = 100_000                   # what lua/ai-feat-trade.lua takes: more would never be read back, and be sent every cycle
SHARE = 0.7                      # lua/ai-feat-trade.lua GOOD_SHARE_MAX
KEYS = ("pop", "wealth", "exports")


def _n(v):
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def numbers(s: dict) -> dict:
    """{key: (now or None, asked)}, and `read`: the game's own numbers, not the wiki's."""
    b = _d(_d(s.get("noble_demands")).get("barony"))
    at, now = _d(b.get("at")), _d(b.get("now"))
    # (failed: not asked, so None there and no goods made for a title; asked, read_guard held the fort's exports for it)
    lv = {} if "siege_odds" in _d(s.get("_errors")) else _d(_d(s.get("siege_odds")).get("levels"))
    out: dict = {"read": bool(at)}
    for k in KEYS:
        have = _n(_d(s.get("dwarves")).get("total")) if k == "pop" else _n(now.get(k))
        if have is None:                        # (kept a week there)
            have = _n(_d(lv.get(k)).get("now"))
        need = _n(at.get(k)) if at else WIKI[k]
        out[k] = (have, need or 0)
    return out


def lacks(s: dict) -> dict:
    """{key: how much is missing}; None where one of the three isn't read."""
    n = numbers(s)
    if any(n[k][0] is None for k in KEYS):
        return None
    return {k: n[k][1] - n[k][0] for k in KEYS if n[k][0] < n[k][1]}


def title(s: dict):
    """"the queen's seat", "a baron" ..., "" for none, None: not read."""
    nd = s.get("noble_demands")
    if not isinstance(nd, dict) or "capital" not in nd or "error" in nd or "noble_demands" in _d(s.get("_errors")):
        return None
    if nd["capital"]:
        return "the monarch"
    held = [str(h.get("title") or "land holder") for h in _l(nd.get("land_holders")) if isinstance(h, dict)]
    return f"a {held[0]}" if held else ""


def export_lack(s: dict, cfg: dict) -> int:
    """The worth of goods still to be sold for the offer, when nothing else lacks; else 0."""
    if not _d(cfg).get("mandates_barony_goods_on") or not _d(cfg).get("mandates_on") or title(s) != "":
        return 0
    miss = lacks(s)
    if not miss or set(miss) != {"exports"}:
        return 0
    from planner_core import _traits
    if ((_traits(s) if isinstance(s.get("settings"), dict) else {}).get("greed", 0) or 0) >= GREEDY:
        return 0
    return min(MOST, int(miss["exports"] * SPARE) + 1)


def stock_wanted(s: dict, cfg: dict, most: int) -> int:
    """Worth of crafts in store that would pay it in one deal, at most `most`."""
    return min(most, int(export_lack(s, cfg) / SHARE))


# --- said ---------------------------------------------------------------------------------

def barony_words(s: dict, cfg: dict) -> str:
    """What the offer asks and what lacks, for the season's report; "" when it can't be told."""
    who = title(s)
    if who is None:
        return ""
    if who:
        return f"{who} lives here"
    n, miss = numbers(s), lacks(s)
    if miss is None:
        return ""
    line = (f"{n['pop'][0]} of {n['pop'][1]} dwarves, {n['wealth'][0]:,} of {n['wealth'][1]:,} made, "
            f"{n['exports'][0]:,} of {n['exports'][1]:,} sold" + ("" if n["read"] else " (the wiki's numbers)"))
    if miss:
        what = {"pop": "{:,} dwarves", "wealth": "goods worth {:,} to be made", "exports": "goods worth {:,} to be sold to caravans"}
        line += "; still lacks " + ", ".join(what[k].format(v) for k, v in miss.items())
        return line + (": the next deals give more" if export_lack(s, cfg) else "")
    return line + "; all reached: the liaison should offer it in autumn" + (
        "" if _d(cfg).get("mandates_on") else " (left to you: `mandates_on` is off)")


def way(s: dict):
    """Can wagons reach the depot? True, False, None: not known. The game's yes and a wagon unloaded prove it; its no
    alone doesn't (it is written as a caravan comes), DFHack's flood decides then, unless the gates were shut."""
    w = _d(_d(s.get("trade")).get("wagon_way"))
    if w.get("game") is True:
        return True
    if isinstance(w.get("plugin"), bool) and not (w["plugin"] is False and w.get("armed")):
        return w["plugin"]
    return None


def way_words(s: dict) -> str:
    """"" when nothing was read."""
    w = _d(_d(s.get("trade")).get("wagon_way"))
    if not w:
        return ""
    ok = way(s)
    two = " (one of the two)" if (_n(w.get("depots")) or 0) > 1 and w.get("game") is not True else ""
    line = {True: f"they can reach the depot{two}", False: "no way 3 tiles wide from the map's edge to the depot",
            None: "whether they can reach the depot is not known" + (" (the gates were shut)" if w.get("armed") else "")}[ok]
    if ok is True and w.get("game") is False:
        line += ", says DFHack; the game has not marked it so (it looks as a caravan comes)"
    stop = _d(w.get("stop"))
    if ok is False and stop and not stop.get("reached"):
        near = _d(stop.get("near"))
        kinds = sorted(_d(stop.get("round")).items(), key=lambda kv: -(_n(kv[1]) or 0))[:3]
        line += (f"; from the depot a wagon gets to {stop.get('n')} places" + (" at least" if stop.get("cut") else "")
                 + (", round them " + ", ".join(f"{k} ({v})" for k, v in kinds) if kinds else "")
                 + (f", the nearest {near.get('what')} at x{near.get('x')} y{near.get('y')} elevation {near.get('elevation')}" if near else ""))
    return line


def season_lines(s: dict, cfg: dict) -> list:
    out = [("A barony", barony_words(s, cfg)), ("Wagons", way_words(s))]
    if out[1][1] and title(s) == "":
        out[1] = ("Wagons", out[1][1] + "; most likely none come before a baron or the monarch lives here")
    return [f"- **{k}:** {v}" for k, v in out if v]
