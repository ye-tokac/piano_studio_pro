"""Uygulama genelinde kullanılan platform ve dizin sabitleri."""

import os
import sys

IS_WINDOWS: bool = sys.platform == "win32"
IS_LINUX: bool = sys.platform.startswith("linux")
BASE_DIR: str = os.path.dirname(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
)


def _resolve_config_dir(base_dir: str) -> str:
    """Platforma uygun yazılabilir yapılandırma/veri dizinini belirler."""
    if IS_WINDOWS:
        appdata = os.environ.get("APPDATA") or os.path.expanduser(r"~\AppData\Roaming")
        candidate = os.path.join(appdata, "PianoStudioPro")
    elif sys.platform == "darwin":
        candidate = os.path.expanduser("~/Library/Application Support/PianoStudioPro")
    else:
        xdg_config = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
        candidate = os.path.join(xdg_config, "PianoStudioPro")

    try:
        os.makedirs(candidate, exist_ok=True)
        probe_file = os.path.join(candidate, ".write_check")
        with open(probe_file, "w", encoding="utf-8") as handle:
            handle.write("1")
        os.remove(probe_file)
        return candidate
    except OSError:
        fallback = os.path.join(base_dir, "data")
        os.makedirs(fallback, exist_ok=True)
        return fallback


CONFIG_DIR: str = _resolve_config_dir(BASE_DIR)
PROFILES_DIR: str = os.path.join(CONFIG_DIR, "profiles")
CALIB_PROFILES_DIR: str = os.path.join(CONFIG_DIR, "calibration_profiles")
SOUND_PROFILES_DIR: str = os.path.join(CONFIG_DIR, "sound_profiles")
FX_PROFILES_DIR: str = os.path.join(CONFIG_DIR, "fx_profiles")
RECORDINGS_DIR: str = os.path.join(CONFIG_DIR, "recordings")
PIECES_DIR: str = os.path.join(CONFIG_DIR, "pieces")
LOG_FILE_PATH: str = os.path.join(CONFIG_DIR, "last_session.log")
SFIZZ_LOG_PATH: str = os.path.join(CONFIG_DIR, "sfizz_engine.log")

for _directory in (
    PROFILES_DIR,
    CALIB_PROFILES_DIR,
    SOUND_PROFILES_DIR,
    FX_PROFILES_DIR,
    RECORDINGS_DIR,
    PIECES_DIR,
):
    os.makedirs(_directory, exist_ok=True)
