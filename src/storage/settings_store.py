"""Persistence manager for application-wide settings (global_settings.json)."""

from __future__ import annotations

import copy
import json
import os
from typing import Any

from src.utils.constants import CONFIG_DIR, DEFAULT_GLOBAL_SETTINGS
from src.utils.logger import logger


class SettingsStore:
    """Repository for reading/writing `global_settings.json` and safely merging with defaults."""

    def __init__(self, config_dir: str = CONFIG_DIR) -> None:
        self.config_dir = config_dir
        self.settings_path = os.path.join(self.config_dir, "global_settings.json")

    def load(self) -> dict[str, Any]:
        """Load saved settings merged onto the default schema."""
        settings = copy.deepcopy(DEFAULT_GLOBAL_SETTINGS)
        if not os.path.exists(self.settings_path):
            return settings
        try:
            with open(self.settings_path, "r", encoding="utf-8") as handle:
                saved = json.load(handle)
            if isinstance(saved, dict):
                self._merge_saved_settings(settings, saved)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warn(f"Failed to read global settings, using defaults: {exc}")
        return settings

    @staticmethod
    def _merge_saved_settings(target: dict[str, Any], saved: dict[str, Any]) -> None:
        for key, value in saved.items():
            if key == "pedals" and isinstance(value, dict):
                for pedal_key, pedal_val in value.items():
                    if pedal_key in target["pedals"] and isinstance(pedal_val, dict):
                        target["pedals"][pedal_key].update(pedal_val)
            elif key in ("sampler_params", "pedalboard_fx_params") and isinstance(value, dict):
                target[key].update(value)
            elif key == "driver_mode" and value == "custom_synth":
                target["driver_mode"] = "multisample"
            else:
                target[key] = value

    def save(self, settings: dict[str, Any]) -> bool:
        """Write the settings dictionary to disk as JSON."""
        try:
            os.makedirs(self.config_dir, exist_ok=True)
            with open(self.settings_path, "w", encoding="utf-8") as handle:
                json.dump(settings, handle, indent=4, ensure_ascii=False)
            return True
        except OSError as exc:
            logger.warn(f"Failed to save global settings: {exc}")
            return False
