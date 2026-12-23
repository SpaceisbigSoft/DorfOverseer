-- ai-bridge-halted: what the bridge still does while the AI is halted in the
-- game: DISPLAY_ONLY (runs as ever) and RELEASE_WHILE_HALTED (the undoing
-- step only).
--
-- A part of ai-bridge.lua (0.106: moved out of ai-bridge-catalog.lua at the
-- size limit), run by it in its own environment right after the catalog.
-- What is global here is the bridge's. Not a command of its own.

if not BRIDGE_VERSION then qerror('ai-bridge-halted is a part of ai-bridge; run ai-bridge') end
PART_VERSIONS = PART_VERSIONS or {}; PART_VERSIONS['ai-bridge-halted'] = '0.105.152'   -- bumped with BRIDGE_VERSION

-- These only change what's displayed, so they still work while halted, dry
-- run or not. (save_memory, ledger_set and (0.105.0) mark_run are the AI's own
-- bookkeeping, not a change to the fort; (0.105.4) apply_preset sets the
-- player's settings (keeper --preset), not the fort.)
DISPLAY_ONLY = {report_status = true, set_culture = true, set_learned = true, save_memory = true,
                ledger_set = true, mark_run = true, apply_preset = true,
                -- (D0) changes no tile: the sites it finds are kept in the AI's own site data
                blueprint_sites = true}

-- (0.105.40b fix) Actions that, while halted, still run their undoing step
-- alone (the field set true): the insane guard frees the doors it locked (a
-- lock left on while the AI is halted could shut a dwarf in), and locks none.
-- (item3) the killer cells let the thirsty and hungry out, and lock nobody in.
RELEASE_WHILE_HALTED = {insane_guard = 'release_only', killer_cell = 'release_only',
                        lure_shut = 'while_halted',   -- (0.105.45, merge) shutting a lure pocket is always safe
                        cavern_way = 'release_only',  -- (item3) the cavern way's gate only shut (no build, no open)
                        -- (0.105.48, K3) the AI's alarm and burrows: only lowered and
                        -- emptied (the handlers refuse the raising and the moving in);
                        -- the way out's leave only opens, lowers and lets out
                        civ_alert = 'release_only', weather_burrow = 'release_only',
                        recreation = 'release_only', hospital_burrow = 'release_only',
                        calm_burrow = 'release_only', way_out_leave = 'release_only',
                        -- (item2) the hospital's quotas only put back (never lowered, nothing released)
                        hospital_release = 'restore_only'}
