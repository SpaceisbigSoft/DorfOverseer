r"""(0.109 s16) Reads whole forts out of old saves, for study. The saves themselves are only ever read.

    python study_save.py --saves-dir "D:\...\old-saves-2023" --saves "Obsidian Fortress" "G-volcano"
           --slot-dir "C:\...\DF-AI-B" --game-dir "D:\DF-B" --out-dir "C:\...\study\out"
    python study_save.py --saves-dir ... --list             the saves in that folder; nothing is started
    ... --check                                             every check, then stop: nothing is copied or started

It needs its two neighbours, study_export.lua and study_forts.py, and nothing installed. What it takes
from the bench slot (--slot-dir, its brain folder) is brain/scenario_bench.py's own way of starting,
finding, loading and closing that slot's game; it writes nothing there but the slot's lock (as a bench run
does, so that no keeper starts meanwhile).

For each save: every file of the original is hashed (SHA-256); the folder is copied into the slot's game
under a new marked name ("AI Run study ..."), the copy's hashes compared; the slot's game is started and
loads the copy; the game is held paused and DF's autosave turned off in memory; study_export.lua reads the
map and all lists in short slices; the game is closed without saving; the original is hashed again. Then
<out-dir>\<save>.json.gz and the pictures <out-dir>\<save>\index.html are written.

No keeper, no overseer and no action of the AI is started or called. It refuses while any Dwarf Fortress,
keeper, overseer or bench runs, or when that can't be told. It deletes nothing: the copies left behind are
named at the end (`scenario_bench.py clean --game-dir ... --delete` removes them).

The .json.gz (study_forts.py reads it): {"format":1, "meta", "legend":[names, 1 the first], "blocks":[[x, y,
z, tiletypes, statics, liquids, materials, flows, flags, local feature, global feature]...], "buildings",
"constructions", "engravings", "machines", "burrows", "squads", "locations", "routes", "features",
"errors", "source"}. A block is 16x16 tiles, row by row; each layer is one value (all alike) or [value,
count, value, count...].

Exit code: 0 all saves read, 1 some failed, 2 refused, 3 wrong use.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True               # (no __pycache__ in the slot's folder)
HERE = Path(__file__).resolve().parent
LUA = HERE / "study_export.lua"
LISTS = ("buildings", "constructions", "engravings", "machines", "burrows", "squads", "locations", "routes", "features")
SLICE_MS = 300
CALL_S = 120                                 # one slice may take this long to answer
TRIES = 3
FREE = 3                                     # the disk must have this many times a save's size free
SPARE = 2 << 30


class Refused(Exception):
    """Nothing was started or copied; the words say why."""


class Failed(Exception):
    """This save could not be read; the words say why."""


def say(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}", flush=True)


# --- the original saves: read, never written --------------------------------------

def hashes(folder: Path) -> dict:
    """{relative path: [size, mtime_ns, sha256]} of every file."""
    out = {}
    for p in sorted(Path(folder).rglob("*")):
        if p.is_file():
            h = hashlib.sha256()
            with p.open("rb") as f:
                for part in iter(lambda: f.read(1 << 20), b""):
                    h.update(part)
            st = p.stat()
            out[p.relative_to(folder).as_posix()] = [st.st_size, st.st_mtime_ns, h.hexdigest()]
    return out


def content(h: dict) -> dict:
    return {k: (v[0], v[2]) for k, v in h.items()}


def saves_in(folder: Path) -> list[Path]:
    """The folders below (one level, or two) that hold a save."""
    folder = Path(folder)
    if not folder.is_dir():
        raise Refused(f"no such folder: {folder}")
    out = []
    for d in sorted(p for p in folder.iterdir() if p.is_dir()):
        if (d / "world.sav").is_file():
            out.append(d)
        else:
            out += [e for e in sorted(d.iterdir()) if e.is_dir() and (e / "world.sav").is_file()]
    return out


def pick(name: str, saves: list[Path]) -> Path:
    """The save of that name: exactly, or without regard to case, blanks and signs, or the one it begins or is part of."""
    p = Path(name)
    if p.is_absolute() and (p / "world.sav").is_file():
        return p

    def plain(s: str) -> str:
        return re.sub(r"[^a-z0-9]+", "", s.lower())
    for test in (lambda d: d.name == name, lambda d: plain(d.name) == plain(name),
                 lambda d: plain(name) and plain(name) in plain(d.name)):
        hit = [d for d in saves if test(d)]
        if len(hit) == 1:
            return hit[0]
        if hit:
            raise Refused(f"more than one save fits {name!r}: {', '.join(map(str, hit))}; give the full path")
    raise Refused(f"no save called {name!r}; there are: {', '.join(d.name for d in saves) or 'none'}")


def same_or_inside(a: Path, b: Path) -> bool:
    a, b = Path(a).resolve(), Path(b).resolve()
    return a == b or b in a.parents


# --- is anything at work? ----------------------------------------------------------

AT_WORK = re.compile(r"(keeper|overseer|scenario_bench|scenario|study_save)\.py", re.I)


def workers(run=subprocess.run) -> list[str] | None:
    """The Python programs of the AI at work on this PC (not this one); None: can't tell."""
    try:
        r = run(["powershell", "-NoProfile", "-Command",
                 "Get-CimInstance Win32_Process -Filter \"Name like 'py%'\" -ErrorAction Stop | "
                 "ForEach-Object { [string]$_.ProcessId + '|' + $_.ParentProcessId + '|' + $_.CommandLine }; "
                 "'END'"], capture_output=True, text=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        return None
    lines = [ln.strip() for ln in (r.stdout or "").splitlines() if ln.strip()]
    if not lines or lines[-1] != "END":
        return None
    rows = [ln.split("|", 2) for ln in lines[:-1] if ln.count("|") >= 2]
    # (this program, and the launcher or shim that started it)
    parent = {a: b for a, b, _ in rows}
    if str(os.getpid()) not in parent:           # (a list without this very program is no list)
        return None
    mine, p = set(), str(os.getpid())
    while p and p not in mine:
        mine.add(p)
        p = parent.get(p)
    return [f"{m.group(0)} (process {a})" for a, _, c in rows if a not in mine and (m := AT_WORK.search(c))]


def all_quiet(any_df, run=subprocess.run) -> None:
    df = any_df()
    if df is None:
        raise Refused("whether a Dwarf Fortress runs can't be told: nothing is started")
    if df:
        raise Refused("a Dwarf Fortress is running: close every game first")
    w = workers(run)
    if w is None:
        raise Refused("whether a keeper or a bench runs can't be told: nothing is started")
    if w:
        raise Refused(f"at work on this PC: {', '.join(w)}: stop it first")


# --- one save in the slot's game ------------------------------------------------------

def slot_class(slot_dir: Path):
    """The bench's Slot with the AI taken out: another copy, another check, no overseer."""
    brain = Path(slot_dir) / "brain"
    if not (brain / "scenario_bench.py").is_file():
        raise Refused(f"no brain\\scenario_bench.py in the slot folder {slot_dir}")
    sys.path.insert(0, str(brain))
    import scenario_bench as bench

    class StudySlot(bench.Slot):
        def __init__(self, slot_dir, game_dir, source: Path, work: Path):
            super().__init__(slot_dir, game_dir, str(source), "study")
            self.source, self.rundir, self.info["logs"] = Path(source), Path(work), str(work)

        def prepare(self) -> None:
            """The slot's own checks (the lock, its game closed, its .exe), without a log folder in the slot."""
            from util import folder_lock, own_df_folder, same_path
            import revive
            if not (self.slot / "config.json").is_file():
                raise Refused(f"no config.json in the slot folder {self.slot}")
            self.lock = folder_lock(self.slot / "logs")
            if self.lock is None:
                raise Refused("a keeper (or a bench) is at work in this slot's folder")
            self.exe = revive.own_exe()
            if not self.exe or not same_path(own_df_folder(), self.game):
                raise Refused(f"the slot's df_launch ({self.exe}) is not the .exe of the game folder {self.game}")
            self.idle()

        def make_copy(self) -> None:
            import backup
            import save_check
            import scenario_mark
            from dfhack import save_root
            root = save_root(self.game)
            if root is None or root.resolve() != (self.game / "save").resolve():
                raise Failed(f"the game's saves are not in its own folder ({root})")
            src = self.source
            if same_or_inside(src, root) or same_or_inside(root, src):
                raise Failed("the original lies in the slot's own save folder: copy it elsewhere first")
            why = save_check.damage(src)
            if why:
                raise Failed(f"the save is damaged: {why}")
            size = sum(p.stat().st_size for p in src.rglob("*") if p.is_file())
            free = shutil.disk_usage(root).free
            if free < FREE * size + SPARE:
                raise Failed(f"only {free / 1e9:.1f} GB free on the drive of {root}")
            self.root = root
            say(f"Hashing the original ({size / 1e6:.0f} MB)")
            self.before = hashes(src)
            self.kept_stamps = {d.name: bench.stamps(d) for d in root.iterdir() if d.is_dir()}
            name = bench.copy_name("study", src.name, self.now)
            if not backup.safe_save_dir(name) or (root / name).exists():
                raise Failed(f"the copy's name can't be used: {name}")
            say(f"Copying it to {root / name}")
            (root / name).mkdir()
            self.copy = root / name
            shutil.copytree(src, self.copy, dirs_exist_ok=True)
            if content(hashes(self.copy)) != content(self.before):
                raise Failed("the copy differs from the original")
            scenario_mark.write_copy_file(self.copy, self.run_id, scenario_copy_of=str(src), scenario="study",
                                          slot=str(self.slot.resolve()))

        def launch(self) -> None:
            super().launch()
            # (never ai-bridge itself: once loaded, its parts wake up when a map comes in)
            self.bridge.status = lambda: {"in_fort": self.call({"op": "check"}).get("fort") is True}

        # the bench's load() asks `check` of its own script: ours answers the same
        def ask(self, op: str, **q) -> dict:
            return self.call({"op": op, **q})

        def call(self, q: dict) -> dict:
            req = self.rundir / "request.json"
            q = dict(q, save=self.copy.name if self.copy else None)
            tmp = req.with_suffix(".tmp")
            tmp.write_text(json.dumps(q), encoding="utf-8")
            tmp.replace(req)
            return self.bridge.df.run_json("lua", f"assert(loadfile([[{LUA}]]))([[{req}]])", timeout=CALL_S)

        def original_untouched(self) -> bool:
            return hashes(self.source) == self.before

        def others_changed(self) -> list[str]:
            """Saves of the slot's game (the AI's own) that changed meanwhile."""
            return [n for n, s in self.kept_stamps.items()
                    if not (self.root / n).is_dir() or bench.stamps(self.root / n) != s]

    return StudySlot, bench


# --- the slices joined ------------------------------------------------------------------

class Joined:
    """The slices of one save: each with its own legend, brought to one."""

    def __init__(self):
        self.legend: list[str] = []
        self.index: dict[str, int] = {}
        self.errors: dict[str, dict] = {}

    def code(self, name: str) -> int:
        if name not in self.index:
            self.legend.append(name)
            self.index[name] = len(self.legend)
        return self.index[name]

    def read(self, path: Path, kind: str) -> list:
        rows = []
        with Path(path).open(encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    rows.append(json.loads(line))
        if not rows or not isinstance(rows[-1], dict) or "errors" not in rows[-1]:
            raise ValueError("the slice's last line is missing")
        last = rows.pop()
        table = [0] + [self.code(n) for n in last.get("legend") or []]
        for k, e in (last["errors"] or {}).items() if isinstance(last["errors"], dict) else ():
            mine = self.errors.setdefault(k, {"n": 0, "first": e.get("first")})
            mine["n"] += e.get("n", 1)
        for r in rows:
            if kind == "tiles":
                m = r[6]
                if isinstance(m, list):
                    m[::2] = [table[v] for v in m[::2]]
                else:
                    r[6] = table[m]
            elif kind == "constructions":
                r[3] = table[r[3]]
            elif kind == "buildings" and r.get("mat"):
                r["mat"] = table[r["mat"]]
        return rows


def pull(call, work: Path, op: str, kind: str, joined: Joined, clock=time.monotonic) -> list:
    """All slices of one walk. A slice that failed is asked for again, then the walk is given up."""
    rows, cursor, said, out = [], 0, clock(), work / "slice.jsonl"
    while cursor is not None:
        why = None
        for _ in range(TRIES):
            try:
                r = call({"op": op, "kind": kind, "cursor": cursor, "ms": SLICE_MS, "out": str(out)})
                if r.get("ok") is not True:
                    why = str(r.get("error"))
                    if "another save" in why or "not paused" in why or "no map" in why:
                        raise Failed(why)
                    continue
                rows += joined.read(out, "tiles" if op == "tiles" else kind)
                why = None
                break
            except (ValueError, OSError, RuntimeError) as e:     # (DFHackError is a RuntimeError)
                why = f"{type(e).__name__}: {str(e)[:200]}"
        if why:
            raise Failed(f"{kind}, from {cursor}: {why}")
        if r.get("unread"):
            joined.errors.setdefault("list " + kind, {"n": 1, "first": "not read"})
        nxt = r.get("next")
        if nxt is not None and nxt <= cursor:
            raise Failed(f"{kind}: no way on from {cursor}")
        cursor = nxt
        if clock() - said > 15 and cursor is not None:
            said = clock()
            say(f"  {kind}: {cursor} of {r.get('total')}")
    return rows


def export(call, work: Path) -> dict:
    """The whole fort as one dict, through `call` (a request in, study_export.lua's answer out)."""
    calm = call({"op": "calm"})
    if calm.get("paused") is not True:
        raise Failed("the game could not be paused")
    if calm.get("autosave") != "off":
        raise Failed(f"DF's autosave could not be turned off ({calm.get('autosave')})")
    j = Joined()
    began = time.monotonic()
    first = call({"op": "meta", "out": str(work / "slice.jsonl")})
    if first.get("ok") is not True:
        raise Failed(f"the fort's facts: {first.get('error')}")
    out = {"format": 1, "meta": j.read(work / "slice.jsonl", "meta")[0]}
    out["blocks"] = pull(call, work, "tiles", "tiles", j)
    for kind in LISTS:
        try:
            out[kind] = pull(call, work, "list", kind, j)
        except Failed as e:
            if "another save" in str(e) or "not paused" in str(e) or "no map" in str(e):
                raise
            out[kind] = []
            j.errors["list " + kind] = {"n": 1, "first": str(e)}
    end = call({"op": "check"})
    j.errors.pop("", None)
    out.update(legend=j.legend, errors=j.errors, stood_still=end.get("tick") == calm.get("tick"),
               seconds=round(time.monotonic() - began, 1))
    return out


def write_gz(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=6) as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    tmp.replace(path)


def file_name(name: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", name).strip("-") or "save"


# --- the whole run -------------------------------------------------------------------------

def study_one(slot, out_dir: Path) -> dict:
    """One save: copied, loaded, read, closed. Always closes its own game and looks at the original again."""
    row = {"save": str(slot.source), "ok": False}
    began = time.monotonic()
    data = None
    try:
        slot.make_copy()
        slot.launch()
        say("Loading the copy (an old save takes a while)")
        slot.load()
        slot.ours()
        say("Reading it")
        data = export(slot.call, slot.rundir)
    except KeyboardInterrupt:
        row["why"] = "stopped by hand"
        row["stop"] = True
    except Exception as e:  # noqa: BLE001  (the game must be closed whatever broke)
        row["why"] = f"{type(e).__name__}: {str(e)[:400]}"
    old = signal.signal(signal.SIGINT, signal.SIG_IGN)      # (Ctrl+C must not leave the game behind)
    try:
        try:
            slot.close()
            row["closed"] = slot.proc is None or bool(slot.info.get("game_closed"))
        except Exception as e:  # noqa: BLE001
            row["closed"], row["trouble"] = False, f"closing the game: {type(e).__name__}: {e}"
        if slot.copy is not None:
            row["copy"] = str(slot.copy)
        if getattr(slot, "before", None):
            try:
                row["original_untouched"] = slot.original_untouched()
            except OSError as e:
                row["original_untouched"], row["trouble"] = None, f"the original could not be read again: {e}"
            changed = slot.others_changed()
            if changed:
                row["trouble"] = f"other saves in the slot's game changed meanwhile: {', '.join(changed)}"
        if data is not None:
            data["source"] = {"save": slot.source.name, "read": datetime.now().isoformat(timespec="seconds"),
                              "files": {k: v[2] for k, v in slot.before.items()}}
            try:
                path = out_dir / (file_name(slot.source.name) + ".json.gz")
                write_gz(path, data)
                row.update(ok=True, file=str(path), errors=data["errors"], stood_still=data["stood_still"],
                           blocks=len(data["blocks"]), buildings=len(data["buildings"]), read_s=data["seconds"])
            except Exception as e:  # noqa: BLE001
                row["why"] = f"writing the result: {type(e).__name__}: {e}"
    finally:
        signal.signal(signal.SIGINT, old)
    row["minutes"] = round((time.monotonic() - began) / 60, 1)
    return row


def pictures(row: dict, out_dir: Path) -> None:
    try:
        sys.path.insert(0, str(HERE))
        import study_forts
        say("Drawing its levels")
        fort = study_forts.Fort.load(row["file"])
        row["pictures"] = str(study_forts.draw_all(fort, out_dir / Path(row["file"]).name[:-len(".json.gz")]))
    except Exception as e:  # noqa: BLE001  (they can be drawn again from the file)
        row["pictures_failed"] = f"{type(e).__name__}: {e}"


def tell(rows: list[dict]) -> None:
    print()
    for r in rows:
        name = Path(r["save"]).name
        if r["ok"]:
            say(f"{name}: read in {r['minutes']} min ({r['blocks']} blocks, {r['buildings']} buildings) -> {r['file']}")
            if r.get("errors"):
                say("  could not be read: " + "; ".join(f"{k} ({e['n']}x: {e['first']})" for k, e in
                                                         sorted(r["errors"].items())[:12]))
            if not r.get("stood_still"):
                say("  WARNING: the game's clock moved while it was read")
            if r.get("pictures_failed"):
                say(f"  no pictures: {r['pictures_failed']}")
        else:
            say(f"{name}: NOT read: {r.get('why')}")
        if "original_untouched" in r:
            say("  the original: every hash as before" if r["original_untouched"] else
                "  WARNING: THE ORIGINAL IS NOT AS IT WAS (or could not be read again)")
        if r.get("trouble"):
            say(f"  WARNING: {r['trouble']}")
        if r.get("closed") is False:
            say("  WARNING: its game is still running; close it by hand, without saving")
    left = [r["copy"] for r in rows if r.get("copy")]
    if left:
        say("Copies left (nothing was deleted): " + "; ".join(left))


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(errors="replace")
    ap = argparse.ArgumentParser(prog="study_save.py", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--saves-dir", required=True)
    ap.add_argument("--saves", nargs="+", metavar="NAME", default=[])
    ap.add_argument("--slot-dir", help="the bench slot's DF-AI folder")
    ap.add_argument("--game-dir", help="its Dwarf Fortress folder")
    ap.add_argument("--out-dir")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--no-pictures", action="store_true")
    try:
        a = ap.parse_args(argv)
    except SystemExit as e:
        return 3 if e.code else 0
    try:
        found = saves_in(Path(a.saves_dir))
        if a.list:
            for d in found:
                mb = sum(p.stat().st_size for p in d.rglob("*") if p.is_file()) / 1e6
                print(f"{mb:8.0f} MB  {d}")
            return 0
        if not (a.saves and a.slot_dir and a.game_dir and a.out_dir):
            print("needs --saves, --slot-dir, --game-dir and --out-dir")
            return 3
        sources = list(dict.fromkeys(pick(n, found) for n in a.saves))
        out_dir = Path(a.out_dir).resolve()
        for s in (Path(a.saves_dir), Path(a.game_dir), Path(a.slot_dir)):
            if same_or_inside(out_dir, s):
                raise Refused(f"--out-dir may not lie in {s}")
        if not LUA.is_file():
            raise Refused(f"{LUA.name} is missing beside this program")
        if any(x in str(p) for p in (LUA, out_dir) for x in ("]]", "\n")) or not (str(LUA) + str(out_dir)).isascii():
            raise Refused("the paths of this program and of --out-dir must be plain ASCII")
        work = out_dir / "work" / f"{datetime.now():%Y%m%d-%H%M%S}-{secrets.token_hex(2)}"
        work.mkdir(parents=True)
        os.environ["DFAI_LOG_DIR"] = str(work)            # (what the slot's modules log goes here, not into the slot)
        Slot, bench = slot_class(Path(a.slot_dir))
        import revive
        rows, stop = [], False
        for s in sources:
            all_quiet(revive.any_df_running)
            slot = Slot(a.slot_dir, a.game_dir, s, work)
            try:
                slot.prepare()
                if a.check:
                    say(f"{s}: everything is ready")
                    continue
                say(f"=== {s.name}")
                rows.append(study_one(slot, out_dir))
            finally:
                slot.release()
            r = rows[-1]
            if r["ok"] and not a.no_pictures:
                pictures(r, out_dir)
            (out_dir / "study-run.json").write_text(json.dumps(rows, indent=1), encoding="utf-8")
            stop = r.get("stop") or r.get("closed") is False or r.get("original_untouched") is False
            if stop:
                break
    except KeyboardInterrupt:
        say("stopped by hand")
        return 1
    except Exception as e:  # noqa: BLE001
        known = isinstance(e, Refused) or type(e).__name__ == "Void"
        say(f"Refused: {e}" if known else f"Broke off: {type(e).__name__}: {e}")
        if "rows" in locals() and rows:
            tell(rows)
        return 2
    if a.check:
        return 0
    tell(rows)
    return 0 if rows and len(rows) == len(sources) and all(r["ok"] for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
