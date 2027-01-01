"""Native probe identity, samples and numbered output for the ordinary bench."""

WORDS = {"pass": "SHOWN", "fail": "NOT SHOWN", "void": "VOID"}
SAMPLE_LIMIT = 240  # A guess: keep transitions without retaining every poll.


def entry(name, code, about, days, op, config=None):
    return {"about": about, "probe_code": code, "stage": (op, {"trial": name}), "ask": {op: name},
            "when": {"day": 0}, "days": days, "tries_days": 0, "rule": {"kind": op, "trial": name},
            **({"config": config} if config else {})}


def point(value):
    return isinstance(value, dict) and all(type(value.get(axis)) is int and value[axis] >= 0 for axis in "xyz")


def _state(facts):
    # The native positions are retained at each transition. A wagon moving one tile is not a new phase.
    traffic = facts.get("traffic")
    if not isinstance(traffic, list):
        return facts
    return {**facts, "traffic": [{k: v for k, v in row.items() if k != "position"} for row in traffic]}


def sample(tr, state):
    base, read = tr.staged_reply.get("probe"), state.get("probe")
    if not isinstance(base, dict) or not isinstance(read, dict) or not isinstance(read.get("facts"), dict):
        return
    if not all(read.get(key) == base.get(key) and base.get(key) is not None for key in ("trial", "run", "save", "staged_at")):
        return
    if read.get("targets") != base.get("targets") or read.get("site_id") != base.get("site_id"):
        return
    if (read.get("tick") != tr.now or read.get("trial") != tr.rule.get("trial") or type(base["staged_at"]) is not int
            or tr.now <= base["staged_at"]):
        return
    tr.probe_last_tick = tr.now
    samples = getattr(tr, "probe_samples", None)
    if samples is None:
        samples = tr.probe_samples = []
    if samples and (samples[-1]["tick"] >= tr.now or _state(samples[-1]["facts"]) == _state(read["facts"])):
        return
    samples.append(read)
    if len(samples) > SAMPLE_LIMIT:
        del samples[SAMPLE_LIMIT // 2]


def readings(tr):
    base = tr.staged_reply.get("probe")
    if not isinstance(base, dict) or not isinstance(base.get("facts"), dict):
        return {}, []
    return base["facts"], [row["facts"] for row in getattr(tr, "probe_samples", [])]


def grouped(sc):
    return (sc.get("rule") or {}).get("kind") in ("p3", "p4")


def tell(result, sc, track=None):
    code = sc.get("probe_code")
    verdict = WORDS.get(result.get("outcome"))
    if not grouped(sc) or not code or not verdict or result.get("probe_line"):
        return
    why = " | ".join(" ".join(str(reason).split()) for reason in result.get("reasons", [])) or "no reason recorded"
    result.update(probe_code=code, probe_line=f"{code} {verdict}: {why}")
    if track is not None:
        result["probe_samples"] = getattr(track, "probe_samples", [])


def envelope(name, staged, tick, facts):
    """The made-up bench's native reply shape. The caller labels the result dry_run."""
    return {"trial": name, "run": "fake", "save": "fake-copy", "staged_at": staged, "tick": tick, "facts": facts}
