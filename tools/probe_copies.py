r"""(0.110) The read-only probes (tools/probes/*.lua) on copies of the forts: one start, no keeper, no overseer.

    python tools\probe_copies.py                      forts A and B, one game after the other
    python tools\probe_copies.py --forts B            only these
    python tools\probe_copies.py --check              what it would do and what is in the way; changes nothing
    python tools\probe_copies.py --dry-run            the whole thing over a made-up game (Linux only)
    "tools\launch\Run the probes.bat"                 the same by a double-click

For each fort: its newest whole save copied under a name of its own ("AI Run probes ..."), its game started, the
copy loaded and kept paused, each probe asked; then half a game day played and two probes asked again; the game
closed without saving, the copy deleted. Answers and summary.md go to <log folder>\Work\probes-<date>\.

It is the bench's own run (brain/scenario_bench.py Slot: the locks, the one game, the copy and its mark), in a
test slot (brain/scenario_slot.py) made for the run: a copy of this code beside the answers. The game is pointed
at that copy's lua in its memory alone, so the version installed in the fort doesn't matter and isn't changed;
the probes themselves need nothing but DFHack.

A fort's saves: the source is only read. Its autosaves stay where they are (unlike in a night's long run, where
they are moved aside: a fort with 0.109 installed has no keeper that would put them back after a power cut);
they are copied first, DF's autosave is switched off in that game's memory before time passes, and afterwards
they and last-fort.json are compared, and put back should anything have changed.

Exit code: 0 every probe answered, 1 not all, 2 something is in the way, 3 wrong use.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "brain"))
sys.path.insert(0, str(HERE))

ROUND_1 = ("cavern_way", "probe-encrust", "probe-refused-heaps", "probe-rot-haul", "stores-shops", "stores-trousers",
           "soldier-work")
ROUND_2 = ("probe-rot-haul", "cavern_way")
HALF_DAY = 600               # ticks
DAY, YEAR = 1200, 403200
PROBE_S = 300                # one probe's answer within this
HALF_S = 900                 # the half day within this
UNPAUSES = 30                # DF pauses itself for news: so often the time goes on again
POLL_S = 1.0
FORT_MIN = (5, 20)           # real minutes a fort (an estimate: no run was measured yet)

# In the game, through DFHack's `lua` command: one line each, no double quotes (a Windows command line)
NOW = ("local g = df.global print(require('json').encode({probes = 'now', year = g.cur_year, tick = g.cur_year_tick, paused = g.pause_state, "
       "site = g.plotinfo.site_id, save = g.world.cur_savegame.save_dir}, {pretty = false}))")
PAUSE = "df.global.pause_state = true print(require('json').encode({probes = 'pause', ok = true}, {pretty = false}))"
# popups taken off as the bridge's unpause does; with ticks: paused again by the game's own clock after so many
GO = " ".join("""
local n, id = tonumber((...)), true
local list = df.global.world.status.popups
while #list > 0 do local p = list[#list - 1] list:erase(#list - 1) pcall(function() p:delete() end) end
if n > 0 then id = dfhack.timeout(n, 'ticks', function() df.global.pause_state = true end) end
if id then df.global.pause_state = false end
print(require('json').encode({probes = 'go', ok = id and true or false}, {pretty = false}))
""".split())


def say(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


def write_json(path: Path, data) -> None:
    from dfhack import write_atomic
    write_atomic(Path(path), json.dumps(data, indent=1, ensure_ascii=False))


def load_json(path: Path) -> dict:
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


# --- what the PC looks like ------------------------------------------------------------------------

class Look:
    """What is asked of the PC before anything starts (tests give their own)."""

    def rows(self):
        import night_queue
        return night_queue.processes()

    def memory(self) -> float | None:
        import night_queue
        return night_queue.free_memory_gb()

    def free(self, p: Path) -> float | None:
        import night_guard
        return night_guard.free_gb(p)

    def recording(self) -> bool | None:
        """Is OBS up? None: it can't be told."""
        if os.name != "nt":
            return False
        try:
            r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq obs64.exe", "/FO", "CSV", "/NH"], capture_output=True, text=True,
                               errors="replace", timeout=60)
        except (OSError, subprocess.SubprocessError):
            return None
        return None if r.returncode else "obs64.exe" in r.stdout.lower()


def work_folder() -> Path | None:
    """<log folder>\\Work: this checkout's own parent there, else the one in Documents."""
    if ROOT.parent.name.lower() == "work":
        return ROOT.parent
    p = Path.home() / "Documents" / "Claude Project Creation Logs" / "Dorf AI Overseer" / "Work"
    return p if p.is_dir() else None


def fort_folder(docs: Path, letter: str) -> Path:
    return docs / ("DF-AI" if letter == "A" else f"DF-AI-{letter}")


def newest_save(fort: Path, game: Path) -> tuple[Path, list[str]]:
    """The fort's newest whole save, chosen as its keeper's reviver would, and the damaged ones passed over. ValueError."""
    import revive
    from util import same_path
    f = fort / "logs" / "last-fort.json"
    d = load_json(f)
    if not d.get("save_dir") or not same_path(d.get("df_path"), game):
        raise ValueError(f"{f} doesn't say which save of {game} is this fort's")
    was, revive.LAST_FORT = revive.LAST_FORT, f
    try:
        names, _world = revive.load_candidates()
        damaged = [f"{n}: {why}" for n, why in revive.LAST_DAMAGED]
    finally:
        revive.LAST_FORT = was
    names = [n for n in names if (game / "save" / n / "world.sav").is_file()]
    if not names:
        raise ValueError(f"no whole save of this fort in {game / 'save'}")
    return game / "save" / names[0], damaged


def lock_held(folder: Path) -> bool:
    """A keeper or a run at work there? Nothing is made where no lock file lies."""
    from util import LOCK_NAME, folder_lock
    if not (folder / LOCK_NAME).is_file():
        return False
    lock = folder_lock(folder)
    if lock is None:
        return True
    lock.close()
    return False


def plan_fort(letter: str, docs: Path) -> dict:
    """What is known of one fort: {"fort", "folder", "game", "source", "mb", "trouble": [...]}."""
    import night_saves
    import scenario_clean
    import scenario_slot
    folder = fort_folder(docs, letter)
    out: dict = {"fort": letter, "folder": str(folder), "trouble": []}
    exe = load_json(folder / "config.json").get("df_launch")
    if not isinstance(exe, str) or not exe.lower().endswith(".exe"):
        out["trouble"].append(f"{folder / 'config.json'} names no game (df_launch)")
        return out
    game = Path(exe).parent
    out["game"] = str(game)
    with tempfile.TemporaryDirectory(prefix="probes-") as t:             # the test slot's own rules, tried on an empty folder
        why = scenario_slot.make(folder, t)
    if why:
        out["trouble"].append(why)
    if night_saves.pending(game):
        out["trouble"].append(f"a night broke off: this fort's autosaves still lie in {game / night_saves.ASIDE}; start its keeper once, or "
                              "`night_queue.py resume`, before anything else")
    if lock_held(folder / "logs"):
        out["trouble"].append(f"its keeper (or a run) is at work in {folder}")
    try:
        src, damaged = newest_save(folder, game)
        from backup import save_mtime
        out.update(source=str(src), saved=f"{datetime.fromtimestamp(save_mtime(src)):%Y-%m-%d %H:%M}", damaged=damaged,
                   mb=round(scenario_clean.size(src) / 1e6),
                   autosaves_mb=round(sum(scenario_clean.size(p) for p in (game / "save").glob("autosave*")) / 1e6))
    except (ValueError, OSError) as e:
        out["trouble"].append(str(e))
    return out


def in_the_way(plans: list[dict], out: Path, look: Look, even_if_recording: bool = False) -> list[str]:
    import night_queue as Q
    rows = look.rows()
    way = Q.busy(rows)
    way += [f"another run of the probes is at work (process {pid})" for pid, name, line in rows or []
            if name.lower().startswith("py") and "probe_copies.py" in line and " _one " in line]
    if not even_if_recording:
        rec = look.recording()
        if rec is not False:
            way.append("OBS is open (obs64.exe): a game beside it would spoil a recording. Close OBS, or add --even-if-recording" if rec
                       else "whether OBS records can't be told (--even-if-recording goes on all the same)")
    gb = look.memory()
    need = Q.MEMORY_GB + Q.RESERVE_GB
    if gb is None or gb < need:
        way.append("the free memory can't be told" if gb is None else f"{gb:.1f} GB of memory free; a game needs {need:g} (close programs)")
    disks: dict[str, list] = {}
    for p in plans:
        for where, mb in ((p.get("game"), p.get("mb", 0)), (out, p.get("autosaves_mb", 0))):
            if where:
                d = disks.setdefault(Path(where).anchor, [Path(where), 0])
                d[1] = max(d[1], 0) + mb / 1000
    for place, more in disks.values():
        gb = look.free(place)
        if gb is not None and gb < Q.FREE_GB + more:
            way.append(f"only {gb:.1f} GB free on {place.anchor}; {Q.FREE_GB + more:.0f} are wanted")
    return way + [f"fort {p['fort']}: {t}" for p in plans for t in p["trouble"]]


# --- one fort (a process of its own, out of the copy of the code made for it) -----------------------

def slot_class():
    import scenario_bench as SB
    import scenario_clean
    import scenario_slot

    class Copy(SB.Slot):
        """The bench's slot, with nothing staged and nobody at the keyboard."""

        def __init__(self, job: dict):
            super().__init__(ROOT, job["game"], job["source"], "probes")
            self.job, self.out = job, Path(job["out"])
            self.last_fort = Path(job["folder"]) / "logs" / "last-fort.json"
            self.last_before = None
            self.root = None

        def make_copy(self) -> None:
            if self.last_fort.is_file():
                st = self.last_fort.stat()
                self.last_before = (self.last_fort.read_bytes(), st.st_atime_ns, st.st_mtime_ns)
            self.here_before = {p.name for p in (self.game / "save").glob("autosave*")}
            super().make_copy()

        def lua(self, code: str, *args: str) -> dict:
            return self.bridge.df.run_json("lua", code, *args, timeout=60)

        def ready(self) -> None:
            """The right copy, the right fort, this code's lua; paused. Nothing is written into the fort yet."""
            from expected_bridge import EXPECTED_BRIDGE_VERSION as want
            from util import same_path
            self.ours()
            self.own_lua(scenario_slot.check)
            c = self.ask("check")
            if c.get("version") != want:
                raise SB.Void(f"ai-feat-scenario.lua is {c.get('version')}, this code expects {want}")
            now = self.lua(NOW)
            if c.get("save_dir") != self.copy.name or now.get("save") not in (None, self.copy.name):
                raise SB.Void(f"the fort loaded is '{c.get('save_dir')}', not the copy")
            if not same_path(c.get("df_path"), self.game):
                raise SB.Void(f"the game answering runs from {c.get('df_path')}, not {self.game}")
            site = str(load_json(self.last_fort).get("fort") or "").rpartition("#")[2]
            if site and str(now.get("site")) != site:
                raise SB.Void(f"the save holds another fort (site {now.get('site')}, this one's is {site}): nothing is asked of it")
            if now.get("paused") is not True:
                self.lua(PAUSE)
                self.info["paused_by_hand"] = True
            self.has_mark = bool(c.get("site_mark"))

        def guard(self) -> None:
            """Before time passes: the copy's mark, and DF's own autosave off (it writes over "autosave N")."""
            if not self.has_mark:
                self.bridge.act({"type": "mark_run", "run_id": self.run_id})
            g = self.ask("guard")
            if g.get("ok") is not True:
                raise SB.Void(f"DF's autosave could not be turned off: {g.get('error')}")

        def half_day(self, ticks: int = HALF_DAY) -> int:
            """So many ticks played, then paused by the game's own clock. The ticks that passed."""
            self.ours()
            self.guard()
            t0 = date(self.lua(NOW))
            if self.lua(GO, str(ticks)).get("ok") is not True:
                raise SB.Void("the game's clock could not be set: no time passed")
            end, tries = time.monotonic() + HALF_S, 0
            while True:
                time.sleep(POLL_S)
                now = self.lua(NOW)
                gone = date(now) - t0
                if gone >= ticks and now.get("paused") is True:
                    return gone
                if gone >= ticks + 60 or time.monotonic() > end:          # (the timer is lost, or a very slow game)
                    self.lua(PAUSE)
                    return date(self.lua(NOW)) - t0
                if now.get("paused") is True:
                    tries += 1
                    if tries > UNPAUSES:
                        return gone
                    self.lua(GO, "0")

        def saves_after(self) -> None:
            """The bench only looks and tells; here what changed is put back too, from the copies made before."""
            if self.copy is None:
                return
            try:
                super().saves_after()
            except RuntimeError:
                if not self.info.get("autosaves_changed"):
                    raise                                       # (the game still runs: nothing may be moved)
                for name in self.info["autosaves_changed"]:
                    self.put_back(name)
            for name in sorted({p.name for p in self.root.glob("autosave*")} - self.here_before):
                self.away(name)                                 # (one the fort never had: its keeper would load it)
            shutil.rmtree(self.rundir / "keep", ignore_errors=True)
            if self.source is not None:
                self.info["source_untouched"] = SB.stamps(self.source) == self.before
                if not self.info["source_untouched"]:
                    raise RuntimeError(f"THE SOURCE SAVE CHANGED DURING THE RUN: {self.source}")

        def away(self, name: str) -> None:
            import night_saves
            box = self.game / "old-saves" / self.run_id
            box.mkdir(parents=True, exist_ok=True)
            (self.root / name).rename(night_saves._free(box / name))
            self.info.setdefault("moved_to_old_saves", []).append(str(box / name))

        def put_back(self, name: str) -> None:
            import night_saves
            keep, there = self.rundir / "keep" / name, self.root / name
            if there.exists():
                self.away(name)
            shutil.copytree(keep, there)
            if night_saves.total(there) != night_saves.total(keep) or SB.stamps(there) != self.kept[name]:
                raise RuntimeError(f"{there} could not be put back as it was: the copy made before is in {keep}")
            self.info.setdefault("put_back", []).append(name)

        def last_fort_after(self) -> None:
            if self.last_before is None:
                return
            data, a, m = self.last_before
            if not self.last_fort.is_file() or self.last_fort.read_bytes() != data:
                self.last_fort.write_bytes(data)
                self.info["last_fort_put_back"] = True
            if self.last_fort.stat().st_mtime_ns != m:
                os.utime(self.last_fort, ns=(a, m))

        def drop_copy(self) -> None:
            if self.copy is None:
                return
            if self.proc is not None and self.info.get("game_closed") is not True:
                self.info["copy_kept"] = str(self.copy)
                return
            if self.job.get("keep_copy"):
                self.info["copy_kept"] = str(self.copy)
                return
            why = scenario_clean.delete(self.copy, self.game)
            if why:
                self.info["copy_kept"] = str(self.copy)
                raise RuntimeError(f"the copy {self.copy.name} was not deleted: {why} (`scenario_bench.py clean` lists it)")
            self.info["copy_deleted"] = True
    return Copy


def date(now: dict) -> int:
    return int(now["year"]) * YEAR + int(now["tick"])


def ask_probe(s, name: str, tag: str) -> dict:
    """One probe's answer, written to <fort>-<probe>.json; a probe without one costs only itself."""
    f, row = ROOT / "tools" / "probes" / f"{name}.lua", {"probe": name, "file": f"{s.job['fort']}-{tag}.json"}
    began = time.monotonic()
    try:
        d = s.bridge.df.run_json("lua", "-f", str(f).replace("\\", "/"), timeout=PROBE_S)
        write_json(s.out / row["file"], d)
        row["errors"] = d.get("errors") or {}
        row["ok"] = True
    except Exception as e:  # noqa: BLE001
        row.update(ok=False, why=f"{type(e).__name__}: {str(e)[:600]}")
    row["s"] = round(time.monotonic() - began, 1)
    say(f"  {tag}: " + ("answered" if row["ok"] else f"NO ANSWER ({row['why'][:200]})")
        + (f", {len(row['errors'])} of its parts could not be read" if row.get("errors") else ""))
    return row


def one(jobfile: Path) -> int:
    """The whole run on one fort's copy; <fort>-result.json."""
    job = json.loads(Path(jobfile).read_text(encoding="utf-8"))
    signal.signal(signal.SIGINT, signal.default_int_handler)
    stop = Path(job["stop"])

    def listen() -> None:                                       # (the window that started this can only leave a file)
        import _thread
        while not stop.exists():
            time.sleep(1)
        _thread.interrupt_main()
    threading.Thread(target=listen, daemon=True).start()
    import scenario_bench as SB
    s = slot_class()(job)
    res: dict = {"fort": job["fort"], "source": job["source"], "saved": job.get("saved"), "started": datetime.now().isoformat(timespec="seconds"),
                 "outcome": "broke off", "why": "", "probes": [], "trouble": []}
    try:
        for step in (s.prepare, s.launch, s.load, s.ready):
            step()
        say("The copy is loaded and paused. Asking the probes")
        a = s.lua(NOW)
        res["date"] = {"year": a["year"], "day": a["tick"] // DAY + 1}
        for n in ROUND_1:
            res["probes"].append(ask_probe(s, n, n + ("-1" if n in ROUND_2 else "")))
        b = s.lua(NOW)
        res["stood_still"] = date(a) == date(b) and b.get("paused") is True
        try:
            say("Half a game day passes")
            res["ticks_played"] = s.half_day()
            if res["ticks_played"] < HALF_DAY:
                res["trouble"].append(f"the half day: only {res['ticks_played']} ticks passed")
        except Exception as e:  # noqa: BLE001
            res["trouble"].append(f"the half day: {type(e).__name__}: {str(e)[:300]}")
        if res.get("ticks_played"):
            for n in ROUND_2:
                res["probes"].append(ask_probe(s, n, n + "-2"))
        n = sum(1 for p in res["probes"] if p["ok"])
        res["outcome"] = "done" if n == len(ROUND_1) + len(ROUND_2) else "part"
        res["why"] = f"{n} of {len(ROUND_1) + len(ROUND_2)} questions answered"
    except SB.Void as e:
        res["why"] = str(e)
    except KeyboardInterrupt:
        res["why"] = "stopped by hand"
    except Exception as e:  # noqa: BLE001
        import traceback
        res["why"], res["traceback"] = f"{type(e).__name__}: {e}", traceback.format_exc()
    try:
        signal.signal(signal.SIGINT, signal.SIG_IGN)            # nothing breaks into the end
    except ValueError:
        pass
    say(f"Closing the game without saving ({res['why']})")
    for name, step in (("closing the game", s.close), ("the fort's saves", s.saves_after), ("last-fort.json", s.last_fort_after),
                       ("the locks", s.release), ("the copy", s.drop_copy)):
        if name == "the copy" and s.info.get("source_untouched") is not True and s.copy is not None:
            s.info["copy_kept"] = str(s.copy)                   # (the only other copy of a save that changed)
            continue
        try:
            step()
        except Exception as e:  # noqa: BLE001
            res["trouble"].append(f"{name}: {type(e).__name__}: {str(e)[:400]}")
    if s.proc is not None and s.info.get("game_closed") is not True:
        s.info["game_closed"] = False                           # (not known is not closed)
    res.update(ended=datetime.now().isoformat(timespec="seconds"), info=s.info, untouched=s.copy is None or s.info.get("source_untouched") is True
               and set(s.info.get("autosaves_changed") or []) == set(s.info.get("put_back") or []))
    write_json(s.out / f"{job['fort']}-result.json", res)
    summary(s.out)
    say(f"Fort {job['fort']}: {res['outcome']}: {res['why']}" + "".join(f"\n  Trouble: {t}" for t in res["trouble"]))
    return 0 if res["outcome"] == "done" and not res["trouble"] else 1


# --- the summary ------------------------------------------------------------------------------------

def _counts(d, n: int = 6) -> str:
    rows = sorted(d.items(), key=lambda kv: -kv[1])[:n] if isinstance(d, dict) else []
    return ", ".join(f"{k} {v}" for k, v in rows) or "none"


def _map(v) -> dict:
    return v if isinstance(v, dict) else {}                      # (DFHack writes an empty table as [])


def head_encrust(d: dict, _first=None) -> list[str]:
    s = d["set"]
    out = [f"{s['n']} things carry {s['settings']} gem settings by the fort's own hands ({_counts(s['by_gem'])}); {d['others']} settings by strangers.",
           "**Setting gems works.** An order that never counts down is DF's own fault, not the recipe's." if s["n"]
           else "**Nobody of the fort ever set a gem that is still here:** the orders do nothing, or nothing was ever finished."]
    out.append(f"{len(d['orders'])} encrust orders, {len(d['jobs'])} such jobs at {len(d['shops'])} jewellers, {d['setters']} free setters, "
               f"{d['goods']} goods free for it, cut gems: {_counts(d['cut'])}.")
    return out


def head_heaps(d: dict, _first=None) -> list[str]:
    total: dict = {}
    heaps = _map(d["heaps"])
    for h in heaps.values():
        t = total.setdefault(h["trade"], {})
        for k, v in h["why"].items():
            t[k] = t.get(k, 0) + v
    out = [f"{trade}: {_counts(why, 8)}" for trade, why in sorted(total.items())]
    named = [(k, h) for k, h in heaps.items() if any(x in k.upper() for x in ("MAGNETITE", "JASPER"))]
    out += [f"{k}: {h['n']}, {_counts(h['why'], 8)}" for k, h in named]
    free = [k for k, h in heaps.items() if h["why"].get("free")]
    out = out or ["No such stone, ore or gem was found."]
    if isinstance(d.get("refusals"), (dict, list)):          # (0.111) which of the free ones DF really turned down, and when
        said = [(k, w, r) for k in free for w, r in _map(d["refusals"]).items() if r.get("last", 99) <= 14
                and all(x in w.lower() for x in k.lower().replace("(rough)", "").replace("_", " ").split())]
        if said:
            return out + ["**Truly refused though free:** " + "; ".join(f"{k}: {heaps[k]['why']['free']} free, \"{w}\" {r['n']} times, last {r['last']} "
                          "days ago" for k, w, r in said[:8]) + ". See their samples, `orders` and `jobs`."]
        return out + (["No free heap was turned down in the last 14 days: what is \"free\" is only unused."] if free else [])
    return out + ([f"\"free\" (nothing seen bars them, so a refusal has another cause) holds for: {', '.join(free[:12])}."] if free else [])


def head_rot(d: dict, first=None) -> list[str]:
    h, j = d["haulers"], d["job_counts"]
    out = [f"{h['n']} refuse haulers ({h['squad']} soldiers, {h['burrowed']} in burrows), at work on: {_counts(h['by_job'])}.",
           "Dumps: " + ("; ".join(f"{x['id']} {'outside' if x.get('outside') else 'inside'}, active {x.get('active')}, {x['reach']} haulers can walk to it"
                                  for x in d["dumps"]) or "none") + ".",
           f"{d['marks']['n']} things marked, {j['n']} jobs, {j['untaken']} without a hauler, {j['suspended']} suspended. Orders: {_counts2(d['orders'])}."]
    if isinstance(first, dict):
        a, b = set(first.get("ids") or []), set(d.get("ids") or [])
        out.append(f"After the time that passed: {len(a & b)} of the {len(a)} first seen still wait, {len(b - a)} are new.")
    return out


def _counts2(d: dict) -> str:
    return ", ".join(f"{k} {v}" for k, v in d.items())


def head_shops(d: dict, _first=None) -> list[str]:
    return [f"{k}: {x['n']} in workshops (oldest {x['oldest']}), no open pile in reach for {x['no_pile']}, held by shop links {x['linked_only']}, "
            f"flags: {_counts(x['flags'])}; {sum(p['free'] for p in x['piles'])} free tiles in {len(x['piles'])} piles"
            + (f" of {sum(p.get('tiles') or 0 for p in x['piles'])}, {sum(p['group'] == 0 for p in x['piles'])} of them out of reach" if any("tiles" in p for p in x["piles"]) else "")
            + (f"; {x['clothes']} are clothes (for a finished goods pile)" if x.get("clothes") else "")
            + (f"; {_counts(x['types'])}" if x.get("types") else "") + "." for k, x in sorted(d["kinds"].items())] + (
        [f"Hauling jobs: {_counts(d['jobs'])}."] if d.get("jobs") else [])


def head_trousers(d: dict, _first=None) -> list[str]:
    b, t = d["bare"], d["training"]
    out = [f"{b['n']} pieces missing on somebody ({_counts(b['by_piece'])}): {b['soldiers']} on soldiers, {b['civilians']} on civilians."]
    if b["n"]:
        out.append(f"Of the soldiers' {b['soldiers']}: {b['none_given']} were given nothing for that part, {b['given_not_worn']} were given it and don't wear it, "
                   f"{b['replace']} have \"replace clothing\" on." + (" **The uniforms are the cause.**" if b["replace"] and not b["civilians"] and not b["given_not_worn"] else ""))
    states: dict = {}
    for o in t["orders"]:
        states[o["state"]] = states.get(o["state"], 0) + 1
    return out + [f"{t['zones']} training zones; training orders by the animal: {_counts(states)}."]


def head_cavern(d: dict, _first=None) -> list[str]:
    out = [f"{v['about']}? **{v['answer']}.** {v['text']}" for v in d["verdicts"]]
    if d.get("planned"):
        b = d["buildings"]
        out.append(f"{d.get('rock_left')} of {d.get('cells')} tiles still rock; " + ", ".join(
            f"{k}: {'stage %s of %s' % (x.get('stage'), x.get('of')) if x.get('there') else 'not there'}" for k, x in (b.items() if isinstance(b, dict) else ())) + ".")
    else:
        out.append(f"No way is planned: {d.get('refused')}. Rock below the levels: " + "; ".join(
            f"z {x['z']}: {_counts(x['ends'], 2)}" for x in (d.get("levels") or [])[:6]))
    return out


def head_soldiers(d: dict, first=None) -> list[str]:
    out = []
    for q in d.get("squads") or []:
        does = q.get("does") or {}
        work = sum(n for k, n in does.items() if k.startswith("work"))
        idle = q.get("jobless") or []
        orders = ", ".join(f"{o.get('type')} {o.get('min_count')}" for o in q.get("month_orders") or []) or "no order"
        out.append(f"squad {q.get('id')} ({q.get('routine')}, this month {orders}, flasks: {q.get('water')}): {q.get('men')} men, {work} at "
                   f"work, {len(idle)} without a job ({sum(1 for u in idle if u.get('ordered'))} of them on the order, "
                   f"{sum(1 for u in idle if u.get('drill'))} drilling, {sum(1 for u in idle if u.get('burrows'))} in a burrow)")
    jobs = d.get("untaken") or {}
    out.append(f"{sum(jobs.values())} civil jobs nobody has taken: " + ", ".join(f"{k} {n}" for k, n in sorted(jobs.items(), key=lambda x: -x[1])[:6]))
    return out


HEADS = {"probe-encrust": ("Do the gem orders work?", head_encrust), "probe-refused-heaps": ("Why does DF refuse stone, ore and gems that are there?", head_heaps),
         "probe-rot-haul": ("Why does marked rot stay?", head_rot), "stores-shops": ("Why do goods lie in the workshops?", head_shops),
         "stores-trousers": ("Why do citizens go bare?", head_trousers), "cavern_way": ("The cavern way", head_cavern),
         "soldier-work": ("What keeps the soldiers from work?", head_soldiers)}


def headline(name: str, d: dict, first=None) -> list[str]:
    try:
        return HEADS[name][1](d, first)
    except Exception as e:  # noqa: BLE001  (a part the probe could not read: the file tells)
        return [f"No short answer ({type(e).__name__}: {str(e)[:100]}): see the file."]


def summary(out: Path) -> Path:
    """summary.md from what lies in the folder (each fort's end writes it anew)."""
    L = [f"# The probes on copies, {out.name.removeprefix('probes-')}", ""]
    done = [load_json(p) for p in sorted(out.glob("?-result.json"))]
    if not done:
        L.append("No fort has been asked yet.")
    for r in done:
        f, i = r["fort"], r.get("info") or {}
        d = r.get("date")
        L += [f"## Fort {f}: {r['outcome']} ({r['why']})", "",
              f"Copy of `{Path(r['source']).name}`, saved {r.get('saved')}" + (f"; year {d['year']}, day {d['day']}" if d else "") + "."]
        if r.get("untouched"):
            L.append("The fort's own saves and last-fort.json are as they were" + (f" (put back: {', '.join(i['put_back'])})" if i.get("put_back") else "") + ".")
        else:
            L.append("**LOOK AT THE FORT'S SAVES before you play it: not everything is known to be as it was.**")
        if d and r.get("stood_still") is not True:
            L.append("The game did not stand still during the first round.")
        if r.get("ticks_played"):
            L.append(f"{r['ticks_played']} ticks ({r['ticks_played'] / DAY:.1f} days) passed before the second round.")
        L += [f"- **Trouble:** {t}" for t in r.get("trouble") or []]
        if i.get("copy_kept"):
            L.append(f"- The copy is still there: `{i['copy_kept']}`")
        L.append("")
        for p in r.get("probes") or []:
            second = p["file"].endswith("-2.json")
            L.append(f"### {HEADS[p['probe']][0]}{' (second look)' if second else ''}")
            if p["ok"]:
                first = load_json(out / p["file"].replace("-2.json", "-1.json")) if second else None
                L += [f"- {x}" for x in headline(p["probe"], load_json(out / p["file"]), first)]
                L += [f"- Not read, {k}: {e.get('n')} times, first \"{e.get('first')}\"" for k, e in p["errors"].items()]
            else:
                L.append(f"- No answer: {p['why']}")
            L += [f"- All of it: `{p['file']}`", ""]
    (out / "summary.md").write_text("\n".join(L).rstrip() + "\n", encoding="utf-8")
    return out / "summary.md"


# --- all of them -------------------------------------------------------------------------------------

def make_slot(fort: Path, place: Path, code: Path) -> None:
    """A test slot on the fort's game: a copy of this code. ValueError."""
    import scenario_slot
    skip = shutil.ignore_patterns("__pycache__", "*.pyc", "logs")
    (place / "tools").mkdir(parents=True)
    for d in ("brain", "lua"):
        shutil.copytree(code / d, place / d, ignore=skip)
    shutil.copytree(code / "tools" / "probes", place / "tools" / "probes", ignore=skip)
    shutil.copyfile(code / "tools" / "probe_copies.py", place / "tools" / "probe_copies.py")
    why = scenario_slot.make(fort, place)
    if why:
        raise ValueError(why)


def follow(p, log: Path, stop: Path) -> int:
    """Shows the run's log until it ends. Ctrl+C asks it to stop, and waits: it closes its game first."""
    at = 0
    while True:
        try:
            code = p.poll()
            with log.open("rb") as f:
                f.seek(at)
                new = f.read()
            if new:
                at += len(new)
                sys.stdout.write(new.decode("utf-8", "replace"))
                sys.stdout.flush()
            if code is not None:
                return code
            time.sleep(0.3)
        except KeyboardInterrupt:
            say("Stopping: the game is closed first (a minute or two). Closing this window does not hurt either.")
            stop.write_text("stop", encoding="utf-8")


def run(letters: list[str], docs: Path, work: Path, look: Look, *, check: bool = False, even_if_recording: bool = False, keep_copies: bool = False,
        code: Path = ROOT, env: dict | None = None) -> tuple[int, Path | None]:
    plans = [plan_fort(x, docs) for x in letters]
    out = work / f"probes-{datetime.now():%Y%m%d-%H%M%S}"
    say(f"Forts {' and '.join(letters)}, one after the other, about {FORT_MIN[0]} to {FORT_MIN[1]} minutes each (an estimate).")
    for p in plans:
        if p.get("source"):
            say(f"Fort {p['fort']}: a copy of {p['source']} ({p['mb']} MB, saved {p['saved']}), in the game {p['game']}")
        for x in p.get("damaged") or []:
            say(f"  passed over, damaged: {x}")
    say(f"Asked: {', '.join(ROUND_1)}; half a game day later again {' and '.join(ROUND_2)}.")
    say(f"Answers would go to {out}" if check else f"Answers go to {out}")
    way = in_the_way(plans, out, look, even_if_recording)
    for w in way:
        say(f"IN THE WAY: {w}")
    if way or check:
        say("Nothing was started and nothing was changed." if way else "Nothing is in the way. Nothing was changed.")
        return (2 if way else 0), None
    out.mkdir(parents=True)
    bad, stop = 0, out / "stop"
    import night_queue
    night_queue.awake(True)
    try:
        for p in plans:
            if stop.exists():
                bad += 1
                break
            f, slot = p["fort"], out / "work" / p["fort"]
            say(f"--- Fort {f} ---")
            jobfile = out / "work" / f"{f}.json"
            try:
                make_slot(Path(p["folder"]), slot, code)
                write_json(jobfile, {**p, "out": str(out), "stop": str(stop), "keep_copy": keep_copies})
            except (OSError, ValueError) as e:
                say(f"Fort {f} is left out: {e}")
                bad += 1
                continue
            log = out / f"{f}.log"
            e = {**(env if env is not None else os.environ), "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
            for k in ("DFAI_LOG_DIR", "DFHACK_PORT"):
                e.pop(k, None)
            with log.open("ab") as h:                           # a process without this window: closing it doesn't leave a game behind
                child = subprocess.Popen([sys.executable, "-u", str(slot / "tools" / "probe_copies.py"), "_one", str(jobfile)], cwd=str(slot),
                                         stdin=subprocess.DEVNULL, stdout=h, stderr=h, env=e, start_new_session=os.name != "nt",
                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
            bad += follow(child, log, stop) != 0
            r = load_json(out / f"{f}-result.json")
            if not r:
                say(f"Fort {f}: the run died without a result: look at {log}. Its game may still run, its copy may still be there.")
                break
            if (r.get("info") or {}).get("game_closed") is False:
                say(f"Fort {f}: ITS GAME COULD NOT BE CLOSED: close it by hand (don't save). Nothing more is started.")
                break
            if r.get("untouched"):
                shutil.rmtree(slot, ignore_errors=True)         # (the code's copy and the run's own logs; not while it holds a kept autosave)
                jobfile.unlink(missing_ok=True)
    finally:
        night_queue.awake(False)
    try:
        (out / "work").rmdir()
    except OSError:
        pass
    stop.unlink(missing_ok=True)
    say(f"{'Done' if not bad else 'Ended, not everything went well'}. Read this: {summary(out)}")
    return (1 if bad else 0), out


def dry_run(letters: list[str]) -> int:
    """All of it on a made-up PC (tests/night_fakes.py): real processes and files, no Dwarf Fortress."""
    if not sys.platform.startswith("linux"):
        say("The dry run needs Linux (its made-up games are read from /proc). Here, --check shows what would be done.")
        return 3
    sys.path.insert(0, str(ROOT / "tests"))
    import probe_pc
    with probe_pc.Forts(letters) as pc:
        before = pc.saves()
        code, out = run(letters, pc.docs, pc.work, pc.look, code=pc.code, env=pc.env)
        if out:
            print((out / "summary.md").read_text(encoding="utf-8"))
        same = pc.saves() == before
        say(f"The made-up forts' saves are {'as they were' if same else 'CHANGED'}; {len(pc.mine())} processes left.")
        return code if same and not pc.mine() else 1


def main(argv=None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["_one"]:
        return one(Path(argv[1]))
    ap = argparse.ArgumentParser(formatter_class=argparse.RawDescriptionHelpFormatter, description=__doc__)
    ap.add_argument("--forts", nargs="+", default=["A", "B"], metavar="LETTER")
    ap.add_argument("--check", action="store_true", help="only says what it would do and what is in the way")
    ap.add_argument("--dry-run", action="store_true", help="all of it over a made-up game (Linux)")
    ap.add_argument("--even-if-recording", action="store_true", help="go on although OBS is open")
    ap.add_argument("--keep-copies", action="store_true", help="the copies stay in the games' save folders")
    ap.add_argument("--docs", help="where the DF-AI folders lie (Documents)")
    ap.add_argument("--out", help=r"where the probes-<date> folder goes (the log folder's Work)")
    a = ap.parse_args(argv)
    letters = list(dict.fromkeys(x.upper() for v in a.forts for x in v.replace(",", " ").split()))
    if not letters or any(x not in "ABCDEF" or len(x) != 1 for x in letters):
        say("--forts takes letters from A to F")
        return 3
    if a.dry_run:
        return dry_run(letters)
    work = Path(a.out) if a.out else work_folder()
    if work is None:
        say("The log folder's Work was not found: name a folder with --out")
        return 3
    try:
        return run(letters, Path(a.docs) if a.docs else Path.home() / "Documents", work.resolve(), Look(), check=a.check,
                   even_if_recording=a.even_if_recording, keep_copies=a.keep_copies)[0]
    except KeyboardInterrupt:
        say("Stopped.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
