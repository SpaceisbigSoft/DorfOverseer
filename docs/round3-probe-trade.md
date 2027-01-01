# Round 3 water and trade probes

The native runner uses the normal scenario bench. A `run` opens a marked copy of the source save. Each run in a `batch` starts from a fresh checkpoint copy. A missing target or refused stage writes a numbered VOID result. The next trial can still run.

For an offline trace use `python brain/scenario_bench.py dry-run --scenario p3_feed --play pass`. A dry trace sets `dry_run` in its JSON. Native output uses `probe_code`, `probe_line`, the staged identity and bounded samples. Only an owner-run game can provide native evidence.

## P3 water and power yard

Pass native building IDs and tile objects with `x`, `y`, `z` in `run --args`. Use the isolated yard on the copied save. The `safe` tile is the dry-side origin used to read the return group and reach to a named lever. A trial whose native target is absent records VOID.

| Code | Bench ID | Targets and observed result |
| --- | --- | --- |
| P3.1 | `p3_feed` | `salt_draw`, `stagnant_draw`. Reads the two separate native feeds and the existing well rejection at each draw. |
| P3.2 | `p3_inflow` | `source`, `catch`, `safe`. Reads a native light aquifer and a rise in its isolated catch. |
| P3.3 | `p3_thaw` | The active cistern can supply `source`, `catch` and `safe`. Reads seasonal ice, source water and a concurrent vessel rise. |
| P3.4 | `p3_release` | `tank`, `outlet`, `gate`, `lever`, `safe`. Watches a full tank drop to zero and water reach the actual edge fortification through an open drain. |
| P3.5 | `p3_blocked` | `outlet`, `gate`, `lever`, `safe`. Watches a native wall at the outlet, the shutoff closed, and the dry side. |
| P3.6 | `p3_moat` | `trench`, `gate`, `lever`, `safe`. Reads the depth on the residual wet trench while the linked drain stands open. |
| P3.7 | `p3_mist` | An existing, flowing mist circuit supplies both gate and lever IDs. `safe` can override its planned landing. The existing shutoff is used only with both links and dry approaches read live. |
| P3.8 | `p3_clutch` | `wind`, `clutch`, `mill`, `lever`, `safe`. Follows native power, gear engagement and a mill job with a worker. |
| P3.9 | `p3_wind_loss` | `wind`, `clutch`, `mill`, `safe`. Watches generator loss while the clutch remains engaged and mill power falls. |
| P3.10 | `p3_well` | `well`, `safe` or a built well over usable water. Follows the well and its own bucket from empty to water while the native draw is active. |

The thaw probe records concurrent changes at the identified source and vessel. The release probe proves water at the boundary tile and tank drawdown. Proving disposal beyond the map or qualifying a future intake, drain, circuit or well still needs its dedicated live evidence. The wet yard trials read established targets. The mist trial asks the existing native shutoff to close and observes the result.

## P4 depot and visitor sequence

The wagon and pack trials default to a built depot and the fort's home civilisation. They can request the established home caravan on the checkpoint copy. Set `force=false` to observe a natural caravan. The remaining trials bind to named items, buildings, units or tiles on the copy. The refit trial can also request the home caravan once both depots and the lowered bridge are present.

| Code | Bench ID | Targets and observed result |
| --- | --- | --- |
| P4.1 | `p4_wagon` | `depot`, `civ` or defaults. The same wagon enters, reaches the depot as the only wagon sampled during the visit, reaches the edge and is marked left. The depot's native unload counter rises while the wagon is there. |
| P4.2 | `p4_pack` | `depot`, `civ` or defaults. A merchant animal carries goods, reaches the depot, and leaves. The sampled visit ends with no wagon seen. |
| P4.3 | `p4_ban` | `bin`, `banned`, `legal`, optional `depot` and `civ`. Stage the two unbanned items inside the fort's bin at the built depot with the named caravan there. A native mandate then covers the restricted child. The trial observes the AI's guarded Trade click with exactly the legal child selected from that bin. It verifies that child's transfer to the same caravan while the restricted child and bin stay. |
| P4.4 | `p4_elf` | `taboo`, `legal`, optional `civ`. A native elf caravan buys the legal item while the taboo goods stay. A bin's contents are included in the taboo check. |
| P4.5 | `p4_refit` | `old_depot`, `depot`, `bridge`, optional `civ`. The wagon crosses the lowered bridge and completes the new depot trip before the old depot disappears. |
| P4.6 | `p4_delivery` | `depot`, `unit`, `item`, `home`. The named resident hauls the exact item, deposits it at the depot and returns to the home tile. |
| P4.7 | `p4_weather` | `approach`, `shelter`, `unit`. Reads native syndrome-bearing flow and spatter on the exposed tile and an occupied sheltered tile. |
| P4.8 | `p4_visitor` | `unit`, `bridge`, `home`. Reads a visitor's actual path attempt and the home-side walk group when the bridge is raised. |
| P4.9 | `p4_relic` | `unit`, `bridge`, `home`, `item`, `display`. Follows the same native artifact and display through the visitor test. |

A completed pack trip does not identify individual unloads. The weather verdict covers the two sampled tiles. The visitor verdict covers its identified attempt. The refit trial observes a prepared pair of depots and does not make the replacement or order either gate. A title, route search, aggregate deal, or missing item is insufficient evidence of the corresponding trip, legal sale, or relic transfer.
