"""Cross-platform 'uv'/venv environment bootstrapper and QtWebEngine configuration."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import urllib.request

IS_WINDOWS: bool = sys.platform == "win32"
IS_LINUX: bool = sys.platform.startswith("linux")

REQUIRED_PACKAGES: list[str] = [
    "PyQt6",
    "PyQt6-WebEngine",
    "python-rtmidi",
    "sounddevice",
    "soundfile",
    "numpy",
    "mido",
    "music21",
    "pedalboard",
    "sentry-sdk",
]
if IS_LINUX:
    REQUIRED_PACKAGES.append("evdev")
elif IS_WINDOWS:
    REQUIRED_PACKAGES.append("pynput")


def _configure_qtwebengine_paths(
    include_chromium_flags: bool = False,
    allow_system_fallback: bool = True,
) -> None:
    """Configure PyQt6-WebEngine resources/locales paths based on the active Python's PyQt6."""
    try:
        import PyQt6
    except ImportError:
        return

    qt6_dir = os.path.join(os.path.dirname(PyQt6.__file__), "Qt6")
    bundled_res = os.path.join(qt6_dir, "resources")
    bundled_loc = os.path.join(qt6_dir, "translations", "qtwebengine_locales")

    # If the active PyQt6 wheel (e.g. .venv) has its own resources directory containing icudtl.dat,
    # always override any /usr/share/qt6/resources path inherited from system Python.
    if os.path.isdir(bundled_res):
        os.environ["QTWEBENGINE_RESOURCES_PATH"] = bundled_res
    elif allow_system_fallback and os.path.isdir("/usr/share/qt6/resources"):
        os.environ.setdefault("QTWEBENGINE_RESOURCES_PATH", "/usr/share/qt6/resources")

    if os.path.isdir(bundled_loc):
        os.environ["QTWEBENGINE_LOCALES_PATH"] = bundled_loc
    elif allow_system_fallback and os.path.isdir("/usr/share/qt6/translations/qtwebengine_locales"):
        os.environ.setdefault("QTWEBENGINE_LOCALES_PATH", "/usr/share/qt6/translations/qtwebengine_locales")

    existing_flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
    cleaned_flags = " ".join(
        tok for tok in existing_flags.split()
        if not tok.startswith("--webengine-resources-path")
        and not tok.startswith("--webengine-locales-path")
    )
    if include_chromium_flags:
        extra = "--log-level=3 --disable-logging"
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = f"{cleaned_flags} {extra}".strip()
        os.environ.setdefault("QT_LOGGING_RULES", "js=false;qt.webenginecontext.debug=false")
    elif "--webengine-" in existing_flags:
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = cleaned_flags


def configure_webengine_env() -> None:
    """Prepare environment variables before importing QWebEngineView."""
    _configure_qtwebengine_paths(include_chromium_flags=True)


def find_or_install_uv(base_dir: str) -> str:
    """Locate the 'uv' binary on the system, or install it automatically if missing."""
    extra_paths = [
        base_dir,
        os.path.expanduser("~/.local/bin"),
        os.path.expanduser("~/.cargo/bin"),
        os.path.expandvars(r"%USERPROFILE%\.local\bin"),
        os.path.expandvars(r"%LOCALAPPDATA%\uv"),
    ]
    current_path = os.environ.get("PATH", "")
    sep = ";" if IS_WINDOWS else ":"
    for path in extra_paths:
        if path and os.path.exists(path) and path not in current_path:
            os.environ["PATH"] = f"{path}{sep}{os.environ.get('PATH', '')}"

    uv_bin = shutil.which("uv")
    if uv_bin:
        return uv_bin

    print("[*] 'uv' package manager not found. Downloading automatically...")
    try:
        if IS_WINDOWS:
            ps_cmd = "irm https://astral.sh/uv/install.ps1 | iex"
            subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
                check=True,
            )
        else:
            with urllib.request.urlopen("https://astral.sh/uv/install.sh") as response:
                install_script = response.read()
            subprocess.run(["sh"], input=install_script, check=True)
    except Exception as exc:
        print(f"[!] CRITICAL ERROR: Could not install 'uv' automatically: {exc}")
        sys.exit(1)

    exe_name = "uv.exe" if IS_WINDOWS else "uv"
    for path in extra_paths:
        candidate = os.path.join(path, exe_name)
        if os.path.exists(candidate):
            return candidate

    uv_bin = shutil.which("uv")
    if not uv_bin:
        sys.exit(1)
    return uv_bin


def _all_runtime_packages_available() -> bool:
    """Verify that all required runtime packages are importable in the current Python."""
    try:
        _configure_qtwebengine_paths(include_chromium_flags=False, allow_system_fallback=False)
        from PyQt6 import QtWebEngineWidgets  # noqa: F401
        import mido  # noqa: F401
        import music21  # noqa: F401
        import numpy  # noqa: F401
        import pedalboard  # noqa: F401
        import rtmidi  # noqa: F401
        import sounddevice  # noqa: F401
        import soundfile  # noqa: F401
        if IS_LINUX:
            import evdev  # noqa: F401
        elif IS_WINDOWS:
            import pynput  # noqa: F401
        return True
    except ImportError:
        return False


def ensure_uv_virtualenv(base_dir: str) -> None:
    """Create `.venv` if packages are missing and re-exec the application with that Python."""
    if _all_runtime_packages_available():
        return

    venv_dir = os.path.join(base_dir, ".venv")
    venv_python = os.path.join(
        venv_dir,
        "Scripts" if IS_WINDOWS else "bin",
        "python.exe" if IS_WINDOWS else "python",
    )
    uv_bin = find_or_install_uv(base_dir)

    if not os.path.exists(venv_python):
        print(f"[*] Creating virtual environment with 'uv': {venv_dir} ...")
        subprocess.check_call([uv_bin, "venv", venv_dir])

    hw_pkg = "evdev" if IS_LINUX else "pynput"
    check_expr = (
        "import PyQt6, PyQt6.QtWebEngineWidgets, rtmidi, sounddevice, "
        f"soundfile, numpy, mido, music21, pedalboard, {hw_pkg}"
    )
    if subprocess.call([venv_python, "-c", check_expr], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) != 0:
        print("[*] Installing missing packages (PyQt6-WebEngine, music21, pedalboard, etc.) into virtual environment with 'uv'...")
        subprocess.check_call([uv_bin, "pip", "install", "--python", venv_python] + REQUIRED_PACKAGES)
        print("[+] Installation complete!")

    if os.environ.get("PIANO_VENV_ACTIVE") == "1":
        sys.exit(1)

    # Clear potentially incompatible system QtWebEngine paths when switching from system Python to .venv
    for env_key in ("QTWEBENGINE_RESOURCES_PATH", "QTWEBENGINE_LOCALES_PATH"):
        if os.environ.get(env_key, "").startswith("/usr/share/qt6"):
            os.environ.pop(env_key, None)

    os.environ["PIANO_VENV_ACTIVE"] = "1"
    if IS_WINDOWS:
        sys.exit(subprocess.call([venv_python] + sys.argv))
    os.execv(venv_python, [venv_python] + sys.argv)
