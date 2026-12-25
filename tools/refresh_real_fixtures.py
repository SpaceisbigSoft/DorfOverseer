"""Copy the six forts' live reports into tests/fixtures/real (F1b), for the
rule-set property tests (tests/test_f10_rule_properties.py). Run it on the PC
each release, then run that test and commit the new fixtures.

    python tools/refresh_real_fixtures.py                     # the six forts' default game folders
    python tools/refresh_real_fixtures.py A="D:\\DF-A" C="E:\\Games\\DF"   # or name them (letter=game folder)
    python tools/refresh_real_fixtures.py --configs C:\\Users\\me\\Documents\\DF-AI C:\\...\\DF-AI-B
                                  # or read each DF-AI folder's config.json (df_launch: the game's exe)
    python tools/refresh_real_fixtures.py --prune             # and remove the fixtures this run did not write

Each fort's last report is <game folder>\\dfhack-config\\ai-overseer\\state.json
(lua/ai-bridge.lua STATE_FILE). It is copied as
<letter>-<world>-<bridge version>-y<year>-<season>.json, after checking it is
a report (JSON with a date and the dwarves); a fort whose file is missing or
unreadable is said and skipped. --dry-run says what it would write.

(0.110) A night's season reports and what the bridge really answered, for the replays
(tools/replay_states.py, tools/replay_answers.py):

    python tools/refresh_real_fixtures.py --night A=<fort's log folder> B=... [--seasons a-252-autumn,b-253-winter]
        <letter>-y<year>-<season>.json.gz in tests/fixtures/f110/states: the seasons named, else each fort's first,
        middle and last of those with the newest bridge version
    python tools/refresh_real_fixtures.py --answers <folder with journals> [...]
        tests/fixtures/f110/answers.json.gz: {action type: {"ok": the commonest ok reply, "no": the commonest refusal}}
"""

from __future__ import annotations

import argparse
import gzip
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "fixtures" / "real"
NIGHT = ROOT / "tests" / "fixtures" / "f110"
KEEP_MAX = 1500          # a reply longer than this is cut to its plain fields
REL = Path("dfhack-config") / "ai-overseer" / "state.json"

# fort A's game is the Steam one; B-F each run a copy of their own
DEFAULT_GAMES = {"A": r"D:\SteamLibrary\steamapps\common\Dwarf Fortress",
                 **{x: rf"D:\DF-{x}" for x in "BCDEF"}}


def slug(s) -> str:
    return re.sub(r"[^A-Za-z0-9.]+", "_", str(s or "fort")).strip("_").lower() or "fort"


def fixture_name(letter: str, state: dict) -> str:
    fort = state.get("fort") if isinstance(state.get("fort"), dict) else {}
    d = state["date"]
    return (f"{letter.lower()}-{slug(fort.get('world') or fort.get('save_dir'))}-{slug(state.get('bridge_version'))}"
            f"-y{int(d['year'])}-{slug(d.get('season') or 'x')}.json")


def from_config(folder: Path) -> Path | None:
    """The game folder of a DF-AI folder: its config.json's df_launch (the exe), else
    a df_path; None when neither is there."""
    try:
        cfg = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if cfg.get("df_path"):
        return Path(cfg["df_path"])
    if cfg.get("df_launch"):
        return Path(cfg["df_launch"]).parent
    return None


def games(args) -> dict[str, Path]:
    out: dict[str, Path] = {}
    for i, folder in enumerate(args.configs or []):
        g = from_config(Path(folder))
        letter = "ABCDEF"[i] if i < 6 else str(i + 1)
        m = re.search(r"DF-AI-([A-Z])$", str(folder).rstrip("\\/"), re.I)
        letter = m.group(1).upper() if m else letter
        if g is None:
            print(f"{folder}: no df_launch or df_path in its config.json; skipped")
        else:
            out[letter] = g
    for pair in args.games:
        if "=" not in pair:
            sys.exit(f"{pair!r}: expected LETTER=game folder")
        k, v = pair.split("=", 1)
        out[k.strip().upper()] = Path(v.strip().strip('"'))
    if not out:
        out = {k: Path(v) for k, v in DEFAULT_GAMES.items()}
    return out


def read_report(p: Path) -> dict | None:
    try:
        s = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        print(f"{p}: can't read it ({type(e).__name__}); skipped")
        return None
    d = s.get("date") if isinstance(s, dict) else None
    if not (isinstance(d, dict) and isinstance(d.get("year"), int) and isinstance(d.get("tick"), int)
            and "dwarves" in s):
        print(f"{p}: not a report (no date or dwarves); skipped")
        return None
    return s


def pack(path: Path, data) -> None:
    """Small, and the same bytes for the same data (no time in the gzip head)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0))


def night_states(folders: dict[str, Path], out: Path, seasons=(), dry=False) -> list[Path]:
    """The season reports kept in each fort's log folder (states/<year>-<season>.json)."""
    written = []
    for letter, folder in sorted(folders.items()):
        found = {}
        for p in folder.rglob("states/*.json"):
            s = read_report(p) if p.parent.name == "states" else None
            if s:
                if isinstance(s.get("_meta"), dict):
                    s["_meta"].pop("file", None)          # where it lay on that computer
                found[f"{letter.lower()}-{p.stem}"] = (s["date"]["year"] * 403200 + s["date"]["tick"], s)
        if not found:
            print(f"{letter}: no season reports under {folder}; skipped")
            continue
        newest = max(((s.get("bridge_version") or "", t) for t, s in found.values()))[0]
        rows = sorted((t, k) for k, (t, s) in found.items() if s.get("bridge_version") == newest)
        picks = [k for k in seasons if k in found] if seasons else [rows[i][1] for i in sorted({0, len(rows) // 2, len(rows) - 1})]
        for k in picks:
            a, year, season = k.split("-", 2)
            dest = out / f"{a}-y{year}-{season}.json.gz"
            print(f"{letter}: {k} -> {dest.name}" + (" (dry run)" if dry else ""))
            if not dry:
                pack(dest, found[k][1])
            written.append(dest)
    return written


def _plain(r: dict) -> dict:
    return r if len(json.dumps(r)) <= KEEP_MAX else {k: v for k, v in r.items() if not isinstance(v, (dict, list)) or len(json.dumps(v)) < 200}


def real_answers(folders) -> dict:
    """What the bridge answered each action type in the journals, the commonest form of each."""
    got: dict = {}
    for folder in folders:
        for p in sorted(Path(folder).rglob("journal*.jsonl")):
            for line in p.open(encoding="utf-8", errors="replace"):
                try:
                    e = json.loads(line) if '"decision"' in line else None
                except ValueError:
                    continue
                if not isinstance(e, dict) or e.get("kind") != "decision":
                    continue
                a, r = e.get("action"), e.get("result")
                if not isinstance(a, dict) or not isinstance(r, dict) or a.get("dry_run") or r.get("waiting") or r.get("nothing_to_do"):
                    continue
                q = got.setdefault(str(a.get("type")), {"ok": Counter(), "no": Counter(), "first": {}})
                if r.get("ok") is True:
                    form = tuple(sorted(r))
                    q["ok"][form] += 1
                    q["first"].setdefault(form, r)
                elif r.get("ok") is False and isinstance(r.get("error"), str):
                    q["no"][r["error"][:300]] += 1
    return {t: {**({"ok": _plain(q["first"][q["ok"].most_common(1)[0][0]])} if q["ok"] else {}),
                **({"no": q["no"].most_common(1)[0][0]} if q["no"] else {})} for t, q in sorted(got.items()) if q["ok"] or q["no"]}


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("games", nargs="*", help="LETTER=game folder (default: the six forts' folders)")
    ap.add_argument("--configs", nargs="+", help="DF-AI folders whose config.json names the game")
    ap.add_argument("--out", default=str(OUT), help="the fixtures folder (default tests/fixtures/real)")
    ap.add_argument("--prune", action="store_true", help="remove the fixtures this run did not write")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--night", nargs="+", metavar="LETTER=FOLDER", help="season reports out of the forts' log folders")
    ap.add_argument("--seasons", default="", help="with --night: a-252-autumn,b-253-winter,...")
    ap.add_argument("--answers", nargs="+", metavar="FOLDER", help="the bridge's answers out of the journals there")
    args = ap.parse_args(argv)
    if args.night or args.answers:
        n = 0
        if args.night:
            bad = [x for x in args.night if "=" not in x]
            if bad:
                sys.exit(f"{bad[0]!r}: expected LETTER=log folder")
            n += len(night_states({x.split("=", 1)[0]: Path(x.split("=", 1)[1]) for x in args.night}, NIGHT / "states",
                                  [x.strip().lower() for x in args.seasons.split(",") if x.strip()], args.dry_run))
        if args.answers:
            got = real_answers(args.answers)
            print(f"answers of {len(got)} action types, {sum('no' in q for q in got.values())} with a refusal")
            if got and not args.dry_run:
                pack(NIGHT / "answers.json.gz", got)
            n += bool(got)
        return 0 if n else 1
    out = Path(args.out)
    written: list[Path] = []
    for letter, game in sorted(games(args).items()):
        src = game / REL
        if not src.is_file():
            print(f"{letter}: no report at {src}; skipped")
            continue
        s = read_report(src)
        if s is None:
            continue
        dest = out / fixture_name(letter, s)
        print(f"{letter}: {src} -> {dest.name}" + (" (dry run)" if args.dry_run else ""))
        if not args.dry_run:
            out.mkdir(parents=True, exist_ok=True)
            dest.write_text(json.dumps(s, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        written.append(dest)
    if args.prune and written:
        for old in sorted(out.glob("*.json")):
            if old not in written:
                print(f"remove {old.name}" + (" (dry run)" if args.dry_run else ""))
                if not args.dry_run:
                    old.unlink()
    print(f"{len(written)} report(s) {'would be ' if args.dry_run else ''}written to {out}")
    return 0 if written else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
