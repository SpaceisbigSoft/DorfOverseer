"""Prefer finished garden shelter for forts that keep bees."""

from design_rules import PRESET_SLIDERS, nearest_preset
from digest import _d

CONFIG = {"sheltered_hives_on": True}
HUSBANDRY = 40  # The same guess as the walled yard's husbandry line.


def prefer(s, ctx):
    if ctx is None or ctx.cfg.get("sheltered_hives_on", True) is False:
        return False
    settings = _d(s.get("settings"))
    traits = _d(getattr(ctx, "traits", None)) or _d(settings.get("traits"))
    preset = settings.get("preset")
    fort = preset if isinstance(preset, str) and preset in PRESET_SLIDERS else nearest_preset(traits)
    husbandry = traits.get("husbandry")
    return fort == "Garden fort" or type(husbandry) in (float, int) and husbandry >= HUSBANDRY
