"""(0.118, 3.10 and 10.2) Which rules never acted, why, and the test that wakes each: one table.

    python tools/idle_rules.py                                  # what stands on no list; exit 1 with any
    python tools/idle_rules.py --journals <folder> ...          # read every journal*.jsonl below: the rules that acted go into tests/fixtures/f118/acted-rules.json
    python tools/idle_rules.py --md docs/idle-rules-0118.md     # the table
    python tools/idle_rules.py --flips <folder> ...             # the objects set to and fro, by the last report of each fort (states/*.json)

A rule "acted" when a journal of a real game holds one decision of it that the game answered with "ok". One only ever
refused stands apart. The reasons are brain/planner_waits.py's (WAITS): what each waits for, and its test.
Rules are read from the source: every Proposal("name", ...), a name through a constant of the file, and DYNAMIC
(names put together at run time). Nothing is deleted by this tool: PROPOSED below is a list for the owner.
"""

from __future__ import annotations

import argparse
import ast
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BOOK = ROOT / "tests" / "fixtures" / "f118" / "acted-rules.json"
DYNAMIC = {"defence_line", "defence_refuge", "defence_room", "defence_bolts", "crafts_dyes", "crafts_toys", "crafts_porcelain",
           "bees_tend", "sheltered_hives_recall"}
NO_RULE = {"strategist"}              # the old AI's reviews, no rule of the planner (docs/clear-out-plan.md, part A)
WORDS = {"occasion": "Its danger or lack did not come", "settled": "All is as it wants already", "gated": "Another step must come first",
         "character": "Another fort type's", "map": "These maps can't have it", "off": "Its switch is off", "shadowed": "Another rule gets there first",
         "held": "Proposed, and held by the cycle's limits", "dead": "Can't come true in an unattended fort"}
# for the owner: what could go, with the thing it serves. Nothing here is taken out without his word
PROPOSED = (
    (("gate",), "waits for a lever a player named \"AI gate\"; nobody is at the keyboard"),
    (("moon_cell", "were_cells"), "the two old were systems beside the vault, kept as its stand-in for 14 days of failure; 209 stays, no breakout. Only if you want no stand-in"),
    (("disposal_empty", "disposal_melt_order"), "each was to go if a long run of 0.110 did not wake it, and none did. The dump held 12 things at most, not the 150 it wants; the melt order follows marks that `melt_spare` now makes"),
    (("bait_parts", "bait_room", "ambush_arm", "ambush_build", "ambush_parts"), "two of the three traps for one beast; the falling slab is the one to be finished. Only when the slab has caught a beast"),
    (("cartline", "cartline_cart", "cartline_stop"), "one minecart line, off since it was made; its night has never been planned (9.5)"),
    (("bees_order", "bees_place", "bees_tend"), "off since it was made; wild bees near the way in were seen in 3 of 47 reports"),
)


def rules() -> set:
    """Every rule name the planner can propose."""
    if str(ROOT / "tools") not in sys.path:
        sys.path.insert(0, str(ROOT / "tools"))
    from replay_states import tree_rules
    names = tree_rules(ROOT) | DYNAMIC
    for f in sorted((ROOT / "brain").rglob("*.py")):
        try:
            code = ast.parse(f.read_text(encoding="utf-8"))
        except (SyntaxError, UnicodeDecodeError):
            continue
        const = {n.targets[0].id: n.value.value for n in code.body if isinstance(n, ast.Assign) and len(n.targets) == 1
                 and isinstance(n.targets[0], ast.Name) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str)}
        for n in ast.walk(code):
            if not (isinstance(n, ast.Call) and getattr(n.func, "id", getattr(n.func, "attr", None)) == "Proposal" and n.args):
                continue
            a = n.args[0]
            if isinstance(a, ast.Name) and a.id in const:
                names.add(const[a.id])
            elif isinstance(a, ast.IfExp):
                names |= {x.value for x in (a.body, a.orelse) if isinstance(x, ast.Constant) and isinstance(x.value, str)}
    return names - NO_RULE


def read_journals(paths) -> dict:
    """{rule: [times done, times refused]}"""
    got: dict = defaultdict(lambda: [0, 0])
    for p in paths:
        for f in sorted(Path(p).rglob("journal*.jsonl")):
            with f.open(encoding="utf-8", errors="replace") as h:
                for line in h:
                    if '"decision"' not in line:
                        continue
                    try:
                        d = json.loads(line)
                    except ValueError:
                        continue
                    if isinstance(d, dict) and d.get("kind") == "decision" and isinstance(d.get("rule"), str):
                        r = d.get("result")
                        got[d["rule"]][0 if isinstance(r, dict) and r.get("ok") is True else 1] += 1
    return dict(got)


def waits() -> tuple[dict, dict]:
    if str(ROOT / "brain") not in sys.path:
        sys.path.insert(0, str(ROOT / "brain"))
    from planner_waits import ACTED, WAITS
    return WAITS, ACTED


def sort(book: dict) -> dict:
    """{idle: names, refused: names, woke: names on WAITS that acted since, unlisted: idle ones without a reason}"""
    w, a = waits()
    every = rules()
    asked = {r for r in a if ", refused: " in a[r][2]}           # on ACTED for what the game said, which was no
    done = {r for r, n in book.items() if n[0]} | set(a) - asked
    idle = every - done
    refused = {r for r in idle if book.get(r) or r in asked}
    return {"every": every, "idle": idle, "refused": refused, "woke": {r for r in w if book.get(r, [0])[0]},
            "unlisted": idle - refused - set(w)}


def md(book: dict) -> str:
    w, a = waits()
    x = sort(book)
    n = Counter(w[r][0] for r in x["idle"] if r in w)
    out = ["# The rules that never acted (0.118)", "",
           f"Written by `tools/idle_rules.py --md` from {len(x['every'])} rules, the journals of four forts of the night of 24 Dec (0.109) and of the games of 26 Dec "
           "(0.115 and 0.116: fourteen runs, six fort types). Don't edit: the reasons live in `brain/planner_waits.py`.", "",
           f"**{len(x['idle'])} have not acted in any game yet**; each has its reason here, and all but those only ever refused a test that makes it act. {len(set(a) - x['refused'])} of the old list acted since.", "",
           "| Why | Rules |", "| --- | --- |"]
    out += [f"| {WORDS[k]} (`{k}`) | {c} |" for k, c in n.most_common()]
    if x["refused"]:
        out.append(f"| Asked, and refused every time | {len(x['refused'])} |")
    if x["unlisted"]:
        out.append(f"| **On no list** | {len(x['unlisted'])} |")
    out += ["", "## Proposed for deletion (a list only: nothing goes without the owner)", "", "| Rules | Why |", "| --- | --- |"]
    out += [f"| {', '.join(f'`{r}`' for r in rs)} | {why} |" for rs, why in PROPOSED]
    for k in WORDS:
        rows = sorted(r for r in x["idle"] if r in w and w[r][0] == k)
        if rows:
            out += ["", f"## {WORDS[k]}", "", "| Rule | Waits for | Test |", "| --- | --- | --- |"]
            out += [f"| `{r}` | {w[r][1].replace('|', '/')} | `test_{w[r][2]}` |" for r in rows]
    if x["refused"]:
        out += ["", "## Asked, and refused every time", "", "| Rule | Refusals | What the game said |", "| --- | --- | --- |"]
        out += [f"| `{r}` | {book.get(r, [0, '?'])[1]} | {REFUSED.get(r, '')} |" for r in sorted(x["refused"])]
    out += ["", "## Acted since the list was first made", "", "| Rule | What it did | Test |", "| --- | --- | --- |"]
    out += [f"| `{r}` | {a[r][2].replace('|', '/')} | `test_{a[r][1]}` |" for r in sorted(set(a) - x["refused"])]
    return "\n".join(out) + "\n"


# the refusals read by hand (26 Dec): right as they are, or what would mend them
REFUSED = {
    "calm_burrow": "no free bedroom with drink in reach, for one in a tantrum",
    "cave_in_dig_out": "no open ground of theirs to come up to, for one walled in (0.110)",
    "captain_relief": "\"nobody else in the squad\": the captain of a squad of one. `squad_merge` puts him into another squad five days later: right",
    "care_feed": "\"everybody already does this\" (0.109; not asked since)",
    "cavern_farm": "\"not where the citizens can walk\": sealed caverns",
    "cleanup": "\"that gate is under rock: part of the fort, kept\"",
    "cups_home": "\"no indoor finished goods pile with room\" (0.109, 23 times; not asked since)",
    "defence_line": "\"the narrow place behind it is a stair\": fort B can't have one; the bench alone asks",
    "food_store_level": "\"already 5 unfinished building projects\"",
    "mission_way": "that gate was not shut by the AI",
    "mood_shells": "\"no workshop hall has a free 3x3 for a Fishery\"",
    "slaughter": "\"no spare tame animal\" (three or more of a kind), for soap",
    "tantrum_soldier": "\"the squad is out on orders\"",
    "way_in": "\"nobody can stand at ...\" (0.109, 118 times; not asked since)",
    "waterworks_magma": "\"no solid rock between the magma and a workshop site\": the map",
    "waterworks_moat": "\"the river's water is not one level under the ground\": the map",
}


def flips(paths) -> dict:
    """{fort's folder: [(object, times set back within 28 days, in the last year)]} from its newest report."""
    out = {}
    for p in paths:
        newest: dict = {}
        for f in Path(p).rglob("states/*.json"):
            try:
                s = json.loads(f.read_text(encoding="utf-8"))
                at = s["date"]["year"] * 403200 + s["date"]["tick"]
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if at > newest.get(f.parent, (-1, None))[0]:
                newest[f.parent] = (at, s)
        for d, (_, s) in newest.items():
            b = s.get("action_book")
            if isinstance(b, dict):
                out[str(d.parent)] = [(r["key"], r["n"]) for r in b.get("flips") or [] if isinstance(r, dict) and "key" in r and isinstance(r.get("n"), int)]
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--journals", nargs="+")
    ap.add_argument("--flips", nargs="+")
    ap.add_argument("--md")
    o = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if o.flips:
        got = flips(o.flips)
        for d, rows in sorted(got.items()):
            print(f"{max([n for _, n in rows] or [0])} at most  {', '.join(f'{k} {n}' for k, n in rows) or 'nothing set back'}  {d[-60:]}")
        worst = max([n for rows in got.values() for _, n in rows] or [0])
        print(f"the most: {worst} a year (the plan: under 5)")
        return 0 if got and worst < 5 else 1
    if o.journals:
        BOOK.parent.mkdir(parents=True, exist_ok=True)
        BOOK.write_text(json.dumps(dict(sorted(read_journals(o.journals).items())), indent=0) + "\n", encoding="utf-8")
    book = json.loads(BOOK.read_text(encoding="utf-8"))
    if o.md:
        Path(o.md).write_text(md(book), encoding="utf-8")
    x = sort(book)
    print(f"{len(x['every'])} rules, {len(x['idle'])} never acted, {len(x['refused'])} of them asked and always refused")
    for k, say in (("unlisted", "never acted and on no list (brain/planner_waits.py WAITS: its reason and its test)"), ("woke", "on WAITS, and acted since: they belong to ACTED")):
        if x[k]:
            print(f"{say}: " + ", ".join(sorted(x[k])))
    return 1 if x["unlisted"] or x["woke"] else 0


if __name__ == "__main__":
    sys.exit(main())
