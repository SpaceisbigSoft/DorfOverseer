"""The ruler's dry night (0.111, package 4.6): everything of a live night but the call itself. No token is spent.

    python brain/ruler_dry.py <folder> <request.json>

is started by brain/ruler_call.py in the place of its own child (ruler_ask.COMMAND; the bench's `ruler_dry`, tests/
test_111_ruler_dry.py). It answers the request from the page that was sent, as a model would, or fails in the way the
folder's script says; it never imports a backend. Beside the request nothing is read but the script:

    <folder>/dry-script.json    ["good", "cut", ...] or {"cases": [...], "used": 9000}; missing: SCRIPT
    <folder>/dry-calls.jsonl    written: one line a call, what was asked and which case answered it

The cases (CASES): what a model or the road to it can do wrong, each once and then good answers till the cap.
No answer of a real model to these pages exists yet: the good ones are written after the reply format of
ruler_turn.FRONT, in the shapes such models are known to use (bare, in a code fence, with words before and after).
"""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

SCRIPT_FILE, CALLS_FILE = "dry-script.json", "dry-calls.jsonl"
USED = 9000                 # what a call is said to have cost: fort A's year, 236,566 tokens in 25 reviews
CASES = ("good", "fenced", "talk", "cut", "prose", "refusal", "foreign", "wrong_kind", "empty", "crash", "late", "unsigned",
         "gone", "limit", "overage", "refused_model", "taboo")
SCRIPT = ("good", "fenced", "cut", "prose", "refusal", "foreign", "wrong_kind", "talk", "empty", "crash", "unsigned", "gone", "refused_model", "taboo", "good")
# case: the queue's own words of a failure (ruler_call._subscription), and whether the provider's limit was reached
ERRORS = {"unsigned": ("not signed in", False), "gone": ("the service is overloaded", False),
          "refused_model": ("the model was refused", False),
          "limit": ("rate limit", True), "overage": ("overage", True)}
LATE_S = 3600


def rows(message: str, heading: str) -> list[dict]:
    """The lines of one part of the page that are objects."""
    out, inside = [], False
    for line in message.split("\n"):
        if line == heading:
            inside = True
        elif inside and not line.startswith("{"):
            break
        elif inside:
            out.append(json.loads(line))
    return out


def council(message: str, n: int = 0) -> dict:
    """The first two rows of the menu, their params' first values, and the first decree."""
    menu, orders = rows(message, "MENU"), rows(message, "DECREES")
    agenda = [{"row": r["id"], "name": f"Dry Hall {n + 1}{'AB'[i]}", "why": str(r.get("why_now") or "It is wanted.")[:120],
               "params": {k: v[0] for k, v in (r.get("params") or {}).items() if v}} for i, r in enumerate(menu[:2])]
    decrees = []
    for d in orders[:1]:
        pick = d.get("choices")
        decrees = [{"id": d["id"], "param": pick[0] if isinstance(pick, list) and pick else f"Dry Name {n + 1}"}]
    return {"agenda": agenda, "stance": "build", "decrees": decrees, "close": [], "line": f"The page was read, council {n + 1}.", "wish": ""}


def founding(message: str) -> dict:
    c = rows(message, "CHOICES")[0]
    return {"ambition": ["A night that costs nothing"], "obsession": "dry stone", "voice": "Dry.",
            "taboo": next(iter(c["taboos"])), "danger": "holds", "stance": "build",
            "grammar": {k: c[k][0] for k in ("shape", "stone", "motif", "spacing") if c.get(k)}, "plan": c["plan"][:6]}


def reply(case: str, kind: str, message: str, n: int, used: int = USED) -> dict | None:
    """What ruler_call's child writes for this case; None: nothing at all (it crashed)."""
    if case in ERRORS:
        error, limit = ERRORS[case]
        return {"text": "", "used": 0, "error": error, "limit": limit}
    if case == "crash":
        return None
    good = founding(message) if kind == "founding" else council(message, n)
    text = json.dumps(good, ensure_ascii=False)
    if case == "fenced":
        text = f"```json\n{json.dumps(good, indent=1)}\n```"
    elif case == "talk":
        text = f"The fort can afford one hall this season.\n\n{text}\n\nMay it stand."
    elif case == "cut":
        text = text[:len(text) * 2 // 3]
    elif case == "prose":
        text = "I would build a temple first, then see to the bolts."
    elif case == "refusal":
        text = "I'm sorry, but I can't help with that."
    elif case == "foreign":                      # well formed, but not from this page
        text = json.dumps({**good, "ambition": good.get("ambition"), "taboo": "no beards"} if kind == "founding" else {
            **good, "agenda": [{"row": "hall:palace", "name": "Palace", "why": "x", "params": {}}], "stance": "conquer",
            "decrees": [{"id": "kill:7", "param": "all"}], "close": [99]})
    elif case == "taboo":                        # (0.112) he breaks his own taboo: a founding with none, a council that lifts it
        text = json.dumps({**good, "taboo": "nothing is forbidden"}, ensure_ascii=False)
    elif case == "wrong_kind":
        text = json.dumps({"agenda": "a temple"} if kind != "founding" else {"ambition": 3})
    elif case == "empty":
        text = ""
    return {"text": text, "used": used, "error": None, "limit": False}


def _script(folder: Path) -> tuple[list, int]:
    try:
        d = json.loads((folder / SCRIPT_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = list(SCRIPT)
    d = d if isinstance(d, dict) else {"cases": d}
    cases = [c for c in d.get("cases") or [] if c in CASES]
    return cases or list(SCRIPT), d["used"] if type(d.get("used")) is int else USED


def main(folder: Path, request: Path) -> int:
    asked = json.loads(request.read_text(encoding="utf-8"))
    cases, used = _script(folder)
    calls = folder / CALLS_FILE
    try:
        n = len(calls.read_text(encoding="utf-8").splitlines())
    except OSError:
        n = 0
    case = cases[n] if n < len(cases) else "good"
    with calls.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": round(time.time(), 1), "n": n, "case": case, "kind": asked["kind"], "model": asked["model"],
                            "page": len(asked["message"].encode("utf-8"))}) + "\n")
    if case == "late":
        time.sleep(LATE_S)
    out = reply(case, asked["kind"], asked["message"], n, used)
    if out is None:
        return 1
    temporary = request.with_name("answer.tmp")
    temporary.write_text(json.dumps(out), encoding="utf-8")
    os.replace(temporary, request.with_name("answer.json"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1]), Path(sys.argv[2])) if len(sys.argv) == 3 else 2)
