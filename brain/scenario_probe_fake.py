"""Offline fixtures for the numbered scenes. The game never imports these."""


def stage(slot, trial, dry):
    if slot.play == "void":
        return {"ok": False, "never": True, "error": slot.s.get("probe_error", "the native trial precondition was refused")}
    if not dry:
        slot.stage_at = slot.abs()
        slot.calls.append(f"round3_probe:{trial}")
    return {"ok": True, "what": trial, "dry_run": dry}


def facts(slot, sc, now):
    if slot.stage_at is None:
        return None
    trial, needs = sc["stage"][1]["trial"], sc["rule"]["needs"]
    samples = (now - slot.stage_at) // 25
    values = {k: int(slot.play == "pass" and samples >= 36) * n for k, n in needs.items()}
    values.update({key: int(samples >= 36) for key in sc["rule"].get("void_unless", ())})
    values.update(slot.s.get("probe_values", {}), samples=samples)
    return {"op": trial, "ran": now - slot.stage_at, "scene": {"trial": trial, "values": values}}
