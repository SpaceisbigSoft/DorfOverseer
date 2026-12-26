"""Does the live ruler earn its keep? (package 10.3) Pairs of runs from one save, judged by someone who is not told what they are.

    python tools/ruler_pairs.py prepare --out D:\\pairs --slot-dir <bench folder> --game-dir <its game> --saves <save> <save> <save> <save>
    python tools/ruler_pairs.py prepare --free ...              (0.118) no tokens at all: scripted against frozen, a pair a save
    python tools/ruler_pairs.py status  --out D:\\pairs         what is played, what is still to come
    python tools/ruler_pairs.py charter --out D:\\pairs --save-no 1      the live run's charter, for the frozen run of that save
    python tools/ruler_pairs.py pack    --out D:\\pairs         the judge's folder: twelve pairs, "Fort 1" and "Fort 2", no arm named
    python tools/ruler_pairs.py reveal  --out D:\\pairs         after the judging: who was who, and what it comes to

IT STARTS NOTHING AND SPENDS NOTHING. `prepare` writes the commands of the runs (runs.txt); whoever wants them played starts them.

Three runs a save (brain/scenario_ruler.py), 200 days each: `scripted` (the free chooser), `live` (the model founds and holds its councils),
`frozen` (that same founding, its plan followed step by step with no council after it: what the councils are worth). Three pairs a save;
four saves are twelve pairs. The live run comes before the frozen one, which plays by its charter; else the order is drawn.

--free: no live run, so the frozen one plays by a plan written here (FREE_PLAN: the menu's newest kinds first, a landmark, a renewal,
the great hall; --charter: another charter's JSON). It says whether a plan held to beats choosing afresh each time, tries this whole
road, and shows the new kinds in a fort. Nothing about the live ruler. A scripted result can be copied into the results of a full
set made later from the same save, in its place: it stands while the program is the same version.

The judge sees what became of the fort: its works by name and how they ended, its decrees, its dead, its numbers at the end. Not shown: the
arm, the reasons given (the free chooser's and the frozen plan's have a wording of their own), the charter, tokens, times and folders. A judge
who knows the three kinds may still guess from the names of the halls; so each answer has a place for that guess, and `reveal` counts how
often it was right.

The rule, fixed before the first run: the live ruler EARNS ITS KEEP when it is preferred so often over the other two that a coin would do it
at most 1 time in 20 (7 of 8, 8 of 8), and no more citizens die under it. Anything else is "not shown". The owner decides.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))

ARMS = ("scripted", "frozen", "live")
PAIRS = (("live", "scripted"), ("live", "frozen"), ("frozen", "scripted"))
KEY, RUNS, JUDGE = "key-do-not-open.json", "runs.txt", "judge"
FREE = (("frozen", "scripted"),)
FREE_PLAN = ["landmark", "renewal", "dining", "missions", "library", "nature", "temple", "craft"]
CALLS, A_CALL = 4, 12_000             # a live run: its founding and about three councils, at what a call is reserved for
NIGHT = 135_000
MOST_DAYS_APART = 1.0
HIDE = ("ai_s_cycle", "ai_s_cycle_high", "ai_ms_day", "tps", "cycles", "minutes", "errors", "actions", "refused", "repeats")
TELLS = re.compile(r"\b(scripted|frozen|tokens?|founding|councils?|model|claude|opus|sonnet|haiku|scn-\d+)\b", re.I)


def load(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def result_of(out: Path, n: int, arm: str) -> Path:
    return out / "results" / f"save-{n}-{arm}.json"


def charter_of(out: Path, n: int) -> Path:
    return out / f"charter-{n}.json"


# --- before ---------------------------------------------------------------------------------------

def _save_dir(save: str, game: str) -> Path:
    p = Path(save)
    return p if p.is_absolute() or len(p.parts) > 1 else Path(game) / "save" / save


def prepare(a) -> int:
    out = Path(a.out).resolve()
    if (out / KEY).exists():
        print(f"{out} is prepared already (its key would no longer fit the runs). Another folder, please.")
        return 3
    wrong = []
    if len({s.casefold() for s in a.saves}) != len(a.saves):
        wrong.append("the same save is named twice: its pairs would count double")
    for s in a.saves:
        d = _save_dir(s, a.game_dir)
        if not (d / "world.sav").is_file():
            wrong.append(f"no save in {d}")
    if not (Path(a.slot_dir) / "brain" / "scenario_bench.py").is_file():
        wrong.append(f"no scenario bench in {a.slot_dir}")
    given = None
    if a.charter and not a.free:
        wrong.append("--charter goes with --free: else the frozen run plays by the live run's own")
    elif a.free:
        given = free_charter(a.charter)
        if given is None:
            wrong.append(f"no charter with a plan in {a.charter}")
    if a.days < 84:
        wrong.append("under 84 days hardly a work ends: nothing to judge")
    if wrong:
        print("NOT PREPARED:\n" + "\n".join(f"  {w}" for w in wrong))
        return 3
    seed = a.seed if a.seed is not None else random.SystemRandom().randrange(10 ** 9)
    rng = random.Random(seed)
    pairs = [{"save": n, "arms": rng.sample(p, 2)} for n in range(1, len(a.saves) + 1) for p in (FREE if a.free else PAIRS)]
    rng.shuffle(pairs)
    write(out / KEY, json.dumps({"seed": seed, "days": a.days, "saves": a.saves, "free": bool(a.free), "pairs": {f"{i:02}": p for i, p in enumerate(pairs, 1)}}, indent=1))
    bench, tool = Path(a.slot_dir) / "brain" / "scenario_bench.py", Path(__file__).resolve()
    lines = ["# PowerShell, one after another, each when the one before has ended. Nothing here has been started.",
             *([f"# {2 * len(a.saves)} runs of {a.days:g} game days. None spends a token.", ""] if a.free else [
             f"# {3 * len(a.saves)} runs of {a.days:g} game days. Only those marked TOKENS spend any: about {CALLS} calls each, reckoned at {CALLS * A_CALL:,} tokens.",
             f"# The ruler's cap is {NIGHT:,} in any 20 hours: at most {NIGHT // (CALLS * A_CALL)} TOKENS runs in that time.", ""])]
    for n, s in enumerate(a.saves, 1):
        order = ["frozen"] if a.free else ["live", "frozen"]
        order.insert(rng.randrange(len(order) + 1), "scripted")
        if a.free:
            write(charter_of(out, n), json.dumps(given, indent=1, ensure_ascii=False))
        lines.append(f"# save {n}: {s}")
        for arm in order:
            if arm == "frozen":
                lines += [*([] if a.free else [f'python "{tool}" charter --out "{out}" --save-no {n}']), f'$env:DFAI_RULER_CHARTER = "{charter_of(out, n)}"']
            lines.append(f'python "{bench}" run --scenario ruler_{arm} --days {a.days:g} --slot-dir "{a.slot_dir}" --game-dir "{a.game_dir}" '
                         f'--save "{s}" --out "{result_of(out, n, arm)}"' + ("  --spend-tokens    # TOKENS" if arm == "live" else ""))
            if arm == "frozen":
                lines.append("Remove-Item Env:DFAI_RULER_CHARTER")
        lines.append("")
    write(out / RUNS, "\n".join(lines))
    (out / "results").mkdir(exist_ok=True)
    print(f"Prepared: {len(pairs)} pairs from {len(a.saves)} save(s), {(2 if a.free else 3) * len(a.saves)} runs. Nothing was started.\n"
          f"The commands: {out / RUNS}\nWho is who: {out / KEY} (not for the judge)")
    if a.free:
        print("No run spends a token." + ("" if len(pairs) >= 5 else " Under five pairs not even a clean sweep can be told from luck: read them as looks, not as proof."))
    elif len(pairs) < 12:
        print(f"Only {len(pairs)} pairs: with fewer than twelve (four saves) hardly any answer can be told from luck.")
    return 0


def free_charter(path=None) -> dict | None:
    """The charter a free frozen run plays by: the scripted runs' own look and voice, so that only the choosing differs."""
    from ruler_charter import EXAMPLES, clean
    c = load(path) if path else {**EXAMPLES["The Maker"], "plan": list(FREE_PLAN)}
    return c if isinstance(c, dict) and clean(c).get("plan") else None


def arms_of(key: dict) -> tuple:
    return tuple(x for x in ARMS if not key.get("free") or x != "live")


def charter(a) -> int:
    """The founding of the live run, from that run's own log."""
    out = Path(a.out).resolve()
    if (load(out / KEY) or {}).get("free"):
        print("A free set: its charters were written by prepare.")
        return 3
    res = load(result_of(out, a.save_no, "live"))
    if not res:
        print(f"The live run of save {a.save_no} has no result yet: it comes before the frozen one.")
        return 3
    from perf import read_rows
    logs = Path(str(res.get("logs") or "-"))
    found = [r["charter"] for p in logs.glob("forts/*/ruler-log.jsonl") for r in read_rows(p)
             if r.get("event") == "founded" and r.get("by") == "live" and isinstance(r.get("charter"), dict)]
    if not found:
        print(f"The live run of save {a.save_no} got no founding from the model: no frozen run can follow it. Play that live run again.")
        return 3
    write(charter_of(out, a.save_no), json.dumps(found[-1], indent=1, ensure_ascii=False))
    print(f"Written: {charter_of(out, a.save_no)}")
    return 0


# --- is a run fit to be judged? --------------------------------------------------------------------

def unfit(res, arm: str) -> str:
    """Why this run can't stand in a pair; "" when it can."""
    if not isinstance(res, dict):
        return "not played yet"
    ruler = res.get("ruler") or {}
    if res.get("scenario") != f"ruler_{arm}" or ruler.get("modes") != [arm]:
        return f"it did not run as {arm}"
    if res.get("outcome") not in ("pass", "fail") and not (ruler.get("opened") and res.get("played_days")):
        return "void: " + "; ".join(map(str, res.get("reasons") or ["no reason told"]))[:160]
    if arm == "live" and ("live" not in (ruler.get("founded") or []) or not ruler.get("answers")):
        return "the model never answered"
    if arm == "frozen" and "given" not in (ruler.get("founded") or []):
        return "it did not play by the live run's founding"
    if not isinstance(res.get("health"), dict):
        return "its numbers are missing"
    return ""


def apart(x: dict, y: dict) -> str:
    """Why two runs are no pair."""
    if not x.get("source_md5") or x.get("source_md5") != y.get("source_md5"):
        return "they did not begin from the same save"
    if x.get("bridge_version") != y.get("bridge_version"):
        return "two versions of the program"
    if abs((x.get("played_days") or 0) - (y.get("played_days") or 0)) > MOST_DAYS_APART:
        return f"one ran {x.get('played_days')} days, the other {y.get('played_days')}"
    if (x.get("switches") or None) != (y.get("switches") or None):
        return "not the same switches"
    return ""


def look(out: Path, key: dict) -> tuple[dict, dict]:
    """({(save, arm): result}, {pair: why it can't be judged, or ""})"""
    runs = {(n, arm): load(result_of(out, n, arm)) for n in range(1, len(key["saves"]) + 1) for arm in arms_of(key)}
    why = {}
    for i, p in key["pairs"].items():
        bad = [f"{arm}: {w}" for arm in p["arms"] if (w := unfit(runs[p["save"], arm], arm))]
        why[i] = "; ".join(bad) or apart(*(runs[p["save"], arm] for arm in p["arms"]))
    return runs, why


def status(a) -> int:
    out = Path(a.out).resolve()
    key = load(out / KEY)
    if not key:
        print(f"{out} is not prepared.")
        return 3
    runs, why = look(out, key)
    for (n, arm), res in runs.items():
        print(f"save {n}, {arm}: {unfit(res, arm) or 'played'}")
    ready = sum(not w for w in why.values())
    print(f"{ready} of {len(why)} pairs can be judged" + ("" if ready == len(why) else ": a pair is told apart from the runs above by `pack`"))
    return 0


# --- the judge's folder ----------------------------------------------------------------------------

def story(res: dict) -> list[str]:
    """What became of the fort's undertakings: names and ends, no reasons and no arm."""
    import ruler_card as C
    from perf import read_rows
    r, out = res.get("ruler") or {}, []
    for x in r.get("closed") or []:
        out.append(f"- {C.full_name(x)}: {C.result_words(x)}")
    shut = {x.get("id") for x in r.get("closed") or []}
    for x in r.get("opened") or []:
        if x.get("id") not in shut:
            now = r.get("now") or {}
            out.append(f"- {C.full_name(x)}: still under way at the end"
                       + (f", {C.num(now.get('last'))} of {C.num(now.get('target'))}" if now.get("name") == x.get("name") else ""))
    out = ["Undertakings:"] + (out or ["- none"])
    said = [e for p in sorted(Path(str(res.get("logs") or "-")).glob("forts/*/ruler-log.jsonl")) for e in read_rows(p)
            if e.get("event") == "decree" and e.get("result") == "seen"]
    out += ["Small orders carried out:"] + ([f"- {C.DECREES.get(e.get('kind'), 'an order')}: {e.get('what')}" for e in said][:12] or ["- none seen"])
    return out


def numbers(res: dict) -> dict:
    import scenario_health as H
    h = res["health"]
    return {words.strip(): h.get(k) for k, words, _way in H.ROWS if k not in HIDE and k in h}


def fort_text(res: dict) -> str:
    dead = [f"- {d.get('name')}: {str(d.get('cause') or 'cause not known').lower()}, day {d.get('day')}" for d in res.get("deaths") or []]
    other = [str(d.get("name")) for d in res.get("other_dangers") or []]
    return "\n".join([*story(res), f"Citizens dead: {len(dead) or 'none'}", *dead[:15], *(["- and more"] if len(dead) > 15 else []),
                      *([f"Dangers that came by themselves: {', '.join(other[:6])}"] if other else [])])


ASK = """# Which fort became the better one?

Each file here, pair-01.md and so on, tells of one Dwarf Fortress fort played twice from the very same day, by two different hands. What the two
hands are is not told, and is not to be asked. Judge only what is written.

Better means: it is the fort you would rather have watched, and lived in. Things begun and finished, with some sense of direction and character;
nobody dead for want of care. A long list of begun works is not better than a short one of finished ones. A death by a beast that came by itself
is bad luck, unless the same beast came to both.

Write your answers into answers.json. For each pair: "better": 1, 2, or 0 when you can't tell; "why": a sentence. "guess": if you believe you know
what kind of hand played the better one, say it in a word; else "".
"""


def pack(a) -> int:
    out = Path(a.out).resolve()
    key = load(out / KEY)
    if not key:
        print(f"{out} is not prepared.")
        return 3
    runs, why = look(out, key)
    ready = [i for i in key["pairs"] if not why[i]]
    for i, w in why.items():
        if w:
            print(f"pair {i} left out: {w}")
    if not ready:
        print("No pair can be judged yet.")
        return 3
    folder, texts = out / JUDGE, {}
    for i in ready:
        p = key["pairs"][i]
        x, y = (runs[p["save"], arm] for arm in p["arms"])
        nx, ny = numbers(x), numbers(y)
        table = ["| | Fort 1 | Fort 2 |", "|---|---|---|"] + [f"| {k} | {_cell(nx.get(k))} | {_cell(ny.get(k))} |" for k in nx if k in ny]
        texts[i] = "\n".join([f"# Pair {i}", f"Both: {key['days']:g} days from the same day.", "", "## Fort 1", fort_text(x), "", "## Fort 2", fort_text(y),
                              "", "## At the end", *table, ""])
        leak = TELLS.search(re.sub(r"(?m)^- .*", "", texts[i]))        # (a hall's own name may hold any word)
        if leak:
            print(f"Pair {i} would give itself away ({leak.group(0)!r}): nothing written.")
            return 1
    if (folder / "answers.json").exists():
        done = load(folder / "answers.json") or {}
        if any(isinstance(v, dict) and v.get("better") is not None for v in done.values()):
            print(f"{folder} holds answers already: nothing written.")
            return 3
    for i, text in texts.items():
        write(folder / f"pair-{i}.md", text)
    write(folder / "READ-FIRST.md", ASK)
    write(folder / "answers.json", json.dumps({i: {"better": None, "why": "", "guess": ""} for i in ready}, indent=1))
    write(out / "packed.json", json.dumps({i: hashlib.md5(t.encode()).hexdigest() for i, t in texts.items()}))
    print(f"{len(ready)} pair(s) for the judge in {folder}. Give that folder alone, never this one's {KEY}.")
    return 0


def _cell(v) -> str:
    if isinstance(v, dict):
        return ", ".join(f"{k} {n}" for k, n in v.items()) or "none"
    return "-" if v is None else str(v)


# --- after ----------------------------------------------------------------------------------------

def luck(wins: int, n: int) -> float:
    """How often a coin would win at least so many of n."""
    return sum(math.comb(n, k) for k in range(wins, n + 1)) / 2 ** n if n else 1.0


def verdict(key: dict, answers: dict, runs: dict) -> dict:
    """{"pairs": rows, "score": {(x, y): [x won, y won, no answer]}, "live": [won, lost, tied], "dead": {arm: mean}, "keep": bool, "guessed": [right, all]}"""
    rows, score, guessed = [], {p: [0, 0, 0] for p in PAIRS}, [0, 0]
    live, used = [0, 0, 0], set()
    for i, p in sorted(key["pairs"].items()):
        got = answers.get(i)
        better = got.get("better") if isinstance(got, dict) else None
        if type(better) is not int or better not in (0, 1, 2):
            rows.append((i, p, None, ""))
            continue
        used |= {(p["save"], arm) for arm in p["arms"]}
        won = p["arms"][better - 1] if better else ""
        pair = next(x for x in PAIRS if set(x) == set(p["arms"]))
        score[pair][2 if not won else pair.index(won)] += 1
        if "live" in pair:
            live[2 if not won else 0 if won == "live" else 1] += 1
        guess = str(got.get("guess") or "").casefold()
        if guess and won:
            guessed = [guessed[0] + (won in guess or won == "live" and bool(re.search(r"\b(ai|llm|model)\b", guess))), guessed[1] + 1]
        rows.append((i, p, won, str(got.get("why") or "")))
    dead = {}
    for arm in ARMS:
        n = [len(runs[x].get("deaths") or []) for x in sorted(used) if x[1] == arm and runs.get(x)]
        dead[arm] = sum(n) / len(n) if n else None
    n = live[0] + live[1]
    chance = luck(live[0], n)
    harm = dead["live"] is not None and any(dead[x] is not None and dead["live"] > dead[x] for x in ("scripted", "frozen"))
    return {"pairs": rows, "score": score, "live": live, "luck": chance, "dead": dead, "harm": harm, "guessed": guessed,
            "keep": chance <= 0.05 and not harm, "whole": all(r[2] is not None for r in rows)}


def reveal(a) -> int:
    out = Path(a.out).resolve()
    key, packed = load(out / KEY), load(out / "packed.json")
    answers = load(a.answers or out / JUDGE / "answers.json")
    if not key or not packed or not isinstance(answers, dict):
        print("Nothing to reveal: prepare, play, pack and judge come first.")
        return 3
    open_ = [i for i in packed if type((answers.get(i) or {}).get("better")) is not int]
    if open_ and not a.anyway:
        print(f"Not judged yet: {', '.join(open_)}. Nobody is named before all are (--anyway: these count as no pair).")
        return 3
    for i, md5 in packed.items():
        try:
            same = hashlib.md5((out / JUDGE / f"pair-{i}.md").read_text(encoding="utf-8").encode()).hexdigest() == md5
        except OSError:
            same = False
        if not same:
            print(f"(pair-{i}.md is not as it was packed)")
    runs, _why = look(out, key)
    v = verdict(key, {i: x for i, x in answers.items() if i in packed}, runs)
    print("pair | save | Fort 1 | Fort 2 | better | why")
    for i, p, won, why in v["pairs"]:
        print(f"{i} | {p['save']} | {p['arms'][0]} | {p['arms'][1]} | {'not judged' if won is None else won or 'no difference'} | {why[:90]}")
    print()
    for (x, y), (p, q, t) in ((k, n) for k, n in v["score"].items() if not key.get("free") or k in FREE):
        print(f"{x} against {y}: {p} to {q}" + (f", {t} without a difference" if t else ""))
    print("Citizens dead a run: " + ", ".join(f"{k} {n:.1f}" for k, n in v["dead"].items() if n is not None))
    spent = [((r or {}).get("ruler") or {}).get("tokens") or 0 for (_n, arm), r in runs.items() if arm == "live" and r]
    if spent:
        print(f"Tokens of the live runs: {sum(spent):,} in {len(spent)} run(s), {sum(spent) // len(spent):,} a run")
    if v["guessed"][1]:
        print(f"The judge guessed what the better one was {v['guessed'][1]} time(s), rightly {v['guessed'][0]}: " + (
            "not so unnamed after all" if v["guessed"][0] > v["guessed"][1] / 2 else "it stayed unnamed"))
    if key.get("free"):
        won, lost, tied = v["score"][FREE[0]]
        print(f"\nThe plan held to was preferred in {won} of {won + lost} pairs with an answer ({tied} without); a coin does that or better "
              f"{luck(won, won + lost):.0%} of the time. About the live ruler this says nothing.")
        return 0
    won, lost, tied = v["live"]
    print(f"\nThe live ruler was preferred in {won} of {won + lost} pairs with an answer ({tied} without); a coin does that or better {v['luck']:.0%} of the time.")
    print("BY THE RULE: it earns its keep." if v["keep"] else "BY THE RULE: not shown that it earns its keep"
          + (" (more citizens died under it)." if v["harm"] else "."))
    print("Keep, cut or drop: the owner decides.")
    return 0


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("prepare", "status", "charter", "pack", "reveal"):
        s = sub.add_parser(name)
        s.add_argument("--out", required=True)
        if name == "prepare":
            s.add_argument("--slot-dir", required=True)
            s.add_argument("--game-dir", required=True)
            s.add_argument("--saves", nargs="+", required=True)
            s.add_argument("--days", type=float, default=200)
            s.add_argument("--seed", type=int)
            s.add_argument("--free", action="store_true", help="scripted against frozen only: no live run, no tokens")
            s.add_argument("--charter", help="with --free: the JSON of the charter the frozen runs play by")
        if name == "charter":
            s.add_argument("--save-no", type=int, required=True)
        if name == "reveal":
            s.add_argument("--answers", help="another judge's answers.json")
            s.add_argument("--anyway", action="store_true")
    a = p.parse_args(argv)
    return {"prepare": prepare, "status": status, "charter": charter, "pack": pack, "reveal": reveal}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
