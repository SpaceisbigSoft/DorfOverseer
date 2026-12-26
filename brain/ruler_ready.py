"""Is the ruler's live night ready? (0.112, package 4.6) What ruler_night.before adds to its list; no model is asked.

    offered(info)            the models the plan offers, from Claude Code's first handshake ([] where it doesn't say)
    models(who, rows)        (good, bad, notes) about the models the ruler will ask for
    loose(cfg)               the lines of config.json that would loosen the cap, or spoil the night
    four(good, bad, notes)   the four answers first, in plain words: sign-in, model, cap, subscription only
    menu(root)               what the ruler could begin in this fort now, from its newest kept report

    python brain/ruler_ready.py <a fort's folder in logs/forts>     that menu, alone (as JSON)
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ALIAS = ("fable", "opus", "sonnet", "haiku")
SEASONS = ("spring", "summer", "autumn", "winter")


# --- the model ------------------------------------------------------------------------------

def offered(info) -> list[dict]:
    """[{"value", "resolved", "name"}] of `models` in the handshake (SDKControlInitializeResponse); [] when it has none."""
    rows = info.get("models") if isinstance(info, dict) else None
    out = []
    for r in rows if isinstance(rows, list) else ():
        if isinstance(r, dict) and isinstance(r.get("value"), str):
            out.append({"value": r["value"], "resolved": str(r.get("resolvedModel") or ""), "name": str(r.get("displayName") or "")})
    return out


def _has(name: str, rows) -> bool:
    want = name.casefold()
    for r in rows:
        value, resolved, said = (r[k].casefold() for k in ("value", "resolved", "name"))
        if want in (value, resolved, value.partition("[")[0], resolved.partition("[")[0]):
            return True
        if want in ALIAS and (want in resolved or want in value or want in said):
            return True
    return False


def models(who: dict, rows) -> tuple[list, list, list]:
    if not rows:
        return [], [], ["models: Claude Code does not say which ones your plan offers; that is known when one answers"]
    out = [k for k, v in who.items() if not _has(v, rows)]
    if not out:
        return [f"models: your plan offers {' and '.join(dict.fromkeys(who.values()))} (Claude Code's own list, no tokens)"], [], []
    list_ = ", ".join(dict.fromkeys(r["value"] for r in rows))[:160]
    # (a full name an older program does not list may work all the same; both missing is no night)
    said = [f'"{who[k]}" (for {"the founding" if k == "founding" else "each council"})' for k in out]
    words = f"models: {' and '.join(said)} not on your plan's list ({list_})"
    if len(out) == len(who):
        return [], [words + ": put ruler_model_founding and ruler_model_council in config.json, with names from it"], []
    return [], [], [words + "; after a refusal the ruler asks its other model"]


# --- config.json ------------------------------------------------------------------------------

def loose(cfg: dict) -> list[str]:
    """What config.json would have to say, or not say, for the cap to hold as told."""
    def num(k):
        v = cfg.get(k)
        return v if type(v) in (int, float) else None
    out = []
    if cfg.get("ruler_hard_cap_on", True) is not True:
        out.append('no "ruler_hard_cap_on": false (the cap would hold a calendar day only, twice over midnight)')
    if num("ruler_window_h") is not None and num("ruler_window_h") < 20:
        out.append('no "ruler_window_h" under 20 (the cap is meant for any twenty hours)')
    if num("ruler_margin") is not None and num("ruler_margin") < 1:
        out.append('no "ruler_margin" under 1 (calls would be let in on too small a guess)')
    if str(cfg.get("ruler_dir") or "").strip():
        out.append('no "ruler_dir" line (the calls are counted in one place for the whole PC; this check would look in another)')
    if cfg.get("ruler_patient_on", True) is not True:
        out.append('no "ruler_patient_on": false (a refused model would be asked again and again)')
    if num("ruler_council_days") is not None and num("ruler_council_days") < 20:
        out.append('no "ruler_council_days" under 20 (the tokens would be gone in an hour or two)')
    return out


# --- the four answers ---------------------------------------------------------------------------

def four(good, bad, notes) -> list[str]:
    """The four things asked before a token may go, each in one line; what stands behind each is in the list below."""
    def state(*heads, doubt=()):
        def of(rows, words):
            return [x for x in rows if any(w in x for w in words)]
        if of(bad, heads):
            return "NOT IN ORDER"
        if doubt and of(notes, doubt):
            return "in order for now, with a doubt (see below)"
        return "in order"
    sign = state("sign-in: ", doubt=("sign-in ends", "`claude auth status`"))
    who = state("models: ", doubt=("models: ",))
    cap = state("pc_token_cap", "ruler_day_share", "ruler_hard_cap_on", "ruler_window_h", "ruler_margin", "ruler_council_days", "ruler_dir", "purse: ",
                "no settings", "config.json is ", "config.json was ", "config.json holds")
    pays = state("strategist_backend", "API key", "claude.ai sign-in", "claude-agent-sdk", "config.json is ", "config.json was ")
    if pays == "in order" and sign == "NOT IN ORDER":
        pays = "not known until the sign-in is in order"
    return [f"  Sign-in:               {sign}", f"  Model:                 {who}", f"  Cap (150,000 / 20 h):  {cap}",
            f"  Subscription only:     {pays}"]


# --- the menu -------------------------------------------------------------------------------------

def newest(fort: Path):
    """The fort's newest kept season report, or None."""
    def when(p):
        y, _, season = p.stem.partition("-")
        return (int(y), SEASONS.index(season)) if y.isdigit() and season in SEASONS else (-1, 0)
    files = [p for p in (fort / "states").glob("*.json") if when(p)[0] >= 0]
    return max(files, key=when, default=None)


def look(fort: Path) -> dict:
    """{"report", "may": [titles], "waits": [[title, why]], "danger", "steps"}: read by the real catalogue with the fort's own memory.
    `idle`: works that "may begin" but for which this version has no step to send (none is expected)."""
    import memstore
    import planner
    import ruler_catalog as cat
    import ruler_gate as gate
    import ruler_lease as lease
    import ruler_loop
    from digest import normalize
    from planner_core import abs_tick
    path = newest(fort)
    if path is None:
        return {"why": "no kept report yet (one is written each season)"}
    report = json.loads(path.read_text(encoding="utf-8"))
    kinds = json.loads((fort / "memory.json").read_text(encoding="utf-8"))["kinds"]
    from dfhack import read_config
    mine = {k: v for k, v in read_config().items() if k.startswith("ruler_") and k != "ruler_mode"}
    with gate._clock():
        m, s = memstore._from_texts({k: v for k, v in kinds.items() if k in memstore.KINDS and isinstance(v, str)})[0], normalize(report)
        planner.note_cycle(s, m)
        cfg = {**planner.PLANNER_CONFIG, **cat.RULER_CONFIG, **mine, "ruler_mode": "scripted"}
        book = lease.book({})
        rows, now = cat.menu(s, m, book, cfg), abs_tick(s)
        may, waits, idle = [], [], []
        for r in rows:
            ok, why = lease.can_open(book, r, now, cfg)
            if not ok:
                waits.append([r["title"], "; ".join(r["blockers"]) or why])
                continue
            may.append(r["title"])
            if r["levers"][0] == "place:ruler" and not ruler_loop.danger(s, m):
                e = {"id": 1, "state": "open", "opened": now, "did": 0, "name": r["title"], "params": {k: v[0] for k, v in r["params"].items() if v},
                     **{k: r[k] for k in ("kind", "measure", "target", "title")}, "row": r["id"], "start": r["now_value"]}
                if not cat.push(s, m, e, cfg, [], None):
                    idle.append(r["title"])
        from ruler_place import danger
        return {"report": path.stem, "may": may, "waits": waits, "idle": idle, "danger": str(danger(s, m) or "")}


def menu(root: Path, wait_s: float = 90) -> tuple[list, list]:
    """(good, notes). In a process of its own, with a logs folder of its own: the fort's files are only read."""
    forts = [p for p in (Path(root) / "logs" / "forts").glob("*") if (p / "memory.json").is_file()]
    if not forts:
        return [], []                          # (a fort not played yet: nothing to say)
    fort = max(forts, key=lambda p: (p / "memory.json").stat().st_mtime)
    tool = Path(root) / "brain" / "ruler_ready.py"      # (its own config.json and version)
    with tempfile.TemporaryDirectory(prefix="ruler-ready-", ignore_cleanup_errors=True) as tmp:
        env = {**os.environ, "DFAI_LOG_DIR": tmp, "DFAI_STRATEGIST_SHADOW": "0", "PYTHONIOENCODING": "utf-8"}
        try:
            out = subprocess.run([sys.executable, str(tool if tool.is_file() else Path(__file__).resolve()), str(fort)], capture_output=True, timeout=wait_s, env=env,
                                 stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
            d = json.loads(out.decode("utf-8", "replace").strip().split("\n")[-1])
        except (OSError, ValueError, subprocess.SubprocessError):
            return [], ["its menu could not be looked at (the fort's report or memory was not read)"]
    if d.get("why"):
        return [], [f"its menu is not known: {d['why']}"]
    notes = []
    if d["danger"]:
        notes.append(f"in the report of {d['report']} the fort was in danger ({d['danger']}): the ruler waits until that is over")
    if d["idle"]:
        notes.append("on its menu, but nothing would be sent for it now: " + ", ".join(d["idle"]))
    if not d["may"]:
        why = "; ".join(f"{t}: {w}" for t, w in d["waits"][:4]) or "no row at all"
        return [], [*notes, f"NOTHING on its menu could begin in the report of {d['report']} ({why}): it would be asked for nothing"]
    line = f"menu: {len(d['may'])} work(s) could begin in the report of {d['report']}: " + ", ".join(d["may"])
    return ([line], notes) if len(d["may"]) > 1 else ([], [*notes, line + ". One alone is no choice"])


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    print(json.dumps(look(Path(sys.argv[1]))))
