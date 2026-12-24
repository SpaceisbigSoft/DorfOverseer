"""The AI ruler's prompts put to outside models, and their answers judged: no game, no call made here.

    python tools/ruler_play.py make --reports <folder with */states/*.json> --out <folder> [--n 40] [--pack 8] [--models codex,agy]
    python tools/ruler_play.py score --answers <folder> --key <key.json> [--out <folder>]

make   runs the real cycle (ruler_loop, mode live) on saved reports with the call itself caught, so a
       prompt is what the live call would send: front, an empty line, message. Real: the report, its menu,
       state, decrees, how long each need has stood. INVENTED: the charter (one of ruler_charter.EXAMPLES
       for each fort), the ledger (0-3 past undertakings, booked through ruler_lease itself and fitted to
       the report's numbers), a planted lease, the sister forts of a founding. The kinds of case:
         plain    n councils without a lease: the choice
         stall    12 with a lease long under way that never moved: it should be closed
         healthy  4 with a lease well on its way: it should be left alone
         founding 6 (one a fort, its first report)
       cases/<id>/prompt.md is one case. packs/<id>/prompt.md holds --pack cases at once (cheaper, but the
       model sees several forts together: not the live call to the letter). Run one of the two. The key
       (kinds, sources, what check_council needs) goes beside the folder, to <out>-key.json, never in it.
score  <answers>/<model>/.../<id>/<any text file but prompt.md> (or .../<id>.md): every answer through
       check_council / check_founding; table.md, scores.json, and judge/ with the choices under letters, for
       a blind judge (judge-key.json, beside the folder, says who wrote which).
"""

from __future__ import annotations

import argparse
import copy
import json
import os
import random
import re
import sys
import tempfile
from collections import defaultdict
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]

DAY = 1200
STALLS, HEALTHY, FOUNDINGS = 12, 4, 6
CHARS = 3.5                     # characters a token, as ruler_turn.estimate reckons
WELL = ("suits", "bolts", "stores", "bedrooms")     # their number moves bit by bit; a hall's only at the end
NAMES = {"temple": "the Quiet Altar", "jail": "Three Locks", "archery": "the Long Lane", "library": "Shelves of Slate",
         "tavern": "the Copper Mug", "dining": "the Wide Table", "craft": "Steady Hands", "bedrooms": "A Door Each",
         "bolts": "Full Quivers", "stores": "Clean Bandages", "suits": "Iron for Twenty"}
WHYS = {"temple": "Too many pray in the corridors.", "jail": "The law needs a door that locks.",
        "archery": "The crossbows have nowhere to train.", "library": "What we learn should be kept.",
        "tavern": "They work well and laugh too little.", "dining": "Half of them eat standing.",
        "craft": "A trade the fort still lacks.", "bedrooms": "Nobody should sleep on stone.",
        "bolts": "An empty quiver guards nothing.", "stores": "The next wounded will need it.",
        "suits": "The next siege will not wait for armour."}


def tokens(text) -> int:
    return round(len(text) / CHARS)


# --- the live call, caught ------------------------------------------------------------------------------

class Stage:
    """One report through the ruler's own cycle, up to the point where the call would start."""

    def __init__(self):
        import planner
        import ruler_ask
        import ruler_loop
        import ruler_turn
        self.loop, self.turn, self.cfg = ruler_loop, ruler_turn, planner.PLANNER_CONFIG
        self.cfg.update(ruler_mode="live", ruler_on=True)
        ruler_loop.CALLS = True
        self.sisters, self.call, self.args = {}, None, None
        ruler_ask.refresh = lambda cfg, charter, tell, live=True: tell(True, dict(self.sisters))
        ruler_ask.start = self._start
        for name in ("council_message", "founding_message"):
            setattr(ruler_turn, name, self._watch(getattr(ruler_turn, name)))

    def _watch(self, real):
        def fn(*args):
            self.args = copy.deepcopy(args)
            return real(*args)
        return fn

    def _start(self, kind, front, message, model, estimate, cfg):
        from types import SimpleNamespace
        self.call = {"kind": kind, "front": front, "message": message, "estimate": estimate, "model": model}
        return SimpleNamespace(id="play", result=None, stop=lambda: None)

    def run(self, path, book=None, needs=None, sisters=None) -> dict:
        """{"call": what would be sent or None, "args": what it was made of, "s", "memory", "now", "waiting"}"""
        import planner
        import ruler_gate as gate
        import tokens as purse_tokens
        from digest import normalize
        from ruler_levers import fort_of, own_culture
        L = self.loop
        self.call, self.args, self.sisters = None, None, sisters or {}
        purse_tokens.FORT_LABEL = fort_of(path)
        with gate._clock():
            random.seed(0)
            s, m = normalize(json.loads(Path(path).read_text(encoding="utf-8"))), gate._memory(own_culture(path))
            now = L._tick(s)
            if book is not None:
                m.ext["ruler"] = book
            L.reset()
            L.LIVE.update(run=L.run_of(s, m), needs=dict(needs or {}))
            planner.note_cycle(s, m)
        return {"call": self.call, "args": self.args, "s": s, "memory": m, "now": now, "waiting": L.LIVE["waiting"],
                "needs": dict(L.LIVE["needs"])}


def charter_of(fort: str) -> dict:
    import ruler_charter
    names = list(ruler_charter.EXAMPLES)
    m = re.search(r"-([A-Z])$", fort)
    return copy.deepcopy(ruler_charter.EXAMPLES[names[(ord(m.group(1)) - 65 if m else 0) % len(names)]])


def survey(stage, files) -> list[dict]:
    """Every report the live ruler would hold a council on with a real choice, in order of time."""
    import ruler_arms
    from ruler_levers import fort_of
    order = {"spring": 0, "summer": 1, "autumn": 2, "winter": 3}

    def when(p):
        year, _, season = Path(p).stem.partition("-")
        return str(Path(p).parent), int(year) if year.isdigit() else 0, order.get(season, 9)
    out, needs, first = [], {}, {}
    for path in sorted(files, key=when):
        home = str(Path(path).parent)
        fort = fort_of(path)
        got = stage.run(path, {"charter": charter_of(fort), "turns": {"founding": 0}}, needs.get(home))
        if got["now"] is None:
            continue
        needs[home] = got["needs"]
        first.setdefault(home, got["now"])
        if got["call"] is None or got["call"]["kind"] != "council":
            continue
        _charter, book, _slice, menu, _decrees, cfg = got["args"]
        able = ruler_arms.feasible(book, menu, got["now"], cfg)
        if len(able) >= 2:
            out.append({"path": path, "fort": fort, "now": got["now"], "founded": first[home], "needs": got["needs"],
                        "menu": menu, "s": got["s"], "memory": got["memory"]})
    return out


# --- the invented past ----------------------------------------------------------------------------------

def _begin(book, row, start, target, opened, cfg):
    import ruler_lease
    row = dict(row, now_value=start, target=target, blockers=[])
    x = ruler_lease.open_lease(book, row, {"name": NAMES[row["kind"]], "why": WHYS[row["kind"]],
                                           "params": {k: v[0] for k, v in row.get("params", {}).items() if v}}, opened, "live", cfg)
    return x


def past(rng, r, until, cfg) -> dict:
    """A book with 0-3 closed undertakings before `until`, true to what the report shows today."""
    import ruler_catalog as cat
    import ruler_lease
    book = ruler_lease.book({"ruler": {"charter": charter_of(r["fort"]), "turns": {"founding": r["founded"]}}})
    standing = []                                   # halls that stand: one of them may have been the ruler's
    for kind in ("temple", "jail", "archery", "library", "tavern"):
        title, measure, days, cost, _params, stops = cat.TABLE[kind]
        have, step = cat.value(r["s"], measure, r["memory"]), 2 if kind == "jail" else 1
        if have and have >= step:
            standing.append(({"id": f"hall:{kind}", "kind": kind, "title": title, "measure": measure, "deadline_days": days,
                              "stop_if": cat.STOPS + stops, "levers": ["place:ruler"], "repeat": True},
                             have - step, have, "met", cost[3]))
    failed = [(x, x["now_value"], x["target"], rng.choice(("missed", "missed", "danger")), x["deadline_days"])
              for x in r["menu"] if x["kind"] not in ("craft", "suits", "stores")]
    rng.shuffle(standing)
    rng.shuffle(failed)
    rows, kinds, end = [], set(), until - rng.randint(5, 50) * DAY
    for _ in range(rng.choice((0, 1, 2, 2, 3))):
        pool = standing if standing and (rng.random() < 0.6 or not failed) else failed
        if not pool:
            break
        row, start, target, result, days = pool.pop()
        opened = end - int(days * rng.uniform(0.8, 1.2) if result == "met" else days) * DAY
        if row["kind"] in kinds or opened < r["founded"] + 30 * DAY:
            continue
        kinds.add(row["kind"])
        rows.append((row, start, target, result, opened, end))
        end = opened - rng.randint(5, 40) * DAY
    for row, start, target, result, opened, closed in reversed(rows):
        x = _begin(book, row, start, target, opened, cfg)
        x["did"], x["last"] = rng.randint(1, 4), target if result == "met" else start
        why = {"met": "target held", "missed": "deadline", "danger": "suspended too long"}[result]
        ruler_lease.close(book, x["id"], result, why, closed, cfg)
    return book


def stall(rng, r, row, cfg):
    """A lease of this row that has moved nothing in three quarters of its time, longer than such work takes
    as a rule, and with weeks still to run: closing it frees the ruler's place, waiting only costs."""
    now, days = r["now"], row["deadline_days"]
    age = int(days * rng.uniform(0.74, 0.8))
    if now - age * DAY < r["founded"] + 30 * DAY or age < max(101, row["cost"]["days"]):
        return None
    book = past(rng, r, now - age * DAY, cfg)
    book["locked"].pop(row["id"], None)
    x = _begin(book, row, row["now_value"], row["target"], now - age * DAY, cfg)
    x.update(did=rng.randint(1, 5), checks=[row["now_value"], row["now_value"], row["now_value"]])
    return book, x["id"]


def healthy(rng, r, row, cfg):
    """More than half the way in less than half the time."""
    v, kind, now = row["now_value"], row["kind"], r["now"]
    start, target = {"suits": (v - 14, v + 6), "bolts": (max(0, v - 160), 250), "stores": (v + 3, 0),
                     "bedrooms": (v * 3 + 4, 0)}[kind]
    age = int(row["deadline_days"] * rng.uniform(0.3, 0.42))
    if start < 0 or abs(v - start) < abs(target - start) * 0.55 or now - age * DAY < r["founded"] + 30 * DAY:
        return None
    if kind == "stores" and v + 3 > 6:                  # (six stores are counted)
        return None
    book = past(rng, r, now - age * DAY, cfg)
    book["locked"].pop(row["id"], None)
    x = _begin(book, row, start, target, now - age * DAY, cfg)
    way = [start + round((v - start) * min(1, d / age) * 0.9) for d in (10, 30, 100)]
    x.update(did=rng.randint(4, 12), last=v, checks=[w if age > d else None for w, d in zip(way, (10, 30, 100))])
    return book, x["id"]


# --- make -----------------------------------------------------------------------------------------------

def council_case(stage, r, book, kind, lease_id=None) -> dict | None:
    import ruler_arms
    # the last council a season ago: the spotlight fort's turn has come again
    book["turns"]["council"] = max(r["founded"], r["now"] - 84 * DAY)
    book["_tick"] = r["now"] - DAY                      # yesterday's cycle: the ruler was not away
    got = stage.run(r["path"], book, r["needs"])
    if got["call"] is None or got["call"]["kind"] != "council":
        return None
    _charter, book, _slice, menu, decrees, cfg = got["args"]
    open_ids = [x["id"] for x in book["leases"]]
    if open_ids != ([lease_id] if lease_id else []):
        return None                                     # the cycle itself ended it (deadline, target, a stop)
    able = [x["id"] for x in ruler_arms.feasible(book, menu, r["now"], cfg)]
    shown = [x["id"] for x in menu if f'"id":"{x["id"]}"' in got["call"]["message"].split("\nMENU\n")[-1]]
    pick = ruler_arms.scripted(book, menu, decrees, r["now"], cfg, r["needs"])
    return {"type": kind, "path": str(r["path"]), "fort": r["fort"], **got["call"], "menu": menu, "decrees": decrees,
            "book": json.loads(json.dumps(book)), "now": r["now"], "lease": lease_id, "able": able, "shown": shown,
            "cut": got["call"]["message"].endswith(stage.turn._CUT), "scripted": pick,
            "cfg": {k: v for k, v in cfg.items() if k.startswith("ruler_") and type(v) in (int, float, str, bool)}}


def founding_cases(stage, files, count) -> list[dict]:
    from ruler_levers import fort_of
    first = {}
    for p in sorted(files, key=lambda p: (str(Path(p).parent), Path(p).stem.split("-")[0],
                                          ["spring", "summer", "autumn", "winter"].index(Path(p).stem.split("-")[1])
                                          if "-" in Path(p).stem and Path(p).stem.split("-")[1] in
                                          ("spring", "summer", "autumn", "winter") else 9)):
        first.setdefault(str(Path(p).parent), p)
    out, sisters = [], {}
    for path in list(first.values())[:count]:
        got = stage.run(path, None, None, dict(sisters))
        if got["call"] and got["call"]["kind"] == "founding":
            facts, seeds, lines = got["args"]
            out.append({"type": "founding", "path": str(path), "fort": fort_of(path), **got["call"], "facts": facts,
                        "sisters": copy.deepcopy(sisters), "now": got["now"]})
        sisters[fort_of(path)] = charter_of(fort_of(path))
    return out


def cases(reports, n, seed=109, stalls=STALLS, well=HEALTHY, foundings=FOUNDINGS) -> list[dict]:
    files = [str(p) for p in Path(reports).rglob("states/*.json")]
    stage, rng = Stage(), random.Random(seed)
    pool = survey(stage, files)
    by_fort = defaultdict(list)
    for r in pool:
        by_fort[r["fort"]].append(r)
    for rows in by_fort.values():
        rng.shuffle(rows)
    turns = [rows[i] for i in range(max(map(len, by_fort.values()), default=0)) for rows in by_fort.values() if i < len(rows)]
    out, used, per = [], set(), defaultdict(int)

    def plant(want, make, kind, kinds):
        """`want` cases, the kinds by turns, each on a report not used yet (else on a used one)."""
        for again in (False, True):
            while sum(c["type"] == kind for c in out) < want:
                for r, row in sorted(((r, x) for r in turns for x in r["menu"] if x["kind"] in kinds),
                                     key=lambda t: (per[kind, t[1]["kind"]], per[kind, t[0]["fort"]])):
                    key = (r["path"], kind) if again else r["path"]
                    if (key in used) or (not again and r["path"] in used):
                        continue
                    got = make(rng, r, row, stage.cfg)
                    c = got and council_case(stage, r, got[0], kind, got[1])
                    if c:
                        used.update((r["path"], (r["path"], kind)))
                        per[kind, row["kind"]] += 1
                        per[kind, r["fort"]] += 1
                        out.append(c)
                        break
                else:
                    break
    plant(well, healthy, "healthy", WELL)
    plant(stalls, stall, "stall", ("bolts", "stores", "bedrooms", "suits", "library", "tavern"))
    for again in (False, True):
        for r in turns:
            if sum(c["type"] == "plain" for c in out) >= n:
                break
            if (r["path"], "plain") in used or (not again and r["path"] in used):
                continue
            c = council_case(stage, r, past(rng, r, r["now"], stage.cfg), "plain")
            if c:
                used.update((r["path"], (r["path"], "plain")))
                out.append(c)
    rng.shuffle(out)
    for i, c in enumerate(out, 1):
        c["id"] = f"c{i:02d}"
    found = founding_cases(stage, files, foundings)
    for i, c in enumerate(found, 1):
        c["id"] = f"f{i:02d}"
    return out + found


def pack_text(some) -> str:
    what = "founding" if some[0]["type"] == "founding" else "council"
    head = (f"\n\n--- HOW TO ANSWER THIS SHEET ---\nBelow are {len(some)} separate {what}s, each of another fort and "
            "none knowing of the rest: judge each by its own data alone. In place of one reply, give one line for "
            'each case, in order, and nothing else:\n{"case":1,"answer":{the one JSON object described above}}\n'
            'Each line is valid JSON by itself, with no line breaks inside. Use no tools and read no files.')
    return some[0]["front"] + head + "".join(f"\n\n--- CASE {i} ---\n{c['message']}" for i, c in enumerate(some, 1)) + "\n"


def make(a) -> None:
    got = cases(a.reports, a.n)
    packs = {}
    if a.pack:
        for letter, rows in (("p", [c for c in got if c["type"] != "founding"]), ("q", [c for c in got if c["type"] == "founding"])):
            for i in range(0, len(rows), a.pack):
                packs[f"{letter}{i // a.pack + 1}"] = rows[i:i + a.pack]
    out = Path(a.out)
    for d in [out / m for m in a.models.split(",") if m] or [out]:
        for sort, texts in (("cases", {c["id"]: c["front"] + "\n\n" + c["message"] for c in got}),
                            ("packs", {k: pack_text(v) for k, v in packs.items()})):
            for name, text in texts.items():
                (d / sort / name).mkdir(parents=True, exist_ok=True)
                (d / sort / name / "prompt.md").write_text(text, encoding="utf-8")
    key = Path(a.key) if a.key else out.with_name(out.name + "-key.json")
    key.write_text(json.dumps({"cases": got, "packs": {k: [c["id"] for c in v] for k, v in packs.items()}}, ensure_ascii=False),
                   encoding="utf-8")
    councils = [c for c in got if c["type"] != "founding"]
    print({k: sum(c["type"] == k for c in got) for k in ("plain", "stall", "healthy", "founding")},
          f"from {len({c['path'] for c in got})} reports")
    for what, rows in (("council", councils), ("founding", got[len(councils):])):
        sizes = sorted(tokens(c["front"] + c["message"]) for c in rows) or [0]
        print(f"{what}: {sizes[0]}-{sizes[-1]} tokens, middle {sizes[len(sizes) // 2]}")
    if packs:
        print(f"packs: {len(packs)}, {sum(tokens(pack_text(v)) for v in packs.values())} tokens in all; "
              f"the cases alone {sum(tokens(c['front'] + c['message']) for c in got)}")
    print(f"cut to fit: {sum(c['cut'] for c in councils)} of {len(councils)}; rows that could begin but are not shown: "
          f"{sum(len(set(c['able']) - set(c['shown'])) for c in councils)} of {sum(len(c['able']) for c in councils)}; "
          f"locked rows shown as free: {sum(x['id'] in c['shown'] and x['id'] not in c['able'] and not x['blockers'] for c in councils for x in c['menu'])}")
    print(f"key: {key}")


# --- score ----------------------------------------------------------------------------------------------

def unpack(text, count) -> tuple[dict, list]:
    """{case number: the raw text of its answer}, problems. The raw text, so that check_council sees a
    duplicate key or a cut object as it would in the live reply."""
    out, problems, at, decoder = {}, [], 0, json.JSONDecoder()
    for m in re.finditer(r'\{\s*"case"\s*:\s*"?[cf]?(\d+)"?\s*,\s*', text):
        if m.start() < at:
            continue
        n, rest = int(m.group(1)), text[m.end():]
        inner = re.match(r'"answer"\s*:\s*', rest)
        start = m.end() + inner.end() if inner else m.start()
        try:
            value, at = decoder.raw_decode(text, start)
            raw = text[start:at]
            if not inner:                                # the fields beside "case", not under "answer"
                problems.append(f"case {n}: no \"answer\" around the reply")
                raw = json.dumps({k: v for k, v in value.items() if k != "case"}, ensure_ascii=False)
        except (ValueError, RecursionError):
            raw = text[start:].split("\n", 1)[0]
        if n in out or not 1 <= n <= count:
            problems.append(f"case {n}: twice or unknown")
            continue
        out[n] = raw
    return out, problems + [f"case {i}: no answer" for i in range(1, count + 1) if i not in out]


def collect(folder, key) -> tuple[dict, dict, dict]:
    """{model: {case id: text}}, {model: problems}, {model: characters written}"""
    known = {c["id"] for c in key["cases"]} | set(key["packs"])
    found: dict = defaultdict(dict)
    for p in sorted(Path(folder).rglob("*")):
        if not p.is_file() or p.name == "prompt.md" or p.suffix.lower() not in (".md", ".txt", ".json", ".jsonl", "") \
                or p.name.startswith("."):
            continue
        parts = [*p.relative_to(folder).parts[:-1], p.stem]
        spot = next((i for i, x in enumerate(parts) if x in known), None)
        if spot is None:
            continue
        model = parts[0] if spot and parts[0] not in ("cases", "packs") else Path(folder).name
        rank = 0 if re.match(r"answer|response|reply|last", p.stem) or p.stem in known else 1
        had = found[model].get(parts[spot])
        if had is None or rank < had[0]:
            found[model][parts[spot]] = (rank, p.read_text(encoding="utf-8-sig", errors="replace"))
    answers: dict = defaultdict(dict)
    problems: dict = defaultdict(list)
    size: dict = defaultdict(int)
    for model, files in found.items():
        for name, (_rank, text) in files.items():
            size[model] += len(text)
            if name in key["packs"]:
                ids = key["packs"][name]
                got, bad = unpack(text, len(ids))
                problems[model] += [f"{name}: {x}" for x in bad]
                for i, case in enumerate(ids, 1):
                    answers[model].setdefault(f"{case}", got.get(i, ""))
            else:
                answers[model][name] = text              # (a case asked alone counts before one in a pack)
    return answers, problems, size


def judge_case(c, text) -> dict:
    import ruler_turn
    if c["type"] == "founding":
        answer, bad = ruler_turn.check_founding(text, c["facts"], {})
        return {"answer": answer, "problems": bad}
    answer, bad = ruler_turn.check_council(text, c["menu"], c["decrees"], c["book"], c["now"], c["cfg"])
    out = {"answer": answer, "problems": bad}
    if answer is not None:
        rows = [x["row"] for x in answer["agenda"]]
        out.update(rows=rows, stuck=[x for x in rows if x not in c["able"]],
                   script=[x["row"] for x in c["scripted"]["agenda"]][:1] == rows[:1],
                   closes=c["lease"] in answer["close"] if c["lease"] else None)
    return out


def share(rows, test) -> str:
    rows = list(rows)
    return f"{sum(bool(test(x)) for x in rows)}/{len(rows)}" if rows else "-"


def table(key, results, sizes) -> str:
    import ruler_charter
    by_id = {c["id"]: c for c in key["cases"]}
    models = sorted(results)
    lines = ["| | " + " | ".join(models) + " |", "|---|" + "---|" * len(models)]

    def row(name, fn):
        lines.append(f"| {name} | " + " | ".join(str(fn(m)) for m in models) + " |")

    def of(m, *kinds, good=True):
        return [(by_id[i], r) for i, r in results[m].items() if by_id[i]["type"] in kinds and (r["answer"] or not good)]
    council = ("plain", "stall", "healthy")
    row("councils that hold (a usable answer)", lambda m: share(of(m, *council, good=False), lambda x: x[1]["answer"]))
    row("... with nothing refused or cut", lambda m: share(of(m, *council, good=False), lambda x: x[1]["answer"] and not x[1]["problems"]))
    row("foundings that hold", lambda m: share(of(m, "founding", good=False), lambda x: x[1]["answer"]))
    row("no undertaking chosen (keep), no lease open", lambda m: share(of(m, "plain"), lambda x: not x[1]["rows"]))
    row("first choice can't begin (blocked, locked)", lambda m: share([x for x in of(m, *council) if x[1]["rows"]],
                                                                      lambda x: x[1]["rows"][0] in x[1]["stuck"]))
    row("same first choice as the scripted chooser", lambda m: share(of(m, "plain"), lambda x: x[1]["script"]))

    def luck(m):
        rows = [1 / len(c["able"]) for c, _r in of(m, "plain") if c["able"]]
        return f"{sum(rows):.0f}/{len(rows)}" if rows else "-"
    row("... what blind luck would give", luck)
    row("planted stalls closed", lambda m: share(of(m, "stall"), lambda x: x[1]["closes"]))
    row("healthy leases left alone", lambda m: share(of(m, "healthy"), lambda x: not x[1]["closes"]))
    row("with a decree", lambda m: share(of(m, *council), lambda x: x[1]["answer"]["decrees"]))

    def apart(m):
        got = [r["answer"] for _c, r in of(m, "founding")]
        d = [ruler_charter.distance(x, y) for x, y in combinations(got, 2)]
        return f"{sum(d) / len(d):.1f}" if d else "-"
    row("charters: fields apart from each other (0-8)", apart)
    row("tokens written, in all", lambda m: round(sizes[m] / CHARS))
    asked = [c for i, c in by_id.items() if any(i in results[m] for m in models)]
    lines.append(f"\nPrompt sizes: {', '.join(f'{n} {min(v)}-{max(v)}' for n, v in (('council', [tokens(c['front'] + c['message']) for c in asked if c['type'] != 'founding']), ('founding', [tokens(c['front'] + c['message']) for c in asked if c['type'] == 'founding'])) if v)} tokens.")
    pairs = list(combinations(models, 2))
    if pairs:
        lines += ["\n| Between models | same first choice | any choice shared |", "|---|---|---|"]
    for a, b in pairs:
        both = [(results[a][i], results[b][i]) for i in results[a] if i in results[b] and by_id[i]["type"] == "plain"
                and results[a][i]["answer"] and results[b][i]["answer"]]
        lines.append(f"| {a} and {b} | {share(both, lambda x: x[0]['rows'][:1] == x[1]['rows'][:1])} | "
                     f"{share(both, lambda x: set(x[0]['rows']) & set(x[1]['rows']) or not (x[0]['rows'] or x[1]['rows']))} |")
    return "\n".join(lines) + "\n"


JUDGE = """You are a careful judge of rulers for a Dwarf Fortress fort. Local scripts run the fort day by day;
the ruler only chooses undertakings from a menu, may close one under way, and gives the fort a character.
For each case you see what the ruler saw, then the choices of several rulers under letters. You are not
told who wrote which. Judge what is good for THIS fort now: does the choice fit its state, its charter and
its past, is the reason true to the data, was a hopeless undertaking let go and a sound one left alone?
A fine phrase counts for little; a reason that contradicts the data counts against it.

Answer with one line of JSON for each case, in order, and nothing else:
{"case":1,"ranking":["B","A","C"],"bad":["C"],"why":"at most 200 characters"}
ranking: best first, every letter once. bad: letters whose choice would harm the fort or rests on a
falsehood; [] when none. Use no tools and read no files.
"""


def judge_pack(key, results, out, size=6, most=24) -> dict:
    """The cases where the rulers differ (or a lease was planted), choices lettered in another order each time."""
    rng, letters_of, sheets = random.Random(7), {}, []
    for c in key["cases"]:
        if c["type"] == "founding":
            continue
        got = {m: r[c["id"]]["answer"] for m, r in results.items() if r.get(c["id"], {}).get("answer")}
        if len(got) < 2 and not (got and c["type"] == "plain"):
            continue
        got["scripted"] = c["scripted"]
        same = {json.dumps([[x["row"] for x in v["agenda"]], v["close"]]) for v in got.values()}
        if len(same) > 1 or c["lease"]:
            sheets.append((c, got))
    sheets.sort(key=lambda x: (x[0]["lease"] is None, x[0]["id"]))
    sheets = sheets[:most]
    rng.shuffle(sheets)
    for i in range(0, len(sheets), size):
        text, name = JUDGE, f"j{i // size + 1}"
        for n, (c, got) in enumerate(sheets[i:i + size], 1):
            who = list(got)
            rng.shuffle(who)
            letters_of[f"{name}/{n}"] = {"case": c["id"], "type": c["type"], **{chr(65 + k): m for k, m in enumerate(who)}}
            text += f"\n--- CASE {n} ---\n{c['message']}\n\nTHE CHOICES\n"
            for k, m in enumerate(who):
                v = {f: got[m][f] for f in ("agenda", "stance", "decrees", "close", "line", "wish")}
                text += f"{chr(65 + k)}: {json.dumps(v, ensure_ascii=False)}\n"
        (out / "judge" / name).mkdir(parents=True, exist_ok=True)
        (out / "judge" / name / "prompt.md").write_text(text, encoding="utf-8")
    return letters_of


def score(a) -> None:
    key = json.loads(Path(a.key).read_text(encoding="utf-8"))
    by_id = {c["id"]: c for c in key["cases"]}
    answers, problems, sizes = collect(a.answers, key)
    if not answers:
        raise SystemExit("no answers found: <answers>/<model>/<case or pack id>/answer.md")
    results = {m: {i: judge_case(by_id[i], text) for i, text in sorted(rows.items())} for m, rows in answers.items()}
    out = Path(a.out or a.answers + "-scores")
    out.mkdir(parents=True, exist_ok=True)
    text = table(key, results, sizes)
    faults = [f"- {m} {i}: {'; '.join(r['problems'][:3])}" for m, rows in results.items() for i, r in rows.items() if r["problems"]]
    faults += [f"- {m} {x}" for m, rows in problems.items() for x in rows]
    if faults:
        text += "\nWhat the checks refused or cut\n\n" + "\n".join(faults[:80]) + "\n"
    (out / "table.md").write_text(text, encoding="utf-8")
    (out / "scores.json").write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    letters = judge_pack(key, results, out)
    out.with_name(out.name + "-judge-key.json").write_text(json.dumps(letters, indent=1), encoding="utf-8")
    print(text)
    print(f"{out}: table.md, scores.json, judge/ ({len(letters)} cases)")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="do", required=True)
    m = sub.add_parser("make")
    m.add_argument("--reports", required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--n", type=int, default=40)
    m.add_argument("--pack", type=int, default=0)
    m.add_argument("--models", default="", help="the same prompts once for each, in <out>/<model>")
    m.add_argument("--key")
    s = sub.add_parser("score")
    s.add_argument("--answers", required=True)
    s.add_argument("--key", required=True)
    s.add_argument("--out")
    a = ap.parse_args()
    # the reports are replayed: nothing may reach this PC's own logs, and no AI may be asked
    os.environ.update(DFAI_LOG_DIR=tempfile.mkdtemp(prefix="ruler-play-"), DFAI_STRATEGIST_SHADOW="0")
    make(a) if a.do == "make" else score(a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
