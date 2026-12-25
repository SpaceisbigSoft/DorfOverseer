"""The ruler's two free arms, beside the model: they answer a council without a call.

    scripted(book, menu, decrees, now, cfg, needs, state)   # the charter's plan, by what the fort can afford today
    frozen(book, menu, decrees, now, cfg, needs, state)     # the founding's plan, step by step, whatever the state

Both give the same answer check_council() gives, so all three arms run on the same code after it.
`needs` is {row id: tick since when it stands unmet on the menu} (brain/ruler_loop.py keeps it);
`state` is ruler_facts.slice_, what the model's page is made of.

The scripted arm is meant as a fair opponent, so it keeps the plain rules a sensible ruler would: the
charter's plan first, each kind once before any comes again, then the need unmet longest and the cheapest;
no more wood or stone than there is; nothing big while no hands are idle; and a lease that has made no
step forward in STILL_DAYS working days is let go, unless it is nearly finished.
"""

from __future__ import annotations

import zlib

import ruler_lease as lease

__all__ = ["hands", "cost", "feasible", "affordable", "dead", "scripted", "frozen", "WORDS"]

NEED_STEP = 28 * lease.DAY         # needs unmet about as long (within a month) count as equal: the cheaper goes first
DECREE_GAP = 60 * lease.DAY
STILL_DAYS = 60
BIG = 4                            # hands from here on: only while IDLE dwarves stand idle
IDLE = 2
# names and a reason for each kind of undertaking
WORDS = {
    "temple": (("Hall of Small Prayers", "Patient Altar", "Candle Hall"), "Those who pray need a roof for it"),
    "jail": (("Cold Door", "Iron Manners", "Quiet Cells"), "Justice should not mean broken bones"),
    "archery": (("Straight Mile", "Bolt and Butt", "Far Eye Range"), "A crossbow is only as good as its practice"),
    "library": (("House of Ink", "Listening Shelves", "Slate and Quill"), "What is learned here should outlive us"),
    "tavern": (("Bent Tankard", "Last Lantern", "Loud Room"), "Tired dwarves need somewhere to be merry"),
    "dining": (("Long Bench", "Hall of Full Plates", "Room for Everyone"), "A fort that eats together holds together"),
    "craft": (("Good Work Shop", "New Trade", "Filled Bench"), "One trade more keeps idle hands busy"),
    "bedrooms": (("Doors of Their Own", "Quiet Row", "Bed Each"), "A dwarf with a door of his own complains less"),
    "bolts": (("Full Quiver", "Hundred Shafts", "Stock the Range"), "Crossbows without bolts are clubs"),
    "stores": (("Before the Blood", "Splints and Soap", "Ready Ward"), "Better to have it before the wounded come"),
    "renewal": (("Old Stone, New Life", "Founders' Due", "What the First Years Left"), "A fort that never changes forgets its founders"),
    "mist": (("The Falling Veil", "River's Breath", "Cold Lace"), "A fort should have one thing that is only beautiful"),
    "magma": (("The Red Vein", "Under-Fire Hall", "Mountain's Blood"), "The mountain burns for nothing until we use it"),
    "nature": (("The Far Window", "Hall of the Old Land", "Where the Stone Looks Out"), "We should build towards what was here before us"),
    "plan": (("The One Drawing", "Mountain's Measure", "The Whole Shape"), "A fort grown by chance never looks like a home"),
    "depot": (("The Shut Market", "Scales Under Stone", "Gate of Bargains"), "Guests and goods belong behind a gate"),
    "ambush": (("The Waiting Stone", "The Sky's Fist", "One Heavy Answer"), "Some beasts laugh at cages"),
    "bait": (("The Laid Table", "Dinner for Giants", "The Polite Trap"), "Let the brutes come to a table we chose"),
    "landmark": (("The Drawn Hall", "What We Will Be Known By", "The Standing Boast"), "Let them know this mountain by its hall"),
    "missions": (("The Long Road Out", "Boots on Far Stone", "Out and Home Again"), "A fort that never looks out is only a hole"),
    "suits": (("Steel for the Line", "Mail Before Mourning", "Armourer's Year"), "Unarmoured soldiers die first"),
}
HALL_NAMES = ("Copperwake", "Old Lantern", "Gravel and Song", "Stoneward", "the First Pick", "Long Winters",
              "the Open Hand", "Good Beer", "the Deep Road", "Even Weights")
SQUAD_NAMES = ("The Grey Oaths", "Hammers of Morning", "The Last Door", "The Stubborn Ten", "Ash and Iron", "The Low Watch",
               "Sworn Picks", "The Unbent")


def _n(v) -> float:
    return v if type(v) in (int, float) and v == v and 0 <= v < 1e12 else 0


def _dict(v) -> dict:
    return v if isinstance(v, dict) else {}


def _list(v) -> list:
    return v if isinstance(v, list) else []


def hands(row) -> float:
    """The labour a row asks for, 1-5. A price that isn't there is the dearest: unknown is never cheap."""
    return _n(_dict(_dict(row).get("cost")).get("labour")) or 5


def cost(row) -> float:
    """One number for a row's price: hands first, then what it uses up, then how long it takes."""
    c = _dict(_dict(row).get("cost"))
    return hands(row) * 10 + (_n(c.get("stone")) + _n(c.get("wood"))) / 20 + _n(c.get("days")) / 20


def feasible(book, menu, now, cfg, beside=False) -> list[dict]:
    """The rows that could open if no lease were in the way; `beside` (0.111): with those that run."""
    free = book if beside else dict(book, leases=[])
    out, seen = [], set()
    for row in _list(menu):
        if isinstance(row, dict) and lease.can_open(free, row, now, cfg)[0] and row["id"] not in seen:
            seen.add(row["id"])
            out.append(row)
    return out


def _plan(book) -> list[str]:
    from ruler_charter import order
    return order(book.get("charter"))


def _params(row) -> dict:
    """The first value offered for each parameter."""
    return {k: v[0] for k, v in _dict(row.get("params")).items() if isinstance(k, str) and isinstance(v, list) and v}


def _pick(options, *seed):
    return options[zlib.crc32("|".join(map(str, seed)).encode()) % len(options)]


def _name_for(book, row) -> str:
    """A name of the kind's own, one the book doesn't hold yet while there is one."""
    names, _why = WORDS.get(row.get("kind"), ((str(row.get("title") or row["kind"])[:40],), ""))
    had = {_dict(x).get("name") for x in (*book["ledger"], *book["leases"])}
    return _pick([x for x in names if x not in had] or names, row["id"], book.get("next"), _dict(book.get("charter")).get("obsession"))


def _reason(row, days: int = 0) -> str:
    """Why, with the menu's own number in it, in 120 characters."""
    why, fact = WORDS.get(row.get("kind"), ((), ""))[1], str(row.get("why_now") or "")
    waited = f", for {days} days now" if days >= 28 else ""
    for text in (f"{why}: {fact}{waited}.", f"{why}: {fact}.", f"{fact}{waited}.", f"{why}."):
        if (fact or text == f"{why}.") and len(text) <= 120 and not text.startswith((":", ".", ",")):
            return text
    return (fact or "the work open to the fort")[:120]


def _item(row, why: str, book) -> dict:
    return {"row": row["id"], "name": _name_for(book, row), "why": why[:120], "params": _params(row)}


def _decrees(book, rows, now) -> list[dict]:
    """One small decree now and then, none twice."""
    had = _list(book.get("decrees"))
    if any(type(d.get("at")) is int and 0 <= now - d["at"] < DECREE_GAP for d in had):
        return []
    ids = {d.get("id") for d in had}
    for r in _list(rows):
        rid, params = _dict(r).get("id"), _dict(r).get("params")
        if not isinstance(rid, str) or rid in ids:
            continue
        if params == "name":
            return [{"id": rid, "param": _pick(SQUAD_NAMES if rid.startswith("name_squad") else HALL_NAMES, rid, book.get("next"),
                                                _dict(book.get("charter")).get("obsession"))}]
        if isinstance(params, list) and params:
            return [{"id": rid, "param": params[0]}]
    return []


def _answer(book, agenda, decrees, now, close=()) -> dict:
    return {"agenda": agenda, "stance": _dict(book.get("charter")).get("stance"),     # (an older one: ruler_stance.of)
            "decrees": _decrees(book, decrees, now), "close": list(close), "line": "", "wish": ""}


def affordable(row, state) -> bool:
    """Is there the wood, the stone and the hands? A state that wasn't handed over at all asks nothing; a
    number missing from it is not known, and what is not known is not there."""
    if not isinstance(state, dict) or not ("materials" in state or "people" in state):
        return True
    price, stock, people = _dict(_dict(row).get("cost")), _dict(state.get("materials")), _dict(state.get("people"))
    if _n(price.get("wood")) > _n(stock.get("wood")) or _n(price.get("stone")) > _n(stock.get("boulders")) + _n(stock.get("blocks")):
        return False
    return hands(row) < BIG or _n(people.get("idle")) >= IDLE


def dead(book, state, now, cfg) -> list[int]:
    """The leases to let go: old enough, no step forward in STILL_DAYS working days, not nearly finished."""
    from ruler_turn import may_close
    works = _dict(_dict(state).get("_leases"))
    out = []
    for x in book["leases"]:
        w = _dict(works.get(x["id"]) or works.get(str(x["id"])))
        if x.get("state") == "open" and may_close(x, now, cfg) and type(w.get("still_days")) is int \
                and w["still_days"] >= STILL_DAYS and not w.get("nearly"):
            out.append(x["id"])
    return out


def scripted(book, menu, decrees, now, cfg, needs=None, state=None) -> dict:
    needs, plan, counts = _dict(needs), _plan(book), _dict(book.get("counts"))
    gone = dead(book, state, now, cfg)
    closing = {x["row"] for x in book["leases"] if x["id"] in gone}      # (it rests once it is closed)

    def key(row):
        since, tried = needs.get(row["id"]), counts.get(row["kind"])
        age = max(0, now - since) if type(since) is int else 0
        kind = plan.index(row["kind"]) if row["kind"] in plan else len(plan)
        return (tried[0] if isinstance(tried, list) and tried and type(tried[0]) is int else 0, kind,
                -(age // NEED_STEP), hands(row), cost(row), row["id"])
    # (a lease that is let go now leaves its seat: only those that stay are in the way)
    stay = dict(book, leases=[x for x in book["leases"] if x["id"] not in gone])
    beside = lease.beside_on(cfg) and bool(stay["leases"])
    rows = sorted((r for r in feasible(stay, menu, now, cfg, beside) if affordable(r, state) and r["id"] not in closing), key=key)
    if not rows:
        return _answer(book, [], decrees, now, gone)
    since = needs.get(rows[0]["id"])
    days = (now - since) // lease.DAY if type(since) is int and since <= now else 0
    return _answer(book, [_item(rows[0], _reason(rows[0], days), book)], decrees, now, gone)


def frozen(book, menu, decrees, now, cfg, needs=None, state=None) -> dict:
    """The plan's kinds in order; a kind already tried comes round again only after the others."""
    plan, counts = _plan(book), _dict(book.get("counts"))
    steps = []
    for i, kind in enumerate(plan):
        tried = counts.get(kind)
        tried = tried[0] if isinstance(tried, list) and tried and type(tried[0]) is int else 0
        steps.append((tried, i, kind))
    rows = sorted(feasible(book, menu, now, cfg), key=lambda r: (cost(r), r["id"]))
    agenda, taken = [], set()
    for _round, i, kind in sorted(steps):
        row = next((r for r in rows if r["kind"] == kind and r["id"] not in taken), None)
        if row is not None and len(agenda) < 3:
            taken.add(row["id"])
            agenda.append(_item(row, f"step {i + 1} of the plan made at the founding", book))
    return _answer(book, agenda, decrees, now)
