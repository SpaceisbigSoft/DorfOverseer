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
         "owner_off": "you switch it off"}
RESULTS = {"met": "kept", "part": "kept in part", "missed": "not kept", "stopped": "given up",
           "danger": "called off for danger", "void": "could not be measured", "owner": "stopped by you"}
MODES = {"live": "the AI rules", "scripted": "the free chooser rules", "frozen": "following the founding's plan"}


def num(v) -> str:
    return "unknown" if type(v) not in (int, float) else f"{round(v, 1):g}"


def result_words(row: dict) -> str:
    """What came of a promise, failures as plainly as the rest."""
    result = row.get("result")
    if result == "met" and not row.get("did"):
        return "reached, but the everyday rules did it"
    words = RESULTS.get(result, str(result))
    if result in ("part", "missed"):
        words += f": {num(row.get('got'))} of {num(row.get('to'))}"
    elif result == "stopped":
        words += f": {STOPS.get(row.get('why'), row.get('why') or 'no reason kept')}"
    return words


def name_of(entry: dict) -> str:
    return entry.get("name") or entry.get("title") or entry.get("row") or "?"


def said(event: dict) -> str | None:
    """The line for the panel and the log when a lease opens or closes; None for anything else."""
    if event.get("event") == "opened":
        e = event["lease"]
        title = f" ({e['title']})" if e.get("title") and e["title"] != name_of(e) else ""
        return f"The ruler begins {name_of(e)}{title}" + (f": {e['why']}" if e.get("why") else "")
    if event.get("event") == "closed":
        return f"The ruler's {name_of(event['row'])}: {result_words(event['row'])}"
    return None


def build(book: dict, mode: str, now: int, line: str = "", lit=None, waiting=None) -> dict:
    lease = (book.get("leases") or [None])[0]
    out = {"v": SCHEMA, "mode": mode, "spotlight": lit, "waiting": waiting, "now": None, "line": line or "",
           "next": [name_of(x) for x in book.get("agenda") or []],
           "last": [{"name": name_of(r), "words": result_words(r), "good": r["result"] == "met",
                     "days": max(0, now - r["closed"]) // DAY} for r in (book.get("ledger") or [])[::-1][:3]],
           "decrees": [{"kind": d["kind"], "what": str(d.get("what") or ""), "seen": d.get("seen") is not None}
                       for d in (book.get("decrees") or [])[::-1][:2]],
           "stance": (book.get("stance") or {}).get("name"), "wish": book.get("wish") or "",
           "ambition": ((book.get("charter") or {}).get("ambition") or [""])[0]}
    if lease:
        out["now"] = {"name": name_of(lease), "title": lease.get("title"), "why": lease.get("why"),
                      "start": lease["start"], "last": lease.get("last"), "target": lease["target"],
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


def _section(c: dict) -> str:

    def E(v):
        return html.escape(str(v if v is not None else ""), quote=True)
    out = [f'<h3>Overseer <span class="count">{E(MODES.get(c.get("mode"), ""))}'
           f'{", in the spotlight" if c.get("spotlight") else ""}</span></h3>']
    n = c.get("now")
    if n:
        title = f" ({E(n['title'])})" if n.get("title") and n["title"] != n["name"] else ""
        state = "waits until the danger is over" if n.get("waits") else f"{n['days_left']} days left"
        out.append(f'<p class="rul"><b>Now:</b> {E(n["name"])}{title}'
                   f'<span>{E(num(n.get("last")))} now, {E(num(n["target"]))} promised; {E(state)}</span></p>')
        if n.get("why"):
            out.append(f'<p class="rul"><b>Why:</b> {E(n["why"])}</p>')
        if n.get("stop_if"):
            out.append(f'<p class="rul"><b>I\'ll stop if:</b> {E(", or ".join(n["stop_if"]))}</p>')
    else:
        out.append(f'<p class="rul"><b>Now:</b> nothing of its own{": " + E(c["waiting"]) if c.get("waiting") else ""}</p>')
    if c.get("next"):
        out.append(f'<p class="rul"><b>Next:</b> {E("; ".join(c["next"]))}</p>')
    last = c.get("last") or []
    if last:
        rows = "".join(f'<li>{E(r["name"])}: <em class="{"m did" if r["good"] else "no"}">{E(r["words"])}</em>'
                       f'<span>{r["days"]} days ago</span></li>' for r in last)
        out.append(f'<p class="rul"><b>Last promise{"s" if len(last) > 1 else ""}</b></p><ul>{rows}</ul>')
    if c.get("decrees"):
        out.append('<p class="rul"><b>Decrees:</b> ' + "; ".join(
            f'{E(d["kind"].replace("_", " "))}{" " + E(d["what"]) if d["what"] else ""}'
            f' ({"done" if d["seen"] else "not done yet"})' for d in c["decrees"]) + "</p>")
    if c.get("stance"):
        out.append(f'<p class="rul"><b>Stance:</b> {E(c["stance"])}</p>')
    if c.get("wish"):
        out.append(f'<p class="rul"><b>Wishes for:</b> {E(c["wish"])}</p>')
    if c.get("line"):
        out.append(f'<p class="quiet">"{E(c["line"])}"</p>')
    return "".join(out)


CSS = """.rul{margin-bottom:5px;font-size:15px;line-height:1.36}.rul b{font-weight:600}.rul span{display:block;color:var(--soft);font-size:14px}
section.ruler li{margin-bottom:4px}section.ruler li em{font-style:normal;font-size:inherit}
"""
