#!/usr/bin/env python3
"""How fast can one fort run? Ticks a second, the AI's share and the game's memory
at speed caps 100, 200, 300 and 500, in about 15 minutes.

    python brain/scenario.py prepare --name "AI Run speed"     (a marked copy; load it in DF)
    python tools/measure_speed.py                              (the keeper stopped)
    python tools/measure_speed.py --caps 100,300 --seconds 120
    python tools/measure_speed.py --wait 900 --label beside3 --out D:/night/speed-b.json   (a night queue's job)
    python tools/measure_speed.py --compare alone.json beside3.json        (no game: the rows side by side)

As a job it asks nothing: --wait gives the game and the copy so many seconds to come up, a
spoiled row is measured once more (--again), and it ends 0 (done), 1 (stopped or nothing done:
`stopped` in the file says why) or 2 (a bad argument). --out holds the whole result from the
first second on, `done` last; `verdict` names the fastest cap that was safe, or why none is.

It plays the fort as the autopilot does (a report and a plan each game day), so it
runs ONLY on a test copy: marked by `scenario.py prepare` and named as a test ("AI
Run ...", or with the word "test"); there is no way round that. The game is asked
for the copy's mark again before every change and every cycle: another save loaded
in the middle stops it, untouched. DF's autosave is off until DF is restarted. It takes the folder's lock, so not beside a keeper. Each cap's row is
written at once to <logs>/speed/<time>-<save>.json; Ctrl-C keeps the rows so far.
At the end DF's own cap is back and the game is paused.

A row is marked `spoiled` when a danger lowered the cap in the middle, when DF's
cap was not the one asked for, or when the game stood still for over a tenth of it:
don't compare such a row. Read `ticks_per_s` against `cap`: well under it, the PC
is the limit there, not the cap. Measure one fort alone first, then again with the
other five running: that second number decides the setting ("game_speed_cap" in
config.json). Caps differ in game time measured, so the fort grows older through
the run: the first cap is measured again at the end (`again`), and a large gap
between the two says the fort changed more than the cap did.
"""

from __future__ import annotations

import argparse
import math
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))

CAPS = (100, 200, 300, 500)
SECONDS = 170.0           # a cap: five rows and their settling are about 15 minutes
SETTLE_S = 10.0           # after a change of the cap, before measuring
STILL_S = 5.0             # the date unmoved this long: the time after it counts as standing still
SPOILED_STILL = 0.10
LOOK_DAYS_MAX = 2.5       # game_speed.PACE_DAYS_MAX: more game days between two looks is too fast
WORTH = 1.05              # a higher cap is worth it from this much more speed
FREE_MB_MIN = 1500        # memory the PC must have left


def say(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def game_mb(exe: str | None, run=None) -> float | None:
    """The memory (working set, MB) of this folder's own game, or None."""
    if not exe or (os.name != "nt" and run is None):
        return None
    try:
        r = (run or subprocess.run)(
            ["powershell", "-NoProfile", "-Command",
             "Get-Process -Name 'Dwarf Fortress' -ErrorAction SilentlyContinue | "
             "ForEach-Object { \"$($_.WorkingSet64)|$($_.Path)\" }"],
            capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    want = os.path.normcase(os.path.normpath(exe))
    for ln in (getattr(r, "stdout", "") or "").splitlines():
        size, _, path = ln.strip().partition("|")
        if size.isdigit() and path and os.path.normcase(os.path.normpath(path)) == want:
            return round(int(size) / 1048576, 1)
    return None


def pc_facts(run=None) -> dict:
    """{"games": how many Dwarf Fortress run, "free_mb": the PC's free memory}, {} when not known."""
    if os.name != "nt" and run is None:
        return {}
    try:
        r = (run or subprocess.run)(
            ["powershell", "-NoProfile", "-Command",
             "\"$(@(Get-Process -Name 'Dwarf Fortress' -ErrorAction SilentlyContinue).Count)|"
             "$((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory)\""],
            capture_output=True, text=True, timeout=30)
        n, _, kb = (getattr(r, "stdout", "") or "").strip().partition("|")
        return {"games": int(n), "free_mb": round(int(kb) / 1024)}
    except (OSError, ValueError, subprocess.SubprocessError):
        return {}


def verdict(rows: list) -> dict:
    """The fastest cap that is safe by the rows: each step up unspoiled, never more than LOOK_DAYS_MAX game
    days between two looks, memory left, and at least WORTH times the speed of the one below."""
    good = {r["cap"]: r for r in rows if not r.get("again") and isinstance(r.get("cap"), int)}
    last = next((r for r in rows if r.get("again") and not r.get("error") and not r.get("spoiled")), None)
    first = next((r for r in rows if last and r.get("cap") == last.get("cap") and not r.get("again") and not r.get("error")
                  and not r.get("spoiled")), None)
    out = {"cap": None, "why": "no row that counts"}
    if first and last and first["ticks_per_s"]:
        out["noise"] = round(abs(last["ticks_per_s"] / first["ticks_per_s"] - 1), 3)     # the same cap, measured twice
    best = None
    for cap in sorted(good):
        r = good[cap]
        looks, free = r.get("days_between_looks"), r.get("free_mb")
        most = r.get("days_between_looks_most", looks)
        if r.get("error") or r.get("spoiled"):
            why = f"not measured ({str(r.get('error') or r.get('spoiled'))[:80]})"
        elif not isinstance(looks, (int, float)):
            why = "too few looks to judge it by"
        elif not isinstance(most, (int, float)) or max(looks, most) > LOOK_DAYS_MAX:
            why = f"{most} game days between two looks"
        elif not isinstance(free, (int, float)):
            why = "the PC's free memory could not be read"
        elif free < FREE_MB_MIN:
            why = f"only {free} MB of memory left on the PC"
        elif best and r["ticks_per_s"] < best["ticks_per_s"] * max(WORTH, 1 + out.get("noise", 0)):
            why = f"{r['ticks_per_s']} ticks/s, no more than at {best['cap']}"
        else:
            best = r
            out.update(cap=cap, why="the highest measured")
            continue
        if best:
            out["why"] = f"{cap}: {why}"
        else:
            out["why"] = f"even {cap}: {why}"
        break
    return out


def compare(docs: list) -> str:
    """Several results side by side: a line a cap."""
    out = ["cap  " + "".join(f"{str(d.get('label') or d.get('save_dir'))[:26]:>28}" for d in docs)]
    caps = sorted({r.get("cap") for d in docs for r in d.get("rows") or [] if r.get("cap")})
    for c in caps:
        cells = []
        for d in docs:
            r = next((r for r in d.get("rows") or [] if r.get("cap") == c and not r.get("again")), None)
            cells.append("-" if r is None else "error" if r.get("error") else
                         f"{r['ticks_per_s']} t/s AI {r['ai_share']:.0%}{' SPOILED' if r.get('spoiled') else ''}")
        out.append(f"{c:<5}" + "".join(f"{x:>28}" for x in cells))
    out.append("best " + "".join(f"{str((d.get('verdict') or {}).get('cap')):>28}" for d in docs))
    return "\n".join(out)


class NotTheCopy(RuntimeError):
    """The save loaded now is not the marked copy this run began on."""


def marked_copy(bridge, state: dict) -> str | None:
    """The copy's run id when the loaded save is a marked test copy with a test's
    name, else None. A copy just prepared gets its mark now; no other save ever does."""
    import scenario_mark
    from scenario import looks_like_test
    fort = state.get("fort") if isinstance(state.get("fort"), dict) else {}
    if not looks_like_test(str(fort.get("save_dir") or "")):
        return None
    if not fort.get("run_id"):
        scenario_mark.mark(bridge, state, say)
    rid = fort.get("run_id")
    return rid if isinstance(rid, str) and rid else None


class Measure:
    def __init__(self, bridge, overseer, run_id, exe=None, clock=time.monotonic, sleep=time.sleep, memory=game_mb,
                 pc=pc_facts):
        self.bridge, self.ov, self.run_id, self.exe = bridge, overseer, run_id, exe
        self.clock, self.sleep, self.memory = clock, sleep, memory
        self.last_plan, self.pc = None, pc

    def ask(self, op: str) -> dict:
        """lua/ai-feat-scenario.lua: it acts on nothing but a save with this run's mark."""
        r = self.bridge.df.run_json("ai-feat-scenario", json.dumps({"op": op, "run": self.run_id}))
        return r if isinstance(r, dict) else {}

    def check(self) -> None:
        r = self.ask("check")
        if not self.run_id or r.get("mark") != self.run_id or r.get("refused"):
            raise NotTheCopy(f"the save loaded is not the copy (mark {r.get('mark')}, not {self.run_id})")

    def act(self, action: dict) -> dict:
        self.check()
        return self.bridge.act(action)

    def set_cap(self, cap: int) -> dict:
        """Asked with `low` at the default, so a danger still lowers it by itself."""
        import game_speed
        try:
            r = self.act({"type": "game_speed", "cap": cap, "low": min(cap, game_speed.DANGER_CAP),
                          "sealed": game_speed.LAST["sealed"]})
            if r.get("ok") and cap > game_speed.DANGER_CAP and r.get("watching") is not True:
                r = {"ok": False, "error": "the game's danger watcher did not start"}
        except NotTheCopy:
            raise
        except Exception as e:  # noqa: BLE001
            r = {"ok": False, "error": str(e)}
        return r if isinstance(r, dict) else {"ok": False, "error": "no answer"}

    def _cycle(self, st: dict) -> None:
        self.check()
        # (0.110, 2.7) the reports as the overseer's loop has them: every second calm day a day report
        import report_keep
        from util import date_tick
        kept = getattr(self.ov, "LAST_FULL", None)
        tier = report_keep.day_tier(kept, date_tick(st.get("date"))) if isinstance(kept, dict) else "daily"
        self.ov.one_cycle(self.bridge, True, None,
                          {"halted": False, "decisions": st.get("decisions") or {}, "unattended": True},
                          mode_override="autopilot", tier=tier)

    def run(self, seconds: float) -> dict:
        """The fort played for `seconds` real seconds; what passed in them."""
        import bridge as bridge_mod
        import game_speed
        from util import date_tick
        t0, ms0 = self.clock(), bridge_mod.CALL_MS["ms"]
        first = last = None
        moved, still, fps, cycles, dangers, cap_seen, looks = t0, 0.0, [], 0, [], set(), []
        while True:
            now = self.clock()
            st = self.bridge.status()
            if not st.get("in_fort"):
                raise RuntimeError("the fort is gone")
            if st.get("halted") is True:
                raise RuntimeError("the AI was halted in the game")
            tick = date_tick(st.get("date"))
            if first is None:
                first = last = tick
            if tick < last:
                raise NotTheCopy("the game's date went back: another save was loaded")
            if tick != last:
                last, moved = tick, now
            elif now - moved >= STILL_S:
                still += now - moved
                moved = now
                if not st.get("saving"):
                    self.act({"type": "unpause", "unstick": True})     # a popup, or DF paused itself
            if isinstance(st.get("fps"), (int, float)):
                fps.append(st["fps"])
            if now - t0 >= seconds:
                break
            if self.last_plan is None or tick - self.last_plan >= 1200 or tick < self.last_plan:
                self.last_plan = tick
                looks.append(tick)
                self._cycle(st)
                cycles += 1
                if game_speed.LAST["cap"] is not None:
                    cap_seen.add(round(game_speed.LAST["cap"]))
                if game_speed.LAST["why"] and game_speed.LAST["why"] not in dangers:
                    dangers.append(game_speed.LAST["why"])
            self.sleep(game_speed.poll_seconds(2.0, st))
        wall = self.clock() - t0
        ticks, ms = max(0, last - first), bridge_mod.CALL_MS["ms"] - ms0
        fps.sort()
        days = ticks / 1200
        gaps = sorted((b - a) / 1200 for a, b in zip(looks, looks[1:]))
        return {"seconds": round(wall, 1), "ticks": ticks, "ticks_per_s": round(ticks / wall, 1),
                "game_days_per_hour": round(days * 3600 / wall, 1),
                "fps_median": fps[len(fps) // 2] if fps else None, "fps_low": fps[len(fps) // 10] if fps else None,
                "ai_ms_per_day": round(ms / days, 1) if days else None, "ai_share": round(ms / (wall * 1000), 3),
                "cycles": cycles, "looks_a_day": round(cycles / days, 2) if days else None,
                "days_between_looks": round(gaps[len(gaps) // 2], 2) if gaps else None,
                "days_between_looks_most": round(gaps[-1], 2) if gaps else None, "still_s": round(still, 1), "caps_seen": sorted(cap_seen), "dangers": dangers[:5],
                "pop": game_speed.LAST["pop"]}

    def row(self, cap: int, seconds: float, again: bool = False) -> dict:
        r = self.set_cap(cap)
        base = {"cap": cap, **({"again": True} if again else {})}
        if not r.get("ok"):
            return {**base, "error": str(r.get("error"))[:200]}
        self.run(SETTLE_S)
        mb = self.memory(self.exe)
        out = {**base, **self.run(seconds), "game_mb_before": mb, "game_mb": self.memory(self.exe), **self.pc()}
        why = []
        if any(abs(c - cap) > 0.5 for c in out["caps_seen"]):
            why.append("the cap changed in the middle")
        if out["still_s"] > SPOILED_STILL * out["seconds"]:
            why.append("the game stood still")
        if out["dangers"] and cap > 100:
            why.append("a danger: " + out["dangers"][0])
        out["spoiled"] = "; ".join(why) or None
        return out


def measure(m: Measure, caps, seconds: float, head: dict, path: Path, retries: int = 0) -> dict:
    """Every cap's row, the first again at the end; written after each. retries: a spoiled row
    is measured this many times more (the spoiled ones are kept under `spoiled_rows`)."""
    from dfhack import write_atomic
    doc = {**head, "seconds_a_cap": seconds, "rows": []}
    path.parent.mkdir(parents=True, exist_ok=True)

    def keep():
        write_atomic(path, json.dumps(doc, indent=1, ensure_ascii=False))
    keep()
    try:
        plan = [(c, False) for c in caps] + ([(caps[0], True)] if len(caps) > 1 else [])
        for cap, again in plan:
            say(f"Cap {cap}{' again' if again else ''}: {seconds:.0f} s...")
            row = m.row(cap, seconds, again)
            for _ in range(retries):
                if not (row.get("spoiled") or row.get("error")):
                    break
                doc.setdefault("spoiled_rows", []).append(row)
                say(f"  spoiled ({row.get('spoiled') or row.get('error')}): once more")
                row = m.row(cap, seconds, again)
            doc["rows"].append(row)
            doc["verdict"] = verdict(doc["rows"])
            keep()
            say("  " + (row.get("error") or f"{row['ticks_per_s']} ticks/s, AI {row['ai_share']:.0%} of the time, "
                        f"{row['days_between_looks']} days between looks, game memory {row['game_mb']} MB" + (f"; SPOILED ({row['spoiled']})" if row["spoiled"] else "")))
        doc["done"] = True
    except KeyboardInterrupt:
        doc["stopped"] = "by hand"
    except Exception as e:  # noqa: BLE001  (the rows so far are worth keeping)
        doc["stopped"] = f"{type(e).__name__}: {str(e)[:200]}"
    finally:
        try:
            # (another save loaded: the game's own part gave DF's cap back as the copy was left)
            doc["cap_restored"] = m.act({"type": "game_speed", "restore": True}).get("ok") is True
            m.check()
            m.bridge.pause()
        except Exception as e:  # noqa: BLE001
            doc.setdefault("cap_restored", f"no: {str(e)[:160]}")
        keep()
    return doc


def ready(bridge_of, wait_s: float, clock=time.monotonic, sleep=time.sleep):
    """(bridge, its version, status) once a fort is loaded and answers, or (None, why, None)."""
    from bridge import BridgeError
    from dfhack import DFHackError
    end, why = clock() + max(0.0, wait_s), ""
    while True:
        try:
            b = bridge_of()
            info, st = b.handshake(), b.status()
            if st.get("in_fort"):
                return b, info, st
            why = "Load the test copy first."
        except (DFHackError, BridgeError) as e:
            why = f"The game doesn't answer: {e}"
        if clock() >= end:
            return None, why, None
        sleep(5.0)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Measure one marked test copy at several speed caps.")
    ap.add_argument("--caps", default=",".join(map(str, CAPS)))
    ap.add_argument("--seconds", type=float, default=SECONDS, help="real seconds a cap")
    ap.add_argument("--wait", type=float, default=0.0, help="seconds to wait for the game and the copy to be loaded")
    ap.add_argument("--again", type=int, default=1, help="how often a spoiled cap is measured once more")
    ap.add_argument("--label", default="", help="what this run is, in the result (alone, beside3...)")
    ap.add_argument("--out", type=Path, help="write the result here instead of <logs>/speed")
    ap.add_argument("--compare", nargs="+", type=Path, metavar="JSON", help="print these results side by side; no game")
    args = ap.parse_args(argv)
    if args.compare:
        try:
            say("\n" + compare([json.loads(p.read_text(encoding="utf-8")) for p in args.compare]))
        except (OSError, ValueError) as e:
            say(f"Not read: {e}")
            return 2
        return 0

    def nothing(why: str) -> int:
        """Said, and in --out for the queue."""
        say(why)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(json.dumps({"label": args.label, "rows": [], "stopped": why}, indent=1), encoding="utf-8")
        return 1
    import game_speed
    try:
        caps = [int(c) for c in args.caps.split(",") if c.strip()]
    except ValueError:
        caps = []
    if not caps or any(not game_speed.CAP_MIN <= c <= game_speed.CAP_MAX for c in caps) or not math.isfinite(args.seconds) \
            or args.seconds < 30:
        say(f"--caps: numbers from {game_speed.CAP_MIN} to {game_speed.CAP_MAX}; --seconds: 30 at least.")
        return 2
    import overseer
    from bridge import LOG_DIR, Bridge
    from dfhack import DFHackError, read_config
    from util import folder_lock
    lock = folder_lock(LOG_DIR)
    if lock is None:
        return nothing("A keeper or an autopilot is running for this folder: stop it first.")
    try:
        bridge, info, st = ready(Bridge, args.wait)
        if bridge is None:
            return nothing(info)
        if st.get("halted") is True:
            return nothing("The AI is halted (Ctrl-Shift-H): resume it first.")
        state = bridge.state(include_units=False)
        rid = marked_copy(bridge, state)
        fort = state.get("fort") or {}
        if rid is None:
            return nothing(f'The loaded save "{fort.get("save_dir")}" is not a marked test copy: nothing done. Make one with '
                'python brain/scenario.py prepare --name "AI Run speed", load it, and start this again.')
        exe = read_config().get("df_launch")
        m = Measure(bridge, overseer, rid, exe if isinstance(exe, str) else None)
        try:
            m.check()
            guard = m.ask("guard")
            if guard.get("ok") is not True:
                raise NotTheCopy(f"DF's autosave could not be turned off ({guard.get('error')})")
        except (NotTheCopy, DFHackError) as e:
            return nothing(f"Nothing done: {e}.")
        overseer.UNATTENDED = True
        m.act({"type": "quiet_announcements"})
        game_speed.note_report(state)
        name = "".join(c if c.isalnum() or c in "-_" else "-" for c in str(fort.get("save_dir")))
        path = args.out or LOG_DIR / "speed" / f"{datetime.now():%Y%m%d-%H%M%S}-{name}.json"
        head = {"made": datetime.now().isoformat(timespec="seconds"), "save_dir": fort.get("save_dir"), "run_id": rid, "label": args.label,
                "bridge_version": info.get("bridge_version"), "date": state.get("date"),
                "own_cap": game_speed.LAST["cap"]}
        m.act({"type": "unpause"})
        doc = measure(m, caps, args.seconds, head, path, max(0, args.again))
        v = doc.get("verdict") or {}
        say(f"The fastest safe cap: {v.get('cap')} ({v.get('why')}).")
        say(f"Written: {path}" + (f" (stopped: {doc['stopped']})" if doc.get("stopped") else ""))
        return 0 if doc.get("done") else 1
    finally:
        lock.close()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    sys.exit(main())
