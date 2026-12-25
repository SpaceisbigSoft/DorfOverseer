"""(0.109 v3-sixforts) Six forts that differ: each folder's config.json and the keepers' presets made ready.

    python tools/six_forts.py                 what would be written, and what still makes them alike
    python tools/six_forts.py --apply         write it (each old config.json is kept in logs/config-history)
    python tools/six_forts.py --twins --apply back: one preset, one seed, no ruler (an A/A or an A/B run)
    python tools/six_forts.py --only D --as B --apply    one fort alone: folder D becomes the Monastery, the others stay
    python tools/six_forts.py --only D --as B --check    is it founded as it was meant? (reads only; also for all six)
    --docs <folder>                           where DF-AI, DF-AI-B ... are (default: beside this folder, else Documents)

Each fort gets a preset (DF-AI/logs/fort-presets.txt, read by keepers-common.ps1), a scripted ruler with a
charter of its own (config.json "ruler_mode", "ruler_charter"; no tokens) and its own seed (no "fort_seed").
It starts nothing: the fresh forts and the keepers come after (docs/two-forts.md, "Six forts that differ").
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "brain"))

import fort_seed  # noqa: E402
import scorecard  # noqa: E402
from dfhack import write_atomic  # noqa: E402

FORTS = {"A": "DF-AI", "B": "DF-AI-B", "C": "DF-AI-C", "D": "DF-AI-D", "E": "DF-AI-E", "F": "DF-AI-F"}
# fort: (preset, charter of ruler_charter.EXAMPLES)
CAST = {"A": ("War-hold", "The Warden"), "B": ("Monastery", "The Abbot"), "C": ("Merchant city", "The Host"),
        "D": ("Hermit hold", "The Hidden"), "E": ("Deep mine", "The Maker"), "F": ("Garden fort", "The Founder")}
PRESETS = "fort-presets.txt"
LINE = re.compile(r"\s*([A-Fa-f])\s*=\s*(.+?)\s*$")       # (as keepers-common.ps1 reads it)


def wanted(cfg: dict, letter: str, twins: bool, cast: dict = CAST) -> dict:
    """The fort's config.json as it should be; every other key is left alone."""
    out = dict(cfg)
    out.pop("stairsite_seed", None)              # (one number for all, or one of its own: it beats the fort's seed)
    if twins:
        out.pop("ruler_charter", None)
        out.update({"ruler_mode": "off", fort_seed.KEY: 0})
    else:
        out.pop(fort_seed.KEY, None)
        for key in ("ruler_on", "charter_on", "stairsite_on"):       # switched off, the charter or the stair would not count
            if key in out and out[key] is not True:
                del out[key]
        out.update({"ruler_mode": "scripted", "ruler_charter": cast[letter][1]})
    return out


def look(docs: Path, twins: bool = False, only: str = "", cast: dict = CAST) -> tuple[dict, list[str]]:
    """({letter: (config path, old, new)}, what is wrong)."""
    rows, wrong, all_ = {}, [], {}
    for letter, name in FORTS.items():
        p = docs / name / "config.json"
        try:
            cfg = json.loads(p.read_text(encoding="utf-8-sig"))
            if not isinstance(cfg, dict):
                raise ValueError("not an object")
        except (OSError, ValueError) as e:
            if not only or letter in only:
                wrong.append(f"{letter}: {p} can't be read ({e})")
            continue
        all_[letter] = cfg
        if only and letter not in only:
            continue
        rows[letter] = (p, cfg, wanted(cfg, letter, twins, cast))
        if not (docs / name / "brain" / "fort_seed.py").is_file():
            wrong.append(f"{letter}: {name} has no brain/fort_seed.py: it is older than 0.109")
    for key, default in (("dfhack_port", 5000), ("df_launch", ""), ("df_save_dir", "")):
        seen = Counter(str(cfg.get(key) or default).casefold() for cfg in all_.values())
        mine = {str(cfg.get(key) or default).casefold() for _p, cfg, _n in rows.values()}
        for v, n in seen.items():
            if n > 1 and v and v in mine:
                wrong.append(f"{n} forts share {key} {v}: they would play one game")
    return rows, wrong


def preset_lines(docs: Path) -> dict:
    """{letter: preset} of fort-presets.txt as it is."""
    try:
        text = (docs / FORTS["A"] / "logs" / PRESETS).read_text(encoding="utf-8-sig")
    except OSError:
        return {}
    return {m[1].upper(): m[2] for x in text.splitlines() if not x.lstrip().startswith("#") and (m := LINE.match(x))}


def write(docs: Path, rows: dict, twins: bool, now: datetime, only: str = "", cast: dict = CAST) -> list[str]:
    said, stamp = [], now.strftime("%Y%m%d-%H%M%S")
    for letter, (p, old, new) in rows.items():
        if new == old:
            said.append(f"{letter}: config.json was right already")
            continue
        keep = p.parent / "logs" / "config-history" / f"config-{stamp}.json"
        keep.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, keep)
        write_atomic(p, json.dumps(new, indent=2, ensure_ascii=False) + "\n")
        said.append(f"{letter}: config.json written (the old one: {keep})")
    f = docs / FORTS["A"] / "logs" / PRESETS
    f.parent.mkdir(parents=True, exist_ok=True)
    keep_ = {k: v for k, v in preset_lines(docs).items() if only and k not in only}
    lines = [f"# {'one preset for all: aa-preset.txt' if twins else 'six forts that differ'} (tools/six_forts.py, {stamp})"]
    mine = {} if twins else {k: cast[k][0] for k in rows}
    lines += [f"{k} = {v}" for k, v in sorted({**keep_, **mine}.items())]
    write_atomic(f, "\n".join(lines) + "\n")
    return said + [f"presets: {f}"]


def founded(docs: Path, letter: str, preset: str, charter: str) -> list[tuple[bool | None, str]]:
    """What a fort's own files say of its founding: (True right | False wrong | None not yet, words). Reads only."""
    from fort_differences import charter_of, seed_of
    folder = docs / FORTS[letter]
    out = []
    try:
        cfg = json.loads((folder / "config.json").read_text(encoding="utf-8-sig"))
        if not isinstance(cfg, dict):
            raise ValueError("not an object")
        ready = wanted(cfg, letter, False, {letter: (preset, charter)}) == cfg
    except (OSError, ValueError, AttributeError, TypeError):
        cfg, ready = {}, False
    line = preset_lines(docs).get(letter)
    out.append((ready and line == preset, f"config.json {'ready' if ready else 'not as wanted'}, its line in {PRESETS}: {line or 'none'}"))
    f = scorecard.Fort(letter, folder)
    got = {v.get("name") for v in f.keeper.values()}
    out.append((None if not got else preset in got, f"the preset the keeper gave it: {', '.join(sorted(map(str, got))) or 'none yet'}"))
    if f.fort_dir is None:
        return out + [(None, "no season's report yet: seed and charter can't be told")]
    seed = seed_of(f)
    own = f"{folder.name}.{cfg.get('dfhack_port') or 5000}~"
    out.append((None if not seed else own in seed, f"its seed: {seed or 'none yet'}"))
    import ruler_charter
    ch, meant = charter_of(f), ruler_charter.EXAMPLES[charter]["obsession"]
    out.append((None if not ch else ch.get("obsession") == meant, f"its ruler's charter ({charter}: {meant}): {ch.get('obsession') if ch else 'none yet'}"))
    if preset == "Monastery":        # (0.110) the peaceful fort lets visitors in: its Rules line "Taverns", set by the preset
        try:
            line = json.loads(f.states[max(f.states)].read_text(encoding="utf-8"))["settings"].get("taverns")
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            line = None
        out.append((None if line is None else line == "open", f"its doors (Rules, \"Taverns\"): {line or 'not told'}"))
    out.append((None if f.preset == "?" else f.preset == preset, f"the newest report's preset: {f.preset}, {len(f.states)} season(s) played"))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--docs", type=Path, default=scorecard.docs_folder(ROOT))
    ap.add_argument("--twins", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--only", default="", help="these forts only, by letter: B, or \"B D\"")
    ap.add_argument("--as", dest="as_", default="", choices=["", *CAST], help="with one fort in --only: the part of this one of the six")
    ap.add_argument("--check", action="store_true", help="after the founding: what the forts' own files say; reads only")
    a = ap.parse_args(argv)
    only = "".join(sorted(set(re.sub(r"[\s,]", "", a.only.upper()))))
    if set(only) - set(FORTS) or a.as_ and len(only) != 1 or a.twins and only or a.check and (a.apply or a.twins):
        ap.error("--only takes letters A to F; --as goes with one of them; --twins is for all six; --check goes with neither --apply nor --twins")
    cast = {**CAST, only: CAST[a.as_]} if a.as_ else CAST
    if a.check:
        bad = False
        for letter in only or FORTS:
            print(f"{letter}  {FORTS[letter]:8}  {cast[letter][0]}, {cast[letter][1]}")
            for ok, words in founded(a.docs, letter, *cast[letter]):
                bad = bad or ok is False
                print(f"   {'ok   ' if ok else 'WRONG' if ok is False else '...  '} {words}")
        return 1 if bad else 0
    rows, wrong = look(a.docs, a.twins, only, cast)
    for letter, (_p, _old, new) in rows.items():
        who = "the shared preset, no ruler, the twins' seed" if a.twins else \
            f"{cast[letter][0]}, {cast[letter][1]}, its own seed"
        print(f"{letter}  {FORTS[letter]:8}  port {new.get('dfhack_port', 5000)}  {who}")
    for w in wrong:
        print("WRONG:", w)
    if wrong:
        print("Nothing written.")
        return 1
    if not a.apply:
        print("Nothing written: add --apply.")
        return 0
    for line in write(a.docs, rows, a.twins, datetime.now(), only, cast):
        print(line)
    print("It counts for forts begun fresh from now on; keepers that run must be started again.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
