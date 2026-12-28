"""(0.104.85) The data behind the fort dashboard (the "Fort Watch" artifact).

    python brain\\dashboard_data.py [fort folder name]

Reads the fort's own logs (logs/forts/<fort>/timeline.csv, seasons.csv,
report.md) and the bridge's last report (dfhack-config/ai-overseer/state.json,
when the game folder is known) and writes logs/dashboard/*.json: days (one row
a game week), seasons, now (one row), stress and notes. Claude reads these
files to refresh the dashboard; nothing is sent anywhere by this script.

The second half is the reading side of the six-fort page (brain/watch_page.py):

    r = FortReader("A", Path("C:/.../DF-AI"))
    r.read(now)        # one fort's facts as a dict, from its logs folder only

It reads logs/ (thinking.json, calm.json, fallen.json, the newest fort's journal,
timeline, perf, saga) and never writes there, nor looks into the game's folder. Each
file is open only while it is read, so the keeper can swap or roll it (on Windows it is
opened so that others may rename or delete it meanwhile).
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOGS = ROOT / "logs"
OUT = LOGS / "dashboard"
DAYS_PER_YEAR = 336
MONTHS = ["Granite", "Slate", "Felsite", "Hematite", "Malachite", "Galena", "Limestone", "Sandstone",
          "Timber", "Moonstone", "Opal", "Obsidian"]
STRESS = ["miserable", "very_unhappy", "unhappy", "fine", "content", "happy", "ecstatic"]


# (r6 c2) kept local: unlike util's helpers (any float()-able, ints as int)
def _num(v):
    try:
        f = float(v)
        return int(f) if f.is_integer() else f
    except (TypeError, ValueError):
        return None


def day_label(day: int) -> str:
    """'12 Malachite y77' from the absolute game day the timeline counts."""
    y, d = divmod(int(day), DAYS_PER_YEAR)
    m, dd = divmod(d, 28)
    return f"{dd + 1} {MONTHS[m % 12]} y{y}"


def days_rows(timeline: Path, step: int = 7) -> list[dict]:
    rows = list(csv.DictReader(timeline.open(encoding="utf-8")))
    keep = [r for i, r in enumerate(rows) if i % step == 0 or i == len(rows) - 1]
    out = []
    for r in keep:
        day = _num(r.get("day"))
        if day is None:
            continue
        out.append({"day": int(day), "date": day_label(day), "year": round(day / DAYS_PER_YEAR, 3),
                    **{k: _num(r.get(k)) for k in ("pop", "drink_pd", "meals_pd", "unhappy_pct", "happy_pct",
                                                    "idle_pct", "needs_care", "wealth", "deaths", "threats",
                                                    "idle_free_pct")}})
    return out


SEASONS = ["spring", "summer", "autumn", "winter"]


def season_rows(timeline: Path) -> list[dict]:
    """Each game season from the daily timeline (the fort's seasons.csv can
    lag behind it): days, deaths, days with threats, average and highest
    population, average drink and meals a dwarf, average and highest
    unhappy share, average idle share, wealth at its end."""
    groups: dict = {}
    for r in csv.DictReader(timeline.open(encoding="utf-8")):
        day = _num(r.get("day"))
        if day is None:
            continue
        y, d = divmod(int(day), DAYS_PER_YEAR)
        groups.setdefault((y, min(3, d // 84)), []).append(r)
    out = []
    for (y, q), rs in sorted(groups.items()):
        def col(k):
            return [v for v in (_num(r.get(k)) for r in rs) if isinstance(v, (int, float))]
        def avg(k):
            v = col(k)
            return round(sum(v) / len(v), 1) if v else None
        out.append({"season": f"{SEASONS[q]} y{y}", "year": y, "q": q, "days": len(rs),
                    "deaths": int(sum(col("deaths"))), "threat_days": sum(1 for v in col("threats") if v > 0),
                    "avg_pop": avg("pop"), "high_pop": max(col("pop") or [0]),
                    "avg_drink_pd": avg("drink_pd"), "avg_meals_pd": avg("meals_pd"),
                    "avg_unhappy_pct": avg("unhappy_pct"), "high_unhappy_pct": max(col("unhappy_pct") or [0]),
                    "avg_idle_pct": avg("idle_pct"), "end_wealth": (col("wealth") or [None])[-1],
                    "avg_idle_free_pct": avg("idle_free_pct")})      # (r5 p2) the truly idle share
    return out


def last_report(report: Path) -> dict:
    """The newest season block of report.md, read into its parts."""
    text = report.read_text(encoding="utf-8")
    blocks = re.split(r"^## ", text, flags=re.M)
    last = blocks[-1] if len(blocks) > 1 else ""
    out = {"heading": last.split("\n", 1)[0].strip(), "fort": "", "phase": "", "siege": "", "works_to": "",
           "lately": [], "refusing": "", "needs_you": []}
    current = None
    for line in last.split("\n")[1:]:
        m = re.match(r"^- \*\*(.+?)\*\*\s*(.*)$", line)
        if m:
            key, rest = m.group(1).rstrip(":"), m.group(2).strip()
            current = None
            if key.startswith("The fort"):
                out["fort"] = rest
            elif key.startswith("Phase"):
                out["phase"] = rest
            elif key.startswith("Ready for a siege"):
                out["siege"] = rest
            elif key.startswith("This season the AI works to"):
                out["works_to"] = rest
            elif key.startswith("Lately"):
                current = "lately"
            elif key.startswith("The game keeps refusing"):
                out["refusing"] = rest
            elif key.startswith("Needs you"):
                current = "needs_you"
            continue
        m2 = re.match(r"^\s+- (.+)$", line)
        if m2 and current:
            out[current].append(m2.group(1).strip())
    return out


def now_row(state: dict | None, rep: dict, days: list[dict]) -> dict:
    last = days[-1] if days else {}
    row = {"report": rep.get("heading", ""), "phase": rep.get("phase", ""), "siege": rep.get("siege", ""),
           "pop": last.get("pop"), "unhappy_pct": last.get("unhappy_pct"), "idle_pct": last.get("idle_pct"),
           "idle_free_pct": last.get("idle_free_pct"),
           "wealth": last.get("wealth"), "drink_pd": last.get("drink_pd"), "meals_pd": last.get("meals_pd")}
    m = re.search(r"(\d+) FPS", rep.get("fort", ""))
    row["fps"] = int(m.group(1)) if m else None
    if state:
        d = state.get("date") or {}
        row["date"] = f"{d.get('day')} {d.get('month')} y{d.get('year')}"
        g = (state.get("military") or {}).get("gear") or {}
        row.update(soldiers=g.get("soldiers"), on_duty=g.get("on_duty"), armed=g.get("armed"),
                   helmed=g.get("helmed"))
        soc = state.get("society") or {}
        an = soc.get("animals") or {}
        row.update(war_dogs_training=an.get("in_training"), war_dogs=an.get("war_trained"),
                   recreation=(soc.get("recreation") or {}).get("members"))
        st, sp = state.get("stocks") or {}, state.get("supplies") or {}
        row.update(cheese=st.get("cheese"), eggs=st.get("eggs"), rough_gems=st.get("rough_gems"),
                   cut_gems=st.get("cut_gems"), nest_boxes=sp.get("nest_boxes"))
        bwf = ((state.get("needs") or {}).get("needs") or {}).get("BeWithFriends") or {}
        row["want_friends"] = bwf.get("badly")
        row["bridge"] = state.get("bridge_version")
    return row


def stress_rows(state: dict | None) -> list[dict]:
    s = ((state or {}).get("dwarves") or {}).get("stress") or {}
    return [{"level": k.replace("_", " "), "order": i, "dwarves": int(s.get(k) or 0)} for i, k in enumerate(STRESS)]


def notes_rows(rep: dict) -> list[dict]:
    out = []
    for i, t in enumerate(rep.get("needs_you") or []):
        out.append({"id": f"you{i}", "kind": "needs you", "text": t})
    for i, t in enumerate(reversed(rep.get("lately") or [])):
        out.append({"id": f"late{i}", "kind": "lately", "text": t})
    for i, t in enumerate(x.strip() for x in (rep.get("works_to") or "").split(";") if x.strip()):
        out.append({"id": f"work{i}", "kind": "works to", "text": t})
    if rep.get("refusing"):
        out.append({"id": "refuse0", "kind": "refusing", "text": rep["refusing"]})
    return out


def fort_folder(name: str | None) -> Path:
    forts = LOGS / "forts"
    if name:
        return forts / name
    # the fort most recently written
    dirs = [p for p in forts.iterdir() if p.is_dir() and (p / "timeline.csv").exists()]
    return max(dirs, key=lambda p: (p / "timeline.csv").stat().st_mtime)


def state_path() -> Path | None:
    """The bridge's last report, in the game folder the keeper last saw
    (logs/last-fort.json, written by the reviver)."""
    try:
        game = json.loads((LOGS / "last-fort.json").read_text(encoding="utf-8")).get("df_path")
        if game:
            p = Path(game) / "dfhack-config" / "ai-overseer" / "state.json"
            return p if p.exists() else None
    except (OSError, ValueError, AttributeError):
        pass
    return None


def build(folder: Path, state: dict | None, out: Path = OUT) -> dict:
    days = days_rows(folder / "timeline.csv")
    seasons = season_rows(folder / "timeline.csv")
    rep = last_report(folder / "report.md") if (folder / "report.md").exists() else {}
    files = {"days": days, "seasons": seasons, "now": [now_row(state, rep, days)],
             "stress": stress_rows(state), "notes": notes_rows(rep)}
    out.mkdir(parents=True, exist_ok=True)
    for k, rows in files.items():
        (out / f"{k}.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    return {k: len(v) for k, v in files.items()}


# --- the six-fort page's reading side -----------------------------------------------------

DAY_TICKS, YEAR_TICKS = 1200, DAYS_PER_YEAR * 1200
STALE_S = 120               # no word this long: "quiet"
STOPPED_S = 600             # and this long: stopped (the keeper's own limit for a stuck overseer)
KEEP_EVENTS = 400
TROUBLE_DAYS = 336
BEAST_DAYS = 14
STORY_KEPT = 60


def open_shared(path: Path):
    """The file for reading; on Windows also open to being renamed or deleted meanwhile,
    so a reader never makes the keeper's own write fail."""
    if os.name == "nt":
        try:
            import ctypes
            import msvcrt
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CreateFileW.restype = ctypes.c_void_p
            k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p,
                                      ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p]
            h = k.CreateFileW(str(path), 0x80000000, 7, None, 3, 0x80, None)      # read; share all; it must exist
            if h not in (None, ctypes.c_void_p(-1).value):
                return os.fdopen(msvcrt.open_osfhandle(h, os.O_RDONLY | getattr(os, "O_BINARY", 0)), "rb")
        except Exception:  # noqa: BLE001  (the plain way then)
            pass
    return open(path, "rb")


def read_bytes(path: Path, start: int = 0) -> bytes:
    with open_shared(path) as f:
        if start:
            f.seek(start)
        return f.read()


def read_json(path: Path):
    """The file's dict, or None (missing, half written, not a dict)."""
    try:
        d = json.loads(read_bytes(path).decode("utf-8-sig"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) else None


def _time(text) -> float | None:
    try:
        return datetime.fromisoformat(str(text)).timestamp()
    except (TypeError, ValueError, OSError):
        return None


def _mtime(path: Path) -> float | None:
    try:
        return path.stat().st_mtime
    except OSError:
        return None


def game_tick(d) -> int | None:
    if isinstance(d, dict) and isinstance(d.get("year"), int) and isinstance(d.get("tick"), int):
        return d["year"] * YEAR_TICKS + d["tick"]
    return None


def tick_label(t: int | None) -> str:
    """'13 Timber 252'"""
    if not isinstance(t, int):
        return ""
    y, r = divmod(t, YEAR_TICKS)
    m, d = divmod(r // DAY_TICKS, 28)
    return f"{d + 1} {MONTHS[m % 12]} {y}"


def short_name(name) -> str:
    """'Doren Adasdastot "Passwords", Glassmaker' -> 'Doren "Passwords", glassmaker'."""
    t = " ".join(str(name or "someone").split())
    who, _, role = t.partition(", ")
    m = re.match(r'^(\S+).*?(\s"[^"]+")', who)
    who = (m.group(1) + m.group(2)) if m else who
    who = who[:1].upper() + who[1:]                       # the game writes "èto" with a small letter
    beast = re.match(r"(?i)(forgotten beast|titan|bronze colossus)", role)
    if beast:
        nick = re.search(r'"([^"]+)"', who)
        return f"the {role.lower()} {nick.group(1) if nick else who}"
    return f"{who}, {role.lower()}" if role else who


def person_key(name) -> str:
    """The same dwarf in an event ('Zefon Konosm "Bridge", Axedwarf') and in a report
    ('Zefon Konosm, Axedwarf'): the first two names, whatever their capitals."""
    return " ".join(str(name or "").split(",")[0].split(' "')[0].split()[:2]).casefold()


CAUSES = {"STRUCK_DOWN": "struck down", "BLEED": "bled to death", "THIRST": "died of thirst", "HUNGER": "starved",
          "DROWN": "drowned", "SUFFOCATE": "suffocated", "OLD_AGE": "died of old age", "BURN": "burned to death",
          "FALL": "fell to their death", "MELT": "melted", "FROZEN": "froze to death", "CAVEIN": "crushed by a cave-in",
          "MAGMA": "burned in magma", "INFECTION": "died of an infection"}
WERE = re.compile(r"\bWere\w+")
TOPICS = {"artifact_made": ("artifact", 20), "mood": ("mood", 12), "stress": ("madness", 18), "insanity": ("madness", 30),
          "ghost": ("ghost", 14), "birth": ("birth", 6), "siege": ("thief", 10), "thief": ("thief", 10),
          "migrants": ("arrivals", 4), "caravan": ("caravan", 3), "meeting": ("visit", 2), "curse": ("curse", 40)}


def story_of(ev: dict) -> dict | None:
    """One journal event as a story line {kind, text, points, who, ...}, or None when it
    is no story (an animal's death, a cave-in's dust). It says only what the event says."""
    kind = ev.get("kind")
    base = {"tick": game_tick(ev), "unit_id": ev.get("unit_id")}
    if kind == "death" and ev.get("cause") == "VANISH":
        return None                                        # (0.118) taken off the map (a scene tidied away): nobody died
    if kind == "death" and not ev.get("again"):
        killer = short_name(ev["killer"]) if ev.get("killer") else None
        by_ours = ev.get("killer_kind") == "citizen" and not ev.get("killer_visitor")
        name = short_name(ev.get("name"))
        if ev.get("animal"):
            return None
        if ev.get("own_civ"):
            how = CAUSES.get(str(ev.get("cause")), "died")
            text = f"{name} was {how}" if how in ("struck down", "crushed by a cave-in") else f"{name} {how}"
            if killer:
                text += f" by {killer}" if how == "struck down" else f", after a fight with {killer}"
            return {**base, "kind": "death", "text": text, "points": 35, "name": name, "how": how,
                    "killer": killer, "slayer": killer if by_ours else None,
                    "slayer_id": ev.get("killer_id") if by_ours else None, "cursed": bool(WERE.search(str(ev.get("name")))),
                    "key": person_key(ev.get("name")), "slayer_key": person_key(ev.get("killer"))}
        if by_ours and (ev.get("hostile") or ev.get("great")):
            return {**base, "kind": "slain", "text": f"{killer} slew {name}", "points": 45 if ev.get("great") else 25,
                    "name": name, "slayer": killer, "slayer_id": ev.get("killer_id"), "slayer_key": person_key(ev.get("killer")),
                    "great": bool(ev.get("great"))}
        if ev.get("great"):
            return {**base, "kind": "beast", "text": f"{name} was killed" + (f" by {killer}" if killer else ""),
                    "points": 25, "name": name}
        return None
    if kind == "arrival" and ev.get("great") and ev.get("hostile"):
        if "Demon" in (ev.get("kinds") or []):             # (0.108.1) born at the bottom of the world, under sealed rock:
            return None                                    # 98 of them "had come" to a fort of 16 dwarves at peace
        return {**base, "kind": "beast", "text": f"{short_name(ev.get('name'))} has come", "points": 40}
    if kind == "report" and ev.get("topic") in TOPICS and ev.get("type") not in (
            "CITIZEN_DEATH", "MERCHANTS_EMBARKED", "MERCHANTS_LEAVING_SOON", "D_NO_MIGRANT_ARRIVAL", "GUEST_ARRIVAL"):
        k, points = TOPICS[ev["topic"]]
        text = re.split(r"(?<=[.!?])\s{1,}", " ".join(str(ev.get("text") or "").split()))[0]
        out = {**base, "kind": k, "text": text, "points": points}
        m = re.match(r"^(.+?), .+? has created (.+?), (.+?)!", text) if k == "artifact" else None
        if m:
            out.update(maker=m.group(1), maker_key=person_key(m.group(1)), work=m.group(2), what=m.group(3))
        # "Kivish Nîlesrigòth, Miner has created": the game's own order of name and trade
        out["text"] = re.sub(r"^([^,!.]+), ([A-Z][a-z]+(?: [A-Z]?[a-z]+)??) (?=(?:has|is|was|withdraws|looks|begins|stops)\b)",
                             lambda x: f"{x.group(1)} the {x.group(2).lower()} ", text).replace("...", "").strip()
        return out if text else None
    return None


def saga_line(row: dict) -> dict | None:
    """A row of saga.jsonl (docs/saga-format.md: what, t, date, score), any field missing."""
    text = next((row[k] for k in ("what", "text", "line") if isinstance(row.get(k), str) and row[k]), None)
    if not text:
        return None
    t = row["t"] if isinstance(row.get("t"), int) else game_tick(row)
    return {"kind": str(row.get("kind") or "story"), "text": text, "tick": t,
            "points": row["score"] if isinstance(row.get("score"), (int, float)) else 20,
            "when": row["date"] if isinstance(row.get("date"), str) else tick_label(t)}


class Tail:
    """The new lines of a file that only grows, and is rolled (name.jsonl -> name.1.jsonl)
    or cut back now and then. The first call gives every line of the rolled ones too."""

    def __init__(self, path: Path, want: tuple[bytes, ...] = ()):
        self.path, self.want, self.pos, self.sig, self.first = path, want, 0, b"", True

    def _rolled(self, n: int) -> Path:
        return self.path.with_name(f"{self.path.stem}.{n}{self.path.suffix}")

    def _lines(self, raw: bytes) -> list[dict]:
        out = []
        for ln in raw.replace(b"\0", b"\n").split(b"\n"):      # (a PC that went down leaves zeros in the middle)
            if self.want and not any(w in ln for w in self.want):
                continue
            try:
                d = json.loads(ln.decode("utf-8"))
            except ValueError:
                continue
            if isinstance(d, dict):
                out.append(d)
        return out

    def new(self) -> tuple[bool, list[dict]]:
        """(everything is read afresh, the new rows)."""
        try:
            size = self.path.stat().st_size
            head = b""
            if size:
                with open_shared(self.path) as f:
                    head = f.read(160)
        except OSError:
            return False, []
        sig = head.split(b"\n")[0]
        rows: list[dict] = []
        fresh, rolled = self.first, False
        if self.first:
            for n in range(12, 0, -1):
                try:
                    rows += self._lines(read_bytes(self._rolled(n)))
                except OSError:
                    pass
            self.first = False
        elif sig != self.sig or size < self.pos:
            try:                                   # rolled: the end of the old one first
                old = read_bytes(self._rolled(1))
                if self.sig and old[:160].split(b"\n")[0] == self.sig:
                    rolled = True
                    rows += self._lines(old[self.pos:])
            except OSError:
                pass
            fresh = not rolled and sig == self.sig      # cut back, not rolled: all of it again
            self.pos = 0
        self.sig = sig
        try:
            raw = read_bytes(self.path, self.pos) if size > self.pos else b""
        except OSError:
            return fresh, rows
        whole = raw.rfind(b"\n") + 1              # a line half written waits for its end
        self.pos += whole
        return fresh, rows + self._lines(raw[:whole])


class FortReader:
    """One fort's folder, read again at each call (only what is new)."""

    def __init__(self, letter: str, folder: Path):
        self.letter, self.folder = letter, Path(folder)
        self.fort: Path | None = None
        self._clear(None)

    def _clear(self, fort: Path | None) -> None:
        self.fort = fort
        self.events: list[dict] = []
        self.dead: list[dict] = []           # (0.118v) the deaths older than the events kept: still counted
        self.did: list[dict] = []
        self.choice: dict | None = None
        self.saga: list[dict] = []
        self.date: dict | None = None
        self.trend: list[dict] = []
        self.trend_at = None
        self.seasonal: dict | None = None
        self.seasonal_at = None
        self.journal = Tail(fort / "journal.jsonl", (b'"kind": "event"', b'"kind": "decision"', b'"kind": "season"')) if fort else None
        self.saga_at = None
        self.cast: list[dict] = []

    # --- where ---

    def logs(self) -> tuple[Path | None, bool]:
        """(the logs folder, whether it is a run set aside): the newest of logs/old-runs
        when the folder has no fort of its own."""
        logs = self.folder / "logs"
        if self._forts(logs):
            return logs, False
        try:
            old = [p for p in (logs / "old-runs").iterdir() if p.is_dir() and self._forts(p)]
        except OSError:
            old = []
        if old and not (logs / "calm.json").exists():
            return max(old, key=lambda p: p.name), True
        return (logs if logs.is_dir() else None), False

    @staticmethod
    def _forts(logs: Path) -> list[Path]:
        try:
            return [p for p in (logs / "forts").iterdir()
                    if p.is_dir() and ((p / "journal.jsonl").exists() or (p / "timeline.csv").exists())]
        except OSError:
            return []

    # --- the parts ---

    def _journal(self) -> None:
        fresh, rows = self.journal.new()
        if fresh:
            self.events, self.dead, self.did, self.choice, self.date = [], [], [], None, None
        # the newest moment known, an event's too: a date well before it is an older save loaded
        last = max([game_tick(self.date) or 0] + [e.get("tick") or 0 for e in self.events])
        for d in rows:
            when = _time(d.get("time"))
            if d.get("kind") in ("decision", "season"):
                t = game_tick(d.get("date"))
                if t is not None:
                    if t < last - 2 * DAY_TICKS:       # an older save was loaded: later things never were
                        self.events = [e for e in self.events if (e.get("tick") or 0) <= t]
                        self.dead = [e for e in self.dead if (e.get("tick") or 0) <= t]
                        self.did = [e for e in self.did if (e.get("tick") or 0) <= t]
                    last, self.date = t, d["date"]
            if d.get("kind") == "event" and isinstance(d.get("event"), dict):
                e = story_of(d["event"])
                if e:
                    last = max(last, e["tick"] or 0)
                if e and not any(x["text"] == e["text"] and x["kind"] == e["kind"]
                                 and (e["kind"] in ("death", "slain") or x["tick"] == e["tick"])
                                 for x in self.events[-60:]):
                    self.events.append({**e, "at": when, "when": tick_label(e["tick"])})
            elif d.get("kind") == "season":
                c = d.get("choice") if isinstance(d.get("choice"), dict) else {}
                self.choice = {"line": c.get("line"), "why": c.get("why")}
            elif d.get("kind") == "decision" and isinstance(d.get("action"), dict):
                self.did.append({"rule": d.get("rule"), "action": d["action"], "why": d.get("reason"), "at": when,
                                 "ok": (d.get("result") or {}).get("ok") if isinstance(d.get("result"), dict) else None,
                                 "error": (d.get("result") or {}).get("error") if isinstance(d.get("result"), dict) else None,
                                 "tick": game_tick(d.get("date"))})
        self.dead += [e for e in self.events[:-KEEP_EVENTS] if e["kind"] == "death"]
        self.events = self.events[-KEEP_EVENTS:]
        self.did = self.did[-80:]

    def _saga(self) -> None:
        """The whole file again when it changed: its writer rewrites it when a consequence comes
        in later or an older save is loaded."""
        p = self.fort / "saga.jsonl"
        try:
            st = p.stat()
            if (st.st_mtime, st.st_size) == self.saga_at:
                return
            raw = read_bytes(p)
        except OSError:
            return
        self.saga_at = (st.st_mtime, st.st_size)
        rows = {}
        for i, ln in enumerate(raw.split(b"\n")):
            try:
                r = json.loads(ln.decode("utf-8"))
            except ValueError:
                continue
            if isinstance(r, dict):
                rows[r.get("id") or i] = r
        known = list(rows.values())
        try:                                         # (0.118) one cursed dwarf's moons were four of the five story lines
            import saga_tales
            whole = [r for r in known if isinstance(r.get("t"), int) and isinstance(r.get("id"), str) and isinstance(r.get("kind"), str)]
            dull = {r["id"] for r in whole} - {r["id"] for r in saga_tales.without_moons(whole)}
            known = [r for r in known if r.get("id") not in dull]
        except Exception:  # noqa: BLE001  (an odd row: the lines as they are)
            pass
        told = sorted((x for x in map(saga_line, known) if x), key=lambda x: x["tick"] or 0)
        self.saga = told[-STORY_KEPT:]
        try:                                         # the saga's own cast, when it has one
            import saga
            import saga_tales
            big = saga_tales.cast_rows(saga.read(self.fort))      # (0.118) as the book judges them: small prey makes no hero
            self.cast = [{"name": ", ".join(x for x in (h.get("call") or h.get("name"), h.get("role")) if x),
                          "deeds": [str(d) for d in h.get("deeds") or []], "fell": "" if h.get("alive", True) else "in the story"}
                         for h in saga.heroes(big, 4)]
        except Exception:  # noqa: BLE001  (none, or an older one: the journal's heroes)
            self.cast = []

    def _timeline(self) -> None:
        p = self.fort / "timeline.csv"
        at = _mtime(p)
        if at is None or at == self.trend_at:
            return
        try:
            rows = list(csv.DictReader(io.StringIO(read_bytes(p).decode("utf-8", "replace").replace("\0", ""))))
        except OSError:
            return
        self.trend_at = at
        self.trend = [{k: _num(r.get(k)) for k in ("day", "pop", "drink_pd", "meals_pd", "unhappy_pct", "happy_pct",
                                                    "threats", "wealth")} for r in rows if _num(r.get("day")) is not None]

    def _season(self) -> None:
        """The last season's whole report, for what the small files lack (soldiers, moods)."""
        try:
            files = list((self.fort / "states").glob("*.json"))
            p = max(files, key=lambda x: x.stat().st_mtime)
            at = p.stat().st_mtime
        except (OSError, ValueError):
            return
        if at != self.seasonal_at:
            self.seasonal, self.seasonal_at = read_json(p), at

    def _speed(self) -> dict:
        p = self.fort / "perf.jsonl"
        try:
            size = p.stat().st_size
            lines = read_bytes(p, max(0, size - 24000)).replace(b"\0", b"\n").split(b"\n")[1 if size > 24000 else 0:]
        except OSError:
            return {}
        rows = []
        for x in lines:                    # a line cut off, or the zeros a PC that went down left: only that line
            try:
                r = json.loads(x)
            except ValueError:
                continue
            if isinstance(r, dict):
                rows.append(r)
        rows = rows[-6:]
        fps = sorted(r["fps"] for r in rows if isinstance(r.get("fps"), (int, float)))
        real = sum(r["wall_s"] for r in rows if isinstance(r.get("wall_s"), (int, float)) and r.get("days"))
        days = sum(r["days"] for r in rows if isinstance(r.get("wall_s"), (int, float)) and r.get("days"))
        return {"fps": fps[len(fps) // 2] if fps else None, "days_min": round(days * 60 / real, 1) if real else None,
                "at": _time(rows[-1].get("time")) if rows else None}

    def _state(self, logs: Path, old: bool, word: float | None, calm: dict, now: float, pop) -> tuple[str, str]:
        """(state, words): running, paused, starting, stale, stopped, fallen, waiting."""
        mark = read_json(logs / "fallen.json")
        if (mark and mark.get("fort")) or (pop == 0 and word):
            return "fallen", str((mark or {}).get("why") or "no citizens left")
        age = None if word is None else now - word
        said = ""
        try:
            text = read_bytes(logs / "unattended-status.txt").decode("utf-8", "replace")
            said = next((ln for ln in reversed(text.splitlines()) if ln.startswith("last:")), "")
            at = _mtime(logs / "unattended-status.txt") or 0
        except OSError:
            at = 0
        if "eeper stopped" in said and (word is None or at >= word - 30):
            return "stopped", "the keeper was stopped"
        if age is not None and age > STOPPED_S and now - at > STOPPED_S:
            return "stopped", "the last run ended" if old else "nothing heard from the AI"
        if self.fort is None or word is None:
            fresh = [t for t in (at, _mtime(logs / "heartbeat"), _mtime(logs / "calm.json")) if t]
            return ("starting", "no fort loaded yet") if fresh and now - max(fresh) < STOPPED_S else ("waiting", "not started yet")
        if calm.get("in_fort") is False or age > STOPPED_S or (
                age > STALE_S and isinstance(calm.get("status_at"), (int, float)) and now - calm["status_at"] <= STALE_S
                and not calm.get("paused") and not calm.get("halted")):
            return "starting", "the game is starting or loading its save"
        if age > STALE_S:
            return "stale", f"no word for {int(age // 60)} minutes"
        if calm.get("halted"):
            return "paused", "the AI is halted in the game"
        if calm.get("paused"):
            return "paused", "the game is paused"
        if calm.get("saving"):
            return "running", "saving"
        return "running", ""

    # --- all of it ---

    def read(self, now: float | None = None) -> dict:
        import thinking as T
        now = time.time() if now is None else now
        out = {"letter": self.letter, "folder": str(self.folder), "state": "missing", "state_why": "no such folder",
               "fort": None, "word": None, "old": False, "vitals": {}, "danger": {"known": False, "level": 0, "why": []},
               "moods": [], "goals": [], "did": [], "holds": [], "next": [], "season": None, "story": [], "events": [],
               "deaths": [], "died": 0, "heroes": [], "trend": [], "speed": {}, "date": "", "tick": None, "thinking_at": None,
               "vitals_from": "", "trouble": None, "ruler": None}
        if not self.folder.is_dir():
            return out
        logs, old = self.logs()
        if logs is None:
            return {**out, "state": "waiting", "state_why": "not started yet"}
        forts = self._forts(logs)
        fort = max(forts, key=lambda p: max(_mtime(p / "journal.jsonl") or 0, _mtime(p / "timeline.csv") or 0)) if forts else None
        if fort != self.fort:
            self._clear(fort)
        calm = read_json(logs / "calm.json") or {}
        th = read_json(logs / T.FILE)
        if th and (th.get("v") != T.SCHEMA or not isinstance(th.get("danger"), dict)
                   or th["danger"].get("level") not in (0, 1, 2, 3)):
            th = None
        speed = {}
        if fort:
            self._journal()
            self._saga()
            self._timeline()
            speed = self._speed()
            if not th or (th.get("vitals") or {}).get("soldiers") is None:
                self._season()
        words = [x for x in (calm.get("cycle_at"), speed.get("at"), (th or {}).get("written")) if isinstance(x, (int, float))]
        word = max(words) if words else None
        if word is None and fort:
            word = _mtime(fort / "timeline.csv")
        # thoughts older than the last word by much are another version's or another run's: not shown
        if th and word is not None and word - (_num(th.get("written")) or 0) > STOPPED_S:
            th = None
        day = self.trend[-1] if self.trend else {}
        ticks = [t for t in (game_tick((th or {}).get("date")), game_tick(self.date)) if t is not None]
        tick = max(ticks) if ticks else day["day"] * DAY_TICKS if isinstance(day.get("day"), int) else None
        alarm = [T.plain(x, 90).replace("threats can reach", "enemies can reach").replace("civilian alarm", "alarm")
                 for x in calm.get("why") or [] if isinstance(x, str)]
        alarm = ["the alarm is up: everyone inside" if x == "the alarm is up" else x for x in alarm]
        if th:
            v, danger, source = th.get("vitals") or {}, th.get("danger") or out["danger"], "now"
            moods, season = th.get("moods") or [], th.get("season")
            if alarm and not danger.get("level"):          # calm.json is written later in the cycle
                danger = {"known": True, "level": 3 if any("can reach" in x for x in alarm) else 2, "why": alarm}
        else:
            s = self.seasonal or {}
            v = T.vitals(s) if s else {}
            moods, season = [], None
            source = tick_label(game_tick(s.get("date"))) if s else ""
            v.update(people=day.get("pop", v.get("people")), drink_each=day.get("drink_pd", v.get("drink_each")),
                     meals_each=day.get("meals_pd", v.get("meals_each")))
            why = alarm
            reach = day.get("threats") or 0
            if reach and not why:
                why = [f"{reach} enem{'y' if reach == 1 else 'ies'} can reach the dwarves"]
            danger = {"known": bool(why) or isinstance(day.get("threats"), (int, float)), "level": 3 if any("can reach" in x for x in why) else 2 if why else 0,
                      "why": why}
            about = None if why else self._beast_about(tick)
            if about:                      # (the day's count holds only what can walk to the dwarves)
                danger.update(level=1, why=[f"{about} is somewhere on the map"])
            if self.choice:
                season = {"goal": "", "why": T.plain(self.choice.get("why"), 170), "line": self.choice.get("line")}
        state, why = self._state(logs, old, word, calm, now, v.get("people"))
        did = [d for d in (th or {}).get("did") or [] if isinstance(d, dict)] or self._did(T)
        deaths = self.dead + [e for e in self.events if e["kind"] == "death"]
        out.update(state=state, state_why=why, old=old, word=word, fort=(th or self.seasonal or {}).get("fort"),
                   vitals=v, vitals_from=source, danger=danger, moods=moods, season=season, did=did[:4],
                   goals=(th or {}).get("goals") or [], holds=(th or {}).get("holds") or [], next=(th or {}).get("next") or [],
                   thinking_at=(th or {}).get("written"), events=self.events, deaths=deaths[::-1], died=len(deaths),
                   heroes=self.cast or self.heroes(), trend=self.trend, speed=speed, date=tick_label(tick), tick=tick)
        out["trouble"] = self._trouble(tick)
        rul = read_json(logs / "ruler.json")           # (0.109) the ruler's card; older than the last word: switched off since
        if rul and word is not None and word - (_num(rul.get("written")) or 0) <= STOPPED_S:
            out["ruler"] = rul
        if isinstance(out["fort"], dict):
            out["fort"] = out["fort"].get("name")
        out["story"] = [x for x in self.saga[::-1] if x["points"] >= 20][:5] or [e for e in self.events[::-1] if e["points"] >= 6][:5]
        return out

    def _beast_about(self, tick: int | None) -> str | None:
        """(0.108.1) A great beast that came in the last days and that nobody is known to have killed."""
        for e in reversed(self.events):
            if e["kind"] == "beast" and e["points"] >= 40 and isinstance(tick, int) and isinstance(e.get("tick"), int) \
                    and 0 <= tick - e["tick"] <= BEAST_DAYS * DAY_TICKS:
                name = e["text"].removesuffix(" has come")
                if not any(x.get("name") == name for x in self.events):
                    return name
        return None

    def _trouble(self, tick: int | None) -> dict | None:
        """(0.108.1) The last bad thing that happened: {text, tick, days (how long ago, or None)}."""
        last = None
        for e in self.events:
            bad = e["kind"] in ("death", "madness", "curse", "thief") or e["kind"] == "beast" and e["points"] >= 40
            if bad and isinstance(e.get("tick"), int) and (last is None or e["tick"] >= last["tick"]):
                last = {"text": e["text"], "tick": e["tick"]}
        for r in self.trend[-TROUBLE_DAYS:]:                  # an enemy at the door that killed nobody
            t = r["day"] * DAY_TICKS if isinstance(r.get("day"), int) else None
            n = r.get("threats")
            if t and isinstance(n, (int, float)) and n > 0 and (last is None or t > last["tick"] + DAY_TICKS):
                last = {"text": f"{int(n)} enem{'y' if n == 1 else 'ies'} could reach the dwarves", "tick": t}
        if last and isinstance(tick, int):
            last["days"] = max(0, (tick - last["tick"]) // DAY_TICKS)
        return last

    def later_than(self, f: dict, at: float) -> bool:
        """Anything written after this moment: the folder can't show how it stood then."""
        logs, _old = self.logs()
        times = [f.get("word"), _mtime(logs / "fallen.json") if logs else None,
                 (f.get("ruler") or {}).get("written")] + [e.get("at") for e in self.events + self.did]
        return any(isinstance(t, (int, float)) and t > at + 1 for t in times)

    def _did(self, T) -> list[dict]:
        """What it just did, from the journal (a keeper that writes no thoughts yet)."""
        out: list[dict] = []
        for d in reversed(self.did):
            if d["rule"] in T.CHORES or d["action"].get("type") in T.CHORES:
                continue
            words = T.do_words(d["action"])
            if any(x["do"] == words for x in out):
                continue
            out.append({"do": words, "why": T.plain(d["why"], 170), "ok": d["ok"], "error": T.plain(d["error"], 110),
                        "tick": d["tick"]})
            if len(out) >= 4:
                break
        return out

    def heroes(self) -> list[dict]:
        """The fort's own who slew an enemy, a cursed dwarf or a great beast, or made an
        artifact: [{name, deeds, fell}], the greatest first."""
        by: dict = {}
        fell = {e["key"]: e["when"] for e in self.events if e["kind"] == "death"}
        for e in self.events:
            if e["kind"] == "slain":
                who, key, deed, points = e["slayer"], e["slayer_key"], f"slew {e['name']}", 6 if e.get("great") else 3
            elif e["kind"] == "death" and e.get("cursed") and e.get("slayer"):
                who, key, deed, points = e["slayer"], e["slayer_key"], f"put down {e['name']}", 2
            elif e.get("maker"):
                who, key, deed, points = e["maker"], e["maker_key"], f"made {e['work']}, {e['what']}", 2
            else:
                continue
            h = by.setdefault(key, {"name": who, "points": 0, "deeds": [], "fell": fell.get(key)})
            if '"' in who and '"' not in h["name"]:
                h["name"] = who
            h["points"] += points
            h["deeds"].insert(0 if points >= 3 else len(h["deeds"]), deed)
        out = sorted(by.values(), key=lambda h: -h["points"])[:4]
        return out


def main(argv: list[str]) -> int:
    folder = fort_folder(argv[1] if len(argv) > 1 else None)
    sp = state_path()
    state = json.loads(sp.read_text(encoding="utf-8")) if sp else None
    counts = build(folder, state)
    print(f"dashboard data for {folder.name}: " + ", ".join(f"{k} {v}" for k, v in counts.items())
          + f" -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
