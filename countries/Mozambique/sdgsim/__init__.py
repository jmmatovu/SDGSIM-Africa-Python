"""SDGSIM: dynamic-recursive CGE model with an SDG module (MAMS) for African countries - pure Python port.

Public API (see API.md): countries, country_info, load_data, sam, settings, save_settings, scenarios, save_scenarios,
shock_catalog, domain_items, calibrate, run, runs, results, indicators, microsim_info, microsim, microsim_results,
has_microsim, can_microsim, run_dasp, dasp_results, has_dasp, can_dasp."""
from .data import load_data, sam, set_root, root_dir, country_dir
from .scenarios import shock_catalog, domain_items
from .reports import indicators
from .microsim import microsim_info, microsim, microsim_results, has_microsim, can_microsim, run_dasp, dasp_results, has_dasp, can_dasp
from .api import (countries, country_info, settings, save_settings, scenarios, save_scenarios, calibrate, run, runs,
                  results, get_base, microsim_options)

__version__ = "1.0.0"
__all__ = ["countries", "country_info", "load_data", "sam", "settings", "save_settings", "scenarios", "save_scenarios",
           "shock_catalog", "domain_items", "calibrate", "run", "runs", "results", "indicators", "microsim_info",
           "microsim", "microsim_results", "has_microsim", "can_microsim", "run_dasp", "dasp_results", "has_dasp", "can_dasp", "set_root", "root_dir", "country_dir",
           "get_base", "microsim_options"]
