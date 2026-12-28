"""(item9) Paper for the library: from plants when the kiln's parchment chain
can't make it, and scrolls and codices once the library has its paper.

The library keeps "paper" (DF's location screen: blank writing materials in
its chests); its scribes (planner_health _staff_rule) and visiting scholars
write on them. The kiln chain (planner_industry _kiln_rules) makes parchment
from limestone and fresh hides and binds any sheet into a blank quire at a
Craftsdwarf's workshop. This rule is the plant route, one step a cycle:

  * press_paper   slurry pressed into a sheet (a screw press)
  * make_papyrus  papyrus sedge made into a sheet (its workshop)
  * make_slurry   a plant with a paper-slurry product milled into slurry (a
                  quern or millstone), only when the game can press it, and
                  only while food and drink are well in hand, keeping
                  `paper_plants_keep` of them
  (then the kiln rule binds the sheets into quires, as it does parchment)

A missing workshop (a quern, a screw press, ...) is built when no other
workshops project is under way (rule paper_shop).

Once the library has the paper it wants: blank scrolls (a sheet and scroll
rollers; up to `paper_scrolls_keep`, keeping `paper_scroll_sheets_spare`
sheets for quires) and codices (a written quire bound with a book binding,
up to `paper_codex_batch` an order, and only while no blank quire lies
free: vanilla's binding takes any quire, so it never eats the library's
blank stock); the rollers and bindings carved of wood at the carpenter's
first.

The bridge's `paper` section (lua/ai-paper.lua) names each kind's reaction
as the game has it (the vanilla codes are remembered, not read: a reaction
of the right shape stands in), the workshops it is made at and its free
inputs. Without the section (an older bridge, a failed one) nothing here
runs.
"""

from __future__ import annotations

from digest import _d, _l
from planner_core import (AGENDA_THEMES, BUILDABLE_SHOPS, Proposal, _has_shop, _location, _location_short, _workshops_busy,
                          food_per_dwarf, queued, young_fort)

__all__ = ["PAPER_RECIPES", "KILN_PAPER", "DEFAULT_SHOPS", "paper_section", "paper_need", "_paper_rule",
           "sheets_usable", "sheet_stall", "SHEET_RECIPES"]

PAPER_RECIPES = ("make_slurry", "press_paper", "make_papyrus", "make_scroll", "bind_codex",
                 "wooden_scroll_rollers", "wooden_book_binding")
KILN_PAPER = ("make_quicklime", "make_milk_of_lime", "make_parchment", "make_quire")
# where each is made when the report doesn't say (vanilla, from memory: needs an in-game look)
DEFAULT_SHOPS = {"slurry": ("Quern", "Millstone"), "press": ("ScrewPress",), "papyrus": ("Farmers",),
                 "scroll": ("Craftsdwarfs",), "codex": ("Craftsdwarfs",)}
AGENDA_THEMES["paper"] = AGENDA_THEMES["paper_shop"] = AGENDA_THEMES["paper_press"] = "paper for the library"
AGENDA_THEMES["paper_pile"] = "paper for the library"   # (item5) a sheet pile by the press

# (0.105.51) built only when nothing else listed will do
LAST_RESORT_SHOPS = {"Millstone"}
SHOP_WORDS = {"ScrewPress": "a screw press", "Quern": "a quern", "Millstone": "a millstone",
              "Farmers": "a farmer's workshop", "Craftsdwarfs": "a craftsdwarf's workshop",
              "Tanners": "a tanner's shop"}


def paper_section(s: dict) -> dict | None:
    """The bridge's paper section, or None (an older bridge, a failed one)."""
    p = s.get("paper")
    return p if isinstance(p, dict) and isinstance(p.get("reactions"), dict) else None


def _rx(paper: dict, kind: str) -> dict | None:
    e = _d(paper["reactions"].get(kind))
    return e if isinstance(e.get("code"), str) and e.get("code") else None


def _shops(e: dict, kind: str) -> tuple:
    named = tuple(x for x in _l(e.get("shops")) if isinstance(x, str))
    return named or DEFAULT_SHOPS[kind]


def _at(b: dict, shops: tuple) -> str | None:
    return next((x for x in shops if _has_shop(b, x)), None)


# (item5) the orders that take sheets (the stuck-order rule says why they stall)
SHEET_RECIPES = ("make_quire", "make_scroll")


def _stuck_sheets(paper: dict | None) -> int:
    return max(0, int(_d(paper).get("sheets_in_shops") or 0))


def sheets_usable(s: dict, paper: dict | None = None) -> int:
    """(item5) The free sheets a quire or scroll job can reach: all of them
    less those held by a workshop other than a craftsdwarf's (the screw
    press's, the farmer's, the tanner's), which DF leaves there until a pile
    that takes sheets calls for them. Fort A, 26 Nov: 2 of its sheets in the
    press, every make_quire order stuck at "2 left"."""
    paper = paper if paper is not None else paper_section(s)
    total = max(int(_d(s.get("supplies")).get("sheets") or 0), int(_d(paper).get("sheets") or 0))
    return max(0, total - _stuck_sheets(paper))


def sheet_stall(s: dict, paper: dict | None = None) -> str | None:
    """(item5) Why the sheets can't be used, or None: they sit in a workshop
    with no pile taking sheets (DF 53 keeps sheets in their own stockpile
    group, which none of the AI's piles had), or wait to be hauled out."""
    paper = paper if paper is not None else paper_section(s)
    n = _stuck_sheets(paper)
    if n <= 0:
        return None
    shop = str(_d(paper).get("sheets_shop") or "a workshop")
    where = SHOP_WORDS.get(shop, f"the {shop}")
    where = where.replace("a ", "the ", 1) if where.startswith("a ") else where
    if int(_d(paper).get("sheet_piles") or 0) <= 0:
        return (f"{n} sheet(s) of paper sit in {where} and no stockpile takes sheets: DF leaves them there "
                "and the craftsdwarf's quire and scroll jobs don't fetch them")
    return f"{n} sheet(s) of paper sit in {where}, waiting to be hauled to the sheet pile"


def _sheet_pile(s: dict, paper: dict, proposals: list, notes: list) -> None:
    """(item5) Sheets held by a workshop and no pile taking sheets: a small
    sheet pile beside that workshop (place_feeder: Quickfort's S), so they
    are hauled out where the quire and scroll jobs find them."""
    why = sheet_stall(s, paper)
    if why is None or int(paper.get("sheet_piles") or 0) > 0:
        return
    sid = paper.get("sheets_shop_id")
    if not isinstance(sid, int):
        return
    rows = [r for r in _l(_d(s.get("logistics")).get("feeders")) if isinstance(r, dict) and r.get("id") == sid]
    if rows and (rows[0].get("has") or rows[0].get("room") is False):
        if rows[0].get("room") is False:
            notes.append(f"{why}; no room beside it for a sheet pile")
        return
    if any(_d(p.action).get("type") == "feeder_pile" and _d(p.action).get("building_id") == sid for p in proposals):
        return
    proposals.append(Proposal("paper_pile", {"type": "feeder_pile", "building_id": sid},
                              f"{why}: put a small pile for sheets beside it", 6))


def paper_need(s: dict, paper: dict | None) -> tuple[int, int, int]:
    """(have, want, still to make) of the library's paper: what it wants less
    what it keeps and the blank quires and scrolls already made (on their way
    to its chests). (0, 0, 0) without a library or a shortfall."""
    lib = _location(s, "LIBRARY")
    short = _location_short(lib, ("paper",)).get("paper") if lib else None
    if not short:
        return 0, 0, 0
    h, w = short
    p = paper or {}
    blank = max(int(p.get("quires_blank") or 0), int(_d(s.get("supplies")).get("blank_quires") or 0))
    blank += int(p.get("scrolls_blank") or 0)
    return h, w, max(0, w - h - blank)


def _order(proposals: list, recipe: str, amount: int, why: str) -> None:
    proposals.append(Proposal("paper", {"type": "work_order", "recipe": recipe, "amount": max(1, int(amount))},
                              why, 6, True))


def _shop_missing(s: dict, cfg: dict, proposals: list, notes: list, shops: tuple, why: str, also: str | None = None) -> None:
    """A workshop for a paper step: built (the first buildable one) when no
    workshops project is under way, else said."""
    # (0.105.51) a Millstone last: it needs power (a water wheel or windmill
    # the AI never builds) and a mechanism besides its millstone; the bridge
    # lists ["Millstone", "Quern"] and every R3 fort built Millstones that
    # waited >1000 days
    order = sorted(shops, key=lambda x: x in LAST_RESORT_SHOPS)
    build = next((x for x in order if x in BUILDABLE_SHOPS), None)
    words = " or ".join(SHOP_WORDS.get(x, x) for x in order)
    if build is None:
        notes.append(f"{why} needs {words}, which the AI can't build: the paper waits")
        return
    open_ = [p for p in _l(_d(s.get("projects")).get("open")) if isinstance(p, dict)]
    # (0.105.51) a level for one of these shops is open, however long it has
    # waited (_workshops_busy leaves stale ones out): no second one beside it
    # (the building rule orders its piece, or gives it up)
    coming = next((p for p in open_ if p.get("kind") == "workshops"
                   and set(shops) & (set(_l(_d(p.get("summary")).get("workshops")))
                                     | set(_d(p.get("furniture"))))), None)
    if coming is not None:
        notes.append(f"{why} waits for {words} (the workshops level, project {coming.get('id')}, is open)")
        return
    if _workshops_busy(open_):
        notes.append(f"{why} waits for {words} (another workshops project is under way)")
        return
    proposals.append(Proposal("paper_shop", {"type": "start_project", "kind": "workshops", "shops": [build] + ([also] if also else [])},
                              f"{why}: build {SHOP_WORDS.get(build, build)}"
                              + (f" and {SHOP_WORDS.get(also, also)}" if also else ""), 6))


def _paper_rule(s: dict, cfg: dict, proposals: list, notes: list, memory=None) -> None:
    paper = paper_section(s)
    lib = _location(s, "LIBRARY")
    if paper is not None:
        _sheet_pile(s, paper, proposals, notes)     # (item5) whatever else waits
        _carry(s, cfg, paper, proposals)
        from planner_scribe import copy_note
        try:                                             # (a note only: never the rule's undoing)
            copy_note(s, lib, paper, cfg, notes, memory)     # (0.109.4) why nothing is copied
        except Exception:  # noqa: BLE001
            pass
    if paper is None or lib is None or young_fort(s, cfg):
        return
    # one step a cycle: nothing while a paper or quire order waits, or the kiln rule proposed quires this cycle.
    # (0.119 night) The parchment steps no longer hold the plants back: the Monastery's quicklime order found no
    # material, was cancelled and asked for again from Opal 250 to Hematite 252, and no plant was milled meanwhile
    if queued(s, set(PAPER_RECIPES) | {"make_quire"}):
        return
    if any(_d(p.action).get("recipe") == "make_quire" for p in proposals if p.rule == "kiln"):
        return
    b = _d(s.get("buildings"))
    sup = _d(s.get("supplies"))
    sheets = sheets_usable(s, paper)            # (item5) not those stuck in a workshop
    batch = int(cfg["paper_batch"])
    have, want, need = paper_need(s, paper)
    _scholar_note(s, lib, notes, memory)
    if need > 0:
        if sheets > 0:
            # the kiln rule binds them into quires; (0.109.1) not while its kiln or tanner's is missing, which a quire
            # doesn't need (F, 24 Dec: 2 sheets in store for five years, no kiln, no quire)
            if _has_shop(b, "Craftsdwarfs"):
                n = min(sheets, need, 5)
                _order(proposals, "make_quire", n, f"the library has {have} of {want} writing materials: bind {n} sheet(s) "
                                                   "into quires")
            return
        stall = sheet_stall(s, paper)
        # (0.109.1) with a pile there they come out one by one, seasons apart (B's four in a year): the rest is made
        # meanwhile, never more than the library still lacks (C: 3 in the press, no paper made for two years)
        out = _stuck_sheets(paper) if stall and int(paper.get("sheet_piles") or 0) > 0 and cfg.get("paper_past_press_on") else 0
        if 0 < out < need:
            notes.append(f"the library has {have} of {want} sheets of paper: {stall}; the rest is made meanwhile")
            need -= out
        elif stall:
            notes.append(f"the library has {have} of {want} sheets of paper: {stall}")
            return      # (item5) the pile beside the shop first (_sheet_pile), not more sheets to stick
        _plant_route(s, cfg, paper, b, need, have, want, batch, proposals, notes)
        return
    if want and have < want:
        return          # the blank ones made wait to be carried to the library
    _extras(s, cfg, paper, b, sheets, proposals, notes)


def _carry(s: dict, cfg: dict, paper: dict, proposals: list) -> None:
    """(0.109.1) DF gives out the jobs that carry things to a location last of all: books and quires lay for years (A, B
    and F: 45 to 78 such jobs, none taken). A few at a time go first (lua/ai-paper.lua library_first)."""
    c = _d(paper.get("to_carry"))
    sheets, books = int(c.get("paper") or 0), int(c.get("books") or 0)
    if not cfg.get("library_first_on") or cfg.get("orders_donow_on") is False or sheets + books <= 0 or s.get("civ_alert") is True:
        return
    what = " and ".join(x for x in (f"{sheets} quire(s) or scroll(s)" if sheets else "", f"{books} book(s)" if books else "") if x)
    proposals.append(Proposal("library_first", {"type": "library_first"},
                              f"{what} wait for someone to carry them to the library: a few of them before other work", 6))


def _plant_route(s, cfg, paper, b, need, have, want, batch, proposals, notes) -> None:
    lack = f"the library has {have} of {want} sheets of paper"
    press, papyrus, slurry = _rx(paper, "press"), _rx(paper, "papyrus"), _rx(paper, "slurry")
    # 1. slurry already made: pressed
    if press and int(press.get("inputs") or 0) > 0:
        shops = _shops(press, "press")
        if _at(b, shops):
            n = min(int(press["inputs"]), need, batch)
            _order(proposals, "press_paper", n, f"{lack}: press {n} sheet(s) of paper from slurry")
        else:
            _shop_missing(s, cfg, proposals, notes, shops, f"{lack}; {press['inputs']} slurry to press")
        return
    citizens = max(1, int(_d(s.get("dwarves")).get("total") or 0))
    from planner_farms import drink_below_target
    keep = int(cfg["paper_plants_keep"])
    fed = food_per_dwarf(s) >= cfg["paper_food_per_dwarf_min"]
    if fed and drink_below_target(s, citizens, cfg):
        # (0.117) plants by the score and drink a little short: it is the stills or the barrels that lack, not ten plants
        # (24 Dec: A waited 1.5 years with 36 to 78 of them, C three years with 16 to 54, drink 5 to 10 a dwarf)
        plenty = int(cfg.get("paper_plants_plenty") or 0)
        drink = _d(s.get("stocks")).get("drink")
        fed = bool(plenty and isinstance(drink, (int, float)) and drink >= citizens * float(cfg["drink_per_dwarf"]) / 2)
        keep = max(keep, plenty)
        fed = fed and max(int(_d(x).get("inputs") or 0) for x in (papyrus, slurry)) > keep
    elif fed and need >= want:
        # (0.119 night) nothing at all to write on, food and drink on target: fewer kept back (the Monastery held 2 to 8
        # such plants most seasons, and 10 were kept)
        keep = min(keep, int(cfg.get("paper_plants_keep_empty", 3)))
    if not fed:
        if (papyrus and int(papyrus.get("inputs") or 0)) or (slurry and int(slurry.get("inputs") or 0)):
            notes.append(f"{lack}: paper from plants waits until food and drink are well in hand")
        return
    # 2. papyrus sedge: a sheet straight away
    if papyrus and int(papyrus.get("inputs") or 0) > keep:
        shops = _shops(papyrus, "papyrus")
        if _at(b, shops):
            n = min(int(papyrus["inputs"]) - keep, need, batch)
            _order(proposals, "make_papyrus", n, f"{lack}: make {n} papyrus sheet(s) from papyrus sedge")
        else:
            _shop_missing(s, cfg, proposals, notes, shops, f"{lack}; papyrus sedge to make into sheets")
        return
    # 3. plants milled into slurry, only when the game can press it
    if slurry and int(slurry.get("inputs") or 0) > keep:
        if not press:
            notes.append(f"{lack}: the game has no reaction pressing slurry into paper (a mod?): no slurry made")
            return
        shops = _shops(slurry, "slurry")
        press_shops = _shops(press, "press")
        if not _at(b, shops):
            # (0.117) the press in the same level: dug and furnished one after the other they took C 21 months, A 14
            also = next((x for x in press_shops if x in BUILDABLE_SHOPS), None) if not _at(b, press_shops) else None
            _shop_missing(s, cfg, proposals, notes, shops, f"{lack}; plants to mill into paper slurry", also)
        elif not _at(b, press_shops):
            _shop_missing(s, cfg, proposals, notes, press_shops, f"{lack}; the paper slurry is pressed into sheets")
        else:
            n = min(int(slurry["inputs"]) - keep, need, batch)
            _order(proposals, "make_slurry", n, f"{lack}: mill {n} plant(s) into paper slurry (then pressed into sheets)")
            # (R2 h3) and the press beside it, in the same cycle: the run's forts
            # milled slurry 19-264 times (A 135, D 264) and never once had any to
            # press (press inputs 0, 0 sheets in six forts). Slurry is a glob
            # stored as a paste in a food pile, where a loose one is cleaned
            # away (wiki: "Slurry"), so the press order waits in the manager's
            # list for the slurry as it comes off the quern
            proposals.append(Proposal("paper_press", {"type": "work_order", "recipe": "press_paper", "amount": max(1, n)},
                                      f"{lack}: press the {n} slurry into sheets as soon as it is milled (loose "
                                      "slurry in a food pile is cleaned away)", 6, True))
        return
    if not (papyrus or slurry):
        notes.append(f"{lack}: the game has no plant paper reactions; parchment (the kiln chain) is the only route")
    else:
        notes.append(f"{lack}: no papyrus sedge or plants for paper slurry in stock (more than {keep} kept); "
                     "parchment (the kiln chain) or the caravans meanwhile")


def _extras(s, cfg, paper, b, sheets, proposals, notes) -> None:
    """The library has its paper: blank scrolls from spare sheets, codices
    from written quires."""
    wood = int(_d(s.get("stocks")).get("wood") or 0)
    scroll, codex = _rx(paper, "scroll"), _rx(paper, "codex")
    spare = sheets - int(cfg["paper_scroll_sheets_spare"])
    blank_scrolls = int(paper.get("scrolls_blank") or 0)
    if scroll and spare > 0 and blank_scrolls < int(cfg["paper_scrolls_keep"]):
        rollers = int(paper.get("rollers") or 0)
        if rollers == 0:
            if _has_shop(b, "Carpenters") and wood >= cfg["paper_wood_min"]:
                n = min(spare, int(cfg["paper_scrolls_keep"]) - blank_scrolls, 2)
                _order(proposals, "wooden_scroll_rollers", n,
                       f"{sheets} sheets spare and the library has its paper: carve {n} scroll roller(s) for scrolls")
                return
        else:
            shops = _shops(scroll, "scroll")
            if _at(b, shops):
                n = min(rollers, spare, int(cfg["paper_scrolls_keep"]) - blank_scrolls, int(cfg["paper_batch"]))
                _order(proposals, "make_scroll", n, f"{sheets} sheets spare and the library has its paper: "
                                                    f"roll {n} blank scroll(s) for its scribes and scholars")
                return
    written = int(paper.get("quires_written") or 0)
    # (fix6) vanilla BIND_BOOK takes any quire (no "written" in its reagent):
    # bound only while no blank quire lies free, so the binder can only take
    # a written one and never the library's blank stock
    blank_quires = max(int(paper.get("quires_blank") or 0), int(_d(s.get("supplies")).get("blank_quires") or 0))
    if codex and written > 0 and blank_quires <= 0:
        bindings = int(paper.get("bindings") or 0)
        if bindings == 0:
            if _has_shop(b, "Carpenters") and wood >= cfg["paper_wood_min"]:
                n = min(written, int(cfg["paper_codex_batch"]))
                _order(proposals, "wooden_book_binding", n,
                       f"{written} written quire(s) lie loose: carve {n} book binding(s) to bind them into codices")
        elif "thread" in paper and int(paper.get("thread") or 0) == 0:
            pass   # (merge) binding takes thread (vanilla BIND_BOOK): none free, wait for the spinners
        else:
            shops = _shops(codex, "codex")
            if _at(b, shops):
                n = min(written, bindings, int(cfg["paper_codex_batch"]))
                _order(proposals, "bind_codex", n, f"{written} written quire(s): bind {n} into codices "
                                                   "(kept and worth more in the library)")


def _scholar_note(s: dict, lib: dict, notes: list, memory) -> None:
    """Visiting scholars write in a library open to visitors. One the player
    shut is theirs (never changed); said once a plan."""
    flags = lib.get("flags")
    if not isinstance(flags, list) or "VISITORS_ALLOWED" in flags:
        return
    mine = set(getattr(memory, "locations_closed", None) or []) if memory is not None else set()
    if lib.get("id") in mine:
        return          # the AI's own shut (planner_visitors): it says so itself
    notes.append("the library is shut to visitors (not by the AI): visiting scholars can't come to write there; "
                 "its own scholars and scribes still do")   # (R29 W5) the fort's own scholars
