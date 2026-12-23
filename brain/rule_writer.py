"""The offline rule-writer (Phase 14 §5 step 1; 30 Nov 2026): a finished run
read (run_digest.py), one question to the model, its answer checked into
experiment specs (experiment.py) that a chat runs 3 against 3. The scripts
keep running the forts; nothing here acts in a game.

    python brain/rule_writer.py prompt <fort logs dir> [--keeper-log ...] [--since ...] [--hours N]
        writes logs/rule-writer/prompt-<time>.md and says its size: no tokens
    python brain/rule_writer.py parse <answer.json|.txt> [--noise f6-noise.json]
        the answer checked: each proposal's spec and its problems (experiment.check)
    python brain/rule_writer.py ask <fort logs dir> ... --noise f6-noise.json --spend-tokens
        sends the prompt once (the subscription backend, no tools) and parses the
        answer. The noise file is read first: without a usable one nothing is
        sent (no answer could become a spec that may run). Only with --spend-tokens AND config.json "rule_writer_tokens": true
        (the player's yes; the token rules: subscription only, no extra usage).

What the model may propose (the guardrails, handoff-ai.md §5):
  * numbers: an `adjust` arm within ADJUST_BOUNDS, run as an experiment (a spec);
  * rule code: words only ("idea"), for a chat to build and test as any round;
  * never a hold of a rule that keeps dwarves alive, never a cheat-capable tool.
Deaths are the measure that can't be redefined: a spec's primary or guard is
always one of experiment.MEASURES, and the thirst deaths and tps are guards.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import experiment as X  # noqa: E402
import run_digest as RD  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "logs" / "rule-writer"
MAX_PROPOSALS = 3
DEFAULT_GUARDS = [{"measure": "deaths_thirst", "better": "lower"}, {"measure": "tps", "better": "higher"}]

INSTRUCTIONS = """You review one finished run of an AI that plays Dwarf Fortress through scripts.
You do not play. You read the run's digest and propose at most %(n)d changes, each to be tested on
six identical forts, three with the change and three without, before it is kept.

Answer with JSON only:
{"proposals": [
  {"kind": "adjust", "why": "<the digest lines it answers, in a sentence>",
   "adjust": {"<one of the tunable numbers>": <number within its bounds>},
   "primary": {"measure": "<one of: %(measures)s>", "better": "lower|higher", "min_effect": <number>},
   "hypothesis": "<what should change, in one sentence>"},
  {"kind": "idea", "why": "...", "rule": "<the rule's name from the digest>",
   "idea": "<a change to the rule's logic, in words: what it should do and when>"}
]}
Rules: one number per adjust proposal; numbers only within the bounds given; deaths are judged by
class, never as one total; prefer the largest death class and the quiet rules; no proposal that
holds or weakens a rule that keeps dwarves alive (drink, food, the cavern seal, the gates, the
alarm); no proposal of tools that create units, reset needs or run code in the game. If nothing
in the digest calls for a change, answer {"proposals": []}."""


def instructions(version: int = X.DEATH_CLASS_VERSION) -> str:
    """`version`: the death classes the answer's measures may name (the noise's)."""
    return INSTRUCTIONS % {"n": MAX_PROPOSALS, "measures": ", ".join(X.measures_for(version))}


def noise_version(noise) -> int:
    """The death_class version of a noise file (or dict); ValueError when it
    can't be read or holds no range, so no token is spent on a dead answer."""
    doc = X._noise_doc({"noise": str(noise) if isinstance(noise, Path) else noise})
    if not isinstance(doc, dict):
        raise ValueError(f"the noise file can't be read: {noise}")
    v = doc.get("_death_class_version", 1)
    if v not in X.DEATH_CLASS_VERSIONS:
        raise ValueError(f"the noise was read with death_class version {v!r}, unknown here")
    if not any(X._noise_for({"noise": doc}, m, k) is not None
               for m in X.measures_for(v) for k in (doc.get(m) if isinstance(doc.get(m), dict) else {})):
        raise ValueError("the noise file holds no range for any measure")
    return v


def prompt(dg: dict, fort: str = "") -> str:
    return RD.markdown(dg, fort)


def _json_of(text: str):
    """The answer's JSON object: the first that holds "proposals", whatever
    prose (braces too) stands before or after it."""
    text, at, first = text or "", 0, None
    dec = json.JSONDecoder()
    while (at := text.find("{", at)) >= 0:
        try:
            d, end = dec.raw_decode(text, at)
        except ValueError:
            at += 1
            continue
        if "proposals" in d:
            return d
        first, at = first or d, end
    if first is None:
        raise ValueError("no JSON object in the answer")
    return first


def specs_from(answer, base: str = "region4", preset: str = "War-hold", noise=None,
               written: str | None = None) -> list[dict]:
    """The answer's proposals as experiment specs (adjust) or ideas, each with
    its problems: [{kind, spec|idea, problems}]."""
    data = answer if isinstance(answer, dict) else _json_of(answer)
    out = []
    written = written or datetime.now().strftime("%Y-%m-%d %H:%M")
    props = data.get("proposals") if isinstance(data, dict) else None
    if not isinstance(props, list):
        return [{"kind": "error", "problems": ["no 'proposals' list in the answer"]}]
    for i, p in enumerate(props[:MAX_PROPOSALS]):
        if not isinstance(p, dict):
            out.append({"kind": "error", "problems": [f"proposal {i + 1} is not an object"]})
            continue
        if p.get("kind") == "idea":
            probs = [] if p.get("idea") and p.get("rule") else ["an idea names its rule and says the change"]
            out.append({"kind": "idea", "idea": {k: p.get(k) for k in ("rule", "idea", "why")}, "problems": probs})
            continue
        adj = p.get("adjust") if isinstance(p.get("adjust"), dict) else {}
        name = "arm-" + "-".join(f"{k}{v}" for k, v in adj.items())[:40] if adj else "arm"
        prim = dict(p["primary"]) if isinstance(p.get("primary"), dict) else {}
        prim.setdefault("mark_h", 24)
        spec = {"id": f"rw-{datetime.now():%m%d%H%M}-{i + 1}", "written": written, "base": base, "preset": preset,
                "hypothesis": str(p.get("hypothesis") or "")[:300], "why": str(p.get("why") or "")[:300],
                "arms": {"control": {}, name: {"adjust": adj}}, "seed": i + 1, "slots": None,
                "marks_h": [6, 12, 24], "primary": prim, "guards": list(DEFAULT_GUARDS), "noise": noise}
        probs = X.check(spec)
        if p.get("primary") and not isinstance(p["primary"], dict):
            probs.append("primary is an object: measure, better, min_effect")
        if len(adj) != 1:
            probs.append("one number per proposal")
        out.append({"kind": "adjust", "spec": spec, "problems": probs})
    return out


def _allowed() -> bool:
    try:
        cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return False
    return cfg.get("rule_writer_tokens") is True


def ask(dg: dict, fort: str = "", version: int = X.DEATH_CLASS_VERSION):
    """One call through the subscription backend (no tools), only when allowed."""
    if not _allowed():
        raise PermissionError('config.json "rule_writer_tokens" is not true: the player has not allowed tokens')
    import backends
    cfg = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    be = backends.SubscriptionBackend(cfg)
    return be.ask(instructions(version), prompt(dg, fort), important=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for c in ("prompt", "ask"):
        p = sub.add_parser(c)
        p.add_argument("folder")
        p.add_argument("--keeper-log")
        p.add_argument("--since")
        p.add_argument("--hours", type=float)
        p.add_argument("--noise", help="the F6 noise file (experiment.py noise); ask needs it")
        if c == "ask":
            p.add_argument("--spend-tokens", action="store_true")
    p = sub.add_parser("parse")
    p.add_argument("answer")
    p.add_argument("--noise")
    a = ap.parse_args(argv)
    if a.cmd == "parse":
        res = specs_from(Path(a.answer).read_text(encoding="utf-8"), noise=a.noise)
        print(json.dumps(res, indent=1, ensure_ascii=False))
        return 0 if all(not r["problems"] for r in res) else 1
    from datetime import timedelta
    since = datetime.fromisoformat(a.since) if a.since else None
    until = since + timedelta(hours=a.hours) if (since and a.hours) else None
    version = X.DEATH_CLASS_VERSION
    if a.noise or (a.cmd == "ask" and a.spend_tokens):
        try:
            if not a.noise:
                raise ValueError("--noise not given")
            version = noise_version(a.noise)
        except ValueError as e:
            print(f"{a.cmd}: {e}: nothing sent")
            return 2
    dg = RD.digest(a.folder, a.keeper_log, since, until, version)
    fort = Path(a.folder).name
    text = prompt(dg, fort)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    (OUT_DIR / f"prompt-{stamp}.md").write_text(instructions(version) + "\n\n---\n\n" + text, encoding="utf-8")
    est = (len(instructions(version)) + len(text)) // 4
    if a.cmd == "prompt":
        print(f"prompt written: {OUT_DIR / f'prompt-{stamp}.md'} (about {est} tokens in; no tokens spent)")
        return 0
    if not a.spend_tokens:
        print("ask: --spend-tokens not given: nothing sent")
        return 2
    reply = ask(dg, fort, version)
    (OUT_DIR / f"answer-{stamp}.txt").write_text(reply.text, encoding="utf-8")
    try:
        res = specs_from(reply.text, noise=str(Path(a.noise).resolve()))
    except ValueError as e:                  # (the answer itself is kept in answer-<time>.txt)
        res = [{"kind": "error", "problems": [str(e)]}]
    (OUT_DIR / f"proposals-{stamp}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"answer: {reply.budget_tokens} tokens; {len(res)} proposal(s); written to {OUT_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
