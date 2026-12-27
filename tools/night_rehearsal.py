r"""(0.111, packages 1.3 and 1.5) A rehearsal of the night: one double-click, one game, about an hour, on copies.

    "Rehearse the night.bat" (tools\launch)      looks what is in the way, plays, writes one page to read in the morning
    python tools\night_rehearsal.py --check      only looks
        [--minutes 60] [--new] [--dangers ...]   --new: begin again although the last one is not finished

What it goes through is what a real night goes through: "Start the night"'s own check (start-night.ps1 -Check), the night queue
(tools/night_queue.py) with one slot: a gauntlet of a few dangers with the way back at its end, then a fort that plays on until
the time is over and is saved and closed. The bench's own game (scenario_bench.py make-game) plays copies of one save. No fort
is played, no fort's folder is written into, nothing starts by itself later, no tokens are spent.

Stopped (Ctrl+C, a closed window, a PC that went down): the same double-click goes on. What was played is not played again, and
only the time that was left is used. rehearsal.json keeps that, beside the page.
Exit codes: 0 all of it went well, 1 something went wrong in it, 2 not finished, 3 it did not start, 4 only looked.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "brain"), str(ROOT / "tools")]

MINUTES = 60
GAUNTLET_SHARE = 0.5                     # of the time, for the dangers; the rest is the long run's
LONG_MIN = 26                            # the queue begins no long run with less (night_queue.SHORT_S and END_BEFORE_S)
LEAST_MIN = 12                           # with less time left nothing new is begun
CODE = ("brain", "lua", "tools", "docs", "blueprints")
OLDER = ("0.109.3", "6b0f949a")           # what the forts would go back to (docs/overnight.md), and its commit
PAGE = "Read me in the morning.html"
# a danger, as somebody who does not play the bench would call it
PLAIN = {
    "shut_out": "Two soldiers locked out with five goblins: does the army come out for them?",
    "goblins": "Five goblins come to the fort",
    "wounded_out": "A soldier lies wounded outside: is he carried to a bed?",
    "overseer_killed": "The AI's program is killed on purpose: does it come back by itself?",
    "keeper_killed": "The AI's watchman is killed on purpose: does the AI come back?",
    "way_back": "Going back to the older version: does this one let go of everything?",
    "thief_night": "A thief sneaks in while the fort sleeps", "thief": "A thief sneaks in", "breach": "A hole is broken into the fort's wall",
    "patient": "A wounded dwarf: is he carried to a bed?", "bodies": "Dead bodies in the fort: are they carried away?",
    "walking_dead": "The walking dead come", "surface_fire": "Grass burns outside", "vampire": "A vampire among the dwarves",
    "refuge": "The refuge: everybody in, the bridge up, and down again", "line": "The second drawbridge: up in danger, down again",
}
WORDS = {"pass": "went well", "fail": "went wrong", "void": "can't be judged", "not played": "not played yet"}


class NotStarted(Exception):
    pass


def say(msg: str = "") -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}" if msg else "", flush=True)


def load(p: Path) -> dict:
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8-sig"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def keep(p: Path, d: dict) -> None:
    from dfhack import write_atomic
    p.parent.mkdir(parents=True, exist_ok=True)
    write_atomic(p, json.dumps(d, indent=1, ensure_ascii=False), sure=True)


# --- where things are -----------------------------------------------------------------------------

def places(docs: Path, d: Path, work: Path) -> dict:
    """The bench's folder is the newest Documents\\DFBench-* whose config.json starts the game in D:\\DF-Bench."""
    game, slot = d / "DF-Bench", None
    for f in sorted(docs.glob("DFBench-*/config.json"), key=lambda f: f.stat().st_mtime, reverse=True):
        exe = load(f).get("df_launch")
        if isinstance(exe, str) and Path(exe).parent == game and load(f).get("bench_slot") is not True:
            slot = f.parent
            break
    return {"slot": slot, "older": docs / f"DFBench-{OLDER[0]}", "game": game, "save": d / "DF-B" / "save" / "region4", "out": work / "night-rehearsal"}


def work_folder() -> Path:
    import probe_copies
    return probe_copies.work_folder() or ROOT.parent


def plain(line: str) -> str:
    """One line of "in the way", for somebody who only wants to know what to close."""
    m = re.match(r"(\w+)\.py runs", line)
    if line.startswith("a game runs"):
        return "Dwarf Fortress is running. Save and close every Dwarf Fortress window. (" + line + ")"
    if m and m[1] in ("keeper", "overseer"):
        return "The AI is playing a fort. In the keepers' window press S, then Y, and wait; then save and close the games. (" + line + ")"
    if m:
        return "Another test or night is still running. Wait until its window says it is done. (" + line + ")"
    if "GB of memory free" in line:
        return "Too little memory is free. Close big programs (browser, other games). (" + line + ")"
    if "GB free" in line:
        return "The disk is too full. (" + line + ")"
    return line


def in_the_way(p: dict, look=None) -> list[str]:
    import probe_copies
    if p["slot"] is None or not p["game"].is_dir():
        return [f"The test game in {p['game']} is not there yet: start \"Start the first short game\" once, it makes it."]
    way = [plain(x) for x in probe_copies.in_the_way([], p["out"], look or probe_copies.Look())]
    if not (p["save"] / "world.sav").is_file():
        way.append(f"The save it plays a copy of is not there: {p['save']}")
    return way


def put_code(slot: Path, root: Path = ROOT) -> int:
    """This code into the bench's folder (never its config.json or logs); how many files were changed."""
    if slot.resolve() == root.resolve():
        return 0
    n = 0
    for top in CODE:
        for f in (root / top).rglob("*"):
            if not f.is_file() or "__pycache__" in f.parts:
                continue
            to, data = slot / f.relative_to(root), f.read_bytes()
            if to.is_file() and to.read_bytes() == data:
                continue
            to.parent.mkdir(parents=True, exist_ok=True)
            to.write_bytes(data)
            n += 1
    return n


def make_older(p: dict) -> str:
    """The older version as a test slot on the bench's own game, once: out of this clone's history. What to say."""
    to = Path(p["older"])
    if (to / "config.json").is_file():
        return f"The older version for the way back: {to}"
    no = "The way back is tried without the older version playing after it: "
    if to.exists():
        return no + f"{to} is there, but was never finished"
    import io
    import zipfile
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "archive", "--format=zip", OLDER[1], *CODE], capture_output=True, timeout=120)
        if r.returncode:
            return no + "it is not in this clone's history"
        with zipfile.ZipFile(io.BytesIO(r.stdout)) as z:
            z.extractall(to)
        r = subprocess.run([sys.executable, str(to / "brain" / "scenario_bench.py"), "make-slot", "--from", str(p["slot"])], cwd=str(to),
                           capture_output=True, text=True, errors="replace", timeout=120)
        return f"The older version for the way back was made: {to}" if not r.returncode else no + (r.stdout or r.stderr).strip()[-300:]
    except (OSError, subprocess.SubprocessError, zipfile.BadZipFile) as e:
        return no + f"{type(e).__name__}: {e}"


# --- what is left to play ---------------------------------------------------------------------------

def fresh(dangers: list[str], minutes: float) -> dict:
    return {"begun": datetime.now().isoformat(timespec="seconds"), "minutes": minutes, "used": 0.0, "dangers": dangers,
            "told": {}, "long": None, "nights": [], "starts": 0}


def left(st: dict) -> list[str]:
    return [n for n in st["dangers"] if (st["told"].get(n) or {}).get("outcome") not in ("pass", "fail", "void")]


def finished(st: dict) -> bool:
    return not left(st) and bool(st.get("long")) or st["minutes"] - st["used"] < (LEAST_MIN if left(st) else LONG_MIN)


def plan_of(st: dict, p: dict) -> dict:
    mins, jobs, todo = st["minutes"] - st["used"], [], left(st)
    if todo:
        older = ["--older", str(p["older"])] if "way_back" in todo and p.get("older") and (Path(p["older"]) / "config.json").is_file() else []
        jobs.append({"kind": "gauntlet", "args": [*older, "--minutes", str(int(mins if st.get("long") or mins < LEAST_MIN + LONG_MIN
                                                                                    else min(mins * GAUNTLET_SHARE, mins - LONG_MIN))),
                                                   "--dangers", *todo]})
    if not st.get("long") and (mins >= LONG_MIN or not jobs):
        jobs.append({"kind": "long"})
    return {"hours": round(mins / 60, 3), "out": str(p["out"] / "nights"), "tool": str(ROOT / "tools" / "night_queue.py"),
            "slots": [{"name": "T", "slot_dir": str(p["slot"]), "game_dir": str(p["game"]), "save": str(p["save"]), "jobs": jobs}]}


def take_in(st: dict, night: Path) -> None:
    """What a night's folder tells, into the rehearsal's own record."""
    for f in sorted(night.glob("T-*-gauntlet/bench*.json"), key=lambda f: f.name != "bench-before.json"):
        d = load(f)
        for r in d.get("parts") or []:
            if r.get("outcome") in ("pass", "fail", "void"):
                r = dict(r)
                if any(str(x).startswith("failed here, passed alone: ") and r["name"] in str(x).split(": ", 1)[1].split(", ") for x in d.get("reasons") or []):
                    r["worn"] = True             # (the fort was worn by what came before: the bench calls it no fail)
                st["told"][r["name"]] = {k: r.get(k) for k in ("outcome", "reasons", "worn", "alone", "deaths", "minutes")} | {"night": night.name}
        if d.get("source_untouched") is False:
            st["harm"] = "THE SAVE THAT IS ONLY TO BE READ HAS CHANGED"
    for f in night.glob("T-*-long/result.json"):
        r = load(f)
        if r.get("outcome"):
            st["long"] = {k: r.get(k) for k in ("outcome", "why", "years", "hours", "ticks_s", "deaths", "trouble", "alerts", "game_closed", "save_ok",
                                                "source_untouched")} | {"night": night.name}
            if r.get("source_untouched") is False:
                st["harm"] = "THE SAVE THAT IS ONLY TO BE READ HAS CHANGED"
    s = load(night / "summary.json")
    st["trouble"] = [t for r in s.get("rows") or [] for t in r.get("trouble") or []]


def go_on(state: Path, st: dict, now: float) -> bool:
    """A night that broke off, made ready to be taken up: its end moved on by the time nobody played, the dangers told
    already left out. False: nothing broke off."""
    d = load(state)
    if d.get("phase") != "running":
        return False
    night = Path(str(d.get("dir")))
    take_in(st, night)
    seen = max([f.stat().st_mtime for f in (state, night / "night.log", *night.glob("T-*/log.txt")) if f.is_file()], default=now)
    d["until"] = max(now + 60, now + d["until"] - seen)
    todo = left(st)
    for j in d["plan"]["slots"][0]["jobs"]:
        if j["kind"] == "gauntlet" and todo:
            a = j["args"]
            j["args"] = a[:a.index("--dangers") + 1] + todo
    for f in night.glob("T-*-long/job.json"):
        import night_queue
        keep(f, {**load(f), "until": d["until"] - night_queue.END_BEFORE_S})
    keep(state, d)
    return True


# --- playing ----------------------------------------------------------------------------------------------

def run(cmd: list[str], env: dict, told=None) -> int:
    """The command in this window; Ctrl+C reaches it too, and it is waited for. `told()` every minute."""
    proc = subprocess.Popen(cmd, env=env, cwd=str(ROOT))
    at = time.monotonic()
    while True:
        try:
            return proc.wait(5)
        except subprocess.TimeoutExpired:
            if told and time.monotonic() - at > 60:
                at = time.monotonic()
                told()
        except KeyboardInterrupt:
            say("Stopping: the game is saved and closed first. Please wait (up to half an hour, mostly some minutes).")


def check_like_a_night(plan_file: Path, env: dict, runner=run) -> int:
    """What "Start the night.bat" would check, by its own script where there is a Windows."""
    ps = ROOT / "tools" / "launch" / "start-night.ps1"
    if os.name == "nt" and ps.is_file():
        return runner(["powershell", "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps), "-Check", "-Plan", str(plan_file)], env)
    return runner([sys.executable, "-u", str(ROOT / "tools" / "night_queue.py"), "check", str(plan_file)], env)


def progress(st: dict, state: Path):
    last = [None]

    def told() -> None:
        night = Path(str(load(state).get("dir") or "-"))
        if not night.is_dir():
            return
        now = json.loads(json.dumps(st))
        take_in(now, night)
        n = sum(1 for x in now["dangers"] if x not in left(now))
        words = f"{n} of {len(now['dangers'])} dangers played" + ("; the long run is over" if now.get("long") else "")
        if words != last[0]:
            last[0] = words
            say("So far: " + words)
    return told


def play(p: dict, st: dict, runner=run, clock=time.time) -> dict:
    out = p["out"]
    state, book = out / "state" / "night.json", out / "rehearsal.json"
    env = {**os.environ, "DFAI_NIGHT_STATE": str(state), "PYTHONIOENCODING": "utf-8:replace"}
    env.pop("DFAI_LOG_DIR", None)
    tool = [sys.executable, "-u", str(ROOT / "tools" / "night_queue.py")]
    began, before = clock(), {n for n in (out / "nights").glob("*-night")}
    st["starts"] += 1
    keep(book, st)
    if go_on(state, st, began):
        say("The last try broke off in the middle. It is taken up where it was.")
        code = runner([*tool, "resume"], env, progress(st, state))
    else:
        plan_file = out / "night-plan.json"
        keep(plan_file, plan_of(st, p))
        say("The check a real night makes:")
        code = check_like_a_night(plan_file, env, runner)
        if code:
            raise NotStarted("the night's own check says no: the lines above say why")
        code = runner([*tool, "run", str(plan_file)], env, progress(st, state))
    now = load(state)
    night = Path(str(now.get("dir") or "-"))
    if night.is_dir():
        take_in(st, night)
        if night.name not in st["nights"]:
            st["nights"].append(night.name)
    elif not {n for n in (out / "nights").glob("*-night")} - before:
        raise NotStarted(f"the night did not begin (exit code {code}): the lines above say why")
    st["ended_in_order"] = now.get("phase") == "done"
    st["used"] = round(st["used"] + (clock() - began) / 60, 1)
    keep(book, st)
    return st


# --- the page ----------------------------------------------------------------------------------------------

def judged(st: dict) -> tuple[str, str]:
    """("well" | "wrong" | "open", the sentence over the page)."""
    bad = [n for n, r in st["told"].items() if r.get("outcome") == "fail" and not r.get("worn")]
    long_ = st.get("long") or {}
    broke = bool(st.get("harm")) or st.get("ended_in_order") is False or long_ and (long_.get("outcome") in ("broke", "void") or long_.get("game_closed") is False or long_.get("save_ok") is False)
    if broke:
        return "wrong", "The night's machinery did not hold. No real night before that is mended."
    if not finished(st):
        return "open", f"Not finished: {len(left(st))} of {len(st['dangers'])} dangers" + ("" if long_ else " and the long run") + " are still to be played."
    if bad:
        return "wrong", f"The night's machinery works. The fort did badly in {len(bad)} of {len(st['told'])} tests."
    if long_.get("outcome") == "fell":
        return "wrong", "The night's machinery works. The fort fell in the long run."
    if left(st):
        return "open", f"What was played went well, but there was no time for {len(left(st))} of {len(st['dangers'])} dangers."
    if not long_:
        return "open", "The dangers were played, but there was no time for the long run: a night's end has not been rehearsed."
    return "well", "All of it went well: the night started, played, saved, and closed its game by itself."


def page(st: dict) -> str:
    e = html.escape
    how, head = judged(st)
    rows = []
    for n in st["dangers"]:
        r = st["told"].get(n) or {"outcome": "not played"}
        words = "went wrong once, well when tried again alone" if r.get("worn") else WORDS.get(r["outcome"], r["outcome"])
        cls = "ok" if r["outcome"] == "pass" or r.get("worn") else "bad" if r["outcome"] == "fail" else "dim"
        dead = len(r.get("deaths") or [])
        why = "; ".join(map(str, r.get("reasons") or []))[:400]
        rows.append(f"<tr><td>{e(PLAIN.get(n.split(':')[0], n))}</td><td class={cls}>{e(words)}</td><td>{dead or ''}</td><td class=small>{e(why)}</td></tr>")
    lo = st.get("long")
    if lo:
        good = lo.get("outcome") not in ("broke", "fell", "void", None) and lo.get("game_closed") is not False and lo.get("save_ok") is not False
        played = f"{round((lo.get('years') or 0) * 336)} days of the fort's life" + (f", {lo['deaths']} died" if lo.get("deaths") else "")
        rows.append(f"<tr><td>A fort plays on by itself until the time is over, is saved and closed</td><td class={'ok' if good else 'bad'}>"
                    f"{'went well' if good else 'went wrong'}</td><td>{lo.get('deaths') or ''}</td><td class=small>{e(played)}; {e(str(lo.get('why') or ''))}</td></tr>")
    else:
        rows.append("<tr><td>A fort plays on by itself until the time is over, is saved and closed</td><td class=dim>not played yet</td><td></td><td></td></tr>")
    notes = [str(x) for x in [st.get("harm"), *(st.get("trouble") or []), *((lo or {}).get("trouble") or []), *((lo or {}).get("alerts") or [])] if x]
    todo = {"well": "Write <b>rehearsal done</b> to Claude. The next step is a real night.",
            "wrong": "Write <b>rehearsal done</b> to Claude. Claude reads the details and mends them. Don't start a real night yet.",
            "open": "Double-click <b>Rehearse the night</b> again when the PC is free. It goes on where it stopped."}[how]
    return f"""<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content="width=device-width"><title>The night's rehearsal</title>
<style>body{{font:17px/1.5 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#222;background:#fff}}
h1{{font-size:1.6rem}}.box{{border-left:.4rem solid #999;padding:.6rem 1rem;background:#f4f4f4}}.box.well{{border-color:#2a7d3f}}.box.wrong{{border-color:#b3261e}}
table{{border-collapse:collapse;width:100%}}td,th{{text-align:left;vertical-align:top;padding:.45rem .6rem;border-bottom:1px solid #ddd}}
.ok{{color:#2a7d3f}}.bad{{color:#b3261e;font-weight:600}}.dim{{color:#777}}.small{{font-size:.8rem;color:#666}}
@media(prefers-color-scheme:dark){{body{{color:#ddd;background:#1b1b1b}}.box{{background:#262626}}td,th{{border-color:#3a3a3a}}.ok{{color:#7fd093}}.bad{{color:#ff9a91}}.small,.dim{{color:#999}}}}</style>
<h1>The night's rehearsal</h1><p class="box {how}"><b>{e(head)}</b><br>{todo}</p>
<table><tr><th>What was tried</th><th>Result</th><th>Dead</th><th>Details, for Claude</th></tr>{''.join(rows)}</table>
{'<h2>Notes</h2><ul>' + ''.join(f'<li>{e(x[:300])}</li>' for x in notes[:12]) + '</ul>' if notes else ''}
<p class=small>Begun {e(st['begun'].replace('T', ' '))}, started {st['starts']} time(s), {st['used']:g} of {st['minutes']:g} minutes played. Only copies were played; your forts were not touched.
Folders: {e(', '.join(st['nights']) or 'none')}.</p></html>
"""


def main(argv=None, p=None, look=None, runner=run) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--new", action="store_true")
    ap.add_argument("--no-open", action="store_true", help="don't open the page at the end")
    ap.add_argument("--minutes", type=float, default=MINUTES)
    ap.add_argument("--dangers", nargs="+", default=["morning"])
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        import scenario_gauntlet
        p = p or places(Path.home() / "Documents", Path("D:/"), work_folder())
        book = p["out"] / "rehearsal.json"
        st = load(book)
        if a.new or not st.get("dangers") or finished(st):
            if not LEAST_MIN <= a.minutes <= 600:
                raise NotStarted(f"--minutes: {LEAST_MIN} to 600")
            st, new = fresh(scenario_gauntlet.checked(a.dangers), a.minutes), True
        else:
            new = False
        way = in_the_way(p, look)
        for w in way:
            say(f"IN THE WAY: {w}")
        if way:
            say("Nothing was started. Clear this away, then double-click again.")
            return 3
        say("Nothing is in the way.")
        say(f"{'It begins' if new else 'It goes on'}: {len(left(st))} danger(s)" + ("" if st.get("long") else ", then a fort that plays on by itself")
            + f", about {st['minutes'] - st['used']:.0f} minutes and some for the start and the end.")
        if a.check:
            return 4
        if new and (p["out"] / "state" / "night.json").is_file() and load(p["out"] / "state" / "night.json").get("phase") == "running":
            say("(What an older try left open is cleared up first.)")
            old = p["out"] / "state" / "night.json"
            keep(old, {**load(old), "stopping": "a new rehearsal begins"})
            runner([sys.executable, "-u", str(ROOT / "tools" / "night_queue.py"), "resume"],
                   {**os.environ, "DFAI_NIGHT_STATE": str(p["out"] / "state" / "night.json")}, None)
        n = put_code(p["slot"])
        say(f"{n} file(s) of the test folder's code brought up to date.")
        if "way_back" in left(st) and p.get("older"):
            say(make_older(p))
        st = play(p, st, runner)
        f = p["out"] / PAGE
        f.write_text(page(st), encoding="utf-8")
        how, head = judged(st)
        say(head)
        say(f"The page to read: {f}")
        if os.name == "nt" and not a.no_open:
            os.startfile(f)  # noqa: S606
        return {"well": 0, "wrong": 1, "open": 2}[how]
    except NotStarted as e:
        say(f"Not started: {e}")
    except KeyboardInterrupt:
        say("Stopped by hand. Double-click again to go on.")
        return 2
    except Exception as e:  # noqa: BLE001  (whatever it is: the window has to say it)
        say(f"Broke off: {type(e).__name__}: {e}. Send this line to Claude.")
    return 3


if __name__ == "__main__":
    sys.exit(main())
