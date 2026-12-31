"""Numbered probe results from marked, checkpointed bench trials."""

from math import isfinite

from util import as_dict as _d

KIND = "probe_services"
VERDICTS = {"pass": "SHOWN", "fail": "NOT SHOWN", "void": "VOID"}


def scene(code, family, trial, about, days, needs, **extra):
    return {"about": about, "probe_code": code, "stage": (KIND, {"family": family, "trial": trial}),
            "when": {"day": 0}, "days": days, "ask": {KIND: True}, "rule": {
                "kind": KIND, "trial": trial, "needs": needs}, **extra}


def number(v):
    return type(v) in (int, float) and isfinite(v)


def judge(tr, rule, final):
    facts = _d(tr.last.get(KIND))
    staged = _d(tr.staged_reply.get("identity"))
    if not facts:
        return ("void", ["no native probe readback"]) if final else None
    if facts.get("trial") != rule["trial"] or not staged or any(facts.get(k) != staged.get(k) for k in ("site", "load", "start")):
        return "void", ["the observation did not match the staged site, load and start tick"]
    if facts.get("void"):
        return "void", [str(facts["void"])]
    if not number(facts.get("now")) or facts["now"] <= staged.get("start", facts["now"]):
        return ("void", ["the game did not progress after staging"]) if final else None
    nums = dict(_d(facts.get("numbers")))
    transition = _d(tr.staged_reply.get("checkpoint_transition"))
    if transition and rule["trial"] == "recovery":
        if transition.get("outcome") != "pass" and final:
            return "void", ["checkpoint restart unproved: " + ". ".join(transition.get("reasons") or ())]
        nums.update(checkpoint_tick=transition.get("at"), new_cycles=transition.get("new_cycles"))
    missing = [key for key in rule["needs"] if not number(nums.get(key))]
    if missing:
        return ("void", [facts.get("read_error") or "unread native evidence " + ", ".join(missing)]) if final else None
    failed = [key for key, need in rule["needs"].items() if (nums[key] != 0 if need is None else nums[key] < need)]
    if not failed:
        return "pass", ["native evidence reached every required check"]
    return ("fail", ["native readings fell short for " + ", ".join(failed)]) if final else None


KINDS = {KIND: judge}


def stamp(out, sc, facts=None):
    code = sc.get("probe_code")
    if not code or out.get("outcome") not in VERDICTS:
        return
    f = _d(facts)
    nums = {k: v for k, v in _d(f.get("numbers")).items() if number(v)}
    for k in ("site", "start", "now", "fps"):
        if number(f.get(k)):
            nums[k] = f[k]
    nums["reads"] = f["reads"] if number(f.get("reads")) else 0
    out["probe_facts"] = f or None
    readings = " ".join(f"{k}={v}" for k, v in sorted(nums.items()))
    reason = ". ".join(str(r) for r in out.get("reasons", ())).replace("\r", " ").replace("\n", " ")
    out["probe_line"] = f"{code} {VERDICTS[out['outcome']]}: {readings}" + (f". {reason}" if reason else "")


def fake_stage(slot, q):
    if slot.play == "void":
        return {"ok": False, "rejected": True, "never": True, "error": "fixture unavailable on this fake checkpoint"}
    if q.get("dry"):
        return {"ok": True, "dry_run": True, "what": KIND}
    slot._do(KIND)
    slot.stage_at = slot.abs()
    slot.probe_identity = {"load": "fake B copy", "site": 7, "start": slot.stage_at}
    return {"ok": True, "what": KIND, "identity": slot.probe_identity}


def fake_facts(slot, rule):
    if slot.stage_at is None:
        return {}
    nums = {key: need if need is not None else 0 for key, need in rule["needs"].items()}
    if slot.play == "fail":
        key, need = next(reversed(rule["needs"].items()))
        nums[key] = 1 if need is None else need - 1
    return {"trial": rule["trial"], **slot.probe_identity, "now": slot.abs(), "fps": 80, "reads": 1, "numbers": nums}
