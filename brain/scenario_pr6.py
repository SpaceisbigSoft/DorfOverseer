"""P6 commissions, instruments and written items on marked checkpoints."""

from scenario_probe_services import scene


def trial(n, key, about, days, needs):
    return scene(f"P6.{n}", "p6", key, about, days, needs)


ART = {"subject_id": 0, "order_id": 0, "order_job_id": 0, "completion_tick": 1, "statue_id": 0, "exact_subject": 1}
SCENARIOS = {
    "p6_founder": trial(1, "founder", "commission a founder proven by the checkpoint's own founding record", 56, ART),
    "p6_subject": trial(2, "subject", "commission a recorded historical figure and read the finished statue subject", 56, ART),
    "p6_corpse": trial(3, "corpse", "witness a death and reread the same corpse after a move", 7,
                       {"unit_id": 0, "death_id": 0, "death_tick": 0, "corpse_id": 0, "moved_tiles": 1}),
    "p6_instrument": trial(4, "instrument", "observe the raw reaction's named parts and a finished instrument", 90,
                            {"order_id": 0, "assembly_job_id": 0, "parts_seen": 1, "completion_tick": 1, "instrument_id": 0}),
    "p6_secret_slab": trial(5, "secret_slab", "read a secret slab in verified private vault custody", 14,
                             {"slab_id": 0, "vault_zone": 0, "vault_door": 0, "vault_chest": 0, "custody": 1}),
    "p6_safe_text": trial(6, "safe_text", "check every written reference and observe a safe library copy job", 45,
                            {"item_id": 0, "written_content": 0, "interactions": None, "library_id": 0, "copy_job_id": 0}),
    "p6_duplicate": trial(7, "duplicate", "prove a retained and a sale-eligible spare copy of the same written content", 14,
                            {"retained_item": 0, "spare_item": 0, "written_content": 0, "retained_ready": 1, "sale_eligible": 1}),
}
SCENARIOS["p6_safe_text"]["rule"]["reject_nonzero"] = ("interactions",)
