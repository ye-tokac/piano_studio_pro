"""Sahne, ses, FX ve kalibrasyon profilleri için genel JSON depo katmanı."""

from __future__ import annotations

import copy
import json
import os
from typing import Any, Optional

from src.utils.constants import (
    CALIB_PROFILES_DIR,
    CONFIG_DIR,
    DEFAULT_ACOUSTIC_PARAMS,
    DEFAULT_CALIB_PROFILE,
    DEFAULT_PEDALBOARD_FX_PARAMS,
    DEFAULT_PROFILE,
    FX_PROFILES_DIR,
    PROFILES_DIR,
    SOUND_PROFILES_DIR,
)
from src.utils.logger import logger

DEFAULT_PROFILE_NAME: str = "Varsayılan"

BUILTIN_FX_PRESETS: dict[str, dict[str, int]] = {
    DEFAULT_PROFILE_NAME: DEFAULT_PEDALBOARD_FX_PARAMS.copy(),
    "Konser Salonu (Concert Hall)": {
        **DEFAULT_PEDALBOARD_FX_PARAMS,
        "reverb_enable": 1, "reverb_room_size": 78, "reverb_damping": 38,
        "reverb_wet_level": 36, "reverb_dry_level": 88, "reverb_width": 100,
        "eq_low_shelf_db": 22, "eq_high_shelf_db": 18, "comp_threshold_db": -20, "comp_ratio": 22,
    },
    "Yakın Stüdyo (Intimate Dry)": {
        **DEFAULT_PEDALBOARD_FX_PARAMS,
        "reverb_enable": 1, "reverb_room_size": 18, "reverb_damping": 68,
        "reverb_wet_level": 10, "reverb_dry_level": 98,
        "comp_enable": 1, "comp_threshold_db": -22, "comp_ratio": 32,
        "eq_low_mid_db": 18, "eq_high_mid_db": 12,
    },
    "Sıcak Vintage Tube": {
        **DEFAULT_PEDALBOARD_FX_PARAMS,
        "drive_enable": 1, "drive_db": 65, "drive_mix": 28,
        "chorus_enable": 1, "chorus_rate_hz": 65, "chorus_depth": 18, "chorus_mix": 16,
        "eq_high_shelf_db": -25, "eq_low_shelf_db": 25, "eq_lpf_hz": 12500,
    },
    "Sinematik Ambient Shimmer": {
        **DEFAULT_PEDALBOARD_FX_PARAMS,
        "reverb_enable": 1, "reverb_room_size": 92, "reverb_damping": 25,
        "reverb_wet_level": 52, "reverb_dry_level": 78,
        "delay_enable": 1, "delay_seconds_ms": 380, "delay_feedback": 35, "delay_mix": 22,
        "chorus_enable": 1, "chorus_rate_hz": 55, "chorus_depth": 30, "chorus_mix": 24,
    },
}


def sanitize_profile_name(name: str) -> str:
    """Profil adından dosya sistemi için güvenli metin üretir."""
    return "".join(ch for ch in name if ch.isalnum() or ch in (" ", "_", "-")).strip()


class JsonProfileRepository:
    """Tek klasörlü JSON profilleri (ses, FX, kalibrasyon) için ortak CRUD deposu."""

    def __init__(
        self,
        directory: str,
        default_data: dict[str, Any],
        label: str,
        builtin_presets: Optional[dict[str, dict[str, Any]]] = None,
    ) -> None:
        self.directory = directory
        self.default_data = default_data
        self.label = label
        self.builtin_presets = builtin_presets or {DEFAULT_PROFILE_NAME: default_data}

    def scan(self) -> list[str]:
        os.makedirs(self.directory, exist_ok=True)
        names = list(self.builtin_presets.keys())
        for filename in sorted(os.listdir(self.directory)):
            if filename.endswith(".json"):
                prof_name = filename[:-5]
                if prof_name not in names:
                    names.append(prof_name)
        return names

    def is_protected(self, name: str) -> bool:
        return not name or name in self.builtin_presets

    def load(self, name: str) -> dict[str, Any]:
        base = self.builtin_presets.get(name, self.default_data)
        prof = copy.deepcopy(base)
        if name == DEFAULT_PROFILE_NAME and name not in self.builtin_presets:
            return prof
        path = os.path.join(self.directory, f"{name}.json")
        if not os.path.exists(path):
            return prof
        try:
            with open(path, "r", encoding="utf-8") as handle:
                saved = json.load(handle)
            if isinstance(saved, dict):
                prof.update(saved)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warn(f"{self.label} okunamadı ({name}): {exc}")
        return prof

    def save(self, name: str, data: dict[str, Any]) -> bool:
        if not name or name == DEFAULT_PROFILE_NAME:
            return False
        os.makedirs(self.directory, exist_ok=True)
        path = os.path.join(self.directory, f"{name}.json")
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=4, ensure_ascii=False)
            return True
        except OSError as exc:
            logger.warn(f"{self.label} kaydedilemedi ({name}): {exc}")
            return False

    def delete(self, name: str) -> bool:
        if self.is_protected(name):
            return False
        path = os.path.join(self.directory, f"{name}.json")
        if not os.path.exists(path):
            return True
        try:
            os.remove(path)
            return True
        except OSError as exc:
            logger.warn(f"{self.label} silinemedi ({path}): {exc}")
            return False


class SceneProfileRepository:
    """Sahne (scenes/) ve geriye uyumlu klavye (profiles/) profil deposu."""

    def __init__(self, config_dir: str = CONFIG_DIR, legacy_profiles_dir: str = PROFILES_DIR) -> None:
        self.scenes_dir = os.path.join(config_dir, "scenes")
        self.legacy_dir = legacy_profiles_dir

    def scan(self) -> list[str]:
        os.makedirs(self.scenes_dir, exist_ok=True)
        names = [DEFAULT_PROFILE_NAME]
        for folder in (self.scenes_dir, self.legacy_dir):
            if os.path.exists(folder):
                for filename in sorted(os.listdir(folder)):
                    if filename.endswith(".json") and filename != f"{DEFAULT_PROFILE_NAME}.json":
                        prof_name = filename[:-5]
                        if prof_name not in names:
                            names.append(prof_name)
        return names

    def load(self, name: str) -> tuple[dict[str, Any], Optional[dict[str, Any]]]:
        """`(keyboard_profile, scene_extras)` çifti döner."""
        prof = copy.deepcopy(DEFAULT_PROFILE)
        if name == DEFAULT_PROFILE_NAME:
            return prof, None

        scene_path = os.path.join(self.scenes_dir, f"{name}.json")
        if os.path.exists(scene_path):
            try:
                with open(scene_path, "r", encoding="utf-8") as handle:
                    scene = json.load(handle)
                if isinstance(scene, dict):
                    prof.update(scene.get("keyboard_profile", {}))
                    return prof, scene
            except (OSError, json.JSONDecodeError) as exc:
                logger.warn(f"Sahne profili okunamadı ({name}): {exc}")

        legacy_path = os.path.join(self.legacy_dir, f"{name}.json")
        if os.path.exists(legacy_path):
            try:
                with open(legacy_path, "r", encoding="utf-8") as handle:
                    saved = json.load(handle)
                if isinstance(saved, dict):
                    prof.update(saved)
            except (OSError, json.JSONDecodeError) as exc:
                logger.warn(f"Klavye profili okunamadı ({name}): {exc}")
        return prof, None

    def save(self, name: str, payload: dict[str, Any]) -> bool:
        if not name or name == DEFAULT_PROFILE_NAME:
            return False
        os.makedirs(self.scenes_dir, exist_ok=True)
        path = os.path.join(self.scenes_dir, f"{name}.json")
        try:
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=4, ensure_ascii=False)
            return True
        except OSError as exc:
            logger.warn(f"Sahne profili kaydedilemedi ({name}): {exc}")
            return False

    def delete(self, name: str) -> bool:
        if not name or name == DEFAULT_PROFILE_NAME:
            return False
        removed_ok = True
        for folder in (self.scenes_dir, self.legacy_dir):
            path = os.path.join(folder, f"{name}.json")
            if os.path.exists(path):
                try:
                    os.remove(path)
                except OSError as exc:
                    logger.warn(f"Profil dosyası silinemedi ({path}): {exc}")
                    removed_ok = False
        return removed_ok


def build_default_profile_repositories(
    config_dir: str = CONFIG_DIR,
) -> dict[str, Any]:
    """Standart dizinlere bağlı tüm profil depolarını oluşturur."""
    profiles_dir = PROFILES_DIR if config_dir == CONFIG_DIR else os.path.join(config_dir, "profiles")
    calib_dir = CALIB_PROFILES_DIR if config_dir == CONFIG_DIR else os.path.join(config_dir, "calibration_profiles")
    sound_dir = SOUND_PROFILES_DIR if config_dir == CONFIG_DIR else os.path.join(config_dir, "sound_profiles")
    fx_dir = FX_PROFILES_DIR if config_dir == CONFIG_DIR else os.path.join(config_dir, "fx_profiles")
    return {
        "scene": SceneProfileRepository(config_dir=config_dir, legacy_profiles_dir=profiles_dir),
        "calib": JsonProfileRepository(calib_dir, DEFAULT_CALIB_PROFILE, "Kalibrasyon profili"),
        "sound": JsonProfileRepository(sound_dir, DEFAULT_ACOUSTIC_PARAMS, "Ses profili"),
        "fx": JsonProfileRepository(fx_dir, DEFAULT_PEDALBOARD_FX_PARAMS, "FX profili", BUILTIN_FX_PRESETS),
    }
