"""(0.117) The morning page of a night of the queue: which job each fort was, with what switches and fort type, how the job
itself ended, and whether what it was played for was seen. Without it a job that never started was missing from the page
without a word, and twenty copies of one save stood there as "scn-20261226...".

read(folder)          the jobs of a night's folder (summary.json: its rows, its plan)
label(forts, jobs)    each fort named after its job (the journal lies in the logs the job's row names)
blocks(forts, jobs)   the page's part: the jobs, then "What was to be seen"
A plan's "look": {"captain_relief": "a captain relieved"} is counted in the job's own journal: a rule of the AI's, an
action, or a kind of row by that name. 0 is not a fail: the night may have had no occasion.
"""

from __future__ import annotations

import json
from pathlib import Path

import night_plan


def _night_id(r: dict) -> str:
    slot = str(r.get("slot"))
    return f"{slot}{'-' if slot[-1:].isdigit() else ''}{r.get('job')}"      # (slot A1's job 1 is not slot A's job 11)


def read(folder) -> list[dict]:
    d = json.loads((Path(folder) / "summary.json").read_text(encoding="utf-8"))
    plan = {str(s.get("name") or i + 1): s.get("jobs") or [] for i, s in enumerate((d.get("plan") or {}).get("slots") or [])}
    out = []
    for r in d.get("rows") or []:
        jobs = plan.get(str(r.get("slot"))) or []
        j = jobs[r["job"] - 1] if 0 < r.get("job", 0) <= len(jobs) else {}
        cfg = j.get("config") if isinstance(j.get("config"), dict) else {}
        out.append({"id": _night_id(r), "name": str(j.get("name") or r.get("kind")), "kind": r.get("kind"), "preset": j.get("preset"),
                    "on": cfg.get("switches_on") or [], "off": cfg.get("switches_off") or [], "look": j.get("look") or {}, "outcome": r.get("outcome"),
                    "why": str(r.get("why") or ""), "years": r.get("years"), "wanted": night_plan.days(j),
                    "deaths": r.get("deaths"), "trouble": [str(x) for x in r.get("trouble") or []], "logs": [str(x) for x in r.get("logs") or []]})
    return out


def _under(folder, logs) -> bool:
    try:
        here = Path(folder).resolve()
        return any(here.is_relative_to(Path(x).resolve()) for x in logs)
    except OSError:
        return False


def label(forts: list[dict], jobs: list[dict]) -> None:
    for j in jobs:
        mine = [f for f in forts if _under(f["folder"], j["logs"])]
        for i, f in enumerate(mine):
            f["label"] = f"{j['id']} {j['name']}" + (f"-{i + 1}" if i else "")
            f["job"] = j["id"]


def _times(forts: list[dict], what: str) -> tuple[int, int]:
    """(how often it was done, how often refused)."""
    did = no = 0
    for f in forts:
        q = f["rules"].get(what)
        if q:
            did, no = did + q["ok"], no + q["refused"] + q["lost"]
        else:
            did += sum(r["types"].get(what, 0) for r in f["rules"].values()) or f.get("kinds", {}).get(what, 0)
    return did, no


def blocks(forts: list[dict], jobs: list[dict]) -> list:
    bad = [j for j in jobs if j["outcome"] not in ("done", "pass")]
    b: list = [("h2", "The night's jobs"),
               ("p", f"{len(jobs)} jobs, {len(jobs) - len(bad)} of them played as planned."
                     + (" The others: " + "; ".join(f"**{j['id']} {j['name']}** ({j['outcome']}): {j['why'][:200] or 'no word why'}" for j in bad) + "." if bad else ""))]
    rows, seen = [], []
    for j in jobs:
        mine = [f for f in forts if f.get("job") == j["id"]]
        got = None if j["years"] is None else round(j["years"] * 336)
        # what the overseer itself said it switched on, and the fort type the game took: a plan is only a wish
        lost = [n for n in j["on"] if mine and not any(n in f.get("tried", []) for f in mine)]
        took = [p for f in mine for p in f.get("presets", [])]
        note = [f"NOT switched on: {', '.join(lost)}"] if lost else []
        if j["preset"] and mine and j["preset"] not in took:
            note.append(f"the game was never seen to take {j['preset']}")
        if j["logs"] and not mine and j["kind"] in ("long", "drill", "fort"):
            note.append("no journal: the AI never played it")
        rows.append([f"{j['id']} {j['name']}", j["outcome"], f"{'-' if got is None else got}" + (f" of {j['wanted']:g}" if j["wanted"] else ""),
                     "-" if j["deaths"] is None else j["deaths"], j["preset"] or "as saved", ", ".join([*j["on"], *(f"without {n}" for n in j["off"])]) or "-",
                     "; ".join(note + j["trouble"])[:400] or "-"])
        for what, words in j["look"].items():
            did, no = _times(mine, what)
            seen.append([f"{j['id']} {j['name']}", words, what, did, no or "-"])
    b.append(("table", ["Job", "Ended", "Game days", "Dead", "Fort type", "Switches", "Trouble"], rows))
    if seen:
        b += [("h2", "What was to be seen"), ("p", "Counted in each job's journal; whether it went well stands in docs/unseen.md's column \"Good\". 0: it did not come up, or it "
                                                   "was never asked."),
              ("table", ["Job", "What", "In the journal", "Done", "Refused"], sorted(seen, key=lambda r: (r[3] > 0, r[0])))]
    return b
