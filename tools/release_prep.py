"""One command for a new version: the number, the bench page, the night's page, the changelog, then merge_up.

    python tools/release_prep.py 0.110.0
    python tools/release_prep.py 0.110.0 --changelog "what changed, in one line" --date "27 Dec 2026"
    python tools/release_prep.py 0.110.0 --no-tests

The number lives in brain/expected_bridge.py; everything else is written from it. The Lua files carry it as a mark
of their own on purpose: the mark is how the bridge sees a file that a delivery left behind, and a number read from
one shared place could not tell. Run it on the merged branch with nothing uncommitted; running it twice does no harm.
It claims no result: what a person has to write or check is listed at the end. It commits nothing.
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import merge_up as M  # noqa: E402

ROOT = M.ROOT
PACKAGES = r'''
import sys, json, importlib.util
from pathlib import Path
brain = Path(sys.argv[1]); sys.path.insert(0, str(brain))
out = []
for p in sorted((brain / "effects").glob("*.py")) if (brain / "effects").is_dir() else []:
    if p.stem.startswith("_"): continue
    try:
        spec = importlib.util.spec_from_file_location("effects_" + p.stem, p)
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        sw = getattr(m, "SWITCH", None)
        if getattr(m, "BASE", False): continue
        out.append({"file": p.name, "package": str(getattr(m, "PACKAGE", "?")), "switch": " ".join(sw) if isinstance(sw, (list, tuple)) else str(sw or "none"),
                    "title": str(getattr(m, "TITLE", "?")), "done": str(getattr(m, "DONE", "?")),
                    "effects": [f"{e.get('action')}: {e.get('what')}, within {e.get('within_days')} days" for e in getattr(m, "EFFECTS", [])],
                    "measures": [f"{e.get('name')} ({e.get('good')})" for e in getattr(m, "MEASURES", [])]})
    except Exception as e:
        print(f"  BROKEN  {p.name}: {e!r}", file=sys.stderr); sys.exit(1)
sys.__stdout__.write("\n@@" + json.dumps(out))
'''


def packages() -> list[dict]:
    r = subprocess.run([sys.executable, "-c", PACKAGES, str(ROOT / "brain")], capture_output=True, text=True,
                       encoding="utf-8", timeout=120, cwd=tempfile.gettempdir())
    if r.returncode or "\n@@" not in r.stdout:
        raise SystemExit(f"brain/effects can't be read, nothing is written:\n{r.stderr.strip()[-1500:]}")
    got = json.loads(r.stdout.rsplit("\n@@", 1)[1])
    return sorted(got, key=lambda d: ([int(x) for x in re.findall(r"\d+", d["package"])], d["file"]))


def cell(s: str) -> str:
    return re.sub(r"\s+", " ", s).replace("|", "/").strip()


def bench_page(new: str, old: str, rows: list[dict]) -> str:
    out = [f"# The bench of {new}: what each package has to show", "",
           "Written by `tools/release_prep.py` from `brain/effects`. No tokens. **No result is written here yet.** "
           f"How to run the scenarios and read them: `docs/bench-{old}.md` and the ones it names.", ""]
    if rows:
        out += ["| Package | Switch | Done when |", "| --- | --- | --- |"]
        out += [f"| {cell(d['package'])} {cell(d['title'])} | `{d['switch']}` | {cell(d['done'])} |" for d in rows]
        out += ["", "A package that does harm is switched off for one fort by its switch's name in `switches_off` (`config.json`).",
                "", "## What must be seen after an action, and what is measured", ""]
        for d in rows:
            said = [f"seen after `{e.split(':')[0]}`:{e.split(':', 1)[1]}" for e in map(cell, d["effects"])]
            said += [f"measured: {cell(m)}" for m in d["measures"]]
            out += [f"- **{cell(d['package'])} {cell(d['title'])}** " + ("; ".join(said) or "nothing named")]
    else:
        out += ["No package has named its effects (`brain/effects`), so there is nothing to list here."]
    return "\n".join(out) + "\n"


def is_version(old: str) -> re.Pattern:
    return re.compile(rf"(?<![\d.]){re.escape(old)}(?!\.?\d)")


BACK = re.compile(r"^## Back to (\d[\d.]+)$", re.M)


def night_page(text: str, old: str, new: str, date: str) -> str:
    """docs/overnight.md for the new version. What it tells about the old one's own changes stays."""
    said = is_version(old)
    out, kept = [], False
    for ln in text.split("\n"):
        # (0.117) the way back's own target. Where that is the version left just now, its section can't be turned over by
        # number (it would lead back to the new one): it stays, and is said (main)
        if ln.startswith("## "):
            kept = ln.startswith("## Back to ") and bool(said.search(ln))
        if kept or BACK.match(ln):
            out.append(ln)
            continue
        if ln.startswith("**What ") and " adds" in ln[:40]:
            out.append(ln)
            continue
        ln = re.sub(rf"{re.escape(old)} (has never played a real fort, nor have [\d.]+\d to )[\d.]+\d", rf"{new} \g<1>@OLD@", ln)
        out.append(said.sub(new, ln).replace("@OLD@", old))
    out[0] = re.sub(r"\d{1,2} [A-Z][a-z]{2} \d{4}(?=\)$)", date, out[0])
    text = "\n".join(out)
    if f"**What {new} adds" not in text:
        text = text.rstrip("\n") + f"\n\n**What {new} adds** to a save has not been read yet: look before a way back is taken.\n"
    return text


def subjects(old: str) -> str:
    """The packages named by the commits since the old version was set ("0.110 1.8: ...")."""
    at = M.git("log", "-1", "--format=%h", f"-SEXPECTED_BRIDGE_VERSION = \"{old}\"", "--", "brain/expected_bridge.py").strip()
    got = {}
    for s in M.git("log", "--reverse", "--no-merges", "--format=%s", f"{at}..HEAD").split("\n"):
        if m := re.match(r"\d[\d.]*\d (\d+\.\d+\w*(?:[ ,+and]+\d+\.\d+\w*)*):? (.+)", s):
            got.setdefault(m.group(1), m.group(2))
    return "; ".join(f"{k} {v}" for k, v in got.items())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("version")
    ap.add_argument("--changelog", help="the row's text (default: the packages' commit lines)")
    ap.add_argument("--status", help="the row's last column")
    ap.add_argument("--date", help='the night\'s date, like "27 Dec 2026" (default: today)')
    ap.add_argument("--base", help="handed to merge_up")
    ap.add_argument("--no-tests", action="store_true")
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    new, old = a.version, M.version()
    if not re.fullmatch(r"\d+\.\d+\.\d+(\.\d+)?", new):
        ap.error(f"{new}: a version looks like 0.110.0")
    if [int(x) for x in new.split(".")] < [int(x) for x in old.split(".")]:
        ap.error(f"{new} is older than {old}")
    dirty = M.git("status", "--porcelain", "--untracked-files=no").strip()
    if dirty and new != old:
        raise SystemExit("uncommitted changes: commit them first, so that the version's own changes stand alone\n" + dirty[:800])
    stray = [x for x in M.git("ls-files", "--others", "--exclude-standard", "--", "brain", "lua").split() if x.endswith((".py", ".lua"))]
    if stray and new != old:
        raise SystemExit("files git doesn't know, which the lists would name: add or remove them first\n" + "\n".join(stray[:20]))
    today = datetime.date.today()
    date = a.date or f"{today.day} {today:%b} {today.year}"
    docs, exp, on, ho = ROOT / "docs", ROOT / "brain" / "expected_bridge.py", ROOT / "docs" / "overnight.md", ROOT / "handoff.md"
    page = docs / f"bench-{new}.md"
    print(f"release_prep: {old} -> {new}")
    if not BACK.search(M.read(on)):
        raise SystemExit("docs/overnight.md has no line \"## Back to <version>\": nothing is written; put it back first")
    due = {}                                   # everything is made before anything is written, the number written last
    if new != old:
        words = a.changelog or subjects(old) or "see the commits"
        text, head = M.read(ho), "| Version | Date | What changed | Status |\n| --- | --- | --- | --- |\n"
        if head not in text:
            raise SystemExit("handoff.md: the changelog's table isn't where it was")
        d = date.split()
        status = a.status or f"built, merged; not benched, not installed (`docs/bench-{new}.md`)"
        if f"\n| {new} | " not in text:
            due[ho] = text.replace(head, f"{head}| {new} | {d[1]} {d[0]} | {cell(words)} | {cell(status)} |\n", 1)
        due[on] = night_page(M.read(on), old, new, date)
        if not page.exists():
            rows = packages()
            due[page] = bench_page(new, old, rows)
            print(f"docs/{page.name}: {len(rows)} packages")
        due[exp] = re.sub(r'^(EXPECTED_BRIDGE_VERSION = ").*(")$', rf"\g<1>{new}\2", M.read(exp), flags=re.M)
    for p, text in due.items():
        M.write(p, text)
    code = M.main([x for x in ["--label", new, *(["--base", a.base] if a.base else []), *(["--no-tests"] if a.no_tests else [])]])
    back = BACK.search(M.read(docs / "overnight.md")).group(1)
    print("TO DO BY HAND\n"
          f"  docs/overnight.md: the way back goes to {back}: still the version the forts have installed? Its undo steps cover what {new} adds?\n"
          + (f"  docs/overnight.md: \"Back to {back}\" was left as it stood, it names the version before {back} as the one to leave: rewrite it for {new}\n"
             if back == old != new else "") +
          f"  docs/overnight.md: what {new} adds to a save; what is new on the first days\n"
          f"  docs/upgrade.md: does it still tell the step from {back} to {new}? tools/upgrade_replay.py on the forts' last reports\n"
          f"  docs/bench-{new}.md: which save and slot each scenario runs on\n"
          "  handoff.md: \"Where it stands\", and the changelog's row read once\n"
          "  the whole suite, once; then the commit")
    return code


if __name__ == "__main__":
    sys.exit(main())
