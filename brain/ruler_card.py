"""The ruler in words: the data and the look of the Overseer card on the six-fort page, and the
one line said when a lease opens or closes. Reads the book only; nothing here changes it.

The data is logs/ruler.json (SCHEMA 1), written each cycle by brain/features/f_ruler.py and read by
brain/dashboard_data.py. Code wrote every number in it; the names, reasons, the line and the wish
are the ruler's own words.
"""

from __future__ import annotations

import html

SCHEMA = 1
FILE = "ruler.json"
DAY = 1200
STOPS = {"danger_long": "danger stays too long", "food_low": "food runs low", "drink_low": "drink runs low",
         "clothes_low": "clothes run out", "haul_worse": "hauling falls behind", "site_lost": "the site is lost",
         "owner_off": "you switch it off", "deaths": "too many dwarves died"}
RESULTS = {"met": "kept", "part": "kept in part", "missed": "not kept in time", "stopped": "given up",
           "danger": "called off for danger", "void": "could not be measured", "owner": "stopped by you"}
MODES = {"live": "the AI rules", "scripted": "the free chooser rules, no AI", "frozen": "following the plan of its founding"}
# what a promise's number counts, by the kind of work: (one, several)
UNITS = {"temple": ("temple", "temples"), "jail": ("prison cell", "prison cells"), "archery": ("archery range", "archery ranges"),
         "library": ("library", "libraries"), "tavern": ("tavern", "taverns"),
         "dining": ("table in the dining halls", "tables in the dining halls"),
         "bedrooms": ("adult without a bedroom", "adults without a bedroom"), "craft": ("workshop of this kind", "workshops of this kind"),
         "bolts": ("bolt", "bolts"), "stores": ("kind of hospital supply short", "kinds of hospital supply short"),
         "suits": ("suit of body armour", "suits of body armour"), "renewal": ("old part made new", "old parts made new"),
         "mist": ("mist hall", "mist halls"), "magma": ("magma forge hall", "magma forge halls"),
         "nature": ("hall towards the land", "halls towards the land"), "plan": ("room of the great plan", "rooms of the great plan"),
         "depot": ("inner depot", "inner depots"), "ambush": ("falling slab", "falling slabs"), "bait": ("bait room", "bait rooms"),
         "landmark": ("landmark", "landmarks"), "missions": ("far trip brought home", "far trips brought home")}
WORK = {"temple": "a temple", "jail": "a jail", "archery": "an archery range", "library": "a library hall", "tavern": "a tavern",
        "dining": "a large dining hall", "bedrooms": "a bedroom for everyone", "bolts": "bolts", "stores": "a stocked hospital",
        "suits": "suits of armour", "renewal": "an old part made new", "mist": "a waterfall of mist", "magma": "a magma forge hall",
        "nature": "a hall towards the land", "plan": "the fort drawn whole", "depot": "a depot inside a gate",
        "ambush": "a falling slab for a great beast", "bait": "a baited trap room", "landmark": "a landmark hall",
        "missions": "a trip to a far place or for a lost artifact"}
SHOPS = {"Craftsdwarfs": "a craft shop", "Jewelers": "a jeweller's shop", "Leatherworks": "a leather works",
         "Clothiers": "a clothier's shop", "Loom": "a loom", "MetalsmithsForge": "a second forge",
         "Mechanics": "a mechanic's shop", "Bowyers": "a bowyer's shop"}
STANCES = {"build": "finer halls and rooms", "arm": "weapons, armour and bolts", "craft": "crafts and trade goods",
           "comfort": "beds, furniture and rooms", "grow": "room and stores for more people"}
DECREES = {"name_hall": "a hall is to be called", "name_squad": "a squad is to be called", "room": "a dwarf gets an own",
           "slab": "memorial slabs for the dead:"}
# why there was no answer, for the owner: what it means and what he can do. Others are told as they are.
TROUBLE = {
    "daily budget": "the day's token budget is used up; it asks again after midnight",
    "night budget": "the token budget is used up for this night: it holds for any twenty hours, midnight or not",
    "provider cooldown": "it rests after the subscription's limit was reached",
    "rate limit": "the subscription's limit is reached; it rests for five hours or more",
    "overage": "Claude would have charged extra usage: the call was dropped, and no other is made for 28 days",
    "signed in with a paid API key": "Claude on this PC would bill an API key: nothing more is asked today. Run claude, type "
                                     "/login and choose the claude.ai account",
    "not signed in": "Claude on this PC is not signed in. Run claude, type /login and choose the claude.ai account",
    "the sign-in was refused": "Claude's service refused the sign-in of this PC. Run claude, type /login and choose the claude.ai account",
    "no internet connection": "Claude's service can't be reached from this PC (no internet?); it looks again every ten minutes",
    "the connection failed": "the connection to Claude's service broke off",
    "backend unavailable": "the claude-agent-sdk package is missing on this PC",
    "api backend refused": "config.json asks for the paid API, and the ruler only uses the subscription",
    "purse unavailable": "its token count can't be read or written, so it asks nothing",
    "the model was refused": "the subscription does not offer the model it asked for",
    **dict.fromkeys(("worker exited", "watchdog exited", "could not run call", "invalid reply", "reply too large", "backend failed"),
                    "the program that asks the AI broke off without an answer"),
    "could not start call": "the program that asks the AI could not be started on this PC",
    "the service is overloaded": "Claude's service was overloaded just then",
    "timeout": "the AI did not answer in time", "unusable": "the AI's last answer could not be used",
    "the answer came too late": "the AI's last answer came too late for the fort"}
QUIET = ("call in flight", "stopped", "killed", "the ruler is switched off")      # no trouble: another fort asks, or you said so


def num(v) -> str:
    return "unknown" if type(v) not in (int, float) else f"{round(v, 1):g}"


def _kind(row) -> str:
    head, _, tail = str(row or "").partition(":")
    return "craft" if head == "craft" else tail


def work_of(row) -> str:
    """"hall:jail" -> "a jail"; "" for a row not known here."""
    kind, tail = _kind(row), str(row or "").partition(":")[2]
    return SHOPS.get(tail, f"a {tail} workshop") if kind == "craft" and tail else WORK.get(kind, "")


def count(v, row) -> str:
    unit = UNITS.get(_kind(row))
    return f"{num(v)} {unit[0 if v == 1 else 1]}" if unit else num(v)


def measured(start, now, target, row) -> str:
    """Where a promise's number stands beside what was promised and where it began."""
    if type(now) not in (int, float):
        return f"{count(target, row)} promised; today's number could not be read"
    if now == start:
        return f"still {count(now, row)}, {num(target)} promised"
    return f"{count(now, row)}, {num(target)} promised ({num(start)} at the start)"


def result_words(row: dict) -> str:
    """What came of a promise, failures as plainly as the rest."""
    result, got = row.get("result"), row.get("got")
    code = str(row.get("why") or "").partition(";")[0]            # ("food_low; the fort hurried it")
    if result == "met" and not row.get("did"):
        return "reached, but the everyday rules did it"
    words = RESULTS.get(result, str(result))
    if result == "met":
        return words + (f": {count(got, row.get('row'))} ({num(row.get('from'))} at the start)" if type(got) in (int, float) else "")
    if result == "danger" and code == "deaths":
        return "called off: too many dwarves died"
    if result == "part" and str(row.get("why")).startswith(("unfinished: ", "whole, but nobody")):      # (0.110: the bridge's own look)
        return f"{words}: {row['why'].removeprefix('unfinished: ')}" + (" stand" if row["why"].startswith("unfin") else "")
    if result in ("part", "missed"):
        if row.get("why") == "the ruler let it go":
            words = "the ruler let it go"
        words += f": {measured(row.get('from'), got, row.get('to'), row.get('row'))}"
    elif result == "stopped":
        words += f": {STOPS.get(code, row.get('why') or 'no reason kept')}"
    elif result == "owner" and row.get("why") == "the ruler was away":
        words = "ended: the ruler was off for more than ten days"
    return words


def name_of(entry: dict) -> str:
    return entry.get("name") or entry.get("title") or entry.get("row") or "?"


def full_name(entry: dict) -> str:
    """The ruler's own name for a work and what the work is."""
    name, what = name_of(entry), entry.get("title") or work_of(entry.get("row"))
    return f"{name} ({what})" if what and what.casefold() != name.casefold() else name


def decree_state(d: dict) -> str:
    """(0.110) A decree between the game's yes and the report that shows it, or given up; "" else."""
    if d.get("seen") is not None:
        return ""
    return "could not be done" if d.get("gone") is not None else "ordered, not seen yet" if d.get("did") is not None else ""


def trouble_words(why) -> str:
    if not why or why in QUIET:
        return ""
    return TROUBLE.get(why, f"the last call to the AI failed ({why})")


def _charter_words(c) -> str:
    if not isinstance(c, dict):
        return ""
    look = c.get("grammar") if isinstance(c.get("grammar"), dict) else {}
    plan = [WORK.get(k, "new workshops" if k == "craft" else k) for k in (c.get("plan") or [])[:3]]
    said_ = [("Wants: ", "; ".join(c.get("ambition") or [])), ("Can't leave alone: ", c.get("obsession")), ("Forbids: ", c.get("taboo")),
             ("Builds: ", " ".join(str(look[k]) for k in ("shape", "stone") if look.get(k)) + (" halls" if look.get("shape") else "")),
             ("First wishes: ", ", ".join(plan))]
    return ". ".join(a + str(b).rstrip(".") for a, b in said_ if b)


def said(event: dict) -> str | None:
    """The line for the panel and the log: a lease opened or closed, the AI's founding and councils, a decree;
    None for anything else. (The panel keeps the first 140 characters: what matters comes first.)"""
    what = event.get("event")
    if what == "opened":
        e = event["lease"]
        return f"The ruler begins {full_name(e)}" + (f": {e['why']}" if e.get("why") else "")
    if what == "closed":
        return f"The ruler's {full_name(event['row'])}: {result_words(event['row'])}"
    if what == "taboo":
        return event.get("words")
    if what == "undertaking" and event.get("stage") == "named":
        return f"The game shows it now: {event.get('name')} is the name on the ruler's hall"
    if what == "decree" and event.get("result") != "seen":
        words = {"lost": "was undone again", "refused": "the game would not have it", "unread": "could not be seen in the fort"}
        return f"A decree of the ruler's ({DECREES.get(event.get('kind'), 'an order')} {event.get('what')}): " \
               + words.get(event.get("result"), "not carried out") + (f": {event['why']}" if event.get("why") else "")
    if what == "founded" and event.get("by") == "live":
        return f"The fort has a ruler. {_charter_words(event.get('charter'))}"
    if what == "council":
        out = []
        if event.get("by") == "live" and event.get("next"):
            out.append("The ruler's council, next: " + ", then ".join(event["next"]))
        if event.get("orders"):
            out.append("The ruler decrees: " + "; ".join(event["orders"]))
        if event.get("by") == "live" and event.get("line"):
            out.append(f'"{event["line"]}"' if out else f'The ruler: "{event["line"]}"')
        return ". ".join(out) or None
    return None


def build(book: dict, mode: str, now: int, line: str = "", lit=None, waiting=None, work: str = "", trouble: str = "",
          asking: bool = False, spent=None) -> dict:
    """`work`: how the open lease's building or order stands (ruler_facts.lease_work); `trouble`: why the last
    call gave nothing; `spent`: the PC's token count for the day (ruler_purse.today, with its "at")."""
    from ruler_lease import SMALL
    leases = sorted(book.get("leases") or [], key=lambda e: e.get("kind") in SMALL)      # (0.111) the building work first
    lease, beside = (leases or [None])[0], leases[1:]
    charter, council = book.get("charter") or {}, (book.get("turns") or {}).get("council")
    out = {"v": SCHEMA, "mode": mode, "spotlight": lit, "waiting": waiting, "now": None, "line": line or "",
           "next": [full_name(x) for x in book.get("agenda") or []],
           "last": [{"name": full_name(r), "words": result_words(r), "good": r["result"] == "met" and bool(r.get("did")),
                     "days": max(0, now - r["closed"]) // DAY} for r in (book.get("ledger") or [])[::-1][:3]],
           "decrees": [{"kind": d["kind"], "what": str(d.get("what") or ""), "seen": d.get("seen") is not None,
                        **({"state": state} if (state := decree_state(d)) else {})}
                       for d in (book.get("decrees") or [])[::-1][:2]],
           "stance": (book.get("stance") or {}).get("name"), "wish": book.get("wish") or "",
           "ambition": (charter.get("ambition") or [""])[0], "character": _charter_words(charter),
           "asking": bool(asking), "trouble": trouble_words(trouble), "spent": spent if isinstance(spent, dict) else None,
           "council_days": max(0, now - council) // DAY if type(council) is int and mode == "live" else None}
    if beside:
        out["beside"] = [{"name": full_name(e), "stands": measured(e["start"], e.get("last"), e["target"], e.get("row")),
                          "days_left": max(0, e["deadline"] - now) // DAY} for e in beside[:1]]
    if lease:
        out["now"] = {"name": name_of(lease), "title": lease.get("title"), "why": lease.get("why"), "work": work or "",
                      "start": lease["start"], "last": lease.get("last"), "target": lease["target"],
                      "stands": measured(lease["start"], lease.get("last"), lease["target"], lease.get("row")),
                      "days_left": max(0, lease["deadline"] - now) // DAY, "waits": lease["state"] == "suspended",
                      "stop_if": [STOPS[c] for c in lease.get("stop_if") or [] if c in STOPS], "did": lease.get("did")}
    return out


def section(c) -> str:
    """The card on the page; "" when this fort has no ruler, or its file is not one of these."""
    if not isinstance(c, dict) or c.get("v") != SCHEMA:
        return ""
    try:
        return _section(c)
    except (AttributeError, KeyError, TypeError, ValueError):
        return ""                # an odd file never takes the fort's own card with it


def _days(n) -> str:
    return "today" if n == 0 else "1 day ago" if n == 1 else f"{n} days ago"


def _section(c: dict) -> str:

    def E(v):
        return html.escape(str(v if v is not None else ""), quote=True)

    def row(label, text, small=""):
        return f'<p class="rul"><b>{label}:</b> {E(text)}' + (f"<span>{E(small)}</span>" if small else "") + "</p>"
    out = [f'<h3>The ruler <span class="count">{E(MODES.get(c.get("mode"), ""))}'
           f'{", with a council each season" if c.get("spotlight") else ""}</span></h3>']
    if c.get("trouble"):
        out.append(f'<p class="rul bad"><b>No word from the AI:</b> {E(c["trouble"])}. The fort goes on without it.</p>')
    n = c.get("now")
    if n:
        title = f" ({n['title']})" if n.get("title") and n["title"] != n["name"] else ""
        stands = n.get("stands") or f"{num(n.get('last'))} now, {num(n['target'])} promised"
        state = ("rests while the fort mourns its dead" if c.get("grief") else "waits until the danger is over") if n.get("waits") else f"{n['days_left']} days left"
        out.append(row("Now", f"{n['name']}{title}", f"{stands}; {state}"))
        if n.get("work"):
            out.append(row("The work", n["work"]))
        if n.get("why"):
            out.append(row("Why", n["why"]))
        if n.get("stop_if"):
            out.append(row("It stops if", ", or ".join(n["stop_if"])))
    else:
        out.append(row("Now", "nothing of its own" + (f": {c['waiting']}" if c.get("waiting") else "")))
    for b in c.get("beside") or []:
        out.append(row("Beside it", b["name"], f"{b['stands']}; {b['days_left']} days left"))
    if c.get("next"):
        out.append(row("Next", "; ".join(c["next"])))
    last = c.get("last") or []
    if last:
        rows = "".join(f'<li>{E(r["name"])}: <em class="{"m did" if r["good"] else "no"}">{E(r["words"])}</em>'
                       f'<span>{_days(r["days"])}</span></li>' for r in last)
        out.append(f'<p class="rul"><b>What came of its last promise{"s" if len(last) > 1 else ""}</b></p><ul>{rows}</ul>')
    if c.get("decrees"):
        out.append(row("Decrees", "; ".join(
            f'{DECREES.get(d["kind"], d["kind"].replace("_", " "))}{" " + d["what"] if d["what"] else ""}'
            f' ({"done" if d["seen"] else d.get("state") or "not done yet"})' for d in c["decrees"])))
    if c.get("stance"):
        out.append(row("This season it favours", STANCES.get(c["stance"], c["stance"])))
    if c.get("character"):
        out.append(row("Its character", c["character"], f"its taboo gave way for {c['exceptions']}" if c.get("exceptions") else ""))
    if c.get("wish"):
        out.append(row("It wishes for", c["wish"]))
    if c.get("line"):
        out.append(f'<p class="quiet">"{E(c["line"])}"</p>')
    if c.get("mode") == "live":
        s, small = c.get("spent") or {}, []
        if c.get("asking"):
            small.append("The AI is being asked now")
        elif type(c.get("council_days")) is int:
            small.append(f"Last council {_days(c['council_days'])}")
        if type(s.get("used")) is int and type(s.get("left")) is int:
            small.append(f"{s['used']:,} tokens used on {s.get('at') or 'that day'} by the rulers on this PC, {s['left']:,} left")
        if small:
            out.append(f'<p class="quiet">{E(". ".join(small))}.</p>')
    return "".join(out)


CSS = """.rul{margin-bottom:5px;font-size:15px;line-height:1.36}.rul b{font-weight:600}.rul span{display:block;color:var(--soft);font-size:14px}
.rul.bad{color:var(--red)}
section.ruler li{margin-bottom:4px}section.ruler li em{font-style:normal;font-size:inherit}
"""
