"""(0.106) A base rule's way into a feature file (brain/features/f_<name>.py).

    over, why = call("alarm", "facts_over", (False, ""), s, memory, cfg)

The file missing, broken, or the function failing: the default, so the base
rule goes on as it did before the feature. A failure is said once (a file that
doesn't load is in the cycle's notes too, by the loader); a missing file is fine.
"""

from __future__ import annotations

import importlib
import sys

SAID: set = set()


def call(name: str, attr: str, default, *args):
    try:
        return getattr(importlib.import_module(f"features.f_{name}"), attr)(*args)
    except Exception as e:  # noqa: BLE001
        if not isinstance(e, ModuleNotFoundError) and (name, attr) not in SAID:
            SAID.add((name, attr))
            print(f"feature {name}: {attr} failed ({type(e).__name__}: {str(e)[:160]}); the base rule goes on without it",
                  file=sys.stderr, flush=True)
        return default
