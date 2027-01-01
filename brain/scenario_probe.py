"""Numbered evidence from native scenes on the bench's separate save copies."""

from util import as_dict


def entry(code, name, about, days, needs):
    return {"probe_code": code, "about": about, "stage": ("round3_probe", {"trial": name}), "when": {"day": 0},
            "days": days, "ask": {"scenes": True}, "rule": {"kind": "round3_probe", "needs": needs}}


def readings(facts):
    row = as_dict(as_dict(facts).get("scene"))
    return {k: v for k, v in as_dict(row.get("values")).items() if type(v) is int and v >= 0}


def judge(tr, rule, final):
    facts = as_dict(tr.last.get("scene"))
    row = as_dict(facts.get("scene"))
    fault = row.get("unread") or (facts.get("error") or "the native scene watcher stopped" if facts.get("broken") else None)
    if fault:
        return "void", [str(fault)]
    values = readings(facts)
    if row.get("trial") != tr.sc["stage"][1]["trial"] or not values.get("samples"):
        return ("void", ["no post-stage observations from this trial"]) if final else None
    missing = [name for name in rule["needs"] if name not in values]
    if missing:
        return ("void", ["unread native facts: " + ", ".join(missing)]) if final else None
    unproved = [name for name in rule.get("void_unless", ()) if not values.get(name)]
    if unproved:
        return ("void", ["no exact native provenance: " + ", ".join(unproved)]) if final else None
    below = [f"{name}={values[name]} needs {minimum}" for name, minimum in rule["needs"].items() if values[name] < minimum]
    if not below:
        return "pass", ["all required observations were read"]
    if final:
        return "fail", [", ".join(below)]
    return None


def evidence_line(out, code):
    label = {"pass": "SHOWN", "fail": "NOT SHOWN"}.get(out["outcome"], "VOID")
    values = readings(out.get("scene_facts"))
    values.setdefault("samples", 0)
    text = ", ".join(f"{key}={value}" for key, value in sorted(values.items()))
    reasons = " ".join(" ".join(str(r).split()) for r in out.get("reasons", ()))
    if out.get("dry_run"):
        reasons = "Offline fixture. " + reasons
    return f"{code} {label}: {text}" + (f". {reasons}" if reasons else "")


KINDS = {"round3_probe": judge}
