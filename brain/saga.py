"""The saga: what happened to whom, with cause and consequence, one line an event
in logs/forts/<fort>/saga.jsonl (docs/saga-format.md). No tokens; decoration only:
nothing in the planner reads it.

    note(state, folder, journal)     # once a cycle (brain/features/f_saga.py): the new rows
    rows = read(folder)              # for any reader: the watch page, the camera, the report
    highlights(rows, ...), heroes(rows), known_for(rows, unit), latest(rows), story(rows, ...)

The events come from the fort's own journal, read on from where the last look
stopped (saga-state.json keeps the place), so an existing fort's journals give it
its past, and a cycle that failed loses nothing. The game's report gives the rest
(offices, weddings, legends, places, the translated names of artifacts).

True before all: a row says only what an event said. What isn't known is left out,
never guessed: a curse's rows say who killed whom, not who was bitten. An older
save loaded: every row after its date goes (it has not happened).
"""

from __future__ import annotations

import hashlib
import json
import re
from functools import lru_cache
from pathlib import Path

from util import DAY_TICKS, YEAR_TICKS, date_tick, as_list as _l
from util import as_dict as _d, is_int as _int

FORMAT = 1
MONTHS = ("Granite", "Slate", "Felsite", "Hematite", "Malachite", "Galena", "Limestone", "Sandstone", "Timber",
          "Moonstone", "Opal", "Obsidian")
SEASONS = ("spring", "summer", "autumn", "winter")
SEASON_TICKS = YEAR_TICKS // 4
WHAT_MAX = 140
MOOD_YEARS = 1                    # a strange mood older than this has nothing to do with a madness now
SLACK = 1200                      # a journal line's date may lie this far behind another's
FILE, STATE_FILE, BOOK = "saga.jsonl", "saga-state.json", "saga.md"
GREAT = {"SemiMegabeast", "Megabeast", "Titan", "ForgottenBeast", "Demon", "UniqueDemon", "GreatBeast"}
BEASTS = ("cyclops", "giant", "giantess", "ettin", "minotaur", "titan", "dragon", "hydra", "bronze colossus", "roc",
          "forgotten beast", "demon", "night troll", "bogeyman", "nightmare", "colossus")
MADNESS = {"berserk": "went berserk", "raving": "went raving mad", "melancholy": "sank into melancholy",
           "traumatized": "stopped answering the world", "catatonic": "stopped answering the world"}
CAUSES = {"struck down": "was struck down", "bleed": "bled to death", "thirst": "died of thirst", "hunger": "starved",
          "drown": "drowned", "suffocate": "suffocated", "shot": "was shot", "old age": "died of old age",
          "cave in": "died in a cave-in", "cavein": "died in a cave-in", "fall": "fell to death", "burned": "burned to death",
          "heat": "burned to death", "magma": "died in magma", "cold": "froze to death", "infection": "died of an infection",
          "trap": "died in a trap", "falling object": "was crushed", "murdered": "was murdered"}
OFFICE_SCORE = {"MONARCH": 55, "DUKE": 40, "COUNT": 35, "BARON": 30, "MAYOR": 18, "MILITIA_COMMANDER": 16,
                "CAPTAIN_OF_THE_GUARD": 10, "CHIEF_MEDICAL_DWARF": 10}
LEVEL_WORDS = {"tavern": "in the tavern", "library": "in the library", "temple": "in the temple", "jail": "in the jail",
               "tombs": "among the tombs", "dining": "on the dining level", "workshops": "on the workshop level",
               "bedrooms": "on the bedroom level", "barracks": "on the barracks level", "storage": "on the storage level",
               "farms": "on the farm level", "archery": "at the archery range"}


# --- dates --------------------------------------------------------------------------

def when(t: int) -> dict:
    y, tick = divmod(int(t), YEAR_TICKS)
    day = tick // DAY_TICKS
    return {"t": int(t), "y": y, "tick": tick, "date": f"{day % 28 + 1} {MONTHS[day // 28]} {y}",
            "season": SEASONS[tick // SEASON_TICKS]}


def season_no(t: int) -> int:
    """The seasons counted from year 0: 4 a year."""
    return int(t) // SEASON_TICKS


def season_of(n: int) -> tuple:
    return n // 4, SEASONS[n % 4]


# --- names --------------------------------------------------------------------------

NAME = re.compile(r'^\s*(?P<native>[^",]*?)\s*(?:"(?P<eng>[^"]*)")?\s*(?:,\s*(?P<role>.+?))?\s*$', re.S)


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def key_of(native: str) -> str:
    """One dwarf's name, however the game writes its first letter (Äkil, äkil)."""
    return " ".join(str(native or "").split()).casefold()


def parse(text) -> dict:
    """'Mörul Shagogèrith "Staticlabor", militia commander' -> its parts. A
    creature with no name of its own ("Cave Crocodile") has only a role."""
    text = " ".join(str(text or "").split())
    m = NAME.match(text)
    if not m:
        return {"native": "", "eng": "", "role": text.lower(), "ghost": False}
    native, eng, role = m["native"] or "", m["eng"] or "", (m["role"] or "").strip()
    if not role and not eng:
        native, role = "", native              # "Troll", "Turkey Gobbler (tame)"
    ghost = role.startswith("Ghostly ")
    role = role[8:] if ghost else role
    role = re.sub(r"^Dwarven ", "", role).lower()
    return {"native": " ".join(cap(w) if i == 0 else w for i, w in enumerate(native.split())), "eng": eng,
            "role": role, "ghost": ghost}


def were(role: str) -> str:
    """'weregiraffe wood burner' -> 'weregiraffe', '' for anyone else."""
    w = str(role or "").split(" ")[0]
    return w if w.startswith("were") and len(w) > 5 else ""


def is_beast(role: str) -> bool:
    return bool(were(role)) or any(role == b or role.endswith(" " + b) for b in BEASTS)


def article(noun: str) -> str:
    if noun.split(" ")[-1] in ("mechanisms", "leggings", "trousers", "greaves", "gauntlets"):
        return noun
    return ("an " if noun[:1].lower() in "aeiou" else "a ") + noun


def call_of(native: str, eng: str, role: str, ours: bool) -> str:
    first = native.split(" ")[0] if native else ""
    if not first and not eng:
        return article(role) if role else "someone"
    if ours or not (is_beast(role) or role.startswith("giant ")):
        return f'{first} "{eng}"' if first and eng else first or eng
    if were(role):
        return f'the {were(role)} ' + (f'{first} "{eng}"' if first and eng else first or eng)
    return f"the {role} {'called ' if eng.startswith('The ') else ''}{eng or first}"


def who(p: dict) -> str:
    """'Mörul "Staticlabor" the militia commander', 'the cyclops Carminewandered', 'a troll'."""
    c = p.get("call") or "someone"
    role = p.get("role")
    if not role or c.startswith(("the ", "a ", "an ")) or c == "someone":
        return c
    return f"{c} the {role}"


def first_name(p: dict) -> str:
    c = str(p.get("call") or "someone")
    if c.startswith("the "):
        r = were(p.get("role") or "") or p.get("role")
        return f"the {r}" if r else c
    return c.split(' "')[0]


# --- reading ------------------------------------------------------------------------

def read(folder) -> list[dict]:
    """The saga's rows, sorted by time; [] when there is none. Never raises."""
    try:
        text = (Path(folder) / FILE).read_text(encoding="utf-8", errors="replace")
    except (OSError, ValueError):
        return []
    out = {}
    for line in text.splitlines():
        try:
            r = json.loads(line)
        except ValueError:
            continue
        if isinstance(r, dict) and _int(r.get("t")) and isinstance(r.get("id"), str) and isinstance(r.get("kind"), str):
            out[r["id"]] = r
    return sorted(out.values(), key=lambda r: r["t"])


def person(row: dict, part: str) -> dict:
    for p in _l(row.get("people")):
        if isinstance(p, dict) and p.get("part") == part:
            return p
    return {}


@lru_cache(maxsize=4096)
def _name_key(name: str) -> str:
    return key_of(parse(name + ", x")["native"])


def same(a: dict, b: dict) -> bool:
    """The same creature: by unit id where both have one, else by name."""
    if _int(a.get("unit")) and _int(b.get("unit")):
        return a["unit"] == b["unit"]
    ka = _name_key(str(a.get("name") or ""))              # (0.118) str(None) made two rows without a killer the same creature
    return bool(ka) and ka == _name_key(str(b.get("name") or ""))


def deed(row: dict, p: dict) -> tuple | None:
    """What this row says of one of its people: (score, words), None when nothing to be known for."""
    part, kind = p.get("part"), row.get("kind")
    if part == "killer" and kind == "slaying":
        return row.get("score") or 30, f"killed {person(row, 'dead').get('call') or 'an enemy'}"
    if part == "killer" and kind == "death":
        v = person(row, "dead")
        if were(v.get("role") or ""):
            return 45, f"put down {v.get('call')}, turned {were(v['role'])}"
        if were(p.get("role") or "") or p.get("state"):
            return 20, f"killed {v.get('call')} while {'turned ' + were(p['role']) if were(p.get('role') or '') else p['state']}"
        return 20, f"killed {v.get('call')}"
    if part == "maker" and kind == "artifact":
        return 35, f"made {title(row)}, {article(row.get('item') or 'thing')}"
    if part == "dwarf" and kind == "legend" and row.get("skill"):
        return 12, f"became a legendary {row['skill']}"
    if part == "dwarf" and kind == "notable" and row.get("skill"):
        return 14, f"came here already a legendary {row['skill']}"
    if part == "dwarf" and kind == "office" and row.get("office"):
        return max(10, (row.get("score") or 0) - 5), f"became {row['office']}"
    return None


def title(row: dict) -> str:
    return str(row.get("english") or row.get("title") or "a thing without a name")


def _deeds(rows: list, p: dict, before: int | None = None) -> list[tuple]:
    out = []
    for r in rows:
        if before is not None and r["t"] >= before:
            continue
        for q in _l(r.get("people")):
            if isinstance(q, dict) and same(p, q):
                d = deed(r, q)
                if d:
                    out.append((d[0], r["t"], d[1], r["y"] if _int(r.get("y")) else r["t"] // YEAR_TICKS))
    return out


def known_for(rows: list, unit, before: int | None = None, n: int = 3) -> list[str]:
    p = unit if isinstance(unit, dict) else {"unit": unit}
    best = sorted(_deeds(rows, p, before), key=lambda d: (-d[0], d[1]))[:n]
    return [f"{words} ({y})" for _, t, words, y in sorted(best, key=lambda d: d[1])]


def _in(rows: list, year=None, season=None) -> list:
    return [r for r in rows if (year is None or r.get("y") == year) and (season is None or r.get("season") == season)]


def highlights(rows: list, year=None, season=None, n: int = 5) -> list[dict]:
    """The best moments, best first: a second row of the same story counts less
    each time, so one beast does not fill the list."""
    left = [r for r in _in(rows, year, season) if r.get("kind") not in ("story", "aim") and (r.get("score") or 0) >= 10]
    out, seen = [], {}
    while left and len(out) < n:
        best = max(left, key=lambda r: ((r.get("score") or 0) * 0.55 ** seen.get(r.get("thread") or r["id"], 0), -r["t"]))
        left.remove(best)
        th = best.get("thread") or best["id"]
        seen[th] = seen.get(th, 0) + 1
        out.append(best)
    return out


def latest(rows: list, least: int = 20) -> dict | None:
    for r in reversed(rows):
        if r.get("kind") != "story" and (r.get("score") or 0) >= least:
            return r
    return None


def story(rows: list, year=None, season=None) -> str:
    for r in reversed(rows):
        if r.get("kind") == "story" and (year is None or r.get("y") == year) and (
                r.get("span") == "year" if season is None else r.get("span") == "season" and r.get("season") == season):
            return str(r.get("text") or "")
    return ""


def heroes(rows: list, n: int = 8) -> list[dict]:
    """The cast: ours who did something, by the weight of their deeds; the dead are kept."""
    cast: list[dict] = []
    by: dict = {}                            # (0.112) unit or name -> places in the cast to look at (it was the whole cast a name)
    for r in rows:
        for p in _l(r.get("people")):
            if not isinstance(p, dict) or p.get("side") != "ours":
                continue
            i = next((i for i in sorted(by.get(p.get("unit"), set()) | by.get(_name_key(str(p.get("name"))), set()))
                      if same(cast[i]["p"], p)), None)
            if i is None:
                i = len(cast)
                cast.append({"p": dict(p), "alive": True, "deeds": []})
            c = cast[i]
            for k in ("unit", "call", "name"):
                if p.get(k) and len(str(p[k])) >= len(str(c["p"].get(k) or "")):
                    c["p"][k] = p[k]
            if _int(c["p"].get("unit")):
                by.setdefault(c["p"]["unit"], set()).add(i)
            by.setdefault(_name_key(str(c["p"].get("name"))), set()).add(i)
            if p.get("role") and not were(p["role"]):
                c["p"]["role"] = p["role"]
            if p.get("part") == "dead" and r["kind"] == "death":
                c["alive"] = False
            d = deed(r, p)
            if d:
                c["deeds"].append((d[0], r["t"], f"{d[1]} ({r['t'] // YEAR_TICKS})"))
    out = []
    for c in cast:
        if not c["deeds"]:
            continue
        top = sorted(c["deeds"], reverse=True)
        score = top[0][0] + sum(d[0] for d in top[1:]) // 3
        words = [d[2] for d in sorted(top[:4], key=lambda d: d[1])]
        p = c["p"]
        out.append({"name": p.get("name"), "call": p.get("call"), "role": p.get("role"), "unit": p.get("unit"),
                    "alive": c["alive"], "score": score, "deeds": words,
                    "line": f"{who(p)}{'' if c['alive'] else ' (dead)'}: {'; '.join(words)}"})
    return sorted(out, key=lambda h: -h["score"])[:n]


# --- writing ------------------------------------------------------------------------

class Saga:
    """One fort's saga in hand: rows, and the bookkeeping between looks."""

    def __init__(self, folder=None, rows=None, st=None, tales=False, news=False):
        self.news = news and tales         # (0.112) saga_news_on: vampires sent away, breaches, heirs, peoples met
        self.tales = tales                 # (0.110, 4.5) saga_worth_on: saga_tales.py tells, raids and levels are rows
        self.folder = Path(folder) if folder is not None else None
        self.rows: list[dict] = rows if rows is not None else (read(folder) if folder is not None else [])
        self.ids = {r["id"] for r in self.rows}
        self.st: dict = st if isinstance(st, dict) else {}
        self.fresh: list[dict] = []        # rows added since the last save
        self.changed = False               # an older row changed: the file is written whole
        self.batch: list[tuple] = []       # (id, t) since the last dated line
        self.late: set = set()             # seasons already told that got a row since
        self.live = False                  # the state in hand is of now (places and heads counted)
        self.pop = None
        self.away = None                   # ours out on the map, by the report's own count
        self.layers: list = []
        self.levels: list = []
        for k, v in (("cast", {}), ("moods", {}), ("base", {}), ("out", {})):
            if not isinstance(self.st.get(k), dict):
                self.st[k] = v
        if not self.st["cast"]:
            for r in self.rows:
                for p in _l(r.get("people")):
                    if isinstance(p, dict):
                        self._learn(parse(f"{p.get('name')}, {p.get('role') or ''}"), p.get("unit"), p.get("sex"))

    # the people known by name: {key: {n(ative), e(nglish), r(ole), u(nit), s(ex)}}
    def _learn(self, n: dict, unit=None, sex=None) -> dict:
        cast, k = self.st["cast"], key_of(n["native"])
        if not k:
            return {}
        c = cast.get(k)
        if c and _int(unit) and _int(c.get("u")) and c["u"] != unit:
            cast[k] = dict(c, many=True)                  # two of one name: a name alone tells no one apart
            k = f"{k}#{unit}"
            c = cast.get(k)
        if c is None:
            c = cast[k] = {"n": n["native"]}
            if len(cast) > 600:
                del cast[next(iter(cast))]
        if n["eng"] and c.get("e") != n["eng"]:
            c["e"] = n["eng"]
            if not c.get("many"):
                self._rename(k, c, unit)
        if n["role"] and not were(n["role"]) and n["role"] != "x":
            c["r"] = n["role"]
        if _int(unit):
            c["u"] = unit
        if sex:
            c["s"] = sex
        return c

    def _rename(self, k: str, c: dict, unit) -> None:
        """A name in translation learned after the first rows: written into them too."""
        for r in self.rows:
            for p in _l(r.get("people")):
                if isinstance(p, dict) and p.get("side") == "ours" and '"' not in str(p.get("name")) \
                        and key_of(p.get("name")) == k and p.get("unit") in (None, unit):
                    old, p["name"] = p.get("call"), f'{c["n"]} "{c["e"]}"'
                    p["call"] = call_of(c["n"], c["e"], "", True)
                    if _int(unit):
                        p["unit"] = unit
                    if old and old != p["call"]:
                        r["what"] = r["what"].replace(old + " ", p["call"] + " ", 1)[:WHAT_MAX]
                    self.changed = self.changed or not any(x is r for x in self.fresh)

    def person(self, text, part: str, side: str, unit=None, sex=None, t=None, state=None, known=True) -> dict:
        n = parse(text)
        c = self._learn(n, unit, sex) if side == "ours" or n["eng"] else {}
        if c.get("many") and not _int(unit):
            c = {"n": n["native"]}
        eng = n["eng"] or c.get("e") or ""
        base = n["role"] or c.get("r") or ""
        ours = side == "ours"
        native = n["native"]
        p = {"part": part, "name": (native + (f' "{eng}"' if eng else "")) or cap(base), "call": call_of(native, eng, base, ours),
             "role": base, "side": side}
        w = were(base)
        if ours and w:                          # 'weregiraffe wood burner': the dwarf's own work, and what he is now
            p["was"] = base[len(w) + 1:] or c.get("r") or ""
        u = unit if _int(unit) else c.get("u")
        if _int(u):
            p["unit"] = u
        if sex or c.get("s"):
            p["sex"] = sex or c["s"]
        if state:
            p["state"] = state
        if known:                              # (0.112) else know() when he is told of: the whole saga is read for it
            p["known"] = known_for(self.rows, p, t) if ours else []
        return p

    def know(self, p: dict, t: int) -> dict:
        p["known"] = known_for(self.rows, p, t)
        return p

    def add(self, rid: str, kind: str, t: int, people: list, what: str, score: int, thread: str = "", x=None, **extra):
        if rid in self.ids:
            return None
        from thinking import several
        row = {"v": FORMAT, "id": rid, **when(t), "kind": kind, "score": max(0, min(100, int(score))),
               "thread": thread or rid, "people": people, "what": cap(" ".join(several(what).split()))}
        if len(row["what"]) > WHAT_MAX:
            row["what"] = row["what"][:WHAT_MAX - 3].rsplit(" ", 1)[0] + "..."
        ev = x or {}
        if _int(ev.get("x")) and _int(ev.get("y")) and _int(ev.get("z")) and ev["x"] >= 0:
            row["place"] = {"x": ev["x"], "y": ev["y"], "z": ev["z"]}
            words = self.place_words(ev, t)
            if words:
                row["place"]["in"] = words
        row.update({k: v for k, v in extra.items() if v not in (None, "", [])})
        row["came"] = _l(extra.get("came"))
        self.rows.append(row)
        self.ids.add(rid)
        self.fresh.append(row)
        self.batch.append((rid, row["t"]))
        told = self.st.get("told")
        if kind != "story" and _int(told) and season_no(t) < told:
            self.late.add(season_no(t))
        return row

    def drop(self, rid: str) -> None:
        self.rows[:] = [r for r in self.rows if r["id"] != rid]
        self.fresh = [r for r in self.fresh if r["id"] != rid]
        self.batch = [b for b in self.batch if b[0] != rid]
        self.ids.discard(rid)
        self.changed = True

    def retell(self) -> None:
        """A season's last event can come after its story was told: told again with it."""
        told, late, self.late = self.st.get("told"), self.late, set()
        for n in sorted(late):
            if not _int(told) or n >= told:
                continue
            y, season = season_of(n)
            for m, rid in ((n, f"story:{y}:{season}"), (y * 4 + 3, f"story:{y}")):
                old = next((r for r in self.rows if r["id"] == rid), None)
                if m >= told:
                    continue
                self.drop(rid)
                pop, away = (old or {}).get("pop"), (old or {}).get("away")
                if old and self.tales and not old.get("whole") and self.on_the_road((m + 1) * SEASON_TICKS - 1):
                    away = -1                    # told while the old tales were on: only those at home were counted
                elif not self.tales and _int(pop) and _int(away) and away > 0:
                    pop -= away
                self.tell(m, pop=pop, away=away, again=True)

    def came(self, row: dict, t: int, text: str, rid: str | None = None) -> None:
        """What came of an earlier event."""
        if any(c.get("text") == text for c in row["came"]):
            return
        row["came"].append({"t": t, "text": text, **({"id": rid} if rid else {})})
        if not any(r is row for r in self.fresh):
            self.changed = True

    def place_words(self, ev: dict, t: int) -> str:
        z = ev["z"]
        for lv in self.levels:
            b = _d(lv.get("bounds"))
            if b.get("z") == z and all(_int(b.get(k)) for k in ("x1", "x2", "y1", "y2")) and lv.get("phase") == "done" \
                    and b["x1"] <= ev["x"] <= b["x2"] and b["y1"] <= ev["y"] <= b["y2"] \
                    and 0 < date_tick(lv.get("started")) < t and lv.get("kind") in LEVEL_WORDS:
                return LEVEL_WORDS[lv["kind"]]
        if any(_int(a.get("z_top")) and _int(a.get("z_bottom")) and a["z_bottom"] <= z <= a["z_top"]
               and str(a.get("name")).startswith("Cavern") for a in self.layers):
            return "down at the caverns' depth"
        return ""

    # --- time ---
    def clock(self, t: int, slack: int = 0) -> None:
        """The date now. Gone back: what comes after it has not happened."""
        now = self.st.get("now")
        if _int(now) and t < now - slack:
            keep = {i for i, bt in self.batch if bt <= t + SLACK}
            gone = [r for r in self.rows if r["t"] > t and r["id"] not in keep]
            if gone:
                self.rows[:] = [r for r in self.rows if r["t"] <= t or r["id"] in keep]
                self.fresh = [r for r in self.fresh if r["id"] not in {g["id"] for g in gone}]
                self.ids = {r["id"] for r in self.rows}
                self.changed = True
            for r in self.rows:
                late = [c for c in r["came"] if c.get("t", 0) > t and c.get("id") not in keep]
                if late:
                    r["came"] = [c for c in r["came"] if c not in late]
                    self.changed = True
            self.st["moods"] = {k: m for k, m in self.st["moods"].items() if m.get("t", 0) <= t}
            self.st["out"] = {k: m for k, m in self.st["out"].items() if m.get("t", 0) <= t}
            self.st["base"] = {}                          # offices, couples and legends: looked at afresh, nothing told
            self.st["told"] = season_no(t)
        elif _int(now) and t <= now:
            self.batch = []
            return
        self.batch = []
        self.st["now"] = t
        told = self.st.get("told")
        if not _int(told):
            first = min([r["t"] for r in self.rows] or [t])
            told = self.st["told"] = season_no(first)
        for n in range(max(told, season_no(t) - 200), season_no(t)):
            self.tell(n)
        self.st["told"] = season_no(t)

    def on_the_road(self, end: int) -> bool:
        """A squad was out when this moment came, by the journal's own lines."""
        return any(isinstance(m, dict) and 0 <= end - m.get("t", end + 1) < YEAR_TICKS for m in self.st["out"].values())

    def tell(self, n: int, pop: int | None = None, away: int | None = None, again: bool = False) -> None:
        import saga_words
        if self.tales:
            self.tell_well(n, pop, away, again)
            return
        y, season = season_of(n)
        end = (n + 1) * SEASON_TICKS - 1
        pop = pop if pop is not None or n + 1 < self.st.get("told", 0) else self.pop if self.live else None
        text = saga_words.season_story(self.rows, y, season, fort=self.st.get("seed") or "", pop=pop)
        if text:
            top = highlights(self.rows, y, season)
            self.add(f"story:{y}:{season}", "story", end, [], f"the story of the {season} of {y}", 0, span="season",
                     text=text, top=[r["id"] for r in top], pop=pop)
        if season == "winter":
            text = saga_words.year_story(self.rows, y, fort=self.st.get("seed") or "", pop=pop)
            if text:
                self.add(f"story:{y}", "story", end, [], f"the story of the year {y}", 0, span="year", text=text,
                         top=[r["id"] for r in highlights(self.rows, y, n=10)], pop=pop)

    def tell_well(self, n: int, pop, away, again: bool) -> None:
        """(0.110, 4.5) The season's tale and, in winter, the year's chapter
        (saga_tales.py). `pop` counts those on the road; `away` says how many
        (-1: a squad was out and nobody had counted it)."""
        import saga_tales
        y, season = season_of(n)
        end = (n + 1) * SEASON_TICKS - 1
        if not again and pop is None and self.live and n == season_no(self.st["now"]) - 1:      # (0.118) today's count is no count of seasons before
            pop, away = self.pop, self.away
            if isinstance(pop, int) and away is None and self.on_the_road(end):
                away = -1
        big = saga_tales.without_moons(self.rows)
        seed = self.st.get("seed") or ""
        text = saga_tales.season_tale(self.rows, y, season, fort=seed, pop=pop, away=away, news=self.news)
        if text:
            self.add(f"story:{y}:{season}", "story", end, [], f"the story of the {season} of {y}", 0, span="season",
                     text=text, top=[r["id"] for r in highlights(big, y, season)], pop=pop, away=away,
                     whole=isinstance(pop, int) or None)              # (counted with those on the road)
        if season == "winter":
            name = saga_tales.year_name(self.rows, y)
            text = saga_tales.year_tale(self.rows, y, fort=seed, pop=pop, away=away)
            if text:
                self.add(f"story:{y}", "story", end, [], f"the story of the year {y}", 0, span="year", text=text, chapter=name,
                         top=[r["id"] for r in highlights(big, y, n=10)], pop=pop, away=away,
                         whole=isinstance(pop, int) or None)

    # --- the journal ---
    def march(self, e: dict, t: int) -> None:
        """(0.110, 4.5) A mission's line: who set out, and what came home."""
        site = " ".join(str(e.get("site") or "").replace('"', "").split())
        if not site or e.get("messenger") or e.get("goal") == "make_contact":
            return
        out = self.st["out"]
        if e.get("event") == "out":
            out[site] = {"t": t, "squads": len(_l(e.get("squads"))) or None}
        elif e.get("event") == "back":
            gone = out.pop(site, None) or {}
            days = e.get("days") if isinstance(e.get("days"), (int, float)) else None
            n = _d(e.get("spoils")).get("items")
            goal = str(e.get("goal") or "")
            what = f"the squads came home from {site}" + (f" with {n} things" if _int(n) and n > 0 else "")
            self.add(f"raid:{t // DAY_TICKS}:{key_of(site)}", "raid", t, [], what, 14, f"site:{key_of(site)}", site=site, goal=goal,
                     items=n if _int(n) else None, days=days, squads=gone.get("squads"))

    def take(self, e: dict) -> None:
        """One journal line."""
        kind = e.get("kind")
        if kind == "event":
            ev = _d(e.get("event"))
            if not (_int(ev.get("year")) and _int(ev.get("tick")) and ev["year"] > 0):
                return
            t = ev["year"] * YEAR_TICKS + ev["tick"]
            k = ev.get("kind")
            if k == "death" and not ev.get("again"):
                self.death(ev, t)
            elif k == "laid_to_rest" and ev.get("own_civ") and not ev.get("animal"):
                self.rest(self.person(ev.get("name"), "dead", "ours", ev.get("unit_id"), t=t), t, ev)
            elif k == "arrival" and ev.get("great") and '"' in str(ev.get("name")):
                b = self.person(ev["name"], "beast", "enemy", ev.get("unit_id"), t=t)
                self.add(f"beast:{b.get('unit')}", "beast", t, [b], f"{who(b)} was seen for the first time", 24,
                         f"beast:{b.get('unit')}", ev, tags=["great"])
            elif k == "report":
                self.report(ev, t)
                if self.news:
                    import saga_news
                    saga_news.report(self, ev, t)
            return
        date = e.get("date")
        if not isinstance(date, dict) or date_tick(date) < YEAR_TICKS:
            t = self.st.get("now")
            if kind == "culture" and _int(t):
                self.culture(e, t)
            return
        t = date_tick(date)
        self.clock(t, SLACK)
        if self.news:
            import saga_news
            saga_news.line(self, e, t)
        if kind == "mood" and isinstance(e.get("name"), str):
            c = self._learn(parse(e["name"]), e.get("unit_id"))
            if c:
                self.st["moods"].setdefault(key_of(parse(e["name"])["native"]), {"t": t})
        elif kind == "season":
            ch = _d(e.get("choice"))
            if ch.get("choice"):
                y, season = season_of(season_no(t))
                line = str(ch.get("line") or "").split(": ", 1)[-1].rstrip(".") or f"the season's push: {ch['choice']}"
                self.add(f"aim:{y}:{season}", "aim", t, [], line, 2, choice=ch["choice"], why=ch.get("why"))
        elif kind == "siege" and e.get("what") == "siege_summary" and _int(e.get("invaders")) and e["invaders"] >= 4:
            n, days = e["invaders"], e.get("days")
            s = e.get("since")
            what = f"a siege of {n} was {'outlasted' if e.get('survived') else 'suffered'}"
            self.add(f"siege:{s if _int(s) else t}", "siege", t, [], what, 55 if n >= 15 else 45, n=n,
                     days=days if isinstance(days, (int, float)) else None)
        elif kind == "mission":
            if self.tales and e.get("event") in ("out", "back"):
                self.march(e, t)
        elif kind == "ruler" and e.get("what") in ("opened", "closed") and _int(e.get("id")):
            # (0.109) what the ruler set out to do and what came of it; only what its own steps did is a "work"
            name = " ".join(str(e.get("name") or e.get("row") or "").split())
            done = e["what"] == "closed" and e.get("result") == "met" and _int(e.get("did")) and e["did"] > 0
            what = f"the ruler's undertaking {name} was done" if done else str(e.get("text") or "")
            if what:
                self.add(f"ruler:{e['id']}:{e['what']}:{t // DAY_TICKS}", "work" if done else "ruler", t, [], what,
                         22 if done else 5, f"ruler:{e['id']}", result=e.get("result"))
        elif kind == "thirst_death" and e.get("reason") == "stranded":
            for r in reversed(self.rows):
                if r["kind"] == "death" and _int(e.get("id")) and person(r, "dead").get("unit") == e["id"]:
                    self.came(r, r["t"], "cut off from any drink")
                    break

    def culture(self, e: dict, t: int) -> None:
        for k, score in (("quirk", 12), ("era", 16)):
            text = str(e.get(k) or "")
            if text:
                h = hashlib.sha256(text.encode()).hexdigest()[:8]
                what = text if k == "quirk" else f"an age began: {text}" if e.get("event") else f"a new style of building began: {text}"
                self.add(f"{k}:{t // YEAR_TICKS}:{h}", k, t, [], what, score)

    # --- deaths ---
    def death(self, ev: dict, t: int) -> None:
        if self.tales and str(ev.get("cause") or "").upper() == "VANISH":
            return                                        # (0.118) taken off the map (a scene tidied away): nobody died
        great = bool(ev.get("great")) or bool(GREAT & set(map(str, _l(ev.get("kinds")))))
        if ev.get("animal") and not great and not any(        # an animal is a story only if it had killed one of ours
                r["kind"] == "death" and _int(ev.get("unit_id")) and person(r, "killer").get("unit") == ev["unit_id"]
                for r in self.rows):
            return
        ours = ev.get("own_civ") is True
        ours = ours and not ev.get("animal")
        enemy = bool(ev.get("animal")) or great or ev.get("hostile") is True or "NightCreature" in _l(ev.get("kinds"))
        n = parse(ev.get("name"))
        kk = str(ev.get("killer_kind") or "")
        by_ours = kk == "citizen" and bool(ev.get("killer"))      # one of ours, but no name given: nobody is named
        if not ours and not by_ours and not great and not n["native"]:
            return                                        # a bobcat woman killed by a stranger: no one's story
        dead = self.person(ev.get("name"), "dead", "ours" if ours else "enemy" if enemy else "stranger", ev.get("unit_id"), t=t)
        uid = dead.get("unit") if _int(dead.get("unit")) else f"{key_of(n['native']) or n['role']}:{t}"
        for k in ("death", "slaying", "killing", "other_death"):
            if f"{k}:{uid}" in self.ids:
                old = next((r for r in self.rows if r["id"] == f"{k}:{uid}"), None)
                if old is None or old["t"] <= t + SLACK:
                    return
                self.drop(old["id"])       # dead later than now: that was the line of a save since loaded back
        cause = str(ev.get("cause") or "").replace("_", " ").strip().lower()
        verb = CAUSES.get(cause) or ("died" if cause in ("", "none", "unknown") else f"died ({cause})")
        killer = None
        if ev.get("killer"):
            kr = parse(ev["killer"])["role"]
            side = ("ours" if by_ours else "beast" if kk == "animal" else "enemy" if is_beast(kr) or kk == "great beast"
                    else "stranger")
            mood = str(ev.get("killer_mood") or "").lower()
            killer = self.person(ev["killer"], "killer", side, ev.get("killer_id"), t=t,
                                 state=mood if mood in ("enraged", "berserk", "raving") else None)
        tags = (["great"] if great else []) + (["own_hand"] if by_ours and ours else [])
        kw, dw = were((killer or {}).get("role") or ""), were(dead["role"])
        if self.tales and enemy and not dw:
            import saga_known                             # (0.118) a were-creature killed in its other shape was "the human child"
            dw = saga_known.as_beast(self.rows, dead, t)
        creature = dw or kw
        if creature:
            tags.append("curse")
            thread = f"curse:{creature}"
        elif killer and killer["side"] in ("enemy", "beast") and _int(killer.get("unit")):
            thread = f"beast:{killer['unit']}"
        elif not ours and _int(dead.get("unit")):
            thread = f"beast:{dead['unit']}" if enemy else f"strangers:{season_no(t)}"
        else:
            thread = f"life:{key_of(n['native'])}"
        mad = str(ev.get("mood") or "").lower()
        if mad in ("berserk", "raving", "melancholy", "traumatized", "catatonic"):
            tags.append("mad")
        people = [dead] + ([killer] if killer else [])
        old = " of an old wound" if ev.get("killer_dead") and killer else ""
        if ours:
            kind, score = "death", 30
            score += 12 if killer and killer["side"] == "enemy" else 8 if killer and by_ours else 0
            score += min(20, 8 * len(dead["known"])) + (8 if self.office(dead) else 0)
            if dw:
                score += 5
            what = self.killed(who(killer), who(dead), ev) if killer and not old else (
                f"{who(dead)} {verb}" + (f", from wounds {who(killer)} had dealt" if old else ""))
        elif by_ours:
            kind = "slaying" if enemy else "killing"
            score = 78 if great else 52 if dw else 32 if n["native"] and enemy else 26 if n["native"] else 14
            people.reverse()
            what = f"{who(dead)} {verb}, from wounds {who(killer)} had dealt" if old else self.killed(who(killer), who(dead), ev)
        else:
            kind, score = "other_death", 45 if great else 12
            what = f"{who(dead)} {verb}" + (f", from wounds {who(killer)} had dealt" if old else "") \
                if old or not killer else self.killed(who(killer), who(dead), ev)     # (0.119) an ettin was "killed" by a man dead for five days
        row = self.add(f"{kind}:{uid}", kind, t, people, what, score, thread, ev, cause=cause or None, tags=tags)
        if row is None:
            return
        self.settle(row, dead, killer, t)
        k = key_of(n["native"])
        if ours and k in self.st["moods"]:
            how = MADNESS.get(mad)
            self.failed_mood(dead, k, t - 1, ev, how or "died before the work was done", how)

    @staticmethod
    def killed(a: str, b: str, ev: dict) -> str:
        return f"{a} {'shot' if ev.get('cause') == 'SHOT' else 'killed'} {b}"

    @staticmethod
    def office(p: dict) -> bool:
        r = p.get("was") or p.get("role") or ""
        return any(w in r for w in ("king", "queen", "baron", "count", "duke", "mayor", "commander", "captain", "manager",
                                    "bookkeeper", "broker", "leader", "chief medical"))

    def settle(self, row: dict, dead: dict, killer: dict | None, t: int) -> None:
        """What this death settles: the dead's own victims, and who had the killer's life before."""
        victims = [r for r in self.rows if r is not row and r["kind"] in ("death", "other_death")
                   and same(person(r, "killer"), dead)]
        ours = [r for r in victims if r["kind"] == "death"]
        if ours:
            short = [first_name(person(r, "dead")) for r in ours]
            names = listed([person(r, "dead")["call"] if short.count(n) > 1 else n for r, n in zip(ours, short)])
            self.came(row, t, f"it had killed {names}" if dead["side"] != "ours" else f"had killed {names}")
            if row["kind"] == "slaying":
                row["score"] = min(100, row["score"] + 5 * min(4, len(ours)))
            if killer:
                for r in ours:
                    self.came(r, t, f"{killer['call']} killed the killer on {when(t)['date']}", row["id"])
        turned = [r for r in self.rows if r["kind"] == "turned" and same(person(r, "dwarf"), dead)]
        if turned and killer:
            self.came(turned[-1], t, f"{killer['call']} put an end to it on {when(t)['date']}", row["id"])

    def rest(self, dead: dict, t: int, ev: dict) -> None:
        for r in reversed(self.rows):
            if r["kind"] == "death" and same(person(r, "dead"), dead):
                k = r["id"].split(":", 1)[1]
                row = self.add(f"rest:{k}", "rest", t, [dead], f"{who(dead)} was laid to rest", 8,
                               f"life:{key_of(parse(dead['name'] + ', x')['native'])}", ev)
                if row:
                    self.came(r, t, f"laid to rest on {row['date']}", row["id"])
                return

    def failed_mood(self, p: dict, k: str, t: int, ev: dict, words: str, how: str | None = None) -> bool:
        m = self.st["moods"].pop(k, None)
        if not m or not 0 <= t - m.get("t", t) <= MOOD_YEARS * YEAR_TICKS:
            return False
        q = dict(p, part="dwarf")
        return self.add(f"mood_failed:{k}:{m['t']}", "mood_failed", t, [q],
                        f"{who(q)}'s strange mood came to nothing: the dwarf {words}", 42, f"life:{k}", ev,
                        began=when(m["t"])["date"], how=how, tags=["mad"] if how else []) is not None

    # --- the game's announcements ---
    def report(self, ev: dict, t: int) -> None:
        text, typ = " ".join(str(ev.get("text") or "").split()), str(ev.get("type") or "")
        topic = ev.get("topic")
        rules = ((MADE, self._made), (MOOD, self._mood), (MAD, self._mad), (BORN, self._born), (TURNED, self._turned))
        for rx, fn in rules:
            m = rx.match(text)
            if m and (fn != self._mad or typ in ("CITIZEN_LOST_TO_STRESS", "BERSERK_CITIZEN") or topic in ("stress", "insanity")):
                fn(m, ev, t)
                return
        if typ == "WEREBEAST_ARRIVAL":
            m = re.match(r"^The (Were\S+)\s*(.*?) has come!", text)
            if m:
                kind = m[1].lower()
                name, job = self._were_name(m[2])
                b = self.person(f"{name}, {kind}{' ' + job if job else ''}", "beast", "enemy", t=t)
                self.add(f"curse:{key_of(name) or kind}:{t // DAY_TICKS}", "curse", t, [b], f"{who(b)} came to the fort", 22,
                         f"curse:{kind}", ev, tags=["curse"])
        elif topic == "ghost":
            m = re.match(r"^(.+?), Ghostly (.+?) (has risen|can be heard|inflicts|causes|haunts|toppled)", text) \
                or re.match(r"^.* toppled by (.+?), Ghostly (.+?)\.", text)
            if m:
                p = self.person(f"{m[1]}, {m[2]}", "dead", "ours", t=t)
                k, n = key_of(m[1]), season_no(t)
                row = self.add(f"ghost:{k}:{n}", "ghost", t, [p], f"the ghost of {who(p)} walked the fort", 24, f"life:{k}", ev)
                for r in reversed(self.rows):
                    if row and r["kind"] == "death" and same(person(r, "dead"), p):
                        self.came(r, t, f"seen as a ghost on {row['date']}", row["id"])
                        break
        elif typ == "CITIZEN_DEATH" and ev.get("rest"):
            m = re.match(r"^(.+?), (?:Ghostly )?(.+?) has been put to rest", text)
            if m:
                self.rest(self.person(f"{m[1]}, {m[2]}", "dead", "ours", t=t), t, ev)
        elif topic == "migrants" and "NO_MIGRANT" not in typ and re.match(r"^(Some migrants have|A migrant has) arrived", text):
            one = text.startswith("A migrant")
            self.add(f"migrants:{t // DAY_TICKS}", "migrants", t, [], "a migrant came" if one else "migrants came", 6, x=ev)
        elif typ == "CARAVAN_ARRIVAL":
            m = re.match(r"^An? (?:(\w+) )?caravan from (.+?) has arrived", text)
            if m:
                folk = {"elven": "an elven", "human": "a human", "goblin": "a goblin"}.get(m[1] or "", "a dwarven" if not m[1] else f"a {m[1]}")
                self.add(f"caravan:{t // DAY_TICKS}:{key_of(m[2])}", "caravan", t, [], f"{folk} caravan came from {m[2]}", 4)
        elif typ in ("AMBUSH_HERO", "AMBUSH_THIEF") or topic == "thief":
            m = re.match(r"^(?:The |An? )?(.+?) (?:was|has been) spotted sneaking around", text)
            if m:
                self.add(f"thief:{t // DAY_TICKS}:{key_of(m[1])}", "thief", t, [], f"{m[1]} was caught sneaking about", 13, x=ev)
        elif topic == "siege" and re.search(r"vile force of darkness|laying siege|siege", text, re.I) and "MISCHIEVOUS" not in typ:
            self.add(f"siege:seen:{t // (7 * DAY_TICKS)}", "siege", t, [], "a siege came to the gates", 40, x=ev)

    @staticmethod
    def _were_name(rest: str) -> tuple:
        """'Axeman Pena Tolspibsa' -> ('Pena Tolspibsa', 'axeman'): the job stands before the name."""
        import saga_known
        w = saga_known.without_rank(rest).split()
        jobs = []
        while len(w) > 2 and re.search(r"(man|dwarf|ler|or|er|child|baby)$", w[0], re.I):
            jobs.append(w.pop(0).lower())
        return " ".join(w), " ".join(jobs)

    def _made(self, m, ev, t):
        sex = {"She": "she", "He": "he"}.get(m["pron"] or "")
        p = self.person(m["who"], "maker", "ours", sex=sex, t=t)
        k = key_of(parse(m["who"])["native"])
        self.st["moods"].pop(k, None)
        g = re.match(r"^(?:offers it to (?P<to>.+)|claims it as (?P<as>.+))$", re.sub(r"[.!]\s*$", "", m["rest"] or ""))
        given = (f"offered to {g['to']}" if g["to"] else f"kept as {g['as']}") if g else None
        item = m["item"].strip()
        self.add(f"artifact:{k}:{t // DAY_TICKS}", "artifact", t, [p], f"{who(p)} made {cap(m['title'])}, {article(item)}",
                 36 + min(9, 3 * len(p["known"])) + (4 if self.office(p) else 0), f"artifact:{k}:{t}", ev,
                 item=item, title=cap(m["title"]), given=given)

    def _mood(self, m, ev, t):
        self.person(m["who"], "dwarf", "ours", t=t)
        self.st["moods"][key_of(parse(m["who"])["native"])] = {"t": t}

    def _mad(self, m, ev, t):
        p = self.person(m["who"], "dwarf", "ours", t=t)
        k = key_of(parse(m["who"])["native"])
        words = m["how"]
        how = ("went berserk" if "berserk" in words else "went raving mad" if "raving" in words
               else "sank into melancholy" if "melancholy" in words else "stopped answering the world" if "respond" in words
               else "lost their mind")
        for r in reversed(self.rows):                      # told dead already, mad: the news came late
            if r["kind"] == "death" and same(person(r, "dead"), p) and t - r["t"] < 28 * DAY_TICKS:
                return
        if self.failed_mood(p, k, t, ev, how, how):
            return
        self.add(f"madness:{k}:{t // DAY_TICKS}", "madness", t, [p], f"{who(p)} {how}", 26, f"life:{k}", ev, how=how, tags=["mad"])

    def _born(self, m, ev, t):
        p = self.person(m["who"], "mother", "ours", sex="she", t=t)
        c = m["child"]
        n = {"a boy": "boy", "a girl": "girl"}.get(c, c)
        self.add(f"birth:{key_of(parse(m['who'])['native'])}:{t // DAY_TICKS}", "birth", t, [p], f"{who(p)} bore {c}", 13, "", ev,
                 child=n)

    def _turned(self, m, ev, t):
        p = self.person(m["who"], "dwarf", "ours", t=t)
        k, into = key_of(parse(m["who"])["native"]), m["into"].lower()
        row = self.add(f"turned:{k}:{t // DAY_TICKS}", "turned", t, [p], f"{who(p)} turned into {article(into)}", 40,
                       f"curse:{into}", ev, into=into, tags=["curse"])
        if row:
            for r in reversed(self.rows):
                v = person(r, "dead")
                if r is not row and v and were(v.get("role") or "") == into and same(person(r, "killer"), p):
                    days = (t - r["t"]) // DAY_TICKS
                    self.came(row, t, f"had killed {v['call']}, {into}, {days} days before", r["id"])
                    self.came(r, t, f"{p['call']} turned {into} {days} days later", row["id"])
                    break

    # --- the game's report ---
    def look_places(self, state: dict) -> None:
        """The levels, layers and heads, before the events are placed."""
        self.layers = [a for a in _l(_d(state.get("map")).get("layers")) if isinstance(a, dict) and a.get("discovered")]
        self.levels = [a for a in _l(state.get("registry")) if isinstance(a, dict)]
        from fort_people import fort_people
        n = fort_people(state)
        self.pop = n if _int(n) else None
        self.away = None
        if self.tales and self.pop is not None:           # (0.110, 4.5) the report counts who is on the map: the squads out are ours too
            a = _d(_d(state.get("missions")).get("fort")).get("away")
            if _int(a):
                self.away = max(0, a)
                self.pop += self.away

    def look(self, state: dict) -> None:
        """What only the report tells. The first look, and the first after an
        older save, only learns how things stand: nothing is told of it."""
        t = date_tick(state.get("date"))
        bad = _d(state.get("_errors"))

        def sec(name, typ=dict):
            v = state.get(name)
            return v if name not in bad and isinstance(v, typ) and not (typ is dict and "error" in v) else None
        base = self.st["base"]
        f = sec("fort") or {}
        if f.get("name"):
            self.st["fort"] = str(f["name"])[:60]
            # six forts of one name do not talk alike; kept, or the wordings would lose their turn
            self.st.setdefault("seed", f"{f['name']}|{f.get('fort_run') or ''}"[:120])
        nob = sec("nobles", list)
        if nob is not None:
            now = {}
            for n in nob:
                if isinstance(n, dict) and _int(n.get("unit_id")) and n.get("position") in OFFICE_SCORE:
                    now[n["position"]] = n["unit_id"]
                    p = self.person(n.get("name"), "dwarf", "ours", n["unit_id"], t=t, known=False)
                    was = _d(base.get("nobles"))
                    if "nobles" in base and was.get(n["position"]) != n["unit_id"]:
                        office = parse(n.get("name"))["role"] or n["position"].lower().replace("_", " ")
                        self.add(f"office:{n['position']}:{n['unit_id']}:{t // YEAR_TICKS}", "office", t, [self.know(p, t)],
                                 f"{p['call']} became {office}", OFFICE_SCORE[n["position"]], office=office)
            base["nobles"] = dict(_d(base.get("nobles")), **now)
        lm = _d(sec("landmarks")).get("list")
        if isinstance(lm, list):
            done = [str(a.get("name")) for a in lm if isinstance(a, dict) and a.get("stage") == "done" and a.get("name")]
            for name in done:
                if "works" in base and name not in base["works"]:
                    self.add(f"work:{key_of(name)}", "work", t, [], f"{name} was finished", 22)
            base["works"] = done
        reg = sec("registry", list) if self.tales else None
        if reg is not None:                               # (0.110, 4.5) a level cut and furnished
            done = [a for a in reg if isinstance(a, dict) and a.get("phase") == "done" and _int(a.get("id")) and a.get("kind") != "well"]
            for a in done:
                if "levels" in base and a["id"] not in base["levels"]:
                    k = str(a.get("kind") or "new").replace("_", " ")
                    self.add(f"level:{a['id']}", "level", t, [], f"the {k} level was finished", 9, level=k)
            base["levels"] = sorted(set(_l(base.get("levels"))) | {a["id"] for a in done})[-400:]
        self.people(_d(sec("saga_people")), base, t)

    def names(self, state: dict) -> None:
        """An artifact's name in translation: one new one on the list, one of ours still without."""
        if "artifacts" in _d(state.get("_errors")):
            return
        base, t = self.st["base"], date_tick(state.get("date"))
        arts = _d(state.get("artifacts")).get("artifacts")
        if isinstance(arts, list):
            mine = {a["id"]: str(a.get("name") or "") for a in arts if isinstance(a, dict) and a.get("mine") and _int(a.get("id"))}
            if "arts" in base:
                new = [i for i in mine if i not in base["arts"]]
                open_ = [r for r in self.rows if r["kind"] == "artifact" and not r.get("english") and r["t"] > base.get("arts_t", t)]
                if len(new) == 1 and len(open_) == 1 and mine[new[0]] and mine[new[0]] != open_[0].get("title"):
                    r = open_[0]
                    r["english"] = mine[new[0]]
                    r["what"] = cap(f"{who(person(r, 'maker'))} made {title(r)}, {article(r['item'])}")[:WHAT_MAX]
                    self.changed = self.changed or not any(x is r for x in self.fresh)
                if new:
                    base["arts_t"] = t
            else:
                base["arts_t"] = t
            base["arts"] = sorted(set(_l(base.get("arts"))) | set(mine))[-300:]

    def people(self, s: dict, base: dict, t: int) -> None:
        """The bridge's saga_people (lua/ai-feat-saga.lua): couples and legends."""
        ids = s.get("ids")
        if not isinstance(ids, list) or not ids or s.get("ok") is not True:
            return
        first, had = "ids" not in base, set(_l(base.get("ids")))
        pairs = [c for c in _l(s.get("couples")) if isinstance(c, dict) and _int(c.get("a")) and _int(c.get("b"))]
        old = set(_l(base.get("couples")))
        for c in pairs:
            k = f"{min(c['a'], c['b'])}-{max(c['a'], c['b'])}"
            a, b = (self.person(c.get(n), "dwarf", "ours", c[u], t=t, known=False) for n, u in (("a_name", "a"), ("b_name", "b")))
            if not first and k not in old and c["a"] in had and c["b"] in had:     # both lived here before: no couple that came
                self.add(f"wedding:{k}", "wedding", t, [self.know(a, t), self.know(b, t)], f"{who(a)} and {who(b)} were married", 16)
            old.add(k)
        legends = set(_l(base.get("legends")))
        cut, base["cut"] = bool(s.get("left_out")) or bool(base.get("cut")), bool(s.get("left_out"))   # a list cut short: who is new isn't known
        for q in _l(s.get("legends")):
            if not isinstance(q, dict) or not _int(q.get("id")) or not q.get("skill"):
                continue
            p = self.person(q.get("name"), "dwarf", "ours", q["id"], t=t, known=False)
            if not first and not cut and q["id"] not in legends:
                skill = str(q["skill"]).lower()
                if q["id"] in had:
                    self.add(f"legend:{q['id']}", "legend", t, [self.know(p, t)], f"{who(p)} became a legendary {skill}",
                             18 if q.get("craft") else 11, skill=skill)
                else:
                    self.add(f"notable:{q['id']}", "notable", t, [self.know(p, t)], f"{who(p)} came to the fort, a legendary {skill}", 18,
                             skill=skill)
            legends.add(q["id"])
        # (0.118) all who were ever seen: soldiers home from a raid came as strangers ("came to the fort, a legendary ...")
        base["ids"], base["couples"], base["legends"] = sorted(had | {i for i in ids if _int(i)})[-1000:], sorted(old), sorted(legends)

    # --- files ---
    def save(self) -> None:
        if self.folder is None:
            return
        from dfhack import write_atomic
        self.folder.mkdir(parents=True, exist_ok=True)
        if self.changed or self.fresh:          # whole or not at all: a line half appended would spoil the next one too
            self.rows.sort(key=lambda r: r["t"])
            write_atomic(self.folder / FILE, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in self.rows))
        if self.changed or any(r["kind"] == "story" for r in self.fresh):
            import saga_tales
            import saga_words
            write_atomic(self.folder / BOOK, (saga_tales if self.tales else saga_words).book(self.rows, self.st.get("fort") or "the fort"))
        write_atomic(self.folder / STATE_FILE, json.dumps(self.st, ensure_ascii=False))
        self.fresh, self.changed = [], False


MADE = re.compile(r"^(?P<who>.+?, .+?) has created (?P<title>.+?), an? (?P<item>.+?)!\s*(?:(?P<pron>He|She|It|They) (?P<rest>.+))?$")
MOOD = re.compile(r"^(?P<who>.+?, .+?) (?:is taken by a fey mood|withdraws from society|has been possessed|is possessed"
                  r"|looses a roaring laughter, fell and terrible|begins to stalk and brood)")
MAD = re.compile(r"^(?P<who>.+?, .+?) (?P<how>has gone (?:stark )?(?:raving mad|berserk)|is stricken by melancholy"
                 r"|has stopped responding to the world)")
BORN = re.compile(r"^(?P<who>.+?, .+?) has given birth to (?P<child>a boy|a girl|twins|triplets)")
TURNED = re.compile(r"^(?P<who>.+?, .+?) has transformed into an? (?P<into>were\S+?)!")


def listed(names: list) -> str:
    names = [n for n in names if n]
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1] if names else ""


# --- the journal's place --------------------------------------------------------------

def _mark(path: Path) -> str:
    """Which journal file this is, wherever the rotation has moved it: its first line."""
    try:
        with path.open("rb") as f:
            line = f.readline()                           # (0.118) whole: lines go to 12,000 letters, and a file begun by one of over 4,000 was never read
        return hashlib.sha256(line).hexdigest()[:16] if line.endswith(b"\n") else ""
    except OSError:
        return ""


def _files(journal: Path) -> list[Path]:
    """Oldest first: journal.3.jsonl ... journal.1.jsonl, journal.jsonl."""
    old = []
    for p in journal.parent.glob(f"{journal.stem}.*{journal.suffix}"):
        n = p.name[len(journal.stem) + 1:-len(journal.suffix)]
        if n.isdigit():
            old.append((int(n), p))
    return [p for _, p in sorted(old, reverse=True)] + ([journal] if journal.exists() else [])


WANTED = ('"kind": "event"', '"kind": "mood"', '"kind": "season"', '"kind": "siege"', '"kind": "culture"', '"kind": "thirst_death"',
          '"kind": "ruler"', '"kind": "mission"', '"kind": "heir"', '"kind": "weres"')
LINE_KINDS = {"event", "mood", "season", "siege", "culture", "thirst_death", "ruler", "mission", "heir", "weres"}


def new_lines(journal: Path, st: dict):
    """The journal's lines since the last look; the place is moved on in `st`."""
    files = _files(journal)
    marks = [_mark(p) for p in files]
    at = marks.index(st["file"]) if st.get("file") and st.get("file") in marks else None
    for i, p in enumerate(files):
        if not marks[i] or (at is not None and i < at):
            continue
        off = st.get("off") if at == i and _int(st.get("off")) else 0
        try:
            with p.open("rb") as f:
                size = f.seek(0, 2)
                f.seek(off if 0 <= off <= size else 0)
                data = f.read()
                start = off if 0 <= off <= size else 0
        except OSError:
            return
        end = data.rfind(b"\n") + 1                       # a line half written waits for the next look
        st["file"], st["off"] = marks[i], start + end
        n = 0
        for line in data[:end].replace(b"\0", b"\n").decode("utf-8", errors="replace").splitlines():
            if any(w in line for w in WANTED):
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if isinstance(e, dict) and e.get("kind") in LINE_KINDS:
                    yield e
            elif '"date": {' in line and '"kind": "decision"' in line:
                n += 1
                if n % 20 == 1:                           # a decision's date, now and then: a save loaded back shows
                    try:
                        e = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(e, dict) and isinstance(e.get("date"), dict):
                        yield {"kind": "date", "date": e["date"]}


def note(state: dict, folder, journal, key: str | None = None, tales: bool = False, news: bool = False) -> list[dict]:
    """One look: the journal's new lines, then the report. Returns the new rows."""
    folder, journal = Path(folder), Path(journal)
    from util import load_json
    now = date_tick(state.get("date"))
    if now < YEAR_TICKS:
        return []                                         # a failed date is no date
    try:                                                  # (0.118) a book that is there and can't be read now is not an empty one
        with (folder / FILE).open("rb"):
            pass
    except FileNotFoundError:
        pass
    except OSError:
        return []                                         # nothing written, the journal's place kept: read at the next look
    s = Saga(folder, st=load_json(folder / STATE_FILE, {}), tales=tales, news=news)
    first = not _int(s.st.get("now"))
    s.look_places(state)
    back = not first and now < s.st["now"]
    if back:
        s.clock(now)                                      # a save loaded back: the dropped line goes before the new one is read
    for e in new_lines(journal, s.st):
        if key is not None and e.get("fort") not in (None, key):
            continue
        ev = _d(e.get("event"))
        if ev and _int(ev.get("year")) and _int(ev.get("tick")) and ev["year"] * YEAR_TICKS + ev["tick"] > now + (0 if back else SLACK):
            continue                                      # of a line dropped since: it has not happened
        on = _d(e.get("date"))
        if e.get("kind") == "ruler" and _int(on.get("year")) and _int(on.get("tick")) and date_tick(on) > now:
            continue                                      # (the ruler's lines carry the date of their own report)
        try:
            s.take(e)
        except Exception as x:  # noqa: BLE001  (one strange line never stops the ones after it)
            s.st["bad"] = [int(_l(s.st.get("bad"))[0]) + 1 if _l(s.st.get("bad")) else 1, f"{type(x).__name__}: {x}"[:120]]
    s.live = not first
    s.names(state)
    s.clock(now)
    s.live = True
    s.look(state)
    s.names(state)                                        # (again: a save loaded back forgot the list)
    s.retell()
    new = list(s.fresh)
    s.save()
    return [] if first else new
