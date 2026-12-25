"""Fort Watch: one page for the six forts, side by side.

    python brain\\watch_page.py [--forts <folder> ...] [--out <file>] [--serve [port]] [--lan] [--open]
                               [--every 5] [--once] [--as-of "2026-12-05T21:07:30"]

Without --forts: this project's folder and its neighbours (DF-AI, DF-AI-B .. DF-AI-F).
Without --out: logs/fort-watch.html. The file is written again every few seconds until
Ctrl-C; open it in a browser and leave it, it renews itself. --serve also gives the page
on http://127.0.0.1:8787 (this PC only); --lan too for a phone or another PC of the
same home network (it prints the address; Windows asks once whether to allow it; the
page can only be looked at, and nobody outside the network is answered). --as-of shows a finished run as it
stood at its end (refused when a fort has later entries: the files hold only the last state).

It reads the forts' logs folders (brain/dashboard_data.FortReader) and writes the one
file: nothing in the game, nothing in the forts' logs, nothing sent anywhere, and the
page itself loads nothing from outside.

For each fort, at a glance: its state (running, paused, starting, quiet, stopped,
fallen, not started, missing), date, danger now, people, happiness, drink and food,
soldiers with a weapon, its dead and the last one's cause, what the AI is doing and
why, the last trouble. Under "More": what it is thinking (logs/thinking.json,
brain/thinking.py), its last story lines (saga.jsonl, else the journal's events), its
heroes, its dead, its speed; open on a wide screen, shut on a phone, and it stays as
you leave it. At the top: the fort to watch now, and why, and any fort that has
stopped; on a phone also all six in a row.
"""

from __future__ import annotations

import argparse
import html
import ipaddress
import re
import socket
import sys
import threading
import time
import traceback
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dashboard_data import FortReader  # noqa: E402
from dfhack import write_atomic  # noqa: E402
import ruler_card  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PORT = 8787
HOME_NETS = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16")]
HALF_LIFE_S = 300           # an event counts half as much five real minutes later
EVENT_MAX_S = 1500
SWITCH_S, SWITCH_LEAD = 45, 25     # the pointer stays this long, unless another fort leads by this much
TREND_DAYS = 336
# about how long one drink and one meal last a dwarf (DF: ~8 meals a year; ~4 drinks a season)
DRINK_DAYS, MEAL_DAYS = 21, 42

STATES = {"running": "Running", "paused": "Paused", "starting": "Starting", "stale": "Quiet", "stopped": "Stopped",
          "fallen": "Fallen", "waiting": "Not started", "missing": "No folder", "error": "Unreadable"}


# --- which fort to watch ---------------------------------------------------------------

def ago(s: float) -> str:
    m = int(max(0, s) // 60)
    return "just now" if m < 1 else f"{m} min ago" if m < 90 else f"{m // 60} h ago" if m < 2880 else f"{m // 1440} days ago"


def drama(f: dict, now: float) -> tuple[float, list[str]]:
    """(score, reasons, the strongest first) for the pointer."""
    if f["state"] not in ("running", "paused"):
        return 0.0, []
    parts: list[tuple[float, str]] = []
    d = f["danger"]
    if d["level"] and d["why"]:
        parts.append(({3: 80, 2: 30, 1: 10}[d["level"]] + 5 * min(3, len(d["why"]) - 1), "; ".join(d["why"][:2])))
    for m in f["moods"]:
        parts.append((6, f"{first_name(m['name'])} has gone mad") if m.get("mad") else
                     (14, f"{first_name(m['name'])} is in a strange mood"))
    seen: dict[str, int] = {}
    for e in reversed(f["events"]):
        at = e.get("at")
        if not at or now - at > EVENT_MAX_S:
            break
        n = seen[e["kind"]] = seen.get(e["kind"], 0) + 1
        if now >= at - 5 and n <= 4:
            parts.append((e["points"] * 0.5 ** (max(0, now - at) / HALF_LIFE_S) / n, f"{e['text'].rstrip('.!')} ({ago(now - at)})"))
    v = f["vitals"]
    if isinstance(v.get("drink_each"), (int, float)) and v["drink_each"] < 1:
        parts.append((20, "the drink is running out"))
    st = v.get("stress")
    if st and sum(st) and sum(st[:2]) / sum(st) > 0.15:
        parts.append((12, "many dwarves are close to breaking"))
    parts.sort(key=lambda p: -p[0])
    score = sum(p[0] for p in parts) * (0.4 if f["state"] == "paused" else 1)
    return round(score, 1), [p[1] for p in parts[:3] if p[0] >= 3]


def first_name(name) -> str:
    m = re.match(r'^(\S+).*?(\s"[^"]+")?(?:,|$)', str(name))
    return (m.group(1) + (m.group(2) or "")) if m else str(name)


class Pointer:
    """The fort to watch, kept for SWITCH_S real seconds so it doesn't flicker."""

    def __init__(self):
        self.letter, self.since = None, 0.0

    def pick(self, forts: list[dict], now: float) -> dict | None:
        rows = sorted(((*drama(f, now), f) for f in forts if f["state"] in ("running", "paused")), key=lambda r: -r[0])
        if not rows:
            self.letter = None
            return None
        top = rows[0]
        cur = next((r for r in rows if r[2]["letter"] == self.letter), None)
        if cur and cur is not top and now - self.since < SWITCH_S and top[0] - cur[0] < SWITCH_LEAD:
            top = cur
        if top[2]["letter"] != self.letter:
            self.letter, self.since = top[2]["letter"], now
        other = next((r for r in rows if r is not top and r[0] >= 8 and r[1]), None)
        return {"letter": self.letter, "score": top[0], "why": top[1],
                "next": {"letter": other[2]["letter"], "why": other[1][0]} if other else None}


# --- the page ------------------------------------------------------------------------------

def E(v) -> str:
    """Game text, safe in the page."""
    return html.escape(" ".join(str("" if v is None else v).split()), quote=True)


def num(v, digits=0) -> str:
    if not isinstance(v, (int, float)) or isinstance(v, bool):
        return "?"
    return f"{v:,.{digits}f}"


def spark(rows: list[dict], key: str, words: str, floor0: bool = True) -> str:
    """A small line of the last game year; its two ends in the title."""
    if not rows:
        return '<span class="spark none"></span>'
    last = rows[-1]["day"]
    vals = [(r["day"], r[key]) for r in rows if isinstance(r.get(key), (int, float)) and last - r["day"] <= TREND_DAYS]
    if len(vals) < 3:
        return '<span class="spark none"></span>'
    step = max(1, len(vals) // 70)
    pts = [vals[i] for i in range(0, len(vals), step)]
    if pts[-1] != vals[-1]:
        pts.append(vals[-1])
    lo = 0 if floor0 else min(v for _, v in pts)
    hi = max(v for _, v in pts)
    span, wide = (hi - lo) or 1, (pts[-1][0] - pts[0][0]) or 1
    xy = [(1 + 94 * (d - pts[0][0]) / wide, 22 - 19 * (v - lo) / span) for d, v in pts]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    d = 0 if all(float(v).is_integer() for _, v in pts) else 1          # (0.112) "99 dwarves", not "99.0"
    title = E(f"{words}, last {int(wide)} days: {num(pts[0][1], d)} to {num(pts[-1][1], d)} (highest {num(hi, d)})")
    return (f'<svg class="spark" viewBox="0 0 100 24" preserveAspectRatio="none" role="img" aria-label="{title}"><title>{title}</title>'
            f'<polyline points="{line}"/></svg>')


STRESS_WORDS = ("miserable", "very unhappy", "unhappy", "fine", "content", "happy", "ecstatic")


def mood_word(st) -> str:
    if not st or not sum(st):
        return "unknown"
    n = sum(st)
    bad, worst, good = sum(st[:3]) / n, sum(st[:2]) / n, sum(st[5:]) / n
    return ("breaking" if worst > 0.15 else "troubled" if bad > 0.25 else "uneasy" if bad > 0.12 or worst > 0.05
            else "cheerful" if good > 0.4 else "content")


def mood_bar(st) -> str:
    if not st or not sum(st):
        return '<span class="bar none"></span>'
    title = E(", ".join(f"{k} {w}" for k, w in zip(st, STRESS_WORDS) if k))
    bits = "".join(f'<i class="s{i}" style="flex-grow:{k}"></i>' for i, k in enumerate(st) if k)
    return f'<span class="bar" role="img" aria-label="{title}" title="{title}">{bits}</span>'


def army_bar(v: dict) -> str:
    a, n = v.get("armed"), v.get("soldiers")
    if not isinstance(a, (int, float)) or not n:
        return '<span class="bar none"></span>'
    return (f'<span class="bar army" title="{num(a)} of {num(n)} soldiers have a weapon in hand">'
            f'<i class="armed" style="flex-grow:{a}"></i><i class="bare" style="flex-grow:{max(0, n - a)}"></i></span>')


def row(label: str, chart: str, value: str, note: str = "", cls: str = "") -> str:
    return (f'<div class="row {cls}"><dt>{label}</dt><dd class="chart">{chart}</dd>'
            f'<dd class="val"><b>{value}</b>{f"<small>{note}</small>" if note else ""}</dd></div>')


def store(each, days: int) -> tuple[str, str]:
    """('136', 'days') for a stock per dwarf; low ones say so."""
    if not isinstance(each, (int, float)):
        return "?", "not known"
    return num(each * days), "days left"


def vitals_html(f: dict) -> str:
    v, t = f["vitals"], f["trend"]
    st = v.get("stress")
    drink, meals = store(v.get("drink_each"), DRINK_DAYS), store(v.get("meals_each"), MEAL_DAYS)

    def low(each, at):
        return "low" if isinstance(each, (int, float)) and each < at else ""
    kids = v.get("children")
    rows = [
        row("People", spark(t, "pop", "dwarves"), num(v.get("people")), f"{num(kids)} child{'' if kids == 1 else 'ren'}" if kids else ""),
        row("Happiness", mood_bar(st), f"<i>{mood_word(st)}</i>", f"{sum(st[:3])} unhappy" if st else "", "low" if mood_word(st) in ("breaking", "troubled") else ""),
        row("Drink", spark(t, "drink_pd", "drinks a dwarf"), drink[0], drink[1], low(v.get("drink_each"), 2)),
        row("Food", spark(t, "meals_pd", "meals a dwarf"), meals[0], meals[1], low(v.get("meals_each"), 1)),
        row("Soldiers", army_bar(v), f"{num(v.get('armed'))}<span class=\"of\"> of {num(v.get('soldiers'))}</span>", "armed",
            "low" if v.get("soldiers") and (v.get("armed") or 0) < 0.3 * v["soldiers"] else "")
        if v.get("soldiers") != 0 else row("Soldiers", '<span class="bar none"></span>', "none"),
    ]
    note = f'<p class="asof">Happiness and soldiers as of {E(f["vitals_from"])}</p>' if f["vitals_from"] not in ("", "now") else ""
    return f'<dl class="vitals">{"".join(rows)}</dl>{note}'


def last_death_html(f: dict) -> str:
    """How many died, and the last one with its cause."""
    n, last = f["died"], (f["deaths"] or [None])[0]
    if not last:
        return '<div class="fact"><h3>The dead</h3><p>Nobody has died</p></div>'
    return (f'<div class="fact"><h3>The dead <b class="big">{n}</b></h3><p>{E(cap(last["text"]))}</p>'
            f'<small>{E(last.get("when"))}</small></div>')


def doing_html(f: dict) -> str:
    """The last thing it did that went well, and why, in one line each."""
    was = f["state"] in ("stopped", "fallen", "stale", "starting")
    d = next((d for d in f["did"] if d.get("ok") is True), f["did"][0] if f["did"] else None)
    goal = next((g for g in f["goals"] if g.get("state") == "did"), None)
    head = "Last thing it did" if was else "Doing now"
    if not d and goal:
        d = {"do": goal.get("goal"), "why": goal.get("why")}
    if not d:
        return f'<div class="fact"><h3>{head}</h3><p class="quiet">Nothing to tell yet</p></div>'
    return (f'<div class="fact"><h3>{head}</h3><p>{E(cap(d.get("do")))}</p>'
            + (f'<small>{E(cap(d.get("why")))}</small>' if d.get("why") else "") + "</div>")


def days_ago(n) -> str:
    if not isinstance(n, int):
        return ""
    if n < 1:
        return "today"
    if n < 56:
        return f"{n} day{'' if n == 1 else 's'} ago"
    return f"{n // 28} months ago" if n < 672 else f"{n // 336} years ago"


def trouble_html(f: dict) -> str:
    t = f.get("trouble")
    if not t:
        return '<div class="fact"><h3>Last trouble</h3><p>None on record</p></div>'
    return (f'<div class="fact"><h3>Last trouble</h3><p>{E(cap(t["text"].rstrip(".!")))}</p>'
            f'<small>{E(days_ago(t.get("days")))}</small></div>')


def speed_html(f: dict) -> str:
    sp = f["speed"]
    bits = [f'{num(sp["days_min"], 1)} game days a minute'] if sp.get("days_min") else []
    bits += [f'{num(sp["fps"])} frames a second'] if sp.get("fps") else []
    return f'<h3>Speed</h3><p>{E(", ".join(bits))}</p>' if bits else ""


def danger_html(f: dict) -> str:
    d = f["danger"]
    if f["state"] in ("stopped", "fallen", "stale", "starting"):
        lead, cls = {"fallen": ("The fort has fallen", "d3"), "stopped": ("Not running", "off"), "stale": ("No news", "d1"),
                     "starting": ("Starting", "d1")}[f["state"]]
        return f'<p class="now {cls}"><b>{lead}</b><span>{E(f["state_why"])}</span></p>'
    if not d.get("known") and not d["level"]:
        return '<p class="now d1"><b>Danger unknown</b><span>The last report could not say</span></p>'
    if d["level"] == 0:
        extra = ""
        if f["moods"]:
            m = f["moods"][0]
            extra = f'{first_name(m["name"])} {"has gone mad: " if m.get("mad") else "is "}{m["mood"] or "in a strange mood"}' + (f', working at a {m["shop"].rstrip("s").lower()}\'s workshop' if m.get("shop") and not m.get("mad") else "")
        return f'<p class="now d0"><b>No danger</b><span>{E(extra) or "Nothing threatens the dwarves"}</span></p>'
    lead = {1: "Watchful", 2: "Alarm", 3: "Danger"}[d["level"]]
    return f'<p class="now d{d["level"]}"><b>{lead}</b><span>{E(cap("; ".join(d["why"][:3])))}</span></p>'


MARK = {"did": "Under way", "next": "Next"}


def cap(t) -> str:
    t = str(t or "")
    return t[:1].upper() + t[1:]


def thinking_html(f: dict, now: float) -> str:
    was = f["state"] in ("stopped", "fallen", "stale", "starting")
    out = [f'<h3>What it {"was" if was else "is"} thinking</h3>']
    s = f["season"]
    if s and (s.get("goal") or s.get("line")):
        head = cap(f"This season: {s['goal']}") if s.get("goal") else s["line"]
        why = f"<span>{E(cap(s['why']))}</span>" if s.get("why") else ""
        out.append(f'<p class="heart"><b>{E(head)}</b>{why}</p>')
    goals = [g for g in f["goals"] if g.get("state") != "holding"]
    if goals:
        out.append("<h4>Working toward</h4><ul class=\"goals\">" + "".join(
            f'<li><b>{E(cap(g.get("goal")))}</b> <em class="m {E(g.get("state"))}">{MARK.get(g.get("state"), "")}</em>'
            f'<span>{E(cap(g.get("why")))}</span></li>' for g in goals[:4]) + "</ul>")
    if f["did"]:
        def went(d):
            if d.get("ok") is True:
                return ""
            return ('<span class="no">The game said no: ' + E(d.get("error") or "no reason given") + "</span>" if d.get("ok") is False
                    else '<span class="no">No answer from the game yet</span>')
        out.append("<h4>Just did</h4><ul>" + "".join(
            f'<li><b>{E(cap(d.get("do")))}</b><span>{E(cap(d.get("why")))}</span>{went(d)}</li>' for d in f["did"][:3]) + "</ul>")
    if f["holds"]:
        out.append("<h4>Wants, but is holding back</h4><ul class=\"holds\">" + "".join(
            f'<li><b>{E(cap(h.get("goal")))}</b><span>{E(cap(h.get("why")))}</span></li>' for h in f["holds"][:3]) + "</ul>")
    if f["next"]:
        out.append(f'<p class="next">Next in line: {E("; ".join(f["next"][:4]))}</p>')
    if f["thinking_at"] is None and f["state"] in ("running", "paused", "stale"):
        out.append('<p class="quiet">Its goals show here once this fort runs the newer version.</p>')
    if len(out) == 1:
        out.append('<p class="quiet">Nothing to tell yet.</p>')
    return "".join(out)


def story_html(f: dict) -> str:
    lines = "".join(f'<li><time>{E(x.get("when"))}</time>{E(cap(x["text"]))}</li>' for x in f["story"][:5])
    return "<h3>Its story</h3>" + (f'<ol class="story">{lines}</ol>' if lines else '<p class="quiet">No story yet.</p>')


def heroes_html(f: dict) -> str:
    def one(h):
        fell = f'<em class="fell">{"fell " + E(h["fell"]) if h["fell"] != "in the story" else "dead"}</em>' if h.get("fell") else ""
        more = f" and {len(h['deeds']) - 2} more" if len(h["deeds"]) > 2 else ""
        return f'<li><b>{E(h["name"])}</b>{fell}<span>{E(cap("; ".join(h["deeds"][:2])))}{more}</span></li>'
    lines = "".join(one(h) for h in f["heroes"][:3])
    return "<h3>Heroes</h3>" + (f"<ul>{lines}</ul>" if lines else '<p class="quiet">None yet.</p>')


def deaths_html(f: dict) -> str:
    n = f["died"]
    lines = "".join(f'<li><time>{E(x["when"])}</time>{E(x["text"])}</li>' for x in f["deaths"][:3])
    return (f'<h3>The dead <span class="count">{n}</span></h3>'
            + (f'<ol class="story">{lines}</ol>' if lines else '<p class="quiet">Nobody has died in this story.</p>'))


def card(f: dict, now: float, pick: bool, ruled: bool = False) -> str:
    """`ruled`: a fort on the page has a ruler, so every fort keeps a row for its card (0.109)."""
    st = f["state"]
    word = f["word"]
    chip = STATES.get(st, st)
    since = ""
    if st in ("stopped", "stale", "fallen") and word:
        since = f"last word {ago(now - word)}, {datetime.fromtimestamp(word).strftime('%d %b %H:%M').lstrip('0')}"
    elif f["state_why"] and st not in ("running",):
        since = f["state_why"]
    head = (f'<header><span class="letter">{E(f["letter"])}</span><div><h2>{E(f["fort"] or "Fort " + f["letter"])}</h2>'
            f'<p class="date">{E(f["date"]) or "&nbsp;"}</p></div><p class="chip {st}"><b>{chip}</b><small>{E(since)}</small></p></header>')
    if st in ("missing", "waiting", "error") or (f["tick"] is None and not f["vitals"].get("people")):
        why = {"missing": f"There is no folder {Path(f['folder']).name}", "error": f["state_why"]}.get(st, "It will appear here when its keeper has loaded a fort.")
        return (f'<article class="fort {st} empty">{head}<p class="now off"><b>{chip}</b><span>{E(why)}</span></p>'
                + "<section></section>" * (6 if ruled else 5) + "</article>")
    overseer = f'<section class="ruler">{ruler_card.section(f.get("ruler"))}</section>' if ruled else ""
    more = (f'<section>{thinking_html(f, now)}</section><section>{story_html(f)}</section>'
            f'<section>{heroes_html(f)}</section><section>{deaths_html(f)}</section>'
            + (f'<section>{speed_html(f)}</section>' if f["speed"] else ""))
    return (f'<article class="fort {st}{" pick" if pick else ""}" id="fort-{E(f["letter"])}">{head}{danger_html(f)}'
            f'<section>{vitals_html(f)}</section><section>{last_death_html(f)}</section><section>{doing_html(f)}</section>'
            f'<section>{trouble_html(f)}</section>{overseer}<details data-k="{E(f["letter"])}"><summary>More</summary>{more}</details></article>')


def gone_html(forts: list[dict]) -> str:
    """The forts that ran and no longer do: the first thing to know from another room."""
    by: dict = {}                      # forts that went together (the PC, the night) in one line
    for f in forts:
        if f["state"] in GONE and not f["old"]:
            by.setdefault((f["state"], f["state_why"]), []).append(f["letter"])
    lines = []
    for (state, why), who in by.items():
        names = [f'<a href="#fort-{E(x)}">{E(x)}</a>' for x in who]
        words = GONE[state] if len(who) == 1 else GONE[state].replace("has ", "have ").replace("is ", "are ")
        lines.append(f'<li>{", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else names[0]} {words}: {E(why)}</li>')
    return f'<ul class="gone">{"".join(lines)}</ul>' if lines else ""


GONE = {"stopped": "has stopped", "fallen": "has fallen", "stale": "is silent", "error": "can't be read"}


def strip_html(forts: list[dict]) -> str:
    """All forts in a row, for a phone."""
    def one(f):
        st, d = f["state"], f["danger"]
        cls = "bad" if st in GONE else "off" if st not in ("running", "paused") else f"d{d['level']}" if d.get("known") or d["level"] else "d1"
        word = STATES.get(st, st) if st != "running" else {0: "Safe", 1: "Watchful", 2: "Alarm", 3: "Danger"}[d["level"]] if cls != "d1" or d["level"] else "Unknown"
        n = f["vitals"].get("people")
        return (f'<a class="{cls}" href="#fort-{E(f["letter"])}"><b>{E(f["letter"])}</b><span>{E(word)}</span>'
                f'<small>{num(n) + " people" if n is not None else "&nbsp;"}</small></a>')
    return f'<nav class="strip" aria-label="All forts">{"".join(one(f) for f in forts)}</nav>'


def pointer_html(p: dict | None, forts: list[dict]) -> str:
    if p is None:
        n = {k: sum(1 for f in forts if f["state"] == k) for k in STATES}
        words = ", ".join(f"{v} {STATES[k].lower()}" for k, v in n.items() if v)
        return f'<div class="watch none"><p class="lead">No fort is running</p><p class="why">{E(cap(words))}.</p></div>'
    if not p["why"] or p["score"] < 8:
        blind = [f["letter"] for f in forts if f["state"] in ("running", "paused") and not f["danger"].get("known")]
        if blind:
            return ('<div class="watch calm"><p class="lead">Danger unknown</p>'
                    f'<p class="why">The last word from {E(", ".join(blind))} could not say whether anything threatens it.</p></div>')
        return ('<div class="watch calm"><p class="lead">All is quiet</p>'
                f'<p class="why">{E("Most going on in " + p["letter"] + ": " + p["why"][0]) if p["why"] else "Nothing out of the ordinary in any fort."}</p></div>')
    nxt = f'<p class="also">Then {E(p["next"]["letter"])}: {E(p["next"]["why"])}</p>' if p["next"] else ""
    return (f'<div class="watch"><p class="lead">Watch <a href="#fort-{E(p["letter"])}">{E(p["letter"])}</a> now</p>'
            f'<p class="why">{E(cap("; ".join(p["why"][:2])))}</p>{nxt}</div>')


CSS = """
:root{--bg:#15171a;--slab:#1c1f23;--slab2:#23272c;--line:#31363c;--ink:#ece7dc;--soft:#b4b0a5;--dim:#8d8b83;
--lamp:#e6b05a;--red:#ef7b62;--moss:#8fbf92;--water:#8ab0cf}
*{box-sizing:border-box;margin:0}
html{background:var(--bg);color:var(--ink);font:15px/1.42 "Segoe UI Variable Text","Segoe UI",system-ui,"Helvetica Neue",Arial,sans-serif;
color-scheme:dark}
body{padding:20px 22px 40px;font-variant-numeric:tabular-nums}
ul,ol{list-style:none;padding:0}a{color:inherit}
.top{display:flex;gap:32px;align-items:flex-start;justify-content:space-between;margin-bottom:18px}
.watch{border-left:5px solid var(--lamp);padding:2px 0 4px 18px;max-width:1150px}
.watch.calm,.watch.none{border-color:var(--line)}
.lead{font-size:38px;line-height:1.1;font-weight:650;letter-spacing:-.01em}.lead a{color:var(--lamp);text-decoration:none}
.why{font-size:20px;margin-top:6px;line-height:1.35}.also{color:var(--soft);margin-top:4px;font-size:16px}
.clock{color:var(--soft);text-align:right;white-space:nowrap;font-size:14px}.clock b{display:block;color:var(--ink);font-size:17px;font-weight:600}
#dead{display:none;background:#4a2119;color:#ffd9cf;padding:10px 14px;margin-bottom:14px;font-size:17px}
.past{background:var(--slab2);color:var(--ink);padding:8px 14px;margin-bottom:14px}
.forts{display:grid;gap:12px;grid-template-columns:repeat(var(--n,3),minmax(0,1fr))}
.fort{display:grid;grid-row:span 7;grid-template-rows:subgrid;row-gap:0;background:var(--slab);border-top:4px solid var(--line);
padding:0 16px 14px;min-width:0;overflow-wrap:break-word}
.fort.pick{border-top-color:var(--lamp);background:var(--slab2)}
.fort>*{min-width:0}
header{display:grid;grid-template-columns:auto 1fr;column-gap:12px;align-items:center;padding:12px 0 10px}
.letter{font-size:58px;line-height:.9;font-weight:700;min-width:44px}.pick .letter{color:var(--lamp)}
h2{font-size:17px;font-weight:600;line-height:1.2}.date{color:var(--soft);font-size:16px}
.chip{grid-column:1/-1;margin-top:8px;display:flex;gap:8px;align-items:baseline;flex-wrap:wrap}
.chip b{font-weight:600}.chip b:before{content:"";display:inline-block;width:10px;height:10px;border-radius:50%;background:var(--dim);margin-right:7px}
.chip small{color:var(--dim);font-size:13px}
.chip.running b:before{background:var(--moss)}.chip.paused b:before,.chip.stale b:before{background:var(--lamp)}
.chip.stopped,.chip.fallen{background:#4a2119;color:#ffd9cf;padding:5px 10px}.chip.stopped small,.chip.fallen small{color:#ffd9cf}
.chip.starting b:before{background:none;border:2px solid var(--water)}.chip.fallen b:before{background:var(--red);border-radius:0}
.chip.stopped b:before{background:var(--red);border-radius:0}.chip.waiting b:before,.chip.missing b:before{background:none;border:2px solid var(--dim)}
.now{margin:0 -16px;padding:9px 16px;background:#20252a;border-left:4px solid var(--moss)}
.now b{display:block;font-size:20px;line-height:1.2}.now span{color:var(--soft)}
.now.d0 b{color:var(--moss)}.now.d1{border-color:var(--water)}.now.d1 b{color:var(--water)}
.now.d2{border-color:var(--lamp);background:#332a1b}.now.d2 b{color:var(--lamp)}
.now.d3{border-color:var(--red);background:#3f221c}.now.d3 b{color:var(--red)}.now.d2 span,.now.d3 span{color:var(--ink)}
.now.off{border-color:var(--dim)}.now.off b{color:var(--soft)}
.vitals{padding:10px 0 4px}.row{display:grid;grid-template-columns:70px minmax(30px,1fr) minmax(98px,auto);gap:8px;align-items:center;min-height:35px}
dt{color:var(--soft);font-size:14px}dd{min-width:0}.val{text-align:right;white-space:nowrap}
.val b{font-size:23px;font-weight:600;line-height:1}.val small{color:var(--soft);font-size:13px;margin-left:5px}.val i{font-style:normal;font-size:18px}.of{font-size:16px;font-weight:400;color:var(--soft)}
.low .val b{color:var(--red)}
.spark{display:block;width:100%;height:24px;overflow:visible}.spark polyline{fill:none;stroke:var(--water);stroke-width:1.7;vector-effect:non-scaling-stroke;stroke-linejoin:round}
.plain{white-space:nowrap;color:var(--dim);font-size:13px}
.bar{display:flex;gap:2px;height:12px}.bar i{min-width:2px}.bar.none{height:2px;background:var(--line)}
.s0{background:#d9513a}.s1{background:#e07a5c}.s2{background:#dba58a}.s3{background:#6d6f6c}.s4{background:#57695b}.s5{background:#79a87d}.s6{background:#a7d6a6}
.armed{background:var(--water)}.bare{background:#3b4249}
.asof{color:var(--dim);font-size:12.5px;padding-bottom:4px}
section{border-top:1px solid var(--line);padding:10px 0 12px}.now+section{border-top:0;padding-top:0}.empty section{border:0;padding:0}
h3{font-size:16px;font-weight:650;margin-bottom:6px}h4{font-size:13.5px;font-weight:600;color:var(--lamp);margin:12px 0 4px}
.fact h3{font-size:14px;font-weight:400;color:var(--soft);margin-bottom:2px;display:flex;align-items:baseline;gap:8px}
.fact .big{font-size:23px;line-height:1;color:var(--ink);font-weight:600}.fact p{font-size:17px;line-height:1.3;font-weight:600}
.fact p.quiet{font-weight:400}.fact small{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:3;overflow:hidden;color:var(--soft);font-size:14px;margin-top:2px}
summary{cursor:pointer;color:var(--soft);padding:12px 0;border-top:1px solid var(--line);font-size:15px}summary+section{border-top:0;padding-top:0}
summary:focus-visible,a:focus-visible{outline:2px solid var(--lamp);outline-offset:2px}
.gone{background:#4a2119;color:#ffd9cf;padding:10px 14px;margin-bottom:14px;font-size:20px}.gone li{margin:0}.gone a{font-weight:700}
.strip{display:none}
.count{color:var(--soft);font-weight:400;margin-left:4px}
li{margin-bottom:8px;line-height:1.36}li b,.heart b{font-weight:600;display:inline}li span,.heart span{display:block;color:var(--soft);font-size:14px}
.m{font-style:normal;font-size:12.5px;color:var(--dim);margin-left:4px;white-space:nowrap}.m.did{color:var(--moss)}.m.holding{color:var(--lamp)}
li .no{color:var(--red)}.fell{font-style:normal;font-size:12.5px;color:var(--red);margin-left:6px;white-space:nowrap}
.next,.quiet{color:var(--dim);font-size:14px}.next{margin-top:10px}
.story li{font:16px/1.4 Constantia,"Iowan Old Style",Georgia,serif}.story time{display:block;font:12.5px/1.3 "Segoe UI",system-ui,sans-serif;color:var(--dim)}
.fort.stopped .vitals,.fort.fallen .vitals,.fort.stale .vitals{opacity:.62}
@media(max-width:1699px){.forts{--n:3!important}}
@media(max-width:899px){.forts{--n:2!important}.top{flex-direction:column;gap:12px}.clock{text-align:left}}
@media(max-width:619px){.forts{--n:1!important}body{padding:12px 10px 32px}.lead{font-size:30px}.why{font-size:17px}
.strip{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin-bottom:14px}
.strip a{display:grid;grid-template-columns:auto 1fr;column-gap:8px;align-items:center;background:var(--slab);border-left:4px solid var(--dim);padding:7px 8px;text-decoration:none}
.strip b{font-size:26px;line-height:1;grid-row:span 2}.strip span{font-weight:600;font-size:14px}.strip small{color:var(--soft);font-size:12.5px}
.strip .d0{border-color:var(--moss)}.strip .d1{border-color:var(--water)}.strip .d2{border-color:var(--lamp);background:#332a1b}
.strip .d3{border-color:var(--red);background:#3f221c}.strip .bad{border-color:var(--red);background:#4a2119}
.fort{scroll-margin-top:8px}.fact p{font-size:18px}.fact small{font-size:15px}summary{font-size:17px;padding:14px 0}}
"""

# renews itself: fetched and swapped in when served, loaded again (the place kept) when it is a file
JS = """
(function(){var WEB=location.protocol.indexOf('http')===0,W=%(written)d,SEEN=WEB?Date.now()/1000:W,EV=%(every)d,PAST=%(past)s;
function age(){var s=Date.now()/1000-SEEN,d=document.getElementById('dead');
if(!PAST&&d&&s>EV*4+20){d.style.display='block';d.textContent='This page is no longer being renewed (last '+Math.max(1,Math.round(s/60))+' min ago). Start brain/watch_page.py again.'}}
var MEM={};try{MEM=JSON.parse(sessionStorage.getItem('open')||'{}')}catch(e){}
function fold(){document.querySelectorAll('details[data-k]').forEach(function(d){var k=d.dataset.k;
d.open=k in MEM?MEM[k]:innerWidth>=900;d.querySelector('summary').addEventListener('click',function(){MEM[k]=!d.open;
try{sessionStorage.setItem('open',JSON.stringify(MEM))}catch(e){}})})}
fold();age();if(PAST)return;setInterval(age,5000);
if(WEB){setInterval(function(){fetch(location.pathname,{cache:'no-store'}).then(function(r){return r.text()}).then(function(t){
var n=new DOMParser().parseFromString(t,'text/html'),m=n.querySelector('main'),w=+n.body.dataset.written;
if(m&&w>W){W=w;SEEN=Date.now()/1000;document.querySelector('main').replaceWith(m);fold();document.title=n.title}}).catch(function(){})},EV*1000)}
else setTimeout(function(){location.reload()},EV*1000);
})();
"""


def render(forts: list[dict], pointer: dict | None, now: float, every: float = 5, past: bool = False,
           note: str = "") -> str:
    clock = datetime.fromtimestamp(now)
    running = sum(1 for f in forts if f["state"] == "running")
    title = (f"Watch {pointer['letter']}" if pointer and pointer["why"] and pointer["score"] >= 8 else "Fort Watch") if pointer else "No fort running"
    banner = f'<p class="past">{E(note)}</p>' if note else ""
    ruled = any(ruler_card.section(f.get("ruler")) for f in forts)
    css = CSS.replace("span 7", "span 8") + ruler_card.CSS if ruled else CSS
    cards = "".join(card(f, now, bool(pointer and pointer["score"] >= 8 and pointer["letter"] == f["letter"]), ruled) for f in forts)
    js = JS % {"written": int(now), "every": max(2, int(every)), "past": "true" if past else "false"}
    return ('<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\';style-src \'unsafe-inline\';script-src \'unsafe-inline\';connect-src \'self\'">'
            f'<title>{E(title)} - Fort Watch</title><style>{css}</style></head><body data-written="{int(now)}"><main>'
            f'<div id="dead" role="alert"></div>{banner}<div class="top">{pointer_html(pointer, forts)}'
            f'<p class="clock"><b>Fort Watch</b>{running} of {len(forts)} running<br>{clock.strftime("%H:%M:%S")}, {clock.day} {clock.strftime("%B")}</p></div>'
            f'{gone_html(forts)}{strip_html(forts)}<div class="forts" style="--n:{max(1, min(6, len(forts)))}">{cards}</div></main><script>{js}</script></body></html>')


# --- the program -----------------------------------------------------------------------------

def letter_of(folder: Path, i: int) -> str:
    m = re.search(r"-([A-Z])$", folder.name)
    return m.group(1) if m else "ABCDEFGHIJKLMNOP"[i] if i < 16 else str(i + 1)


def default_forts(root: Path = ROOT) -> list[Path]:
    """This project's folder and its neighbours: DF-AI, DF-AI-B .. DF-AI-F."""
    base = re.sub(r"-[B-F]$", "", root.name)
    return [root.parent / base] + [root.parent / f"{base}-{x}" for x in "BCDEF"]


class Watch:
    def __init__(self, folders: list[Path]):
        self.readers = [FortReader(letter_of(Path(p), i), Path(p)) for i, p in enumerate(folders)]
        self.pointer = Pointer()
        self.said: set[str] = set()

    def forts(self, now: float) -> list[dict]:
        out = []
        for r in self.readers:
            try:
                f = r.read(now)
                drama(f, now)                    # a part of an odd shape shows here, not in the whole page
                card(f, now, False, True)
                out.append(f)
            except Exception as e:  # noqa: BLE001  (one fort's odd file never blanks the page)
                line = f"{r.letter}: {type(e).__name__}: {e}"
                if line not in self.said:
                    self.said.add(line)
                    traceback.print_exc()
                out.append({**_BLANK, "letter": r.letter, "folder": str(r.folder), "state_why": line[:200]})
        return out

    def page(self, now: float, every: float = 5, past: bool = False, note: str = "") -> str:
        forts = self.forts(now)
        return render(forts, self.pointer.pick(forts, now), now, every, past, note)


_BLANK = {"state": "error", "state_why": "", "folder": "", "fort": None, "word": None, "old": False, "vitals": {}, "danger": {"known": False, "level": 0, "why": []},
          "moods": [], "goals": [], "did": [], "holds": [], "next": [], "season": None, "story": [], "events": [], "deaths": [],
          "died": 0, "heroes": [], "trend": [], "speed": {}, "date": "", "tick": None, "thinking_at": None, "vitals_from": "", "trouble": None, "ruler": None}


def near(address: str) -> bool:
    """An address of this PC or of a home network, written as numbers (a name could be
    pointed here by a web page elsewhere)."""
    try:
        a = ipaddress.ip_address(address)
    except ValueError:
        return False
    return a.is_loopback or any(a in n for n in HOME_NETS if a.version == n.version)


def lan_address() -> str | None:
    """This PC's address in the home network (nothing is sent: a UDP socket only picks its way out)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))
            a = s.getsockname()[0]
    except OSError:
        return None
    return a if near(a) and not a.startswith("127.") else None


def serve(page: dict, port: int, lan: bool = False):
    """The page and nothing else: on 127.0.0.1 only, asked for by that name only; with
    `lan` to the home network's own addresses too."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    class H(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
            known = host in ("127.0.0.1", "localhost") or lan and near(host) and near(self.client_address[0])
            if not known or self.path.split("?")[0] not in ("/", "/index.html"):
                self.send_error(404)
                return
            body = page["html"].encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
        timeout = 20               # a phone gone out of reach in the middle holds no thread for ever
    srv = ThreadingHTTPServer(("0.0.0.0" if lan else "127.0.0.1", port), H)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="One page for the six forts, side by side.")
    ap.add_argument("--forts", nargs="+", type=Path, help="the forts' project folders (default: DF-AI, DF-AI-B .. DF-AI-F)")
    ap.add_argument("--out", type=Path, default=ROOT / "logs" / "fort-watch.html")
    ap.add_argument("--serve", nargs="?", const=PORT, type=int, metavar="PORT", help=f"also on http://127.0.0.1:{PORT}")
    ap.add_argument("--lan", action="store_true", help="with --serve: also for phones and PCs of the home network")
    ap.add_argument("--every", type=float, default=5, help="seconds between two pages")
    ap.add_argument("--once", action="store_true", help="write the page once and end")
    ap.add_argument("--open", action="store_true", help="open the page in the browser")
    ap.add_argument("--as-of", help="show a finished run as at its last moment (2026-12-05T21:07:30)")
    ap.add_argument("--note", default="", help="a line at the top of the page")
    a = ap.parse_args(argv)
    every = max(2.0, a.every)
    past = datetime.fromisoformat(a.as_of).timestamp() if a.as_of else None
    note = a.note or (f"Showing the past: {a.as_of.replace('T', ' ')}" if past else "")
    watch = Watch(a.forts or default_forts())
    if past:
        late = [f["letter"] for f, r in zip(watch.forts(past), watch.readers) if r.later_than(f, past)]
        if late:
            ap.error(f"--as-of {a.as_of}: {', '.join(late)} went on after it; the files hold only the last state")
    a.out.parent.mkdir(parents=True, exist_ok=True)
    page = {"html": watch.page(past or time.time(), every, bool(past), note)}
    write_atomic(a.out, page["html"])
    where = a.out.resolve().as_uri()
    if a.lan and a.serve is None:
        a.serve = PORT
    if a.serve is not None:
        try:
            serve(page, a.serve, a.lan)
            if a.lan:
                at = lan_address()
                print(f"On your phone or another PC at home: http://{at}:{a.serve}/" if at else
                      "This PC's address in the home network could not be found.", flush=True)
            where = f"http://127.0.0.1:{a.serve}/"
        except OSError as e:
            print(f"Can't serve on port {a.serve} ({e}); the file is still written.", flush=True)
    print(f"Fort Watch: {where}  ({len(watch.readers)} forts; Ctrl-C ends it)", flush=True)
    if a.open:
        import webbrowser
        webbrowser.open(where)
    if a.once or (past and a.serve is None):
        return 0
    try:
        while True:
            time.sleep(every)
            page["html"] = watch.page(past or time.time(), every, bool(past), note)
            try:
                write_atomic(a.out, page["html"])
            except OSError:
                pass                       # the browser had it open: the next one goes
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
