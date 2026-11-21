#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys
import os
import shutil
import subprocess
import urllib.request
import faulthandler

faulthandler.enable()

IS_WINDOWS = (sys.platform == "win32")
IS_LINUX = sys.platform.startswith("linux")

# ==============================================================================
# 1. BÖLÜM: ÇAPRAZ PLATFORM (LINUX & WINDOWS 11) 'uv' VE VENV BAŞLATICI
# ==============================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VENV_DIR = os.path.join(BASE_DIR, ".venv")

REQUIRED_PACKAGES = [
    "PyQt6",
    "PyQt6-WebEngine",
    "python-rtmidi",
    "sounddevice",
    "soundfile",
    "numpy",
    "mido",
    "music21",
    "pedalboard",
    "sentry-sdk"
]
if IS_LINUX:
    REQUIRED_PACKAGES.append("evdev")
elif IS_WINDOWS:
    REQUIRED_PACKAGES.append("pynput")

def find_or_install_uv() -> str:
    extra_paths = [
        BASE_DIR,
        os.path.expanduser("~/.local/bin"),
        os.path.expanduser("~/.cargo/bin"),
        os.path.expandvars(r"%USERPROFILE%\.local\bin"),
        os.path.expandvars(r"%LOCALAPPDATA%\uv")
    ]
    current_path = os.environ.get("PATH", "")
    sep = ";" if IS_WINDOWS else ":"
    for p in extra_paths:
        if p and os.path.exists(p) and p not in current_path:
            os.environ["PATH"] = f"{p}{sep}{os.environ.get('PATH', '')}"

    uv_bin = shutil.which("uv")
    if uv_bin:
        return uv_bin

    print("[*] 'uv' paket yöneticisi bulunamadı. Otomatik olarak indiriliyor...")
    try:
        if IS_WINDOWS:
            ps_cmd = "irm https://astral.sh/uv/install.ps1 | iex"
            subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd], check=True)
        else:
            install_url = "https://astral.sh/uv/install.sh"
            with urllib.request.urlopen(install_url) as response:
                install_script = response.read()
            subprocess.run(["sh"], input=install_script, check=True)
    except Exception as e:
        print(f"[!] KRİTİK HATA: 'uv' otomatik kurulamadı: {e}")
        sys.exit(1)

    for p in extra_paths:
        exe_name = "uv.exe" if IS_WINDOWS else "uv"
        candidate = os.path.join(p, exe_name)
        if os.path.exists(candidate):
            return candidate

    uv_bin = shutil.which("uv")
    if not uv_bin:
        sys.exit(1)
    return uv_bin

def ensure_uv_virtualenv():
    try:
        import PyQt6
        qt6_dir = os.path.join(os.path.dirname(PyQt6.__file__), "Qt6")
        res_dir = os.path.join(qt6_dir, "resources")
        loc_dir = os.path.join(qt6_dir, "translations", "qtwebengine_locales")
        if os.path.isdir(res_dir):
            os.environ.setdefault("QTWEBENGINE_RESOURCES_PATH", res_dir)
        if os.path.isdir(loc_dir):
            os.environ.setdefault("QTWEBENGINE_LOCALES_PATH", loc_dir)
        existing_flags = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
        if "--webengine-" in existing_flags:
            os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = " ".join(
                t for t in existing_flags.split()
                if not t.startswith("--webengine-resources-path") and not t.startswith("--webengine-locales-path")
            )
        from PyQt6 import QtWebEngineWidgets
        import rtmidi
        import sounddevice
        import soundfile
        import numpy
        import mido
        import music21
        import pedalboard
        if IS_LINUX:
            import evdev
        elif IS_WINDOWS:
            import pynput
        return
    except ImportError:
        pass

    venv_python = os.path.join(VENV_DIR, "Scripts" if IS_WINDOWS else "bin", "python.exe" if IS_WINDOWS else "python")
    uv_bin = find_or_install_uv()

    if not os.path.exists(venv_python):
        print(f"[*] 'uv' ile sanal ortam oluşturuluyor: {VENV_DIR} ...")
        subprocess.check_call([uv_bin, "venv", VENV_DIR])

    hw_pkg = "evdev" if IS_LINUX else "pynput"
    check_cmd = [venv_python, "-c", f"import PyQt6, PyQt6.QtWebEngineWidgets, rtmidi, sounddevice, soundfile, numpy, mido, music21, pedalboard, {hw_pkg}"]
    if subprocess.call(check_cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) != 0:
        print("[*] Eksik kütüphaneler (PyQt6-WebEngine, music21, pedalboard vb.) 'uv' ile sanal ortama kuruluyor...")
        subprocess.check_call([uv_bin, "pip", "install", "--python", venv_python] + REQUIRED_PACKAGES)
        print("[+] Kurulum tamamlandı!")

    if os.environ.get("PIANO_VENV_ACTIVE") == "1":
        sys.exit(1)

    os.environ["PIANO_VENV_ACTIVE"] = "1"
    if IS_WINDOWS:
        res = subprocess.call([venv_python] + sys.argv)
        sys.exit(res)
    else:
        os.execv(venv_python, [venv_python] + sys.argv)

ensure_uv_virtualenv()


# ==============================================================================
# 2. BÖLÜM: ANA UYGULAMA KODU
# ==============================================================================
import json
import copy
import time
import datetime
import random
import select
import traceback
import threading
import base64
import html as html_lib
from collections import deque
import bisect
import zipfile
import xml.etree.ElementTree as ET
import numpy as np
import hashlib
import pickle

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QComboBox, QSpinBox, QCheckBox, QTabWidget,
    QTableWidget, QTableWidgetItem, QHeaderView, QFileDialog, QMessageBox,
    QGroupBox, QFormLayout, QLineEdit, QAbstractSpinBox, QSlider,
    QRadioButton, QListWidget, QListWidgetItem, QProgressBar,
    QStackedWidget, QSplitter, QScrollArea, QFrame, QButtonGroup,
    QSplashScreen
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, pyqtSlot, QObject, QRectF, QPointF, QPoint, QUrl, QEvent, QThread, QPropertyAnimation, QEasingCurve
from PyQt6.QtGui import QPainter, QPainterPath, QColor, QPen, QFont, QLinearGradient, QPolygonF, QShortcut, QKeySequence, QPixmap

def _configure_webengine_env():
    try:
        import PyQt6
        qt6_dir = os.path.join(os.path.dirname(PyQt6.__file__), "Qt6")
        res_dir = os.path.join(qt6_dir, "resources")
        loc_dir = os.path.join(qt6_dir, "translations", "qtwebengine_locales")
        if not os.path.isdir(res_dir):
            res_dir = "/usr/share/qt6/resources"
        if not os.path.isdir(loc_dir):
            loc_dir = "/usr/share/qt6/translations/qtwebengine_locales"
        if os.path.isdir(res_dir):
            os.environ.setdefault("QTWEBENGINE_RESOURCES_PATH", res_dir)
        if os.path.isdir(loc_dir):
            os.environ.setdefault("QTWEBENGINE_LOCALES_PATH", loc_dir)
        flags = ["--log-level=3", "--disable-logging"]
        existing = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "")
        cleaned_existing = " ".join(
            tok for tok in existing.split()
            if not tok.startswith("--webengine-resources-path") and not tok.startswith("--webengine-locales-path")
        )
        os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = (cleaned_existing + " " + " ".join(flags)).strip()
        os.environ.setdefault("QT_LOGGING_RULES", "js=false;qt.webenginecontext.debug=false")
    except Exception:
        pass

_configure_webengine_env()

from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEngineSettings, QWebEnginePage

import rtmidi
import sounddevice as sd
import soundfile as sf
import mido

if IS_LINUX:
    import evdev
    from evdev import ecodes
elif IS_WINDOWS:
    from pynput import keyboard as win_keyboard

if IS_WINDOWS:
    # Standart Windows Uygulama Veri Dizini: %APPDATA%\PianoStudioPro
    appdata = os.environ.get("APPDATA") or os.path.expanduser(r"~\AppData\Roaming")
    CONFIG_DIR = os.path.join(appdata, "PianoStudioPro")
elif sys.platform == "darwin":
    CONFIG_DIR = os.path.expanduser("~/Library/Application Support/PianoStudioPro")
else:
    # Standart Linux XDG Veri Dizini: ~/.config/PianoStudioPro
    xdg_config = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    CONFIG_DIR = os.path.join(xdg_config, "PianoStudioPro")

# Kısıtlı veya salt-okunur ortamlarda güvenli yerel veri dizini geri dönüşü
try:
    os.makedirs(CONFIG_DIR, exist_ok=True)
    _t_f = os.path.join(CONFIG_DIR, ".write_check")
    with open(_t_f, "w") as _f:
        _f.write("1")
    os.remove(_t_f)
except Exception:
    CONFIG_DIR = os.path.join(BASE_DIR, "data")
    os.makedirs(CONFIG_DIR, exist_ok=True)

PROFILES_DIR = os.path.join(CONFIG_DIR, "profiles")
CALIB_PROFILES_DIR = os.path.join(CONFIG_DIR, "calibration_profiles")
SOUND_PROFILES_DIR = os.path.join(CONFIG_DIR, "sound_profiles")
FX_PROFILES_DIR = os.path.join(CONFIG_DIR, "fx_profiles")
RECORDINGS_DIR = os.path.join(CONFIG_DIR, "recordings")
PIECES_DIR = os.path.join(CONFIG_DIR, "pieces")
LOG_FILE_PATH = os.path.join(CONFIG_DIR, "last_session.log")
SFIZZ_LOG_PATH = os.path.join(CONFIG_DIR, "sfizz_engine.log")

for _d in [PROFILES_DIR, CALIB_PROFILES_DIR, SOUND_PROFILES_DIR, FX_PROFILES_DIR, RECORDINGS_DIR, PIECES_DIR]:
    os.makedirs(_d, exist_ok=True)


# --- ARKA PLAN SESSİZ LOG SİSTEMİ ---
class SessionLogger:
    def __init__(self, log_path: str):
        self.log_path = log_path
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        try:
            with open(self.log_path, "w", encoding="utf-8") as f:
                ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                f.write(f"=== Piano Studio Pro Oturum Başlangıcı: {ts} ({sys.platform}) ===\n")
        except Exception:
            pass

    def info(self, msg: str):
        self._write("INFO", msg)

    def warn(self, msg: str):
        self._write("WARN", msg)

    def error(self, msg: str):
        self._write("ERROR", msg)

    def _write(self, level: str, msg: str):
        ts = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        try:
            with open(self.log_path, "a", encoding="utf-8") as f:
                f.write(f"[{ts}] [{level}] {msg}\n")
        except Exception:
            pass

logger = SessionLogger(LOG_FILE_PATH)

# --- SENTRY VE YEREL DEĞİŞKEN YAKALAYICI (CRASH INSPECTOR) ---
SENTRY_DSN = os.environ.get("PIANO_SENTRY_DSN", "").strip()
try:
    import sentry_sdk
    if SENTRY_DSN:
        sentry_sdk.init(
            dsn=SENTRY_DSN,
            traces_sample_rate=0.2,
            include_local_variables=True,
            release="piano-studio-pro@1.0.0"
        )
        logger.info("Sentry hata izleme sistemi aktif edildi.")
except Exception:
    sentry_sdk = None

def _safe_repr_value(val, max_len: int = 180) -> str:
    try:
        if isinstance(val, np.ndarray):
            return f"<ndarray shape={val.shape} dtype={val.dtype}>"
        r = repr(val)
        return (r[:max_len] + "...[kesildi]") if len(r) > max_len else r
    except Exception:
        return "<repr hatası>"

def format_crash_with_locals(exc_type, exc_value, exc_tb) -> str:
    lines = ["=== DETAYLI HATA VE DEĞİŞKEN RAPORU (CRASH DUMP) ==="]
    lines.extend(traceback.format_exception(exc_type, exc_value, exc_tb))
    lines.append("\n--- ÇÖKME ANINDAKİ YEREL DEĞİŞKENLER (LOCAL VARIABLES) ---")
    tb_curr = exc_tb
    frame_idx = 0
    while tb_curr is not None:
        frame = tb_curr.tb_frame
        func_name = frame.f_code.co_name
        file_name = os.path.basename(frame.f_code.co_filename)
        line_no = tb_curr.tb_lineno
        lines.append(f"\n[Kare #{frame_idx}] {file_name}:{line_no} -> {func_name}()")
        for k, v in list(frame.f_locals.items())[:25]:
            if k.startswith("__"):
                continue
            lines.append(f"    {k} = {_safe_repr_value(v)}")
        tb_curr = tb_curr.tb_next
        frame_idx += 1
    return "\n".join(lines)

def _global_exception_hook(exc_type, exc_value, exc_tb):
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return
    detailed_report = format_crash_with_locals(exc_type, exc_value, exc_tb)
    logger.error(detailed_report)
    crash_file = os.path.join(
        CONFIG_DIR,
        f"crash_report_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    )
    try:
        with open(crash_file, "w", encoding="utf-8") as cf:
            cf.write(detailed_report)
    except Exception:
        pass
    if sentry_sdk is not None and SENTRY_DSN:
        try:
            sentry_sdk.capture_exception((exc_type, exc_value, exc_tb))
        except Exception:
            pass
    sys.__excepthook__(exc_type, exc_value, exc_tb)

sys.excepthook = _global_exception_hook


# --- BİLİMSEL PERDE NOTASYONU (SPN) VE MÜZİK TEORİSİ VERİ TABANI ---
NOTE_NAMES = ['C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B']

SCALES_DICT = {
    "Majör (Ionian)": [0, 2, 4, 5, 7, 9, 11, 12],
    "Doğal Minör (Aeolian)": [0, 2, 3, 5, 7, 8, 10, 12],
    "Harmonik Minör": [0, 2, 3, 5, 7, 8, 11, 12],
    "Melodik Minör": [0, 2, 3, 5, 7, 9, 11, 12],
    "Dorian": [0, 2, 3, 5, 7, 9, 10, 12],
    "Phrygian": [0, 1, 3, 5, 7, 8, 10, 12],
    "Lydian": [0, 2, 4, 6, 7, 9, 11, 12],
    "Mixolydian": [0, 2, 4, 5, 7, 9, 10, 12],
    "Majör Pentatonik": [0, 2, 4, 7, 9, 12],
    "Minör Pentatonik": [0, 3, 5, 7, 10, 12],
    "Blues Gamı": [0, 3, 5, 6, 7, 10, 12],
    "Kromatik (Yarım Ses)": list(range(13))
}

CHORDS_DICT = {
    "Majör Üçlü (Maj)": [0, 4, 7],
    "Minör Üçlü (Min)": [0, 3, 7],
    "Eksik Üçlü (Dim)": [0, 3, 6],
    "Artmış Üçlü (Aug)": [0, 4, 8],
    "Askıda İkili (Sus2)": [0, 2, 7],
    "Askıda Dörtlü (Sus4)": [0, 5, 7],
    "Majör Yedili (Maj7)": [0, 4, 7, 11],
    "Minör Yedili (Min7)": [0, 3, 7, 10],
    "Dominant Yedili (Dom7)": [0, 4, 7, 10],
    "Yarı Eksik Yedili (m7b5)": [0, 3, 6, 10],
    "Tam Eksik Yedili (Dim7)": [0, 3, 6, 9]
}

def midi_to_spn(midi_val: int) -> str:
    if not (0 <= midi_val <= 127):
        return "---"
    return f"{NOTE_NAMES[midi_val % 12]}{(midi_val // 12) - 1}"

def spn_to_midi(spn_str: str) -> int:
    if not isinstance(spn_str, str):
        return None
    spn = spn_str.strip().upper()
    if not spn:
        return None
    if len(spn) >= 3 and spn[1] in ['#', 'B']:
        note_part, oct_part = spn[:2], spn[2:]
        if note_part.endswith('B'):
            note_part = {'DB': 'C#', 'EB': 'D#', 'GB': 'F#', 'AB': 'G#', 'BB': 'A#'}.get(note_part, note_part)
    else:
        note_part, oct_part = spn[:1], spn[1:]
    try:
        if note_part in NOTE_NAMES:
            m = (int(oct_part) + 1) * 12 + NOTE_NAMES.index(note_part)
            if 0 <= m <= 127:
                return m
    except ValueError:
        pass
    return None

ALL_88_NOTES_SPN = [midi_to_spn(m) for m in range(21, 109)]

INTERVAL_NAMES_TR = {
    0: "Tam Birli (Unison)",
    1: "Küçük İkili (m2)",
    2: "Büyük İkili (M2)",
    3: "Küçük Üçlü (m3)",
    4: "Büyük Üçlü (M3)",
    5: "Tam Dörtlü (P4)",
    6: "Artmış Dörtlü / Triton (TT)",
    7: "Tam Beşli (P5)",
    8: "Küçük Altılı (m6)",
    9: "Büyük Altılı (M6)",
    10: "Küçük Yedili (m7)",
    11: "Büyük Yedili (M7)",
    12: "Tam Sekizli (Oktav)"
}

CHORD_RECOGNITION_TEMPLATES = [
    ({0, 4, 7}, ""),
    ({0, 3, 7}, "m"),
    ({0, 3, 6}, "dim"),
    ({0, 4, 8}, "aug"),
    ({0, 2, 7}, "sus2"),
    ({0, 5, 7}, "sus4"),
    ({0, 7}, "5"),
    ({0, 4, 7, 11}, "maj7"),
    ({0, 4, 11}, "maj7(no5)"),
    ({0, 3, 7, 10}, "m7"),
    ({0, 3, 10}, "m7(no5)"),
    ({0, 4, 7, 10}, "7"),
    ({0, 4, 10}, "7(no5)"),
    ({0, 3, 6, 10}, "m7b5"),
    ({0, 3, 6, 9}, "dim7"),
    ({0, 3, 7, 11}, "m(maj7)"),
    ({0, 4, 7, 9}, "6"),
    ({0, 3, 7, 9}, "m6"),
    ({0, 2, 4, 7}, "add9"),
    ({0, 2, 3, 7}, "m(add9)"),
    ({0, 2, 4, 7, 10}, "9"),
    ({0, 2, 4, 7, 11}, "maj9"),
    ({0, 2, 3, 7, 10}, "m9"),
    ({0, 5, 7, 10}, "7sus4"),
]

def detect_live_chord(midi_notes) -> str:
    notes = sorted(set(int(n) for n in midi_notes if 0 <= int(n) <= 127))
    if not notes:
        return "---"
    if len(notes) == 1:
        return f"{midi_to_spn(notes[0])} (Tek Nota)"
    if len(notes) == 2:
        semi = abs(notes[1] - notes[0])
        iv_name = INTERVAL_NAMES_TR.get(semi if semi <= 12 else (semi % 12), f"{semi} Yarım Ses")
        return f"{midi_to_spn(notes[0])}-{midi_to_spn(notes[1])} [{iv_name}]"

    bass_note = notes[0]
    bass_pc = bass_note % 12
    pcs = {n % 12 for n in notes}

    best_match = None
    best_score = -999

    for root_pc in range(12):
        rel_pcs = {(pc - root_pc) % 12 for pc in pcs}
        if 0 not in rel_pcs:
            continue
        for tmpl_set, suffix in CHORD_RECOGNITION_TEMPLATES:
            if rel_pcs == tmpl_set:
                score = 100 + len(tmpl_set) * 5 + (15 if root_pc == bass_pc else 0)
                if score > best_score:
                    best_score = score
                    best_match = (root_pc, suffix)
            elif tmpl_set.issubset(rel_pcs) and len(rel_pcs) - len(tmpl_set) == 1:
                extra = list(rel_pcs - tmpl_set)[0]
                ext_lbl = {1: "(b9)", 2: "(add9)", 5: "(11)", 6: "(#11)", 8: "(b13)", 9: "(13)"}.get(extra)
                if ext_lbl:
                    score = 75 + len(tmpl_set) * 4 + (15 if root_pc == bass_pc else 0)
                    if score > best_score:
                        best_score = score
                        best_match = (root_pc, f"{suffix}{ext_lbl}")

    if best_match is not None:
        root_pc, suffix = best_match
        root_name = NOTE_NAMES[root_pc]
        bass_name = NOTE_NAMES[bass_pc]
        if root_pc != bass_pc:
            return f"{root_name}{suffix}/{bass_name}"
        return f"{root_name}{suffix}"

    return " + ".join(NOTE_NAMES[n % 12] for n in notes[:4])


# Standart Gam & Akor Parmak Numarası Motoru (1: Başparmak ... 5: Serçe Parmak)
SCALE_RH_FINGERS = {
    "C": [1, 2, 3, 1, 2, 3, 4, 5],
    "G": [1, 2, 3, 1, 2, 3, 4, 5],
    "D": [1, 2, 3, 1, 2, 3, 4, 5],
    "A": [1, 2, 3, 1, 2, 3, 4, 5],
    "E": [1, 2, 3, 1, 2, 3, 4, 5],
    "B": [1, 2, 3, 1, 2, 3, 4, 5],
    "F": [1, 2, 3, 4, 1, 2, 3, 4],
    "C#": [2, 3, 1, 2, 3, 4, 1, 2],
    "D#": [3, 1, 2, 3, 4, 1, 2, 3],
    "F#": [2, 3, 4, 1, 2, 3, 1, 2],
    "G#": [3, 4, 1, 2, 3, 1, 2, 3],
    "A#": [2, 1, 2, 3, 1, 2, 3, 4],
}

SCALE_LH_FINGERS = {
    "C": [5, 4, 3, 2, 1, 3, 2, 1],
    "G": [5, 4, 3, 2, 1, 3, 2, 1],
    "D": [5, 4, 3, 2, 1, 3, 2, 1],
    "A": [5, 4, 3, 2, 1, 3, 2, 1],
    "E": [5, 4, 3, 2, 1, 3, 2, 1],
    "F": [5, 4, 3, 2, 1, 3, 2, 1],
    "B": [4, 3, 2, 1, 4, 3, 2, 1],
    "C#": [3, 2, 1, 4, 3, 2, 1, 3],
    "D#": [2, 1, 4, 3, 2, 1, 3, 2],
    "F#": [4, 3, 2, 1, 3, 2, 1, 4],
    "G#": [3, 2, 1, 4, 3, 2, 1, 3],
    "A#": [3, 2, 1, 4, 3, 2, 1, 2],
}

def compute_scale_or_chord_Traversal_fingers(seq: list, is_chord: bool, root_name: str = "C", dir_text: str = "") -> list:
    if not seq:
        return []
    is_lh = (sum(seq) / len(seq)) < 60
    if is_chord:
        n_cnt = len(seq)
        if not is_lh:
            if n_cnt == 2:
                return [1, 3]
            if n_cnt == 3:
                return [1, 2, 5] if "1. Çevrim" in dir_text else [1, 3, 5]
            return [1, 2, 3, 5][:n_cnt] + [5] * max(0, n_cnt - 4)
        else:
            if n_cnt == 2:
                return [3, 1]
            if n_cnt == 3:
                return [5, 3, 1]
            return [5, 3, 2, 1][:n_cnt] + [1] * max(0, n_cnt - 4)

    base_pat = (SCALE_LH_FINGERS if is_lh else SCALE_RH_FINGERS).get(root_name, [1, 2, 3, 1, 2, 3, 4, 5])
    if "Yalnızca İnici" in dir_text:
        rev_pat = list(reversed(base_pat))
        return [rev_pat[i % len(rev_pat)] for i in range(len(seq))]
    elif "Yalnızca Çıkıcı" in dir_text:
        return [base_pat[i % len(base_pat)] for i in range(len(seq))]
    else:
        asc_len = (len(seq) + 1) // 2
        asc_f = [base_pat[i % len(base_pat)] for i in range(asc_len)]
        return asc_f + list(reversed(asc_f[:-1]))[:max(0, len(seq) - asc_len)]


def compute_smart_hand_fingerings_for_steps(steps: list, xml_finger_map: dict = None):
    if xml_finger_map is None:
        xml_finger_map = {}

    def assign_hand_stream(hand_key: str, is_right: bool):
        prev_note = None
        prev_finger = None
        for st in steps:
            fingers_dict = st.setdefault("fingers", {})
            h_notes = sorted(st.get(hand_key, set()))
            if not h_notes:
                continue
            t_key = round(float(st.get("time", 0.0)), 3)
            # Çoklu ses (akor) ise:
            if len(h_notes) >= 2:
                n_cnt = len(h_notes)
                chord_f = ([1, 3, 5] if n_cnt == 3 else ([1, 2, 3, 5] if n_cnt >= 4 else [1, 3])) if is_right else (
                          ([5, 3, 1] if n_cnt == 3 else ([5, 3, 2, 1] if n_cnt >= 4 else [3, 1])))
                for idx_n, m_val in enumerate(h_notes):
                    explicit_f = xml_finger_map.get((t_key, m_val))
                    fingers_dict[m_val] = explicit_f if explicit_f else chord_f[min(idx_n, len(chord_f) - 1)]
                prev_note = h_notes[-1 if is_right else 0]
                prev_finger = fingers_dict[prev_note]
                continue

            m_val = h_notes[0]
            explicit_f = xml_finger_map.get((t_key, m_val))
            if explicit_f:
                f_val = explicit_f
            elif prev_note is None:
                f_val = 2 if (m_val % 12) in (1, 3, 6, 8, 10) else (1 if is_right else 5)
            else:
                diff = m_val - prev_note
                if diff == 0:
                    f_val = prev_finger
                elif is_right:
                    if diff > 0:
                        step_f = 1 if abs(diff) <= 2 else (2 if abs(diff) <= 4 else 3)
                        f_val = prev_finger + step_f
                        if f_val > 5:
                            f_val = 1 if (m_val % 12) not in (1, 3, 6, 8, 10) else 2
                    else:
                        step_f = 1 if abs(diff) <= 2 else 2
                        f_val = prev_finger - step_f
                        if f_val < 1:
                            f_val = 3 if abs(diff) <= 3 else 4
                else:
                    if diff > 0:
                        step_f = 1 if abs(diff) <= 2 else 2
                        f_val = prev_finger - step_f
                        if f_val < 1:
                            f_val = 3 if (m_val % 12) not in (1, 3, 6, 8, 10) else 2
                    else:
                        step_f = 1 if abs(diff) <= 2 else (2 if abs(diff) <= 4 else 3)
                        f_val = prev_finger + step_f
                        if f_val > 5:
                            f_val = 1
            f_val = int(np.clip(f_val, 1, 5))
            fingers_dict[m_val] = f_val
            prev_note = m_val
            prev_finger = f_val

    assign_hand_stream("rh", True)
    assign_hand_stream("lh", False)


class PerformanceMetricsTracker:
    """Gerçek Zamanlama (ms) ve Dinamik (Velocity) Karnesi Hesaplayıcısı."""
    def __init__(self):
        self.reset()

    def reset(self):
        self.timing_deltas_ms = []
        self.vel_Target_pairs = []
        self.correct_hits = 0
        self.wrong_hits = 0
        self.perfect_count = 0
        self.early_count = 0
        self.late_count = 0
        self.last_step_ready_clock = time.perf_counter()

    def mark_step_ready(self):
        self.last_step_ready_clock = time.perf_counter()

    def record_hit(self, is_correct: bool, user_vel: int, target_vel: int = 85, timing_delta_ms: float = None) -> str:
        if not is_correct:
            self.wrong_hits += 1
            return "❌ Hatalı Nota"

        self.correct_hits += 1
        target_vel = max(1, min(127, int(target_vel or 85)))
        user_vel = max(1, min(127, int(user_vel or 85)))
        self.vel_Target_pairs.append((user_vel, target_vel))

        if timing_delta_ms is None:
            react_ms = (time.perf_counter() - self.last_step_ready_clock) * 1000.0
            timing_delta_ms = float(np.clip(react_ms - 180.0, -250.0, 250.0))

        self.timing_deltas_ms.append(float(timing_delta_ms))
        abs_dt = abs(timing_delta_ms)
        if abs_dt <= 45.0:
            self.perfect_count += 1
            t_tag = "🎯 Tam Zamanında"
        elif timing_delta_ms < -45.0:
            self.early_count += 1
            t_tag = f"⚡ Erken ({int(timing_delta_ms)}ms)"
        else:
            self.late_count += 1
            t_tag = f"🐢 Geç (+{int(timing_delta_ms)}ms)"

        vel_diff = user_vel - target_vel
        if abs(vel_diff) <= 14:
            v_tag = f"💥 Dengeli ({user_vel}/{target_vel})"
        elif vel_diff > 14:
            v_tag = f"🔊 Sert (+{vel_diff} Vel)"
        else:
            v_tag = f"🔉 Yumuşak ({vel_diff} Vel)"

        return f"{t_tag}  |  {v_tag}"

    def build_summary_dict(self) -> dict:
        total_attempts = self.correct_hits + self.wrong_hits
        note_acc = (self.correct_hits / max(1, total_attempts)) * 100.0 if total_attempts > 0 else 100.0

        if self.timing_deltas_ms:
            avg_abs_ms = float(np.mean(np.abs(self.timing_deltas_ms)))
            rhythm_score = float(np.clip(100.0 - (avg_abs_ms / 2.2), 0.0, 100.0))
        else:
            avg_abs_ms = 0.0
            rhythm_score = 100.0

        if self.vel_Target_pairs:
            avg_vel_err = float(np.mean([abs(u - t) for u, t in self.vel_Target_pairs]))
            dyn_score = float(np.clip(100.0 - (avg_vel_err * 1.4), 0.0, 100.0))
        else:
            avg_vel_err = 0.0
            dyn_score = 100.0

        overall = 0.50 * note_acc + 0.30 * rhythm_score + 0.20 * dyn_score
        if overall >= 94:
            grade = "S (Kusursuz)"
        elif overall >= 85:
            grade = "A (Çok İyi)"
        elif overall >= 72:
            grade = "B (İyi)"
        elif overall >= 58:
            grade = "C (Geliştirilmeli)"
        else:
            grade = "D (Pratik Gerekli)"

        return {
            "total_attempts": total_attempts,
            "correct_hits": self.correct_hits,
            "wrong_hits": self.wrong_hits,
            "note_acc": note_acc,
            "avg_abs_ms": avg_abs_ms,
            "rhythm_score": rhythm_score,
            "perfect_count": self.perfect_count,
            "early_count": self.early_count,
            "late_count": self.late_count,
            "avg_vel_err": avg_vel_err,
            "dyn_score": dyn_score,
            "overall": overall,
            "grade": grade
        }


# --- VARSAYILAN AYARLAR ---
DEFAULT_BASE_KEYMAP = {
    '1': 12, '2': 14, '3': 16, '4': 17, '5': 19, '6': 21, '7': 23, '8': 24, '9': 26, '0': 28,
    'q': 29, 'w': 31, 'e': 33, 'r': 35, 't': 36, 'y': 38, 'u': 40, 'apostrophe': 41, 'o': 43, 'p': 45,
    'a': 47, 's': 48, 'd': 50, 'f': 52, 'g': 53, 'h': 55, 'j': 57, 'k': 59, 'l': 60,
    'z': 62, 'x': 64, 'c': 65, 'v': 67, 'b': 69, 'n': 71, 'm': 72
}

DEFAULT_ACOUSTIC_PARAMS = {
    "sub_bass_boost": 88,
    "low_mid_warmth": 65,
    "brightness": 72,
    "high_treble_boost": 65,
    "timbre_tilt": 50,
    "strike_position": 50,
    "even_harmonics": 55,
    "treble_bell_body": 70,
    "hammer_click": 70,
    "detune_width": 50,
    "attack_ms": 3,
    "sustain_decay": 82,
    "release_ms": 230,
    "master_gain": 85,
    "stereo_width": 75,
    "stereo_perspective": 0,
    "bass_mono_focus": 30,
    "pan_curve_tilt": 0,
    "mech_stereo_link": 85,
    "mech_key_down": 35,
    "mech_key_up": 25,
    "mech_damper": 30,
    "mech_pedal": 35,
    "mech_unacorda": 30,
    "mech_sostenuto": 25
}

DEFAULT_PEDALBOARD_FX_PARAMS = {
    "fx_master_enable": 1,
    "eq_enable": 1,
    "eq_hpf_hz": 28,
    "eq_low_shelf_db": 15,
    "eq_low_shelf_hz": 95,
    "eq_low_mid_db": 10,
    "eq_low_mid_hz": 320,
    "eq_high_mid_db": 5,
    "eq_high_mid_hz": 2400,
    "eq_high_shelf_db": 15,
    "eq_high_shelf_hz": 6500,
    "eq_lpf_hz": 18500,
    "comp_enable": 1,
    "comp_threshold_db": -18,
    "comp_ratio": 25,
    "comp_attack_ms": 15,
    "comp_release_ms": 140,
    "reverb_enable": 1,
    "reverb_room_size": 42,
    "reverb_damping": 48,
    "reverb_wet_level": 24,
    "reverb_dry_level": 92,
    "reverb_width": 100,
    "reverb_freeze": 0,
    "delay_enable": 0,
    "delay_seconds_ms": 280,
    "delay_feedback": 22,
    "delay_mix": 15,
    "chorus_enable": 0,
    "chorus_rate_hz": 85,
    "chorus_depth": 22,
    "chorus_centre_delay_ms": 7,
    "chorus_feedback": 10,
    "chorus_mix": 18,
    "phaser_enable": 0,
    "phaser_rate_hz": 60,
    "phaser_depth": 35,
    "phaser_centre_hz": 1100,
    "phaser_feedback": 15,
    "phaser_mix": 20,
    "drive_enable": 0,
    "drive_db": 40,
    "drive_mix": 25,
    "clip_enable": 1,
    "clip_threshold_db": -10,
    "limiter_enable": 1,
    "limiter_threshold_db": -10,
    "limiter_release_ms": 60,
    "fx_output_gain_db": 0
}

DEFAULT_GLOBAL_SETTINGS = {
    "driver_mode": "custom_synth",
    "global_audio_output": "default",
    "midi_port_name": "Virtual (Carla)",
    "midi_in_port_name": "Yok",
    "sfz_path": "",
    "active_calibration_profile": "Varsayılan",
    "active_sound_profile": "Varsayılan",
    "active_fx_profile": "Varsayılan",
    "ui_scale_pct": 100,
    "notation_zoom_pct": 92,
    "notation_horizontal": False,
    "notation_follow_cursor": True,
    "waterfall_lookahead_ms": 2800,
    "note_press_tolerance_ms": 200,
    "waterfall_mode": 0,
    "waterfall_hand": 0,
    "waterfall_pedal": 0,
    "waterfall_tempo_pct": 100,
    "waterfall_ab_loop": False,
    "waterfall_loop_a": 1,
    "waterfall_loop_b": 16,
    "waterfall_speed_up": False,
    "waterfall_target_tempo": 100,
    "active_workspace_idx": 0,
    "active_settings_tab_idx": 0,
    "active_profile_name": "Varsayılan",
    "last_piece_path": "",
    "last_selected_recording": "",
    "perf_bpm": 120,
    "perf_signature": "4/4",
    "edu_mode_txt": "Parça Çalışması: Beklemeli (Adım Adım)",
    "edu_hand_txt": "İki El Birlikte (Tam)",
    "edu_pedal_txt": "Pedal Rehberi (Görsel + Serbest)",
    "edu_tempo_pct": 100,
    "edu_root_txt": "C",
    "edu_octave": 4,
    "edu_type_txt": "Majör (Ionian)",
    "edu_dir_txt": "Çıkıcı ve İnici (Tam)",
    "edu_ab_loop": False,
    "edu_loop_a": 1,
    "edu_loop_b": 16,
    "edu_speed_trainer": False,
    "edu_target_tempo": 100,
    "piece_ab_profiles": {},
    "splitter_main_v": [540, 210],
    "splitter_main_h": [185, 1100],
    "splitter_edu_h": [320, 760],
    "pc_keyboard_active": True,
    "synth_acoustic_params": DEFAULT_ACOUSTIC_PARAMS.copy(),
    "pedalboard_fx_params": DEFAULT_PEDALBOARD_FX_PARAMS.copy(),
    "pedals": {
        "sustain":   {"key": "space",  "mode": "hold",   "cc": 64, "val_on": 127, "val_off": 0, "active": True},
        "sostenuto": {"key": "alt_l",  "mode": "hold",   "cc": 66, "val_on": 127, "val_off": 0, "active": True},
        "soft":      {"key": "ctrl_l", "mode": "toggle", "cc": 67, "val_on": 100, "val_off": 0, "active": True}
    },
    "base_keymap": DEFAULT_BASE_KEYMAP.copy()
}

DEFAULT_PROFILE = {
    "octave": 4,
    "transpose": 0,
    "default_velocity": 100,
    "humanize": 6,
    "pc_velocity_rules": [],
    "midi_velocity_offsets": [],
    "custom_mapping": {}
}

DEFAULT_CALIB_PROFILE = {
    "En Hafif": 15,
    "Hafif": 45,
    "Normal": 75,
    "Ağır": 105,
    "En Ağır": 127,
    "y_points": [15, 45, 75, 105, 127],
    "slopes": [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
}

def get_native_samplerate(device=None) -> int:
    try:
        dev_arg = None if device in ("default", "", None) else device
        info = sd.query_devices(dev_arg, 'output')
        sr = int(info.get('default_samplerate', 48000))
        if sr in (44100, 48000, 88200, 96000):
            return sr
    except Exception:
        pass
    return 48000 if IS_LINUX else 44100


# ==============================================================================
# GELİŞMİŞ FİZİKSEL MODELLEME MOTORU (C++ 64-SAMPLE TRUE LOOKAHEAD DSP ÇEKİRDEĞİ)
# ==============================================================================
_FAUST_CPP_KERNEL_SOURCE = r"""
#include <cmath>
#include <cstdint>
#include <cstring>

extern "C" {

struct VoiceState {
    const float* body;
    const float* bright;
    int32_t string_len;
    int32_t loop_start;
    int32_t loop_end;
    int32_t pos;
    float amp_body;
    float amp_bright;
    float rel_env;
    float sustain_env;
    float bright_env;
    float blk_rate_body;
    float blk_rate_bright;
    float l_pan;
    float r_pan;
    float lp_state;
    float lp_coeff_base;
    float lp_coeff_Current;
    float lp_decay_mul;
    int32_t note;
    int32_t key_down;
    int32_t retriggered;
    int32_t sostenuto_captured;
    int32_t alive;
};

void render_voices_cpp(
    VoiceState* voices,
    int32_t num_voices,
    float* mix_l,
    float* mix_r,
    float* bridge_bus,
    int32_t frames,
    float poly_scale_start,
    float poly_scale_end,
    float sustain_level,
    float sostenuto_level,
    float rel_mul,
    float retrig_mul,
    float half_mul,
    int32_t use_half_mul
) {
    if (num_voices <= 0 || frames <= 0) return;

    const float poly_step = (frames > 1) ? ((poly_scale_end - poly_scale_start) / (float)frames) : 0.0f;

    for (int32_t v_idx = 0; v_idx < num_voices; ++v_idx) {
        VoiceState& v = voices[v_idx];
        if (!v.alive || !v.body || !v.bright) continue;

        int32_t pos = v.pos;
        const int32_t loop_start = v.loop_start;
        const int32_t loop_end = v.loop_end;
        const int32_t loop_len = (loop_end > loop_start) ? (loop_end - loop_start) : 1;

        if (pos >= loop_start) {
            v.sustain_env *= v.blk_rate_body;
            v.bright_env *= v.blk_rate_bright;
        }

        const float undamped_tail = (v.note >= 90) ? 0.95f : ((v.note >= 86) ? 0.35f : 0.0f);
        const float sos_hold = v.sostenuto_captured ? sostenuto_level : 0.0f;
        float ped_hold_lvl = sustain_level;
        if (sos_hold > ped_hold_lvl) ped_hold_lvl = sos_hold;
        if (undamped_tail > ped_hold_lvl) ped_hold_lvl = undamped_tail;

        int32_t mode = 0;
        float env_step_mul = 1.0f;

        if (v.retriggered) {
            mode = 1;
            env_step_mul = retrig_mul;
        } else if (v.key_down || ped_hold_lvl >= 0.92f) {
            mode = 0;
            if (v.sustain_env < 0.0005f) {
                v.alive = 0;
                continue;
            }
        } else if (ped_hold_lvl > 0.03f && use_half_mul) {
            mode = 2;
            env_step_mul = half_mul;
        } else {
            mode = 3;
            env_step_mul = rel_mul;
        }

        float rel_env = v.rel_env;
        const float gain_b = v.amp_body * v.sustain_env;
        const float gain_br = v.amp_bright * v.bright_env;
        const float l_pan = v.l_pan;
        const float r_pan = v.r_pan;
        float lp_state = v.lp_state;
        const float lp_base = v.lp_coeff_base;
        float lp_curr = v.lp_coeff_Current;
        const float lp_dec = v.lp_decay_mul;
        float curr_poly = poly_scale_start;

        const float bridge_send = (v.key_down || ped_hold_lvl > 0.15f) ? 0.05f : 0.01f;

        for (int32_t i = 0; i < frames; ++i) {
            if (pos >= loop_end) {
                pos = loop_start + ((pos - loop_start) % loop_len);
            }

            const float raw_b = v.body[pos] * gain_b;
            const float raw_br = v.bright[pos] * gain_br;

            lp_curr = lp_base + (lp_curr - lp_base) * lp_dec;
            lp_state += lp_curr * (raw_br - lp_state);
            float sig = raw_b + lp_state;

            if (mode != 0) {
                rel_env *= env_step_mul;
            }
            sig *= rel_env;

            const float sc = curr_poly;
            mix_l[i] += sig * (l_pan * sc);
            mix_r[i] += sig * (r_pan * sc);
            bridge_bus[i] += sig * (sc * bridge_send);

            curr_poly += poly_step;
            ++pos;
        }

        v.pos = pos;
        v.rel_env = rel_env;
        v.lp_state = lp_state;
        v.lp_coeff_Current = lp_curr;

        if (mode != 0 && (rel_env < 0.0008f || v.sustain_env < 0.0005f)) {
            v.alive = 0;
        }
    }
}

void process_sympathetic_harp_cpp(
    const float* bridge_bus,
    float* mix_l,
    float* mix_r,
    int32_t frames,
    float symp_gain,
    float feedback_gain,
    float damp_coeff,
    float signed_stereo_width,
    float* s0, float* s1, float* s2, float* s3, float* s4, float* s5,
    const int32_t* lens,
    int32_t* ptrs,
    float* lp_states,
    float* dc_prev_in,
    float* dc_prev_out
) {
    if (symp_gain <= 0.0002f) return;

    float* bufs[6] = {s0, s1, s2, s3, s4, s5};
    const float base_pos[6] = {-0.75f, -0.45f, -0.15f, 0.15f, 0.45f, 0.75f};
    const float sw = (signed_stereo_width > 1.5f) ? 1.5f : ((signed_stereo_width < -1.5f) ? -1.5f : signed_stereo_width);
    float pan_l[6];
    float pan_r[6];
    for (int k = 0; k < 6; ++k) {
        float p_pos = base_pos[k] * sw;
        if (p_pos > 0.95f) p_pos = 0.95f;
        else if (p_pos < -0.95f) p_pos = -0.95f;
        pan_l[k] = 0.5f * (1.0f - p_pos);
        pan_r[k] = 0.5f * (1.0f + p_pos);
    }
    const float hh_scale = 2.0f / 6.0f;
    const float fb_safe = (feedback_gain > 0.86f) ? 0.86f : ((feedback_gain < 0.1f) ? 0.1f : feedback_gain);

    for (int32_t i = 0; i < frames; ++i) {
        const float exc = bridge_bus[i] * 0.08f;
        float outs[6];
        float sum_all = 0.0f;

        for (int k = 0; k < 6; ++k) {
            const int32_t p = ptrs[k];
            const float raw = bufs[k][p];
            float lp = lp_states[k] + damp_coeff * (raw - lp_states[k]);
            lp_states[k] = lp;
            const float dc_out = lp - dc_prev_in[k] + 0.995f * dc_prev_out[k];
            dc_prev_in[k] = lp;
            dc_prev_out[k] = dc_out;
            outs[k] = dc_out;
            sum_all += dc_out;
        }

        const float coupling = sum_all * hh_scale;
        float out_l = 0.0f;
        float out_r = 0.0f;

        for (int k = 0; k < 6; ++k) {
            int32_t p = ptrs[k];
            float next_val = exc + (outs[k] - coupling) * fb_safe;
            if (!std::isfinite(next_val)) next_val = 0.0f;
            else if (next_val > 1.2f) next_val = 1.2f;
            else if (next_val < -1.2f) next_val = -1.2f;
            bufs[k][p] = next_val;
            ++p;
            if (p >= lens[k]) p = 0;
            ptrs[k] = p;

            out_l += outs[k] * pan_l[k];
            out_r += outs[k] * pan_r[k];
        }

        mix_l[i] += out_l * symp_gain;
        mix_r[i] += out_r * symp_gain;
    }
}

void process_master_fdn_and_limiter_cpp(
    float* mix_l,
    float* mix_r,
    int32_t frames,
    float rev_amount,
    float sustain_level,
    float* b0, float* b1, float* b2, float* b3,
    int32_t d0_len, int32_t d1_len, int32_t d2_len, int32_t d3_len,
    int32_t* ptrs,
    float* lp_hist,
    float* lim_env_ptr,
    float* lim_gain_smooth_ptr,
    float* look_l,
    float* look_r,
    int32_t* look_ptr,
    int32_t look_len
) {
    if (rev_amount > 0.005f) {
        float* bufs[4] = {b0, b1, b2, b3};
        int32_t lens[4] = {d0_len, d1_len, d2_len, d3_len};
        const float wet_scale = (rev_amount <= 1.0f) ? (rev_amount * 0.25f) : (0.25f + (rev_amount - 1.0f) * 0.15f);
        const float rev_clamped = (rev_amount > 1.2f) ? 1.2f : rev_amount;
        float fb = (0.65f + (0.038f * sustain_level)) * (0.48f + 0.36f * rev_clamped);
        if (fb > 0.83f) fb = 0.83f;

        for (int32_t i = 0; i < frames; ++i) {
            const float mono_in = (mix_l[i] + mix_r[i]) * 0.16f;
            float d[4];

            for (int k = 0; k < 4; ++k) {
                int32_t p = ptrs[k];
                const float out_val = bufs[k][p];
                const float h0 = lp_hist[k * 2 + 0];
                const float h1 = lp_hist[k * 2 + 1];
                d[k] = 0.56f * out_val + 0.31f * h1 + 0.13f * h0;
                lp_hist[k * 2 + 0] = h1;
                lp_hist[k * 2 + 1] = out_val;
            }

            const float s_sum = (d[0] + d[1] + d[2] + d[3]) * 0.5f;
            const float in_sigs[4] = {
                mono_in + (s_sum - d[0]) * fb,
                -mono_in + (s_sum - d[1]) * fb,
                mono_in * 0.85f + (s_sum - d[2]) * fb,
                -mono_in * 0.85f + (s_sum - d[3]) * fb
            };

            for (int k = 0; k < 4; ++k) {
                int32_t p = ptrs[k];
                float sv = in_sigs[k];
                if (!std::isfinite(sv)) sv = 0.0f;
                else if (sv > 2.5f) sv = 2.5f;
                else if (sv < -2.5f) sv = -2.5f;
                bufs[k][p] = sv;
                ++p;
                if (p >= lens[k]) p = 0;
                ptrs[k] = p;
            }

            mix_l[i] += (d[0] + d[2]) * wet_scale;
            mix_r[i] += (d[1] + d[3]) * wet_scale;
        }
    }

    // --- GERÇEK 64-ÖRNEKLEM İLERİ-BAKIŞLI (TRUE LOOKAHEAD) SIFIR-CIZIRTILI MASTER LIMITER ---
    float env = *lim_env_ptr;
    float g_smooth = *lim_gain_smooth_ptr;
    int32_t l_ptr = *look_ptr;
    const float ceiling = 0.88f;
    const float rel_mul = 0.9993f;
    const float g_atk_c = 1.0f / (float)(look_len > 4 ? look_len : 32);
    const float g_rel_c = 0.0015f;

    for (int32_t i = 0; i < frames; ++i) {
        float in_l = mix_l[i];
        float in_r = mix_r[i];
        if (!std::isfinite(in_l)) in_l = 0.0f;
        if (!std::isfinite(in_r)) in_r = 0.0f;

        const float al = std::fabs(in_l);
        const float ar = std::fabs(in_r);
        const float pk = (al > ar) ? al : ar;

        // Anlık tepe yakalama (0.0 ms atak - hiçbir transient kaçmaz)
        if (pk > env) {
            env = pk;
        } else {
            env = pk + (env - pk) * rel_mul;
        }

        const float target_g = (env > ceiling) ? (ceiling / (env + 1e-6f)) : 1.0f;
        if (target_g < g_smooth) {
            g_smooth += g_atk_c * (target_g - g_smooth);
        } else {
            g_smooth += g_rel_c * (target_g - g_smooth);
        }

        // Gecikme hattından (lookahead buffer) 1.3 ms önceki sesi oku ve yumuşatılmış kazançla çarp
        const float delayed_l = look_l[l_ptr];
        const float delayed_r = look_r[l_ptr];
        look_l[l_ptr] = in_l;
        look_r[l_ptr] = in_r;
        ++l_ptr;
        if (l_ptr >= look_len) l_ptr = 0;

        float ol = delayed_l * g_smooth;
        float or_val = delayed_r * g_smooth;

        // Son güvenlik yastığı (yalnızca 0.92 üstünde ultra-yumuşak doygunluk)
        if (ol > 0.92f) ol = 0.92f + 0.06f * std::tanh((ol - 0.92f) / 0.06f);
        else if (ol < -0.92f) ol = -0.92f - 0.06f * std::tanh((-ol - 0.92f) / 0.06f);

        if (or_val > 0.92f) or_val = 0.92f + 0.06f * std::tanh((or_val - 0.92f) / 0.06f);
        else if (or_val < -0.92f) or_val = -0.92f - 0.06f * std::tanh((-or_val - 0.92f) / 0.06f);

        mix_l[i] = ol;
        mix_r[i] = or_val;
    }

    *lim_env_ptr = env;
    *lim_gain_smooth_ptr = g_smooth;
    *look_ptr = l_ptr;
}

} // extern "C"
"""

import ctypes

class _CppVoiceState(ctypes.Structure):
    _fields_ = [
        ("body", ctypes.POINTER(ctypes.c_float)),
        ("bright", ctypes.POINTER(ctypes.c_float)),
        ("string_len", ctypes.c_int32),
        ("loop_start", ctypes.c_int32),
        ("loop_end", ctypes.c_int32),
        ("pos", ctypes.c_int32),
        ("amp_body", ctypes.c_float),
        ("amp_bright", ctypes.c_float),
        ("rel_env", ctypes.c_float),
        ("sustain_env", ctypes.c_float),
        ("bright_env", ctypes.c_float),
        ("blk_rate_body", ctypes.c_float),
        ("blk_rate_bright", ctypes.c_float),
        ("l_pan", ctypes.c_float),
        ("r_pan", ctypes.c_float),
        ("lp_state", ctypes.c_float),
        ("lp_coeff_base", ctypes.c_float),
        ("lp_coeff_Current", ctypes.c_float),
        ("lp_decay_mul", ctypes.c_float),
        ("note", ctypes.c_int32),
        ("key_down", ctypes.c_int32),
        ("retriggered", ctypes.c_int32),
        ("sostenuto_captured", ctypes.c_int32),
        ("alive", ctypes.c_int32),
    ]

_GLOBAL_CPP_DSP_LIB = None
_GLOBAL_CPP_COMPILE_TRIED = False

def _get_or_compile_cpp_dsp():
    global _GLOBAL_CPP_DSP_LIB, _GLOBAL_CPP_COMPILE_TRIED
    if _GLOBAL_CPP_COMPILE_TRIED:
        return _GLOBAL_CPP_DSP_LIB
    _GLOBAL_CPP_COMPILE_TRIED = True

    os.makedirs(CONFIG_DIR, exist_ok=True)
    ext = ".dll" if IS_WINDOWS else ".so"
    cpp_path = os.path.join(CONFIG_DIR, "piano_faust_dsp_v6.cpp")
    so_path = os.path.join(CONFIG_DIR, f"libpiano_faust_dsp_v6{ext}")
    bundled_so = os.path.join(BASE_DIR, f"libpiano_faust_dsp_v6{ext}")
    if not os.path.exists(so_path) and os.path.exists(bundled_so):
        try:
            shutil.copy2(bundled_so, so_path)
        except Exception:
            so_path = bundled_so

    try:
        need_build = not os.path.exists(so_path)
        if os.path.exists(cpp_path):
            with open(cpp_path, "r", encoding="utf-8") as f:
                if f.read() != _FAUST_CPP_KERNEL_SOURCE:
                    need_build = True
        else:
            need_build = True

        if need_build:
            with open(cpp_path, "w", encoding="utf-8") as f:
                f.write(_FAUST_CPP_KERNEL_SOURCE)
            compiler = shutil.which("g++") or shutil.which("clang++")
            if compiler:
                cmd = [compiler, "-O3", "-ffast-math", "-shared"]
                if not IS_WINDOWS:
                    cmd.append("-fPIC")
                cmd.extend([cpp_path, "-o", so_path])
                subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        if os.path.exists(so_path):
            lib = ctypes.CDLL(so_path)
            lib.render_voices_cpp.argtypes = [
                ctypes.POINTER(_CppVoiceState), ctypes.c_int32,
                ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_float),
                ctypes.c_int32, ctypes.c_float, ctypes.c_float,
                ctypes.c_float, ctypes.c_float,
                ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_int32
            ]
            lib.render_voices_cpp.restype = None

            lib.process_sympathetic_harp_cpp.argtypes = [
                ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                ctypes.c_int32, ctypes.c_float, ctypes.c_float, ctypes.c_float, ctypes.c_float,
                ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_int32),
                ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_float)
            ]
            lib.process_sympathetic_harp_cpp.restype = None

            lib.process_master_fdn_and_limiter_cpp.argtypes = [
                ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                ctypes.c_int32, ctypes.c_float, ctypes.c_float,
                ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                ctypes.c_int32, ctypes.c_int32, ctypes.c_int32, ctypes.c_int32,
                ctypes.POINTER(ctypes.c_int32), ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_float), ctypes.POINTER(ctypes.c_float),
                ctypes.POINTER(ctypes.c_int32), ctypes.c_int32
            ]
            lib.process_master_fdn_and_limiter_cpp.restype = None
            _GLOBAL_CPP_DSP_LIB = lib
            logger.info("Faust/C++ Native DSP v5 (True 64-Sample Lookahead Limiter) yüklendi.")
    except Exception as e:
        logger.warn(f"C++ DSP v5 derlenemedi, NumPy yedek motoru kullanılacak: {e}")
        _GLOBAL_CPP_DSP_LIB = None

    return _GLOBAL_CPP_DSP_LIB


# ==============================================================================
# SPOTIFY PEDALBOARD STÜDYO EFEKT RACK MOTORU (FİZİKSEL MOTOR & SFIZZ ORTAK DSP)
# ==============================================================================
try:
    import pedalboard as pb
    HAS_PEDALBOARD = True
except Exception:
    pb = None
    HAS_PEDALBOARD = False


class PedalboardMasterRack:
    """
    Hem Fiziksel Piyano Motoru hem de SFZ (sfizz) ses akışı için gerçek zamanlı ve
    çevrimdışı (WAV dışa aktarım) Spotify Pedalboard Stüdyo Efekt Zinciri.
    """
    def __init__(self, sr: int = 48000):
        self.sr = int(sr)
        self.params = DEFAULT_PEDALBOARD_FX_PARAMS.copy()
        self._lock = threading.Lock()
        self.board = None
        self.drive_board = None
        self.drive_mix = 0.0
        self._rebuild_board()

    def set_samplerate(self, sr: int):
        new_sr = int(sr)
        if new_sr != self.sr:
            self.sr = new_sr
            self._rebuild_board()

    def update_params(self, new_params: dict):
        self.params.update(new_params)
        self._rebuild_board()

    def _rebuild_board(self):
        if not HAS_PEDALBOARD:
            return
        p = self.params
        if not int(p.get("fx_master_enable", 1)):
            with self._lock:
                self.board = None
                self.drive_board = None
                self.drive_mix = 0.0
            return

        plugins = []

        # 1. 6-Bant Parametrik Stüdyo EQ & Filtreler
        if int(p.get("eq_enable", 1)):
            hpf_hz = float(np.clip(p.get("eq_hpf_hz", 28), 15.0, 600.0))
            if hpf_hz > 16.0:
                plugins.append(pb.HighpassFilter(cutoff_frequency_hz=hpf_hz))

            low_db = float(np.clip(p.get("eq_low_shelf_db", 15) / 10.0, -24.0, 24.0))
            low_hz = float(np.clip(p.get("eq_low_shelf_hz", 95), 35.0, 450.0))
            if abs(low_db) > 0.05:
                plugins.append(pb.LowShelfFilter(cutoff_frequency_hz=low_hz, gain_db=low_db, q=0.707))

            lmid_db = float(np.clip(p.get("eq_low_mid_db", 10) / 10.0, -24.0, 24.0))
            lmid_hz = float(np.clip(p.get("eq_low_mid_hz", 320), 120.0, 1200.0))
            if abs(lmid_db) > 0.05:
                plugins.append(pb.PeakFilter(cutoff_frequency_hz=lmid_hz, gain_db=lmid_db, q=0.85))

            hmid_db = float(np.clip(p.get("eq_high_mid_db", 5) / 10.0, -24.0, 24.0))
            hmid_hz = float(np.clip(p.get("eq_high_mid_hz", 2400), 800.0, 6500.0))
            if abs(hmid_db) > 0.05:
                plugins.append(pb.PeakFilter(cutoff_frequency_hz=hmid_hz, gain_db=hmid_db, q=0.90))

            high_db = float(np.clip(p.get("eq_high_shelf_db", 15) / 10.0, -24.0, 24.0))
            high_hz = float(np.clip(p.get("eq_high_shelf_hz", 6500), 2500.0, 16000.0))
            if abs(high_db) > 0.05:
                plugins.append(pb.HighShelfFilter(cutoff_frequency_hz=high_hz, gain_db=high_db, q=0.707))

            lpf_hz = float(np.clip(p.get("eq_lpf_hz", 18500), 2000.0, min(20000.0, self.sr * 0.47)))
            if lpf_hz < min(19800.0, self.sr * 0.46):
                plugins.append(pb.LowpassFilter(cutoff_frequency_hz=lpf_hz))

        # 2. Stüdyo Kompresörü
        if int(p.get("comp_enable", 1)):
            c_thresh = float(np.clip(p.get("comp_threshold_db", -18), -60.0, 0.0))
            c_ratio = float(np.clip(p.get("comp_ratio", 25) / 10.0, 1.0, 20.0))
            c_atk = float(np.clip(p.get("comp_attack_ms", 15), 0.5, 250.0))
            c_rel = float(np.clip(p.get("comp_release_ms", 140), 10.0, 1500.0))
            if c_ratio > 1.05:
                plugins.append(pb.Compressor(
                    threshold_db=c_thresh,
                    ratio=c_ratio,
                    attack_ms=c_atk,
                    release_ms=c_rel
                ))

        # 3. Harmonik Sıcaklık / Tube Saturation (Paralel Miks)
        drv_board = None
        drv_mix = 0.0
        if int(p.get("drive_enable", 0)):
            drv_db = float(np.clip(p.get("drive_db", 40) / 10.0, 0.0, 36.0))
            drv_mix = float(np.clip(p.get("drive_mix", 25) / 100.0, 0.0, 1.0))
            if drv_db > 0.1 and drv_mix > 0.01:
                drv_board = pb.Pedalboard([
                    pb.Distortion(drive_db=drv_db),
                    pb.LowpassFilter(cutoff_frequency_hz=min(9500.0, self.sr * 0.44)),
                    pb.Gain(gain_db=-drv_db * 0.55)
                ])

        # 4. Stereo Koro (Chorus)
        if int(p.get("chorus_enable", 0)):
            ch_mix = float(np.clip(p.get("chorus_mix", 18) / 100.0, 0.0, 1.0))
            if ch_mix > 0.005:
                plugins.append(pb.Chorus(
                    rate_hz=float(np.clip(p.get("chorus_rate_hz", 85) / 100.0, 0.05, 10.0)),
                    depth=float(np.clip(p.get("chorus_depth", 22) / 100.0, 0.0, 1.0)),
                    centre_delay_ms=float(np.clip(p.get("chorus_centre_delay_ms", 7), 1.0, 30.0)),
                    feedback=float(np.clip(p.get("chorus_feedback", 10) / 100.0, -0.95, 0.95)),
                    mix=ch_mix
                ))

        # 5. Phaser
        if int(p.get("phaser_enable", 0)):
            ph_mix = float(np.clip(p.get("phaser_mix", 20) / 100.0, 0.0, 1.0))
            if ph_mix > 0.005:
                plugins.append(pb.Phaser(
                    rate_hz=float(np.clip(p.get("phaser_rate_hz", 60) / 100.0, 0.05, 10.0)),
                    depth=float(np.clip(p.get("phaser_depth", 35) / 100.0, 0.0, 1.0)),
                    centre_frequency_hz=float(np.clip(p.get("phaser_centre_hz", 1100), 150.0, 8000.0)),
                    feedback=float(np.clip(p.get("phaser_feedback", 15) / 100.0, -0.95, 0.95)),
                    mix=ph_mix
                ))

        # 6. Stereo Eko / Delay
        if int(p.get("delay_enable", 0)):
            dl_mix = float(np.clip(p.get("delay_mix", 15) / 100.0, 0.0, 1.0))
            if dl_mix > 0.005:
                plugins.append(pb.Delay(
                    delay_seconds=float(np.clip(p.get("delay_seconds_ms", 280) / 1000.0, 0.01, 2.5)),
                    feedback=float(np.clip(p.get("delay_feedback", 22) / 100.0, 0.0, 0.95)),
                    mix=dl_mix
                ))

        # 7. Pedalboard Akustik Salon Yankısı (Reverb)
        if int(p.get("reverb_enable", 1)):
            wet_lvl = float(np.clip(p.get("reverb_wet_level", 24) / 100.0, 0.0, 1.0))
            dry_lvl = float(np.clip(p.get("reverb_dry_level", 92) / 100.0, 0.0, 1.0))
            if wet_lvl > 0.002 or dry_lvl < 0.999:
                plugins.append(pb.Reverb(
                    room_size=float(np.clip(p.get("reverb_room_size", 42) / 100.0, 0.0, 1.0)),
                    damping=float(np.clip(p.get("reverb_damping", 48) / 100.0, 0.0, 1.0)),
                    wet_level=wet_lvl,
                    dry_level=dry_lvl,
                    width=float(np.clip(p.get("reverb_width", 100) / 100.0, 0.0, 1.0)),
                    freeze_mode=1.0 if int(p.get("reverb_freeze", 0)) else 0.0
                ))

        # 8. Çıkış Kazancı (Output Makeup Gain)
        out_gain_db = float(np.clip(p.get("fx_output_gain_db", 0) / 10.0, -30.0, 24.0))
        if abs(out_gain_db) > 0.05:
            plugins.append(pb.Gain(gain_db=out_gain_db))

        # 9. Yumuşak Tepe Kırpıcı (Soft Clipper)
        if int(p.get("clip_enable", 1)):
            clip_db = float(np.clip(p.get("clip_threshold_db", -10) / 10.0, -18.0, 0.0))
            plugins.append(pb.Clipping(threshold_db=clip_db))

        # 10. Master Limiter
        if int(p.get("limiter_enable", 1)):
            lim_db = float(np.clip(p.get("limiter_threshold_db", -10) / 10.0, -24.0, 0.0))
            lim_rel = float(np.clip(p.get("limiter_release_ms", 60), 10.0, 1000.0))
            plugins.append(pb.Limiter(threshold_db=lim_db, release_ms=lim_rel))

        new_board = pb.Pedalboard(plugins) if plugins else None
        with self._lock:
            self.board = new_board
            self.drive_board = drv_board
            self.drive_mix = drv_mix

    def process_stereo_inplace(self, mix_l: np.ndarray, mix_r: np.ndarray, reset: bool = False):
        if not HAS_PEDALBOARD:
            return
        with self._lock:
            board = self.board
            drv_board = self.drive_board
            drv_mix = self.drive_mix

        if board is None and drv_board is None:
            return

        stereo = np.vstack((mix_l, mix_r)).astype(np.float32, copy=False)
        try:
            if drv_board is not None and drv_mix > 0.01:
                wet_drv = drv_board(stereo, self.sr, reset=reset)
                stereo = (1.0 - drv_mix) * stereo + drv_mix * wet_drv
            if board is not None:
                stereo = board(stereo, self.sr, reset=reset)
            mix_l[:] = stereo[0]
            mix_r[:] = stereo[1]
        except Exception:
            pass


class SfizzPedalboardBridge:
    """
    SFZ Motoru (sfizz_jack) aktifken PipeWire/PulseAudio sanal ses lavabosu (null-sink)
    veya JACK portları üzerinden sfizz sesini 100% izole yakalayıp Spotify Pedalboard
    efekt zincirinden geçirerek gerçek ses çıkışına veren köprü.
    """
    SINK_NAME = "PianoStudioPro_SFZ_FX_Sink"

    def __init__(self, fx_rack: PedalboardMasterRack):
        self.fx_rack = fx_rack
        self.sr = 48000
        self.blocksize = 1024
        self.stream = None
        self.parec_proc = None
        self.pacat_proc = None
        self.worker_thread = None
        self.null_sink_module_id = None
        self.active = False
        self.output_device = None
        import threading
        self._recorded_lock = threading.Lock()
        self.recording_audio = False
        self.recorded_chunks = []

    def _ensure_null_sink(self) -> bool:
        import shutil, subprocess
        if not sys.platform.startswith("linux") or not shutil.which("pactl"):
            return False
        if self.null_sink_module_id is not None:
            return True
        try:
            out = subprocess.check_output(["pactl", "list", "short", "sinks"], text=True, stderr=subprocess.DEVNULL)
            if self.SINK_NAME in out:
                return True
            res = subprocess.run(
                [
                    "pactl", "load-module", "module-null-sink",
                    f"sink_name={self.SINK_NAME}",
                    f"sink_properties=device.description=PianoStudioPro_SFZ_FX_Bus",
                    f"rate={self.sr}",
                    "channels=2"
                ],
                capture_output=True, text=True
            )
            if res.returncode == 0 and res.stdout.strip():
                self.null_sink_module_id = res.stdout.strip()
                return True
        except Exception:
            pass
        return False

    def _remove_null_sink(self):
        import shutil, subprocess
        if sys.platform.startswith("linux") and self.null_sink_module_id and shutil.which("pactl"):
            try:
                subprocess.run(["pactl", "unload-module", str(self.null_sink_module_id)], stderr=subprocess.DEVNULL)
            except Exception:
                pass
            self.null_sink_module_id = None

    def _find_monitor_input_device(self):
        import sounddevice as sd
        try:
            for idx, d in enumerate(sd.query_devices()):
                if d.get("max_input_channels", 0) >= 2:
                    name_l = str(d.get("name", "")).lower()
                    if "pianostudiopro_sfz_fx" in name_l or self.SINK_NAME.lower() in name_l:
                        return idx
        except Exception:
            pass
        return None

    def _pipe_worker_loop(self):
        import numpy as np
        frame_bytes = self.blocksize * 2 * 4
        while self.active and self.parec_proc and self.parec_proc.poll() is None:
            try:
                raw = self.parec_proc.stdout.read(frame_bytes)
                if not raw or len(raw) < 8:
                    break
                n_floats = len(raw) // 4
                n_frames = n_floats // 2
                if n_frames <= 0:
                    continue
                arr = np.frombuffer(raw[:n_frames * 8], dtype=np.float32).reshape(n_frames, 2)
                mix_l = arr[:, 0].copy()
                mix_r = arr[:, 1].copy()
                self.fx_rack.process_stereo_inplace(mix_l, mix_r, reset=False)
                np.clip(mix_l, -0.98, 0.98, out=mix_l)
                np.clip(mix_r, -0.98, 0.98, out=mix_r)
                out_arr = np.column_stack((mix_l, mix_r)).astype(np.float32)
                if self.recording_audio:
                    with self._recorded_lock:
                        self.recorded_chunks.append(out_arr.copy())
                if self.pacat_proc and self.pacat_proc.poll() is None and self.pacat_proc.stdin:
                    self.pacat_proc.stdin.write(out_arr.tobytes())
                    self.pacat_proc.stdin.flush()
            except Exception:
                break

    def _sd_callback(self, indata, outdata, frames, time_info, status):
        import numpy as np
        if indata is None or frames <= 0:
            outdata.fill(0)
            return
        mix_l = indata[:, 0].astype(np.float32, copy=True)
        mix_r = (indata[:, 1] if indata.shape[1] > 1 else indata[:, 0]).astype(np.float32, copy=True)
        self.fx_rack.process_stereo_inplace(mix_l, mix_r, reset=False)
        np.clip(mix_l, -0.98, 0.98, out=outdata[:, 0])
        np.clip(mix_r, -0.98, 0.98, out=outdata[:, 1])
        if self.recording_audio:
            with self._recorded_lock:
                self.recorded_chunks.append(outdata.copy())

    def start(self, device=None, pa_sink: str = None):
        import shutil, subprocess
        import sounddevice as sd
        self.stop()
        self.output_device = device
        self.fx_rack.set_samplerate(self.sr)

        if sys.platform.startswith("linux"):
            self._ensure_null_sink()
            if shutil.which("parec") and shutil.which("pacat"):
                try:
                    parec_cmd = ["parec", f"--device={self.SINK_NAME}.monitor", "--format=float32le", f"--rate={self.sr}", "--channels=2", "--latency-msec=15"]
                    pacat_cmd = ["pacat", "--playback", "--format=float32le", f"--rate={self.sr}", "--channels=2", "--latency-msec=15"]
                    if pa_sink: pacat_cmd.append(f"--device={pa_sink}")
                    self.parec_proc = subprocess.Popen(parec_cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=self.blocksize * 8)
                    self.pacat_proc = subprocess.Popen(pacat_cmd, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL, bufsize=self.blocksize * 8)
                    self.active = True
                    import threading
                    self.worker_thread = threading.Thread(target=self._pipe_worker_loop, daemon=True)
                    self.worker_thread.start()
                    return True
                except Exception:
                    self.stop()
            os.environ["PIPEWIRE_NODE"] = "PianoStudioPro_FX_Bridge"
            os.environ["PULSE_PROP_application.name"] = "PianoStudioPro_FX_Bridge"
        try:
            in_dev = self._find_monitor_input_device()
            out_dev = None if device in ("default", "", None) else device
            self.stream = sd.Stream(samplerate=self.sr, device=(in_dev, out_dev), channels=2, dtype='float32', blocksize=self.blocksize, latency='low', callback=self._sd_callback)
            self.stream.start()
            self.active = True
            return True
        except Exception:
            self.stream = None
            self.active = False
            return False

    def stop(self):
        self.active = False
        if self.parec_proc is not None:
            try:
                self.parec_proc.terminate()
                self.parec_proc.wait(timeout=0.3)
            except Exception: pass
            self.parec_proc = None
        if self.pacat_proc is not None:
            try:
                if self.pacat_proc.stdin: self.pacat_proc.stdin.close()
                self.pacat_proc.terminate()
                self.pacat_proc.wait(timeout=0.3)
            except Exception: pass
            self.pacat_proc = None
        if self.stream is not None:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception: pass
            self.stream = None

    def shutdown(self):
        self.stop()
        self._remove_null_sink()

class CustomSynthAudioDriver:
    def __init__(self):
        self.sr = get_native_samplerate(None)
        self.blocksize = 1024
        self.stream = None
        self.active = False
        self.output_device = None
        self.acoustic_params = DEFAULT_ACOUSTIC_PARAMS.copy()
        self.fx_rack = PedalboardMasterRack(self.sr)
        self.cmd_queue = deque()
        self.voices = []
        self.mech_voices = []
        self._smooth_poly_scale = None
        self.sustain_on = False
        self.sostenuto_on = False
        self.soft_on = False
        self.sustain_level = 0.0
        self.sostenuto_level = 0.0
        self.soft_level = 0.0
        self.recording_audio = False
        self.recorded_chunks = []
        self.sin_table = np.sin(np.linspace(0.0, 2.0 * np.pi, 65536, endpoint=False, dtype=np.float32))
        self._cache_lock = threading.Lock()
        self.active_note_table = {}
        self._retired_buffers = deque(maxlen=4)
        self.string_cache = {}
        self.loop_points_cache = {}
        self.cache_version = 0
        self.cpp_lib = _get_or_compile_cpp_dsp()
        self._cpp_voice_array = (_CppVoiceState * 64)()
        self._lim_env_c = ctypes.c_float(0.0)
        self._lim_gain_smooth_c = ctypes.c_float(1.0)
        self._look_len = 64
        self._look_l = np.zeros(self._look_len, dtype=np.float32)
        self._look_r = np.zeros(self._look_len, dtype=np.float32)
        self._look_ptr_c = ctypes.c_int32(0)
        self._init_DSP_tables_and_reverb()
        threading.Thread(target=self._prewarm_cache_worker, args=(self.cache_version,), daemon=True).start()

    def _convolve_with_soundboard(self, sig: np.ndarray, wet: float = 0.55) -> np.ndarray:
        n = len(sig)
        if n == 0:
            return sig
        n_fft = int(2 ** np.ceil(np.log2(n + len(self.sb_ir_short))))
        S = np.fft.rfft(sig, n=n_fft)
        H = np.fft.rfft(self.sb_ir_short, n=n_fft)
        conv = np.fft.irfft(S * H, n=n_fft)[:n].astype(np.float32)
        rms_in = np.sqrt(np.mean(sig ** 2)) + 1e-8
        rms_conv = np.sqrt(np.mean(conv ** 2)) + 1e-8
        conv *= (rms_in / rms_conv)
        return ((1.0 - wet) * sig + wet * conv).astype(np.float32)

    @staticmethod
    def _modal_wood_resonator(exc: np.ndarray, sr: int, modes: list) -> np.ndarray:
        n = len(exc)
        t = np.arange(n, dtype=np.float32) / float(sr)
        out = np.zeros(n, dtype=np.float32)
        n_fft = int(2 ** np.ceil(np.log2(n * 2)))
        E = np.fft.rfft(exc, n=n_fft)
        for freq, bw, gain in modes:
            kern = (gain * np.sin(2.0 * np.pi * freq * t) * np.exp(-bw * t)).astype(np.float32)
            K = np.fft.rfft(kern, n=n_fft)
            out += np.fft.irfft(E * K, n=n_fft)[:n].astype(np.float32)
        return out

    def _init_DSP_tables_and_reverb(self):
        self.env_step = 32
        raw_len = int(self.sr * 4.5)
        self.string_len = (raw_len // self.env_step) * self.env_step
        self.t_uint32 = np.arange(self.string_len, dtype=np.uint32)
        dur_sec = self.string_len / float(self.sr)
        t_sec = np.linspace(0.0, dur_sec, self.string_len, endpoint=False, dtype=np.float32)
        if not hasattr(self, "sin_table") or self.sin_table is None:
            self.sin_table = np.sin(np.linspace(0.0, 2.0 * np.pi, 65536, endpoint=False, dtype=np.float32))
        self.t_env = t_sec[::self.env_step].copy()
        self.env_len = len(self.t_env)

        rng = np.random.default_rng(104729)
        ir_dur = 0.18
        ir_len = int(self.sr * ir_dur)
        t_ir = np.linspace(0.0, ir_dur, ir_len, endpoint=False, dtype=np.float32)
        sb_ir = np.zeros(ir_len, dtype=np.float32)
        Lx, Ly, c_x, c_y, c_xy = 1.48, 1.12, 142.0, 48.0, 74.0
        mode_freqs = []
        for m in range(1, 13):
            for n in range(1, 10):
                geom_warp = 1.0 + 0.045 * np.sin(m * 1.3 + n * 0.7)
                f_mn = 0.5 * np.sqrt((c_x * (m / Lx) ** 2) ** 2 + 2.0 * (c_xy * (m / Lx) * (n / Ly)) ** 2 + (c_y * (n / Ly) ** 2) ** 2) * geom_warp
                if 52.0 <= f_mn <= 4200.0:
                    mode_freqs.append((f_mn, m, n))

        for f_mn, m, n in mode_freqs:
            decay_mn = 28.0 + 0.018 * (f_mn ** 1.15) + rng.uniform(-3.0, 5.0)
            bridge_coupling = (0.85 if (m % 2 == 1) else 0.42) / ((m * n) ** 0.55)
            phase_mn = rng.uniform(0.0, 2.0 * np.pi)
            sb_ir += (bridge_coupling * np.sin(2.0 * np.pi * f_mn * t_ir + phase_mn) * np.exp(-decay_mn * t_ir)).astype(np.float32)

        sb_ir /= (np.max(np.abs(sb_ir)) + 1e-8)
        direct_tap = np.zeros(ir_len, dtype=np.float32)
        direct_tap[0] = 1.0
        for tap_ms, tap_gain in ((0.42, -0.28), (1.15, 0.22), (2.10, -0.15), (3.35, 0.11)):
            direct_tap[min(ir_len - 1, int(self.sr * (tap_ms * 0.001)))] += tap_gain

        self.fft_len = int(2 ** np.ceil(np.log2(self.string_len + ir_len)))
        composite_ir = (direct_tap * 0.74 + sb_ir * 0.26).astype(np.float32)
        self.sb_ir_short = composite_ir
        sb_H = np.fft.rfft(composite_ir, n=self.fft_len)
        sb_H /= (np.sqrt(np.mean(np.abs(sb_H) ** 2)) + 1e-8)
        self.soundboard_ir_fft = sb_H.astype(np.complex64)
        self.bridge_freqs_grid = np.fft.rfftfreq(self.fft_len, d=1.0 / self.sr).astype(np.float32)
        self.bridge_admittance_curve = (np.abs(sb_H) ** 1.35).astype(np.float32)

        knock_len = int(self.sr * 0.038)
        tk = np.linspace(0.0, 0.038, knock_len, endpoint=False, dtype=np.float32)
        exc_knock = rng.standard_normal(knock_len).astype(np.float32) * np.exp(-tk * 520.0)
        exc_knock[0] += 1.6
        wood_knock = self._modal_wood_resonator(
            exc_knock, self.sr,
            [(78.0, 115.0, 0.65), (146.0, 160.0, 0.75), (275.0, 210.0, 0.55), (510.0, 310.0, 0.35), (860.0, 450.0, 0.18)]
        )
        wood_knock /= (np.max(np.abs(wood_knock)) + 1e-8)
        self.soundboard_knock = (wood_knock * 0.72).astype(np.float32)

        self.mech_key_down_bank = []
        kd_len = int(self.sr * 0.032)
        t_kd = np.linspace(0.0, 0.032, kd_len, endpoint=False, dtype=np.float32)
        lp_kernel = np.hanning(45).astype(np.float32)
        lp_kernel /= np.sum(lp_kernel)

        for v_idx in range(4):
            # Beyaz gurultu cizirtisi yerine puruzsuz kece yatak (keybed) darbesi + hafif escapement tiklamasi
            sub_thud = (t_kd / 0.0016) * np.exp(1.0 - t_kd / 0.0016) * np.exp(-t_kd * (340.0 + v_idx * 18.0))
            velvet_tex = np.convolve(rng.standard_normal(kd_len).astype(np.float32), lp_kernel, mode="same")
            felt_imp = sub_thud * (0.88 + 0.12 * velvet_tex)
            t_esc = np.maximum(0.0, t_kd - (0.0022 + v_idx * 0.00025))
            esc_imp = (t_esc / 0.0004) * np.exp(1.0 - t_esc / 0.0004) * np.exp(-t_esc * 1100.0) * (t_kd >= 0.0022)
            modes_kd = [
                (48.0 + v_idx * 1.5, 135.0, 0.85),
                (96.0 + v_idx * 3.0, 190.0, 0.55),
                (185.0 + v_idx * 6.0, 280.0, 0.22)
            ]
            kd_wave = self._modal_wood_resonator((felt_imp + esc_imp * 0.12).astype(np.float32), self.sr, modes_kd)
            kd_wave = self._convolve_with_soundboard(kd_wave, wet=0.32)
            kd_wave /= (np.max(np.abs(kd_wave)) + 1e-8)
            kd_wave *= np.linspace(1.0, 0.0, kd_len, dtype=np.float32) ** 0.5
            self.mech_key_down_bank.append((kd_wave * 0.075).astype(np.float32))

        ku_len = int(self.sr * 0.038)
        t_ku = np.linspace(0.0, 0.038, ku_len, endpoint=False, dtype=np.float32)
        rail_env = (t_ku / 0.0028) * np.exp(1.0 - t_ku / 0.0028) * np.exp(-t_ku * 260.0)
        backrail_wave = self._modal_wood_resonator(rail_env.astype(np.float32), self.sr, [(46.0, 130.0, 0.80), (92.0, 210.0, 0.40)])
        self.mech_key_up_backrail = self._convolve_with_soundboard(backrail_wave, wet=0.30)
        self.mech_key_up_backrail /= (np.max(np.abs(self.mech_key_up_backrail)) + 1e-8)
        self.mech_key_up_backrail *= 0.055

        dmp_env = (t_ku / 0.0032) * np.exp(1.0 - t_ku / 0.0032) * np.exp(-t_ku * 190.0)
        damper_wave = self._modal_wood_resonator(dmp_env.astype(np.float32), self.sr, [(68.0, 140.0, 0.70), (136.0, 210.0, 0.32)])
        self.mech_key_up_damper = self._convolve_with_soundboard(damper_wave, wet=0.40)
        self.mech_key_up_damper /= (np.max(np.abs(self.mech_key_up_damper)) + 1e-8)
        self.mech_key_up_damper *= 0.065

        pd_len = int(self.sr * 0.085)
        t_pd = np.linspace(0.0, 0.085, pd_len, endpoint=False, dtype=np.float32)
        pd_env = (t_pd / 0.0040) * np.exp(1.0 - t_pd / 0.0040) * np.exp(-t_pd * 115.0)
        pd_wave = self._modal_wood_resonator(pd_env.astype(np.float32), self.sr, [(42.0, 85.0, 0.90), (84.0, 135.0, 0.45)])
        self.mech_pedal_down_thud = self._convolve_with_soundboard(pd_wave, wet=0.45)
        self.mech_pedal_down_thud /= (np.max(np.abs(self.mech_pedal_down_thud)) + 1e-8)
        self.mech_pedal_down_thud *= 0.095

        hw_len = int(self.sr * 0.18)
        t_hw = np.linspace(0.0, 0.18, hw_len, endpoint=False, dtype=np.float32)
        felt_lift = (t_hw / 0.012) * np.exp(1.0 - t_hw / 0.012) * np.exp(-t_hw * 38.0)
        self.mech_pedal_harp_wash = self._convolve_with_soundboard(
            self._modal_wood_resonator(felt_lift.astype(np.float32), self.sr, [(65.0, 55.0, 0.55), (130.0, 75.0, 0.35)]),
            wet=0.55
        )
        self.mech_pedal_harp_wash /= (np.max(np.abs(self.mech_pedal_harp_wash)) + 1e-8)
        self.mech_pedal_harp_wash *= 0.035

        pu_len = int(self.sr * 0.070)
        t_pu = np.linspace(0.0, 0.070, pu_len, endpoint=False, dtype=np.float32)
        pu_env = (t_pu / 0.0035) * np.exp(1.0 - t_pu / 0.0035) * np.exp(-t_pu * 145.0)
        pu_wave = self._modal_wood_resonator(pu_env.astype(np.float32), self.sr, [(48.0, 95.0, 0.80), (96.0, 150.0, 0.40)])
        self.mech_pedal_up_thud = self._convolve_with_soundboard(pu_wave, wet=0.40)
        self.mech_pedal_up_thud /= (np.max(np.abs(self.mech_pedal_up_thud)) + 1e-8)
        self.mech_pedal_up_thud *= 0.080

        uc_len = int(self.sr * 0.060)
        t_uc = np.linspace(0.0, 0.060, uc_len, endpoint=False, dtype=np.float32)
        uc_env = (t_uc / 0.0038) * np.exp(1.0 - t_uc / 0.0038) * np.exp(-t_uc * 165.0)
        self.mech_unacorda_shift = self._convolve_with_soundboard(
            self._modal_wood_resonator(uc_env.astype(np.float32), self.sr, [(58.0, 115.0, 0.70), (124.0, 185.0, 0.30)]), wet=0.35
        )
        self.mech_unacorda_shift /= (np.max(np.abs(self.mech_unacorda_shift)) + 1e-8)
        self.mech_unacorda_shift *= 0.070

        so_len = int(self.sr * 0.040)
        t_so = np.linspace(0.0, 0.040, so_len, endpoint=False, dtype=np.float32)
        so_env = (t_so / 0.0018) * np.exp(1.0 - t_so / 0.0018) * np.exp(-t_so * 260.0)
        self.mech_sostenuto_click = self._convolve_with_soundboard(
            self._modal_wood_resonator(so_env.astype(np.float32), self.sr, [(78.0, 155.0, 0.65), (165.0, 240.0, 0.25)]), wet=0.35
        )
        self.mech_sostenuto_click /= (np.max(np.abs(self.mech_sostenuto_click)) + 1e-8)
        self.mech_sostenuto_click *= 0.065

        self._mech_round_robin = 0

        symp_freqs = [65.41, 98.00, 146.83, 220.00, 329.63, 493.88]
        self.symp_delays = [max(32, int(round(self.sr / f))) for f in symp_freqs]
        self.symp_buffers = [np.zeros(d, dtype=np.float32) for d in self.symp_delays]
        self._symp_lens_c = (ctypes.c_int32 * 6)(*self.symp_delays)
        self._symp_ptrs_c = (ctypes.c_int32 * 6)(0, 0, 0, 0, 0, 0)
        self._symp_lp_c = np.zeros(6, dtype=np.float32)
        self._symp_dc_in_c = np.zeros(6, dtype=np.float32)
        self._symp_dc_out_c = np.zeros(6, dtype=np.float32)

        scale = self.sr / 48000.0
        self.rev_delays = [max(self.blocksize + 128, int(d * scale)) for d in [1499, 2111, 2897, 3761]]
        self.rev_buffers = [np.zeros(d, dtype=np.float32) for d in self.rev_delays]
        self.rev_ptrs = [0, 0, 0, 0]
        self._rev_ptrs_c = (ctypes.c_int32 * 4)(0, 0, 0, 0)
        self.rev_lp_hist = [np.zeros(2, dtype=np.float32) for _ in range(4)]
        self._rev_lp_flat = np.zeros(8, dtype=np.float32)
        self._look_l = np.zeros(self._look_len, dtype=np.float32)
        self._look_r = np.zeros(self._look_len, dtype=np.float32)
        self._look_ptr_c = ctypes.c_int32(0)
        self._lim_env_c = ctypes.c_float(0.0)
        self._lim_gain_smooth_c = ctypes.c_float(1.0)

    def _spawn_mech_voice(self, buf: np.ndarray, gain_l: float, gain_r: float, stop_on_pedal_up: bool = False):
        if abs(gain_l) <= 0.0001 and abs(gain_r) <= 0.0001:
            return
        if len(self.mech_voices) >= 24:
            self.mech_voices.pop(0)
        self.mech_voices.append({
            "buf": buf, "pos": 0, "gain_l": float(gain_l), "gain_r": float(gain_r),
            "env": 1.0, "releasing": False, "stop_on_pedal_up": stop_on_pedal_up
        })

    def update_fx_params(self, fx_p: dict):
        if hasattr(self, "fx_rack") and self.fx_rack is not None:
            self.fx_rack.update_params(fx_p)

    REALTIME_ONLY_PARAMS = {
        "stereo_width", "stereo_perspective", "bass_mono_focus",
        "pan_curve_tilt", "mech_stereo_link", "master_gain",
        "sustain_decay", "release_ms",
        "mech_key_down", "mech_key_up", "mech_damper",
        "mech_pedal", "mech_unacorda", "mech_sostenuto"
    }

    def _get_signed_stereo_width(self) -> float:
        p = self.acoustic_params
        width = float(np.clip(p.get("stereo_width", 75) / 100.0, 0.0, 1.5))
        dir_sign = -1.0 if int(p.get("stereo_perspective", 0)) == 1 else 1.0
        return float(width * dir_sign)

    def _compute_note_stereo_pan(self, note: int, is_mech: bool = False) -> tuple:
        p = self.acoustic_params
        width = float(np.clip(p.get("stereo_width", 75) / 100.0, 0.0, 1.5))
        dir_sign = -1.0 if int(p.get("stereo_perspective", 0)) == 1 else 1.0

        key_pos = float(np.clip((note - 21.0) / 87.0, 0.0, 1.0))
        bipolar = 2.0 * key_pos - 1.0  # A0 -> -1.0 (Bas), C8 -> +1.0 (Tiz)
        bridge_pos = 0.72 * bipolar + 0.28 * float(np.tanh(1.65 * bipolar))

        if is_mech:
            mech_link = float(np.clip(p.get("mech_stereo_link", 85) / 100.0, 0.0, 1.5))
            effective_width = width * mech_link
        else:
            bass_focus = float(np.clip(p.get("bass_mono_focus", 30) / 100.0, 0.0, 1.0))
            low_bass_weight = float(np.clip((45.0 - note) / 24.0, 0.0, 1.0)) ** 1.3
            effective_width = width * (1.0 - 0.55 * bass_focus * low_bass_weight)

        tilt_shift = float(np.clip(p.get("pan_curve_tilt", 0) / 100.0, -1.0, 1.0)) * 0.45
        pan_pos = float(np.clip(bridge_pos * effective_width * dir_sign + tilt_shift, -0.98, 0.98))

        # Sabit Güç (Constant-Power Sin/Cos) Pan Yasası (Merkezde L=R=0.58, L^2+R^2=0.6728)
        angle = (pan_pos + 1.0) * (np.pi * 0.25)
        norm_energy = 0.820243866
        return float(norm_energy * np.cos(angle)), float(norm_energy * np.sin(angle))

    def _compute_pedal_stereo_pan(self, cc: int) -> tuple:
        p = self.acoustic_params
        width = float(np.clip(p.get("stereo_width", 75) / 100.0, 0.0, 1.5))
        mech_link = float(np.clip(p.get("mech_stereo_link", 85) / 100.0, 0.0, 1.5))
        dir_sign = -1.0 if int(p.get("stereo_perspective", 0)) == 1 else 1.0
        tilt_shift = float(np.clip(p.get("pan_curve_tilt", 0) / 100.0, -1.0, 1.0)) * 0.35

        # 67: Sol (Una Corda), 66: Orta (Sostenuto), 64: Sağ (Sustain)
        base_pedal_pos = -0.32 if cc == 67 else (0.32 if cc == 64 else 0.0)
        pan_pos = float(np.clip(base_pedal_pos * width * mech_link * dir_sign + tilt_shift, -0.90, 0.90))
        angle = (pan_pos + 1.0) * (np.pi * 0.25)
        return float(0.88 * np.cos(angle)), float(0.88 * np.sin(angle))

    def refresh_active_voices_stereo_pan(self):
        for v in list(self.voices):
            l_p, r_p = self._compute_note_stereo_pan(int(v.get("note", 60)), is_mech=False)
            v["l_pan"] = l_p
            v["r_pan"] = r_p

    def update_params(self, acoustic_p: dict):
        changed_keys = {
            k for k, val in acoustic_p.items()
            if self.acoustic_params.get(k) != val
        }
        self.acoustic_params.update(acoustic_p)
        self.refresh_active_voices_stereo_pan()
        if "reverb_room" in acoustic_p and hasattr(self, "fx_rack") and self.fx_rack is not None:
            rv = int(acoustic_p.get("reverb_room", 42))
            self.fx_rack.params["reverb_room_size"] = int(np.clip(rv, 0, 100))
            self.fx_rack.params["reverb_wet_level"] = int(np.clip(rv * 0.55, 0, 100))
            self.fx_rack._rebuild_board()
        if changed_keys and changed_keys.issubset(self.REALTIME_ONLY_PARAMS):
            return
        self.cache_version += 1
        threading.Thread(target=self._prewarm_cache_worker, args=(self.cache_version,), daemon=True).start()

    def _prewarm_cache_worker(self, target_ver: int):
        # UI donmasını önlemek için öncelikle en sık kullanılan orta oktavları (C3 - C6) önbelleğe al,
        # aralarda zaman bırakarak Qt olay döngüsünün nefes almasını sağla.
        order = list(range(55, 75)) + list(range(48, 55)) + list(range(75, 85))
        for n in order:
            if self.cache_version != target_ver:
                return
            pair = self.get_or_synthesize_string(n, target_ver=target_ver)
            lp = self.loop_points_cache.get((target_ver, n), (int(self.sr * 2.15), len(pair[0])))
            self.active_note_table[n] = (pair[0], pair[1], lp[0], lp[1])
            time.sleep(0.012)

        if self.cache_version == target_ver:
            old_keys = [k for k in list(self.string_cache.keys()) if k[0] < target_ver]
            retired_batch = []
            for k in old_keys:
                old_pair = self.string_cache.pop(k, None)
                self.loop_points_cache.pop(k, None)
                if old_pair is not None:
                    retired_batch.append(old_pair)
            if retired_batch:
                self._retired_buffers.append(retired_batch)

    def prewarm_notes(self, notes_iterable):
        ver = self.cache_version
        missing = [n for n in sorted(set(notes_iterable)) if 21 <= n <= 108 and n not in self.active_note_table]
        if missing:
            threading.Thread(
                target=lambda: [self.get_or_synthesize_string(n, target_ver=ver) for n in missing],
                daemon=True
            ).start()

    def get_or_synthesize_string(self, note: int, target_ver: int = None):
        ver = self.cache_version if target_ver is None else target_ver
        key = (ver, note)
        cached = self.string_cache.get(key)
        if cached is not None:
            return cached

        p = self.acoustic_params
        bright_raw = p.get("brightness", 72) / 100.0
        sub_raw = p.get("sub_bass_boost", 88) / 100.0
        warmth_raw = p.get("low_mid_warmth", 65) / 100.0
        treble_raw = p.get("high_treble_boost", 65) / 100.0
        timbre_tilt = p.get("timbre_tilt", 50) / 100.0
        strike_pos_param = p.get("strike_position", 50) / 100.0
        even_harm_param = p.get("even_harmonics", 55) / 100.0
        treble_bell = p.get("treble_bell_body", 70) / 100.0
        inharm_raw = p.get("detune_width", 50) / 100.0
        hammer_raw = p.get("hammer_click", 70) / 100.0
        atk_ms = p.get("attack_ms", 3)

        bright_pos = max(0.02, 1.0 + bright_raw) if bright_raw < 0 else (0.05 + bright_raw)
        inharm_pos = max(0.0, inharm_raw)

        key_pos = float(np.clip((note - 21.0) / 87.0, 0.0, 1.0))
        bass_ness = float(1.0 / (1.0 + np.exp((note - 43.0) / 5.5)))
        mid_ness = float(np.exp(-0.5 * ((note - 55.0) / 15.0) ** 2))
        t_ness = float(1.0 / (1.0 + np.exp((58.0 - note) / 7.5)))
        high_t_ness = float(np.clip((note - 60.0) / 48.0, 0.0, 1.0))

        norm_key = (note - 60.0) / 44.0
        treble_stretch_tame = max(0.20, 1.0 - 0.55 * (high_t_ness ** 1.3))
        stretch_cents = (1.4 * norm_key + 9.0 * (norm_key ** 3)) * (0.40 + 0.65 * float(np.clip(inharm_raw, -3.0, 4.0))) * treble_stretch_tame
        stretch = 2.0 ** (float(np.clip(stretch_cents, -120.0, 150.0)) / 1200.0)

        B_raw = (0.000055 * np.exp((note - 60.0) / 18.5) + 0.000160 * np.exp((38.0 - note) / 11.5)) * (1.0 + 0.12 * np.tanh((note - 40.5) * 1.2))
        B = float(np.clip(B_raw * max(0.0, 0.30 + 0.85 * inharm_raw) * (1.0 - 0.45 * high_t_ness), 0.0, 0.012))
        f0 = 440.0 * (2.0 ** ((note - 69.0) / 12.0)) * stretch

        nyquist_limit = self.sr * 0.45
        max_partials = int(max(10, round(72 * ((1.0 - 0.52 * high_t_ness) ** 1.15))))
        k_arr = np.arange(1, min(max_partials, int(nyquist_limit / f0)) + 1, dtype=np.float32)
        fk_arr = k_arr * f0 * np.sqrt(1.0 + B * (k_arr * k_arr - 1.0))
        valid_mask = fk_arr < nyquist_limit
        k_arr, fk_arr = k_arr[valid_mask], fk_arr[valid_mask]
        num_partials = len(k_arr)
        if num_partials == 0:
            z = np.zeros(self.string_len, dtype=np.float32)
            return z, z

        strike_ratio = float(np.clip((0.06 + 0.18 * strike_pos_param) * (1.0 - 0.25 * key_pos), 0.01, 0.45))
        contact_width = (0.014 + 0.048 * (high_t_ness ** 1.20)) / max(0.25, 0.55 + 0.45 * bright_pos)

        # ÇİFT HIZLI SPEKTRAL UYARMA (SOFT/HARD EXCITATION):
        # 1. Yumuşak tuşe (pp): Tokmak keçesi serbesttir; geniş temas alanı, sinc süzgeci yüksek harmonikleri doğal biçimde yutar.
        # 2. Sert darbe (ff): Keçe aşırı sıkışır; dar temas alanı, sinc süzgeci tepe harmoniklere kadar açıktır.
        contact_width_soft = contact_width * 1.55
        contact_width_hard = contact_width * 0.65
        strike_filter_soft = (np.abs(np.sin(k_arr * np.pi * strike_ratio)) + 0.08 * high_t_ness) * (
            np.clip(np.sinc(k_arr * contact_width_soft), 0.01, 1.0) ** (1.20 + 0.85 * high_t_ness)
        )
        strike_filter_hard = (np.abs(np.sin(k_arr * np.pi * strike_ratio)) + 0.16 * high_t_ness) * (
            np.clip(np.sinc(k_arr * contact_width_hard), 0.03, 1.0) ** (0.80 + 0.70 * high_t_ness)
        )

        is_even = (k_arr % 2 == 0).astype(np.float32)
        is_odd_overtone = ((k_arr > 1) & (k_arr % 2 == 1)).astype(np.float32)
        even_odd_weight = np.exp(np.clip((even_harm_param - 0.55) * (1.10 * is_even - 0.65 * is_odd_overtone) - 0.35 * high_t_ness * is_odd_overtone, -2.5, 2.0))

        fc_base = f0 * (2.2 + 10.5 * np.exp(-(note - 21.0) / 32.0) + 0.6 * high_t_ness)
        warmth_scale = float(np.exp(np.clip(warmth_raw * 0.45, -1.5, 1.8)))
        spec_soft = 1.0 / ((1.0 + (fk_arr / (fc_base * 0.62 * warmth_scale)) ** 2.0) ** float(np.clip(1.25 + 0.65 * high_t_ness - 0.30 * timbre_tilt, 0.35, 4.0)))
        spec_hard = 1.0 / ((1.0 + (fk_arr / (fc_base * max(0.25, 1.45 + 1.80 * bright_pos) * (1.0 - 0.38 * high_t_ness))) ** 2.0) ** float(np.clip(0.90 + 0.45 * high_t_ness - 0.25 * timbre_tilt, 0.25, 3.5)))

        sub_shape = 1.45 * np.exp(-((k_arr - 2.6) / 1.8) ** 2) - 0.28 * (k_arr == 1)
        mid_shape = 0.65 * np.exp(-((k_arr - 2.0) / 1.6) ** 2)
        treb_shape = (1.65 * treble_bell + 0.70 * treble_raw) * np.exp(-((k_arr - 1.0) / 0.95) ** 2) + 0.45 * warmth_raw * (k_arr <= 2)

        exponent_boost = (
            bass_ness * sub_raw * sub_shape
            + mid_ness * warmth_raw * mid_shape
            + t_ness * treb_shape
        )
        modal_boost = np.exp(np.clip(exponent_boost * 0.65, -2.8, 2.6)) * even_odd_weight

        tilt_shift = float(np.clip((0.50 - timbre_tilt) * 0.65, -1.2, 1.8))
        rolloff_body = max(0.18, 0.52 + 0.88 * (high_t_ness ** 1.15) + tilt_shift)
        rolloff_bright = max(0.12, 0.36 + 0.68 * (high_t_ness ** 1.15) + tilt_shift * 0.85)

        # 1. Temel Darbe Tablosu (pp - Yumuşak Tuşe): Kadife, yuvarlak gövde, hızlı üst harmonik düşüşü
        amp_body_k = strike_filter_soft * spec_soft * modal_boost / (k_arr ** rolloff_body)
        # 2. Temel Darbe Tablosu (ff - Sert Darbe): Zengin yüksek harmonikler, güçlü akustik ışıltı ve vuruş
        amp_bright_k = strike_filter_hard * spec_hard * max(0.35, 0.70 + 0.60 * bright_raw) * modal_boost / (k_arr ** rolloff_bright)

        is_unlooped_treble = (note >= 72)
        if is_unlooped_treble:
            loop_start = self.string_len - self.env_step * 4
            loop_end = self.string_len
        else:
            loop_start = (int(self.sr * 2.35) // self.env_step) * self.env_step
            loop_len = max(self.env_step * 16, int(round(max(1, int(round(1.90 * f0))) * (self.sr / f0))))
            if loop_len > self.string_len - loop_start - int(self.sr * 0.18):
                loop_len = max(self.env_step * 8, ((self.string_len - loop_start - int(self.sr * 0.18)) // self.env_step) * self.env_step)
            loop_end = loop_start + loop_len
        self.loop_points_cache[key] = (loop_start, loop_end)

        if is_unlooped_treble:
            t_decay = self.t_env[None, :]
        else:
            t_decay = np.where(self.t_env < 2.15, self.t_env, 2.15 + 0.45 * np.tanh((self.t_env - 2.15) / 0.45)).astype(np.float32)[None, :]

        treble_harm_damping = 1.0 + high_t_ness * float(np.clip(1.35 - 0.35 * timbre_tilt, 0.35, 3.5)) * ((k_arr - 1.0) ** 1.65)
        gamma_vertical = (
            (0.055 + 0.68 * np.exp((note - 60.0) / 21.0))
            + (0.00028 + 0.00022 * float(np.clip(1.0 - bright_raw, 0.0, 2.5))) * fk_arr * treble_harm_damping
            + (2.4e-8 + 5.0e-8 * B * 1e4) * (fk_arr ** 2)
            + (0.35 - 0.10 * high_t_ness) * np.interp(fk_arr, self.bridge_freqs_grid, self.bridge_admittance_curve) * ((f0 / 260.0) ** 0.48)
        )

        rng_note = np.random.default_rng(1000 + note * 37)
        ds_scale = max(0.28, 1.0 - 0.45 * high_t_ness)
        ds = max(0.0, 0.16 + 0.40 * inharm_raw) * (f0 ** 0.56) * 0.0080 * ds_scale
        mds = (max(0.22, 1.0 - 0.32 * high_t_ness) / (1.0 + 0.18 * ((k_arr - 1.0) ** 1.35)))[:, None]

        if note < 29:
            beating_matrix = 1.0 - mds * 0.14 * (1.0 - np.cos(2.0 * np.pi * np.minimum(1.5, (0.03 + 0.045 * inharm_pos) * k_arr)[:, None] * t_decay))
        elif note < 40:
            fk_diff = 1.35 * np.tanh((k_arr * (f0 + ds * rng_note.uniform(0.75, 1.20)) * np.sqrt(1.0 + (B + B * rng_note.uniform(-0.015, 0.015) * inharm_pos) * (k_arr ** 2 - 1.0)) - fk_arr) / 1.35)
            beating_matrix = 1.0 - mds * 0.18 * (1.0 - np.cos(2.0 * np.pi * fk_diff[:, None] * t_decay + rng_note.uniform(-0.20, 0.20, size=(num_partials, 1)).astype(np.float32)))
        else:
            max_beat_hz = max(0.45, (1.65 + 0.35 * min(3.0, inharm_pos)) * (1.0 - 0.35 * high_t_ness))
            fk_diff1 = max_beat_hz * np.tanh((k_arr * (f0 + ds * rng_note.uniform(0.65, 1.15)) * np.sqrt(1.0 + (B + B * rng_note.uniform(-0.012, 0.012) * inharm_pos) * (k_arr ** 2 - 1.0)) - fk_arr) / max_beat_hz)
            fk_diff2 = max_beat_hz * np.tanh((k_arr * (f0 - ds * rng_note.uniform(0.70, 1.20)) * np.sqrt(1.0 + (B + B * rng_note.uniform(-0.012, 0.012) * inharm_pos) * (k_arr ** 2 - 1.0)) - fk_arr) / max_beat_hz)
            beating_matrix = 1.0 - mds * (
                0.14 * (1.0 - np.cos(2.0 * np.pi * fk_diff1[:, None] * t_decay + rng_note.uniform(-0.25, 0.25, size=(num_partials, 1)).astype(np.float32)))
                + 0.12 * (1.0 - np.cos(2.0 * np.pi * fk_diff2[:, None] * t_decay + rng_note.uniform(-0.25, 0.25, size=(num_partials, 1)).astype(np.float32)))
            )

        horiz_share = np.clip((0.32 + 0.18 * high_t_ness + 0.50 / (1.0 + np.exp((note - 48.0) / 8.5))) * np.exp(-((k_arr - 1.0) / 6.5) ** 1.45), 0.04, 0.78)[:, None]
        two_stage_decay = (
            (1.0 - horiz_share) * np.exp(-gamma_vertical[:, None] * t_decay) * beating_matrix
            + horiz_share * np.exp(-(gamma_vertical[:, None] * 0.16 + 0.028 + 0.00065 * fk_arr[:, None] + 2.5e-7 * (fk_arr[:, None] ** 2)) * t_decay)
        ).astype(np.float32)

        body_wave = np.zeros(self.string_len, dtype=np.float32)
        bright_wave = np.zeros(self.string_len, dtype=np.float32)
        body_2d = body_wave.reshape(self.env_len, self.env_step)
        bright_2d = bright_wave.reshape(self.env_len, self.env_step)

        fp_scale = (65536.0 * 65536.0) / self.sr
        glide_phase_offset = ((0.0018 * np.exp(-(65.0 - min(65, note)) / 22.0) * fp_scale * f0) * (1.0 - np.exp(-np.arange(self.string_len, dtype=np.float32) / (self.sr * 0.022)))).astype(np.uint32)

        if not is_unlooped_treble:
            t_tail_u32 = np.arange(self.string_len - loop_start, dtype=np.uint32)
            loop_len = loop_end - loop_start

        for idx_k in range(num_partials):
            k_val = int(k_arr[idx_k])
            phase_acc = self.t_uint32 * np.uint32(int(round(float(fk_arr[idx_k]) * fp_scale)) & 0xFFFFFFFF) + np.uint32(int((k_val * 0.618033988749895 * 65536.0) * 65536.0) & 0xFFFFFFFF) + glide_phase_offset * np.uint32(k_val)
            if not is_unlooped_treble:
                phase_acc[loop_start:] = phase_acc[loop_start] + t_tail_u32 * np.uint32(int(round((max(1, int(round(float(fk_arr[idx_k]) * (loop_len / float(self.sr))))) * 65536.0 * 65536.0) / float(loop_len))) & 0xFFFFFFFF)
            carrier_2d = self.sin_table[(phase_acc >> np.uint32(16)) & np.uint32(0xFFFF)].reshape(self.env_len, self.env_step)
            body_2d += carrier_2d * (two_stage_decay[idx_k] * amp_body_k[idx_k])[:, None]
            bright_2d += carrier_2d * (two_stage_decay[idx_k] * amp_bright_k[idx_k])[:, None]

        if note < 66:
            f_long_0 = f0 * (4.35 + 1.85 * np.exp(-(note - 21.0) / 28.0))
            long_strength = (0.040 + 0.055 * float(np.clip(bright_pos, 0.0, 2.5))) * np.clip((66.0 - note) / 40.0, 0.0, 1.0)
            for m_long in range(1, 5):
                f_lm = m_long * f_long_0 * np.sqrt(1.0 + 0.00012 * (m_long ** 2 - 1.0))
                if f_lm >= nyquist_limit:
                    break
                lut_l = ((self.t_uint32 * np.uint32(int(round(f_lm * fp_scale)) & 0xFFFFFFFF) + np.uint32((m_long * 987654321) & 0xFFFFFFFF)) >> np.uint32(16)) & np.uint32(0xFFFF)
                long_2d = self.sin_table[lut_l].reshape(self.env_len, self.env_step) * (np.exp(-(14.5 + 0.0085 * f_lm) * self.t_env) * (long_strength / (m_long ** 0.90))).astype(np.float32)[:, None]
                bright_2d += long_2d * 1.15
                body_2d += long_2d * 0.04

        conv_b = np.fft.irfft(np.fft.rfft(body_wave, n=self.fft_len) * self.soundboard_ir_fft, n=self.fft_len)[:self.string_len].astype(np.float32)
        conv_br = np.fft.irfft(np.fft.rfft(bright_wave, n=self.fft_len) * self.soundboard_ir_fft, n=self.fft_len)[:self.string_len].astype(np.float32)
        direct_mix = 0.24 * high_t_ness
        body_wave = ((1.0 - direct_mix) * conv_b + direct_mix * body_wave).astype(np.float32)
        bright_wave = ((1.0 - direct_mix) * conv_br + direct_mix * bright_wave).astype(np.float32)

        if atk_ms >= 0:
            atk_samples_soft = max(16, int(self.sr * (max(1.2, atk_ms * 1.5 * (1.0 - 0.45 * high_t_ness)) / 1000.0)))
            atk_ramp_soft = (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, atk_samples_soft, dtype=np.float32)))).astype(np.float32)
            body_wave[:atk_samples_soft] *= atk_ramp_soft

            atk_samples_hard = max(8, int(self.sr * (max(0.4, atk_ms * 0.7 * (1.0 - 0.60 * high_t_ness)) / 1000.0)))
            atk_ramp_hard = (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, atk_samples_hard, dtype=np.float32)))).astype(np.float32)
            bright_wave[:atk_samples_hard] *= atk_ramp_hard
        else:
            micro_s = max(8, int(self.sr * 0.0005))
            micro_r = np.linspace(0.0, 1.0, micro_s, dtype=np.float32)
            body_wave[:micro_s] *= micro_r
            bright_wave[:micro_s] *= micro_r
            punch_len = min(self.string_len, int(self.sr * 0.015))
            punch_env = 1.0 + min(2.2, abs(atk_ms) / 40.0) * np.exp(-np.linspace(0.0, 4.0, punch_len, dtype=np.float32))
            bright_wave[:punch_len] *= punch_env

        if not is_unlooped_treble:
            loop_len = loop_end - loop_start
            xfade_len = min(int(self.sr * 0.10), loop_len // 4)
            if xfade_len > 16:
                w_fade = (0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, xfade_len, dtype=np.float32)))).astype(np.float32)
                body_wave[loop_end - xfade_len:loop_end] = (body_wave[loop_end - xfade_len:loop_end] * (1.0 - w_fade) + body_wave[loop_start - xfade_len:loop_start] * w_fade)
                bright_wave[loop_end - xfade_len:loop_end] = (bright_wave[loop_end - xfade_len:loop_end] * (1.0 - w_fade) + bright_wave[loop_start - xfade_len:loop_start] * w_fade)
        else:
            fade_out_len = int(self.sr * 0.08)
            fade_out = np.linspace(1.0, 0.0, fade_out_len, dtype=np.float32)
            body_wave[-fade_out_len:] *= fade_out
            bright_wave[-fade_out_len:] *= fade_out

        if abs(hammer_raw) > 0.005:
            w_dur = 0.028
            w_len = min(self.string_len, int(self.sr * w_dur))
            tw = np.linspace(0.0, w_dur, w_len, endpoint=False, dtype=np.float32)

            # Stulov keçesi: pp için yumuşak geniş darbe, ff için sıkışmış keskin darbe
            tau_imp = max(0.00045, 0.0016 - 0.00090 * key_pos)
            tau_soft = tau_imp * 1.65
            tau_hard = max(0.00028, tau_imp * 0.68)

            felt_pulse_soft = ((tw / tau_soft) ** 1.3) * np.exp(1.3 * (1.0 - tw / tau_soft)) * np.exp(-tw * (180.0 + 160.0 * key_pos))
            felt_pulse_hard = ((tw / tau_hard) ** 1.5) * np.exp(1.5 * (1.0 - tw / tau_hard)) * np.exp(-tw * (320.0 + 300.0 * key_pos))

            bell_factor = float(np.clip(0.4 + 0.6 * treble_bell, 0.1, 2.2))
            bridge_modes_soft = [
                (88.0 + 115.0 * key_pos, 85.0, 0.85),
                (185.0 + 210.0 * key_pos, 110.0, 0.50),
            ]
            bridge_modes_hard = [
                (88.0 + 115.0 * key_pos, 95.0, 0.75),
                (185.0 + 210.0 * key_pos, 130.0, 0.80),
                (360.0 + 340.0 * key_pos, 185.0, 0.55),
                (min(nyquist_limit * 0.75, max(160.0, f0 * 0.50)), 160.0 + 110.0 * key_pos, 0.40 * bell_factor)
            ]

            wood_thump_soft = self._modal_wood_resonator(felt_pulse_soft.astype(np.float32), self.sr, bridge_modes_soft)
            wood_thump_soft = self._convolve_with_soundboard(wood_thump_soft, wet=0.55)
            wood_thump_soft /= (np.max(np.abs(wood_thump_soft)) + 1e-8)

            wood_thump_hard = self._modal_wood_resonator(felt_pulse_hard.astype(np.float32), self.sr, bridge_modes_hard)
            wood_thump_hard = self._convolve_with_soundboard(wood_thump_hard, wet=0.40)
            wood_thump_hard /= (np.max(np.abs(wood_thump_hard)) + 1e-8)

            ramp_in = min(24, w_len // 4)
            r_in = np.linspace(0.0, 1.0, ramp_in, dtype=np.float32)
            wood_thump_soft[:ramp_in] *= r_in
            wood_thump_soft *= np.linspace(1.0, 0.0, w_len, dtype=np.float32) ** 0.8
            wood_thump_hard[:ramp_in] *= r_in
            wood_thump_hard *= np.linspace(1.0, 0.0, w_len, dtype=np.float32) ** 0.6

            h_eff = 1.8 * np.tanh(hammer_raw / 1.8)
            thump_gain_base = h_eff * (0.16 + 0.14 * (1.0 - 0.4 * high_t_ness)) * float(np.clip(0.80 + 0.20 * warmth_raw, 0.35, 1.4))

            # pp için çok yumuşak kadife gövde darbesi, ff için perküsyif tokmak vuruşu
            body_wave[:w_len] += wood_thump_soft * (thump_gain_base * 0.20)
            bright_wave[:w_len] += wood_thump_hard * (thump_gain_base * 1.15)

        # Tablo başına bağımsız akustik kalibrasyon
        norm_b = max(0.05, float(np.max(np.abs(body_wave))))
        norm_br = max(0.05, float(np.max(np.abs(bright_wave))))
        body_wave /= norm_b
        bright_wave /= norm_br

        pk_all = float(max(np.max(np.abs(body_wave)), np.max(np.abs(bright_wave))))
        if pk_all > 1.2:
            body_wave /= pk_all
            bright_wave /= pk_all

        body_wave = np.ascontiguousarray(body_wave, dtype=np.float32)
        bright_wave = np.ascontiguousarray(bright_wave, dtype=np.float32)
        pair = (body_wave, bright_wave)
        self.string_cache[key] = pair
        self.active_note_table[note] = (body_wave, bright_wave, loop_start, loop_end)
        return pair

    def start(self, device=None):
        if device is not None:
            self.output_device = device
        if self.stream is not None:
            self.stop()
        new_sr = get_native_samplerate(self.output_device)
        if new_sr != self.sr:
            self.sr = new_sr
            if hasattr(self, "fx_rack") and self.fx_rack is not None:
                self.fx_rack.set_samplerate(self.sr)
            self.active_note_table.clear()
            self.string_cache.clear()
            self.loop_points_cache.clear()
            self._init_DSP_tables_and_reverb()
            threading.Thread(target=self._prewarm_cache_worker, args=(self.cache_version,), daemon=True).start()
        try:
            self.stream = sd.OutputStream(
                samplerate=self.sr,
                device=None if self.output_device in ("default", "", None) else self.output_device,
                channels=2, dtype='float32', blocksize=self.blocksize, latency='low', callback=self._audio_callback
            )
            self.stream.start()
            self.active = True
            engine_tag = "Faust/C++ v5 True-Lookahead" if self.cpp_lib is not None else "NumPy Vector"
            logger.info(f"Fiziksel Piyano Motoru [{engine_tag}] başlatıldı ({self.sr} Hz, Block: {self.blocksize}).")
            return True
        except Exception as e:
            logger.error(f"Sürücü başlatılamadı: {e}")
            self.stream = None
            self.active = False
            return False

    def stop(self):
        self.active = False
        if self.stream is not None:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass
            self.stream = None
        self.cmd_queue.clear()
        self.voices.clear()
        self.mech_voices.clear()

    def panic_all_notes_off(self):
        self.cmd_queue.append(("panic",))

    def note_on(self, note: int, vel: int):
        entry = self.active_note_table.get(note)
        if entry is not None:
            body_arr, bright_arr, loop_start, loop_end = entry
            self.cmd_queue.append(("note_on", note, vel, body_arr, bright_arr, loop_start, loop_end))
            return

        nearest_n = min(self.active_note_table.keys(), key=lambda k: abs(k - note), default=None)
        if nearest_n is not None and abs(nearest_n - note) <= 2:
            body_arr, bright_arr, loop_start, loop_end = self.active_note_table[nearest_n]
            self.cmd_queue.append(("note_on", note, vel, body_arr, bright_arr, loop_start, loop_end))
        threading.Thread(target=self.get_or_synthesize_string, args=(note, self.cache_version), daemon=True).start()

    def note_off(self, note: int):
        self.cmd_queue.append(("note_off", note))

    def set_cc(self, cc: int, val: int):
        self.cmd_queue.append(("cc", cc, val))

    def _process_commands(self):
        p = self.acoustic_params
        sub_boost = p.get("sub_bass_boost", 88) / 100.0
        warmth = p.get("low_mid_warmth", 65) / 100.0
        sus_setting = p.get("sustain_decay", 82) / 100.0
        treble_boost = p.get("high_treble_boost", 65) / 100.0
        bright_param = p.get("brightness", 72) / 100.0

        m_kd_amt = p.get("mech_key_down", 35) / 100.0
        m_ku_amt = p.get("mech_key_up", 25) / 100.0
        m_dmp_amt = p.get("mech_damper", 30) / 100.0
        m_ped_amt = p.get("mech_pedal", 35) / 100.0
        m_uc_amt = p.get("mech_unacorda", 30) / 100.0
        m_so_amt = p.get("mech_sostenuto", 25) / 100.0

        while self.cmd_queue:
            try:
                cmd = self.cmd_queue.popleft()
            except IndexError:
                break
            if cmd[0] == "note_on":
                _, note, vel, body_arr, bright_arr, loop_start, loop_end = cmd
                vel_norm = float(np.clip(vel / 127.0, 0.01, 1.0))
                amp = (vel_norm ** 1.32)
                if note <= 36:
                    amp *= float(np.clip(1.0 + ((37 - note) / 16.0) * (1.6 * sub_boost), 0.10, 4.5))
                elif note <= 52:
                    amp *= float(np.clip(1.0 + ((53 - note) / 16.0) * (0.45 * warmth), 0.15, 3.5))
                elif note > 60:
                    t_ness = (note - 60.0) / 48.0
                    amp *= float(np.clip(1.0 + t_ness * (0.38 + 0.50 * treble_boost), 0.10, 3.5))

                pan = (note - 21) / 87.0
                l_pan, r_pan = self._compute_note_stereo_pan(note, is_mech=False)
                if abs(m_kd_amt) > 0.005 and len(self.voices) < 32:
                    self._mech_round_robin += 1
                    kd_l, kd_r = self._compute_note_stereo_pan(note, is_mech=True)
                    kd_gain = m_kd_amt * (0.08 + 0.92 * (vel_norm ** 1.65)) * (1.10 - 0.30 * pan)
                    self._spawn_mech_voice(self.mech_key_down_bank[self._mech_round_robin & 3], kd_gain * kd_l, kd_gain * kd_r)

                if self.soft_level > 0.01:
                    amp *= (1.0 - 0.38 * self.soft_level)
                    vel_norm *= (1.0 - 0.55 * self.soft_level)

                # --- ÇİFT HIZLI SPEKTRAL UYARMA (SOFT/HARD EXCITATION) HARMANLAMA ---
                # Hız (velocity) değerine göre doğrusal olmayan (non-linear) enterpolasyon:
                # pp tuşede yumuşak darbe tablosu (w_soft) tam hakimdir;
                # Hız arttıkça sert darbe tablosu (w_hard) doğal akustik üssel oranla devreye girer.
                vel_curve = float(vel_norm ** 1.70)
                w_soft = float(max(0.10, 1.0 - 0.90 * (vel_curve ** 0.85)))
                w_hard = float(min(1.35, 1.25 * (vel_curve ** 1.15)))

                existing_energy = 0.0
                inherited_lp_state = 0.0
                for v in self.voices:
                    if v["note"] == note:
                        e_rem = v["rel_env"] * v["sustain_env"]
                        if e_rem > existing_energy:
                            existing_energy = e_rem
                            inherited_lp_state = v.get("lp_state", 0.0) * 0.25
                        v["key_down"] = False
                        v["retriggered"] = True

                retrig_swell = 1.0 + min(0.12, existing_energy * 0.14)
                retrig_bright_boost = 1.0 + min(0.18, existing_energy * 0.20)

                if len(self.voices) >= 64:
                    self.voices.sort(key=lambda x: (not x["retriggered"], x["key_down"], x["rel_env"] * x["sustain_env"]), reverse=True)
                    self.voices = self.voices[:58]

                sus_pos = max(0.05, 1.0 + sus_setting) if sus_setting < 0 else max(0.05, sus_setting)
                t60_sec = max(0.35, float((44.0 * ((0.20) ** np.clip((note - 21.0) / 87.0, 0.0, 1.0))) * (0.25 + 1.15 * (sus_pos ** 1.2))))
                blk_rate_body = float(np.exp(-6.907755 * self.blocksize / (t60_sec * self.sr)))
                blk_rate_bright = float(np.exp(-6.907755 * self.blocksize / (max(0.20, t60_sec * 0.45) * self.sr)))

                t_boost = float(np.clip((note - 60.0) / 48.0, 0.0, 1.0))
                f0_est = 440.0 * (2.0 ** ((note - 69.0) / 12.0))
                br_factor = float(np.clip(0.6 + 0.65 * bright_param, 0.05, 3.2))
                fc_steady = float(np.clip(f0_est * (1.85 + (5.2 - 1.6 * t_boost) * (vel_norm ** 1.15) * br_factor) + 650.0, 260.0, self.sr * 0.43))
                fc_strike = float(np.clip(fc_steady * (1.40 + 1.05 * vel_norm) * retrig_bright_boost, 350.0, self.sr * 0.45))
                lp_coeff_base = float(1.0 - np.exp(-2.0 * np.pi * fc_steady / float(self.sr)))
                lp_coeff_init = float(1.0 - np.exp(-2.0 * np.pi * fc_strike / float(self.sr)))

                decay_time_s = max(0.085, 0.22 * (1.0 - 0.45 * t_boost))
                lp_decay_mul = float(np.exp(-1.0 / (decay_time_s * self.sr)))

                self.voices.append({
                    "note": note, "body": body_arr, "bright": bright_arr,
                    "loop_start": loop_start, "loop_end": loop_end, "pos": 0,
                    "amp_body": float(amp * w_soft * (1.0 + 0.25 * t_boost) * retrig_swell),
                    "amp_bright": float(amp * w_hard * (1.0 + 0.15 * t_boost) * retrig_bright_boost),
                    "rel_env": 1.0, "sustain_env": 1.0, "bright_env": 1.0,
                    "blk_rate_body": blk_rate_body,
                    "blk_rate_bright": blk_rate_bright,
                    "lp_state": float(inherited_lp_state),
                    "lp_coeff_base": lp_coeff_base,
                    "lp_coeff_Current": lp_coeff_init,
                    "lp_decay_mul": lp_decay_mul,
                    "l_pan": l_pan, "r_pan": r_pan,
                    "key_down": True, "retriggered": False, "sostenuto_captured": False
                })
            elif cmd[0] == "note_off":
                _, note = cmd
                released_energy, was_down, sostenuto_held = 0.0, False, False
                for v in self.voices:
                    if v["note"] == note and v["key_down"]:
                        v["key_down"] = False
                        was_down = True
                        sostenuto_held = v["sostenuto_captured"]
                        if (e := v["rel_env"] * v["sustain_env"] * min(1.2, v["amp_body"])) > released_energy:
                            released_energy = e
                if was_down and len(self.voices) < 28 and released_energy > 0.015:
                    pan = (note - 21) / 87.0
                    l_pan, r_pan = self._compute_note_stereo_pan(note, is_mech=True)
                    e_scale = min(1.0, released_energy * 1.2)
                    if abs(m_ku_amt) > 0.005:
                        rail_gain = m_ku_amt * (0.30 + 0.70 * e_scale) * (1.05 - 0.30 * pan)
                        self._spawn_mech_voice(self.mech_key_up_backrail, rail_gain * l_pan, rail_gain * r_pan)
                    if abs(m_dmp_amt) > 0.005 and self.sustain_level < 0.15 and not (self.sostenuto_level >= 0.15 and sostenuto_held) and note <= 89:
                        dmp_gain = m_dmp_amt * (1.0 - self.sustain_level) * (1.10 - 0.55 * ((note - 21.0) / 68.0)) * e_scale
                        self._spawn_mech_voice(self.mech_key_up_damper, dmp_gain * l_pan, dmp_gain * r_pan)
            elif cmd[0] == "cc":
                _, cc, val = cmd
                lvl = float(np.clip(val / 127.0, 0.0, 1.0))
                is_on = (lvl >= 0.05)
                if cc == 64:
                    prev_lvl = self.sustain_level
                    self.sustain_level = lvl
                    if is_on != self.sustain_on or abs(lvl - prev_lvl) > 0.35:
                        was_on = self.sustain_on
                        self.sustain_on = is_on
                        if abs(m_ped_amt) > 0.005:
                            delta_g = max(0.25, abs(lvl - prev_lvl))
                            ped_l, ped_r = self._compute_pedal_stereo_pan(64)
                            if is_on and not was_on:
                                self._spawn_mech_voice(self.mech_pedal_down_thud, m_ped_amt * ped_l * delta_g, m_ped_amt * ped_r * delta_g)
                                self._spawn_mech_voice(self.mech_pedal_harp_wash, m_ped_amt * 0.55 * lvl, m_ped_amt * 0.55 * lvl, stop_on_pedal_up=True)
                            elif not is_on and was_on:
                                for mv in self.mech_voices:
                                    if mv["stop_on_pedal_up"]:
                                        mv["releasing"] = True
                                self._spawn_mech_voice(self.mech_pedal_up_thud, m_ped_amt * ped_l * delta_g, m_ped_amt * ped_r * delta_g)
                elif cc == 66:
                    self.sostenuto_level = lvl
                    if is_on != self.sostenuto_on:
                        self.sostenuto_on = is_on
                        for v in self.voices:
                            if v["key_down"]:
                                v["sostenuto_captured"] = is_on
                        if not is_on:
                            for v in self.voices:
                                v["sostenuto_captured"] = False
                        if abs(m_so_amt) > 0.005:
                            so_l, so_r = self._compute_pedal_stereo_pan(66)
                            self._spawn_mech_voice(self.mech_sostenuto_click, m_so_amt * so_l * max(0.35, lvl), m_so_amt * so_r * max(0.35, lvl))
                elif cc == 67:
                    self.soft_level = lvl
                    if is_on != self.soft_on:
                        self.soft_on = is_on
                        if abs(m_uc_amt) > 0.005:
                            uc_l, uc_r = self._compute_pedal_stereo_pan(67)
                            self._spawn_mech_voice(self.mech_unacorda_shift, m_uc_amt * uc_l * max(0.35, lvl), m_uc_amt * uc_r * max(0.35, lvl))
            elif cmd[0] == "panic":
                for v in self.voices:
                    v["key_down"] = False
                    v["retriggered"] = True
                self.mech_voices.clear()
                self.sustain_on = False
                self.sostenuto_on = False
                self.sustain_level = 0.0
                self.sostenuto_level = 0.0
                for b in self.symp_buffers:
                    b.fill(0.0)

    def _apply_fdn_reverb(self, mix_l: np.ndarray, mix_r: np.ndarray, frames: int, rev_amount: float):
        if rev_amount <= 0.005:
            return mix_l, mix_r
        mono_in = (mix_l + mix_r) * 0.16
        delayed = []
        for i in range(4):
            buf, d_len, ptr = self.rev_buffers[i], self.rev_delays[i], self.rev_ptrs[i]
            if ptr + frames <= d_len:
                out_blk = buf[ptr:ptr + frames].copy()
            else:
                out_blk = np.concatenate((buf[ptr:], buf[:frames - (d_len - ptr)]))
            hist = self.rev_lp_hist[i]
            x_z1, x_z2 = np.empty_like(out_blk), np.empty_like(out_blk)
            x_z1[0], x_z1[1:] = hist[1], out_blk[:-1]
            x_z2[0] = hist[0]
            if frames > 1:
                x_z2[1], x_z2[2:] = hist[1], out_blk[:-2]
            hist[0], hist[1] = out_blk[-2] if frames >= 2 else hist[1], out_blk[-1]
            delayed.append(0.56 * out_blk + 0.31 * x_z1 + 0.13 * x_z2)
        d0, d1, d2, d3 = delayed
        s_sum = (d0 + d1 + d2 + d3) * 0.5
        fb = min(0.83, (0.65 + (0.038 * self.sustain_level)) * (0.48 + 0.36 * min(1.2, rev_amount)))
        for i, sig in enumerate([mono_in + (s_sum - d0) * fb, -mono_in + (s_sum - d1) * fb, mono_in * 0.85 + (s_sum - d2) * fb, -mono_in * 0.85 + (s_sum - d3) * fb]):
            buf, d_len, ptr = self.rev_buffers[i], self.rev_delays[i], self.rev_ptrs[i]
            if ptr + frames <= d_len:
                buf[ptr:ptr + frames] = sig
            else:
                p1 = d_len - ptr
                buf[ptr:], buf[:frames - p1] = sig[:p1], sig[p1:]
            self.rev_ptrs[i] = (ptr + frames) % d_len
        return mix_l + (d0 + d2) * (rev_amount * 0.25), mix_r + (d1 + d3) * (rev_amount * 0.25)

    def _audio_callback(self, outdata, frames, time_info, status):
        outdata.fill(0)
        self._process_commands()
        p = self.acoustic_params
        fx_p = self.fx_rack.params if (hasattr(self, "fx_rack") and self.fx_rack is not None) else {}
        rev_amount = max(0.0, fx_p.get("reverb_wet_level", 24) / 100.0) if int(fx_p.get("reverb_enable", 1)) else 0.0
        master_gain = max(0.0, p.get("master_gain", 85) / 100.0) * 0.155
        mix_l = np.zeros(frames, dtype=np.float32)
        mix_r = np.zeros(frames, dtype=np.float32)
        bridge_bus = np.zeros(frames, dtype=np.float32)

        held_keys_count = 0

        if self.voices:
            base_rel_s = max(8, p.get("release_ms", 230)) / 1000.0
            rel_mul = float(np.exp(-4.6 / (base_rel_s * self.sr)))
            retrig_mul = float(np.exp(-4.6 / (0.038 * self.sr)))
            use_half = (0.03 < self.sustain_level < 0.92)
            half_mul = float(np.exp(-4.6 / (base_rel_s * (16.0 ** (self.sustain_level ** 0.85)) * self.sr))) if use_half else rel_mul

            active_sounding = sum(1 for v in self.voices if not v["retriggered"])
            target_poly_scale = master_gain / np.sqrt(1.0 + max(0, active_sounding - 1) * 0.35)
            if self._smooth_poly_scale is None:
                self._smooth_poly_scale = target_poly_scale
            poly_start = float(self._smooth_poly_scale)
            poly_end = float(target_poly_scale)
            self._smooth_poly_scale = poly_end

            if self.cpp_lib is not None:
                n_v = min(64, len(self.voices))
                c_arr = self._cpp_voice_array
                for idx in range(n_v):
                    v = self.voices[idx]
                    if v["key_down"]:
                        held_keys_count += 1
                    st = c_arr[idx]
                    st.body = v["body"].ctypes.data_as(ctypes.POINTER(ctypes.c_float))
                    st.bright = v["bright"].ctypes.data_as(ctypes.POINTER(ctypes.c_float))
                    st.string_len = len(v["body"])
                    st.loop_start = int(v["loop_start"])
                    st.loop_end = int(v["loop_end"])
                    st.pos = int(v["pos"])
                    st.amp_body = float(v["amp_body"])
                    st.amp_bright = float(v["amp_bright"])
                    st.rel_env = float(v["rel_env"])
                    st.sustain_env = float(v["sustain_env"])
                    st.bright_env = float(v["bright_env"])
                    st.blk_rate_body = float(v["blk_rate_body"])
                    st.blk_rate_bright = float(v["blk_rate_bright"])
                    st.l_pan = float(v["l_pan"])
                    st.r_pan = float(v["r_pan"])
                    st.lp_state = float(v.get("lp_state", 0.0))
                    st.lp_coeff_base = float(v.get("lp_coeff_base", 0.75))
                    st.lp_coeff_Current = float(v.get("lp_coeff_Current", 0.90))
                    st.lp_decay_mul = float(v.get("lp_decay_mul", 0.9998))
                    st.note = int(v["note"])
                    st.key_down = 1 if v["key_down"] else 0
                    st.retriggered = 1 if v["retriggered"] else 0
                    st.sostenuto_captured = 1 if v["sostenuto_captured"] else 0
                    st.alive = 1

                self.cpp_lib.render_voices_cpp(
                    c_arr, n_v,
                    mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    bridge_bus.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    frames, poly_start, poly_end,
                    float(self.sustain_level), float(self.sostenuto_level),
                    rel_mul, retrig_mul, half_mul, 1 if use_half else 0
                )

                alive_voices = []
                for idx in range(n_v):
                    st = c_arr[idx]
                    if st.alive:
                        v = self.voices[idx]
                        v["pos"] = int(st.pos)
                        v["rel_env"] = float(st.rel_env)
                        v["sustain_env"] = float(st.sustain_env)
                        v["bright_env"] = float(st.bright_env)
                        v["lp_state"] = float(st.lp_state)
                        v["lp_coeff_Current"] = float(st.lp_coeff_Current)
                        alive_voices.append(v)
                self.voices = alive_voices
            else:
                alive_voices = []
                t_idx = np.arange(frames, dtype=np.float32)
                rel_vec = (rel_mul ** t_idx).astype(np.float32)
                retrig_vec = (retrig_mul ** t_idx).astype(np.float32)
                half_vec = (half_mul ** t_idx).astype(np.float32) if use_half else None
                poly_scale = np.linspace(poly_start, poly_end, frames, dtype=np.float32) if abs(poly_end - poly_start) > 1e-6 else poly_end

                for v in self.voices:
                    if v["key_down"]:
                        held_keys_count += 1
                    pos, loop_start, loop_end = v["pos"], v["loop_start"], v["loop_end"]
                    loop_len = loop_end - loop_start
                    if pos + frames <= loop_end:
                        b_slice, br_slice = v["body"][pos:pos + frames], v["bright"][pos:pos + frames]
                        new_pos = pos + frames
                        if new_pos >= loop_end:
                            new_pos = loop_start + (new_pos - loop_start) % loop_len
                    else:
                        b_slice, br_slice = np.empty(frames, dtype=np.float32), np.empty(frames, dtype=np.float32)
                        rem_to_fill, write_idx, curr_p = frames, 0, pos
                        while rem_to_fill > 0:
                            if curr_p >= loop_end:
                                curr_p = loop_start + (curr_p - loop_start) % loop_len
                            chunk = min(rem_to_fill, loop_end - curr_p)
                            b_slice[write_idx:write_idx + chunk], br_slice[write_idx:write_idx + chunk] = v["body"][curr_p:curr_p + chunk], v["bright"][curr_p:curr_p + chunk]
                            write_idx += chunk
                            rem_to_fill -= chunk
                            curr_p += chunk
                        if curr_p >= loop_end:
                            curr_p = loop_start + (curr_p - loop_start) % loop_len
                        new_pos = curr_p
                    v["pos"] = new_pos
                    if pos >= loop_start:
                        v["sustain_env"] *= v["blk_rate_body"]
                        v["bright_env"] *= v["blk_rate_bright"]

                    sig = b_slice * (v["amp_body"] * v["sustain_env"]) + br_slice * (v["amp_bright"] * v["bright_env"])
                    undamped_tail = 0.95 if v["note"] >= 90 else (0.35 if v["note"] >= 86 else 0.0)
                    ped_hold_lvl = max(self.sustain_level, self.sostenuto_level if v["sostenuto_captured"] else 0.0, undamped_tail)

                    if v["retriggered"]:
                        env_c = v["rel_env"] * retrig_vec
                        v["rel_env"] = float(env_c[-1])
                        if v["rel_env"] < 0.0008:
                            continue
                        sig = sig * env_c
                    elif v["key_down"] or ped_hold_lvl >= 0.92:
                        if v["sustain_env"] < 0.0005:
                            continue
                        sig = sig * v["rel_env"]
                    elif ped_hold_lvl > 0.03 and half_vec is not None:
                        env_c = v["rel_env"] * half_vec
                        v["rel_env"] = float(env_c[-1])
                        if v["rel_env"] < 0.0008 or v["sustain_env"] < 0.0005:
                            continue
                        sig = sig * env_c
                    else:
                        env_c = v["rel_env"] * rel_vec
                        v["rel_env"] = float(env_c[-1])
                        if v["rel_env"] < 0.0008:
                            continue
                        sig = sig * env_c

                    mix_l += sig * (v["l_pan"] * poly_scale)
                    mix_r += sig * (v["r_pan"] * poly_scale)
                    alive_voices.append(v)
                self.voices = alive_voices

        if self.cpp_lib is not None:
            symp_activity = max(self.sustain_level, min(0.55, max(0, held_keys_count - 1) * 0.14))
            symp_gain = float(symp_activity * (0.015 + 0.020 * min(1.5, rev_amount)))
            if symp_gain > 0.0004 or self.sustain_level > 0.05:
                fb_symp = float(0.74 + 0.10 * symp_activity)
                damp_symp = float(np.clip(0.25 + 0.15 * (p.get("brightness", 72) / 100.0), 0.08, 0.65))
                self.cpp_lib.process_sympathetic_harp_cpp(
                    bridge_bus.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    frames, symp_gain, fb_symp, damp_symp, float(self._get_signed_stereo_width()),
                    self.symp_buffers[0].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.symp_buffers[1].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.symp_buffers[2].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.symp_buffers[3].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.symp_buffers[4].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.symp_buffers[5].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self._symp_lens_c, self._symp_ptrs_c,
                    self._symp_lp_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self._symp_dc_in_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self._symp_dc_out_c.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
                )

        if self.mech_voices:
            alive_mech = []
            t_idx = np.arange(frames, dtype=np.float32)
            mech_rel_vec = (float(np.exp(-4.6 / (0.075 * self.sr))) ** t_idx).astype(np.float32)
            for mv in self.mech_voices:
                rem = len(mv["buf"]) - mv["pos"]
                if rem <= 0:
                    continue
                n_copy = min(frames, rem)
                m_slice = mv["buf"][mv["pos"]:mv["pos"] + n_copy]
                mv["pos"] += n_copy
                if mv["releasing"]:
                    env_m = mv["env"] * mech_rel_vec[:n_copy]
                    mv["env"] = float(env_m[-1])
                    if mv["env"] < 0.001:
                        continue
                    m_slice = m_slice * env_m
                mix_l[:n_copy] += m_slice * (mv["gain_l"] * master_gain * 1.35)
                mix_r[:n_copy] += m_slice * (mv["gain_r"] * master_gain * 1.35)
                if mv["pos"] < len(mv["buf"]):
                    alive_mech.append(mv)
            self.mech_voices = alive_mech

        pb_active = (
            HAS_PEDALBOARD
            and hasattr(self, "fx_rack")
            and self.fx_rack is not None
            and int(self.fx_rack.params.get("fx_master_enable", 1)) == 1
        )
        if pb_active:
            self.fx_rack.process_stereo_inplace(mix_l, mix_r, reset=False)
            if self.cpp_lib is not None:
                self.cpp_lib.process_master_fdn_and_limiter_cpp(
                    mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    frames, 0.0, float(self.sustain_level),
                    self.rev_buffers[0].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.rev_buffers[1].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.rev_buffers[2].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self.rev_buffers[3].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    int(self.rev_delays[0]), int(self.rev_delays[1]),
                    int(self.rev_delays[2]), int(self.rev_delays[3]),
                    self._rev_ptrs_c,
                    self._rev_lp_flat.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    ctypes.byref(self._lim_env_c),
                    ctypes.byref(self._lim_gain_smooth_c),
                    self._look_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    self._look_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                    ctypes.byref(self._look_ptr_c),
                    int(self._look_len)
                )
            else:
                np.clip(mix_l, -0.95, 0.95, out=mix_l)
                np.clip(mix_r, -0.95, 0.95, out=mix_r)
            outdata[:, 0] = mix_l
            outdata[:, 1] = mix_r
        elif self.cpp_lib is not None:
            self.cpp_lib.process_master_fdn_and_limiter_cpp(
                mix_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                mix_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                frames, float(rev_amount), float(self.sustain_level),
                self.rev_buffers[0].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                self.rev_buffers[1].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                self.rev_buffers[2].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                self.rev_buffers[3].ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                int(self.rev_delays[0]), int(self.rev_delays[1]),
                int(self.rev_delays[2]), int(self.rev_delays[3]),
                self._rev_ptrs_c,
                self._rev_lp_flat.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                ctypes.byref(self._lim_env_c),
                ctypes.byref(self._lim_gain_smooth_c),
                self._look_l.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                self._look_r.ctypes.data_as(ctypes.POINTER(ctypes.c_float)),
                ctypes.byref(self._look_ptr_c),
                int(self._look_len)
            )
            outdata[:, 0] = mix_l
            outdata[:, 1] = mix_r
        else:
            mix_l, mix_r = self._apply_fdn_reverb(mix_l, mix_r, frames, rev_amount)
            np.clip(mix_l, -0.92, 0.92, out=outdata[:, 0])
            np.clip(mix_r, -0.92, 0.92, out=outdata[:, 1])

        if self.recording_audio:
            self.recorded_chunks.append(outdata.copy())

    def render_events_offline_to_wav(self, events: list, out_wav: str):
        if not events:
            return False
        duration = events[-1]["time"] + 3.5
        total_frames = int(duration * self.sr)
        output = np.zeros((total_frames, 2), dtype=np.float32)
        temp_driver = CustomSynthAudioDriver()
        temp_driver.sr = self.sr
        temp_driver._init_DSP_tables_and_reverb()
        temp_driver.acoustic_params = self.acoustic_params.copy()
        if hasattr(self, "fx_rack") and self.fx_rack is not None:
            temp_driver.fx_rack.set_samplerate(self.sr)
            temp_driver.fx_rack.update_params(self.fx_rack.params.copy())
        temp_driver.string_cache, temp_driver.loop_points_cache, temp_driver.cache_version = self.string_cache, self.loop_points_cache, self.cache_version
        temp_driver.active_note_table = self.active_note_table.copy()
        for ev in events:
            if ev.get('type') == 'note_on' and ev['note'] not in temp_driver.active_note_table:
                p_b, p_br = temp_driver.get_or_synthesize_string(ev['note'], target_ver=temp_driver.cache_version)
                lp_s, lp_e = temp_driver.loop_points_cache.get((temp_driver.cache_version, ev['note']), (int(temp_driver.sr * 2.15), len(p_b)))
                temp_driver.active_note_table[ev['note']] = (p_b, p_br, lp_s, lp_e)

        sorted_ev = sorted(events, key=lambda x: x["time"])
        ev_idx = 0
        for frame_start in range(0, total_frames, self.blocksize):
            curr_time = frame_start / self.sr
            while ev_idx < len(sorted_ev) and sorted_ev[ev_idx]["time"] <= curr_time:
                ev = sorted_ev[ev_idx]
                if ev["type"] == "note_on":
                    temp_driver.note_on(ev["note"], ev["vel"])
                elif ev["type"] == "note_off":
                    temp_driver.note_off(ev["note"])
                elif ev["type"] == "cc":
                    temp_driver.set_cc(ev["cc"], ev["val"])
                ev_idx += 1
            n_f = min(self.blocksize, total_frames - frame_start)
            buf = np.zeros((n_f, 2), dtype=np.float32)
            temp_driver._audio_callback(buf, n_f, None, None)
            output[frame_start:frame_start + n_f] = buf
        sf.write(out_wav, output, self.sr)
        return True


# ==============================================================================
# ÇAPRAZ PLATFORM ARKA PLAN DONANIM KLAVYE DİNLEYİCİSİ
# ==============================================================================
class CrossPlatformKeyboardBridge(QObject):
    key_pressed = pyqtSignal(str)
    key_released = pyqtSignal(str)
    permission_error = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.running = True
        self.win_listener = None
        if IS_LINUX:
            self.thread = threading.Thread(target=self._run_linux_evdev, daemon=True)
            self.thread.start()
        elif IS_WINDOWS:
            self._start_windows_hook()

    def _start_windows_hook(self):
        def norm_win_key(key):
            try:
                if hasattr(key, 'char') and key.char:
                    c = key.char.lower()
                    if c == "\t":
                        return "tab"
                    if c in ["'", '"', "i", "ı"]:
                        return "apostrophe" if c in ["'", '"'] else c
                    return c
                name = key.name.lower()
                return {
                    "shift": "shift", "shift_l": "shift", "shift_r": "shift",
                    "ctrl": "ctrl_l", "ctrl_l": "ctrl_l", "ctrl_r": "ctrl_r",
                    "alt": "alt_l", "alt_l": "alt_l", "alt_gr": "alt_r", "alt_r": "alt_r",
                    "space": "space", "enter": "enter", "esc": "esc", "tab": "tab",
                    "caps_lock": "capslock", "backspace": "backspace"
                }.get(name, name)
            except Exception:
                return None

        def on_press(key):
            if k := norm_win_key(key):
                self.key_pressed.emit(k)

        def on_release(key):
            if k := norm_win_key(key):
                self.key_released.emit(k)

        self.win_listener = win_keyboard.Listener(on_press=on_press, on_release=on_release)
        self.win_listener.daemon = True
        self.win_listener.start()

    def _normalize_evdev_key(self, keycode):
        if not keycode:
            return None
        if isinstance(keycode, (list, tuple)):
            keycode = keycode[0]
        k_str = str(keycode)
        if not k_str.startswith("KEY_"):
            return None
        name = k_str.replace("KEY_", "").lower()
        return {
            "leftshift": "shift", "rightshift": "shift",
            "leftctrl": "ctrl_l", "rightctrl": "ctrl_r",
            "leftalt": "alt_l", "rightalt": "alt_r",
            "space": "space", "enter": "enter", "esc": "esc",
            "tab": "tab", "capslock": "capslock", "backspace": "backspace"
        }.get(name, name)

    def _run_linux_evdev(self):
        devices = []
        try:
            for path in evdev.list_devices():
                try:
                    dev = evdev.InputDevice(path)
                    caps = dev.capabilities()
                    if ecodes.EV_KEY in caps and ecodes.EV_REL not in caps:
                        key_caps = caps[ecodes.EV_KEY]
                        if ecodes.KEY_Q in key_caps or ecodes.KEY_SPACE in key_caps:
                            devices.append(dev)
                except Exception:
                    pass
            if not devices:
                self.permission_error.emit()
                return
        except Exception:
            self.permission_error.emit()
            return

        fds = {dev.fd: dev for dev in devices}
        while self.running and fds:
            try:
                r, _, _ = select.select(list(fds.keys()), [], [], 0.2)
                for fd in r:
                    dev = fds.get(fd)
                    if not dev:
                        continue
                    try:
                        for event in dev.read():
                            if event.type == ecodes.EV_KEY and event.value in (0, 1):
                                k_name = self._normalize_evdev_key(ecodes.KEY.get(event.code))
                                if not k_name:
                                    continue
                                if event.value == 1:
                                    self.key_pressed.emit(k_name)
                                elif event.value == 0:
                                    self.key_released.emit(k_name)
                    except OSError:
                        fds.pop(fd, None)
                    except Exception:
                        pass
            except Exception:
                pass

    def stop(self):
        self.running = False
        if self.win_listener:
            self.win_listener.stop()


class MetronomeEngine:
    def __init__(self):
        self.bpm = 120
        self.beats_per_bar = 4
        self.current_beat = 0
        self.sr = get_native_samplerate(None)
        self.output_device = None
        self.stream = None
        self.sample_pos = 0
        self.active_click = None
        self.click_pos = 0
        self.high_click = self._make_click(1200, 0.035)
        self.low_click = self._make_click(800, 0.035)

    def _make_click(self, freq, duration):
        t = np.linspace(0, duration, int(self.sr * duration), False)
        return (np.sin(2 * np.pi * freq * t) * np.exp(-t * 85) * 0.45).astype(np.float32)

    def _audio_callback(self, outdata, frames, time_info, status):
        outdata.fill(0)
        samples_per_beat = max(1, int(self.sr * 60.0 / max(30, self.bpm)))
        for i in range(frames):
            if self.sample_pos <= 0:
                self.current_beat = (self.current_beat % self.beats_per_bar) + 1
                self.active_click = self.high_click if self.current_beat == 1 else self.low_click
                self.click_pos = 0
                self.sample_pos = samples_per_beat
            if self.active_click is not None and self.click_pos < len(self.active_click):
                outdata[i, 0] = self.active_click[self.click_pos]
                self.click_pos += 1
            self.sample_pos -= 1

    def start(self, device=None):
        if device is not None:
            self.output_device = device
        if self.stream is not None:
            self.stop()
        self.sr = get_native_samplerate(self.output_device)
        self.high_click = self._make_click(1200, 0.035)
        self.low_click = self._make_click(800, 0.035)
        self.current_beat = 0
        self.sample_pos = 0
        try:
            self.stream = sd.OutputStream(
                samplerate=self.sr,
                device=None if self.output_device in ("default", "", None) else self.output_device,
                channels=1, dtype='float32', blocksize=1024, callback=self._audio_callback
            )
            self.stream.start()
        except Exception as e:
            logger.error(f"Metronom başlatılamadı: {e}")
            self.stream = None

    def stop(self):
        if self.stream is not None:
            try:
                self.stream.stop()
                self.stream.close()
            except Exception:
                pass
            self.stream = None


class SequencerPlayer(QObject):
    note_event = pyqtSignal(int, bool, int)
    cc_event = pyqtSignal(int, int)
    playback_finished = pyqtSignal()

    def __init__(self):
        super().__init__()
        self._stop_flag = False
        self._pause_requested = False
        self._thread = None
        self.speed_ratio = 1.0
        self.is_paused = False
        self.paused_at_sec = 0.0
        self._run_start_t = 0.0
        self._cached_events = []

    def is_playing(self) -> bool:
        return bool(self._thread and self._thread.is_alive() and not self._stop_flag)

    def get_current_piece_time(self) -> float:
        if self.is_playing():
            return max(0.0, (time.perf_counter() - self._run_start_t) * self.speed_ratio)
        return self.paused_at_sec

    def start_playback(self, events, speed_ratio: float = 1.0, start_offset: float = 0.0):
        self.stop_playback(reset_pause=True)
        if not events:
            return
        self.speed_ratio = max(0.1, float(speed_ratio))
        self.paused_at_sec = max(0.0, float(start_offset))
        self.is_paused = False
        self._stop_flag = False
        self._pause_requested = False
        sorted_ev = sorted(
            copy.deepcopy(events),
            key=lambda x: (x["time"], 0 if x["type"] == "note_off" else (1 if x["type"] == "cc" else 2))
        )
        self._cached_events = sorted_ev
        self._thread = threading.Thread(
            target=self._run, args=(sorted_ev, self.speed_ratio, self.paused_at_sec), daemon=True
        )
        self._thread.start()

    def pause_playback(self) -> float:
        if self.is_playing():
            self.paused_at_sec = self.get_current_piece_time()
            self.is_paused = True
            self._pause_requested = True
            self._stop_flag = True
            if self._thread and self._thread.is_alive():
                self._thread.join(timeout=0.025)
            self._thread = None
        return self.paused_at_sec

    def resume_playback(self, speed_ratio: float = None) -> float:
        if not self._cached_events:
            return 0.0
        ratio = speed_ratio if speed_ratio is not None else self.speed_ratio
        offset = self.paused_at_sec
        self.start_playback(self._cached_events, speed_ratio=ratio, start_offset=offset)
        return offset

    def stop_playback(self, reset_pause: bool = True):
        self._pause_requested = False
        self._stop_flag = True
        if reset_pause:
            self.is_paused = False
            self.paused_at_sec = 0.0
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=0.025)
        self._thread = None

    def _run(self, events, speed_ratio: float, start_offset: float = 0.0):
        start_t = time.perf_counter() - (start_offset / speed_ratio)
        self._run_start_t = start_t
        n_ev = len(events)
        idx = 0
        last_cc_before_offset = {}
        while idx < n_ev and events[idx]["time"] < start_offset - 0.005:
            if events[idx]["type"] == "cc":
                last_cc_before_offset[events[idx]["cc"]] = events[idx]["val"]
            idx += 1
        for cc_num, cc_val in last_cc_before_offset.items():
            if not self._stop_flag:
                self.cc_event.emit(cc_num, cc_val)
        while idx < n_ev and events[idx]["type"] == "note_off" and abs(events[idx]["time"] - start_offset) <= 0.01:
            idx += 1

        while idx < n_ev and not self._stop_flag:
            target_t = events[idx]["time"] / speed_ratio
            while not self._stop_flag:
                rem = target_t - (time.perf_counter() - start_t)
                if rem <= 0.0004:
                    break
                time.sleep(min(0.0025, rem * 0.8))
            if self._stop_flag:
                return
            now_elapsed = time.perf_counter() - start_t
            while idx < n_ev and not self._stop_flag and (events[idx]["time"] / speed_ratio) <= now_elapsed + 0.0015:
                ev = events[idx]
                etype = ev["type"]
                if etype == "note_on":
                    self.note_event.emit(ev["note"], True, ev["vel"])
                elif etype == "note_off":
                    self.note_event.emit(ev["note"], False, 0)
                elif etype == "cc":
                    self.cc_event.emit(ev["cc"], ev["val"])
                idx += 1
        if not self._stop_flag and not self._pause_requested:
            self.is_paused = False
            self.paused_at_sec = 0.0
            self.playback_finished.emit()



class PieceLoaderThread(QThread):
    """MusicXML, MXL ve MIDI dosyalarını arayüzü dondurmadan arka planda çözümleyen iş parçacığı."""
    piece_ready = pyqtSignal(dict)
    piece_error = pyqtSignal(str)

    def __init__(self, filepath: str, quantize_ms: int = 45):
        super().__init__()
        self.filepath = filepath
        self.quantize_ms = quantize_ms
        self._is_cancelled = False

    def cancel(self):
        self._is_cancelled = True

    def run(self):
        try:
            parsed = PieceStepParser.parse_file(self.filepath, quantize_ms=self.quantize_ms)
            if self._is_cancelled:
                return
            parsed["filepath"] = self.filepath
            self.piece_ready.emit(parsed)
        except Exception as e:
            if not self._is_cancelled:
                self.piece_error.emit(str(e))


class AsyncLoadingOverlay(QWidget):
    """
    MusicXML, MXL ve MIDI dosyaları arka planda çözümlenirken
    kullanıcıya gösterilen modern, donmayan yükleme ekranı.
    """
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        
        main_vl = QVBoxLayout(self)
        main_vl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        card = QFrame()
        card.setStyleSheet("""
            QFrame {
                background-color: #1a1a24;
                border: 2px solid #48cae4;
                border-radius: 12px;
            }
        """)
        card.setMinimumSize(420, 165)
        card_vl = QVBoxLayout(card)
        card_vl.setContentsMargins(26, 22, 26, 22)
        card_vl.setSpacing(10)
        card_vl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.lbl_title = QLabel("⏳ Müzik Notasyonu Çözümleniyor...")
        self.lbl_title.setFont(QFont("Sans", 12, QFont.Weight.Bold))
        self.lbl_title.setStyleSheet("color: #48cae4; border: none; background: transparent;")
        self.lbl_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_vl.addWidget(self.lbl_title)
        
        self.pbar = QProgressBar()
        self.pbar.setRange(0, 0)
        self.pbar.setFixedHeight(8)
        self.pbar.setTextVisible(False)
        self.pbar.setStyleSheet("""
            QProgressBar {
                background-color: #121218;
                border: 1px solid #3a3a4c;
                border-radius: 4px;
            }
            QProgressBar::chunk {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0077b6, stop:0.5 #48cae4, stop:1 #06d6a0);
                border-radius: 4px;
            }
        """)
        card_vl.addWidget(self.pbar)
        
        self.lbl_subtitle = QLabel("Ölçüler, armoni ve notalar arka planda işleniyor...")
        self.lbl_subtitle.setFont(QFont("Sans", 8))
        self.lbl_subtitle.setStyleSheet("color: #b0b0c4; border: none; background: transparent;")
        self.lbl_subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        card_vl.addWidget(self.lbl_subtitle)
        
        main_vl.addWidget(card)
        self.hide()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(14, 14, 20, 195))

    def show_loading(self, title: str = "⏳ Notasyon Çözümleniyor...", subtitle: str = "Lütfen bekleyin, müzik verileri işleniyor..."):
        self.lbl_title.setText(title)
        self.lbl_subtitle.setText(subtitle)
        if self.parentWidget():
            self.setGeometry(0, 0, self.parentWidget().width(), self.parentWidget().height())
            self.raise_()
        self.show()
        QApplication.processEvents()

    def hide_loading(self):
        self.hide()


class StudioStartupSplashScreen(QWidget):
    """
    Modern, profesyonel piyano stüdyosu açılış yükleme ekranı.
    DSP, ses motoru ve arayüz başlatılırken kullanıcıya görsel durum sunar.
    """
    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.FramelessWindowHint |
            Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFixedSize(560, 310)

        screen = QApplication.primaryScreen()
        if screen:
            geom = screen.geometry()
            self.move((geom.width() - 560) // 2, (geom.height() - 310) // 2)

        main_vl = QVBoxLayout(self)
        main_vl.setContentsMargins(10, 10, 10, 10)

        card = QFrame(self)
        card.setObjectName("splashCard")
        card.setStyleSheet("""
            #splashCard {
                background-color: #151520;
                border: 2px solid #00b4d8;
                border-radius: 14px;
            }
        """)
        card_vl = QVBoxLayout(card)
        card_vl.setContentsMargins(34, 30, 34, 28)
        card_vl.setSpacing(10)

        lbl_brand = QLabel("🎹 PIANO STUDIO PRO")
        lbl_brand.setFont(QFont("Sans", 15, QFont.Weight.Bold))
        lbl_brand.setStyleSheet("color: #48cae4; letter-spacing: 1.5px;")
        card_vl.addWidget(lbl_brand)

        lbl_sub = QLabel("Fiziksel Akustik Modelleme & Gerçek Zamanlı Müzik Çalışma İstasyonu")
        lbl_sub.setFont(QFont("Sans", 9))
        lbl_sub.setStyleSheet("color: #90e0ef;")
        card_vl.addWidget(lbl_sub)
        card_vl.addSpacing(12)

        self.pbar = QProgressBar()
        self.pbar.setRange(0, 100)
        self.pbar.setValue(10)
        self.pbar.setFixedHeight(10)
        self.pbar.setTextVisible(False)
        self.pbar.setStyleSheet("""
            QProgressBar {
                background-color: #0d0d14;
                border: 1px solid #333348;
                border-radius: 5px;
            }
            QProgressBar::chunk {
                background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0077b6, stop:0.5 #48cae4, stop:1 #06d6a0);
                border-radius: 5px;
            }
        """)
        card_vl.addWidget(self.pbar)

        self.lbl_status = QLabel("⚡ Motor ve ses filtreleri başlatılıyor... (%10)")
        self.lbl_status.setFont(QFont("Sans", 9))
        self.lbl_status.setStyleSheet("color: #b8b8cc; font-weight: bold;")
        card_vl.addWidget(self.lbl_status)
        card_vl.addStretch()

        main_vl.addWidget(card)

    def set_progress(self, val: int, message: str = ""):
        self.pbar.setValue(int(val))
        if message:
            self.lbl_status.setText(f"{message} (%{int(val)})")
        QApplication.processEvents()

    def finish(self, win):
        def _close_splash():
            try:
                self.close()
                if win:
                    win.raise_()
                    win.activateWindow()
            except Exception:
                pass
        # Ana pencere ekranda ilk karesini çizene kadar splash'i açık tut, pürüzsüz geçiş yap
        QTimer.singleShot(120, _close_splash)

class DockableSlidePanel(QObject):
    """
    Hem normal modda isteğe bağlı gizleme/sabitleme hem de tam ekran modunda
    kenar fare yaklaşımıyla kayarak açılma ve sabitleme sağlayan hibrit panel kontrolcüsü.
    Sabitlendiğinde çalışma alanını yeniden boyutlandırır, serbestken overlay olarak kayar.
    """
    def __init__(self, target_widget, dock_container, dock_type, dock_index, overlay_parent, orientation, pin_button, initial_pinned=True, hide_pin_in_normal_mode=True):
        super().__init__()
        self.target_widget = target_widget
        self.dock_container = dock_container
        self.dock_type = dock_type
        self.dock_index = dock_index
        self.overlay_parent = overlay_parent
        self.orientation = orientation
        self.pin_button = pin_button
        self.is_pinned = initial_pinned
        self.is_open = False
        self.in_fullscreen = False
        self.hide_pin_in_normal_mode = hide_pin_in_normal_mode

        self.overlay_frame = QFrame(overlay_parent)
        self.overlay_frame.setStyleSheet("""
            QFrame {
                background-color: rgba(20, 20, 28, 0.98);
                border: 2px solid #48cae4;
                border-radius: 8px;
            }
        """)
        self.overlay_vl = QVBoxLayout(self.overlay_frame)
        self.overlay_vl.setContentsMargins(6, 6, 6, 6)
        self.overlay_vl.setSpacing(4)
        self.overlay_frame.hide()

        self.anim = QPropertyAnimation(self.overlay_frame, b"pos")
        self.anim.setDuration(170)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.setInterval(320)
        self.hide_timer.timeout.connect(self.slide_out)
        self.on_pin_changed = None

        self.pin_button.clicked.connect(self.toggle_pinned)

        if not self.is_pinned:
            self.set_pinned(False)
        else:
            self.set_pinned(True)

    def toggle_pinned(self):
        self.set_pinned(not self.is_pinned)

    def set_pinned(self, pinned: bool):
        self.is_pinned = pinned
        self.hide_timer.stop()
        self.anim.stop()
        if pinned:
            self.overlay_frame.hide()
            self.is_open = False
            if self.dock_type == "splitter":
                self.dock_container.insertWidget(self.dock_index, self.target_widget)
                target_w = 310
                if hasattr(self.target_widget, "minimumWidth"):
                    target_w = max(target_w, self.target_widget.minimumWidth())
                if hasattr(self.target_widget, "maximumWidth") and self.target_widget.maximumWidth() < 2000:
                    target_w = min(target_w, self.target_widget.maximumWidth())
                tot_w = max(1000, sum(self.dock_container.sizes()) or self.dock_container.width())
                rem_w = max(200, tot_w - target_w)
                if self.dock_index == 0:
                    self.dock_container.setSizes([target_w, rem_w])
                else:
                    self.dock_container.setSizes([rem_w, target_w])
            elif self.dock_type == "layout":
                self.dock_container.insertWidget(self.dock_index, self.target_widget)
            self.target_widget.setVisible(True)
            txt = "▲ Gizle" if self.orientation == "top" else "◀ Gizle"
            self.pin_button.setText("🔓 Serbest Bırak" if self.in_fullscreen else txt)
            if not self.in_fullscreen and self.hide_pin_in_normal_mode:
                self.pin_button.setVisible(False)
            else:
                self.pin_button.setVisible(True)
        else:
            self.overlay_vl.addWidget(self.target_widget)
            self.target_widget.setVisible(True)
            self.overlay_frame.hide()
            self.is_open = False
            self.pin_button.setText("📌 Sabitle")
            self.pin_button.setVisible(True)

        if not self.in_fullscreen and callable(self.on_pin_changed):
            try:
                self.on_pin_changed(pinned)
            except Exception:
                pass

    def slide_in(self):
        if self.is_pinned or self.is_open:
            return
        self.hide_timer.stop()
        self.is_open = True
        self.overlay_frame.show()
        self.overlay_frame.raise_()
        p = self.overlay_parent
        if self.orientation == "left":
            w = max(260, min(420, self.target_widget.sizeHint().width()))
            h = p.height()
            self.overlay_frame.resize(w, h)
            self.anim.stop()
            self.anim.setStartValue(QPoint(-w, 0))
            self.anim.setEndValue(QPoint(0, 0))
            self.anim.start()
        elif self.orientation == "top":
            w = p.width()
            h = max(42, self.target_widget.sizeHint().height() + 10)
            self.overlay_frame.resize(w, h)
            self.anim.stop()
            self.anim.setStartValue(QPoint(0, -h))
            self.anim.setEndValue(QPoint(0, 0))
            self.anim.start()

    def slide_out(self):
        if self.is_pinned or not self.is_open:
            return
        if QApplication.activePopupWidget() is not None:
            return
        self.hide_timer.stop()
        self.is_open = False
        p = self.overlay_parent
        w = self.overlay_frame.width()
        h = self.overlay_frame.height()
        self.anim.stop()
        if self.orientation == "left":
            self.anim.setStartValue(self.overlay_frame.pos())
            self.anim.setEndValue(QPoint(-w, 0))
        elif self.orientation == "top":
            self.anim.setStartValue(self.overlay_frame.pos())
            self.anim.setEndValue(QPoint(0, -h))
        self.anim.finished.connect(self._on_anim_finished)
        self.anim.start()

    def _on_anim_finished(self):
        try:
            self.anim.finished.disconnect(self._on_anim_finished)
        except Exception:
            pass
        if not self.is_open and not self.is_pinned:
            self.overlay_frame.hide()

    def start_hide_timer(self):
        if QApplication.activePopupWidget() is not None:
            return
        if self.is_open and not self.hide_timer.isActive():
            self.hide_timer.start()

    def cancel_hide_timer(self):
        if self.hide_timer.isActive():
            self.hide_timer.stop()


class PieceStepParser:
    """music21 tabanlı MusicXML (.xml/.musicxml/.mxl) ve MIDI (.mid) Adım Kuyruğu, Pedal ve Notasyon Çözümleyicisi."""
    CC_TO_PEDAL = {64: "sustain", 66: "sostenuto", 67: "soft"}
    PEDAL_TO_CC = {"sustain": 64, "sostenuto": 66, "soft": 67}
    MIDI_PC_TO_STEP_ALTER = {
        0: ('C', 0), 1: ('C', 1), 2: ('D', 0), 3: ('D', 1),
        4: ('E', 0), 5: ('F', 0), 6: ('F', 1), 7: ('G', 0),
        8: ('G', 1), 9: ('A', 0), 10: ('A', 1), 11: ('B', 0)
    }
    DYN_VEL_MAP = {
        'pppp': 22, 'ppp': 34, 'pp': 48, 'p': 62, 'mp': 76,
        'mf': 88, 'f': 102, 'ff': 114, 'fff': 123, 'ffff': 127,
        'sf': 112, 'sfz': 116, 'sffz': 122, 'fp': 96, 'rfz': 110
    }
    MIDI_WARN_TEXT = (
        "⚠️ MIDI Kaydı Uyarısı: MIDI dosyaları doğrudan sağ/sol el (staff) ayrımı barındırmaz ve "
        "insan çalımındaki milisaniyelik farklar nedeniyle akorları %100 kesinlikle ayırt edemeyebilir "
        "(45 ms kuantizasyon penceresi ve İz / Kanal / Orta Do [C4] ayrımı uygulanmaktadır). "
        "Kesin el ayrımı ve orijinal nota kağıdı dizgisi için MusicXML (.xml / .mxl) önerilir."
    )

    @classmethod
    def _get_cache_path(cls, filepath: str, quantize_ms: int = 45) -> str:
        try:
            cache_dir = os.path.join(CONFIG_DIR, "cache", "parsed_pieces")
            os.makedirs(cache_dir, exist_ok=True)
            stat = os.stat(filepath)
            cache_key = hashlib.md5(f"{os.path.abspath(filepath)}:{stat.st_mtime}:{stat.st_size}:{quantize_ms}".encode("utf-8")).hexdigest()
            return os.path.join(cache_dir, f"{cache_key}.pkl")
        except Exception:
            return None

    @classmethod
    def parse_file(cls, filepath: str, quantize_ms: int = 45) -> dict:
        if not filepath or not os.path.exists(filepath):
            raise FileNotFoundError(f"Dosya bulunamadı: {filepath}")

        # Hızlı Disk Önbelleği: Daha önce çözümlenmiş parçayı 5 milisaniyede yükle (music21 CPU/GIL kilitlenmesini önler)
        cache_path = cls._get_cache_path(filepath, quantize_ms)
        if cache_path and os.path.exists(cache_path):
            try:
                with open(cache_path, "rb") as f:
                    cached_data = pickle.load(f)
                if isinstance(cached_data, dict) and "steps" in cached_data and "events" in cached_data:
                    return cached_data
            except Exception:
                pass

        ext = os.path.splitext(filepath)[1].lower()
        if ext in (".xml", ".musicxml", ".mxl"):
            res = cls.parse_musicxml(filepath)
        elif ext in (".mid", ".midi"):
            res = cls.parse_midi(filepath, quantize_sec=quantize_ms / 1000.0)
        else:
            raise ValueError(f"Desteklenmeyen dosya formatı: {ext}")

        if cache_path and res:
            try:
                with open(cache_path, "wb") as f:
                    pickle.dump(res, f, protocol=pickle.HIGHEST_PROTOCOL)
            except Exception:
                pass

        return res

    @classmethod
    def _strip_ns(cls, tag: str) -> str:
        return tag.split('}', 1)[1] if '}' in tag else tag

    @classmethod
    def read_raw_musicxml_string(cls, filepath: str) -> str:
        if filepath.lower().endswith(".mxl"):
            with zipfile.ZipFile(filepath, 'r') as zf:
                xml_target = None
                if "META-INF/container.xml" in zf.namelist():
                    c_root = ET.fromstring(zf.read("META-INF/container.xml"))
                    for elem in c_root.iter():
                        if cls._strip_ns(elem.tag) == "rootfile" and elem.attrib.get("full-path"):
                            xml_target = elem.attrib["full-path"]
                            break
                if not xml_target:
                    candidates = [n for n in zf.namelist() if n.lower().endswith((".xml", ".musicxml")) and not n.startswith("META-INF")]
                    if candidates:
                        xml_target = candidates[0]
                if not xml_target:
                    raise ValueError("MXL paketi içinde geçerli bir XML nota dosyası bulunamadı.")
                return zf.read(xml_target).decode("utf-8", errors="replace")
        with open(filepath, "r", encoding="utf-8", errors="replace") as f:
            return f.read()

    @classmethod
    def _div_to_xml_type_and_dot(cls, div_val: int):
        mapping = {
            1: ("16th", False),
            2: ("eighth", False),
            3: ("eighth", True),
            4: ("quarter", False),
            6: ("quarter", True),
            8: ("half", False),
            12: ("half", True),
            16: ("whole", False),
        }
        if div_val in mapping:
            return div_val, mapping[div_val][0], mapping[div_val][1]
        best_d = min(mapping.keys(), key=lambda k: abs(k - div_val))
        return best_d, mapping[best_d][0], mapping[best_d][1]

    @classmethod
    def steps_to_musicxml(cls, title: str, steps: list) -> str:
        """MIDI dosyaları ve Gam/Akor egzersizleri için gerçek ritim/süre destekli çift porteli MusicXML üretir."""
        esc_title = html_lib.escape(str(title or "Egzersiz"))
        lines = [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<!DOCTYPE score-partwise PUBLIC "-//Recordare//DTD MusicXML 3.1 Partwise//EN" "http://www.musicxml.org/dtds/partwise.dtd">',
            '<score-partwise version="3.1">',
            f'  <work><work-title>{esc_title}</work-title></work>',
            '  <part-list><score-part id="P1"><part-name>Piano</part-name></score-part></part-list>',
            '  <part id="P1">'
        ]
        if not steps:
            lines.append('    <measure number="1"><attributes><divisions>4</divisions><key><fifths>0</fifths></key><time><beats>4</beats><beat-unit>4</beat-unit></time><staves>2</staves><clef number="1"><sign>G</sign><line>2</line></clef><clef number="2"><sign>F</sign><line>4</line></clef></attributes><note><rest/><duration>16</duration><voice>1</voice><type>whole</type><staff>1</staff></note></measure>')
            lines.extend(['  </part>', '</score-partwise>'])
            return "\n".join(lines)

        has_real_ql = any(st.get("ql") is not None for st in steps) and len(steps) > 1
        measures = []
        curr_m = []
        curr_m_divs = 0
        cum_divs = 0

        for idx, st in enumerate(steps):
            if has_real_ql:
                curr_q = float(st.get("ql", idx))
                if idx + 1 < len(steps):
                    next_q = float(steps[idx + 1].get("ql", curr_q + 1.0))
                    raw_dql = max(0.25, min(4.0, next_q - curr_q))
                else:
                    max_dur_s = max(st.get("durs", {}).values(), default=0.5)
                    raw_dql = max(0.25, min(4.0, max_dur_s * 2.0))
                raw_divs = int(round(raw_dql * 4.0))
            else:
                raw_divs = 4

            rem_in_measure = 16 - curr_m_divs
            if raw_divs > rem_in_measure:
                raw_divs = rem_in_measure
            div_val, n_type, is_dotted = cls._div_to_xml_type_and_dot(max(1, raw_divs))
            if div_val > rem_in_measure:
                div_val, n_type, is_dotted = cls._div_to_xml_type_and_dot(max(1, rem_in_measure))

            st["ql"] = round(cum_divs / 4.0, 4)
            curr_m.append((st, div_val, n_type, is_dotted))
            curr_m_divs += div_val
            cum_divs += div_val

            if curr_m_divs >= 16:
                measures.append((curr_m, curr_m_divs))
                curr_m = []
                curr_m_divs = 0

        if curr_m:
            measures.append((curr_m, curr_m_divs))

        for m_idx, (m_items, total_m_divs) in enumerate(measures):
            lines.append(f'    <measure number="{m_idx + 1}">')
            if m_idx == 0:
                lines.append(
                    '      <attributes><divisions>4</divisions><key><fifths>0</fifths></key>'
                    '<time><beats>4</beats><beat-unit>4</beat-unit></time><staves>2</staves>'
                    '<clef number="1"><sign>G</sign><line>2</line></clef>'
                    '<clef number="2"><sign>F</sign><line>4</line></clef></attributes>'
                )
            for st, div_val, n_type, is_dotted in m_items:
                dot_tag = "<dot/>" if is_dotted else ""
                rh_notes = sorted(st.get("rh") or [n for n in st.get("all", []) if n >= 60])
                if rh_notes:
                    for idx_n, m_val in enumerate(rh_notes):
                        step_c, alter_v = cls.MIDI_PC_TO_STEP_ALTER[m_val % 12]
                        oct_v = (m_val // 12) - 1
                        chord_tag = "<chord/>" if idx_n > 0 else ""
                        alter_tag = f"<alter>{alter_v}</alter>" if alter_v != 0 else ""
                        lines.append(
                            f'      <note>{chord_tag}<pitch><step>{step_c}</step>{alter_tag}<octave>{oct_v}</octave></pitch>'
                            f'<duration>{div_val}</duration><voice>1</voice><type>{n_type}</type>{dot_tag}<staff>1</staff></note>'
                        )
                else:
                    lines.append(f'      <note><rest/><duration>{div_val}</duration><voice>1</voice><type>{n_type}</type>{dot_tag}<staff>1</staff></note>')

            lines.append(f'      <backup><duration>{total_m_divs}</duration></backup>')

            for st, div_val, n_type, is_dotted in m_items:
                dot_tag = "<dot/>" if is_dotted else ""
                lh_notes = sorted(st.get("lh") or [n for n in st.get("all", []) if n < 60])
                if lh_notes:
                    for idx_n, m_val in enumerate(lh_notes):
                        step_c, alter_v = cls.MIDI_PC_TO_STEP_ALTER[m_val % 12]
                        oct_v = (m_val // 12) - 1
                        chord_tag = "<chord/>" if idx_n > 0 else ""
                        alter_tag = f"<alter>{alter_v}</alter>" if alter_v != 0 else ""
                        lines.append(
                            f'      <note>{chord_tag}<pitch><step>{step_c}</step>{alter_tag}<octave>{oct_v}</octave></pitch>'
                            f'<duration>{div_val}</duration><voice>2</voice><type>{n_type}</type>{dot_tag}<staff>2</staff></note>'
                        )
                else:
                    lines.append(f'      <note><rest/><duration>{div_val}</duration><voice>2</voice><type>{n_type}</type>{dot_tag}<staff>2</staff></note>')

            lines.append('    </measure>')
        lines.extend(['  </part>', '</score-partwise>'])
        return "\n".join(lines)

    @classmethod
    def extract_pedal_spans_from_events(cls, events: list, total_dur: float = None) -> list:
        if total_dur is None:
            total_dur = max((e["time"] for e in events), default=1.0) + 0.5
        active_cc = {}
        spans = []
        for ev in sorted(events, key=lambda x: x["time"]):
            if ev.get("type") != "cc":
                continue
            cc = ev.get("cc")
            if cc not in cls.CC_TO_PEDAL:
                continue
            val = int(ev.get("val", 0))
            t = float(ev.get("time", 0.0))
            p_name = cls.CC_TO_PEDAL[cc]
            is_down = (val >= 10)
            if is_down:
                if cc not in active_cc:
                    active_cc[cc] = (t, val)
            else:
                if cc in active_cc:
                    st_t, st_val = active_cc.pop(cc)
                    dur = max(0.06, t - st_t)
                    spans.append({
                        "pedal": p_name, "cc": cc,
                        "start": round(st_t, 4), "end": round(st_t + dur, 4),
                        "dur": round(dur, 4), "val": st_val
                    })
        for cc, (st_t, st_val) in active_cc.items():
            dur = max(0.15, total_dur - st_t)
            spans.append({
                "pedal": cls.CC_TO_PEDAL[cc], "cc": cc,
                "start": round(st_t, 4), "end": round(st_t + dur, 4),
                "dur": round(dur, 4), "val": st_val
            })
        spans.sort(key=lambda x: x["start"])
        return spans

    @classmethod
    def _extract_xml_pedal_cc_with_m21_map(cls, root_el, measure_ql_map: dict, ql_to_sec_fn) -> list:
        cc_events = []
        try:
            parts = [el for el in root_el if cls._strip_ns(el.tag) == "part"] or [root_el]
            for part in parts:
                divisions = 1.0
                m_idx = 0
                for measure in part:
                    if cls._strip_ns(measure.tag) != "measure":
                        continue
                    m_start_ql = measure_ql_map.get(m_idx, 0.0)
                    curr_div = 0.0
                    for elem in measure:
                        etag = cls._strip_ns(elem.tag)
                        if etag == "attributes":
                            for child in elem:
                                if cls._strip_ns(child.tag) == "divisions" and child.text:
                                    try:
                                        divisions = max(1.0, float(child.text.strip()))
                                    except ValueError:
                                        pass
                        elif etag == "backup":
                            dur_el = next((c for c in elem if cls._strip_ns(c.tag) == "duration"), None)
                            if dur_el is not None and dur_el.text:
                                try:
                                    curr_div = max(0.0, curr_div - float(dur_el.text.strip()))
                                except ValueError:
                                    pass
                        elif etag == "forward":
                            dur_el = next((c for c in elem if cls._strip_ns(c.tag) == "duration"), None)
                            if dur_el is not None and dur_el.text:
                                try:
                                    curr_div += float(dur_el.text.strip())
                                except ValueError:
                                    pass
                        elif etag == "note":
                            is_grace = any(cls._strip_ns(c.tag) == "grace" for c in elem)
                            is_chord = any(cls._strip_ns(c.tag) == "chord" for c in elem)
                            if not is_grace and not is_chord:
                                dur_el = next((c for c in elem if cls._strip_ns(c.tag) == "duration"), None)
                                if dur_el is not None and dur_el.text:
                                    try:
                                        curr_div += float(dur_el.text.strip())
                                    except ValueError:
                                        pass
                        elif etag == "direction":
                            offset_div = 0.0
                            for child in elem:
                                if cls._strip_ns(child.tag) == "offset" and child.text:
                                    try:
                                        offset_div = float(child.text.strip())
                                    except ValueError:
                                        pass
                            dir_ql = max(0.0, m_start_ql + ((curr_div + offset_div) / divisions))
                            dir_sec = ql_to_sec_fn(dir_ql)
                            for sub in elem.iter():
                                stag = cls._strip_ns(sub.tag)
                                if stag == "pedal":
                                    ptype = sub.attrib.get("type", "start").strip().lower()
                                    if ptype == "start":
                                        cc_events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 64, "val": 127})
                                    elif ptype == "sostenuto":
                                        cc_events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 66, "val": 127})
                                    elif ptype in ("change", "continue"):
                                        cc_events.append({"time": round(max(0.0, dir_sec - 0.008), 4), "type": "cc", "cc": 64, "val": 0})
                                        cc_events.append({"time": round(dir_sec + 0.012, 4), "type": "cc", "cc": 64, "val": 127})
                                    elif ptype in ("stop", "discontinue"):
                                        cc_events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 64, "val": 0})
                                elif stag == "words" and sub.text:
                                    wtxt = sub.text.strip().lower()
                                    if wtxt in ("ped", "ped.", "con ped.", "sustain"):
                                        cc_events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 64, "val": 127})
                                    elif wtxt in ("*", "senza ped.", "senza ped"):
                                        cc_events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 64, "val": 0})
                                    elif "una corda" in wtxt:
                                        cc_events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 67, "val": 100})
                                    elif "tre corde" in wtxt or "tutte le corde" in wtxt:
                                        cc_events.append({"time": round(dir_sec, 4), "type": "cc", "cc": 67, "val": 0})
                    m_idx += 1
        except Exception as e:
            logger.warn(f"XML Pedal tarama uyarısı: {e}")
        return cc_events

    @classmethod
    def parse_musicxml(cls, filepath: str) -> dict:
        import music21

        raw_xml_str = cls.read_raw_musicxml_string(filepath)
        score = music21.converter.parse(filepath)
        try:
            score = score.toSoundingPitch()
        except Exception:
            pass

        flat_score = score.flatten()

        segments = []
        try:
            bounds = flat_score.metronomeMarkBoundaries()
            curr_sec = 0.0
            for st_ql, end_ql, mm in bounds:
                q_bpm = None
                if mm is not None:
                    try:
                        q_bpm = mm.getQuarterBPM()
                    except Exception:
                        q_bpm = None
                    if not q_bpm and getattr(mm, "number", None):
                        try:
                            q_bpm = float(mm.number)
                        except Exception:
                            q_bpm = None
                q_bpm = max(20.0, float(q_bpm)) if q_bpm else 120.0
                spq = 60.0 / q_bpm
                segments.append((float(st_ql), float(end_ql), curr_sec, spq))
                curr_sec += max(0.0, float(end_ql) - float(st_ql)) * spq
        except Exception:
            pass

        if not segments:
            segments.append((0.0, 999999.0, 0.0, 0.5))

        def ql_to_sec(ql_val: float) -> float:
            q = max(0.0, float(ql_val))
            for st_q, end_q, st_s, spq in segments:
                if st_q <= q <= end_q:
                    return st_s + (q - st_q) * spq
            last_st_q, _, last_st_s, last_spq = segments[-1]
            return last_st_s + (q - last_st_q) * last_spq

        dyn_points = []
        for dyn in flat_score.getElementsByClass(music21.dynamics.Dynamic):
            d_val = (dyn.value or "").strip().lower()
            if d_val in cls.DYN_VEL_MAP:
                vel = cls.DYN_VEL_MAP[d_val]
            elif dyn.volumeScalar is not None:
                vel = int(round(max(0.15, min(1.0, float(dyn.volumeScalar))) * 120))
            else:
                vel = 84
            dyn_points.append((float(dyn.offset), vel))
        dyn_points.sort(key=lambda x: x[0])

        def get_dyn_vel_at(ql_val: float) -> int:
            v = 84
            for d_ql, d_vel in dyn_points:
                if d_ql <= ql_val + 0.01:
                    v = d_vel
                else:
                    break
            return v

        measure_ql_map = {}
        part_staves = list(score.getElementsByClass(music21.stream.PartStaff)) if hasattr(music21.stream, "PartStaff") else []
        if len(part_staves) >= 2:
            parts_list = part_staves
        else:
            parts_list = list(score.parts) if hasattr(score, "parts") and len(score.parts) > 0 else [score]
        for m_idx, m_obj in enumerate(parts_list[0].getElementsByClass(music21.stream.Measure)):
            measure_ql_map[m_idx] = float(m_obj.offset)

        raw_notes = []  # (onset_sec, dur_sec, midi_note, staff_id, vel, ql_start)
        for part_idx, part in enumerate(parts_list):
            default_staff_id = 1 if part_idx == 0 else 2
            try:
                p_stripped = part.stripTies(inPlace=False)
            except Exception:
                p_stripped = part
            p_flat = p_stripped.flatten()

            grace_cluster_idx = 0
            last_grace_ql = -1.0

            for el in p_flat.notes:
                ql_start = float(el.offset)
                ql_dur = float(el.duration.quarterLength)
                is_grace = bool(el.duration.isGrace)

                if is_grace:
                    if abs(ql_start - last_grace_ql) < 0.001:
                        grace_cluster_idx += 1
                    else:
                        grace_cluster_idx = 0
                        last_grace_ql = ql_start
                    anchor_sec = ql_to_sec(ql_start)
                    onset_sec = max(0.0, anchor_sec - 0.045 + (grace_cluster_idx * 0.022))
                    dur_sec = 0.045
                else:
                    if ql_dur <= 0.0:
                        continue
                    onset_sec = ql_to_sec(ql_start)
                    end_sec = ql_to_sec(ql_start + ql_dur)
                    dur_sec = max(0.025, end_sec - onset_sec)

                el_staff = getattr(el, "staffNumber", None)
                staff_id = int(el_staff) if el_staff in (1, 2) else default_staff_id
                base_vel = get_dyn_vel_at(ql_start)
                if getattr(el, "volume", None) and el.volume.velocity is not None:
                    base_vel = int(el.volume.velocity)
                else:
                    if getattr(el, "articulations", None):
                        for art in el.articulations:
                            aname = art.classes[0].lower() if art.classes else ""
                            if "strongaccent" in aname:
                                base_vel = min(127, base_vel + 16)
                            elif "accent" in aname:
                                base_vel = min(127, base_vel + 10)
                            elif "staccato" in aname and not is_grace:
                                dur_sec = max(0.025, dur_sec * 0.55)
                            elif "fingering" in aname and getattr(art, "fingerNumber", None):
                                try:
                                    f_int = int(art.fingerNumber)
                                    if 1 <= f_int <= 5:
                                        if not hasattr(cls, "_temp_xml_fingers"):
                                            cls._temp_xml_fingers = {}
                                        if el.isNote:
                                            cls._temp_xml_fingers[(round(onset_sec, 3), int(el.pitch.midi))] = f_int
                                except Exception:
                                    pass
                    if staff_id == 2:
                        base_vel = max(20, base_vel - 4)

                if el.isChord:
                    for n_in_chord in el.notes:
                        m_num = int(n_in_chord.pitch.midi)
                        if 21 <= m_num <= 108:
                            v_n = int(n_in_chord.volume.velocity) if (getattr(n_in_chord, "volume", None) and n_in_chord.volume.velocity is not None) else base_vel
                            raw_notes.append((round(onset_sec, 4), round(dur_sec, 4), m_num, staff_id, max(1, min(127, v_n)), round(ql_start, 4)))
                elif el.isNote:
                    m_num = int(el.pitch.midi)
                    if 21 <= m_num <= 108:
                        raw_notes.append((round(onset_sec, 4), round(dur_sec, 4), m_num, staff_id, max(1, min(127, base_vel)), round(ql_start, 4)))

        cc_events = []
        try:
            root_el = ET.fromstring(raw_xml_str.encode("utf-8"))
            cc_events = cls._extract_xml_pedal_cc_with_m21_map(root_el, measure_ql_map, ql_to_sec)
        except Exception:
            pass

        return cls._build_steps_and_events(
            os.path.basename(filepath), raw_notes, cc_events,
            is_midi=False, quantize_sec=0.015, musicxml_str=raw_xml_str
        )

    @classmethod
    def _ticks_to_sec_with_map(cls, target_tick: int, tempo_map: list, tpb: int) -> float:
        sec = 0.0
        last_tick = 0
        current_tempo = 500000
        for t_tick, t_val in tempo_map:
            if target_tick <= t_tick:
                break
            sec += mido.tick2second(t_tick - last_tick, tpb, current_tempo)
            last_tick = t_tick
            current_tempo = t_val
        sec += mido.tick2second(max(0, target_tick - last_tick), tpb, current_tempo)
        return sec

    @classmethod
    def parse_midi(cls, filepath: str, quantize_sec: float = 0.045) -> dict:
        mid = mido.MidiFile(filepath)
        tpb = max(1, mid.ticks_per_beat)

        tempo_changes = []
        for tr in mid.tracks:
            abs_tick = 0
            for msg in tr:
                abs_tick += msg.time
                if msg.type == 'set_tempo':
                    tempo_changes.append((abs_tick, msg.tempo))
        tempo_changes.sort(key=lambda x: x[0])

        active_tracks = [i for i, tr in enumerate(mid.tracks) if any(m.type == 'note_on' and m.velocity > 0 for m in tr)]
        raw_notes = []
        cc_events = []

        for t_idx, tr in enumerate(mid.tracks):
            abs_tick = 0
            open_notes = {}
            t_rank = active_tracks.index(t_idx) if t_idx in active_tracks else 0
            for msg in tr:
                abs_tick += msg.time
                curr_sec = cls._ticks_to_sec_with_map(abs_tick, tempo_changes, tpb)
                curr_ql = abs_tick / float(tpb)
                if msg.is_meta:
                    continue
                ch = getattr(msg, 'channel', 0)
                if len(active_tracks) >= 2:
                    staff_id = 1 if t_rank == 0 else 2
                else:
                    staff_id = 2 if (ch == 1 or getattr(msg, 'note', 60) < 60) else 1

                if msg.type == 'note_on' and msg.velocity > 0:
                    open_notes[(msg.note, ch)] = (curr_sec, int(msg.velocity), staff_id, curr_ql)
                elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                    st, vel, stf, st_ql = open_notes.pop((msg.note, ch), (max(0.0, curr_sec - 0.25), 85, staff_id, max(0.0, curr_ql - 0.5)))
                    if 21 <= msg.note <= 108:
                        raw_notes.append((round(st, 4), max(0.03, round(curr_sec - st, 4)), msg.note, stf, vel, round(st_ql, 4)))
                elif msg.type == 'control_change':
                    cc_events.append({"time": round(curr_sec, 4), "type": "cc", "cc": msg.control, "val": msg.value})

        return cls._build_steps_and_events(
            os.path.basename(filepath), raw_notes, cc_events,
            is_midi=True, quantize_sec=quantize_sec, musicxml_str=None
        )

    @classmethod
    def _sanitize_overlapping_notes(cls, raw_notes: list) -> list:
        if not raw_notes:
            return []
        by_pitch = {}
        for item in raw_notes:
            by_pitch.setdefault(item[2], []).append(list(item))

        cleaned = []
        for note_num, n_list in by_pitch.items():
            n_list.sort(key=lambda x: x[0])
            dedup = []
            for curr in n_list:
                if dedup and abs(curr[0] - dedup[-1][0]) < 0.006:
                    if curr[1] > dedup[-1][1]:
                        dedup[-1][1] = curr[1]
                    if curr[4] > dedup[-1][4]:
                        dedup[-1][4] = curr[4]
                else:
                    dedup.append(curr)
            for i in range(len(dedup) - 1):
                onset_i, dur_i = dedup[i][0], dedup[i][1]
                next_onset = dedup[i + 1][0]
                if onset_i + dur_i > next_onset - 0.004:
                    dedup[i][1] = max(0.015, round(next_onset - onset_i - 0.004, 4))
            cleaned.extend(tuple(x) for x in dedup)

        cleaned.sort(key=lambda x: (x[0], x[2]))
        return cleaned

    @classmethod
    def _build_steps_and_events(cls, title: str, raw_notes: list, cc_events: list, is_midi: bool, quantize_sec: float, musicxml_str: str = None) -> dict:
        staves_present = {item[3] for item in raw_notes}
        if len(staves_present) <= 1 and raw_notes:
            min_n = min(item[2] for item in raw_notes)
            max_n = max(item[2] for item in raw_notes)
            split_point = 60 if (min_n < 60 <= max_n) else int((min_n + max_n) // 2)
            raw_notes = [
                (onset, dur, note, (1 if note >= split_point else 2), vel, ql)
                for (onset, dur, note, _stf, vel, ql) in raw_notes
            ]

        raw_notes = cls._sanitize_overlapping_notes(raw_notes)
        steps = []
        events = list(cc_events)

        for onset, dur, note, staff, vel, ql in raw_notes:
            vel_clamped = max(1, min(127, int(vel)))
            events.append({"time": onset, "type": "note_on", "note": note, "vel": vel_clamped, "staff": staff, "dur": dur, "ql": ql})
            events.append({"time": round(onset + dur, 4), "type": "note_off", "note": note, "vel": 0, "staff": staff, "dur": 0.0, "ql": ql})
            if steps and abs(onset - steps[-1]["time"]) <= quantize_sec:
                step = steps[-1]
            else:
                step = {"time": onset, "ql": ql, "rh": set(), "lh": set(), "all": set(), "durs": {}, "vels": {}, "pedals": {}, "pedal_vals": {}}
                steps.append(step)
            if staff == 1:
                step["rh"].add(note)
            else:
                step["lh"].add(note)
            step["all"].add(note)
            step["durs"][note] = max(step["durs"].get(note, 0.0), float(dur))
            step["vels"][note] = vel_clamped

        if not musicxml_str:
            musicxml_str = cls.steps_to_musicxml(title, steps)
            step_ql_map = {st["time"]: st["ql"] for st in steps}
            for ev in events:
                if ev.get("type") in ("note_on", "note_off") and ev["time"] in step_ql_map:
                    ev["ql"] = step_ql_map[ev["time"]]

        xml_f_map = getattr(cls, "_temp_xml_fingers", {})
        compute_smart_hand_fingerings_for_steps(steps, xml_f_map)
        cls._temp_xml_fingers = {}
        step_finger_lookup = {}
        for st in steps:
            t_k = round(float(st["time"]), 3)
            for m_n, f_n in st.get("fingers", {}).items():
                step_finger_lookup[(t_k, m_n)] = f_n
        for ev in events:
            if ev.get("type") == "note_on":
                ev["finger"] = step_finger_lookup.get((round(float(ev["time"]), 3), ev["note"]), 0)

        total_piece_dur = max((e["time"] for e in events), default=1.0)
        pedal_spans = cls.extract_pedal_spans_from_events(events, total_dur=total_piece_dur)

        for idx, step in enumerate(steps):
            st_t = step["time"]
            next_st_t = steps[idx + 1]["time"] if (idx + 1 < len(steps)) else (st_t + max(step["durs"].values(), default=0.5))
            step_window = max(0.10, next_st_t - st_t)
            for sp in pedal_spans:
                if (sp["start"] - 0.08) <= st_t <= (sp["end"] - 0.04):
                    rem_span = max(0.08, sp["end"] - st_t)
                    step["pedals"][sp["pedal"]] = min(rem_span, max(step["durs"].values(), default=step_window))
                    step["pedal_vals"][sp["pedal"]] = sp["val"]

        return {
            "title": title,
            "is_midi": is_midi,
            "warning": cls.MIDI_WARN_TEXT if is_midi else "",
            "steps": steps,
            "pedal_spans": pedal_spans,
            "musicxml_str": musicxml_str,
            "events": sorted(events, key=lambda x: (x["time"], 0 if x["type"] == "note_off" else (1 if x["type"] == "cc" else 2)))
        }


# ==============================================================================
# DİNAMİK WEB NOTASYON KAĞIDI WIDGET'I (PyQt6-WebEngine + OpenSheetMusicDisplay / VexFlow)
# ==============================================================================
class SilentWebEnginePage(QWebEnginePage):
    def javaScriptConsoleMessage(self, level, message, lineNumber, sourceID):
        pass


class VelocityCurveGraphWidget(QWidget):
    """5 Kontrol Noktalı ve 6 Segment Eğim (Slope/Kavis) Tutamaçlı İnteraktif MIDI Velocity Grafiği."""
    curve_changed = pyqtSignal()

    LEVEL_NAMES = ["En Hafif", "Hafif", "Normal", "Ağır", "En Ağır"]

    def __init__(self):
        super().__init__()
        self.setMinimumSize(280, 230)
        self.setMouseTracking(True)
        self.x_points = [15, 45, 75, 105, 127]
        self.y_points = [15, 45, 75, 105, 127]
        self.slopes = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        self.lut = np.arange(128, dtype=int)

        self.drag_mode = None  # ("node", idx) veya ("slope", seg_idx)
        self.hover_item = None
        self.last_hit = None   # (raw_vel, out_vel, timestamp)
        self._recompute_lut()

    def load_from_profile_dict(self, data: dict):
        x_raw = [int(data.get(k, d)) for k, d in zip(self.LEVEL_NAMES, [15, 45, 75, 105, 127])]
        # Monotonik güvenlik sınırları
        for i in range(5):
            low = 2 if i == 0 else (x_raw[i - 1] + 2)
            high = 127 - (4 - i) * 2
            x_raw[i] = int(np.clip(x_raw[i], low, high))
        self.x_points = x_raw

        y_raw = data.get("y_points", [15, 45, 75, 105, 127])
        if not isinstance(y_raw, list) or len(y_raw) != 5:
            y_raw = [15, 45, 75, 105, 127]
        self.y_points = [int(np.clip(v, 1, 127)) for v in y_raw]

        s_raw = data.get("slopes", [0.0] * 6)
        if not isinstance(s_raw, list) or len(s_raw) != 6:
            s_raw = [0.0] * 6
        self.slopes = [float(np.clip(v, -2.5, 2.5)) for v in s_raw]
        self._recompute_lut()
        self.update()

    def export_to_profile_dict(self, target_dict: dict):
        for i, name in enumerate(self.LEVEL_NAMES):
            target_dict[name] = int(self.x_points[i])
        target_dict["y_points"] = [int(y) for y in self.y_points]
        target_dict["slopes"] = [round(float(s), 3) for s in self.slopes]

    def set_node_x(self, level_name: str, new_x: int):
        if level_name not in self.LEVEL_NAMES:
            return
        idx = self.LEVEL_NAMES.index(level_name)
        low = 2 if idx == 0 else (self.x_points[idx - 1] + 2)
        high = 127 if idx == 4 else (self.x_points[idx + 1] - 2)
        self.x_points[idx] = int(np.clip(new_x, low, high))
        self._recompute_lut()
        self.update()

    def set_all_slopes(self, slope_val: float):
        s = float(np.clip(slope_val, -2.5, 2.5))
        self.slopes = [s] * 6
        self._recompute_lut()
        self.curve_changed.emit()
        self.update()

    def apply_preset(self, preset_name: str):
        if preset_name == "linear":
            self.x_points = [15, 45, 75, 105, 127]
            self.y_points = [15, 45, 75, 105, 127]
            self.slopes = [0.0] * 6
        elif preset_name == "soft":
            self.x_points = [15, 42, 72, 102, 127]
            self.y_points = [28, 64, 92, 114, 127]
            self.slopes = [0.65, 0.55, 0.45, 0.35, 0.25, 0.0]
        elif preset_name == "hard":
            self.x_points = [18, 48, 78, 108, 127]
            self.y_points = [10, 30, 58, 92, 127]
            self.slopes = [-0.65, -0.55, -0.45, -0.35, -0.25, 0.0]
        elif preset_name == "scurve":
            self.x_points = [18, 46, 75, 104, 127]
            self.y_points = [12, 36, 75, 112, 127]
            self.slopes = [-0.75, -0.45, 0.55, 0.75, 0.40, 0.0]
        self._recompute_lut()
        self.curve_changed.emit()
        self.update()

    def set_last_hit(self, raw_vel: int, out_vel: int):
        self.last_hit = (int(np.clip(raw_vel, 0, 127)), int(np.clip(out_vel, 0, 127)))
        self.update()

    def _get_full_anchors(self):
        xs = [0] + list(self.x_points) + [127]
        ys = [0] + list(self.y_points) + [127]
        return xs, ys

    @staticmethod
    def _eval_segment(t: float, slope: float) -> float:
        t = float(np.clip(t, 0.0, 1.0))
        if t <= 0.0 or t >= 1.0:
            return t
        gamma = 2.0 ** (-float(np.clip(slope, -2.5, 2.5)))
        return float(t ** gamma)

    def _recompute_lut(self):
        xs, ys = self._get_full_anchors()
        lut = np.zeros(128, dtype=float)
        for seg_i in range(6):
            xa, xb = xs[seg_i], xs[seg_i + 1]
            ya, yb = ys[seg_i], ys[seg_i + 1]
            s = self.slopes[seg_i]
            if xb <= xa:
                if 0 <= xa <= 127:
                    lut[xa] = yb
                continue
            for x in range(xa, xb + 1):
                t = (x - xa) / float(xb - xa)
                tc = self._eval_segment(t, s)
                lut[x] = ya + (yb - ya) * tc
        lut[0] = 0
        lut[1:] = np.clip(np.round(lut[1:]), 1, 127)
        self.lut = lut.astype(int)

    def _plot_rect(self) -> QRectF:
        m_left, m_top, m_right, m_bottom = 42.0, 22.0, 16.0, 32.0
        return QRectF(
            m_left, m_top,
            max(80.0, self.width() - m_left - m_right),
            max(80.0, self.height() - m_top - m_bottom)
        )

    def _val_to_screen(self, vx: float, vy: float, r: QRectF) -> QPointF:
        sx = r.left() + (vx / 127.0) * r.width()
        sy = r.bottom() - (vy / 127.0) * r.height()
        return QPointF(sx, sy)

    def _screen_to_val(self, pos: QPointF, r: QRectF):
        vx = ((pos.x() - r.left()) / max(1.0, r.width())) * 127.0
        vy = ((r.bottom() - pos.y()) / max(1.0, r.height())) * 127.0
        return float(np.clip(vx, 0.0, 127.0)), float(np.clip(vy, 0.0, 127.0))

    def _get_midpoint_screen_pos(self, seg_i: int, r: QRectF):
        xs, ys = self._get_full_anchors()
        xa, xb = xs[seg_i], xs[seg_i + 1]
        ya, yb = ys[seg_i], ys[seg_i + 1]
        if xb - xa < 3:
            return None
        xm = 0.5 * (xa + xb)
        tc = self._eval_segment(0.5, self.slopes[seg_i])
        ym = ya + (yb - ya) * tc
        return self._val_to_screen(xm, ym, r)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._plot_rect()

        # Arka plan
        painter.setBrush(QColor(18, 18, 24))
        painter.setPen(QPen(QColor(58, 58, 72), 1.2))
        painter.drawRoundedRect(r, 6, 6)

        # Izgara ve eksen değerleri
        grid_pen = QPen(QColor(40, 40, 52), 1, Qt.PenStyle.DotLine)
        lbl_font = QFont("Sans", 7)
        painter.setFont(lbl_font)
        for v in (0, 32, 64, 96, 127):
            p_pt = self._val_to_screen(v, v, r)
            painter.setPen(grid_pen)
            painter.drawLine(QPointF(p_pt.x(), r.top()), QPointF(p_pt.x(), r.bottom()))
            painter.drawLine(QPointF(r.left(), p_pt.y()), QPointF(r.right(), p_pt.y()))
            painter.setPen(QColor(135, 135, 155))
            painter.drawText(QRectF(p_pt.x() - 16, r.bottom() + 3, 32, 14), Qt.AlignmentFlag.AlignCenter, str(v))
            painter.drawText(QRectF(2, p_pt.y() - 7, r.left() - 6, 14), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(v))

        # Diyagonal referans (1:1 doğrusal çizgi)
        painter.setPen(QPen(QColor(75, 75, 95, 130), 1.2, Qt.PenStyle.DashLine))
        painter.drawLine(self._val_to_screen(0, 0, r), self._val_to_screen(127, 127, r))

        # Eğri altı dolgu ve ana eğri çizimi
        path = QPainterPath()
        fill_path = QPainterPath()
        p0 = self._val_to_screen(0, float(self.lut[0]), r)
        path.moveTo(p0)
        fill_path.moveTo(self._val_to_screen(0, 0, r))
        fill_path.lineTo(p0)

        for x in range(1, 128):
            pt = self._val_to_screen(x, float(self.lut[x]), r)
            path.lineTo(pt)
            fill_path.lineTo(pt)

        fill_path.lineTo(self._val_to_screen(127, 0, r))
        fill_path.closeSubpath()

        grad = QLinearGradient(0, r.top(), 0, r.bottom())
        grad.setColorAt(0.0, QColor(6, 214, 160, 85))
        grad.setColorAt(1.0, QColor(17, 138, 178, 12))
        painter.fillPath(fill_path, grad)

        painter.setPen(QPen(QColor(6, 214, 160), 2.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        # Canlı MIDI Vuruş Nişangahı
        if self.last_hit is not None:
            rx, ry = self.last_hit
            hit_pt = self._val_to_screen(rx, ry, r)
            painter.setPen(QPen(QColor(239, 71, 111, 190), 1.3, Qt.PenStyle.DashLine))
            painter.drawLine(QPointF(hit_pt.x(), r.bottom()), hit_pt)
            painter.drawLine(QPointF(r.left(), hit_pt.y()), hit_pt)
            painter.setBrush(QColor(239, 71, 111))
            painter.setPen(QPen(QColor(255, 255, 255), 1.5))
            painter.drawEllipse(hit_pt, 5.5, 5.5)
            painter.setPen(QColor(255, 180, 195))
            painter.setFont(QFont("Sans", 8, QFont.Weight.Bold))
            painter.drawText(
                QRectF(r.left() + 8, r.top() + 4, 175, 18),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                f"🎯 Son Vuruş: {rx} → {ry}"
            )

        # 6 Segment Eğim (Slope) Elmas Tutamaçları
        for seg_i in range(6):
            mp = self._get_midpoint_screen_pos(seg_i, r)
            if mp is None:
                continue
            is_hov = (self.hover_item == ("slope", seg_i) or self.drag_mode == ("slope", seg_i))
            rad = 6.0 if is_hov else 4.5
            diamond = QPolygonF([
                QPointF(mp.x(), mp.y() - rad),
                QPointF(mp.x() + rad, mp.y()),
                QPointF(mp.x(), mp.y() + rad),
                QPointF(mp.x() - rad, mp.y())
            ])
            painter.setBrush(QColor(72, 202, 228) if is_hov else QColor(29, 112, 162))
            painter.setPen(QPen(QColor(255, 255, 255), 1.2))
            painter.drawPolygon(diamond)

        # 5 Ana Kontrol Noktası (Yuvarlak)
        painter.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        for i in range(5):
            pt = self._val_to_screen(self.x_points[i], self.y_points[i], r)
            is_hov = (self.hover_item == ("node", i) or self.drag_mode == ("node", i))
            rad = 7.2 if is_hov else 5.6
            painter.setBrush(QColor(255, 209, 102) if not is_hov else QColor(255, 159, 28))
            painter.setPen(QPen(QColor(20, 20, 28), 1.8))
            painter.drawEllipse(pt, rad, rad)
            painter.setPen(QColor(255, 235, 185))
            lbl_rect = QRectF(pt.x() - 28, pt.y() - 20, 56, 14)
            painter.drawText(lbl_rect, Qt.AlignmentFlag.AlignCenter, f"{self.x_points[i]}→{self.y_points[i]}")

        # Başlık & Eksen Etiketleri
        painter.setPen(QColor(165, 165, 185))
        painter.setFont(QFont("Sans", 8, QFont.Weight.Bold))
        painter.drawText(
            QRectF(r.left(), 2, r.width(), 18),
            Qt.AlignmentFlag.AlignCenter,
            "Giriş / Çıkış Eğrisi (🟡 Nokta: Konum | ♦ Elmas / Tekerlek: Eğim | Sağ Tık: Sıfırla)"
        )
        painter.drawText(
            QRectF(r.left(), self.height() - 15, r.width(), 14),
            Qt.AlignmentFlag.AlignCenter,
            "Donanım Giriş Şiddeti (Input Velocity 0 - 127)"
        )

    def _hit_test(self, pos: QPointF):
        r = self._plot_rect()
        for i in range(5):
            pt = self._val_to_screen(self.x_points[i], self.y_points[i], r)
            if np.hypot(pos.x() - pt.x(), pos.y() - pt.y()) <= 10.5:
                return ("node", i)
        for seg_i in range(6):
            mp = self._get_midpoint_screen_pos(seg_i, r)
            if mp is not None and np.hypot(pos.x() - mp.x(), pos.y() - mp.y()) <= 9.5:
                return ("slope", seg_i)
        return None

    def mousePressEvent(self, event):
        pos = event.position()
        hit = self._hit_test(pos)
        if event.button() == Qt.MouseButton.RightButton:
            if hit and hit[0] == "slope":
                self.slopes[hit[1]] = 0.0
                self._recompute_lut()
                self.curve_changed.emit()
                self.update()
            elif hit and hit[0] == "node":
                idx = hit[1]
                self.y_points[idx] = [15, 45, 75, 105, 127][idx]
                self._recompute_lut()
                self.curve_changed.emit()
                self.update()
            return
        if event.button() == Qt.MouseButton.LeftButton and hit:
            self.drag_mode = hit
            self.update()

    def mouseMoveEvent(self, event):
        pos = event.position()
        r = self._plot_rect()
        if self.drag_mode is None:
            new_hov = self._hit_test(pos)
            if new_hov != self.hover_item:
                self.hover_item = new_hov
                self.setCursor(Qt.CursorShape.PointingHandCursor if new_hov else Qt.CursorShape.ArrowCursor)
                self.update()
            return

        vx, vy = self._screen_to_val(pos, r)
        kind, idx = self.drag_mode
        if kind == "node":
            low_x = 2 if idx == 0 else (self.x_points[idx - 1] + 2)
            high_x = 127 if idx == 4 else (self.x_points[idx + 1] - 2)
            self.x_points[idx] = int(np.clip(round(vx), low_x, high_x))
            self.y_points[idx] = int(np.clip(round(vy), 1, 127))
            self._recompute_lut()
            self.curve_changed.emit()
            self.update()
        elif kind == "slope":
            xs, ys = self._get_full_anchors()
            ya, yb = ys[idx], ys[idx + 1]
            span_y = yb - ya
            if abs(span_y) >= 4:
                m = float(np.clip((vy - ya) / float(span_y), 0.08, 0.92))
                gamma = np.log(m) / np.log(0.5)
                s_val = -np.log2(max(0.15, gamma))
                self.slopes[idx] = float(np.clip(s_val, -2.5, 2.5))
                self._recompute_lut()
                self.curve_changed.emit()
                self.update()

    def mouseReleaseEvent(self, event):
        if self.drag_mode is not None:
            self.drag_mode = None
            self.update()

    def wheelEvent(self, event):
        r = self._plot_rect()
        pos = event.position()
        if not r.contains(pos):
            return
        vx, _ = self._screen_to_val(pos, r)
        xs, _ = self._get_full_anchors()
        seg_idx = 0
        for i in range(6):
            if xs[i] <= vx <= xs[i + 1]:
                seg_idx = i
                break
        delta = 0.15 if event.angleDelta().y() > 0 else -0.15
        self.slopes[seg_idx] = float(np.clip(self.slopes[seg_idx] + delta, -2.5, 2.5))
        self._recompute_lut()
        self.curve_changed.emit()
        self.update()
        event.accept()


# ==============================================================================
# YENİ GRAFİKSEL KONTROL WIDGET'LARI (PEDALBOARD EQ, KOMPRESÖR VE 2B XY PAD)
# ==============================================================================
class InteractiveEQGraphWidget(QWidget):
    """6-Bant Pedalboard EQ için Sürükle-Bırak Frekans/Kazanç (Bode Plot) Grafiği."""
    params_changed = pyqtSignal(str, int)

    BANDS = [
        ("HPF", "eq_hpf_hz", None, QColor(239, 71, 111), (15, 400)),
        ("Low", "eq_low_shelf_hz", "eq_low_shelf_db", QColor(255, 159, 28), (40, 350)),
        ("LMid", "eq_low_mid_hz", "eq_low_mid_db", QColor(255, 209, 102), (150, 1000)),
        ("HMid", "eq_high_mid_hz", "eq_high_mid_db", QColor(6, 214, 160), (900, 6000)),
        ("High", "eq_high_shelf_hz", "eq_high_shelf_db", QColor(17, 138, 178), (3000, 15000)),
        ("LPF", "eq_lpf_hz", None, QColor(155, 93, 229), (2500, 20000)),
    ]

    def __init__(self, fx_params: dict):
        super().__init__()
        self.setMinimumSize(320, 170)
        self.setMouseTracking(True)
        self.p = fx_params
        self.drag_idx = None
        self.hover_idx = None
        self.freqs = np.logspace(np.log10(20.0), np.log10(20000.0), 200)

    def _rect(self) -> QRectF:
        return QRectF(34, 10, max(80, self.width() - 44), max(70, self.height() - 28))

    def _f_to_x(self, f: float, r: QRectF) -> float:
        return r.left() + (np.log10(np.clip(f, 20.0, 20000.0) / 20.0) / 3.0) * r.width()

    def _x_to_f(self, x: float, r: QRectF) -> float:
        norm = np.clip((x - r.left()) / max(1.0, r.width()), 0.0, 1.0)
        return float(20.0 * (10.0 ** (norm * 3.0)))

    def _db_to_y(self, db: float, r: QRectF) -> float:
        return r.center().y() - (np.clip(db, -18.0, 18.0) / 18.0) * (r.height() * 0.5)

    def _y_to_db(self, y: float, r: QRectF) -> float:
        norm = (r.center().y() - y) / max(1.0, r.height() * 0.5)
        return float(np.clip(norm * 18.0, -18.0, 18.0))

    def _compute_curve(self) -> np.ndarray:
        f = self.freqs
        resp = np.zeros_like(f)
        if not int(self.p.get("eq_enable", 1)):
            return resp
        f_hpf = float(self.p.get("eq_hpf_hz", 28))
        resp -= 10.0 * np.log10(1.0 + (f_hpf / np.maximum(1.0, f)) ** 4)

        ls_f = float(self.p.get("eq_low_shelf_hz", 95))
        ls_db = float(self.p.get("eq_low_shelf_db", 15)) / 10.0
        resp += ls_db / (1.0 + (f / ls_f) ** 2.2)

        lm_f = float(self.p.get("eq_low_mid_hz", 320))
        lm_db = float(self.p.get("eq_low_mid_db", 10)) / 10.0
        resp += lm_db * np.exp(-0.5 * (np.log2(f / lm_f) / 0.75) ** 2)

        hm_f = float(self.p.get("eq_high_mid_hz", 2400))
        hm_db = float(self.p.get("eq_high_mid_db", 5)) / 10.0
        resp += hm_db * np.exp(-0.5 * (np.log2(f / hm_f) / 0.70) ** 2)

        hs_f = float(self.p.get("eq_high_shelf_hz", 6500))
        hs_db = float(self.p.get("eq_high_shelf_db", 15)) / 10.0
        resp += hs_db / (1.0 + (hs_f / f) ** 2.2)

        f_lpf = float(self.p.get("eq_lpf_hz", 18500))
        resp -= 10.0 * np.log10(1.0 + (f / f_lpf) ** 4)
        return np.clip(resp, -18.0, 18.0)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._rect()
        painter.setBrush(QColor(18, 18, 24))
        painter.setPen(QPen(QColor(58, 58, 72), 1.2))
        painter.drawRoundedRect(r, 6, 6)

        painter.setFont(QFont("Sans", 7))
        for f_m, lbl in [(50, "50"), (100, "100"), (500, "500"), (1000, "1k"), (5000, "5k"), (10000, "10k")]:
            x = self._f_to_x(f_m, r)
            painter.setPen(QPen(QColor(38, 38, 50), 1, Qt.PenStyle.DotLine))
            painter.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
            painter.setPen(QColor(130, 130, 150))
            painter.drawText(QRectF(x - 14, r.bottom() + 2, 28, 12), Qt.AlignmentFlag.AlignCenter, lbl)

        for db_m in (-12, -6, 0, 6, 12):
            y = self._db_to_y(db_m, r)
            painter.setPen(QPen(QColor(65, 65, 82) if db_m == 0 else QColor(38, 38, 50), 1))
            painter.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            painter.setPen(QColor(130, 130, 150))
            painter.drawText(QRectF(2, y - 6, r.left() - 5, 12), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, f"{db_m:+d}" if db_m else "0")

        resp_db = self._compute_curve()
        path = QPainterPath()
        fill = QPainterPath()
        y0 = self._db_to_y(0.0, r)
        fill.moveTo(QPointF(r.left(), y0))
        for i, (fv, dbv) in enumerate(zip(self.freqs, resp_db)):
            pt = QPointF(self._f_to_x(fv, r), self._db_to_y(dbv, r))
            if i == 0:
                path.moveTo(pt)
            else:
                path.lineTo(pt)
            fill.lineTo(pt)
        fill.lineTo(QPointF(r.right(), y0))
        fill.closeSubpath()

        grad = QLinearGradient(0, r.top(), 0, r.bottom())
        grad.setColorAt(0.0, QColor(72, 202, 228, 65))
        grad.setColorAt(0.5, QColor(72, 202, 228, 12))
        grad.setColorAt(1.0, QColor(239, 71, 111, 65))
        painter.fillPath(fill, grad)
        painter.setPen(QPen(QColor(72, 202, 228), 2.2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)

        painter.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        for idx, (name, fk, dbk, col, _) in enumerate(self.BANDS):
            fv = float(self.p.get(fk, 100))
            dbv = (float(self.p.get(dbk, 0)) / 10.0) if dbk else 0.0
            pt = QPointF(self._f_to_x(fv, r), self._db_to_y(dbv, r))
            rad = 6.8 if idx in (self.drag_idx, self.hover_idx) else 5.2
            painter.setBrush(col)
            painter.setPen(QPen(QColor(255, 255, 255), 1.4))
            painter.drawEllipse(pt, rad, rad)
            painter.setPen(col.lighter(135))
            painter.drawText(QRectF(pt.x() - 20, pt.y() - 16, 40, 12), Qt.AlignmentFlag.AlignCenter, name)

    def _hit_band(self, pos: QPointF):
        r = self._rect()
        for idx, (_, fk, dbk, _, _) in enumerate(self.BANDS):
            fv = float(self.p.get(fk, 100))
            dbv = (float(self.p.get(dbk, 0)) / 10.0) if dbk else 0.0
            pt = QPointF(self._f_to_x(fv, r), self._db_to_y(dbv, r))
            if np.hypot(pos.x() - pt.x(), pos.y() - pt.y()) <= 10.0:
                return idx
        return None

    def mousePressEvent(self, event):
        hit = self._hit_band(event.position())
        if event.button() == Qt.MouseButton.RightButton and hit is not None:
            _, fk, dbk, _, _ = self.BANDS[hit]
            self.params_changed.emit(fk, int(DEFAULT_PEDALBOARD_FX_PARAMS[fk]))
            if dbk:
                self.params_changed.emit(dbk, int(DEFAULT_PEDALBOARD_FX_PARAMS[dbk]))
            self.update()
            return
        if event.button() == Qt.MouseButton.LeftButton and hit is not None:
            self.drag_idx = hit
            self.update()

    def mouseMoveEvent(self, event):
        if self.drag_idx is None:
            hov = self._hit_band(event.position())
            if hov != self.hover_idx:
                self.hover_idx = hov
                self.setCursor(Qt.CursorShape.PointingHandCursor if hov is not None else Qt.CursorShape.ArrowCursor)
                self.update()
            return
        r = self._rect()
        _, fk, dbk, _, (fmin, fmax) = self.BANDS[self.drag_idx]
        new_f = int(np.clip(self._x_to_f(event.position().x(), r), fmin, fmax))
        self.params_changed.emit(fk, new_f)
        if dbk:
            new_db10 = int(np.clip(round(self._y_to_db(event.position().y(), r) * 10.0), -180, 180))
            self.params_changed.emit(dbk, new_db10)
        self.update()

    def mouseReleaseEvent(self, event):
        self.drag_idx = None
        self.update()


class InteractiveCompressorGraphWidget(QWidget):
    """Kompresör Eşik (Threshold) ve Oran (Ratio) Grafik Kontrolcüsü."""
    params_changed = pyqtSignal(str, int)

    def __init__(self, fx_params: dict):
        super().__init__()
        self.setMinimumSize(170, 150)
        self.p = fx_params
        self.dragging = False

    def _rect(self) -> QRectF:
        return QRectF(26, 10, max(70, self.width() - 36), max(70, self.height() - 26))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._rect()
        painter.setBrush(QColor(18, 18, 24))
        painter.setPen(QPen(QColor(58, 58, 72), 1.2))
        painter.drawRoundedRect(r, 6, 6)

        painter.setPen(QPen(QColor(65, 65, 85), 1, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(r.left(), r.bottom()), QPointF(r.right(), r.top()))

        thresh = float(np.clip(self.p.get("comp_threshold_db", -18), -55.0, 0.0))
        ratio = float(np.clip(self.p.get("comp_ratio", 25) / 10.0, 1.0, 15.0))

        def db_pt(in_db, out_db):
            return QPointF(
                r.left() + ((in_db + 55.0) / 55.0) * r.width(),
                r.bottom() - ((out_db + 55.0) / 55.0) * r.height()
            )

        knee = db_pt(thresh, thresh)
        top_out = thresh + (0.0 - thresh) / ratio
        end_pt = db_pt(0.0, top_out)

        path = QPainterPath(QPointF(r.left(), r.bottom()))
        path.lineTo(knee)
        path.lineTo(end_pt)
        painter.setPen(QPen(QColor(6, 214, 160), 2.3))
        painter.drawPath(path)

        painter.setBrush(QColor(255, 209, 102))
        painter.setPen(QPen(QColor(20, 20, 28), 1.4))
        painter.drawEllipse(knee, 6.0, 6.0)

        painter.setPen(QColor(220, 220, 235))
        painter.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        painter.drawText(
            QRectF(r.left() + 5, r.top() + 3, r.width() - 10, 26),
            Qt.AlignmentFlag.AlignLeft,
            f"Eşik: {int(thresh)} dB\nOran: {ratio:.1f}:1"
        )

    def _apply_pos(self, pos: QPointF):
        r = self._rect()
        nx = np.clip((pos.x() - r.left()) / max(1.0, r.width()), 0.0, 1.0)
        ny = np.clip((r.bottom() - pos.y()) / max(1.0, r.height()), 0.0, 1.0)
        t_val = int(round(-55.0 + nx * 55.0))
        r_val = int(np.clip(round((1.0 + (1.0 - ny) * 14.0) * 10.0), 10, 150))
        self.params_changed.emit("comp_threshold_db", t_val)
        self.params_changed.emit("comp_ratio", r_val)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.dragging = True
            self._apply_pos(event.position())
        elif event.button() == Qt.MouseButton.RightButton:
            self.params_changed.emit("comp_threshold_db", int(DEFAULT_PEDALBOARD_FX_PARAMS["comp_threshold_db"]))
            self.params_changed.emit("comp_ratio", int(DEFAULT_PEDALBOARD_FX_PARAMS["comp_ratio"]))
            self.update()

    def mouseMoveEvent(self, event):
        if self.dragging:
            self._apply_pos(event.position())

    def mouseReleaseEvent(self, event):
        self.dragging = False


class InteractiveXYPadWidget(QWidget):
    """2 Boyutlu XY Kontrol Yüzeyi (Reverb Salon/Wet, Eko Süre/Mix veya Sahne Genişlik/Eksen için)."""
    params_changed = pyqtSignal(str, int)

    def __init__(self, params_ref: dict, x_key: str, y_key: str, x_range: tuple, y_range: tuple, title: str, x_lbl: str, y_lbl: str, defaults: dict, accent: QColor):
        super().__init__()
        self.setMinimumSize(165, 145)
        self.p = params_ref
        self.xk, self.yk = x_key, y_key
        self.xmin, self.xmax = x_range
        self.ymin, self.ymax = y_range
        self.title = title
        self.xlbl, self.ylbl = x_lbl, y_lbl
        self.defaults = defaults
        self.accent = accent
        self.dragging = False

    def _rect(self) -> QRectF:
        return QRectF(10, 20, max(60, self.width() - 20), max(60, self.height() - 36))

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self._rect()
        painter.setBrush(QColor(18, 18, 24))
        painter.setPen(QPen(QColor(58, 58, 72), 1.2))
        painter.drawRoundedRect(r, 6, 6)

        painter.setPen(QPen(QColor(42, 42, 55), 1, Qt.PenStyle.DotLine))
        painter.drawLine(QPointF(r.center().x(), r.top()), QPointF(r.center().x(), r.bottom()))
        painter.drawLine(QPointF(r.left(), r.center().y()), QPointF(r.right(), r.center().y()))

        xv = float(np.clip(self.p.get(self.xk, self.defaults.get(self.xk, 0)), self.xmin, self.xmax))
        yv = float(np.clip(self.p.get(self.yk, self.defaults.get(self.yk, 0)), self.ymin, self.ymax))
        nx = (xv - self.xmin) / max(1.0, float(self.xmax - self.xmin))
        ny = (yv - self.ymin) / max(1.0, float(self.ymax - self.ymin))
        pt = QPointF(r.left() + nx * r.width(), r.bottom() - ny * r.height())

        painter.setPen(QPen(self.accent, 1.2, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(pt.x(), r.bottom()), pt)
        painter.drawLine(QPointF(r.left(), pt.y()), pt)

        painter.setBrush(self.accent)
        painter.setPen(QPen(QColor(255, 255, 255), 1.5))
        painter.drawEllipse(pt, 6.5, 6.5)

        painter.setPen(QColor(210, 210, 230))
        painter.setFont(QFont("Sans", 7, QFont.Weight.Bold))
        painter.drawText(QRectF(r.left(), 2, r.width(), 16), Qt.AlignmentFlag.AlignCenter, self.title)
        painter.setPen(QColor(150, 150, 170))
        painter.drawText(
            QRectF(r.left(), r.bottom() + 2, r.width(), 14),
            Qt.AlignmentFlag.AlignCenter,
            f"{self.xlbl}: {int(xv)} | {self.ylbl}: {int(yv)}"
        )

    def _apply_pos(self, pos: QPointF):
        r = self._rect()
        nx = np.clip((pos.x() - r.left()) / max(1.0, r.width()), 0.0, 1.0)
        ny = np.clip((r.bottom() - pos.y()) / max(1.0, r.height()), 0.0, 1.0)
        xv = int(round(self.xmin + nx * (self.xmax - self.xmin)))
        yv = int(round(self.ymin + ny * (self.ymax - self.ymin)))
        self.params_changed.emit(self.xk, xv)
        self.params_changed.emit(self.yk, yv)
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.dragging = True
            self._apply_pos(event.position())
        elif event.button() == Qt.MouseButton.RightButton:
            self.params_changed.emit(self.xk, int(self.defaults.get(self.xk, 0)))
            self.params_changed.emit(self.yk, int(self.defaults.get(self.yk, 0)))
            self.update()

    def mouseMoveEvent(self, event):
        if self.dragging:
            self._apply_pos(event.position())

    def mouseReleaseEvent(self, event):
        self.dragging = False


class DynamicNotationWidget(QWidget):
    OSMD_CDN_URL = "https://cdn.jsdelivr.net/npm/opensheetmusicdisplay@1.8.9/build/opensheetmusicdisplay.min.js"
    seek_requested = pyqtSignal(float)
    render_will_start = pyqtSignal(str)
    preferences_changed = pyqtSignal(int, bool, bool)

    def __init__(self, studio=None):
        super().__init__()
        self.studio = studio
        self.setMinimumHeight(180)
        self.osmd_js_path = os.path.join(CONFIG_DIR, "opensheetmusicdisplay.min.js")
        self.html_viewer_path = os.path.join(CONFIG_DIR, "osmd_dynamic_viewer.html")
        self.page_ready = False
        self.pending_xml_str = None
        self.zoom_level = 0.92
        self.horizontal_mode = False
        self.follow_cursor_enabled = True
        self._last_synced_ql = -999.0
        self._last_synced_state = ""

        self._zoom_debounce_timer = QTimer(self)
        self._zoom_debounce_timer.setSingleShot(True)
        self._zoom_debounce_timer.timeout.connect(self._commit_zoom_to_web)

        self._ensure_osmd_assets()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.main_layout = layout

        # Notasyon Üst Ayar Barı (Tam ekranda gizlenebilen / kayarak açılabilen bar)
        self.ctrl_bar_widget = QWidget()
        ctrl_bar = QHBoxLayout(self.ctrl_bar_widget)
        ctrl_bar.setContentsMargins(4, 2, 4, 2)
        ctrl_bar.setSpacing(5)

        lbl_engine = QLabel("🎼 Nota Kağıdı")
        lbl_engine.setStyleSheet("color: #ffd166; font-weight: bold;")
        ctrl_bar.addWidget(lbl_engine)
        ctrl_bar.addStretch()

        self.cmb_layout_mode = QComboBox()
        self.cmb_layout_mode.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_layout_mode.addItems(["📄 Sayfa Görünümü (Dikey)", "➡️ Yatay Akış (Tek Satır)"])
        self.cmb_layout_mode.currentIndexChanged.connect(self._on_layout_mode_changed)
        ctrl_bar.addWidget(self.cmb_layout_mode)

        btn_zoom_out = QPushButton("🔍 -")
        btn_zoom_out.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_zoom_out.setFixedWidth(44)
        btn_zoom_out.clicked.connect(lambda: self.adjust_zoom(-0.12))
        ctrl_bar.addWidget(btn_zoom_out)

        self.lbl_zoom = QLabel("%92")
        self.lbl_zoom.setMinimumWidth(40)
        self.lbl_zoom.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_zoom.setStyleSheet("color: #8ecae6; font-weight: bold;")
        ctrl_bar.addWidget(self.lbl_zoom)

        btn_zoom_in = QPushButton("🔍 +")
        btn_zoom_in.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_zoom_in.setFixedWidth(44)
        btn_zoom_in.clicked.connect(lambda: self.adjust_zoom(0.12))
        ctrl_bar.addWidget(btn_zoom_in)

        self.btn_follow_cursor = QPushButton("🎯 İmleç Takibi: Açık")
        self.btn_follow_cursor.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_follow_cursor.setCheckable(True)
        self.btn_follow_cursor.setChecked(True)
        self.btn_follow_cursor.setStyleSheet(
            "QPushButton:checked { background-color: #2a9d8f; color: #ffffff; font-weight: bold; } "
            "QPushButton:!checked { background-color: #3a3a48; color: #bbbbbb; }"
        )
        self.btn_follow_cursor.toggled.connect(self.toggle_follow_cursor)
        ctrl_bar.addWidget(self.btn_follow_cursor)

        # Sabitleme Butonu (Normal modda gizli, tam ekranda görünür)
        self.btn_pin = QPushButton("📌 Sabitle")
        self.btn_pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_pin.setStyleSheet("font-size: 11px; padding: 3px 8px; font-weight: bold; background-color: #0077b6; color: white;")
        self.btn_pin.setVisible(False)
        ctrl_bar.addWidget(self.btn_pin)

        # Klavye Gizleme Butonu (Normal modda kesinlikle gizli, sadece tam ekranda görünür!)
        self.btn_notation_piano = QPushButton("⌨ Klavye Gizle")
        self.btn_notation_piano.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_notation_piano.setVisible(False)
        if self.studio:
            self.btn_notation_piano.clicked.connect(self.studio.toggle_piano_visibility)
            if not hasattr(self.studio, "_piano_toggle_buttons"):
                self.studio._piano_toggle_buttons = []
            self.studio._piano_toggle_buttons.append(self.btn_notation_piano)
        ctrl_bar.addWidget(self.btn_notation_piano)

        self.btn_notation_fs = QPushButton("⛶ Tam Ekran")
        self.btn_notation_fs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        if self.studio:
            self.btn_notation_fs.clicked.connect(self.studio.toggle_canvas_fullscreen)
            if not hasattr(self.studio, "_fullscreen_buttons"):
                self.studio._fullscreen_buttons = []
            self.studio._fullscreen_buttons.append(self.btn_notation_fs)
        ctrl_bar.addWidget(self.btn_notation_fs)

        layout.addWidget(self.ctrl_bar_widget)

        self.web_view = QWebEngineView()
        self.web_view.setPage(SilentWebEnginePage(self.web_view))
        self.web_view.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        settings = self.web_view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        self.web_view.titleChanged.connect(self._on_web_title_changed)
        self.web_view.loadFinished.connect(self._on_page_loaded)
        self.web_view.setUrl(QUrl.fromLocalFile(self.html_viewer_path))
        layout.addWidget(self.web_view, 1)

        self.dockable_ctrl_bar = DockableSlidePanel(
            self.ctrl_bar_widget, self.main_layout, 'layout', 0, self, 'top', self.btn_pin,
            initial_pinned=True, hide_pin_in_normal_mode=True
        )

    def set_studio(self, studio):
        self.studio = studio
        if hasattr(self, "btn_notation_piano") and self.studio:
            try:
                self.btn_notation_piano.clicked.disconnect()
            except Exception:
                pass
            self.btn_notation_piano.clicked.connect(self.studio.toggle_piano_visibility)
            if not hasattr(self.studio, "_piano_toggle_buttons"):
                self.studio._piano_toggle_buttons = []
            if self.btn_notation_piano not in self.studio._piano_toggle_buttons:
                self.studio._piano_toggle_buttons.append(self.btn_notation_piano)
        if hasattr(self, "btn_notation_fs") and self.studio:
            try:
                self.btn_notation_fs.clicked.disconnect()
            except Exception:
                pass
            self.btn_notation_fs.clicked.connect(self.studio.toggle_canvas_fullscreen)
            if not hasattr(self.studio, "_fullscreen_buttons"):
                self.studio._fullscreen_buttons = []
            if self.btn_notation_fs not in self.studio._fullscreen_buttons:
                self.studio._fullscreen_buttons.append(self.btn_notation_fs)

    def showEvent(self, event):
        super().showEvent(event)
        if self.page_ready:
            self.web_view.page().runJavaScript("if (window.checkDeferredRender) window.checkDeferredRender();")

    def _on_web_title_changed(self, title: str):
        if title and title.startswith("OSMD_SEEK:"):
            parts = title.split(":")
            if len(parts) >= 2:
                try:
                    self.seek_requested.emit(max(0.0, float(parts[1])))
                except ValueError:
                    pass
        elif title and title.startswith("OSMD_ERROR:"):
            try:
                err_msg = urllib.parse.unquote(title[len("OSMD_ERROR:"):])
                logger.error(f"Dinamik Notasyon (OSMD) Hatası: {err_msg}")
            except Exception:
                pass

    def _ensure_osmd_assets(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        if not os.path.exists(self.osmd_js_path) or os.path.getsize(self.osmd_js_path) < 100000:
            try:
                req = urllib.request.Request(self.OSMD_CDN_URL, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = resp.read()
                if len(data) > 100000:
                    with open(self.osmd_js_path, "wb") as f:
                        f.write(data)
            except Exception:
                pass

        script_tag = (
            '<script src="opensheetmusicdisplay.min.js"></script>\n'
            f'<script>if (typeof opensheetmusicdisplay === "undefined") {{ document.write(\'<script src="{self.OSMD_CDN_URL}"><\\/script>\'); }}</script>'
        )

        html_doc = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<style>
  html {{
    margin: 0; padding: 0;
    background-color: #f8f5ec; color: #1a1a1a;
    font-family: sans-serif;
    overflow-x: auto; overflow-y: auto;
  }}
  body {{ margin: 0; padding: 0; background-color: #f8f5ec; min-width: 100%; }}
  #status-banner {{
    display: none;
    background: #1e1e24; color: #ffd166;
    padding: 6px 12px; font-size: 12px; font-weight: bold;
    border-bottom: 1px solid #3a3a48;
    position: sticky; top: 0; left: 0; z-index: 999;
  }}
  #loading-overlay {{
    display: none; position: fixed;
    top: 0; left: 0; right: 0; bottom: 0;
    background: rgba(24, 24, 32, 0.88); color: #ffd166;
    z-index: 9999; flex-direction: column;
    align-items: center; justify-content: center;
    font-size: 15px; font-weight: bold; text-align: center;
  }}
  #loading-overlay .sub {{ color: #8ecae6; font-size: 12px; margin-top: 6px; font-weight: normal; }}
  #osmd-container {{
    position: relative; z-index: 1;
    width: 98%; min-height: 180px;
    margin: 0 auto; padding: 8px 4px 24px 4px; cursor: pointer;
  }}
  #osmd-container.horizontal-strip {{
    width: max-content; min-width: 98%;
    margin: 0; padding: 12px 24px 24px 16px;
    display: inline-block;
    white-space: nowrap;
  }}
  #osmd-container img[id^="cursorImg"], #osmd-container img {{
    z-index: 15 !important; mix-blend-mode: multiply;
    pointer-events: none; border-radius: 3px;
  }}
  .ab-loop-region {{
    position: absolute;
    background: rgba(6, 214, 160, 0.13);
    border-top: 2px dashed rgba(6, 214, 160, 0.65);
    border-bottom: 2px dashed rgba(6, 214, 160, 0.65);
    pointer-events: none;
    z-index: 8;
    border-radius: 4px;
  }}
  .ab-loop-line-a {{
    position: absolute;
    width: 3px;
    background: #06d6a0;
    box-shadow: 0 0 6px rgba(6, 214, 160, 0.9);
    pointer-events: none;
    z-index: 20;
  }}
  .ab-loop-line-b {{
    position: absolute;
    width: 3px;
    background: #ff9f1c;
    box-shadow: 0 0 6px rgba(255, 159, 28, 0.9);
    pointer-events: none;
    z-index: 20;
  }}
  .ab-loop-badge-a {{
    position: absolute;
    top: -18px;
    left: 0px;
    background: #06d6a0;
    color: #0b132b;
    font-size: 10px;
    font-weight: bold;
    padding: 1px 5px;
    border-radius: 3px;
    white-space: nowrap;
    pointer-events: none;
  }}
  .ab-loop-badge-b {{
    position: absolute;
    top: -18px;
    right: 0px;
    background: #ff9f1c;
    color: #0b132b;
    font-size: 10px;
    font-weight: bold;
    padding: 1px 5px;
    border-radius: 3px;
    white-space: nowrap;
    pointer-events: none;
  }}
</style>
{script_tag}
</head>
<body>
<div id="status-banner" style="display:none;"></div>
<div id="loading-overlay">
  <div id="loading-title">⏳ Nota Kağıdı Hesaplanıyor...</div>
  <div class="sub" id="loading-sub">Lütfen bekleyin...</div>
</div>
<div id="osmd-container" title="İstediğiniz ölçü veya notaya tıklayarak oradan başlatabilir / sıçrayabilirsiniz"></div>
<script>
window.osmd = null;
window.scoreLoaded = false;
window.needsRenderOnVisible = false;
window.currentHorizontal = false;
window.currentZoom = 0.92;
window.followCursorEnabled = true;
window.lastTargetQL = 0.0;
window.currentCursorState = "target";
window.lastRenderedWidth = 0;
window.isRendering = false;
window.spatialNotes = [];
window.resizeTimer = null;

window.showLoading = function(titleTxt, subTxt) {{
    const ov = document.getElementById("loading-overlay");
    if (!ov) return;
    document.getElementById("loading-title").innerText = titleTxt || "⏳ Nota Kağıdı Hesaplanıyor...";
    document.getElementById("loading-sub").innerText = subTxt || "Lütfen bekleyin...";
    ov.style.display = "flex";
}};

window.hideLoading = function() {{
    const ov = document.getElementById("loading-overlay");
    if (ov) ov.style.display = "none";
}};

window.initOSMD = function() {{
    if (window.osmd || typeof opensheetmusicdisplay === "undefined") return;
    const container = document.getElementById("osmd-container");
    window.osmd = new opensheetmusicdisplay.OpenSheetMusicDisplay(container, {{
        autoResize: false, backend: "svg",
        drawTitle: true, drawSubtitle: false, drawComposer: true,
        drawCredits: false, drawPartNames: false,
        renderSingleHorizontalStaffline: window.currentHorizontal,
        pageFormat: window.currentHorizontal ? "Endless" : undefined,
        followCursor: false,
        cursorsOptions: [{{ type: 0, color: "#f59e0b", alpha: 0.65, follow: false }}]
    }});
    if (window.osmd && window.osmd.EngravingRules) {{
        window.osmd.EngravingRules.RenderSingleHorizontalStaffline = window.currentHorizontal;
        window.osmd.EngravingRules.SheetMaximumWidth = window.currentHorizontal ? 50000000 : 32767;
    }}
}};

window.decodeBase64UTF8 = function(b64) {{
    const binStr = atob(b64);
    const bytes = new Uint8Array(binStr.length);
    for (let i = 0; i < binStr.length; i++) bytes[i] = binStr.charCodeAt(i);
    return new TextDecoder("utf-8").decode(bytes);
}};

window.abLoopState = {{ enabled: false, qlA: 0.0, qlB: 4.0, labelA: "A", labelB: "B" }};
window.measureBounds = [];

window.buildSpatialNoteMap = function() {{
    window.spatialNotes = [];
    window.measureBounds = [];
    if (!window.osmd || !window.osmd.graphic || !window.osmd.graphic.MeasureList) return;
    const mList = window.osmd.graphic.MeasureList;
    for (let m = 0; m < mList.length; m++) {{
        const staves = mList[m];
        if (!staves || !staves.length) continue;
        let firstS = staves[0];
        let lastS = staves[staves.length - 1];
        let sysTop = 0.0, sysBottom = 10.0, measLeft = 0.0, measRight = 10.0;
        if (firstS && firstS.PositionAndShape && firstS.PositionAndShape.AbsolutePosition) {{
            sysTop = firstS.PositionAndShape.AbsolutePosition.y + (firstS.PositionAndShape.BorderTop || -2.0);
            measLeft = firstS.PositionAndShape.AbsolutePosition.x + (firstS.PositionAndShape.BorderLeft || 0.0);
            measRight = firstS.PositionAndShape.AbsolutePosition.x + (firstS.PositionAndShape.BorderRight || 12.0);
        }}
        if (lastS && lastS.PositionAndShape && lastS.PositionAndShape.AbsolutePosition) {{
            sysBottom = lastS.PositionAndShape.AbsolutePosition.y + (lastS.PositionAndShape.BorderBottom || 6.0);
        }}
        window.measureBounds[m] = {{ measureIdx: m, sysTop: sysTop, sysBottom: sysBottom, measLeft: measLeft, measRight: measRight }};
        for (let s = 0; s < staves.length; s++) {{
            const gMeasure = staves[s];
            if (!gMeasure || !gMeasure.staffEntries) continue;
            for (let e = 0; e < gMeasure.staffEntries.length; e++) {{
                const se = gMeasure.staffEntries[e];
                if (!se || !se.PositionAndShape || !se.PositionAndShape.AbsolutePosition) continue;
                const absTs = (se.sourceStaffEntry && se.sourceStaffEntry.AbsoluteTimestamp)
                              ? se.sourceStaffEntry.AbsoluteTimestamp : null;
                if (!absTs) continue;
                window.spatialNotes.push({{
                    ql: absTs.RealValue * 4.0,
                    x: se.PositionAndShape.AbsolutePosition.x,
                    y: se.PositionAndShape.AbsolutePosition.y,
                    measureIdx: m,
                    sysTop: sysTop,
                    sysBottom: sysBottom,
                    measLeft: measLeft,
                    measRight: measRight
                }});
            }}
        }}
    }}
}};

window.drawABLoopOverlay = function() {{
    const container = document.getElementById("osmd-container");
    if (!container) return;
    const oldEls = container.querySelectorAll(".ab-loop-marker");
    for (let i = 0; i < oldEls.length; i++) oldEls[i].remove();

    if (!window.abLoopState || !window.abLoopState.enabled || !window.scoreLoaded || !window.spatialNotes.length) return;
    const svgEl = container.querySelector("svg");
    if (!svgEl) return;

    const unitInPx = 10.0 * window.osmd.zoom;
    const offX = svgEl.offsetLeft || 0;
    const offY = svgEl.offsetTop || 0;

    let qlA = Math.min(window.abLoopState.qlA, window.abLoopState.qlB);
    let qlB = Math.max(window.abLoopState.qlA, window.abLoopState.qlB);

    let startEntry = null, endEntry = null;
    let bestDistA = Infinity, bestDistB = Infinity;
    for (let i = 0; i < window.spatialNotes.length; i++) {{
        const sn = window.spatialNotes[i];
        const da = Math.abs(sn.ql - qlA);
        const db = Math.abs(sn.ql - qlB);
        if (da < bestDistA || (Math.abs(da - bestDistA) < 0.01 && (!startEntry || sn.x < startEntry.x))) {{
            bestDistA = da;
            startEntry = sn;
        }}
        if (db < bestDistB || (Math.abs(db - bestDistB) < 0.01 && (!endEntry || sn.x > endEntry.x))) {{
            bestDistB = db;
            endEntry = sn;
        }}
    }}
    if (!startEntry || !endEntry) return;

    const mStart = Math.min(startEntry.measureIdx, endEntry.measureIdx);
    const mEnd = Math.max(startEntry.measureIdx, endEntry.measureIdx);

    let rows = [];
    for (let m = mStart; m <= mEnd; m++) {{
        const mb = window.measureBounds[m];
        if (!mb) continue;
        if (!rows.length || (!window.currentHorizontal && Math.abs(mb.sysTop - rows[rows.length - 1].sysTop) > 4.0)) {{
            rows.push({{
                mFirst: m,
                mLast: m,
                sysTop: mb.sysTop,
                sysBottom: mb.sysBottom,
                leftU: mb.measLeft,
                rightU: mb.measRight
            }});
        }} else {{
            let r = rows[rows.length - 1];
            r.mLast = m;
            r.sysTop = Math.min(r.sysTop, mb.sysTop);
            r.sysBottom = Math.max(r.sysBottom, mb.sysBottom);
            r.leftU = Math.min(r.leftU, mb.measLeft);
            r.rightU = Math.max(r.rightU, mb.measRight);
        }}
    }}

    const xStartU = Math.max(startEntry.measLeft, startEntry.x - 1.2);
    const xEndU = Math.min(endEntry.measRight, endEntry.x + 2.4);

    for (let rIdx = 0; rIdx < rows.length; rIdx++) {{
        const row = rows[rIdx];
        const rLeftU = (rIdx === 0) ? xStartU : row.leftU;
        const rRightU = (rIdx === rows.length - 1) ? Math.max(rLeftU + 1.5, xEndU) : row.rightU;
        const topU = row.sysTop - 1.0;
        const heightU = Math.max(6.0, (row.sysBottom - row.sysTop) + 2.0);

        const regDiv = document.createElement("div");
        regDiv.className = "ab-loop-marker ab-loop-region";
        regDiv.style.left = (offX + rLeftU * unitInPx) + "px";
        regDiv.style.top = (offY + topU * unitInPx) + "px";
        regDiv.style.width = Math.max(6, (rRightU - rLeftU) * unitInPx) + "px";
        regDiv.style.height = (heightU * unitInPx) + "px";
        container.appendChild(regDiv);
    }}

    const aTopU = startEntry.sysTop - 1.2;
    const aHeightU = Math.max(6.0, (startEntry.sysBottom - startEntry.sysTop) + 2.4);
    const lineA = document.createElement("div");
    lineA.className = "ab-loop-marker ab-loop-line-a";
    lineA.style.left = (offX + xStartU * unitInPx) + "px";
    lineA.style.top = (offY + aTopU * unitInPx) + "px";
    lineA.style.height = (aHeightU * unitInPx) + "px";
    const badgeA = document.createElement("span");
    badgeA.className = "ab-loop-badge-a";
    badgeA.innerText = window.abLoopState.labelA || "A";
    lineA.appendChild(badgeA);
    container.appendChild(lineA);

    const bTopU = endEntry.sysTop - 1.2;
    const bHeightU = Math.max(6.0, (endEntry.sysBottom - endEntry.sysTop) + 2.4);
    const lineB = document.createElement("div");
    lineB.className = "ab-loop-marker ab-loop-line-b";
    lineB.style.left = (offX + xEndU * unitInPx) + "px";
    lineB.style.top = (offY + bTopU * unitInPx) + "px";
    lineB.style.height = (bHeightU * unitInPx) + "px";
    const badgeB = document.createElement("span");
    badgeB.className = "ab-loop-badge-b";
    badgeB.innerText = window.abLoopState.labelB || "B";
    lineB.appendChild(badgeB);
    container.appendChild(lineB);
}};

window.setABLoopHighlight = function(enabled, qlA, qlB, labelA, labelB) {{
    window.abLoopState = {{
        enabled: Boolean(enabled),
        qlA: Number(qlA) || 0.0,
        qlB: Number(qlB) || 0.0,
        labelA: String(labelA || "A"),
        labelB: String(labelB || "B")
    }};
    window.drawABLoopOverlay();
}};

window.performSafeRender = function() {{
    if (!window.osmd || !window.scoreLoaded || window.isRendering) return;
    const container = document.getElementById("osmd-container");
    const viewW = window.innerWidth || document.documentElement.clientWidth;
    if (!container || viewW < 60) {{
        window.needsRenderOnVisible = true;
        window.hideLoading();
        return;
    }}
    window.isRendering = true;
    window.needsRenderOnVisible = false;
    window.lastRenderedWidth = viewW;
    if (window.currentHorizontal) {{
        container.classList.add("horizontal-strip");
        window.osmd.setOptions({{ renderSingleHorizontalStaffline: true, pageFormat: "Endless" }});
        if (window.osmd.EngravingRules) {{
            window.osmd.EngravingRules.RenderSingleHorizontalStaffline = true;
            window.osmd.EngravingRules.SheetMaximumWidth = 50000000;
        }}
    }} else {{
        container.classList.remove("horizontal-strip");
        window.osmd.setOptions({{ renderSingleHorizontalStaffline: false, pageFormat: undefined }});
        if (window.osmd.EngravingRules) {{
            window.osmd.EngravingRules.RenderSingleHorizontalStaffline = false;
            window.osmd.EngravingRules.SheetMaximumWidth = 32767;
        }}
    }}
    try {{
        window.osmd.zoom = window.currentZoom;
        window.osmd.render();
        window.buildSpatialNoteMap();
        window.drawABLoopOverlay();
        window.moveCursorToQL(window.lastTargetQL, window.currentCursorState, true);
    }} catch (e) {{
        console.error("OSMD render hatası:", e);
    }} finally {{
        window.isRendering = false;
        window.hideLoading();
    }}
}};

window.runRenderWithOverlay = function(msgTitle, msgSub, prepFn) {{
    window.showLoading(msgTitle, msgSub);
    requestAnimationFrame(function() {{
        setTimeout(function() {{
            if (prepFn) prepFn();
            window.performSafeRender();
        }}, 40);
    }});
}};

window.checkDeferredRender = function() {{
    if (window.isRendering) return;
    const viewW = window.innerWidth || document.documentElement.clientWidth;
    if (viewW >= 60) {{
        if (window.needsRenderOnVisible || (!window.currentHorizontal && Math.abs(viewW - window.lastRenderedWidth) > 45)) {{
            window.performSafeRender();
        }}
    }}
}};

window.addEventListener("resize", function() {{
    if (window.resizeTimer) clearTimeout(window.resizeTimer);
    window.resizeTimer = setTimeout(function() {{
        requestAnimationFrame(window.checkDeferredRender);
    }}, 150);
}});

document.addEventListener("DOMContentLoaded", function() {{
    const container = document.getElementById("osmd-container");
    if (!container) return;
    container.addEventListener("click", function(ev) {{
        if (!window.osmd || !window.scoreLoaded || !window.spatialNotes.length) return;
        const svgEl = container.querySelector("svg");
        const refRect = svgEl ? svgEl.getBoundingClientRect() : container.getBoundingClientRect();
        const unitInPx = 10.0 * window.osmd.zoom;
        const clickX = (ev.clientX - refRect.left) / unitInPx;
        const clickY = (ev.clientY - refRect.top) / unitInPx;

        let bestQL = 0.0, bestScore = Infinity;
        for (let i = 0; i < window.spatialNotes.length; i++) {{
            const item = window.spatialNotes[i];
            const dx = Math.abs(clickX - item.x), dy = Math.abs(clickY - item.y);
            const score = window.currentHorizontal ? (dx + dy * 0.25) : (dx + dy * 4.5);
            if (score < bestScore) {{ bestScore = score; bestQL = item.ql; }}
        }}
        if (bestScore < Infinity) {{
            window.seekLockUntil = performance.now() + 260;
            window.moveCursorToQL(bestQL, window.currentCursorState, false, true);
            document.title = "OSMD_SEEK:" + bestQL.toFixed(4) + ":" + Date.now();
        }}
    }});
}});

window.loadScoreBase64 = function(b64Xml, titleb64) {{
    window.initOSMD();
    const banner = document.getElementById("status-banner");
    const titleText = titleb64 ? window.decodeBase64UTF8(titleb64) : "Nota Kağıdı";
    if (!window.osmd) return;
    window.showLoading("⏳ Nota Kağıdı Yükleniyor: " + titleText, "Notalar yerleştiriliyor...");
    requestAnimationFrame(function() {{
        setTimeout(function() {{
            try {{
                const xmlStr = window.decodeBase64UTF8(b64Xml);
                window.osmd.load(xmlStr).then(function() {{
                    window.scoreLoaded = true;
                    window.lastTargetQL = 0.0;
                    window.currentCursorState = "target";
                    banner.innerText = "🎼 " + titleText + "  |  💡 İpucu: İstediğiniz notaya tıklayarak oradan başlatabilir / sıçrayabilirsiniz";
                    window.performSafeRender();
                }}).catch(function(err) {{
                    window.hideLoading();
                    banner.innerText = "❌ Notasyon Hatası: " + err;
                    console.error("OSMD yükleme hatası:", err);
                    document.title = "OSMD_ERROR:" + encodeURIComponent(String(err));
                }});
            }} catch (e) {{
                window.hideLoading();
                console.error("OSMD XML parse hatası:", e);
                document.title = "OSMD_ERROR:" + encodeURIComponent(String(e));
            }}
        }}, 30);
    }});
}};

window.setLayoutMode = function(isHorizontal) {{
    window.currentHorizontal = Boolean(isHorizontal);
    if (!window.osmd || !window.scoreLoaded) return;
    window.runRenderWithOverlay(
        "⏳ Görünüm Değiştiriliyor...",
        "Oynatma duraklatıldı, nota düzeni yeniden hesaplanıyor...",
        function() {{ window.osmd.setOptions({{ renderSingleHorizontalStaffline: window.currentHorizontal }}); }}
    );
}};

window.setZoomLevel = function(z) {{
    window.currentZoom = z;
    if (!window.osmd || !window.scoreLoaded) return;
    window.runRenderWithOverlay("⏳ Büyüklük Ayarlanıyor: %" + Math.round(z * 100), "Porteler yeniden ölçekleniyor...", null);
}};

window.setFollowCursor = function(enabled) {{
    window.followCursorEnabled = Boolean(enabled);
    if (window.followCursorEnabled) window.scrollToCursor(true);
}};

window.scrollToCursor = function(forceCenter) {{
    if (!window.followCursorEnabled && !forceCenter) return;
    if (!window.osmd || !window.osmd.cursor || !window.osmd.cursor.cursorElement) return;
    const cEl = window.osmd.cursor.cursorElement;
    if (!cEl || cEl.style.display === "none") return;

    const scroller = document.scrollingElement || document.documentElement;
    const viewW = window.innerWidth || document.documentElement.clientWidth;
    const viewH = window.innerHeight || document.documentElement.clientHeight;
    const rect = cEl.getBoundingClientRect();

    let curLeft = rect.left, curTop = rect.top;
    if (rect.width === 0 && rect.height === 0) {{
        const cRect = document.getElementById("osmd-container").getBoundingClientRect();
        curLeft = cRect.left + (parseFloat(cEl.style.left) || 0);
        curTop = cRect.top + (parseFloat(cEl.style.top) || 0);
    }}

    if (window.currentHorizontal) {{
        if (forceCenter || curLeft < viewW * 0.12 || curLeft > viewW * 0.62) {{
            scroller.scrollLeft = Math.max(0, scroller.scrollLeft + (curLeft - viewW * 0.28));
        }}
        if (curTop < 35 || curTop > viewH - 45) {{
            scroller.scrollTop = Math.max(0, scroller.scrollTop + (curTop - viewH * 0.28));
        }}
    }} else {{
        if (forceCenter || curTop < 55 || curTop > viewH - 65) {{
            scroller.scrollTop = Math.max(0, scroller.scrollTop + (curTop - viewH * 0.30));
        }}
        if (scroller.scrollLeft > 0 && curLeft < viewW * 0.85) scroller.scrollLeft = 0;
    }}
}};

window.setCursorColor = function(state) {{
    window.currentCursorState = state || "target";
    if (!window.osmd || !window.osmd.cursor) return;
    let hexCol = "#f59e0b";
    if (state === "correct") hexCol = "#06d6a0";
    else if (state === "wrong") hexCol = "#ef476f";
    else if (state === "flowing") hexCol = "#3a86ff";
    try {{
        window.osmd.cursor.cursorOptions = {{ type: 0, color: hexCol, alpha: 0.68, follow: false }};
        if (typeof window.osmd.cursor.update === "function") window.osmd.cursor.update();
    }} catch (e) {{}}
}};

window.seekLockUntil = 0;
window.moveCursorToQL = function(targetQL, state, forceReset, isUserSeek) {{
    if (!isUserSeek && !forceReset && performance.now() < window.seekLockUntil) {{
        return;
    }}
    if (forceReset || isUserSeek) {{
        window.seekLockUntil = performance.now() + 180;
    }}
    window.lastTargetQL = Math.max(0.0, Number(targetQL) || 0.0);
    window.currentCursorState = state || "target";
    if (!window.osmd || !window.osmd.cursor || !window.scoreLoaded || window.isRendering) return;
    if (window.needsRenderOnVisible) {{
        window.checkDeferredRender();
        if (window.needsRenderOnVisible) return;
    }}
    const cursor = window.osmd.cursor;
    if (cursor.hidden) cursor.show();
    if (window.lastTargetQL <= 0.001) {{
        cursor.reset();
        window.setCursorColor(window.currentCursorState);
        window.scrollToCursor(Boolean(isUserSeek || forceReset));
        return;
    }}
    let iter = cursor.iterator;
    if (!iter || !iter.currentTimeStamp) {{
        cursor.resetIterator ? cursor.resetIterator() : cursor.reset();
        iter = cursor.iterator;
    }}
    let currQL = (iter && iter.currentTimeStamp) ? (iter.currentTimeStamp.RealValue * 4.0) : 0.0;
    if (currQL > window.lastTargetQL + 0.03 || iter.EndReached) {{
        if (typeof cursor.resetIterator === "function") {{
            cursor.resetIterator();
        }} else {{
            cursor.reset();
        }}
        iter = cursor.iterator;
    }}
    let guard = 0;
    while (iter && !iter.EndReached && guard < 25000) {{
        if (iter.currentTimeStamp.RealValue * 4.0 >= window.lastTargetQL - 0.025) break;
        if (typeof iter.moveToNext === "function") {{
            iter.moveToNext();
        }} else {{
            cursor.next();
        }}
        guard++;
    }}
    window.setCursorColor(window.currentCursorState);
    if (typeof cursor.update === "function") {{
        cursor.update();
    }}
    window.scrollToCursor(Boolean(isUserSeek));
}};
</script>
</body>
</html>"""
        try:
            with open(self.html_viewer_path, "w", encoding="utf-8") as f:
                f.write(html_doc)
        except Exception:
            pass

    def apply_saved_preferences(self, zoom_pct: int, horizontal: bool, follow_cursor: bool):
        self.zoom_level = float(np.clip(zoom_pct / 100.0, 0.45, 1.80))
        self.horizontal_mode = bool(horizontal)
        self.follow_cursor_enabled = bool(follow_cursor)
        pct = int(round(self.zoom_level * 100))
        self.lbl_zoom.setText(f"%{pct}")
        self.cmb_layout_mode.blockSignals(True)
        self.cmb_layout_mode.setCurrentIndex(1 if self.horizontal_mode else 0)
        self.cmb_layout_mode.blockSignals(False)
        self.btn_follow_cursor.blockSignals(True)
        self.btn_follow_cursor.setChecked(self.follow_cursor_enabled)
        self.btn_follow_cursor.setText("🎯 İmleç Takibi: Açık" if self.follow_cursor_enabled else "🎯 İmleç Takibi: Kapalı")
        self.btn_follow_cursor.blockSignals(False)
        if self.page_ready:
            self._sync_prefs_to_js(trigger_render=True)

    def _sync_prefs_to_js(self, trigger_render: bool = False):
        if not self.page_ready:
            return
        hz_js = "true" if self.horizontal_mode else "false"
        fc_js = "true" if self.follow_cursor_enabled else "false"
        js_code = (
            f"window.currentZoom = {self.zoom_level:.2f}; "
            f"window.currentHorizontal = {hz_js}; "
            f"window.followCursorEnabled = {fc_js}; "
            f"if (window.osmd) {{ "
            f"  window.osmd.setOptions({{ "
            f"    renderSingleHorizontalStaffline: window.currentHorizontal, "
            f"    pageFormat: window.currentHorizontal ? 'Endless' : undefined "
            f"  }}); "
            f"  if (window.osmd.EngravingRules) {{ "
            f"    window.osmd.EngravingRules.RenderSingleHorizontalStaffline = window.currentHorizontal; "
            f"    window.osmd.EngravingRules.SheetMaximumWidth = window.currentHorizontal ? 50000000 : 32767; "
            f"  }} "
            f"}}"
        )
        if trigger_render:
            js_code += " if (window.scoreLoaded) { window.performSafeRender(); }"
        self.web_view.page().runJavaScript(js_code)

    def _emit_prefs(self):
        pct = int(round(self.zoom_level * 100))
        self.preferences_changed.emit(pct, self.horizontal_mode, self.follow_cursor_enabled)

    def _on_page_loaded(self, ok: bool):
        self.page_ready = True
        self._sync_prefs_to_js(trigger_render=False)
        if self.pending_xml_str:
            xml_s, title_s = self.pending_xml_str
            self.pending_xml_str = None
            self.load_musicxml(xml_s, title_s)

    def load_musicxml(self, xml_str: str, title: str = ""):
        if not xml_str:
            return
        if not self.page_ready:
            self.pending_xml_str = (xml_str, title)
            return
        self._last_synced_ql = -999.0
        self._last_synced_state = ""
        self._sync_prefs_to_js(trigger_render=False)
        b64_xml = base64.b64encode(xml_str.encode("utf-8")).decode("ascii")
        b64_title = base64.b64encode(str(title or "Nota Kağıdı").encode("utf-8")).decode("ascii")
        self.web_view.page().runJavaScript(f"window.loadScoreBase64('{b64_xml}', '{b64_title}');")
        if hasattr(self, "_pending_ab_state") and self._pending_ab_state:
            en, qa, qb, la, lb = self._pending_ab_state
            QTimer.singleShot(120, lambda: self.set_ab_loop_highlight(en, qa, qb, la, lb))

    def sync_to_ql(self, ql_val: float, state: str = "target", force: bool = False):
        if not self.page_ready:
            return
        q = round(max(0.0, float(ql_val)), 3)
        if not force and abs(q - self._last_synced_ql) < 0.008 and state == self._last_synced_state:
            return
        self._last_synced_ql = q
        self._last_synced_state = state
        self.web_view.page().runJavaScript(f"window.moveCursorToQL({q}, '{state}', {'true' if force else 'false'});")

    def set_cursor_state(self, state: str):
        if not self.page_ready or state == self._last_synced_state:
            return
        self._last_synced_state = state
        self.web_view.page().runJavaScript(f"window.setCursorColor('{state}');")

    def _on_layout_mode_changed(self, idx: int):
        self.horizontal_mode = (idx == 1)
        self._emit_prefs()
        self.render_will_start.emit("Görünüm modu değiştirildi")
        if self.page_ready:
            self.web_view.page().runJavaScript(f"window.setLayoutMode({'true' if self.horizontal_mode else 'false'});")

    def adjust_zoom(self, delta: float):
        self.zoom_level = float(np.clip(self.zoom_level + delta, 0.45, 1.80))
        pct = int(round(self.zoom_level * 100))
        self.lbl_zoom.setText(f"%{pct}")
        self._emit_prefs()
        self.render_will_start.emit(f"Yakınlaştırma %{pct}")
        if self.page_ready:
            self.web_view.page().runJavaScript(
                f"window.showLoading('⏳ Büyüklük Ayarlanıyor: %{pct}', 'Oynatma duraklatıldı, porteler ölçekleniyor...');"
            )
            self._zoom_debounce_timer.start(180)

    def _commit_zoom_to_web(self):
        if self.page_ready:
            self.web_view.page().runJavaScript(f"window.setZoomLevel({self.zoom_level:.2f});")

    def toggle_follow_cursor(self, checked: bool):
        self.follow_cursor_enabled = bool(checked)
        self.btn_follow_cursor.setText("🎯 İmleç Takibi: Açık" if checked else "🎯 İmleç Takibi: Kapalı")
        self._emit_prefs()
        if self.page_ready:
            self.web_view.page().runJavaScript(f"window.setFollowCursor({'true' if checked else 'false'});")

    def center_cursor(self):
        if self.page_ready:
            self.web_view.page().runJavaScript("window.scrollToCursor(true);")

    def set_ab_loop_highlight(self, enabled: bool, ql_a: float, ql_b: float, label_a: str = "A", label_b: str = "B"):
        self._pending_ab_state = (bool(enabled), float(ql_a), float(ql_b), str(label_a), str(label_b))
        if not self.page_ready:
            return
        en_js = "true" if enabled else "false"
        la = json.dumps(str(label_a))
        lb = json.dumps(str(label_b))
        self.web_view.page().runJavaScript(
            f"if (window.setABLoopHighlight) window.setABLoopHighlight({en_js}, {ql_a:.4f}, {ql_b:.4f}, {la}, {lb});"
        )


# ==============================================================================
# SÜRE DOLUM ÇUBUKLU PEDAL GÖSTERGE WIDGET'I (NOTALARLA AYNI MANTIK)
# ==============================================================================
class PedalIndicatorWidget(QWidget):
    def __init__(self, title: str):
        super().__init__()
        self.base_title = title
        self.setMinimumSize(142, 30)
        self.active = False
        self.level = 0.0
        self.edu_target = False
        self.edu_guide = False
        self.edu_correct = False
        self.edu_wrong = False
        self.hold_progress = 0.0
        self.extra_text = ""

    def setText(self, txt: str):
        self.base_title = txt
        self.update()

    def setStyleSheet(self, _s: str):
        pass

    def reset_edu(self):
        if not (self.edu_target or self.edu_guide or self.edu_correct or self.edu_wrong or self.hold_progress > 0.0 or self.extra_text):
            return
        self.edu_target = False
        self.edu_guide = False
        self.edu_correct = False
        self.edu_wrong = False
        self.hold_progress = 0.0
        self.extra_text = ""
        self.update()

    def set_pedal_state(self, active: bool, level: float = None):
        self.active = bool(active)
        if level is not None:
            self.level = float(np.clip(level, 0.0, 1.0))
        else:
            self.level = 1.0 if active else 0.0
        self.update()

    def set_edu_visual(self, target=False, guide=False, correct=False, wrong=False, progress=0.0, extra_text=""):
        self.edu_target = bool(target)
        self.edu_guide = bool(guide)
        self.edu_correct = bool(correct)
        self.edu_wrong = bool(wrong)
        self.hold_progress = float(np.clip(progress, 0.0, 1.0))
        self.extra_text = str(extra_text)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(1.5, 1.5, self.width() - 3.0, self.height() - 3.0)

        border_pen = QPen(QColor(65, 65, 80), 1.2)
        text_col = QColor(150, 150, 165)

        if self.edu_wrong:
            bg_col = QColor(239, 71, 111)
            border_pen = QPen(QColor(255, 180, 195), 2.0)
            text_col = QColor(255, 255, 255)
        elif self.edu_correct and self.active:
            bg_col = QColor(6, 214, 160)
            border_pen = QPen(QColor(180, 255, 230), 2.0)
            text_col = QColor(15, 20, 20)
        elif self.edu_target:
            bg_col = QColor(95, 72, 18) if not self.active else QColor(125, 95, 20)
            border_pen = QPen(QColor(255, 209, 102), 2.2)
            text_col = QColor(255, 235, 175)
        elif self.active:
            alpha_g = int(110 + 145 * self.level)
            bg_col = QColor(6, alpha_g, int(alpha_g * 0.75))
            border_pen = QPen(QColor(6, 214, 160), 1.8)
            text_col = QColor(10, 15, 15)
        elif self.edu_guide:
            bg_col = QColor(42, 56, 95)
            border_pen = QPen(QColor(142, 202, 230), 1.8)
            text_col = QColor(210, 235, 255)
        else:
            bg_col = QColor(43, 43, 54)

        painter.setBrush(bg_col)
        painter.setPen(border_pen)
        painter.drawRoundedRect(r, 5, 5)

        if self.hold_progress > 0.0 and not self.edu_wrong:
            fill_w = max(4.0, (r.width() - 4.0) * min(1.0, self.hold_progress))
            fill_rect = QRectF(r.left() + 2.0, r.top() + 2.0, fill_w, r.height() - 4.0)
            painter.setBrush(QColor(6, 214, 160, 215))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(fill_rect, 4, 4)
            if self.hold_progress > 0.45:
                text_col = QColor(15, 20, 20)

        label_str = self.base_title
        if self.extra_text:
            label_str = f"{self.base_title} {self.extra_text}"
        elif self.active and 0.05 < self.level < 0.96:
            label_str = f"{self.base_title} %{int(self.level * 100)}"

        painter.setPen(text_col)
        painter.setFont(QFont("Sans", 8, QFont.Weight.Bold))
        painter.drawText(r, Qt.AlignmentFlag.AlignCenter, label_str)


# ==============================================================================
# EĞİTİM MODU VE SÜRE BARLI 88 TUŞ GÖRSEL PİYANO WIDGET'I
# ==============================================================================
class Piano88Widget(QWidget):
    note_clicked = pyqtSignal(int, bool)
    clicked_anywhere = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(105)
        self.active_notes = {}
        self.mouse_note = None
        self.key_rects = {}
        self.needs_redraw = False

        self.edu_guide_notes = set()
        self.edu_target_notes = set()
        self.edu_correct_notes = set()
        self.edu_wrong_notes = set()
        self.edu_hold_progress = {}
        self.edu_finger_hints = {}

        self.render_timer = QTimer(self)
        self.render_timer.timeout.connect(self._check_redraw)

    def _check_redraw(self):
        if self.needs_redraw:
            self.needs_redraw = False
            self.update()
        else:
            self.render_timer.stop()

    def request_redraw(self):
        self.needs_redraw = True
        if not self.render_timer.isActive():
            self.render_timer.start(16)

    def clear_education_highlights(self):
        self.edu_guide_notes.clear()
        self.edu_target_notes.clear()
        self.edu_correct_notes.clear()
        self.edu_wrong_notes.clear()
        self.edu_hold_progress.clear()
        self.edu_finger_hints.clear()
        self.request_redraw()

    def set_education_highlights(self, guide=None, target=None, correct=None, wrong=None, hold_progress=None, fingers=None):
        if guide is not None:
            self.edu_guide_notes = set(guide)
        if target is not None:
            self.edu_target_notes = set(target)
        if correct is not None:
            self.edu_correct_notes = set(correct)
        if wrong is not None:
            self.edu_wrong_notes = set(wrong)
        if hold_progress is not None:
            self.edu_hold_progress = dict(hold_progress)
        if fingers is not None:
            self.edu_finger_hints = dict(fingers)
        self.request_redraw()

    def set_note_state(self, note, velocity, active):
        if active:
            self.active_notes[note] = velocity
        else:
            self.active_notes.pop(note, None)
        self.request_redraw()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        w_width, b_width, b_height = w / 52, (w / 52) * 0.64, h * 0.62
        white_semitones = {0, 2, 4, 5, 7, 9, 11}
        self.key_rects.clear()

        w_idx, white_positions = 0, {}
        font_normal = QFont("Sans", 7, QFont.Weight.Normal)
        font_bold = QFont("Sans", 7, QFont.Weight.Bold)

        for midi_note in range(21, 109):
            if (midi_note % 12) in white_semitones:
                x = w_idx * w_width
                rect = QRectF(x, 0, w_width - 1, h - 2)
                self.key_rects[midi_note] = (rect, False)
                white_positions[midi_note] = x

                border_pen = QPen(QColor(40, 40, 40), 1)
                if midi_note in self.edu_wrong_notes:
                    col = QColor(239, 71, 111)
                elif midi_note in self.edu_correct_notes and midi_note in self.active_notes:
                    col = QColor(6, 214, 160)
                elif midi_note in self.edu_target_notes:
                    col = QColor(255, 209, 102)
                    border_pen = QPen(QColor(217, 119, 6), 2)
                elif midi_note in self.active_notes:
                    col = QColor(50, min(255, 120 + self.active_notes[midi_note]), 255)
                elif midi_note in self.edu_correct_notes:
                    col = QColor(168, 240, 216)
                elif midi_note in self.edu_guide_notes:
                    col = QColor(195, 215, 255)
                else:
                    col = QColor(245, 245, 245)

                painter.setBrush(col)
                painter.setPen(border_pen)
                painter.drawRoundedRect(rect, 3, 3)

                prog = self.edu_hold_progress.get(midi_note, 0.0)
                if prog > 0.0 and midi_note not in self.edu_wrong_notes:
                    fill_h = max(4.0, (rect.height() - 4.0) * min(1.0, prog))
                    fill_rect = QRectF(rect.left() + 1.5, rect.bottom() - 2.0 - fill_h, rect.width() - 3.0, fill_h)
                    painter.setBrush(QColor(6, 214, 160, 215))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawRoundedRect(fill_rect, 2, 2)

                is_edu_note = (midi_note in self.edu_target_notes or midi_note in self.edu_guide_notes or midi_note in self.edu_correct_notes)
                f_hint = self.edu_finger_hints.get(midi_note)
                if f_hint:
                    badge_r = QRectF(rect.center().x() - 7.5, rect.bottom() - 36.0, 15.0, 15.0)
                    painter.setBrush(QColor(217, 119, 6) if midi_note in self.edu_target_notes else QColor(29, 53, 87))
                    painter.setPen(QPen(QColor(255, 255, 255), 1.0))
                    painter.drawEllipse(badge_r)
                    painter.setPen(QColor(255, 255, 255))
                    painter.setFont(font_bold)
                    painter.drawText(badge_r, Qt.AlignmentFlag.AlignCenter, str(f_hint))
                if midi_note % 12 == 0 or midi_note == 21 or is_edu_note:
                    painter.setPen(QColor(15, 15, 15) if is_edu_note else QColor(90, 90, 90))
                    painter.setFont(font_bold if (midi_note == 60 or midi_note in self.edu_target_notes) else font_normal)
                    painter.drawText(rect.adjusted(0, 0, 0, -6), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, midi_to_spn(midi_note))
                w_idx += 1

        for midi_note in range(21, 109):
            if (midi_note % 12) not in white_semitones:
                x = white_positions.get(midi_note - 1, 0) + w_width - (b_width / 2)
                rect = QRectF(x, 0, b_width, b_height)
                self.key_rects[midi_note] = (rect, True)

                border_pen = QPen(QColor(10, 10, 10), 1)
                if midi_note in self.edu_wrong_notes:
                    col = QColor(239, 71, 111)
                elif midi_note in self.edu_correct_notes and midi_note in self.active_notes:
                    col = QColor(6, 214, 160)
                elif midi_note in self.edu_target_notes:
                    col = QColor(245, 158, 11)
                    border_pen = QPen(QColor(255, 230, 150), 2)
                elif midi_note in self.active_notes:
                    col = QColor(255, max(50, 200 - self.active_notes[midi_note]), 50)
                elif midi_note in self.edu_correct_notes:
                    col = QColor(25, 135, 100)
                elif midi_note in self.edu_guide_notes:
                    col = QColor(65, 85, 155)
                else:
                    col = QColor(25, 25, 30)

                painter.setBrush(col)
                painter.setPen(border_pen)
                painter.drawRoundedRect(rect, 2, 2)

                prog = self.edu_hold_progress.get(midi_note, 0.0)
                if prog > 0.0 and midi_note not in self.edu_wrong_notes:
                    fill_h = max(3.0, (rect.height() - 3.0) * min(1.0, prog))
                    fill_rect = QRectF(rect.left() + 1.0, rect.bottom() - 1.5 - fill_h, rect.width() - 2.0, fill_h)
                    painter.setBrush(QColor(6, 214, 160, 230))
                    painter.setPen(Qt.PenStyle.NoPen)
                    painter.drawRoundedRect(fill_rect, 2, 2)

                f_hint_b = self.edu_finger_hints.get(midi_note)
                if f_hint_b:
                    badge_rb = QRectF(rect.center().x() - 6.5, rect.bottom() - 31.0, 13.0, 13.0)
                    painter.setBrush(QColor(239, 71, 111) if midi_note in self.edu_target_notes else QColor(0, 119, 182))
                    painter.setPen(QPen(QColor(255, 255, 255), 1.0))
                    painter.drawEllipse(badge_rb)
                    painter.setPen(QColor(255, 255, 255))
                    painter.setFont(font_bold)
                    painter.drawText(badge_rb, Qt.AlignmentFlag.AlignCenter, str(f_hint_b))
                if midi_note in self.edu_target_notes or midi_note in self.edu_guide_notes:
                    painter.setPen(QColor(255, 255, 255))
                    painter.setFont(font_normal)
                    painter.drawText(rect.adjusted(0, 0, 0, -4), Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter, NOTE_NAMES[midi_note % 12])

    def mousePressEvent(self, event):
        self.clicked_anywhere.emit()
        pos = event.position()
        for note, (rect, is_black) in self.key_rects.items():
            if is_black and rect.contains(pos):
                self.mouse_note = note
                self.note_clicked.emit(note, True)
                return
        for note, (rect, is_black) in self.key_rects.items():
            if not is_black and rect.contains(pos):
                self.mouse_note = note
                self.note_clicked.emit(note, True)
                return

    def mouseReleaseEvent(self, event):
        if self.mouse_note is not None:
            self.note_clicked.emit(self.mouse_note, False)
            self.mouse_note = None


# ==============================================================================
# SYNTHESIA BENZERİ WATERFALL / FALLING NOTES (KAYAN NOTALAR) MOTORU
# ==============================================================================
class WaterfallCanvasWidget(QWidget):
    seek_delta_requested = pyqtSignal(float)
    clicked_anywhere = pyqtSignal()

    WHITE_SEMITONES = {0, 2, 4, 5, 7, 9, 11}

    def __init__(self, piano_widget: Piano88Widget):
        super().__init__()
        self.piano_widget = piano_widget
        self.setMinimumHeight(200)
        self.lookahead_sec = 2.8
        self.current_time = 0.0
        self.total_duration = 1.0
        self.note_bars = []      # [{"note", "start", "end", "dur", "vel", "staff", "is_black"}]
        self.pedal_spans = []
        self.active_user_notes = set()
        self.waiting_target_notes = set()
        self.wrong_user_notes = set()
        self.tolerance_sec = 0.20

    def set_visual_data(self, note_bars: list, pedal_spans: list, total_dur: float):
        self.note_bars = note_bars
        self.pedal_spans = pedal_spans
        self.total_duration = max(1.0, float(total_dur))
        self.current_time = 0.0
        self.update()

    def _compute_key_geometry(self):
        if self.piano_widget and self.piano_widget.key_rects:
            return self.piano_widget.key_rects
        w = float(self.width())
        w_width = w / 52.0
        b_width = w_width * 0.64
        rects = {}
        w_idx = 0
        white_pos = {}
        for m in range(21, 109):
            if (m % 12) in self.WHITE_SEMITONES:
                x = w_idx * w_width
                rects[m] = (QRectF(x, 0, w_width - 1.0, 100.0), False)
                white_pos[m] = x
                w_idx += 1
        for m in range(21, 109):
            if (m % 12) not in self.WHITE_SEMITONES:
                x = white_pos.get(m - 1, 0.0) + w_width - (b_width / 2.0)
                rects[m] = (QRectF(x, 0, b_width, 60.0), True)
        return rects

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), float(self.height())
        hit_y = h - 6.0

        # Arka plan gradyanı
        bg_grad = QLinearGradient(0, 0, 0, h)
        bg_grad.setColorAt(0.0, QColor(14, 14, 20))
        bg_grad.setColorAt(1.0, QColor(22, 22, 32))
        painter.fillRect(self.rect(), bg_grad)

        key_rects = self._compute_key_geometry()

        # Dikey tuş şeritleri ve Oktav (C) kılavuz çizgileri
        for m in range(21, 109):
            if m not in key_rects:
                continue
            kr, is_black = key_rects[m]
            if is_black:
                painter.fillRect(QRectF(kr.left(), 0, kr.width(), hit_y), QColor(255, 255, 255, 4))
            if m % 12 == 0:
                painter.setPen(QPen(QColor(110, 130, 165, 55), 1.0, Qt.PenStyle.DashLine))
                painter.drawLine(QPointF(kr.left(), 0), QPointF(kr.left(), hit_y))
                painter.setPen(QColor(120, 140, 175, 110))
                painter.setFont(QFont("Sans", 7, QFont.Weight.Bold))
                painter.drawText(QRectF(kr.left() + 2, 4, 28, 14), Qt.AlignmentFlag.AlignLeft, midi_to_spn(m))

        # Yatay zaman ızgara çizgileri (her 0.5 saniyede bir)
        px_per_sec = hit_y / max(0.4, self.lookahead_sec)
        first_grid_t = np.ceil(self.current_time * 2.0) / 2.0
        t_g = first_grid_t
        painter.setPen(QPen(QColor(255, 255, 255, 15), 1.0))
        while t_g <= self.current_time + self.lookahead_sec:
            gy = hit_y - (t_g - self.current_time) * px_per_sec
            if 0 <= gy <= hit_y:
                painter.drawLine(QPointF(0, gy), QPointF(w, gy))
            t_g += 0.5

        # Sağ kenarda Sustain Pedal (CC64) zaman şeritleri
        vis_start = self.current_time - 0.1
        vis_end = self.current_time + self.lookahead_sec
        for sp in self.pedal_spans:
            if sp.get("pedal") != "sustain":
                continue
            if sp["end"] < vis_start or sp["start"] > vis_end:
                continue
            y_bottom = hit_y - max(0.0, sp["start"] - self.current_time) * px_per_sec
            y_top = hit_y - min(self.lookahead_sec, sp["end"] - self.current_time) * px_per_sec
            bar_h = max(4.0, y_bottom - y_top)
            ped_rect = QRectF(w - 10.0, y_top, 6.0, bar_h)
            painter.setBrush(QColor(255, 209, 102, 130))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(ped_rect, 3, 3)

        # Kayan Nota Blokları (Önce beyaz tuşlar, sonra siyah tuşlar)
        font_note = QFont("Sans", 7, QFont.Weight.Bold)
        painter.setFont(font_note)

        for pass_black in (False, True):
            for nb in self.note_bars:
                if nb["end"] < vis_start or nb["start"] > vis_end:
                    continue
                if nb["is_black"] != pass_black:
                    continue
                m = nb["note"]
                if m not in key_rects:
                    continue
                kr, is_black = key_rects[m]

                dt_start = nb["start"] - self.current_time
                dt_end = nb["end"] - self.current_time
                y_bottom = min(hit_y, hit_y - dt_start * px_per_sec)
                y_top = max(-10.0, hit_y - dt_end * px_per_sec)
                box_h = max(7.0, y_bottom - y_top)

                pad_x = 1.2 if not is_black else 0.6
                n_rect = QRectF(kr.left() + pad_x, y_top, max(4.0, kr.width() - 2 * pad_x), box_h)

                is_hitting_now = (nb["start"] <= self.current_time + 0.03 and nb["end"] >= self.current_time - 0.02)
                tol_sec = getattr(self, "tolerance_sec", 0.20)
                is_waiting_target = (m in self.waiting_target_notes and abs(nb["start"] - self.current_time) <= tol_sec)

                if is_waiting_target:
                    c_top = QColor(255, 225, 120)
                    c_bot = QColor(245, 158, 11)
                    border_col = QColor(255, 255, 255)
                elif nb["staff"] == 1:
                    # Sağ El: Mavi / Turkuaz
                    if is_black:
                        c_top = QColor(0, 150, 199) if not is_hitting_now else QColor(144, 224, 239)
                        c_bot = QColor(2, 62, 138) if not is_hitting_now else QColor(0, 180, 216)
                    else:
                        c_top = QColor(72, 202, 228) if not is_hitting_now else QColor(202, 240, 248)
                        c_bot = QColor(0, 119, 182) if not is_hitting_now else QColor(72, 202, 228)
                    border_col = QColor(180, 245, 255) if is_hitting_now else QColor(15, 25, 40)
                else:
                    # Sol El: Zümrüt Yeşili
                    if is_black:
                        c_top = QColor(4, 167, 119) if not is_hitting_now else QColor(152, 245, 225)
                        c_bot = QColor(2, 95, 70) if not is_hitting_now else QColor(6, 214, 160)
                    else:
                        c_top = QColor(6, 214, 160) if not is_hitting_now else QColor(195, 255, 235)
                        c_bot = QColor(15, 138, 105) if not is_hitting_now else QColor(6, 214, 160)
                    border_col = QColor(210, 255, 240) if is_hitting_now else QColor(15, 35, 25)

                grad = QLinearGradient(n_rect.left(), n_rect.top(), n_rect.right(), n_rect.bottom())
                grad.setColorAt(0.0, c_top)
                grad.setColorAt(1.0, c_bot)

                painter.setBrush(grad)
                painter.setPen(QPen(border_col, 1.5 if (is_hitting_now or is_waiting_target) else 1.0))
                painter.drawRoundedRect(n_rect, 4.0, 4.0)

                if box_h >= 16.0 and n_rect.width() >= 10.0:
                    f_num = nb.get("finger", 0)
                    lbl_bar = f"{midi_to_spn(m)} [{f_num}]" if (f_num and box_h >= 28.0) else (str(f_num) if f_num else midi_to_spn(m))
                    painter.setPen(QColor(10, 15, 20) if (is_hitting_now or is_waiting_target) else QColor(245, 250, 255))
                    painter.drawText(
                        n_rect.adjusted(1, 1, -1, -3),
                        Qt.AlignmentFlag.AlignBottom | Qt.AlignmentFlag.AlignHCenter,
                        lbl_bar
                    )

        # Vuruş Çizgisi (Strike Line) ve Aktif Tuş Parlaması
        strike_grad = QLinearGradient(0, hit_y - 3, 0, h)
        strike_grad.setColorAt(0.0, QColor(72, 202, 228, 190))
        strike_grad.setColorAt(1.0, QColor(0, 119, 182, 60))
        painter.fillRect(QRectF(0, hit_y - 2, w, 6.0), strike_grad)

        for m in self.active_user_notes:
            if m in key_rects:
                kr, _ = key_rects[m]
                glow_col = QColor(239, 71, 111, 210) if m in self.wrong_user_notes else QColor(6, 214, 160, 220)
                painter.setBrush(glow_col)
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawRoundedRect(QRectF(kr.left(), hit_y - 7.0, kr.width(), 10.0), 3, 3)



    def mousePressEvent(self, event):
        self.clicked_anywhere.emit()
        super().mousePressEvent(event)

    def wheelEvent(self, event):
        delta_sec = -0.35 if event.angleDelta().y() > 0 else 0.35
        self.seek_delta_requested.emit(delta_sec)
        event.accept()


class WaterfallFlowWidget(QWidget):
    settings_changed = pyqtSignal()

    def __init__(self, studio_ref):
        super().__init__()
        self.studio = studio_ref
        self.piece_data = None
        self.is_running = False
        self.is_paused = False
        self.current_sec = 0.0
        self.total_sec = 1.0
        self.last_tick_perf = 0.0
        self.step_idx = 0
        self.triggered_event_indices = set()
        self.waiting_for_user = False
        self.satisfied_notes_in_step = set()
        self.waiting_target_pedals = set()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 2)
        layout.setSpacing(4)
        self.main_layout = layout

        # Akış Modu Üst Ayar Ekranı (Tam ekranda gizlenebilen ve kayarak açılan tüm üst bar)
        self.wf_controls_widget = QWidget()
        self.wf_controls_widget.setObjectName("wfControlsWidget")
        self.wf_controls_widget.setStyleSheet(
            "#wfControlsWidget { background-color: #1a1a24; border-bottom: 2px solid #3a3a4c; border-radius: 4px; padding: 2px; }"
        )
        controls_vl = QVBoxLayout(self.wf_controls_widget)
        controls_vl.setContentsMargins(4, 2, 4, 2)
        controls_vl.setSpacing(3)

        top_bar = QHBoxLayout()
        top_bar.setSpacing(5)

        btn_load = QPushButton("📂 Parça Yükle")
        btn_load.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_load.setStyleSheet("background-color: #2a9d8f; color: white; font-weight: bold;")
        btn_load.clicked.connect(self.studio.load_piece_for_education)
        top_bar.addWidget(btn_load)

        self.cmb_wf_library = QComboBox()
        self.cmb_wf_library.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_wf_library.setMinimumWidth(120)
        self.cmb_wf_library.setToolTip("pieces klasöründeki içe aktarılmış parçalar")
        self.cmb_wf_library.activated.connect(self.studio.on_wf_library_piece_selected)
        top_bar.addWidget(self.cmb_wf_library)

        btn_rec = QPushButton("🎵 Seçili Kayıt")
        btn_rec.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_rec.clicked.connect(self.studio.load_selected_recording_for_education)
        top_bar.addWidget(btn_rec)

        self.btn_start_pause = QPushButton("▶ Başlat")
        self.btn_start_pause.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_start_pause.setStyleSheet("background-color: #0078d7; color: white; font-weight: bold;")
        self.btn_start_pause.clicked.connect(self.toggle_start_pause)
        top_bar.addWidget(self.btn_start_pause)

        btn_stop = QPushButton("⏹ Başa Sar")
        btn_stop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_stop.clicked.connect(self.stop_and_reset)
        top_bar.addWidget(btn_stop)

        top_bar.addWidget(QLabel("Mod:"))
        self.cmb_mode = QComboBox()
        self.cmb_mode.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_mode.addItems([
            "🎯 Beklemeli Pratik (Adım Adım)",
            "🌊 Akıcı Eşlik (Canlı Akış)",
            "🔊 Otomatik Oynat (Önizleme)"
        ])
        self.cmb_mode.currentIndexChanged.connect(self._on_mode_or_hand_changed)
        top_bar.addWidget(self.cmb_mode)

        top_bar.addWidget(QLabel("El:"))
        self.cmb_hand = QComboBox()
        self.cmb_hand.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_hand.addItems([
            "İki El Birlikte",
            "Sadece Sağ El (Sol Oto)",
            "Sadece Sol El (Sağ Oto)"
        ])
        self.cmb_hand.currentIndexChanged.connect(self._on_mode_or_hand_changed)
        top_bar.addWidget(self.cmb_hand)

        top_bar.addWidget(QLabel("Pedal:"))
        self.cmb_pedal = QComboBox()
        self.cmb_pedal.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_pedal.addItems([
            "Pedal Rehberi (Görsel + Serbest)",
            "Pedal Zorunlu (Pedala Basmayı Bekle)",
            "Otomatik Pedal (Program Basar)"
        ])
        self.cmb_pedal.currentIndexChanged.connect(self._on_mode_or_hand_changed)
        top_bar.addWidget(self.cmb_pedal)

        top_bar.addWidget(QLabel("Görünüm:"))
        self.spn_lookahead = QSpinBox()
        self.spn_lookahead.setRange(1000, 6000)
        self.spn_lookahead.setSingleStep(250)
        self.spn_lookahead.setValue(2800)
        self.spn_lookahead.setSuffix(" ms")
        self.spn_lookahead.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_lookahead.valueChanged.connect(self._on_lookahead_changed)
        top_bar.addWidget(self.spn_lookahead)

        top_bar.addWidget(QLabel("Hız:"))
        self.spn_tempo = QSpinBox()
        self.spn_tempo.setRange(25, 300)
        self.spn_tempo.setSingleStep(5)
        self.spn_tempo.setValue(100)
        self.spn_tempo.setSuffix(" %")
        self.spn_tempo.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_tempo.valueChanged.connect(self._on_tempo_changed)
        top_bar.addWidget(self.spn_tempo)

        btn_wf_report = QPushButton("📊 Karne")
        btn_wf_report.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_wf_report.setStyleSheet("background-color: #6d597a; color: white; font-weight: bold;")
        btn_wf_report.clicked.connect(self.studio.show_performance_report_dialog)
        top_bar.addWidget(btn_wf_report)

        # Sabitleme Butonu (Normal modda gizli, tam ekranda görünür)
        self.btn_pin = QPushButton("📌 Sabitle")
        self.btn_pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_pin.setStyleSheet("font-size: 11px; padding: 3px 8px; font-weight: bold; background-color: #0077b6; color: white;")
        self.btn_pin.setVisible(False)
        top_bar.addWidget(self.btn_pin)

        # Klavye Gizleme Butonu (Normal modda kesinlikle gizli, sadece tam ekranda görünür!)
        self.btn_wf_piano = QPushButton("⌨ Klavye Gizle")
        self.btn_wf_piano.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_wf_piano.setVisible(False)
        self.btn_wf_piano.clicked.connect(self.studio.toggle_piano_visibility)
        if not hasattr(self.studio, "_piano_toggle_buttons"):
            self.studio._piano_toggle_buttons = []
        if self.btn_wf_piano not in self.studio._piano_toggle_buttons:
            self.studio._piano_toggle_buttons.append(self.btn_wf_piano)
        top_bar.addWidget(self.btn_wf_piano)

        btn_wf_fs = QPushButton("⛶ Tam Ekran")
        btn_wf_fs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_wf_fs.clicked.connect(self.studio.toggle_canvas_fullscreen)
        if not hasattr(self.studio, "_fullscreen_buttons"):
            self.studio._fullscreen_buttons = []
        if btn_wf_fs not in self.studio._fullscreen_buttons:
            self.studio._fullscreen_buttons.append(btn_wf_fs)
        top_bar.addWidget(btn_wf_fs)

        controls_vl.addLayout(top_bar)

        loop_bar = QHBoxLayout()
        loop_bar.setSpacing(5)
        self.chk_wf_loop = QCheckBox("🔁 A-B Döngü")
        self.chk_wf_loop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_wf_loop.toggled.connect(lambda _: self.studio.on_ab_loop_controls_changed(from_waterfall=True))
        loop_bar.addWidget(self.chk_wf_loop)

        loop_bar.addWidget(QLabel("A:"))
        self.spn_wf_loop_a = QSpinBox()
        self.spn_wf_loop_a.setRange(1, 9999)
        self.spn_wf_loop_a.setValue(1)
        self.spn_wf_loop_a.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_wf_loop_a.valueChanged.connect(lambda _: self.studio.on_ab_loop_controls_changed(from_waterfall=True))
        loop_bar.addWidget(self.spn_wf_loop_a)

        btn_wf_set_a = QPushButton("[A Seç]")
        btn_wf_set_a.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_wf_set_a.clicked.connect(lambda: self.spn_wf_loop_a.setValue(max(1, self.step_idx + 1)))
        loop_bar.addWidget(btn_wf_set_a)

        loop_bar.addWidget(QLabel("B:"))
        self.spn_wf_loop_b = QSpinBox()
        self.spn_wf_loop_b.setRange(2, 9999)
        self.spn_wf_loop_b.setValue(16)
        self.spn_wf_loop_b.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_wf_loop_b.valueChanged.connect(lambda _: self.studio.on_ab_loop_controls_changed(from_waterfall=True))
        loop_bar.addWidget(self.spn_wf_loop_b)

        btn_wf_set_b = QPushButton("[B Seç]")
        btn_wf_set_b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_wf_set_b.clicked.connect(lambda: self.spn_wf_loop_b.setValue(max(self.spn_wf_loop_a.value() + 1, self.step_idx + 1)))
        loop_bar.addWidget(btn_wf_set_b)

        self.chk_wf_speed_up = QCheckBox("🚀 +%5/tur")
        self.chk_wf_speed_up.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_wf_speed_up.toggled.connect(lambda _: self.studio.on_ab_loop_controls_changed(from_waterfall=True))
        loop_bar.addWidget(self.chk_wf_speed_up)

        loop_bar.addWidget(QLabel("Hedef:"))
        self.spn_wf_target_tempo = QSpinBox()
        self.spn_wf_target_tempo.setRange(50, 250)
        self.spn_wf_target_tempo.setSingleStep(5)
        self.spn_wf_target_tempo.setValue(100)
        self.spn_wf_target_tempo.setSuffix(" %")
        self.spn_wf_target_tempo.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_wf_target_tempo.valueChanged.connect(lambda _: self.studio.on_ab_loop_controls_changed(from_waterfall=True))
        loop_bar.addWidget(self.spn_wf_target_tempo)

        loop_bar.addWidget(QLabel("| Döngü Profili:"))
        self.cmb_wf_ab_profile = QComboBox()
        self.cmb_wf_ab_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_wf_ab_profile.setMinimumWidth(110)
        self.cmb_wf_ab_profile.activated.connect(lambda _: self.studio.on_ab_profile_selected(from_waterfall=True))
        loop_bar.addWidget(self.cmb_wf_ab_profile)

        self.inp_wf_ab_prof_name = QLineEdit()
        self.inp_wf_ab_prof_name.setPlaceholderText("Bölge adı...")
        self.inp_wf_ab_prof_name.setMaximumWidth(95)
        self.inp_wf_ab_prof_name.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        loop_bar.addWidget(self.inp_wf_ab_prof_name)

        btn_wf_save_ab = QPushButton("💾")
        btn_wf_save_ab.setToolTip("Mevcut A-B döngüsünü bu parçaya özel profil olarak kaydet")
        btn_wf_save_ab.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_wf_save_ab.clicked.connect(lambda: self.studio.save_ab_profile_for_current_piece(from_waterfall=True))
        loop_bar.addWidget(btn_wf_save_ab)

        btn_wf_del_ab = QPushButton("🗑️")
        btn_wf_del_ab.setToolTip("Seçili A-B döngü profilini sil")
        btn_wf_del_ab.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_wf_del_ab.clicked.connect(lambda: self.studio.delete_ab_profile_for_current_piece(from_waterfall=True))
        loop_bar.addWidget(btn_wf_del_ab)

        loop_bar.addStretch()
        controls_vl.addLayout(loop_bar)

        info_bar = QHBoxLayout()
        self.lbl_status = QLabel("🎼 Parça bekleniyor...")
        self.lbl_status.setStyleSheet("color: #ffd166; font-weight: bold;")
        info_bar.addWidget(self.lbl_status, 1)

        self.pbar_timeline = QProgressBar()
        self.pbar_timeline.setRange(0, 1000)
        self.pbar_timeline.setValue(0)
        self.pbar_timeline.setMaximumWidth(280)
        self.pbar_timeline.setFormat("0.0 / 0.0 sn (%0)")
        self.pbar_timeline.setStyleSheet(
            "QProgressBar { border: 1px solid #454555; border-radius: 4px; background-color: #15151a; "
            "text-align: center; color: #ffffff; font-weight: bold; min-height: 18px; } "
            "QProgressBar::chunk { background-color: #00b4d8; border-radius: 3px; }"
        )
        info_bar.addWidget(self.pbar_timeline)
        controls_vl.addLayout(info_bar)

        layout.addWidget(self.wf_controls_widget)

        self.dockable_wf_controls = DockableSlidePanel(
            self.wf_controls_widget, self.main_layout, 'layout', 0, self, 'top', self.btn_pin,
            initial_pinned=True, hide_pin_in_normal_mode=True
        )

        self.canvas = WaterfallCanvasWidget(self.studio.piano_widget)
        if hasattr(self.studio, "get_note_press_tolerance_sec"):
            self.canvas.tolerance_sec = self.studio.get_note_press_tolerance_sec()
        self.canvas.seek_delta_requested.connect(self.seek_by_delta)
        self.canvas.clicked_anywhere.connect(self.studio.clear_all_focus)
        layout.addWidget(self.canvas, 1)

        self.timer = QTimer(self)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self._tick)

    def apply_saved_preferences(self, lookahead_ms: int, mode_idx: int, hand_idx: int, pedal_idx: int = 0, tempo_pct: int = 100):
        self.spn_lookahead.blockSignals(True)
        self.spn_lookahead.setValue(int(np.clip(lookahead_ms, 1000, 6000)))
        self.spn_lookahead.blockSignals(False)
        self.canvas.lookahead_sec = self.spn_lookahead.value() / 1000.0
        if hasattr(self.studio, "get_note_press_tolerance_sec"):
            self.canvas.tolerance_sec = self.studio.get_note_press_tolerance_sec()

        self.cmb_mode.blockSignals(True)
        self.cmb_mode.setCurrentIndex(int(np.clip(mode_idx, 0, 2)))
        self.cmb_mode.blockSignals(False)

        self.cmb_hand.blockSignals(True)
        self.cmb_hand.setCurrentIndex(int(np.clip(hand_idx, 0, 2)))
        self.cmb_hand.blockSignals(False)

        self.cmb_pedal.blockSignals(True)
        self.cmb_pedal.setCurrentIndex(int(np.clip(pedal_idx, 0, 2)))
        self.cmb_pedal.blockSignals(False)

        self.spn_tempo.blockSignals(True)
        self.spn_tempo.setValue(int(np.clip(tempo_pct, 25, 300)))
        self.spn_tempo.blockSignals(False)

    def _on_lookahead_changed(self, val: int):
        self.canvas.lookahead_sec = max(0.8, val / 1000.0)
        self.canvas.update()
        self.settings_changed.emit()

    def _on_mode_or_hand_changed(self, _idx: int):
        self.waiting_for_user = False
        self.satisfied_notes_in_step.clear()
        self.canvas.waiting_target_notes.clear()
        self.studio._release_all_auto_hand_notes()
        self.settings_changed.emit()
        self.canvas.update()
        self.studio.clear_all_focus()

    def _on_tempo_changed(self, val: int):
        if hasattr(self.studio, "spn_edu_tempo_pct") and self.studio.spn_edu_tempo_pct.value() != val:
            self.studio.spn_edu_tempo_pct.setValue(val)

    def load_piece_data(self, piece_data: dict):
        self.stop_and_reset()
        self.piece_data = piece_data
        if not piece_data or not piece_data.get("events"):
            self.canvas.set_visual_data([], [], 1.0)
            self.lbl_status.setText("🎼 Parça bekleniyor...")
            return

        note_bars = []
        white_semi = WaterfallCanvasWidget.WHITE_SEMITONES
        max_end = 1.0
        for ev in piece_data["events"]:
            if ev.get("type") == "note_on":
                st = float(ev["time"])
                dur = max(0.05, float(ev.get("dur", 0.25)))
                end_t = st + dur
                if end_t > max_end:
                    max_end = end_t
                m = int(ev["note"])
                note_bars.append({
                    "note": m,
                    "start": st,
                    "end": end_t,
                    "dur": dur,
                    "vel": int(ev.get("vel", 85)),
                    "staff": int(ev.get("staff", 1 if m >= 60 else 2)),
                    "is_black": (m % 12) not in white_semi,
                    "finger": int(ev.get("finger", 0))
                })

        self.total_sec = max_end + 0.5
        total_st = max(2, len(piece_data.get("steps", [])))
        self.spn_wf_loop_a.setMaximum(total_st)
        self.spn_wf_loop_b.setMaximum(total_st)
        self.spn_wf_loop_a.setValue(1)
        self.spn_wf_loop_b.setValue(total_st)
        self.canvas.set_visual_data(note_bars, piece_data.get("pedal_spans", []), self.total_sec)
        self.lbl_status.setText(f"🎮 Yüklendi: {piece_data['title']} ({len(piece_data.get('steps', []))} Adım)")
        self._update_progress_ui()

    def _get_step_user_and_auto(self, step: dict):
        h_idx = self.cmb_hand.currentIndex()
        if h_idx == 1:
            return set(step["rh"]), set(step["lh"])
        elif h_idx == 2:
            return set(step["lh"]), set(step["rh"])
        return set(step["all"]), set()

    def toggle_start_pause(self):
        if not self.piece_data or not self.piece_data.get("steps"):
            QMessageBox.information(self, "Bilgi", "Önce '📂 Parça Yükle' veya '🎵 Seçili Kayıt' ile bir parça yükleyin.")
            self.studio.clear_all_focus()
            return
        if self.is_running and not self.is_paused:
            self.is_paused = True
            self.timer.stop()
            self.studio._clean_all_hanging_voices()
            self.btn_start_pause.setText("▶ Devam Et")
            self.lbl_status.setText(f"⏸ Duraklatıldı ({self.current_sec:.1f} sn)")
        else:
            if not self.is_running:
                self.is_running = True
                if self.current_sec >= self.total_sec - 0.1:
                    self.current_sec = 0.0
                    self.step_idx = 0
                    self.triggered_event_indices.clear()
            self.is_paused = False
            self.last_tick_perf = time.perf_counter()
            self.btn_start_pause.setText("⏸ Duraklat")
            self.timer.start()
        self.studio.clear_all_focus()

    def stop_and_reset(self):
        self.timer.stop()
        self.is_running = False
        self.is_paused = False
        self.waiting_for_user = False
        self.current_sec = 0.0
        self.step_idx = 0
        self.triggered_event_indices.clear()
        self.satisfied_notes_in_step.clear()
        self.canvas.current_time = 0.0
        self.canvas.waiting_target_notes.clear()
        self.canvas.wrong_user_notes.clear()
        self.btn_start_pause.setText("▶ Başlat")
        self.studio._clean_all_hanging_voices()
        self.studio.piano_widget.clear_education_highlights()
        self._update_progress_ui()
        self.canvas.update()
        self.studio.clear_all_focus()

    def seek_by_delta(self, delta_sec: float):
        if not self.piece_data:
            return
        self.current_sec = float(np.clip(self.current_sec + delta_sec, 0.0, self.total_sec))
        self.canvas.current_time = self.current_sec
        self.waiting_for_user = False
        self.satisfied_notes_in_step.clear()
        self.canvas.waiting_target_notes.clear()
        steps = self.piece_data.get("steps", [])
        self.step_idx = 0
        for i, st in enumerate(steps):
            if st["time"] < self.current_sec - 0.02:
                self.step_idx = i + 1
            else:
                break
        events = self.piece_data.get("events", [])
        self.triggered_event_indices = {i for i, ev in enumerate(events) if ev["time"] < self.current_sec - 0.01}
        self.studio._clean_all_hanging_voices()
        self._update_progress_ui()
        self.canvas.update()

    def _update_progress_ui(self):
        pct_1000 = int(np.clip((self.current_sec / max(0.1, self.total_sec)) * 1000, 0, 1000))
        self.pbar_timeline.setValue(pct_1000)
        self.pbar_timeline.setFormat(f"{self.current_sec:.1f} / {self.total_sec:.1f} sn (%{pct_1000 // 10})")

    def _tick(self):
        if not self.is_running or self.is_paused or not self.piece_data:
            return
        now = time.perf_counter()
        dt = min(0.08, now - self.last_tick_perf)
        self.last_tick_perf = now
        speed_ratio = max(0.25, self.spn_tempo.value() / 100.0)
        mode_idx = self.cmb_mode.currentIndex()  # 0: Beklemeli, 1: Akıcı, 2: Oto-Oynat
        steps = self.piece_data.get("steps", [])
        events = self.piece_data.get("events", [])

        if mode_idx == 0:
            # Beklemeli Pratik Modu
            if self.waiting_for_user:
                self.canvas.update()
                return
            next_time = self.current_sec + dt * speed_ratio
            if self.step_idx < len(steps):
                target_step = steps[self.step_idx]
                st_time = float(target_step["time"])
                if next_time >= st_time:
                    self.current_sec = st_time
                    self.canvas.current_time = st_time
                    u_notes, auto_notes = self._get_step_user_and_auto(target_step)
                    step_pedals_raw = target_step.get("pedals", {})
                    step_pedal_vals = target_step.get("pedal_vals", {})
                    ped_mode_idx = self.cmb_pedal.currentIndex()
                    if ped_mode_idx == 2:
                        self.studio._trigger_auto_step_pedals(step_pedals_raw, step_pedal_vals)
                        self.waiting_target_pedals = set()
                    else:
                        self.waiting_target_pedals = set(step_pedals_raw.keys()) if ped_mode_idx == 1 else set()
                        for pk, pw in self.studio.lbl_pedals.items():
                            if pk in step_pedals_raw:
                                pw.set_edu_visual(target=True, guide=False, correct=self.studio.pedal_states.get(pk, False), wrong=False, progress=0.0, extra_text="Bas")
                            else:
                                pw.reset_edu()

                    if auto_notes:
                        self.studio._trigger_auto_hand_notes(
                            auto_notes, target_step.get("durs", {}), target_step.get("vels", {}), speed_ratio
                        )
                    if u_notes:
                        rem_notes = u_notes - self.satisfied_notes_in_step
                        pedal_ok = not self.waiting_target_pedals or all(self.studio.pedal_states.get(pk, False) for pk in self.waiting_target_pedals)
                        if not rem_notes and pedal_ok:
                            self.step_idx += 1
                            self.satisfied_notes_in_step.clear()
                            self.waiting_target_pedals.clear()
                            self.canvas.waiting_target_notes.clear()
                            self.last_tick_perf = time.perf_counter()
                        else:
                            self.waiting_for_user = True
                            self.canvas.waiting_target_notes = set(rem_notes if rem_notes else u_notes)
                            f_map = target_step.get("fingers", {})
                            spn_s = " + ".join(f"{midi_to_spn(n)}({f_map[n]})" if n in f_map else midi_to_spn(n) for n in sorted(u_notes))
                            ped_hint = f" + 🦶 {', '.join(p.upper() for p in step_pedals_raw)}" if step_pedals_raw else ""
                            self.lbl_status.setText(f"🟡 Beklenen (Adım {self.step_idx + 1}/{len(steps)}): {spn_s}{ped_hint}")
                            self.studio.metrics_tracker.mark_step_ready()
                            self.studio.piano_widget.set_education_highlights(
                                guide=set(), target=rem_notes if rem_notes else u_notes, correct=self.satisfied_notes_in_step, wrong=set(), hold_progress={}, fingers=f_map
                            )
                            self._update_progress_ui()
                            self.canvas.update()
                            return
                    else:
                        self.step_idx += 1
            self.current_sec = next_time
        elif mode_idx == 1:
            # Akıcı Eşlik Modu
            self.current_sec += dt * speed_ratio
            ped_mode_idx = self.cmb_pedal.currentIndex()
            while self.step_idx < len(steps) and steps[self.step_idx]["time"] <= self.current_sec:
                st = steps[self.step_idx]
                if ped_mode_idx == 2:
                    self.studio._trigger_auto_step_pedals(st.get("pedals", {}), st.get("pedal_vals", {}))
                else:
                    for pk, pw in self.studio.lbl_pedals.items():
                        if pk in st.get("pedals", {}):
                            pw.set_edu_visual(target=True, guide=False, correct=self.studio.pedal_states.get(pk, False), wrong=False, progress=0.0, extra_text="Bas")
                        else:
                            pw.reset_edu()
                u_notes, auto_notes = self._get_step_user_and_auto(st)
                if auto_notes:
                    self.studio._trigger_auto_hand_notes(
                        auto_notes, st.get("durs", {}), st.get("vels", {}), speed_ratio
                    )
                self.studio.piano_widget.set_education_highlights(
                    guide=set(), target=u_notes, correct=set(), wrong=self.canvas.wrong_user_notes, hold_progress={}, fingers=st.get("fingers", {})
                )
                self.step_idx += 1
        else:
            # Otomatik Oynat (Önizleme) Modu
            self.current_sec += dt * speed_ratio
            for idx_e, ev in enumerate(events):
                if idx_e in self.triggered_event_indices:
                    continue
                if ev["time"] <= self.current_sec:
                    self.triggered_event_indices.add(idx_e)
                    etype = ev.get("type")
                    if etype == "note_on":
                        self.studio.trigger_note(ev["note"], True, ev.get("vel", 85), from_sequencer=True)
                    elif etype == "note_off":
                        self.studio.trigger_note(ev["note"], False, 0, from_sequencer=True)
                    elif etype == "cc":
                        self.studio.on_sequencer_cc_event(ev["cc"], ev["val"])
                else:
                    break

        if self.chk_wf_loop.isChecked() and steps:
            idx_a = max(0, min(len(steps) - 1, self.spn_wf_loop_a.value() - 1))
            idx_b = max(idx_a, min(len(steps) - 1, self.spn_wf_loop_b.value() - 1))
            end_loop_sec = float(steps[idx_b]["time"]) + max(steps[idx_b].get("durs", {}).values(), default=0.35)
            if self.step_idx > idx_b or self.current_sec >= end_loop_sec:
                if self.chk_wf_speed_up.isChecked():
                    cur_t = self.spn_tempo.value()
                    tgt_t = self.spn_wf_target_tempo.value()
                    if cur_t < tgt_t:
                        self.spn_tempo.setValue(min(tgt_t, cur_t + 5))
                start_loop_sec = float(steps[idx_a]["time"])
                self.current_sec = start_loop_sec
                self.canvas.current_time = start_loop_sec
                self.step_idx = idx_a
                self.waiting_for_user = False
                self.satisfied_notes_in_step.clear()
                self.canvas.waiting_target_notes.clear()
                self.triggered_event_indices = {i for i, ev in enumerate(events) if ev["time"] < start_loop_sec - 0.01}
                self.studio._clean_all_hanging_voices()
                self.lbl_status.setText(f"🔁 A-B Döngüsü (Adım {idx_a + 1} -> {idx_b + 1}) | Hız: %{self.spn_tempo.value()}")

        self.canvas.current_time = self.current_sec
        self._update_progress_ui()
        self.canvas.update()

        if self.current_sec >= self.total_sec:
            self.stop_and_reset()
            rep = self.studio.metrics_tracker.build_summary_dict()
            self.lbl_status.setText(f"🎉 Tamamlandı! Not: {rep['grade']} | Doğruluk: %{rep['note_acc']:.0f}")

    def on_user_note_event(self, midi_note: int, pressed: bool, user_vel: int = 85):
        if pressed:
            self.canvas.active_user_notes.add(midi_note)
            if not self.is_running or self.is_paused or not self.piece_data:
                return

            mode_idx = self.cmb_mode.currentIndex()
            steps = self.piece_data.get("steps", [])
            tol_sec = self.studio.get_note_press_tolerance_sec() if hasattr(self.studio, "get_note_press_tolerance_sec") else 0.20

            if mode_idx == 0:
                # 🎯 Beklemeli Pratik Modu
                curr_st = steps[self.step_idx] if (0 <= self.step_idx < len(steps)) else {}
                if not curr_st:
                    return

                u_notes, _ = self._get_step_user_and_auto(curr_st)
                f_map = curr_st.get("fingers", {})
                tgt_vel = curr_st.get("vels", {}).get(midi_note, 85)
                st_time = float(curr_st.get("time", 0.0))

                # Tolerans: Bekleme esnasında veya vuruş çizgisine tolerans penceresi (tol_sec) dahilinde erken/geç basım
                is_within_tol = self.waiting_for_user or (abs(st_time - self.current_sec) <= tol_sec)

                if is_within_tol and (midi_note in u_notes):
                    dt_ms = (self.current_sec - st_time) * 1000.0 if not self.waiting_for_user else None
                    fb = self.studio.metrics_tracker.record_hit(True, user_vel, tgt_vel, timing_delta_ms=dt_ms)
                    self.canvas.wrong_user_notes.discard(midi_note)
                    self.satisfied_notes_in_step.add(midi_note)
                    rem = u_notes - self.satisfied_notes_in_step
                    self.studio.piano_widget.set_education_highlights(
                        guide=set(), target=rem, correct=self.satisfied_notes_in_step, wrong=set(), hold_progress={}, fingers=f_map
                    )
                    if not rem:
                        if self.waiting_target_pedals and not all(self.studio.pedal_states.get(pk, False) for pk in self.waiting_target_pedals):
                            miss_p = ", ".join(pk.upper() for pk in self.waiting_target_pedals if not self.studio.pedal_states.get(pk, False))
                            self.lbl_status.setText(f"🦶 Devam etmek için pedala da basın: {miss_p}")
                        else:
                            self.waiting_for_user = False
                            self.canvas.waiting_target_notes.clear()
                            self.waiting_target_pedals.clear()
                            self.step_idx += 1
                            self.satisfied_notes_in_step.clear()
                            self.last_tick_perf = time.perf_counter()
                            self.lbl_status.setText(f"✅ {fb}")
                else:
                    self.studio.metrics_tracker.record_hit(False, user_vel, tgt_vel)
                    self.canvas.wrong_user_notes.add(midi_note)
                    self.studio.piano_widget.edu_wrong_notes.add(midi_note)
                    self.studio.piano_widget.request_redraw()

            elif mode_idx == 1:
                # 🌊 Akıcı Eşlik Modu
                matched_step = None
                min_dt = float("inf")
                best_tgt_vel = 85

                for st in steps:
                    st_t = float(st.get("time", 0.0))
                    u_n, _ = self._get_step_user_and_auto(st)
                    if midi_note in u_n:
                        n_dur = max(0.08, st.get("durs", {}).get(midi_note, 0.35))
                        if (st_t - tol_sec) <= self.current_sec <= (st_t + n_dur + tol_sec):
                            dt = abs(self.current_sec - st_t)
                            if dt < min_dt:
                                min_dt = dt
                                matched_step = st
                                best_tgt_vel = st.get("vels", {}).get(midi_note, 85)

                if matched_step is not None:
                    dt_ms = (self.current_sec - float(matched_step.get("time", self.current_sec))) * 1000.0
                    fb = self.studio.metrics_tracker.record_hit(True, user_vel, best_tgt_vel, timing_delta_ms=dt_ms)
                    self.canvas.wrong_user_notes.discard(midi_note)
                    self.studio.piano_widget.edu_wrong_notes.discard(midi_note)
                    self.studio.piano_widget.edu_correct_notes.add(midi_note)
                    self.lbl_status.setText(f"🌊 {fb}")
                    self.studio.piano_widget.request_redraw()
                else:
                    self.studio.metrics_tracker.record_hit(False, user_vel, 85)
                    self.canvas.wrong_user_notes.add(midi_note)
                    self.studio.piano_widget.edu_wrong_notes.add(midi_note)
                    self.lbl_status.setText(f"❌ Hatalı Nota: {midi_to_spn(midi_note)}")
                    self.studio.piano_widget.request_redraw()
        else:
            self.canvas.active_user_notes.discard(midi_note)
            self.canvas.wrong_user_notes.discard(midi_note)
            self.studio.piano_widget.edu_wrong_notes.discard(midi_note)
            self.studio.piano_widget.request_redraw()
        self.canvas.update()

    def on_user_pedal_event(self, p_type: str, is_down: bool):
        if not self.is_running or self.is_paused:
            return
        if is_down and self.cmb_mode.currentIndex() == 0 and self.waiting_for_user and self.waiting_target_pedals:
            rem = self.canvas.waiting_target_notes - self.satisfied_notes_in_step
            if not rem and all(self.studio.pedal_states.get(pk, False) for pk in self.waiting_target_pedals):
                self.waiting_for_user = False
                self.canvas.waiting_target_notes.clear()
                self.waiting_target_pedals.clear()
                self.step_idx += 1
                self.last_tick_perf = time.perf_counter()
                self.lbl_status.setText("✅ Pedal ve Nota Tamamlandı!")
                self.canvas.update()


# --- ANA UYGULAMA PENCERESİ ---
class PianoStudioPro(QMainWindow):
    midi_note_on_signal = pyqtSignal(int, int)
    midi_note_off_signal = pyqtSignal(int)
    midi_cc_signal = pyqtSignal(int, int)

    def _update_splash(self, pct: int, msg: str = ""):
        if hasattr(self, "splash_ref") and self.splash_ref:
            try:
                self.splash_ref.set_progress(pct, msg)
            except Exception:
                pass

    def __init__(self, splash_ref=None):
        super().__init__()
        self.splash_ref = splash_ref
        self._update_splash(15, "⚡ Ayarlar ve Stüdyo Profilleri Yükleniyor...")
        self.setWindowState(Qt.WindowState.WindowNoState)
        self._canvas_fullscreen_active = False
        os_title = "Windows 11" if IS_WINDOWS else "Linux Wayland"
        self.setWindowTitle(f"Piano Studio Pro [{os_title}]")
        self.setMinimumSize(920, 560)
        self.resize(1320, 840)
        self.setStyleSheet("""
            QMainWindow, QWidget { background-color: #1e1e24; color: #e0e0e0; font-family: Sans-Serif; }
            QGroupBox { border: 1px solid #3a3a48; border-radius: 6px; margin-top: 8px; padding-top: 10px; font-weight: bold; }
            QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 5px; color: #6ab0f3; }
            QPushButton { background-color: #2e2e38; border: 1px solid #454555; border-radius: 4px; padding: 6px 12px; }
            QPushButton:hover { background-color: #3e3e4c; }
            QPushButton:checked { background-color: #0078d7; color: white; }
            QLineEdit, QSpinBox, QComboBox, QListWidget { background-color: #15151a; border: 1px solid #454555; border-radius: 4px; padding: 4px; color: #ffffff; }
            QLineEdit:focus, QSpinBox:focus { border: 2px solid #ff9f1c; background-color: #22222b; }
            QTableWidget { background-color: #15151a; gridline-color: #2e2e38; }
            QHeaderView::section { background-color: #282832; padding: 4px; border: 1px solid #3a3a48; }
            QRadioButton { font-size: 13px; font-weight: bold; padding: 6px; spacing: 8px; }
            QRadioButton::indicator { width: 18px; height: 18px; }
        """)

        os.makedirs(PROFILES_DIR, exist_ok=True)
        os.makedirs(CALIB_PROFILES_DIR, exist_ok=True)
        os.makedirs(RECORDINGS_DIR, exist_ok=True)
        os.makedirs(PIECES_DIR, exist_ok=True)
        os.makedirs(FX_PROFILES_DIR, exist_ok=True)

        for path in [os.path.join(PROFILES_DIR, "Varsayılan.json"), os.path.join(CALIB_PROFILES_DIR, "Varsayılan.json")]:
            if os.path.exists(path):
                try:
                    os.remove(path)
                except Exception:
                    pass

        self.global_settings = self.load_global_settings()
        self.profiles = self.scan_profiles()
        self.current_profile_name = "Varsayılan"
        self.profile_data = self.load_profile("Varsayılan")

        self.calib_profiles = self.scan_calib_profiles()
        self.current_calib_profile_name = self.global_settings.get("active_calibration_profile", "Varsayılan")
        self.calib_profile_data = self.load_calib_profile(self.current_calib_profile_name)

        self.pressed_keys = {}
        self.physical_pedal_keys_down = set()
        self.active_modifiers = {"shift": False}
        self.pedal_states = {"sustain": False, "sostenuto": False, "soft": False}
        self.waiting_for_key_callback = None
        self._active_capture_widgets = set()
        self.sfizz_process = None
        self.sfizz_log_file = None
        self._updating_tables = False
        self._midi_lock = threading.Lock()
        self.unified_audio_outputs = {}

        self.is_recording = False
        self.record_start_time = 0
        self.recorded_events = []

        # Eğitim Modu, Dinamik Notasyon ve Pedal Süre Takibi Değişkenleri
        self.edu_active = False
        self.edu_expected_seq = []
        self.edu_seq_idx = 0
        self.edu_target_chord_set = set()
        self.edu_user_held_notes = set()
        self.edu_grace_held_notes = set()
        self.edu_chord_completed_waiting_release = False
        self.edu_stats = {"completed": 0, "errors": 0, "streak": 0}
        self.metrics_tracker = PerformanceMetricsTracker()
        self.ear_Prompt_notes = []
        self.ear_is_simultaneous = False
        self.ear_hint_revealed = False
        self.edu_current_title = ""
        self.piece_data = None
        self.piece_step_idx = 0
        self.notation_view = None
        self.edu_step_target_durs = {}
        self.edu_note_press_times = {}
        self.edu_note_hold_done = set()
        self.edu_step_target_pedals = {}
        self.edu_pedal_press_times = {}
        self.edu_pedal_hold_done = set()
        self.edu_auto_timers = []
        self.edu_auto_note_release_timers = {}
        self.edu_auto_active_notes = set()
        self.edu_wait_step_ready_time = 0.0
        self.edu_flow_active = False
        self.edu_flow_paused = False
        self.edu_flow_offset_sec = 0.0
        self.edu_flow_start_time = 0.0
        self.edu_flow_last_step_idx = -1
        self.edu_preview_playing = False
        self.edu_preview_paused = False
        self.edu_preview_offset_sec = 0.0
        self.perf_playback_paused = False
        self.perf_playback_offset_sec = 0.0
        self.playback_pedal_spans = []
        self.playback_ql_timeline = []
        self.playback_start_clock = 0.0
        self.playback_speed_ratio = 1.0
        self.edu_hold_timer = QTimer(self)
        self.edu_hold_timer.setInterval(20)
        self.edu_hold_timer.timeout.connect(self._tick_education_hold_timer)
        self.pedal_playback_timer = QTimer(self)
        self.pedal_playback_timer.setInterval(25)
        self.pedal_playback_timer.timeout.connect(self._tick_playback_pedal_bars)

        self.midi_in = None
        self.calibration_step = None
        self.calibration_rows = {}
        self.velocity_map = np.arange(128)
        self.midi_note_on_signal.connect(self.on_midi_note_on)
        self.midi_note_off_signal.connect(self.on_midi_note_off)
        self.midi_cc_signal.connect(self.on_midi_cc)

        self._update_splash(35, "🔊 Ses Motoru ve DSP Filtreleri Başlatılıyor...")
        self.custom_driver = CustomSynthAudioDriver()
        self.custom_driver.update_params(self.global_settings.get("synth_acoustic_params", DEFAULT_ACOUSTIC_PARAMS))
        self.custom_driver.update_fx_params(self.global_settings.get("pedalboard_fx_params", DEFAULT_PEDALBOARD_FX_PARAMS))
        self.sfizz_fx_bridge = SfizzPedalboardBridge(self.custom_driver.fx_rack)

        self.synth_debounce_timer = QTimer(self)
        self.synth_debounce_timer.setSingleShot(True)
        self.synth_debounce_timer.timeout.connect(self._commit_synth_params_to_engine)

        self.midi_out = None
        self.virtual_midi_out = None
        self.init_midi()

        self.metronome = MetronomeEngine()
        self.metro_ui_timer = QTimer(self)
        self.metro_ui_timer.timeout.connect(self.poll_metronome_beat)

        self.sequencer = SequencerPlayer()
        self.sequencer.note_event.connect(lambda n, p, v: self.trigger_note(n, p, v, from_sequencer=True))
        self.sequencer.cc_event.connect(self.on_sequencer_cc_event)
        self.sequencer.playback_finished.connect(self.on_sequencer_finished)

        self._update_splash(55, "🖥️ Stüdyo Arayüzü ve Çalışma Alanları Kuruluyor...")
        self.setup_ui()
        self._update_splash(85, "🔌 Ses Çıkışları ve MIDI Bağlantıları Yapılandırılıyor...")
        saved_mode = self.global_settings.get("driver_mode", "custom_synth")
        if saved_mode not in ("custom_synth", "sfizz_builtin", "carla_external"):
            saved_mode = "custom_synth"
        self.switch_driver_easy(saved_mode)
        self._update_splash(98, "✨ Stüdyo Sahnesi Hazırlanıyor...")

        QApplication.instance().focusChanged.connect(self.on_focus_changed)
        QApplication.instance().installEventFilter(self)

        self.kb_bridge = CrossPlatformKeyboardBridge()
        self.kb_bridge.key_pressed.connect(self.on_key_press)
        self.kb_bridge.key_released.connect(self.on_key_release)
        self.kb_bridge.permission_error.connect(self.show_evdev_warning)

        self.clear_all_focus()

    def focusNextPrevChild(self, next_child: bool) -> bool:
        return False

    def scan_unified_audio_outputs(self) -> dict:
        outputs = {"🔊 Sistem Varsayılan Ses Çıkışı (Otomatik)": {"pa_sink": None, "pw_left": None, "pw_right": None, "sd_dev": None}}
        if IS_LINUX:
            pw_ports = []
            if shutil.which("pw-link"):
                try:
                    out = subprocess.check_output(["pw-link", "-i"], text=True, stderr=subprocess.DEVNULL)
                    pw_ports = [l.strip() for l in out.splitlines() if l.strip()]
                except Exception:
                    pass
            grouped = {}
            for p in pw_ports:
                if ":" not in p or "PianoStudioPro_SFZ" in p or "Midi-Bridge" in p:
                    continue
                node, port_name = p.split(":", 1)
                if any(k in port_name.lower() for k in ["playback", "in", "input", "fl", "fr"]):
                    grouped.setdefault(node, []).append(p)
            for node, p_list in grouped.items():
                left = next((x for x in p_list if any(x.lower().endswith(s) for s in ["_fl", "_1", "left", "in_1", "input_1"])), None)
                right = next((x for x in p_list if any(x.lower().endswith(s) for s in ["_fr", "_2", "right", "in_2", "input_2"])), None)
                if not left and len(p_list) >= 2:
                    left, right = p_list[0], p_list[1]
                elif left and not right:
                    right = left
                if left and right:
                    outputs[f"🔈 {node}"] = {"pa_sink": node if "alsa_output" in node or "bluez" in node else None, "pw_left": left, "pw_right": right, "sd_dev": None}
        else:
            try:
                for idx, d in enumerate(sd.query_devices()):
                    if d["max_output_channels"] >= 2:
                        outputs[f"🔈 [{idx}] {d['name']}"] = {"pa_sink": None, "pw_left": None, "pw_right": None, "sd_dev": idx}
            except Exception:
                pass
        return outputs

    def refresh_audio_targets_ui(self):
        self.unified_audio_outputs = self.scan_unified_audio_outputs()
        self.cmb_audio_target.blockSignals(True)
        self.cmb_audio_target.clear()
        for label in self.unified_audio_outputs.keys():
            self.cmb_audio_target.addItem(label)
        saved_target = self.global_settings.get("global_audio_output", "")
        if saved_target in self.unified_audio_outputs:
            self.cmb_audio_target.setCurrentText(saved_target)
        self.cmb_audio_target.blockSignals(False)

    def apply_global_audio_output(self):
        target_label = self.cmb_audio_target.currentText()
        if not target_label or target_label not in self.unified_audio_outputs:
            return
        self.global_settings["global_audio_output"] = target_label
        self.save_global_settings()
        info = self.unified_audio_outputs[target_label]
        if IS_LINUX and info["pa_sink"] and shutil.which("pactl"):
            subprocess.run(["pactl", "set-default-sink", info["pa_sink"]], stderr=subprocess.DEVNULL)
        self.custom_driver.output_device = info["sd_dev"]
        if self.custom_driver.active:
            self.custom_driver.start(info["sd_dev"])
        self.metronome.output_device = info["sd_dev"]
        if self.metronome.stream is not None:
            self.metronome.start(info["sd_dev"])
        if IS_LINUX and self.sfizz_process and self.sfizz_process.poll() is None:
            self._route_sfizz_through_pedalboard_bridge()
        self.clear_all_focus()

    def _stop_sfizz_cleanly(self):
        if hasattr(self, "sfizz_fx_bridge") and self.sfizz_fx_bridge:
            self.sfizz_fx_bridge.stop()
        if self.sfizz_process:
            try:
                self.sfizz_process.terminate()
                self.sfizz_process.wait(timeout=0.5)
            except Exception:
                pass
            self.sfizz_process = None
        if self.sfizz_log_file:
            try:
                self.sfizz_log_file.close()
            except Exception:
                pass
            self.sfizz_log_file = None

    def switch_driver_easy(self, mode: str):
        self.global_settings["driver_mode"] = mode
        self.save_global_settings()
        self.rb_drv_synth.blockSignals(True)
        self.rb_drv_sfizz.blockSignals(True)
        self.rb_drv_carla.blockSignals(True)
        self.rb_drv_synth.setChecked(mode == "custom_synth")
        self.rb_drv_sfizz.setChecked(mode == "sfizz_builtin")
        self.rb_drv_carla.setChecked(mode == "carla_external")
        self.rb_drv_synth.blockSignals(False)
        self.rb_drv_sfizz.blockSignals(False)
        self.rb_drv_carla.blockSignals(False)
        self.custom_driver.stop()
        self._stop_sfizz_cleanly()

        if mode == "custom_synth":
            self.custom_driver.start()
            self._sync_pedals_to_active_engine()
            self.lbl_driver_badge.setText("⚡ Aktif: Fiziksel Piyano Motoru")
            self.lbl_driver_badge.setStyleSheet("background-color: #7209b7; color: #fff; padding: 4px 10px; border-radius: 4px; font-weight: bold;")
        elif mode == "sfizz_builtin":
            sfz = self.inp_sfz_path.text().strip()
            if not sfz or not os.path.exists(sfz):
                path, _ = QFileDialog.getOpenFileName(self, "SFZ Piyano Seç", "", "SFZ Dosyaları (*.sfz)")
                if path:
                    self.inp_sfz_path.setText(path)
                    self.global_settings["sfz_path"] = path
                    self.save_global_settings()
                    sfz = path
                else:
                    self.switch_driver_easy("custom_synth")
                    return
            if not shutil.which("sfizz_jack"):
                QMessageBox.warning(self, "Kurulu Değil", "'sfizz_jack' bulunamadı. Fiziksele dönülüyor.")
                self.switch_driver_easy("custom_synth")
                return
            target_label = self.cmb_audio_target.currentText()
            info = self.unified_audio_outputs.get(target_label, {"pa_sink": None, "pw_left": None, "pw_right": None, "sd_dev": None})
            if hasattr(self, "sfizz_fx_bridge") and self.sfizz_fx_bridge is not None:
                self.sfizz_fx_bridge.start(device=info.get("sd_dev"), pa_sink=info.get("pa_sink"))
            sfz_env = os.environ.copy()
            if IS_LINUX and hasattr(self, "sfizz_fx_bridge") and self.sfizz_fx_bridge is not None:
                sfz_env["PULSE_SINK"] = SfizzPedalboardBridge.SINK_NAME
                sfz_env["PIPEWIRE_TARGET"] = SfizzPedalboardBridge.SINK_NAME
            cmd = ["pw-jack", "sfizz_jack", "--client_name", "PianoStudioPro_SFZ", sfz] if shutil.which("pw-jack") else ["sfizz_jack", "--client_name", "PianoStudioPro_SFZ", sfz]
            try:
                self.sfizz_log_file = open(SFIZZ_LOG_PATH, "w", encoding="utf-8")
                self.sfizz_process = subprocess.Popen(cmd, stdout=self.sfizz_log_file, stderr=subprocess.STDOUT, env=sfz_env)
                self.lbl_driver_badge.setText("🎼 SFZ Bağlanıyor...")
                self.lbl_driver_badge.setStyleSheet("background-color: #d97706; color: #fff; padding: 4px 10px; border-radius: 4px; font-weight: bold;")
                QTimer.singleShot(800, self._verify_and_autoconnect_sfizz)
            except Exception as e:
                QMessageBox.critical(self, "Hata", f"sfizz başlatılamadı:\n{e}")
                self.switch_driver_easy("custom_synth")
        elif mode == "carla_external":
            self._sync_pedals_to_active_engine()
            self.lbl_driver_badge.setText("🎛️ Aktif: Carla / Harici MIDI")
            self.lbl_driver_badge.setStyleSheet("background-color: #0077b6; color: #fff; padding: 4px 10px; border-radius: 4px; font-weight: bold;")
        self.clear_all_focus()

    def _sync_pedals_to_active_engine(self):
        for p_type, is_on in self.pedal_states.items():
            cfg = self.global_settings["pedals"][p_type]
            val = cfg["val_on"] if is_on else cfg["val_off"]
            if self.custom_driver.active:
                self.custom_driver.set_cc(cfg["cc"], val)
            self.send_raw_midi([0xB0, cfg["cc"], val])

    def is_typing_mode(self) -> bool:
        fw = QApplication.focusWidget()
        return isinstance(fw, (QLineEdit, QAbstractSpinBox)) or (fw and fw.parent() and isinstance(fw.parent(), QTableWidget))

    def cancel_active_listening_modes(self):
        cancelled = False
        if self.waiting_for_key_callback is not None:
            self.waiting_for_key_callback = None
            cancelled = True
            if hasattr(self, "btn_pick_custom_key") and self.btn_pick_custom_key.text() == "Basın...":
                self.btn_pick_custom_key.setText("Tuş Seç")
            if hasattr(self, "btn_base_pick_key") and self.btn_base_pick_key.text() == "Basın...":
                self.btn_base_pick_key.setText("Tuş Yakala")
            for p_key, (_, _, btn_key, _, _) in getattr(self, "pedal_ui_refs", {}).items():
                if btn_key.text() == "Basın...":
                    btn_key.setText(f"Tuş: {self.global_settings['pedals'][p_key]['key']}")

        if self.calibration_step is not None:
            lvl = self.calibration_step
            self.calibration_step = None
            cancelled = True
            if lvl in self.calibration_rows:
                saved_v = self.calib_profile_data.get(lvl, "-")
                self.calibration_rows[lvl]['current_val'] = saved_v if saved_v != "-" else None
                self.calibration_rows[lvl]['val_lbl'].setText(str(saved_v))
            for _, widgets in self.calibration_rows.items():
                widgets['listen_btn'].setEnabled(True)
                widgets['confirm_btn'].setEnabled(False)
            if hasattr(self, "lbl_calib_status"):
                self.lbl_calib_status.setText("Dinleme modu devre dışı bırakıldı.")
                self.lbl_calib_status.setStyleSheet("color: #8ecae6; font-weight: bold;")

        self._active_capture_widgets.clear()
        return cancelled

    def _is_inside_active_capture_widgets(self, widget) -> bool:
        curr = widget
        while curr is not None:
            if curr in self._active_capture_widgets:
                return True
            curr = curr.parentWidget() if hasattr(curr, "parentWidget") else None
        return False

    def _register_all_widget_defaults(self):
        """Uygulamadaki tüm ayar bileşenlerinin kendi varsayılan değerlerini kaydeder."""
        if getattr(self, "_defaults_registered", False):
            return
        self._defaults_registered = True

        # Özel varsayılan haritası
        explicit_defaults = {
            getattr(self, "spn_ui_scale", None): 100,
            getattr(self, "spn_octave", None): DEFAULT_PROFILE["octave"],
            getattr(self, "spn_transpose", None): DEFAULT_PROFILE["transpose"],
            getattr(self, "spn_def_vel", None): DEFAULT_PROFILE["default_velocity"],
            getattr(self, "spn_humanize", None): DEFAULT_PROFILE["humanize"],
            getattr(self, "spn_bpm", None): 120,
            getattr(self, "cmb_signature", None): "4/4",
            getattr(self, "spn_perf_tempo_pct", None): 100,
            getattr(self, "spn_edu_tempo_pct", None): 100,
            getattr(self, "cmb_edu_root", None): "C",
            getattr(self, "spn_edu_octave", None): 4,
            getattr(self, "sld_global_slope", None): 0,
        }
        if hasattr(self, "waterfall_view") and self.waterfall_view:
            explicit_defaults[self.waterfall_view.spn_lookahead] = 2800
            explicit_defaults[self.waterfall_view.spn_tempo] = 100
            explicit_defaults[self.waterfall_view.spn_wf_target_tempo] = 100

        for w, def_v in explicit_defaults.items():
            if w is not None:
                w.setProperty("default_val", def_v)
                w.setToolTip((w.toolTip() + "\n" if w.toolTip() else "") + f"💡 Çift Tıkla: Varsayılana Dön ({def_v})")

        # Henüz default_val atanmamış tüm QSlider, QSpinBox, QComboBox ve QCheckBox'ları tara
        for w in self.findChildren((QSlider, QSpinBox, QComboBox, QCheckBox)):
            if w.property("default_val") is None:
                if isinstance(w, (QSlider, QSpinBox)):
                    dv = w.value()
                elif isinstance(w, QComboBox):
                    dv = w.currentIndex()
                elif isinstance(w, QCheckBox):
                    dv = w.isChecked()
                else:
                    continue
                w.setProperty("default_val", dv)
                w.setToolTip((w.toolTip() + "\n" if w.toolTip() else "") + "💡 Çift Tıkla: Varsayılana Sıfırla")

        # FormLayout içindeki başlık etiketlerine (QLabel) çift tıklanınca da karşısındaki ayarı sıfırla
        for fl in self.findChildren(QFormLayout):
            for r in range(fl.rowCount()):
                lbl_item = fl.itemAt(r, QFormLayout.ItemRole.LabelRole)
                fld_item = fl.itemAt(r, QFormLayout.ItemRole.FieldRole)
                if lbl_item and fld_item and lbl_item.widget():
                    lbl_w = lbl_item.widget()
                    target_w = fld_item.widget()
                    if target_w is None and fld_item.layout():
                        for i in range(fld_item.layout().count()):
                            cand = fld_item.layout().itemAt(i).widget()
                            if isinstance(cand, (QSlider, QSpinBox, QComboBox, QCheckBox)):
                                target_w = cand
                                break
                    if target_w is not None:
                        lbl_w.setProperty("linked_control", target_w)
                        lbl_w.setToolTip("💡 Çift Tıkla: Bu ayarı varsayılana döndür")

    def _reset_single_widget_to_default(self, w: QWidget) -> bool:
        if not getattr(self, "_defaults_registered", False):
            self._register_all_widget_defaults()
        if w is None:
            return False
        if isinstance(w, QLabel) and w.property("linked_control") is not None:
            w = w.property("linked_control")
        # SpinBox'ın iç satırına (QLineEdit) çift tıklandıysa üst SpinBox'ı bul
        if isinstance(w, QLineEdit) and isinstance(w.parentWidget(), QAbstractSpinBox):
            w = w.parentWidget()

        def_val = w.property("default_val")
        if def_val is None:
            return False

        if isinstance(w, QSlider):
            norm_min = w.property("norm_min")
            norm_max = w.property("norm_max")
            btn_ext = w.property("ext_button")
            if btn_ext is not None and btn_ext.isChecked():
                btn_ext.setChecked(False)
            if norm_min is not None and norm_max is not None:
                w.setRange(int(norm_min), int(norm_max))
            w.setValue(int(def_val))
            return True
        elif isinstance(w, QSpinBox):
            w.setValue(int(def_val))
            self.clear_all_focus()
            return True
        elif isinstance(w, QComboBox):
            if isinstance(def_val, str):
                idx = w.findText(def_val)
                if idx >= 0:
                    w.setCurrentIndex(idx)
            else:
                w.setCurrentIndex(int(def_val))
            self.clear_all_focus()
            return True
        elif isinstance(w, QCheckBox):
            w.setChecked(bool(def_val))
            self.clear_all_focus()
            return True
        return False

    def eventFilter(self, obj, event):
        etype = event.type()
        if etype == QEvent.Type.MouseMove:
            if hasattr(event, "globalPosition") and self.centralWidget():
                gp = event.globalPosition().toPoint()
                lp = self.centralWidget().mapFromGlobal(gp)
                self._handle_edge_hover(lp)
        elif etype == QEvent.Type.MouseButtonDblClick:
            if isinstance(obj, QWidget) and self._reset_single_widget_to_default(obj):
                return True
        elif etype in (QEvent.Type.WindowDeactivate, QEvent.Type.ApplicationDeactivate):
            if self.waiting_for_key_callback is not None or self.calibration_step is not None:
                self.cancel_active_listening_modes()
        elif etype == QEvent.Type.MouseButtonPress:
            if self.waiting_for_key_callback is not None or self.calibration_step is not None:
                gp = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else None
                clicked_w = QApplication.widgetAt(gp) if gp is not None else (obj if isinstance(obj, QWidget) else None)
                if not self._is_inside_active_capture_widgets(clicked_w):
                    self.cancel_active_listening_modes()
        return super().eventFilter(obj, event)

    def clear_all_focus(self):
        self.cancel_active_listening_modes()
        if fw := QApplication.focusWidget():
            fw.clearFocus()
        if hasattr(self, "piano_widget") and self.piano_widget:
            self.piano_widget.setFocus()
        if hasattr(self, "btn_focus_mode"):
            self.update_mode_indicator()

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            delta = 5 if event.angleDelta().y() > 0 else -5
            self.adjust_ui_scale(delta)
            event.accept()
            return
        super().wheelEvent(event)

    def adjust_ui_scale(self, delta: int):
        cur = int(self.global_settings.get("ui_scale_pct", 100))
        new_pct = int(np.clip(cur + delta, 75, 145))
        if hasattr(self, "spn_ui_scale"):
            self.spn_ui_scale.setValue(new_pct)
        else:
            self.apply_ui_scale(new_pct)

    def apply_ui_scale(self, pct: int):
        pct = int(np.clip(pct, 75, 145))
        self.global_settings["ui_scale_pct"] = pct
        self.save_global_settings()
        s = pct / 100.0

        base_font_px = max(9, int(round(12 * s)))
        sm_font_px = max(8, int(round(10 * s)))
        lg_font_px = max(11, int(round(14 * s)))
        pad_v = max(2, int(round(5 * s)))
        pad_h = max(5, int(round(10 * s)))
        rad_sz = max(12, int(round(17 * s)))

        self.setStyleSheet(f"""
            QMainWindow, QWidget {{
                background-color: #1e1e24;
                color: #e0e0e0;
                font-family: Sans-Serif;
                font-size: {base_font_px}px;
            }}
            QGroupBox {{
                border: 1px solid #3a3a48;
                border-radius: 6px;
                margin-top: {max(6, int(round(8*s)))}px;
                padding-top: {max(8, int(round(10*s)))}px;
                font-weight: bold;
                font-size: {base_font_px}px;
            }}
            QGroupBox::title {{
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px;
                color: #6ab0f3;
            }}
            QPushButton {{
                background-color: #2e2e38;
                border: 1px solid #454555;
                border-radius: 4px;
                padding: {pad_v}px {pad_h}px;
                font-size: {base_font_px}px;
            }}
            QPushButton:hover {{ background-color: #3e3e4c; }}
            QPushButton:checked {{ background-color: #0078d7; color: white; }}
            QLineEdit, QSpinBox, QComboBox, QListWidget {{
                background-color: #15151a;
                border: 1px solid #454555;
                border-radius: 4px;
                padding: {max(2, int(round(4*s)))}px;
                color: #ffffff;
                font-size: {base_font_px}px;
            }}
            QLineEdit:focus, QSpinBox:focus {{
                border: 2px solid #ff9f1c;
                background-color: #22222b;
            }}
            QTableWidget {{
                background-color: #15151a;
                gridline-color: #2e2e38;
                font-size: {base_font_px}px;
            }}
            QHeaderView::section {{
                background-color: #282832;
                padding: {max(2, int(round(4*s)))}px;
                border: 1px solid #3a3a48;
                font-size: {sm_font_px}px;
            }}
            QTabBar::tab {{
                background-color: #252530;
                color: #c8c8d8;
                padding: {pad_v + 1}px {pad_h + 2}px;
                border: 1px solid #3a3a48;
                border-top-left-radius: 5px;
                border-top-right-radius: 5px;
                font-weight: bold;
                font-size: {base_font_px}px;
            }}
            QTabBar::tab:selected {{
                background-color: #0078d7;
                color: #ffffff;
            }}
            QRadioButton {{
                font-size: {base_font_px}px;
                font-weight: bold;
                padding: {max(3, int(round(5*s)))}px;
                spacing: {max(4, int(round(7*s)))}px;
            }}
            QRadioButton::indicator {{
                width: {rad_sz}px;
                height: {rad_sz}px;
            }}
            QSplitter::handle {{
                background-color: #2c2c38;
                border: 1px solid #3e3e4f;
                border-radius: 2px;
            }}
            QSplitter::handle:hover {{
                background-color: #0078d7;
            }}
            QSplitter::handle:horizontal {{ width: 6px; margin: 2px 1px; }}
            QSplitter::handle:vertical {{ height: 6px; margin: 1px 2px; }}
        """)

        if hasattr(self, "sidebar_frame"):
            self.sidebar_frame.setMinimumWidth(max(130, int(round(150 * s))))
            self.sidebar_frame.setMaximumWidth(max(210, int(round(285 * s))))
            self.sidebar_frame.setStyleSheet(
                f"QFrame {{ background-color: #16161c; border: 1px solid #2e2e3a; border-radius: 8px; }}"
                f"QPushButton {{ text-align: left; padding: {max(6, int(round(10*s)))}px {max(8, int(round(11*s)))}px; "
                f"font-size: {lg_font_px - 1}px; font-weight: bold; "
                f"border: 1px solid transparent; border-radius: 6px; background-color: transparent; color: #b8b8c8; }}"
                f"QPushButton:hover {{ background-color: #252530; color: #ffffff; }}"
                f"QPushButton:checked {{ background-color: #0078d7; color: #ffffff; border: 1px solid #48cae4; }}"
            )

        if hasattr(self, "lbl_pedals"):
            for pw in self.lbl_pedals.values():
                pw.setMinimumSize(max(96, int(round(130 * s))), max(24, int(round(29 * s))))

        if hasattr(self, "piano_group") and hasattr(self, "piano_widget"):
            self.piano_widget.setMinimumHeight(max(85, int(round(105 * s))))
            self.piano_group.setMinimumHeight(max(105, int(round(130 * s))))
            self.piano_group.setMaximumHeight(max(280, int(round(410 * s))))

    def on_focus_changed(self, old, now):
        self.update_mode_indicator()

    def update_mode_indicator(self):
        if self.is_typing_mode():
            self.btn_focus_mode.setText("⌨️ YAZI MODU (Çalmak için ESC)")
            self.btn_focus_mode.setStyleSheet("background-color: #e76f51; color: #000; font-weight: bold;")
        else:
            self.btn_focus_mode.setText("🎹 PİYANO MODU AKTİF")
            self.btn_focus_mode.setStyleSheet("background-color: #2a9d8f; color: #fff; font-weight: bold;")

    def mousePressEvent(self, event):
        self.clear_all_focus()
        super().mousePressEvent(event)

    def load_global_settings(self):
        path = os.path.join(CONFIG_DIR, "global_settings.json")
        settings = copy.deepcopy(DEFAULT_GLOBAL_SETTINGS)
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    if isinstance((saved := json.load(f)), dict):
                        for k, v in saved.items():
                            if k == "pedals" and isinstance(v, dict):
                                for pk, pv in v.items():
                                    if pk in settings["pedals"] and isinstance(pv, dict):
                                        settings["pedals"][pk].update(pv)
                            elif k in ("synth_acoustic_params", "pedalboard_fx_params") and isinstance(v, dict):
                                settings[k].update(v)
                            else:
                                settings[k] = v
            except Exception:
                pass
        return settings

    def save_global_settings(self):
        try:
            with open(os.path.join(CONFIG_DIR, "global_settings.json"), "w", encoding="utf-8") as f:
                json.dump(self.global_settings, f, indent=4, ensure_ascii=False)
        except Exception:
            pass

    def scan_profiles(self):
        scenes_dir = os.path.join(CONFIG_DIR, "scenes")
        os.makedirs(scenes_dir, exist_ok=True)
        profs = ["Varsayılan"]
        for folder in (scenes_dir, PROFILES_DIR):
            if os.path.exists(folder):
                for f in sorted(os.listdir(folder)):
                    if f.endswith(".json") and f != "Varsayılan.json":
                        name = f[:-5]
                        if name not in profs:
                            profs.append(name)
        return profs

    def load_profile(self, name):
        prof = copy.deepcopy(DEFAULT_PROFILE)
        if name == "Varsayılan":
            return prof
        scene_path = os.path.join(CONFIG_DIR, "scenes", f"{name}.json")
        if os.path.exists(scene_path):
            try:
                with open(scene_path, "r", encoding="utf-8") as f:
                    sc = json.load(f)
                if isinstance(sc, dict):
                    prof.update(sc.get("keyboard_profile", {}))
                    if "calib_profile_data" in sc:
                        self.calib_profile_data.update(sc["calib_profile_data"])
                    if "synth_acoustic_params" in sc:
                        self.global_settings["synth_acoustic_params"].update(sc["synth_acoustic_params"])
                    if "pedalboard_fx_params" in sc:
                        self.global_settings["pedalboard_fx_params"].update(sc["pedalboard_fx_params"])
                return prof
            except Exception:
                pass
        if os.path.exists(path := os.path.join(PROFILES_DIR, f"{name}.json")):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    if isinstance((saved := json.load(f)), dict):
                        prof.update(saved)
            except Exception:
                pass
        return prof

    def save_profile(self, name):
        if not name or name == "Varsayılan":
            return
        scenes_dir = os.path.join(CONFIG_DIR, "scenes")
        os.makedirs(scenes_dir, exist_ok=True)
        payload = {
            "driver_mode": self.global_settings.get("driver_mode", "custom_synth"),
            "keyboard_profile": copy.deepcopy(self.profile_data),
            "calib_profile_data": copy.deepcopy(self.calib_profile_data),
            "synth_acoustic_params": copy.deepcopy(self.global_settings.get("synth_acoustic_params", DEFAULT_ACOUSTIC_PARAMS)),
            "pedalboard_fx_params": copy.deepcopy(self.global_settings.get("pedalboard_fx_params", DEFAULT_PEDALBOARD_FX_PARAMS)),
        }
        try:
            with open(os.path.join(scenes_dir, f"{name}.json"), "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=4, ensure_ascii=False)
            if name not in self.profiles:
                self.profiles.append(name)
                self.cmb_profile.addItem(name)
        except Exception:
            pass

    def delete_current_scene_profile(self):
        name = self.cmb_profile.currentText()
        if not name or name == "Varsayılan":
            return
        for folder in (os.path.join(CONFIG_DIR, "scenes"), PROFILES_DIR):
            p = os.path.join(folder, f"{name}.json")
            if os.path.exists(p):
                try:
                    os.remove(p)
                except Exception:
                    pass
        if name in self.profiles:
            self.profiles.remove(name)
        idx = self.cmb_profile.findText(name)
        if idx >= 0:
            self.cmb_profile.removeItem(idx)
        self.cmb_profile.setCurrentText("Varsayılan")
        self.clear_all_focus()

    def open_profiles_folder(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        os.makedirs(PROFILES_DIR, exist_ok=True)
        os.makedirs(RECORDINGS_DIR, exist_ok=True)
        os.makedirs(PIECES_DIR, exist_ok=True)
        if IS_WINDOWS:
            os.startfile(CONFIG_DIR)
        else:
            subprocess.Popen(["xdg-open", CONFIG_DIR])
        self.clear_all_focus()

    def scan_calib_profiles(self):
        profs = ["Varsayılan"]
        if os.path.exists(CALIB_PROFILES_DIR):
            profs.extend([f[:-5] for f in sorted(os.listdir(CALIB_PROFILES_DIR)) if f.endswith(".json") and f != "Varsayılan.json"])
        return profs

    def load_calib_profile(self, name):
        prof = copy.deepcopy(DEFAULT_CALIB_PROFILE)
        if name == "Varsayılan":
            return prof
        if os.path.exists(path := os.path.join(CALIB_PROFILES_DIR, f"{name}.json")):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    if isinstance((saved := json.load(f)), dict):
                        prof.update(saved)
            except Exception:
                pass
        return prof

    def save_calib_profile(self, name):
        if name == "Varsayılan":
            return
        try:
            with open(os.path.join(CALIB_PROFILES_DIR, f"{name}.json"), "w", encoding="utf-8") as f:
                json.dump(self.calib_profile_data, f, indent=4, ensure_ascii=False)
            if name not in self.calib_profiles:
                self.calib_profiles.append(name)
                self.cmb_calib_profile.addItem(name)
        except Exception:
            pass

    def init_midi(self):
        if IS_LINUX:
            try:
                self.virtual_midi_out = rtmidi.MidiOut()
                self.virtual_midi_out.open_virtual_port("PianoStudio_Out")
            except Exception:
                pass
        try:
            self.midi_out = rtmidi.MidiOut()
        except Exception:
            self.midi_out = None

    def get_midi_ports(self):
        ports = ["Virtual (Carla - PianoStudio_Out)"] if IS_LINUX else ["Yok (Dahili Sürücü)"]
        if self.midi_out:
            try:
                for p in self.midi_out.get_ports():
                    ports.append(p)
            except Exception:
                pass
        return ports

    def select_midi_port(self, port_text):
        if not port_text:
            return
        self.global_settings["midi_port_name"] = port_text
        if not self.midi_out:
            return
        try:
            if self.midi_out.is_port_open():
                self.midi_out.close_port()
            if not port_text.startswith("Virtual") and not port_text.startswith("Yok"):
                ports = self.midi_out.get_ports()
                if port_text in ports:
                    self.midi_out.open_port(ports.index(port_text))
        except Exception:
            pass
        self.save_global_settings()
        self.clear_all_focus()

    def send_raw_midi(self, msg):
        with self._midi_lock:
            try:
                if self.midi_out and self.midi_out.is_port_open():
                    self.midi_out.send_message(msg)
                elif self.virtual_midi_out:
                    self.virtual_midi_out.send_message(msg)
            except Exception:
                pass

    # --- TAM EKRAN (NOTA KAĞIDI VE AKIŞ MODU) & KENAR ÇEKMECE YÖNETİMİ ---
    def toggle_canvas_fullscreen(self):
        is_full = getattr(self, "_canvas_fullscreen_active", False)
        self._canvas_fullscreen_active = not is_full
        ws_idx = self.workspace_stack.currentIndex()

        if self._canvas_fullscreen_active:
            # 1. Global sidebar ve top bar tam ekranda varsayılan olarak unpinned/gizli
            if hasattr(self, "dockable_sidebar"):
                self.dockable_sidebar.in_fullscreen = True
                self.dockable_sidebar.set_pinned(False)
            if hasattr(self, "dockable_top_bar"):
                self.dockable_top_bar.in_fullscreen = True
                self.dockable_top_bar.set_pinned(False)

            # 2. Klasik Eğitim sekmesi: sol ayar paneli ve notasyon üst barı gizlenir (unpinned)
            if ws_idx == 1:
                if hasattr(self, "dockable_edu_left"):
                    self.dockable_edu_left.in_fullscreen = True
                    self.dockable_edu_left.set_pinned(False)
                if hasattr(self, "notation_view") and hasattr(self.notation_view, "dockable_ctrl_bar"):
                    self.notation_view.dockable_ctrl_bar.in_fullscreen = True
                    self.notation_view.dockable_ctrl_bar.set_pinned(False)
                    if hasattr(self.notation_view, "btn_notation_piano"):
                        self.notation_view.btn_notation_piano.setVisible(True)

            # 3. Akış Modu sekmesi: üst ayar ekranı gizlenir (unpinned)
            elif ws_idx == 2:
                if hasattr(self, "waterfall_view") and hasattr(self.waterfall_view, "dockable_wf_controls"):
                    self.waterfall_view.dockable_wf_controls.in_fullscreen = True
                    self.waterfall_view.dockable_wf_controls.set_pinned(False)
                    if hasattr(self.waterfall_view, "btn_wf_piano"):
                        self.waterfall_view.btn_wf_piano.setVisible(True)

            # 4. 88 Tuş Piyano klavyesi varsayılan olarak açık kalır
            self.piano_group.setVisible(getattr(self, "_fs_piano_visible", True))
            self.showFullScreen()

        else:
            # --- TAM EKRANDAN ÇIKIŞ ---
            # 1. Global sidebar ve top bar kullanıcının tercihlerine göre normal düzene geri döner
            sb_pref = self.global_settings.get("sidebar_pinned", True)
            tb_pref = self.global_settings.get("top_bar_pinned", True)
            if hasattr(self, "dockable_sidebar"):
                self.dockable_sidebar.in_fullscreen = False
                self.dockable_sidebar.set_pinned(bool(sb_pref))
            if hasattr(self, "dockable_top_bar"):
                self.dockable_top_bar.in_fullscreen = False
                self.dockable_top_bar.set_pinned(bool(tb_pref))

            # 2. Klasik Eğitim: sol panel ve notasyon üst barı sabitlenir, sabitleme butonları ve klavye gizle kaybolur
            if hasattr(self, "dockable_edu_left"):
                self.dockable_edu_left.in_fullscreen = False
                self.dockable_edu_left.set_pinned(True)
            if hasattr(self, "notation_view") and hasattr(self.notation_view, "dockable_ctrl_bar"):
                self.notation_view.dockable_ctrl_bar.in_fullscreen = False
                self.notation_view.dockable_ctrl_bar.set_pinned(True)
                if hasattr(self.notation_view, "btn_notation_piano"):
                    self.notation_view.btn_notation_piano.setVisible(False)
            if hasattr(self, "edu_splitter"):
                tot_w = max(1000, self.edu_splitter.width() or (self.centralWidget().width() if self.centralWidget() else 1200))
                self.edu_splitter.setSizes([310, max(200, tot_w - 310)])

            # 3. Akış Modu: üst kontroller sabitlenir, sabitleme butonu ve klavye gizle kaybolur
            if hasattr(self, "waterfall_view") and hasattr(self.waterfall_view, "dockable_wf_controls"):
                self.waterfall_view.dockable_wf_controls.in_fullscreen = False
                self.waterfall_view.dockable_wf_controls.set_pinned(True)
                if hasattr(self.waterfall_view, "btn_wf_piano"):
                    self.waterfall_view.btn_wf_piano.setVisible(False)

            # 4. Normal modda klavye her zaman açık kalır
            self.piano_group.setVisible(True)
            self.showNormal()

        for btn in getattr(self, "_fullscreen_buttons", []):
            btn.setText("🗗 Küçült" if self._canvas_fullscreen_active else "⛶ Tam Ekran")
        self.clear_all_focus()

    def toggle_piano_visibility(self):
        # Kullanıcı kuralı: Normal modda klavye gizleme seçeneği olmaz, sadece tam ekranda çalışır!
        if not getattr(self, "_canvas_fullscreen_active", False):
            self.piano_group.setVisible(True)
            return
        curr = self.piano_group.isVisible()
        new_state = not curr
        self._fs_piano_visible = new_state
        self.piano_group.setVisible(new_state)
        txt = "⌨ Klavye Göster" if not new_state else "⌨ Klavye Gizle"
        for btn in getattr(self, "_piano_toggle_buttons", []):
            btn.setText(txt)
        self.clear_all_focus()

    def toggle_fullscreen_left_pin(self):
        ws_idx = self.workspace_stack.currentIndex()
        if ws_idx == 1 and hasattr(self, "dockable_edu_left"):
            self.dockable_edu_left.toggle_pinned()
        elif hasattr(self, "dockable_sidebar"):
            self.dockable_sidebar.toggle_pinned()

    def toggle_fullscreen_top_pin(self):
        ws_idx = self.workspace_stack.currentIndex()
        if ws_idx == 1 and hasattr(self, "notation_view") and hasattr(self.notation_view, "dockable_ctrl_bar"):
            self.notation_view.dockable_ctrl_bar.toggle_pinned()
        elif ws_idx == 2 and hasattr(self, "waterfall_view") and hasattr(self.waterfall_view, "dockable_wf_controls"):
            self.waterfall_view.dockable_wf_controls.toggle_pinned()
        elif hasattr(self, "dockable_top_bar"):
            self.dockable_top_bar.toggle_pinned()

    def _handle_edge_hover(self, lp: QPoint):
        # Açılır liste (QComboBox menüsü vb.) veya açılır pencere açıkken çekmecelerin kapanmasını önle
        if QApplication.activePopupWidget() is not None:
            if hasattr(self, "dockable_sidebar"): self.dockable_sidebar.cancel_hide_timer()
            if hasattr(self, "dockable_top_bar"): self.dockable_top_bar.cancel_hide_timer()
            if hasattr(self, "dockable_edu_left"): self.dockable_edu_left.cancel_hide_timer()
            if hasattr(self, "waterfall_view") and hasattr(self.waterfall_view, "dockable_wf_controls"):
                self.waterfall_view.dockable_wf_controls.cancel_hide_timer()
            if hasattr(self, "notation_view") and hasattr(self.notation_view, "dockable_ctrl_bar"):
                self.notation_view.dockable_ctrl_bar.cancel_hide_timer()
            return

        cw = self.centralWidget()
        if not cw:
            return
        w = cw.width()
        h = cw.height()
        ws_idx = self.workspace_stack.currentIndex()
        is_fullscreen = getattr(self, "_canvas_fullscreen_active", False)

        # 1. Klasik Eğitim Modu
        if ws_idx == 1:
            if is_fullscreen:
                # Sol kenar: Klasik eğitim sol paneli
                if hasattr(self, "dockable_edu_left") and not self.dockable_edu_left.is_pinned:
                    if lp.x() <= 16 and 0 <= lp.y() <= h:
                        self.dockable_edu_left.slide_in()
                    elif self.dockable_edu_left.is_open:
                        if lp.x() > self.dockable_edu_left.overlay_frame.width() + 25:
                            self.dockable_edu_left.start_hide_timer()
                        else:
                            self.dockable_edu_left.cancel_hide_timer()

                # Üst kenar: Notasyon üst ayar barı
                if hasattr(self, "notation_view") and hasattr(self.notation_view, "dockable_ctrl_bar") and not self.notation_view.dockable_ctrl_bar.is_pinned:
                    if lp.y() <= 16 and 0 <= lp.x() <= w:
                        self.notation_view.dockable_ctrl_bar.slide_in()
                    elif self.notation_view.dockable_ctrl_bar.is_open:
                        if lp.y() > self.notation_view.dockable_ctrl_bar.overlay_frame.height() + 25:
                            self.notation_view.dockable_ctrl_bar.start_hide_timer()
                        else:
                            self.notation_view.dockable_ctrl_bar.cancel_hide_timer()

        # 2. Akış Modu (Waterfall)
        elif ws_idx == 2:
            if is_fullscreen:
                # Üst kenar: Akış modu üst ayar ekranı
                if hasattr(self, "waterfall_view") and hasattr(self.waterfall_view, "dockable_wf_controls") and not self.waterfall_view.dockable_wf_controls.is_pinned:
                    if lp.y() <= 16 and 0 <= lp.x() <= w:
                        self.waterfall_view.dockable_wf_controls.slide_in()
                    elif self.waterfall_view.dockable_wf_controls.is_open:
                        if lp.y() > self.waterfall_view.dockable_wf_controls.overlay_frame.height() + 25:
                            self.waterfall_view.dockable_wf_controls.start_hide_timer()
                        else:
                            self.waterfall_view.dockable_wf_controls.cancel_hide_timer()

        # 3. Global Sidebar & Global Top Bar (İsteğe bağlı gizlendiğinde veya diğer sekmelerde)
        if hasattr(self, "dockable_sidebar") and not self.dockable_sidebar.is_pinned:
            can_trig_sb = (not is_fullscreen) or (ws_idx not in (1,))
            if can_trig_sb:
                if lp.x() <= 16 and 0 <= lp.y() <= h:
                    self.dockable_sidebar.slide_in()
                elif self.dockable_sidebar.is_open:
                    if lp.x() > self.dockable_sidebar.overlay_frame.width() + 25:
                        self.dockable_sidebar.start_hide_timer()
                    else:
                        self.dockable_sidebar.cancel_hide_timer()

        if hasattr(self, "dockable_top_bar") and not self.dockable_top_bar.is_pinned:
            can_trig_tb = (not is_fullscreen) or (ws_idx not in (1, 2))
            if can_trig_tb:
                if lp.y() <= 16 and 0 <= lp.x() <= w:
                    self.dockable_top_bar.slide_in()
                elif self.dockable_top_bar.is_open:
                    if lp.y() > self.dockable_top_bar.overlay_frame.height() + 25:
                        self.dockable_top_bar.start_hide_timer()
                    else:
                        self.dockable_top_bar.cancel_hide_timer()

    # --- ÜST BAR (SENTEZLEYİCİ VE PİYANO MODU GÖSTERGESİ KALDIRILDI) ---
    def setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(6, 6, 6, 6)
        main_layout.setSpacing(6)

        self._fullscreen_buttons = []
        self._piano_toggle_buttons = []
        self._canvas_fullscreen_active = False
        self._fs_left_pinned = False
        self._fs_top_pinned = False
        self._fs_piano_visible = True

        self.top_bar_widget = QWidget()
        top_bar = QHBoxLayout(self.top_bar_widget)
        top_bar.setContentsMargins(0, 0, 0, 0)
        top_bar.setSpacing(5)

        self.btn_top_bar_pin = QPushButton("📌 Sabitle")
        self.btn_top_bar_pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_top_bar_pin.setStyleSheet("font-size: 11px; padding: 3px 8px; font-weight: bold;")
        top_bar.addWidget(self.btn_top_bar_pin)

        top_bar.addWidget(QLabel("🎛️ Sahne:"))
        self.cmb_profile = QComboBox()
        self.cmb_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_profile.addItems(self.profiles)
        self.cmb_profile.currentTextChanged.connect(self.on_profile_changed)
        top_bar.addWidget(self.cmb_profile)

        self.inp_new_profile = QLineEdit()
        self.inp_new_profile.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_new_profile.setPlaceholderText("Yeni sahne adı...")
        self.inp_new_profile.setMaximumWidth(110)
        self.inp_new_profile.returnPressed.connect(self.on_save_profile_clicked)
        top_bar.addWidget(self.inp_new_profile)

        btn_save_prof = QPushButton("💾 Kaydet")
        btn_save_prof.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_save_prof.clicked.connect(self.on_save_profile_clicked)
        top_bar.addWidget(btn_save_prof)

        btn_del_prof = QPushButton("🗑️")
        btn_del_prof.setFixedWidth(28)
        btn_del_prof.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_prof.clicked.connect(self.delete_current_scene_profile)
        top_bar.addWidget(btn_del_prof)

        btn_reset_def = QPushButton("🔄 Sıfırla")
        btn_reset_def.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_reset_def.clicked.connect(self.reset_current_if_default)
        top_bar.addWidget(btn_reset_def)

        btn_open_dir = QPushButton("📂")
        btn_open_dir.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_open_dir.clicked.connect(self.open_profiles_folder)
        top_bar.addWidget(btn_open_dir)

        top_bar.addWidget(QLabel("🔎 Ölçek:"))
        btn_scale_down = QPushButton("-")
        btn_scale_down.setFixedWidth(26)
        btn_scale_down.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_scale_down.clicked.connect(lambda: self.adjust_ui_scale(-5))
        top_bar.addWidget(btn_scale_down)

        self.spn_ui_scale = QSpinBox()
        self.spn_ui_scale.setRange(75, 145)
        self.spn_ui_scale.setSingleStep(5)
        self.spn_ui_scale.setSuffix(" %")
        self.spn_ui_scale.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_ui_scale.setValue(int(self.global_settings.get("ui_scale_pct", 100)))
        self.spn_ui_scale.valueChanged.connect(self.apply_ui_scale)
        top_bar.addWidget(self.spn_ui_scale)

        btn_scale_up = QPushButton("+")
        btn_scale_up.setFixedWidth(26)
        btn_scale_up.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_scale_up.clicked.connect(lambda: self.adjust_ui_scale(5))
        top_bar.addWidget(btn_scale_up)

        # Arka plandaki referanslar için görünmez tutulan nesneler
        self.lbl_driver_badge = QLabel("")
        self.lbl_driver_badge.setVisible(False)
        self.btn_focus_mode = QPushButton("")
        self.btn_focus_mode.setVisible(False)

        self.lbl_last_note = QLabel("Son: --- | Vel: ---")
        self.lbl_last_note.setStyleSheet("color: #ffd166; font-weight: bold;")
        top_bar.addWidget(self.lbl_last_note)

        self.lbl_live_chord = QLabel("🎶 Akor: ---")
        self.lbl_live_chord.setStyleSheet(
            "background-color: #252532; color: #48cae4; font-weight: bold; "
            "padding: 3px 8px; border: 1px solid #3a3a4c; border-radius: 4px;"
        )
        top_bar.addWidget(self.lbl_live_chord)
        top_bar.addStretch()

        self.lbl_pedals = {}
        for p_key, p_title in [("soft", "UNA CORDA"), ("sostenuto", "SOSTENUTO"), ("sustain", "SUSTAIN")]:
            lbl = PedalIndicatorWidget(p_title)
            top_bar.addWidget(lbl)
            self.lbl_pedals[p_key] = lbl
        main_layout.addWidget(self.top_bar_widget)

        # F11 Tam Ekran ve Ctrl+K Klavye Kısayolları
        self.fs_shortcut = QShortcut(QKeySequence("F11"), self)
        self.fs_shortcut.activated.connect(self.toggle_canvas_fullscreen)
        self.esc_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self.esc_shortcut.activated.connect(lambda: self.toggle_canvas_fullscreen() if getattr(self, "_canvas_fullscreen_active", False) else None)
        self.piano_toggle_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self.piano_toggle_shortcut.activated.connect(self.toggle_piano_visibility)

        self.piano_group = QGroupBox("88 Tuş Piyano (A0 - C8)")
        self.piano_group.setMinimumHeight(125)
        self.piano_group.setMaximumHeight(380)
        p_layout = QVBoxLayout(self.piano_group)
        p_layout.setContentsMargins(6, 6, 6, 6)
        self.piano_widget = Piano88Widget()
        self.piano_widget.note_clicked.connect(lambda n, pressed: self.trigger_note(n, pressed))
        self.piano_widget.clicked_anywhere.connect(self.clear_all_focus)
        p_layout.addWidget(self.piano_widget)

        # --- SOL MENÜ (SIDEBAR) VE SAĞ ÇALIŞMA ALANI YATAY SPLITTER ---
        self.horizontal_main_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.horizontal_main_splitter.setChildrenCollapsible(False)

        self.sidebar_frame = QFrame()
        self.sidebar_frame.setMinimumWidth(145)
        self.sidebar_frame.setMaximumWidth(280)
        sb_layout = QVBoxLayout(self.sidebar_frame)
        sb_layout.setContentsMargins(8, 10, 8, 10)
        sb_layout.setSpacing(6)

        hl_sb_head = QHBoxLayout()
        lbl_sb_title = QLabel("🎛️ ÇALIŞMA MODU")
        lbl_sb_title.setStyleSheet("color: #6ab0f3; font-weight: bold; padding-left: 4px; border: none;")
        self.btn_sidebar_pin = QPushButton("📌 Sabitle")
        self.btn_sidebar_pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_sidebar_pin.setStyleSheet("font-size: 11px; padding: 2px 6px; font-weight: bold;")
        hl_sb_head.addWidget(lbl_sb_title)
        hl_sb_head.addStretch()
        hl_sb_head.addWidget(self.btn_sidebar_pin)
        sb_layout.addLayout(hl_sb_head)

        self.sidebar_btn_group = QButtonGroup(self)
        self.sidebar_btn_group.setExclusive(True)
        self.sidebar_buttons = []
        for title, idx in [("🎹 Serbest Çalım", 0), ("🎼 Klasik Eğitim", 1), ("🎮 Akış Modu", 2), ("🎧 Stüdyo & Ayarlar", 3)]:
            btn = QPushButton(title)
            btn.setCheckable(True)
            btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            if idx == 0:
                btn.setChecked(True)
            self.sidebar_btn_group.addButton(btn, idx)
            sb_layout.addWidget(btn)
            self.sidebar_buttons.append(btn)

        sb_layout.addStretch()

        # Sağ Dikey Splitter (Üst: Çalışma Alanı, Alt: 88 Tuş Piyano)
        self.main_splitter = QSplitter(Qt.Orientation.Vertical)
        self.main_splitter.setChildrenCollapsible(False)
        self.main_splitter.setMinimumWidth(580)

        self.workspace_stack = QStackedWidget()
        self.workspace_stack.setMinimumHeight(220)
        self.tabs = QTabWidget()
        self.tabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self.setup_tab_performance()
        self.setup_tab_education()
        self.setup_tab_profile_velocity()
        self.setup_tab_midi_calibration()
        self.setup_tab_engine_and_design()
        self.setup_tab_base_keyboard()
        self.tabs.currentChanged.connect(lambda _: self.clear_all_focus())

        self.page_performance = self.tabs.widget(0)
        self.tabs.removeTab(0)
        self.page_education = self.tabs.widget(0)
        self.tabs.removeTab(0)

        self.waterfall_view = WaterfallFlowWidget(self)
        self.waterfall_view.apply_saved_preferences(
            int(self.global_settings.get("waterfall_lookahead_ms", 2800)),
            int(self.global_settings.get("waterfall_mode", 0)),
            int(self.global_settings.get("waterfall_hand", 0)),
            int(self.global_settings.get("waterfall_pedal", 0)),
            int(self.global_settings.get("waterfall_tempo_pct", 100))
        )
        self.waterfall_view.settings_changed.connect(self._save_waterfall_preferences)
        self.page_flow = self.waterfall_view

        self.settings_scroll = QScrollArea()
        self.settings_scroll.setWidgetResizable(True)
        self.settings_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.settings_scroll.setWidget(self.tabs)

        self.workspace_stack.addWidget(self.page_performance)
        self.workspace_stack.addWidget(self.page_education)
        self.workspace_stack.addWidget(self.page_flow)
        self.workspace_stack.addWidget(self.settings_scroll)

        self.main_splitter.addWidget(self.workspace_stack)
        self.main_splitter.addWidget(self.piano_group)
        self.main_splitter.setStretchFactor(0, 3)
        self.main_splitter.setStretchFactor(1, 1)
        saved_v = self.global_settings.get("splitter_main_v", [540, 210])
        if isinstance(saved_v, list) and len(saved_v) == 2:
            self.main_splitter.setSizes([int(saved_v[0]), int(saved_v[1])])
        else:
            self.main_splitter.setSizes([540, 210])
        self.main_splitter.splitterMoved.connect(lambda *_: self._save_splitter_states())

        self.horizontal_main_splitter.addWidget(self.sidebar_frame)
        self.horizontal_main_splitter.addWidget(self.main_splitter)
        self.horizontal_main_splitter.setStretchFactor(0, 0)
        self.horizontal_main_splitter.setStretchFactor(1, 1)
        saved_h = self.global_settings.get("splitter_main_h", [185, 1100])
        if isinstance(saved_h, list) and len(saved_h) == 2:
            self.horizontal_main_splitter.setSizes([int(saved_h[0]), int(saved_h[1])])
        else:
            self.horizontal_main_splitter.setSizes([185, 1100])
        self.horizontal_main_splitter.splitterMoved.connect(lambda *_: self._save_splitter_states())

        # MusicXML ve parça çözümlerinde donmayan yükleme ekranı (overlay)
        self.loading_overlay = AsyncLoadingOverlay(self.workspace_stack)

        # Global Sol Menü ve Üst Bilgi Barı İçin İsteğe Bağlı Gizleme & Sabitleme Kontrolcüleri
        sb_pinned = bool(self.global_settings.get("sidebar_pinned", True))
        tb_pinned = bool(self.global_settings.get("top_bar_pinned", True))

        self.dockable_sidebar = DockableSlidePanel(
            self.sidebar_frame, self.horizontal_main_splitter, 'splitter', 0, central, 'left', self.btn_sidebar_pin,
            initial_pinned=sb_pinned, hide_pin_in_normal_mode=False
        )
        self.dockable_top_bar = DockableSlidePanel(
            self.top_bar_widget, main_layout, 'layout', 0, central, 'top', self.btn_top_bar_pin,
            initial_pinned=tb_pinned, hide_pin_in_normal_mode=False
        )

        self.dockable_sidebar.on_pin_changed = lambda p: (self.global_settings.update({"sidebar_pinned": bool(p)}), self.save_global_settings())
        self.dockable_top_bar.on_pin_changed = lambda p: (self.global_settings.update({"top_bar_pinned": bool(p)}), self.save_global_settings())

        main_layout.addWidget(self.horizontal_main_splitter, 1)
        self.sidebar_btn_group.idClicked.connect(self.switch_workspace_mode)

        self.apply_ui_scale(int(self.global_settings.get("ui_scale_pct", 100)))
        self.refresh_profile_ui()
        self.refresh_audio_targets_ui()
        self.refresh_recordings_list_ui()
        self.refresh_pieces_library_ui()
        # Ağır QObject ağacı taramasını açılışı dondurmaması için gecikmeli/arka planda yap
        QTimer.singleShot(1500, self._register_all_widget_defaults)
        self._restore_saved_session_state()

    def setup_tab_performance(self):
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(4, 4, 4, 4)

        perf_splitter = QSplitter(Qt.Orientation.Horizontal)
        perf_splitter.setChildrenCollapsible(False)

        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QFrame.Shape.NoFrame)
        left_scroll.setMinimumWidth(240)
        left_scroll.setMaximumWidth(520)
        left_widget = QWidget()
        left_col = QVBoxLayout(left_widget)
        left_col.setContentsMargins(0, 0, 4, 0)

        grp_play = QGroupBox("Çalım & İnsansılaştırma (Yalnızca PC Klavyesi)")
        fl_play = QFormLayout(grp_play)

        self.spn_octave = QSpinBox()
        self.spn_octave.setRange(0, 8)
        self.spn_octave.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_octave.valueChanged.connect(self.update_profile_from_ui)
        fl_play.addRow("Merkez Oktav:", self.spn_octave)

        self.spn_transpose = QSpinBox()
        self.spn_transpose.setRange(-24, 24)
        self.spn_transpose.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_transpose.valueChanged.connect(self.update_profile_from_ui)
        fl_play.addRow("Transpoze:", self.spn_transpose)

        self.spn_def_vel = QSpinBox()
        self.spn_def_vel.setRange(1, 127)
        self.spn_def_vel.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_def_vel.valueChanged.connect(self.update_profile_from_ui)
        fl_play.addRow("Varsayılan PC Şiddeti:", self.spn_def_vel)

        self.spn_humanize = QSpinBox()
        self.spn_humanize.setRange(0, 35)
        self.spn_humanize.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_humanize.valueChanged.connect(self.update_profile_from_ui)
        fl_play.addRow("İnsansılaştırma (±):", self.spn_humanize)
        left_col.addWidget(grp_play)

        grp_metro = QGroupBox("Dahili Metronom")
        fl_metro = QFormLayout(grp_metro)
        self.spn_bpm = QSpinBox()
        self.spn_bpm.setRange(30, 300)
        self.spn_bpm.setValue(120)
        self.spn_bpm.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_bpm.valueChanged.connect(self.on_bpm_changed)
        fl_metro.addRow("Tempo (BPM):", self.spn_bpm)

        self.cmb_signature = QComboBox()
        self.cmb_signature.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_signature.addItems(["4/4", "3/4", "2/4", "6/8", "5/4", "7/8"])
        self.cmb_signature.currentTextChanged.connect(self.on_sig_changed)
        fl_metro.addRow("Ölçü:", self.cmb_signature)

        self.btn_metro_toggle = QPushButton("Metronomu Başlat")
        self.btn_metro_toggle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_metro_toggle.setCheckable(True)
        self.btn_metro_toggle.clicked.connect(self.toggle_metronome)
        fl_metro.addRow(self.btn_metro_toggle)

        self.lbl_metro_beat = QLabel("Vuruş: -")
        self.lbl_metro_beat.setStyleSheet("font-weight: bold; color: #06d6a0;")
        fl_metro.addRow(self.lbl_metro_beat)
        left_col.addWidget(grp_metro)
        left_col.addStretch()
        left_scroll.setWidget(left_widget)

        grp_rec = QGroupBox("Evrensel SMF Kayıt & Çalma Kütüphanesi (.mid)")
        grp_rec.setMinimumWidth(340)
        vl_rec = QVBoxLayout(grp_rec)
        hl_rec_top = QHBoxLayout()
        self.inp_rec_name = QLineEdit()
        self.inp_rec_name.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_rec_name.setPlaceholderText("Kayıt adı (örn: yeni_parca)...")
        hl_rec_top.addWidget(self.inp_rec_name, 1)
        self.btn_rec = QPushButton("● Yeni Kayıt")
        self.btn_rec.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_rec.setCheckable(True)
        self.btn_rec.clicked.connect(self.toggle_recording)
        hl_rec_top.addWidget(self.btn_rec)
        btn_open_ext = QPushButton("📂 Dosya Aç (.mid/.xml/.mxl)")
        btn_open_ext.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_open_ext.clicked.connect(self.open_external_file_in_performance)
        hl_rec_top.addWidget(btn_open_ext)
        vl_rec.addLayout(hl_rec_top)

        self.lst_recordings = QListWidget()
        self.lst_recordings.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.lst_recordings.itemSelectionChanged.connect(self.on_recording_selected_from_list)
        vl_rec.addWidget(self.lst_recordings, 1)

        hl_list_actions = QHBoxLayout()
        self.btn_play = QPushButton("▶ Oynat")
        self.btn_play.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_play.clicked.connect(self.play_recorded)
        hl_list_actions.addWidget(self.btn_play)
        self.btn_pause_perf = QPushButton("⏸ Duraklat")
        self.btn_pause_perf.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_pause_perf.clicked.connect(self.toggle_pause_playback)
        hl_list_actions.addWidget(self.btn_pause_perf)
        self.btn_stop = QPushButton("■ Durdur")
        self.btn_stop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_stop.clicked.connect(self.stop_playback)
        hl_list_actions.addWidget(self.btn_stop)

        hl_list_actions.addWidget(QLabel("Hız:"))
        self.spn_perf_tempo_pct = QSpinBox()
        self.spn_perf_tempo_pct.setRange(25, 300)
        self.spn_perf_tempo_pct.setSingleStep(5)
        self.spn_perf_tempo_pct.setValue(100)
        self.spn_perf_tempo_pct.setSuffix(" %")
        self.spn_perf_tempo_pct.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_perf_tempo_pct.valueChanged.connect(self._sync_tempo_from_perf)
        hl_list_actions.addWidget(self.spn_perf_tempo_pct)

        btn_rename_rec = QPushButton("✏️ Ad Değiştir")
        btn_rename_rec.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_rename_rec.clicked.connect(self.rename_selected_recording)
        hl_list_actions.addWidget(btn_rename_rec)
        btn_del_rec = QPushButton("🗑️ Sil")
        btn_del_rec.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_rec.setStyleSheet("background-color: #780000; color: white;")
        btn_del_rec.clicked.connect(self.delete_selected_recording)
        hl_list_actions.addWidget(btn_del_rec)
        vl_rec.addLayout(hl_list_actions)
        self.lbl_rec_status = QLabel("Hazır.")
        self.lbl_rec_status.setStyleSheet("color: #8ecae6; font-weight: bold;")
        vl_rec.addWidget(self.lbl_rec_status)

        hl_exports = QHBoxLayout()
        btn_export_smart = QPushButton("💾 Seçili SMF'i WAV Aktar")
        btn_export_smart.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_export_smart.setStyleSheet("background-color: #2a9d8f; color: white; font-weight: bold;")
        btn_export_smart.clicked.connect(self.export_wav_smart)
        hl_exports.addWidget(btn_export_smart)
        btn_export_live = QPushButton("🎙️ Canlı Çalarak Kaydet")
        btn_export_live.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_export_live.clicked.connect(self.export_wav_live_carla)
        hl_exports.addWidget(btn_export_live)
        vl_rec.addLayout(hl_exports)

        perf_splitter.addWidget(left_scroll)
        perf_splitter.addWidget(grp_rec)
        perf_splitter.setStretchFactor(0, 1)
        perf_splitter.setStretchFactor(1, 2)
        perf_splitter.setSizes([340, 720])
        tab_layout.addWidget(perf_splitter)
        self.tabs.addTab(tab, "Performans & Kayıt")

    def switch_workspace_mode(self, mode_idx: int):
        prev_idx = self.workspace_stack.currentIndex()
        if prev_idx != mode_idx:
            if prev_idx == 2 and hasattr(self, "waterfall_view") and self.waterfall_view.is_running and not self.waterfall_view.is_paused:
                self.waterfall_view.toggle_start_pause()
            elif prev_idx == 1:
                if self.edu_preview_playing and self.sequencer.is_playing():
                    self.toggle_pause_playback(auto_reason="Sekme değiştirildi")
                elif self.edu_active and self.edu_flow_active and not self.edu_flow_paused:
                    self.toggle_pause_playback(auto_reason="Sekme değiştirildi")
                elif self.edu_active:
                    self._clear_edu_auto_timers()
                    self._release_all_auto_hand_notes()
                    self._clean_all_hanging_voices()
            elif prev_idx == 0 and self.sequencer.is_playing() and not self.edu_preview_playing:
                self.toggle_pause_playback(auto_reason="Sekme değiştirildi")
            self._release_all_auto_hand_notes()
        self.workspace_stack.setCurrentIndex(mode_idx)
        self.piano_group.setVisible(mode_idx != 3)
        self.global_settings["active_workspace_idx"] = int(mode_idx)
        self.save_global_settings()
        if mode_idx == 1 and self.notation_view and self.notation_view.page_ready:
            QTimer.singleShot(60, lambda: self.notation_view.web_view.page().runJavaScript(
                "if (window.checkDeferredRender) window.checkDeferredRender();"
            ))
            QTimer.singleShot(100, self._update_notation_ab_highlight)
        self.clear_all_focus()

    def setup_tab_education(self):
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(4, 4, 4, 4)

        self.edu_splitter = QSplitter(Qt.Orientation.Horizontal)
        self.edu_splitter.setChildrenCollapsible(False)

        # Kompakt Sıfır-Kaydırma Sol Panel (QScrollArea kaldırıldı)
        self.edu_left_panel = QWidget()
        self.edu_left_panel.setMinimumWidth(280)
        self.edu_left_panel.setMaximumWidth(325)
        left_col = QVBoxLayout(self.edu_left_panel)
        left_col.setContentsMargins(2, 2, 2, 2)
        left_col.setSpacing(4)

        # Tam Ekran Sabitleme Barı (Normal modda gizli, tam ekranda görünür)
        hl_edu_pin = QHBoxLayout()
        lbl_edu_head = QLabel("🎼 Klasik Eğitim")
        lbl_edu_head.setStyleSheet("color: #48cae4; font-weight: bold;")
        self.btn_edu_panel_pin = QPushButton("📌 Sabitle")
        self.btn_edu_panel_pin.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_edu_panel_pin.setStyleSheet("font-size: 11px; padding: 2px 8px; font-weight: bold; background-color: #0077b6; color: white;")
        self.btn_edu_panel_pin.setVisible(False)
        hl_edu_pin.addWidget(lbl_edu_head)
        hl_edu_pin.addStretch()
        hl_edu_pin.addWidget(self.btn_edu_panel_pin)
        left_col.addLayout(hl_edu_pin)

        grp_cfg = QGroupBox("Eğitim Ayarları")
        fl_cfg = QFormLayout(grp_cfg)
        fl_cfg.setContentsMargins(6, 4, 6, 4)
        fl_cfg.setVerticalSpacing(4)
        fl_cfg.setHorizontalSpacing(6)
        self.fl_edu_cfg = fl_cfg

        self.cmb_edu_mode = QComboBox()
        self.cmb_edu_mode.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_edu_mode.addItems([
            "Parça Çalışması: Beklemeli (Adım Adım)",
            "Parça Çalışması: Akıcı Eşlik (Canlı Akış)",
            "Gam Çalışması (Sıralı)",
            "Akor Çalışması (Eşzamanlı)",
            "Rastgele Gam Sınavı (Quiz)",
            "Rastgele Akor Sınavı (Quiz)",
            "👂 Kulak Eğitimi: Aralık Bulma (Interval)",
            "👂 Kulak Eğitimi: Akor Tanıma (Chord Ear)",
            "👂 Kulak Eğitimi: Melodi Tekrarı (Melodic)"
        ])
        self.cmb_edu_mode.currentTextChanged.connect(self.on_edu_mode_changed)
        fl_cfg.addRow("Mod:", self.cmb_edu_mode)

        self.w_edu_source = QWidget()
        vl_src = QVBoxLayout(self.w_edu_source)
        vl_src.setContentsMargins(0, 0, 0, 0)
        vl_src.setSpacing(3)
        hl_file = QHBoxLayout()
        btn_load_piece = QPushButton("📂 Parça Yükle")
        btn_load_piece.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_load_piece.setStyleSheet("background-color: #2a9d8f; color: white; font-weight: bold;")
        btn_load_piece.clicked.connect(self.load_piece_for_education)
        btn_load_rec_piece = QPushButton("🎵 Seçili Kayıt")
        btn_load_rec_piece.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_load_rec_piece.clicked.connect(self.load_selected_recording_for_education)
        hl_file.addWidget(btn_load_piece, 1)
        hl_file.addWidget(btn_load_rec_piece)
        vl_src.addLayout(hl_file)

        hl_lib = QHBoxLayout()
        self.cmb_edu_library = QComboBox()
        self.cmb_edu_library.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_edu_library.activated.connect(self.on_edu_library_piece_selected)
        btn_ref_lib = QPushButton("🔄")
        btn_ref_lib.setFixedWidth(28)
        btn_ref_lib.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_ref_lib.clicked.connect(self.refresh_pieces_library_ui)
        hl_lib.addWidget(self.cmb_edu_library, 1)
        hl_lib.addWidget(btn_ref_lib)
        vl_src.addLayout(hl_lib)
        fl_cfg.addRow("Kaynak:", self.w_edu_source)

        self.cmb_edu_hand = QComboBox()
        self.cmb_edu_hand.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_edu_hand.addItems([
            "İki El Birlikte (Tam)",
            "Sadece Sağ El (Sol Otomatik)",
            "Sadece Sol El (Sağ Otomatik)"
        ])
        self.cmb_edu_hand.currentTextChanged.connect(self.on_edu_hand_changed)
        fl_cfg.addRow("El Seçimi:", self.cmb_edu_hand)

        self.cmb_edu_pedal = QComboBox()
        self.cmb_edu_pedal.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_edu_pedal.addItems([
            "Pedal Rehberi (Görsel + Serbest)",
            "Pedal Zorunlu (Pedala Basmayı Bekle)",
            "Otomatik Pedal (Program Basar)"
        ])
        self.cmb_edu_pedal.currentTextChanged.connect(self._on_edu_pedal_changed)
        fl_cfg.addRow("Pedal:", self.cmb_edu_pedal)

        self.spn_edu_tempo_pct = QSpinBox()
        self.spn_edu_tempo_pct.setRange(25, 300)
        self.spn_edu_tempo_pct.setSingleStep(5)
        self.spn_edu_tempo_pct.setValue(100)
        self.spn_edu_tempo_pct.setSuffix(" %")
        self.spn_edu_tempo_pct.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_edu_tempo_pct.valueChanged.connect(self.on_edu_tempo_changed)
        fl_cfg.addRow("Tempo:", self.spn_edu_tempo_pct)

        self.cmb_edu_root = QComboBox()
        self.cmb_edu_root.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_edu_root.addItems(NOTE_NAMES)
        self.cmb_edu_root.setCurrentText("C")
        self.cmb_edu_root.currentTextChanged.connect(lambda _: self._on_scale_chord_param_changed())
        fl_cfg.addRow("Kök Nota:", self.cmb_edu_root)

        self.cmb_edu_type = QComboBox()
        self.cmb_edu_type.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_edu_type.addItems(list(SCALES_DICT.keys()))
        self.cmb_edu_type.currentTextChanged.connect(lambda _: self._on_scale_chord_param_changed())
        fl_cfg.addRow("Gam/Akor:", self.cmb_edu_type)

        self.spn_edu_octave = QSpinBox()
        self.spn_edu_octave.setRange(1, 6)
        self.spn_edu_octave.setValue(4)
        self.spn_edu_octave.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_edu_octave.valueChanged.connect(lambda _: self._on_scale_chord_param_changed())
        fl_cfg.addRow("Oktav:", self.spn_edu_octave)

        self.cmb_edu_dir = QComboBox()
        self.cmb_edu_dir.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_edu_dir.addItems([
            "Çıkıcı ve İnici (Tam)",
            "Yalnızca Çıkıcı (Ascending)",
            "Yalnızca İnici (Descending)"
        ])
        self.cmb_edu_dir.currentTextChanged.connect(lambda _: self._on_scale_chord_param_changed())
        fl_cfg.addRow("Yön / Çevrim:", self.cmb_edu_dir)
        left_col.addWidget(grp_cfg)

        self.grp_ab = QGroupBox("🔁 A-B Döngüsü")
        fl_ab = QFormLayout(self.grp_ab)
        fl_ab.setContentsMargins(6, 4, 6, 4)
        fl_ab.setVerticalSpacing(3)

        hl_ab_prof = QHBoxLayout()
        self.cmb_edu_ab_profile = QComboBox()
        self.cmb_edu_ab_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_edu_ab_profile.activated.connect(lambda _: self.on_ab_profile_selected(from_waterfall=False))
        self.inp_edu_ab_prof_name = QLineEdit()
        self.inp_edu_ab_prof_name.setPlaceholderText("Bölge...")
        self.inp_edu_ab_prof_name.setMaximumWidth(70)
        self.inp_edu_ab_prof_name.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        btn_edu_save_ab = QPushButton("💾")
        btn_edu_save_ab.setFixedWidth(28)
        btn_edu_save_ab.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_edu_save_ab.clicked.connect(lambda: self.save_ab_profile_for_current_piece(from_waterfall=False))
        btn_edu_del_ab = QPushButton("🗑️")
        btn_edu_del_ab.setFixedWidth(28)
        btn_edu_del_ab.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_edu_del_ab.clicked.connect(lambda: self.delete_ab_profile_for_current_piece(from_waterfall=False))
        hl_ab_prof.addWidget(self.cmb_edu_ab_profile, 1)
        hl_ab_prof.addWidget(self.inp_edu_ab_prof_name)
        hl_ab_prof.addWidget(btn_edu_save_ab)
        hl_ab_prof.addWidget(btn_edu_del_ab)
        fl_ab.addRow(hl_ab_prof)

        hl_ab_pts = QHBoxLayout()
        self.chk_edu_ab_loop = QCheckBox("Aktif")
        self.chk_edu_ab_loop.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_edu_ab_loop.toggled.connect(lambda _: self.on_ab_loop_controls_changed(from_waterfall=False))
        self.spn_edu_loop_a = QSpinBox()
        self.spn_edu_loop_a.setRange(1, 9999)
        self.spn_edu_loop_a.setValue(1)
        self.spn_edu_loop_a.setPrefix("A:")
        self.spn_edu_loop_a.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_edu_loop_a.valueChanged.connect(lambda _: self.on_ab_loop_controls_changed(from_waterfall=False))
        btn_set_a = QPushButton("[A]")
        btn_set_a.setFixedWidth(26)
        btn_set_a.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_set_a.clicked.connect(lambda: self.spn_edu_loop_a.setValue(max(1, self.piece_step_idx + 1)))

        self.spn_edu_loop_b = QSpinBox()
        self.spn_edu_loop_b.setRange(2, 9999)
        self.spn_edu_loop_b.setValue(16)
        self.spn_edu_loop_b.setPrefix("B:")
        self.spn_edu_loop_b.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_edu_loop_b.valueChanged.connect(lambda _: self.on_ab_loop_controls_changed(from_waterfall=False))
        btn_set_b = QPushButton("[B]")
        btn_set_b.setFixedWidth(26)
        btn_set_b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_set_b.clicked.connect(lambda: self.spn_edu_loop_b.setValue(max(self.spn_edu_loop_a.value() + 1, self.piece_step_idx + 1)))

        hl_ab_pts.addWidget(self.chk_edu_ab_loop)
        hl_ab_pts.addWidget(self.spn_edu_loop_a)
        hl_ab_pts.addWidget(btn_set_a)
        hl_ab_pts.addWidget(self.spn_edu_loop_b)
        hl_ab_pts.addWidget(btn_set_b)
        fl_ab.addRow(hl_ab_pts)

        hl_spd_tr = QHBoxLayout()
        self.chk_edu_speed_trainer = QCheckBox("🚀 +%5 Hızlan")
        self.chk_edu_speed_trainer.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_edu_speed_trainer.toggled.connect(lambda _: self.on_ab_loop_controls_changed(from_waterfall=False))
        self.spn_edu_target_tempo = QSpinBox()
        self.spn_edu_target_tempo.setRange(50, 250)
        self.spn_edu_target_tempo.setSingleStep(5)
        self.spn_edu_target_tempo.setValue(100)
        self.spn_edu_target_tempo.setPrefix("Hedef: ")
        self.spn_edu_target_tempo.setSuffix(" %")
        self.spn_edu_target_tempo.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_edu_target_tempo.valueChanged.connect(lambda _: self.on_ab_loop_controls_changed(from_waterfall=False))
        hl_spd_tr.addWidget(self.chk_edu_speed_trainer)
        hl_spd_tr.addWidget(self.spn_edu_target_tempo)
        fl_ab.addRow(hl_spd_tr)
        left_col.addWidget(self.grp_ab)

        hl_btns1 = QHBoxLayout()
        self.btn_edu_toggle = QPushButton("🎓 Eğitimi Başlat")
        self.btn_edu_toggle.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_edu_toggle.setCheckable(True)
        self.btn_edu_toggle.setStyleSheet("font-weight: bold;")
        self.btn_edu_toggle.clicked.connect(self.toggle_education_mode)
        hl_btns1.addWidget(self.btn_edu_toggle)

        self.btn_edu_preview = QPushButton("🔊 Örnek Dinle")
        self.btn_edu_preview.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_edu_preview.setStyleSheet("background-color: #3a506b; color: white; font-weight: bold;")
        self.btn_edu_preview.clicked.connect(self.preview_current_exercise)
        hl_btns1.addWidget(self.btn_edu_preview)
        left_col.addLayout(hl_btns1)

        hl_btns2 = QHBoxLayout()
        self.btn_edu_pause = QPushButton("⏸️ Duraklat")
        self.btn_edu_pause.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_edu_pause.setStyleSheet("background-color: #4a4e69; color: white; font-weight: bold;")
        self.btn_edu_pause.clicked.connect(self.toggle_pause_playback)
        hl_btns2.addWidget(self.btn_edu_pause)

        self.btn_edu_next = QPushButton("⏭️ Başa Sar / Sonraki")
        self.btn_edu_next.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_edu_next.clicked.connect(self._on_edu_reset_to_start_clicked)
        hl_btns2.addWidget(self.btn_edu_next)
        left_col.addLayout(hl_btns2)

        hl_ear_btns = QHBoxLayout()
        self.btn_ear_replay = QPushButton("🔁 Tekrar")
        self.btn_ear_replay.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_ear_replay.clicked.connect(self.replay_ear_training_prompt)
        hl_ear_btns.addWidget(self.btn_ear_replay)

        self.btn_ear_hint = QPushButton("💡 İpucu")
        self.btn_ear_hint.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_ear_hint.clicked.connect(self.reveal_ear_training_hint)
        hl_ear_btns.addWidget(self.btn_ear_hint)

        btn_show_report = QPushButton("📊 Karne")
        btn_show_report.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_show_report.setStyleSheet("background-color: #6d597a; color: white; font-weight: bold;")
        btn_show_report.clicked.connect(self.show_performance_report_dialog)
        hl_ear_btns.addWidget(btn_show_report)
        left_col.addLayout(hl_ear_btns)

        hl_stats = QHBoxLayout()
        self.lbl_edu_score = QLabel("✅ 0  |  ❌ 0  |  🔥 0")
        self.lbl_edu_score.setStyleSheet("font-weight: bold; color: #8ecae6;")
        hl_stats.addWidget(self.lbl_edu_score)
        btn_reset_score = QPushButton("Sıfırla")
        btn_reset_score.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_reset_score.clicked.connect(self.reset_edu_stats)
        hl_stats.addWidget(btn_reset_score)
        left_col.addLayout(hl_stats)

        left_col.addStretch()

        # SAĞ PANEL: Nota Kağıdı (Bilgi kutuları yer kaplamaması için tamamen gizlendi)
        right_widget = QWidget()
        right_widget.setMinimumWidth(380)
        right_col = QVBoxLayout(right_widget)
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(0)

        # Arka plan referansları için gizli tutulan etiketler
        self.lbl_midi_warning = QLabel("")
        self.lbl_midi_warning.setVisible(False)
        self.lbl_edu_title = QLabel("")
        self.lbl_edu_title.setVisible(False)
        self.lbl_edu_prompt = QLabel("")
        self.lbl_edu_prompt.setVisible(False)
        self.lbl_edu_notes_list = QLabel("")
        self.lbl_edu_notes_list.setVisible(False)

        top_info_bar = QHBoxLayout()
        top_info_bar.setContentsMargins(2, 0, 2, 2)
        self.pbar_edu_hold = QProgressBar()
        self.pbar_edu_hold.setRange(0, 100)
        self.pbar_edu_hold.setValue(0)
        self.pbar_edu_hold.setMaximumWidth(180)
        self.pbar_edu_hold.setMaximumHeight(12)
        self.pbar_edu_hold.setFormat("Basılı Tut: %p%")
        top_info_bar.addWidget(self.pbar_edu_hold)

        self.lbl_edu_metrics = QLabel("Hız: --- ms | İsabet: --- | Skala: ---")
        self.lbl_edu_metrics.setStyleSheet("font-size: 10px; color: #8ecae6;")
        top_info_bar.addWidget(self.lbl_edu_metrics)
        top_info_bar.addStretch()
        right_col.addLayout(top_info_bar)

        self.notation_view = DynamicNotationWidget(studio=self)
        self.notation_view.apply_saved_preferences(
            int(self.global_settings.get("notation_zoom_pct", 92)),
            bool(self.global_settings.get("notation_horizontal", False)),
            bool(self.global_settings.get("notation_follow_cursor", True))
        )
        self.notation_view.preferences_changed.connect(self._save_notation_preferences)
        self.notation_view.seek_requested.connect(self.on_notation_seek_requested)
        self.notation_view.render_will_start.connect(self.on_notation_render_will_start)
        right_col.addWidget(self.notation_view, 1)

        self.edu_splitter.addWidget(self.edu_left_panel)
        self.edu_splitter.addWidget(right_widget)
        self.edu_splitter.setStretchFactor(0, 0)
        self.edu_splitter.setStretchFactor(1, 1)
        self.edu_splitter.setSizes([310, 1600])
        self.edu_splitter.splitterMoved.connect(lambda *_: self._save_splitter_states())

        tab_layout.addWidget(self.edu_splitter)

        self.dockable_edu_left = DockableSlidePanel(
            self.edu_left_panel, self.edu_splitter, 'splitter', 0, tab, 'left', self.btn_edu_panel_pin,
            initial_pinned=True, hide_pin_in_normal_mode=True
        )

        self.tabs.addTab(tab, "🎓 Eğitim & Dinamik Notasyon")
        self.on_edu_mode_changed(self.cmb_edu_mode.currentText())

    def _compute_scale_or_chord_notes(self):
        mode_txt = self.cmb_edu_mode.currentText()
        is_chord = "Akor" in mode_txt
        root_name = self.cmb_edu_root.currentText()
        chosen_type = self.cmb_edu_type.currentText()
        octave = self.spn_edu_octave.value()
        root_midi = (octave + 1) * 12 + NOTE_NAMES.index(root_name)
        dir_or_inv = self.cmb_edu_dir.currentText()

        if is_chord:
            intervals = list(CHORDS_DICT.get(chosen_type, [0, 4, 7]))
            if "1. Çevrim" in dir_or_inv and len(intervals) >= 3:
                intervals = intervals[1:] + [intervals[0] + 12]
            elif "2. Çevrim" in dir_or_inv and len(intervals) >= 3:
                intervals = intervals[2:] + [intervals[0] + 12, intervals[1] + 12]
            seq = [root_midi + iv for iv in intervals if 21 <= root_midi + iv <= 108]
        else:
            intervals = list(SCALES_DICT.get(chosen_type, [0, 2, 4, 5, 7, 9, 11, 12]))
            asc_notes = [root_midi + iv for iv in intervals if 21 <= root_midi + iv <= 108]
            if "Yalnızca Çıkıcı" in dir_or_inv:
                seq = asc_notes
            elif "Yalnızca İnici" in dir_or_inv:
                seq = list(reversed(asc_notes))
            else:
                seq = asc_notes + list(reversed(asc_notes[:-1]))
        title = f"{root_name} {chosen_type} ({dir_or_inv.split(' (')[0]})"
        return is_chord, seq, title

    def _on_scale_chord_param_changed(self):
        if self.edu_active:
            self.setup_edu_exercise(force_new_random=False)
        else:
            self._refresh_scale_chord_notation_preview()
        self.clear_all_focus()

    def _refresh_scale_chord_notation_preview(self):
        mode_txt = self.cmb_edu_mode.currentText()
        if "Parça Çalışması" in mode_txt or not self.notation_view:
            return
        is_chord, seq, title = self._compute_scale_or_chord_notes()
        if is_chord:
            ex_steps = [{"rh": {n} if n >= 60 else set(), "lh": {n} if n < 60 else set(), "all": {n}} for n in seq]
            ex_steps.append({"rh": {n for n in seq if n >= 60}, "lh": {n for n in seq if n < 60}, "all": set(seq)})
        else:
            ex_steps = [{"rh": {n} if n >= 60 else set(), "lh": {n} if n < 60 else set(), "all": {n}} for n in seq]
        f_list = compute_scale_or_chord_Traversal_fingers(seq, is_chord, self.cmb_edu_root.currentText(), self.cmb_edu_dir.currentText())
        f_dict = {n: f_list[i] for i, n in enumerate(seq) if i < len(f_list)}
        self.piano_widget.set_education_highlights(
            guide=set(), target=set(), correct=set(seq), wrong=set(), hold_progress={}, fingers=f_dict
        )
        xml_s = PieceStepParser.steps_to_musicxml(title, ex_steps)
        self.notation_view.load_musicxml(xml_s, title)

    def _reset_all_pedal_edu_visuals(self):
        for w in self.lbl_pedals.values():
            if hasattr(w, "reset_edu"):
                w.reset_edu()

    def _start_pedal_bars_for_playback(self, events: list, speed_ratio: float, ql_timeline: list = None, start_offset: float = 0.0):
        self.pedal_playback_timer.stop()
        self.playback_pedal_spans = PieceStepParser.extract_pedal_spans_from_events(events)
        if ql_timeline is not None:
            self.playback_ql_timeline = sorted(list(ql_timeline), key=lambda x: x[0])
        else:
            tl = []
            for ev in events:
                if ev.get("type") == "note_on" and "ql" in ev:
                    tl.append((float(ev["time"]), float(ev["ql"])))
            tl.sort(key=lambda x: x[0])
            self.playback_ql_timeline = tl
        self.playback_ql_times = [pt[0] for pt in self.playback_ql_timeline]
        self.playback_speed_ratio = max(0.1, float(speed_ratio))
        self.playback_start_clock = time.perf_counter() - (max(0.0, float(start_offset)) / self.playback_speed_ratio)
        self.pedal_playback_timer.start()

    def _tick_playback_pedal_bars(self):
        if not self.sequencer.is_playing():
            self.pedal_playback_timer.stop()
            self._reset_all_pedal_edu_visuals()
            return
        piece_now = (time.perf_counter() - self.playback_start_clock) * self.playback_speed_ratio

        if self.playback_ql_timeline and self.notation_view:
            total_pts = len(self.playback_ql_timeline)
            times_arr = getattr(self, "playback_ql_times", None)
            if not times_arr or len(times_arr) != total_pts:
                times_arr = [pt[0] for pt in self.playback_ql_timeline]
                self.playback_ql_times = times_arr
            pos = bisect.bisect_right(times_arr, piece_now + 0.015) - 1
            curr_idx = max(0, min(total_pts - 1, pos))
            curr_ql = self.playback_ql_timeline[curr_idx][1]
            self.notation_view.sync_to_ql(curr_ql, state="flowing")
            if self.edu_preview_playing:
                pct = int(((curr_idx + 1) / max(1, total_pts)) * 100)
                self.pbar_edu_hold.setValue(pct)
                self.pbar_edu_hold.setFormat(f"🔊 Dinleniyor: {curr_idx + 1}/{total_pts} (%{pct})")

        for p_key, w in self.lbl_pedals.items():
            active_sp = None
            next_sp = None
            for sp in self.playback_pedal_spans:
                if sp["pedal"] != p_key:
                    continue
                if sp["start"] <= piece_now <= sp["end"]:
                    active_sp = sp
                    break
                elif sp["start"] > piece_now and (sp["start"] - piece_now) <= 0.8 * self.playback_speed_ratio:
                    next_sp = sp
                    break
            if active_sp is not None:
                prog = (piece_now - active_sp["start"]) / max(0.08, active_sp["dur"])
                rem_s = max(0.0, (active_sp["end"] - piece_now) / self.playback_speed_ratio)
                w.set_edu_visual(target=True, guide=False, correct=True, wrong=False, progress=prog, extra_text=f"{rem_s:.1f}s")
            elif next_sp is not None:
                w.set_edu_visual(target=False, guide=True, correct=False, wrong=False, progress=0.0, extra_text=f"({next_sp['dur']/self.playback_speed_ratio:.1f}s)")
            else:
                w.reset_edu()

    def get_current_tempo_ratio(self) -> float:
        return max(0.25, self.spn_edu_tempo_pct.value() / 100.0)

    def _sync_tempo_from_perf(self, val: int):
        if hasattr(self, "spn_edu_tempo_pct") and self.spn_edu_tempo_pct.value() != val:
            self.spn_edu_tempo_pct.blockSignals(True)
            self.spn_edu_tempo_pct.setValue(val)
            self.spn_edu_tempo_pct.blockSignals(False)
            self._recalculate_active_step_tempo()

    def on_edu_tempo_changed(self, val: int):
        if hasattr(self, "spn_perf_tempo_pct") and self.spn_perf_tempo_pct.value() != val:
            self.spn_perf_tempo_pct.blockSignals(True)
            self.spn_perf_tempo_pct.setValue(val)
            self.spn_perf_tempo_pct.blockSignals(False)
        self._recalculate_active_step_tempo()

    def on_edu_hand_changed(self, _txt: str):
        self._clear_edu_auto_timers()
        self._clean_all_hanging_voices()
        self.piece_step_idx = 0
        if self.edu_active:
            self.setup_edu_exercise(force_new_random=False)
        self.clear_all_focus()

    def _recalculate_active_step_tempo(self):
        if not self.edu_active:
            return
        mode_txt = self.cmb_edu_mode.currentText()
        if "Parça Çalışması: Akıcı Eşlik" in mode_txt:
            self._start_flowing_accompaniment(reset_pos=False)
        elif "Parça Çalışması: Beklemeli" in mode_txt:
            self._prepare_current_piece_step(trigger_auto=False)
        else:
            self.setup_edu_exercise(force_new_random=False)

    def _clear_edu_auto_timers(self):
        for t in self.edu_auto_timers:
            try:
                t.stop()
            except Exception:
                pass
        self.edu_auto_timers.clear()

    def _release_all_auto_hand_notes(self):
        if hasattr(self, "edu_auto_note_release_timers"):
            for t in list(self.edu_auto_note_release_timers.values()):
                try:
                    t.stop()
                except Exception:
                    pass
            self.edu_auto_note_release_timers.clear()
        if hasattr(self, "edu_auto_active_notes"):
            for n in list(self.edu_auto_active_notes):
                self.edu_auto_active_notes.discard(n)
                is_user_holding = (n in self.edu_user_held_notes) or (
                    hasattr(self, "waterfall_view") and self.waterfall_view and (n in self.waterfall_view.canvas.active_user_notes)
                )
                if not is_user_holding:
                    self.trigger_note(n, False, 0, from_sequencer=True)

    def _schedule_edu_timer(self, delay_ms: int, callback):
        t = QTimer(self)
        t.setSingleShot(True)
        def _wrapped():
            if t in self.edu_auto_timers:
                self.edu_auto_timers.remove(t)
            callback()
        t.timeout.connect(_wrapped)
        self.edu_auto_timers.append(t)
        t.start(max(1, int(delay_ms)))

    def refresh_pieces_library_ui(self, select_fname: str = None):
        os.makedirs(PIECES_DIR, exist_ok=True)
        valid_exts = (".xml", ".musicxml", ".mxl", ".mid", ".midi")
        files = sorted([f for f in os.listdir(PIECES_DIR) if f.lower().endswith(valid_exts)])
        for cmb in (getattr(self, "cmb_edu_library", None), getattr(self.waterfall_view, "cmb_wf_library", None) if hasattr(self, "waterfall_view") else None):
            if cmb is None:
                continue
            cmb.blockSignals(True)
            cmb.clear()
            cmb.addItem("🎼 Parça Kütüphanesi (pieces)...", "")
            for fname in files:
                full_p = os.path.join(PIECES_DIR, fname)
                cmb.addItem(f"📄 {fname}", full_p)
                if select_fname and fname == select_fname:
                    cmb.setCurrentIndex(cmb.count() - 1)
            cmb.blockSignals(False)

    def on_edu_library_piece_selected(self, idx: int):
        if idx <= 0:
            return
        path = self.cmb_edu_library.itemData(idx)
        if path and os.path.exists(path):
            self._load_piece_from_path(path, switch_to_piece_mode=True, silent_warning=False)

    def on_wf_library_piece_selected(self, idx: int):
        if idx <= 0 or not hasattr(self, "waterfall_view"):
            return
        path = self.waterfall_view.cmb_wf_library.itemData(idx)
        if path and os.path.exists(path):
            self._load_piece_from_path(path, switch_to_piece_mode=False, silent_warning=False)

    def load_piece_for_education(self):
        os.makedirs(PIECES_DIR, exist_ok=True)
        start_dir = PIECES_DIR if os.listdir(PIECES_DIR) else RECORDINGS_DIR
        path, _ = QFileDialog.getOpenFileName(
            self, "MusicXML veya MIDI Parçası Seç", start_dir,
            "Desteklenen Notalar (*.xml *.musicxml *.mxl *.mid *.midi);;MusicXML (*.xml *.musicxml *.mxl);;MIDI (*.mid *.midi)"
        )
        if not path:
            self.clear_all_focus()
            return
        abs_p = os.path.abspath(path)
        abs_pieces = os.path.abspath(PIECES_DIR)
        abs_recs = os.path.abspath(RECORDINGS_DIR)
        if not abs_p.startswith(abs_pieces) and not abs_p.startswith(abs_recs):
            dst_path = os.path.join(PIECES_DIR, os.path.basename(path))
            try:
                if os.path.abspath(path) != os.path.abspath(dst_path):
                    shutil.copy2(path, dst_path)
                path = dst_path
            except Exception as e:
                logger.warn(f"Parça pieces klasörüne kopyalanamadı: {e}")
        self.refresh_pieces_library_ui(select_fname=os.path.basename(path))
        is_wf_tab = (self.workspace_stack.currentIndex() == 2)
        self._load_piece_from_path(path, switch_to_piece_mode=(not is_wf_tab), silent_warning=False)

    def load_selected_recording_for_education(self):
        item = self.lst_recordings.currentItem()
        if not item:
            QMessageBox.information(self, "Bilgi", "Performans sekmesinde seçili bir MIDI kaydı bulunamadı.")
            self.clear_all_focus()
            return
        fpath = os.path.join(RECORDINGS_DIR, item.data(Qt.ItemDataRole.UserRole))
        if os.path.exists(fpath):
            is_wf_tab = (self.workspace_stack.currentIndex() == 2)
            self._load_piece_from_path(fpath, switch_to_piece_mode=(not is_wf_tab), silent_warning=False)

    def _load_piece_from_path(self, path: str, switch_to_piece_mode: bool = True, silent_warning: bool = False):
        if not path or not os.path.exists(path):
            return

        fname = os.path.basename(path)
        if hasattr(self, "loading_overlay") and self.loading_overlay:
            self.loading_overlay.show_loading(
                title=f"⏳ '{fname}' Çözümleniyor...",
                subtitle="MusicXML / MIDI yapısı, ölçüler ve notalar arka planda işleniyor..."
            )

        if hasattr(self, "_piece_loader_thread") and self._piece_loader_thread:
            try:
                self._piece_loader_thread.piece_ready.disconnect()
                self._piece_loader_thread.piece_error.disconnect()
            except Exception:
                pass
            if self._piece_loader_thread.isRunning():
                try:
                    self._piece_loader_thread.cancel()
                    self._piece_loader_thread.quit()
                    self._piece_loader_thread.wait(150)
                except Exception:
                    pass

        if not hasattr(self, "_piece_load_token"):
            self._piece_load_token = 0
        self._piece_load_token += 1
        current_token = self._piece_load_token

        self._piece_loader_thread = PieceLoaderThread(path, quantize_ms=45)
        self._piece_loader_thread.piece_ready.connect(
            lambda parsed, p=path, sm=switch_to_piece_mode, sw=silent_warning, tok=current_token: self._on_piece_loaded_async(parsed, p, sm, sw, tok)
        )
        self._piece_loader_thread.piece_error.connect(
            lambda err, p=path, sw=silent_warning, tok=current_token: self._on_piece_load_error(p, err, sw, tok)
        )
        self._piece_loader_thread.start()

    def _on_piece_loaded_async(self, parsed: dict, path: str, switch_to_piece_mode: bool, silent_warning: bool, token: int = None):
        if token is not None and getattr(self, "_piece_load_token", 0) != token:
            return
        if hasattr(self, "loading_overlay") and self.loading_overlay:
            self.loading_overlay.hide_loading()
        try:
            self.piece_data = parsed
            self.piece_data["filepath"] = path
            self.global_settings["last_piece_path"] = path
            self.save_global_settings()
            self.refresh_pieces_library_ui(select_fname=os.path.basename(path))

            if self.custom_driver.active and self.piece_data.get("events"):
                self.custom_driver.prewarm_notes(e["note"] for e in self.piece_data["events"] if e.get("type") == "note_on")
            if self.notation_view and self.piece_data.get("musicxml_str"):
                self.notation_view.load_musicxml(self.piece_data["musicxml_str"], self.piece_data["title"])
            if hasattr(self, "waterfall_view") and self.waterfall_view:
                self.waterfall_view.load_piece_data(self.piece_data)
            self.piece_step_idx = 0
            self.edu_preview_offset_sec = 0.0
            self.edu_flow_offset_sec = 0.0
            tot_st = max(2, len(self.piece_data.get("steps", [])))
            if hasattr(self, "spn_edu_loop_a"):
                self.spn_edu_loop_a.blockSignals(True)
                self.spn_edu_loop_b.blockSignals(True)
                self.spn_edu_loop_a.setMaximum(tot_st)
                self.spn_edu_loop_b.setMaximum(tot_st)
                self.spn_edu_loop_a.setValue(1)
                self.spn_edu_loop_b.setValue(tot_st)
                self.spn_edu_loop_a.blockSignals(False)
                self.spn_edu_loop_b.blockSignals(False)

            self._load_ab_profiles_for_current_piece()

            is_midi = self.piece_data.get("is_midi", False)
            if hasattr(self, "lbl_midi_warning"):
                self.lbl_midi_warning.setText(self.piece_data.get("warning", ""))
                self.lbl_midi_warning.setVisible(False)
            if is_midi and not silent_warning:
                QMessageBox.warning(self, "MIDI Kaydı Uyarısı", self.piece_data.get("warning", ""))
            if switch_to_piece_mode and "Parça Çalışması" not in self.cmb_edu_mode.currentText():
                self.cmb_edu_mode.blockSignals(True)
                self.cmb_edu_mode.setCurrentIndex(0)
                self.cmb_edu_mode.blockSignals(False)
                self.on_edu_mode_changed(self.cmb_edu_mode.currentText())

            if self.edu_active:
                self.setup_edu_exercise(force_new_random=True)
            else:
                total_steps = len(self.piece_data.get("steps", []))
                if hasattr(self, "lbl_edu_title"):
                    self.lbl_edu_title.setText(f"🎼 Yüklendi: {self.piece_data.get('title', '')} ({total_steps} Adım)")
                if hasattr(self, "pbar_edu_hold"):
                    self.pbar_edu_hold.setValue(0)
                    self.pbar_edu_hold.setFormat(f"Hazır (0 / {total_steps})")
        except Exception as e:
            if not silent_warning:
                QMessageBox.critical(self, "Parça Yükleme Hatası", f"Parça arayüze aktarılırken hata oluştu:\n{e}")
        self.clear_all_focus()

    def _on_piece_load_error(self, path: str, err: str, silent_warning: bool, token: int = None):
        if token is not None and getattr(self, "_piece_load_token", 0) != token:
            return
        if hasattr(self, "loading_overlay") and self.loading_overlay:
            self.loading_overlay.hide_loading()
        if not silent_warning:
            QMessageBox.critical(self, "Parça Okuma Hatası", f"'{os.path.basename(path)}' dosyası çözümlenemedi:\n{err}")
        self.clear_all_focus()

    def _set_form_row_visible(self, field_widget: QWidget, visible: bool):
        if not hasattr(self, "fl_edu_cfg") or field_widget is None:
            return
        if hasattr(self.fl_edu_cfg, "setRowVisible"):
            try:
                self.fl_edu_cfg.setRowVisible(field_widget, bool(visible))
                return
            except Exception:
                pass
        field_widget.setVisible(bool(visible))
        lbl = self.fl_edu_cfg.labelForField(field_widget)
        if lbl is not None:
            lbl.setVisible(bool(visible))

    def _on_edu_pedal_changed(self, txt: str):
        self.global_settings["edu_pedal_txt"] = txt
        if hasattr(self, "waterfall_view") and self.waterfall_view:
            idx = self.cmb_edu_pedal.currentIndex()
            if self.waterfall_view.cmb_pedal.currentIndex() != idx:
                self.waterfall_view.cmb_pedal.blockSignals(True)
                self.waterfall_view.cmb_pedal.setCurrentIndex(idx)
                self.waterfall_view.cmb_pedal.blockSignals(False)
        self.save_global_settings()
        self.setup_edu_exercise(force_new_random=False)

    def on_edu_mode_changed(self, mode_txt: str):
        is_piece = "Parça Çalışması" in mode_txt
        is_ear = "Kulak Eğitimi" in mode_txt
        is_chord = "Akor" in mode_txt
        is_quiz = "Rastgele" in mode_txt
        is_random = is_quiz or is_ear

        # Sadece mevcut modu ilgilendiren ayar satırlarını görünür bırak
        self._set_form_row_visible(self.w_edu_source, is_piece)
        self._set_form_row_visible(self.cmb_edu_hand, is_piece)
        self._set_form_row_visible(self.cmb_edu_pedal, is_piece)
        self._set_form_row_visible(self.spn_edu_tempo_pct, not is_ear)
        self._set_form_row_visible(self.cmb_edu_root, (not is_piece and not is_random))
        self._set_form_row_visible(self.spn_edu_octave, not is_piece)
        self._set_form_row_visible(self.cmb_edu_type, (not is_piece and not is_random))
        self._set_form_row_visible(self.cmb_edu_dir, (not is_piece and not is_ear))

        if hasattr(self, "grp_ab"):
            self.grp_ab.setVisible(is_piece)
        if hasattr(self, "btn_edu_preview"):
            self.btn_edu_preview.setVisible(not is_ear)
        if hasattr(self, "btn_edu_pause"):
            self.btn_edu_pause.setVisible(is_piece)
        if hasattr(self, "btn_ear_replay"):
            self.btn_ear_replay.setVisible(is_ear)
            self.btn_ear_hint.setVisible(is_ear)
            self.btn_ear_replay.setEnabled(is_ear)
            self.btn_ear_hint.setEnabled(is_ear)

        if not is_piece:
            self.lbl_midi_warning.setVisible(False)
            if self.notation_view:
                self.notation_view.set_ab_loop_highlight(False, 0.0, 0.0)
            prev_type = self.cmb_edu_type.currentText()
            self.cmb_edu_type.blockSignals(True)
            self.cmb_edu_type.clear()
            new_types = list(CHORDS_DICT.keys()) if is_chord else list(SCALES_DICT.keys())
            self.cmb_edu_type.addItems(new_types)
            if prev_type in new_types:
                self.cmb_edu_type.setCurrentText(prev_type)
            self.cmb_edu_type.blockSignals(False)

            prev_dir = self.cmb_edu_dir.currentText()
            self.cmb_edu_dir.blockSignals(True)
            self.cmb_edu_dir.clear()
            new_dirs = ["Kök Durumu (Root Position)", "1. Çevrim (1st Inversion)", "2. Çevrim (2nd Inversion)"] if is_chord else [
                "Çıkıcı ve İnici (Tam)", "Yalnızca Çıkıcı (Ascending)", "Yalnızca İnici (Descending)"
            ]
            self.cmb_edu_dir.addItems(new_dirs)
            if prev_dir in new_dirs:
                self.cmb_edu_dir.setCurrentText(prev_dir)
            self.cmb_edu_dir.blockSignals(False)
            if not self.edu_active and not is_ear:
                self._refresh_scale_chord_notation_preview()
        else:
            self.piano_widget.clear_education_highlights()
            self.lbl_midi_warning.setVisible(False)
            if self.notation_view and self.piece_data and self.piece_data.get("musicxml_str"):
                self.notation_view.load_musicxml(self.piece_data["musicxml_str"], self.piece_data["title"])
                self._update_notation_ab_highlight()

        self.global_settings["edu_mode_txt"] = mode_txt
        self.save_global_settings()

        self._clear_edu_auto_timers()
        self._clean_all_hanging_voices()
        if self.edu_active:
            self.setup_edu_exercise(force_new_random=is_random)
        self.clear_all_focus()

    def toggle_education_mode(self, checked: bool):
        self.edu_active = checked
        if checked:
            if self.edu_preview_playing:
                self.sequencer.stop_playback(reset_pause=True)
                self.pedal_playback_timer.stop()
                self.edu_preview_playing = False
                self.edu_preview_paused = False
                self.btn_edu_preview.setText("🔊 Örnek Dinle")
                self.btn_edu_pause.setText("⏸️ Duraklat")
            self.btn_edu_toggle.setText("⏹️ Eğitimi Durdur")
            self.btn_edu_toggle.setStyleSheet("background-color: #06d6a0; color: #000; font-weight: bold;")
            self.setup_edu_exercise(force_new_random=("Rastgele" in self.cmb_edu_mode.currentText()))
        else:
            self.edu_flow_active = False
            self.edu_flow_paused = False
            self.edu_hold_timer.stop()
            self.pedal_playback_timer.stop()
            self._clear_edu_auto_timers()
            if not self.edu_preview_playing:
                self.sequencer.stop_playback(reset_pause=True)
            self._clean_all_hanging_voices()
            self._reset_all_pedal_edu_visuals()
            self.btn_edu_toggle.setText("🎓 Eğitimi Başlat")
            self.btn_edu_toggle.setStyleSheet("font-weight: bold;")
            self.btn_edu_pause.setText("⏸️ Duraklat")
            self.lbl_edu_title.setText("Eğitim Modu Kapalı")
            self.pbar_edu_hold.setValue(0)
            self.pbar_edu_hold.setFormat("Kapalı")
            self.lbl_edu_prompt.setText("Beklenen: ---")
            if "Parça Çalışması" not in self.cmb_edu_mode.currentText():
                _, seq, _ = self._compute_scale_or_chord_notes()
                self.piano_widget.set_education_highlights(guide=set(), target=set(), correct=set(seq), wrong=set(), hold_progress={})
            else:
                self.piano_widget.clear_education_highlights()
        self.clear_all_focus()

    def reset_edu_stats(self):
        self.edu_stats = {"completed": 0, "errors": 0, "streak": 0}
        self.metrics_tracker.reset()
        if hasattr(self, "lbl_edu_metrics"):
            self.lbl_edu_metrics.setText("⏱️ Ritim: --- | 💥 Dinamik: ---")
        self._update_edu_score_label()
        self.clear_all_focus()

    def _apply_auto_speed_trainer_bump(self):
        if hasattr(self, "chk_edu_speed_trainer") and self.chk_edu_speed_trainer.isChecked():
            cur_v = self.spn_edu_tempo_pct.value()
            tgt_v = self.spn_edu_target_tempo.value()
            if cur_v < tgt_v:
                new_v = min(tgt_v, cur_v + 5)
                self.spn_edu_tempo_pct.setValue(new_v)
                return new_v
        return None

    def show_performance_report_dialog(self):
        rep = self.metrics_tracker.build_summary_dict()
        msg = (
            f"🏆 GENEL PERFORMANS NOTU: {rep['grade']} (Skor: %{rep['overall']:.1f})\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🎯 Nota Doğruluğu: %{rep['note_acc']:.1f}  "
            f"(Doğru: {rep['correct_hits']} | Hatalı: {rep['wrong_hits']})\n\n"
            f"⏱️ Ritim ve Zamanlama İstikrarı: %{rep['rhythm_score']:.1f}\n"
            f"   • Ortalama Sapma: ±{rep['avg_abs_ms']:.1f} ms\n"
            f"   • Tam Zamanında (≤45ms): {rep['perfect_count']} vuruş\n"
            f"   • Erken Vuruşlar: {rep['early_count']}  |  Geç Vuruşlar: {rep['late_count']}\n\n"
            f"💥 Dinamik (Velocity) Hassasiyeti: %{rep['dyn_score']:.1f}\n"
            f"   • Ortalama Şiddet Farkı: ±{rep['avg_vel_err']:.1f} Velocity\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🔥 Mevcut Seri (Streak): {self.edu_stats['streak']}  |  Tamamlanan Tur: {self.edu_stats['completed']}"
        )
        QMessageBox.information(self, "📊 Gerçek Zamanlama ve Dinamik Karnesi", msg)
        self.clear_all_focus()

    def replay_ear_training_prompt(self):
        if not self.ear_Prompt_notes:
            return
        self._clear_edu_auto_timers()
        if self.ear_is_simultaneous:
            for idx_n, m_n in enumerate(self.ear_Prompt_notes):
                self.trigger_note(m_n, True, custom_vel=92 if idx_n == 0 else 84, from_sequencer=True)
                self._schedule_edu_timer(950, lambda note=m_n: self.trigger_note(note, False, 0, from_sequencer=True))
        else:
            for idx_n, m_n in enumerate(self.ear_Prompt_notes):
                delay_on = idx_n * 420
                self._schedule_edu_timer(delay_on, lambda note=m_n: self.trigger_note(note, True, custom_vel=90, from_sequencer=True))
                self._schedule_edu_timer(delay_on + 360, lambda note=m_n: self.trigger_note(note, False, 0, from_sequencer=True))
        self.clear_all_focus()

    def reveal_ear_training_hint(self):
        if not self.ear_Prompt_notes:
            return
        self.ear_hint_revealed = True
        spn_s = " + ".join(midi_to_spn(n) for n in self.ear_Prompt_notes)
        self.lbl_edu_prompt.setText(f"💡 İpucu Açıldı: {spn_s}")
        self.piano_widget.set_education_highlights(
            guide={self.ear_Prompt_notes[0]},
            target=set(self.ear_Prompt_notes),
            correct=set(),
            wrong=set(),
            hold_progress={}
        )
        self.clear_all_focus()

    def _setup_ear_training_question(self, mode_txt: str):
        octave = self.spn_edu_octave.value()
        root_pc = random.randint(0, 11)
        root_midi = (octave + 1) * 12 + root_pc
        self.ear_hint_revealed = False
        self.edu_note_hold_done.clear()
        self.edu_chord_completed_waiting_release = False

        if "Aralık Bulma" in mode_txt:
            semi = random.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12])
            notes = [root_midi, min(108, root_midi + semi)]
            self.ear_Prompt_notes = notes
            self.ear_is_simultaneous = False
            self.edu_expected_seq = notes
            self.edu_seq_idx = 0
            self.edu_target_chord_set = {notes[0]}
            self.edu_current_title = f"👂 Kulak Eğitimi: Aralık Bulma (Kök: {midi_to_spn(root_midi)})"
            self.lbl_edu_title.setText(self.edu_current_title)
            self.lbl_edu_notes_list.setText(
                f"🔵 Başlangıç Notası: {midi_to_spn(root_midi)}  |  ❓ İkinci notayı duyduğunuz sese göre piyanoda bulun!"
            )
            self.lbl_edu_prompt.setText(f"👉 Önce kök notaya ({midi_to_spn(root_midi)}), ardından duyduğunuz 2. notaya basın.")
        elif "Akor Tanıma" in mode_txt:
            c_name = random.choice(["Majör Üçlü (Maj)", "Minör Üçlü (Min)", "Eksik Üçlü (Dim)", "Artmış Üçlü (Aug)", "Askıda Dörtlü (Sus4)", "Majör Yedili (Maj7)", "Minör Yedili (Min7)"])
            ivs = CHORDS_DICT[c_name]
            notes = [root_midi + iv for iv in ivs if 21 <= root_midi + iv <= 108]
            self.ear_Prompt_notes = notes
            self.ear_is_simultaneous = True
            self.edu_expected_seq = notes
            self.edu_target_chord_set = set(notes)
            self.edu_current_title = f"👂 Kulak Eğitimi: Akor Tanıma (Kök: {midi_to_spn(root_midi)})"
            self.lbl_edu_title.setText(self.edu_current_title)
            self.lbl_edu_notes_list.setText(
                f"🔵 Akor Kök Notası: {midi_to_spn(root_midi)} ({len(notes)} sesli akor)  |  ❓ Duyduğunuz akorun tüm seslerine basın!"
            )
            self.lbl_edu_prompt.setText(f"👉 Duyduğunuz {len(notes)} notalı akoru piyanoda basın (Kök: {midi_to_spn(root_midi)}).")
        else:
            scale_ivs = [0, 2, 4, 5, 7, 9, 11]
            mel_len = 4
            notes = [root_midi]
            for _ in range(mel_len - 1):
                notes.append(root_midi + random.choice(scale_ivs))
            self.ear_Prompt_notes = notes
            self.ear_is_simultaneous = False
            self.edu_expected_seq = notes
            self.edu_seq_idx = 0
            self.edu_target_chord_set = {notes[0]}
            self.edu_current_title = f"👂 Kulak Eğitimi: 4 Notalı Melodi (Başlangıç: {midi_to_spn(root_midi)})"
            self.lbl_edu_title.setText(self.edu_current_title)
            self.lbl_edu_notes_list.setText(
                f"🔵 İlk Nota: {midi_to_spn(root_midi)}  |  ❓ Toplam {mel_len} notalık melodiyi sırasıyla çalın!"
            )
            self.lbl_edu_prompt.setText(f"👉 1/{mel_len}: İlk nota {midi_to_spn(root_midi)} ile başlayın.")

        self.pbar_edu_hold.setValue(0)
        self.pbar_edu_hold.setFormat("👂 Kulak Sınavı Aktif")
        self.metrics_tracker.mark_step_ready()
        self.piano_widget.set_education_highlights(
            guide={root_midi}, target=set(), correct=set(), wrong=set(), hold_progress={}, fingers={}
        )
        self._schedule_edu_timer(150, self.replay_ear_training_prompt)

    def _update_edu_score_label(self):
        c, e, s = self.edu_stats["completed"], self.edu_stats["errors"], self.edu_stats["streak"]
        self.lbl_edu_score.setText(f"✅ {c}  |  ❌ {e}  |  🔥 {s}")

    def _get_step_user_and_auto_notes(self, step: dict):
        hand_mode = self.cmb_edu_hand.currentText()
        if "Sadece Sağ El" in hand_mode:
            return set(step["rh"]), set(step["lh"])
        elif "Sadece Sol El" in hand_mode:
            return set(step["lh"]), set(step["rh"])
        return set(step["all"]), set()

    def _trigger_auto_hand_notes(self, auto_notes: set, durs_dict: dict, vels_dict: dict, speed_ratio: float):
        if not hasattr(self, "_auto_note_tokens"):
            self._auto_note_tokens = {}
        if not hasattr(self, "edu_auto_note_release_timers"):
            self.edu_auto_note_release_timers = {}
        if not hasattr(self, "edu_auto_active_notes"):
            self.edu_auto_active_notes = set()

        for n in sorted(auto_notes):
            raw_d = durs_dict.get(n, 0.35)
            vel_n = vels_dict.get(n, 78)
            scaled_ms = max(80, int((raw_d / speed_ratio) * 1000))
            tok = self._auto_note_tokens.get(n, 0) + 1
            self._auto_note_tokens[n] = tok

            old_timer = self.edu_auto_note_release_timers.pop(n, None)
            if old_timer is not None:
                try:
                    old_timer.stop()
                except Exception:
                    pass

            if n in self.edu_auto_active_notes:
                self.trigger_note(n, False, 0, from_sequencer=True)

            self.edu_auto_active_notes.add(n)
            self.trigger_note(n, True, custom_vel=vel_n, from_sequencer=True)

            t = QTimer(self)
            t.setSingleShot(True)
            def _release_auto_note(note=n, expected_tok=tok):
                if self.edu_auto_note_release_timers.get(note) is t:
                    self.edu_auto_note_release_timers.pop(note, None)
                if self._auto_note_tokens.get(note) == expected_tok:
                    self.edu_auto_active_notes.discard(note)
                    is_user_holding = (note in self.edu_user_held_notes) or (
                        hasattr(self, "waterfall_view") and self.waterfall_view and (note in self.waterfall_view.canvas.active_user_notes)
                    )
                    if not is_user_holding:
                        self.trigger_note(note, False, 0, from_sequencer=True)
            t.timeout.connect(_release_auto_note)
            self.edu_auto_note_release_timers[n] = t
            t.start(max(1, int(scaled_ms)))

    def _trigger_auto_step_pedals(self, pedals_dict: dict, pedal_vals: dict):
        for p_key in ("sustain", "sostenuto", "soft"):
            cfg = self.global_settings["pedals"][p_key]
            cc = cfg["cc"]
            if p_key in pedals_dict:
                val = pedal_vals.get(p_key, cfg["val_on"])
                self.pedal_states[p_key] = True
                if self.custom_driver.active:
                    self.custom_driver.set_cc(cc, val)
                self.send_raw_midi([0xB0, cc, val])
                self.update_pedal_indicator_ui(p_key, True, val / 127.0)
            elif p_key not in self.physical_pedal_keys_down:
                val = cfg["val_off"]
                self.pedal_states[p_key] = False
                if self.custom_driver.active:
                    self.custom_driver.set_cc(cc, val)
                self.send_raw_midi([0xB0, cc, val])
                self.update_pedal_indicator_ui(p_key, False, 0.0)

    def _start_flowing_accompaniment(self, reset_pos: bool = True):
        self.edu_hold_timer.stop()
        self.pedal_playback_timer.stop()
        self._clear_edu_auto_timers()
        self.sequencer.stop_playback(reset_pause=True)

        if not self.piece_data or not self.piece_data.get("steps"):
            self.edu_flow_active = False
            self.lbl_edu_title.setText("📂 Parça Bekleniyor...")
            self.lbl_edu_notes_list.setText("Lütfen '📂 Parça Yükle' veya '🎵 Seçili Kayıt' butonuyla bir parça seçin.")
            self.pbar_edu_hold.setValue(0)
            self.pbar_edu_hold.setFormat("Parça Yok")
            self.lbl_edu_prompt.setText("Beklenen: Parça Yüklenmedi")
            self.piano_widget.clear_education_highlights()
            self._reset_all_pedal_edu_visuals()
            return

        speed_ratio = self.get_current_tempo_ratio()
        steps = self.piece_data["steps"]
        if reset_pos or self.piece_step_idx >= len(steps):
            self.piece_step_idx = 0
            start_offset_sec = 0.0
        else:
            start_offset_sec = float(steps[self.piece_step_idx]["time"])

        self.edu_flow_paused = False
        self.edu_flow_offset_sec = start_offset_sec
        self.btn_edu_pause.setText("⏸️ Duraklat")
        self.edu_flow_start_time = time.perf_counter() - (start_offset_sec / speed_ratio)
        self.edu_flow_last_step_idx = -1
        self.edu_flow_active = True
        self.edu_user_held_notes.clear()
        self.piano_widget.clear_education_highlights()
        self._reset_all_pedal_edu_visuals()
        if self.notation_view:
            self.notation_view.sync_to_ql(steps[self.piece_step_idx].get("ql", 0.0), state="flowing", force=True)

        self.lbl_edu_title.setText(f"🌊 Akıcı Eşlik: {self.piece_data['title']}")
        self.lbl_edu_prompt.setText("👉 Nota kağıdındaki imleci ve sarı tuşları takip ederek eşlik edin!")
        self.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #06d6a0; padding: 2px;")
        self.edu_hold_timer.start()

    def _prepare_current_piece_step(self, trigger_auto: bool = True):
        self.edu_flow_active = False
        self.edu_hold_timer.stop()
        self.pedal_playback_timer.stop()
        if trigger_auto:
            self._clear_edu_auto_timers()

        if not self.piece_data or not self.piece_data["steps"]:
            self.lbl_edu_title.setText("📂 Parça Bekleniyor...")
            self.lbl_edu_notes_list.setText("Lütfen '📂 Parça Yükle' veya '🎵 Seçili Kayıt' butonuyla bir parça seçin.")
            self.pbar_edu_hold.setValue(0)
            self.pbar_edu_hold.setFormat("Parça Yok")
            self.lbl_edu_prompt.setText("Beklenen: Parça Yüklenmedi")
            self.piano_widget.clear_education_highlights()
            self._reset_all_pedal_edu_visuals()
            return

        steps = self.piece_data["steps"]
        speed_ratio = self.get_current_tempo_ratio()

        if hasattr(self, "chk_edu_ab_loop") and self.chk_edu_ab_loop.isChecked() and steps:
            idx_a = max(0, min(len(steps) - 1, self.spn_edu_loop_a.value() - 1))
            idx_b = max(idx_a, min(len(steps) - 1, self.spn_edu_loop_b.value() - 1))
            if self.piece_step_idx < idx_a:
                self.piece_step_idx = idx_a
            elif self.piece_step_idx > idx_b:
                self.edu_stats["completed"] += 1
                self._update_edu_score_label()
                bumped = self._apply_auto_speed_trainer_bump()
                spd_msg = f" (🚀 Yeni Hız: %{bumped})" if bumped else ""
                self.lbl_edu_prompt.setText(f"🔁 A-B Döngüsü Tamamlandı! Başa (Adım {idx_a + 1}) sarılıyor...{spd_msg}")
                self.piece_step_idx = idx_a
                self._schedule_edu_timer(260, lambda: self._prepare_current_piece_step(trigger_auto=True))
                return

        if self.piece_step_idx >= len(steps):
            self.edu_stats["completed"] += 1
            self._update_edu_score_label()
            bumped = self._apply_auto_speed_trainer_bump()
            rep = self.metrics_tracker.build_summary_dict()
            self.pbar_edu_hold.setValue(100)
            self.pbar_edu_hold.setFormat(f"🎉 Not: {rep['grade']} (%{rep['note_acc']:.0f})")
            spd_msg = f" | 🚀 Hız: %{bumped}" if bumped else ""
            self.lbl_edu_prompt.setText(f"🎉 Parça Tamamlandı! Karne Notu: {rep['grade']}{spd_msg}")
            self.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #06d6a0; padding: 2px;")
            self.piece_step_idx = 0
            self._reset_all_pedal_edu_visuals()
            self._schedule_edu_timer(900, lambda: self._prepare_current_piece_step(trigger_auto=True))
            return

        curr_step = steps[self.piece_step_idx]
        if self.notation_view:
            self.notation_view.sync_to_ql(curr_step.get("ql", 0.0), state="target", force=(self.piece_step_idx == 0))

        user_notes, auto_notes = self._get_step_user_and_auto_notes(curr_step)
        step_pedals_raw = curr_step.get("pedals", {})
        step_pedal_vals = curr_step.get("pedal_vals", {})
        pedal_mode_txt = self.cmb_edu_pedal.currentText()

        if "Otomatik Pedal" in pedal_mode_txt and trigger_auto:
            self._trigger_auto_step_pedals(step_pedals_raw, step_pedal_vals)

        if not user_notes:
            if auto_notes:
                self._trigger_auto_hand_notes(auto_notes, curr_step.get("durs", {}), curr_step.get("vels", {}), speed_ratio)
                auto_spn = " + ".join(midi_to_spn(n) for n in sorted(auto_notes))
                self.lbl_edu_title.setText(f"🎼 {self.piece_data['title']}  (Adım {self.piece_step_idx + 1}/{len(steps)})")
                self.lbl_edu_notes_list.setText(f"🤖 Karşı El Otomatik Çalıyor: {auto_spn}")
                self.lbl_edu_prompt.setText(f"🤖 Otomatik El: {auto_spn}")
                self.piano_widget.set_education_highlights(guide=auto_notes, target=set(), correct=set(), wrong=set(), hold_progress={})

            raw_gap = max(0.10, steps[self.piece_step_idx + 1]["time"] - curr_step["time"]) if (self.piece_step_idx + 1 < len(steps)) else 0.35
            wait_ms = max(85, int((raw_gap / speed_ratio) * 1000))
            self.piece_step_idx += 1
            self._schedule_edu_timer(wait_ms, lambda: self._prepare_current_piece_step(trigger_auto=True))
            return

        if trigger_auto and auto_notes:
            self._trigger_auto_hand_notes(auto_notes, curr_step.get("durs", {}), curr_step.get("vels", {}), speed_ratio)

        next_guide_notes = set()
        for j in range(self.piece_step_idx + 1, len(steps)):
            u_j, _ = self._get_step_user_and_auto_notes(steps[j])
            if u_j:
                next_guide_notes = u_j
                break

        self.edu_step_target_pedals = {pk: max(0.08, pd / speed_ratio) for pk, pd in step_pedals_raw.items()}
        for p_key, w in self.lbl_pedals.items():
            if p_key in self.edu_step_target_pedals:
                w.set_edu_visual(target=True, guide=False, correct=self.pedal_states.get(p_key, False), wrong=False, progress=0.0, extra_text="Bas")
            else:
                w.reset_edu()

        self.edu_target_chord_set = set(user_notes)
        self.edu_grace_held_notes = set(self.edu_user_held_notes) - set(user_notes)
        self.edu_note_hold_done.clear()
        self.edu_chord_completed_waiting_release = False
        if trigger_auto:
            self.edu_wait_step_ready_time = time.perf_counter()

        step_pct = int((self.piece_step_idx / max(1, len(steps))) * 100)
        self.pbar_edu_hold.setValue(step_pct)
        self.pbar_edu_hold.setFormat(f"Adım {self.piece_step_idx + 1} / {len(steps)} (%{step_pct})")

        step_fingers = curr_step.get("fingers", {})
        self.metrics_tracker.mark_step_ready()
        self.lbl_edu_title.setText(f"🎼 {self.piece_data['title']}  (Adım {self.piece_step_idx + 1} / {len(steps)})")
        target_spn = " + ".join(f"{midi_to_spn(n)}[P:{step_fingers[n]}]" if n in step_fingers else midi_to_spn(n) for n in sorted(user_notes))
        next_spn = " + ".join(midi_to_spn(n) for n in sorted(next_guide_notes)) if next_guide_notes else "Son Adım"
        self.lbl_edu_notes_list.setText(
            f"🟡 Şimdi Basılacak: {target_spn}   |   🟢 Sonraki Hazırlık (Soluk Yeşil): {next_spn}"
        )
        self.lbl_edu_prompt.setText(f"👉 Şimdi Basın: {target_spn}")
        self.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #ffd166; padding: 2px;")

        self.piano_widget.set_education_highlights(
            guide=set(),
            target=user_notes,
            correct=next_guide_notes - user_notes,
            wrong=set(),
            hold_progress={},
            fingers={n: step_fingers[n] for n in user_notes if n in step_fingers}
        )

    def setup_edu_exercise(self, force_new_random: bool = False):
        if not self.edu_active:
            return

        self.edu_flow_active = False
        self.edu_hold_timer.stop()
        self.pedal_playback_timer.stop()
        self._clear_edu_auto_timers()
        self._reset_all_pedal_edu_visuals()
        self.edu_step_target_pedals.clear()
        mode_txt = self.cmb_edu_mode.currentText()

        if "Kulak Eğitimi" in mode_txt:
            self.sequencer.stop_playback(reset_pause=True)
            self._setup_ear_training_question(mode_txt)
            return

        if "Parça Çalışması" in mode_txt:
            if force_new_random:
                self.piece_step_idx = 0
            if "Akıcı Eşlik" in mode_txt:
                self._start_flowing_accompaniment(reset_pos=force_new_random)
            else:
                self.sequencer.stop_playback(reset_pause=True)
                self._prepare_current_piece_step(trigger_auto=True)
            return

        is_chord = "Akor" in mode_txt
        is_random = "Rastgele" in mode_txt

        if is_random and force_new_random:
            root_name = random.choice(NOTE_NAMES)
            self.cmb_edu_root.blockSignals(True)
            self.cmb_edu_root.setCurrentText(root_name)
            self.cmb_edu_root.blockSignals(False)

            type_list = list(CHORDS_DICT.keys()) if is_chord else list(SCALES_DICT.keys())
            chosen_type = random.choice(type_list)
            self.cmb_edu_type.blockSignals(True)
            self.cmb_edu_type.setCurrentText(chosen_type)
            self.cmb_edu_type.blockSignals(False)

        is_chord, seq, title = self._compute_scale_or_chord_notes()
        self.edu_expected_seq = seq
        self.edu_grace_held_notes = set(self.edu_user_held_notes)
        self.edu_note_hold_done.clear()
        self.edu_chord_completed_waiting_release = False

        self.edu_seq_fingers = compute_scale_or_chord_Traversal_fingers(
            seq, is_chord, self.cmb_edu_root.currentText(), self.cmb_edu_dir.currentText()
        )
        self.metrics_tracker.mark_step_ready()

        if is_chord:
            self.edu_target_chord_set = set(seq)
            self.edu_current_title = f"🎹 Akor: {title}"
            f_map = {n: self.edu_seq_fingers[i] for i, n in enumerate(seq) if i < len(self.edu_seq_fingers)}
            spn_str = " + ".join(f"{midi_to_spn(n)}[P:{f_map[n]}]" if n in f_map else midi_to_spn(n) for n in seq)
            self.lbl_edu_title.setText(self.edu_current_title)
            self.lbl_edu_notes_list.setText(f"Akor Notaları & Parmak No:  {spn_str}")
            self.pbar_edu_hold.setValue(0)
            self.pbar_edu_hold.setFormat(f"Akor: 0 / {len(seq)} Nota")
            self.lbl_edu_prompt.setText(f"👉 Akor Notalarına Basın: {spn_str}")
            self.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #ffd166; padding: 2px;")

            if self.notation_view:
                ex_steps = [{"rh": {n for n in seq if n >= 60}, "lh": {n for n in seq if n < 60}, "all": set(seq)}]
                self.notation_view.load_musicxml(PieceStepParser.steps_to_musicxml(self.edu_current_title, ex_steps), self.edu_current_title)

            self.piano_widget.set_education_highlights(
                guide=set(), target=set(), correct=self.edu_target_chord_set, wrong=set(), hold_progress={}, fingers=f_map
            )
        else:
            self.edu_seq_idx = 0
            self.edu_current_title = f"🎼 Gam: {title}"
            self.lbl_edu_title.setText(self.edu_current_title)
            if self.notation_view:
                ex_steps = [{"rh": {n} if n >= 60 else set(), "lh": {n} if n < 60 else set(), "all": {n}} for n in seq]
                self.notation_view.load_musicxml(PieceStepParser.steps_to_musicxml(self.edu_current_title, ex_steps), self.edu_current_title)
            self._prepare_current_scale_note()

    def _prepare_current_scale_note(self):
        self.edu_hold_timer.stop()
        if not self.edu_expected_seq or self.edu_seq_idx >= len(self.edu_expected_seq):
            return
        curr_target = self.edu_expected_seq[self.edu_seq_idx]

        if self.notation_view:
            self.notation_view.sync_to_ql(float(self.edu_seq_idx), state="target", force=(self.edu_seq_idx == 0))

        self.edu_target_chord_set = {curr_target}
        self.edu_grace_held_notes = set(self.edu_user_held_notes) - {curr_target}
        self.edu_note_hold_done.clear()
        self.edu_chord_completed_waiting_release = False

        parts = []
        for idx, n in enumerate(self.edu_expected_seq):
            spn = midi_to_spn(n)
            if idx < self.edu_seq_idx:
                parts.append(f"<span style='color:#06d6a0;'>✓{spn}</span>")
            elif idx == self.edu_seq_idx:
                parts.append(f"<span style='color:#ffd166; font-weight:bold;'>[{spn}]</span>")
            else:
                parts.append(f"<span style='color:#a8f0d8;'>{spn}</span>")

        self.lbl_edu_notes_list.setText(" → ".join(parts))
        self.metrics_tracker.mark_step_ready()
        f_list = getattr(self, "edu_seq_fingers", [])
        curr_f = f_list[self.edu_seq_idx] if self.edu_seq_idx < len(f_list) else 1
        pct = int((self.edu_seq_idx / max(1, len(self.edu_expected_seq))) * 100)
        self.pbar_edu_hold.setValue(pct)
        self.pbar_edu_hold.setFormat(f"Gam: {self.edu_seq_idx + 1} / {len(self.edu_expected_seq)} (%{pct})")
        self.lbl_edu_prompt.setText(f"👉 Sıradaki Nota: {midi_to_spn(curr_target)} [Parmak: {curr_f}]  ({self.edu_seq_idx + 1}/{len(self.edu_expected_seq)})")
        self.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #ffd166; padding: 2px;")

        self.piano_widget.set_education_highlights(
            guide=set(), target={curr_target}, correct=set(self.edu_expected_seq), wrong=set(), hold_progress={}, fingers={curr_target: curr_f}
        )

    def _on_edu_reset_to_start_clicked(self):
        self._clear_edu_auto_timers()
        self._clean_all_hanging_voices()
        self.edu_preview_offset_sec = 0.0
        self.edu_flow_offset_sec = 0.0
        self.piece_step_idx = 0
        if self.edu_preview_playing:
            self.stop_playback()
        if self.edu_active:
            self.setup_edu_exercise(force_new_random=True)
        else:
            self._refresh_scale_chord_notation_preview()

    def on_notation_render_will_start(self, reason: str):
        if self.sequencer.is_playing() or (self.edu_flow_active and not self.edu_flow_paused):
            self.toggle_pause_playback(auto_reason=reason)

    def toggle_pause_playback(self, checked: bool = False, auto_reason: str = ""):
        speed_ratio = self.get_current_tempo_ratio()
        reason_suffix = f" [{auto_reason}]" if auto_reason else ""

        if self.edu_preview_playing:
            if self.sequencer.is_playing():
                paused_s = self.sequencer.pause_playback()
                self.pedal_playback_timer.stop()
                self._clean_all_hanging_voices()
                self.edu_preview_paused = True
                self.edu_preview_offset_sec = paused_s
                self.btn_edu_pause.setText("▶️ Devam Et")
                self.lbl_edu_prompt.setText(f"⏸️ Dinleme Duraklatıldı ({paused_s:.1f}. sn){reason_suffix}")
                self.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #ffd166; padding: 2px;")
            elif self.edu_preview_paused:
                self.edu_preview_paused = False
                self.btn_edu_pause.setText("⏸️ Duraklat")
                offset_s = self.edu_preview_offset_sec
                if "Parça Çalışması" in self.cmb_edu_mode.currentText() and self.piece_data:
                    piece_tl = [(float(st["time"]), float(st.get("ql", 0.0))) for st in self.piece_data.get("steps", [])]
                    self._start_pedal_bars_for_playback(self.piece_data["events"], speed_ratio, ql_timeline=piece_tl, start_offset=offset_s)
                    self.sequencer.start_playback(self.piece_data["events"], speed_ratio=speed_ratio, start_offset=offset_s)
                else:
                    self._start_pedal_bars_for_playback(self.sequencer._cached_events, speed_ratio, ql_timeline=self.playback_ql_timeline, start_offset=offset_s)
                    self.sequencer.resume_playback(speed_ratio=speed_ratio)
                self.lbl_edu_prompt.setText(f"🔊 Dinlemeye Devam Ediliyor ({offset_s:.1f}. sn)...")
            self.clear_all_focus()
            return

        if self.edu_active and "Akıcı Eşlik" in self.cmb_edu_mode.currentText() and self.edu_flow_active:
            if not self.edu_flow_paused:
                paused_s = max(0.0, (time.perf_counter() - self.edu_flow_start_time) * speed_ratio)
                self.edu_flow_paused = True
                self.edu_flow_offset_sec = paused_s
                self.edu_hold_timer.stop()
                self._clean_all_hanging_voices()
                self.btn_edu_pause.setText("▶️ Devam Et")
                self.lbl_edu_prompt.setText(f"⏸️ Akıcı Eşlik Duraklatıldı ({paused_s:.1f}. sn){reason_suffix}")
            else:
                self.edu_flow_paused = False
                self.edu_flow_start_time = time.perf_counter() - (self.edu_flow_offset_sec / speed_ratio)
                self.btn_edu_pause.setText("⏸️ Duraklat")
                self.edu_hold_timer.start()
                self.lbl_edu_prompt.setText(f"🌊 Akıcı Eşlik Devam Ediyor ({self.edu_flow_offset_sec:.1f}. sn)...")
            self.clear_all_focus()
            return

        if self.sequencer.is_playing():
            paused_s = self.sequencer.pause_playback()
            self.pedal_playback_timer.stop()
            self._clean_all_hanging_voices()
            self.perf_playback_paused = True
            self.perf_playback_offset_sec = paused_s
            self.btn_pause_perf.setText("▶ Devam Et")
            self.lbl_rec_status.setText(f"⏸ Duraklatıldı ({paused_s:.1f}. sn){reason_suffix}")
        elif self.perf_playback_paused and self.recorded_events:
            self.perf_playback_paused = False
            self.btn_pause_perf.setText("⏸ Duraklat")
            offset_s = self.perf_playback_offset_sec
            self._start_pedal_bars_for_playback(self.recorded_events, speed_ratio, start_offset=offset_s)
            self.sequencer.start_playback(self.recorded_events, speed_ratio=speed_ratio, start_offset=offset_s)
            self.lbl_rec_status.setText(f"▶ Devam Ediyor ({offset_s:.1f}. sn)...")
        self.clear_all_focus()

    def on_notation_seek_requested(self, target_ql: float):
        mode_txt = self.cmb_edu_mode.currentText()
        speed_ratio = self.get_current_tempo_ratio()

        if "Parça Çalışması" in mode_txt and self.piece_data and self.piece_data.get("steps"):
            steps = self.piece_data["steps"]
            best_idx = min(range(len(steps)), key=lambda i: abs(float(steps[i].get("ql", 0.0)) - target_ql))
            target_sec = float(steps[best_idx]["time"])
            actual_ql = float(steps[best_idx].get("ql", target_ql))

            self.pedal_playback_timer.stop()
            self.piece_step_idx = best_idx
            self.edu_preview_offset_sec = target_sec
            self.edu_flow_offset_sec = target_sec
            if self.notation_view:
                self.notation_view.sync_to_ql(actual_ql, state="flowing" if self.edu_preview_playing else "target", force=True)

            if self.edu_preview_playing and self.sequencer.is_playing():
                self.sequencer.stop_playback(reset_pause=False)
                self._clean_all_hanging_voices()
                piece_tl = [(float(st["time"]), float(st.get("ql", 0.0))) for st in steps]
                self._start_pedal_bars_for_playback(self.piece_data["events"], speed_ratio, ql_timeline=piece_tl, start_offset=target_sec)
                self.sequencer.start_playback(self.piece_data["events"], speed_ratio=speed_ratio, start_offset=target_sec)
                self.lbl_edu_prompt.setText(f"⏩ Sıçrama: Adım {best_idx + 1}/{len(steps)} ({target_sec:.1f}. sn)")
                return

            if self.edu_preview_playing and self.edu_preview_paused:
                pct = int(((best_idx + 1) / max(1, len(steps))) * 100)
                self.pbar_edu_hold.setValue(pct)
                self.pbar_edu_hold.setFormat(f"⏸️ Adım {best_idx + 1}/{len(steps)} (%{pct})")
                self.lbl_edu_prompt.setText(f"🎯 Adım {best_idx + 1}/{len(steps)} seçildi — '▶️ Devam Et' ile buradan başlatın.")
                return

            if self.edu_active:
                self._clear_edu_auto_timers()
                self._clean_all_hanging_voices()
                if "Akıcı Eşlik" in mode_txt:
                    self.edu_flow_start_time = time.perf_counter() - (target_sec / speed_ratio)
                    self.edu_flow_last_step_idx = -1
                    if self.edu_flow_paused:
                        self._tick_flowing_accompaniment()
                else:
                    self._prepare_current_piece_step(trigger_auto=True)
                return

            self.lbl_edu_prompt.setText(f"🎯 Başlangıç Seçildi: Adım {best_idx + 1}/{len(steps)} ({target_sec:.1f}. sn)")
            return

        if self.edu_expected_seq:
            best_idx = max(0, min(len(self.edu_expected_seq) - 1, int(round(target_ql))))
            self.edu_seq_idx = best_idx
            if self.edu_active and "Gam" in mode_txt:
                self._prepare_current_scale_note()

    def preview_current_exercise(self):
        if self.edu_active:
            self.btn_edu_toggle.blockSignals(True)
            self.btn_edu_toggle.setChecked(False)
            self.btn_edu_toggle.blockSignals(False)
            self.toggle_education_mode(False)

        if self.edu_preview_playing:
            self.sequencer.stop_playback(reset_pause=True)
            self.pedal_playback_timer.stop()
            self._clean_all_hanging_voices()
            self._reset_all_pedal_edu_visuals()
            self.edu_preview_playing = False
            self.edu_preview_paused = False
            self.btn_edu_preview.setText("🔊 Örnek Dinle")
            self.btn_edu_pause.setText("⏸️ Duraklat")
            self.lbl_edu_prompt.setText("■ Örnek dinleme durduruldu.")
            self.clear_all_focus()
            return

        mode_txt = self.cmb_edu_mode.currentText()
        speed_ratio = self.get_current_tempo_ratio()

        if "Parça Çalışması" in mode_txt:
            if not self.piece_data or not self.piece_data.get("events"):
                QMessageBox.information(self, "Bilgi", "Önce bir MusicXML veya MIDI parçası yükleyin.")
                self.clear_all_focus()
                return
            if self.custom_driver.active:
                self.custom_driver.prewarm_notes(e["note"] for e in self.piece_data["events"] if e.get("type") == "note_on")
            steps = self.piece_data.get("steps", [])
            if 0 <= self.piece_step_idx < len(steps):
                start_offset = float(steps[self.piece_step_idx]["time"])
                start_ql = float(steps[self.piece_step_idx].get("ql", 0.0))
            else:
                start_offset = 0.0
                start_ql = 0.0
            self.edu_preview_playing = True
            self.edu_preview_paused = False
            self.edu_preview_offset_sec = start_offset
            self.btn_edu_preview.setText("⏹️ Dinlemeyi Durdur")
            self.btn_edu_pause.setText("⏸️ Duraklat")
            self.lbl_edu_prompt.setText(f"🔊 Parça Dinleniyor: {self.piece_data['title']} (Adım {self.piece_step_idx + 1})")
            self.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #8ecae6; padding: 2px;")
            piece_tl = [(float(st["time"]), float(st.get("ql", 0.0))) for st in steps]
            if self.notation_view:
                self.notation_view.sync_to_ql(start_ql, state="flowing", force=True)
            self._start_pedal_bars_for_playback(self.piece_data["events"], speed_ratio, ql_timeline=piece_tl, start_offset=start_offset)
            self.sequencer.start_playback(self.piece_data["events"], speed_ratio=speed_ratio, start_offset=start_offset)
            self.clear_all_focus()
            return

        is_chord, seq, title = self._compute_scale_or_chord_notes()
        self.piano_widget.set_education_highlights(guide=set(), target=set(), correct=set(seq), wrong=set(), hold_progress={})
        events = []
        preview_tl = []

        if is_chord:
            ex_steps = [{"rh": {n} if n >= 60 else set(), "lh": {n} if n < 60 else set(), "all": {n}} for n in seq]
            ex_steps.append({"rh": {n for n in seq if n >= 60}, "lh": {n for n in seq if n < 60}, "all": set(seq)})
            if self.notation_view:
                self.notation_view.load_musicxml(PieceStepParser.steps_to_musicxml(title, ex_steps), title)
            t = 0.05
            events.append({"time": t, "type": "cc", "cc": 64, "val": 127})
            for idx_n, n in enumerate(seq):
                events.append({"time": t, "type": "note_on", "note": n, "vel": min(120, 78 + idx_n * 6), "ql": float(idx_n)})
                events.append({"time": t + 0.28, "type": "note_off", "note": n, "vel": 0, "ql": float(idx_n)})
                preview_tl.append((t, float(idx_n)))
                t += 0.22
            t += 0.15
            chord_ql = float(len(seq))
            preview_tl.append((t, chord_ql))
            for idx_n, n in enumerate(seq):
                events.append({"time": t, "type": "note_on", "note": n, "vel": 96 if idx_n > 0 else 104, "ql": chord_ql})
                events.append({"time": t + 1.1, "type": "note_off", "note": n, "vel": 0, "ql": chord_ql})
            events.append({"time": t + 1.12, "type": "cc", "cc": 64, "val": 0})
        else:
            ex_steps = [{"rh": {n} if n >= 60 else set(), "lh": {n} if n < 60 else set(), "all": {n}} for n in seq]
            if self.notation_view:
                self.notation_view.load_musicxml(PieceStepParser.steps_to_musicxml(title, ex_steps), title)
            t = 0.05
            for idx_n, n in enumerate(seq):
                events.append({"time": t, "type": "note_on", "note": n, "vel": 95 if idx_n == 0 else 82, "ql": float(idx_n)})
                events.append({"time": t + 0.24, "type": "note_off", "note": n, "vel": 0, "ql": float(idx_n)})
                preview_tl.append((t, float(idx_n)))
                t += 0.26

        if events:
            if self.custom_driver.active:
                self.custom_driver.prewarm_notes(e["note"] for e in events if e.get("type") == "note_on")
            self.edu_preview_playing = True
            self.edu_preview_paused = False
            self.edu_preview_offset_sec = 0.0
            self.btn_edu_preview.setText("⏹️ Dinlemeyi Durdur")
            self.btn_edu_pause.setText("⏸️ Duraklat")
            self.lbl_edu_prompt.setText(f"🔊 Örnek Dinleniyor: {title}")
            self.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #8ecae6; padding: 2px;")
            self._start_pedal_bars_for_playback(events, speed_ratio, ql_timeline=preview_tl, start_offset=0.0)
            self.sequencer.start_playback(events, speed_ratio=speed_ratio, start_offset=0.0)
        self.clear_all_focus()

    def _tick_flowing_accompaniment(self):
        if not self.piece_data or not self.piece_data.get("steps"):
            return
        steps = self.piece_data["steps"]
        pedal_spans = self.piece_data.get("pedal_spans", [])
        speed_ratio = self.get_current_tempo_ratio()
        piece_now = (time.perf_counter() - self.edu_flow_start_time) * speed_ratio

        last_step = steps[-1]
        total_piece_dur = last_step["time"] + max(last_step.get("durs", {}).values(), default=0.5)
        if pedal_spans:
            total_piece_dur = max(total_piece_dur, max(sp["end"] for sp in pedal_spans))

        if hasattr(self, "chk_edu_ab_loop") and self.chk_edu_ab_loop.isChecked() and steps:
            idx_a = max(0, min(len(steps) - 1, self.spn_edu_loop_a.value() - 1))
            idx_b = max(idx_a, min(len(steps) - 1, self.spn_edu_loop_b.value() - 1))
            end_loop_sec = float(steps[idx_b]["time"]) + max(steps[idx_b].get("durs", {}).values(), default=0.35)
            if piece_now >= end_loop_sec:
                self.edu_stats["completed"] += 1
                self._update_edu_score_label()
                self._apply_auto_speed_trainer_bump()
                self.piece_step_idx = idx_a
                self._start_flowing_accompaniment(reset_pos=False)
                return

        if piece_now > total_piece_dur + 0.35:
            self.edu_stats["completed"] += 1
            self._update_edu_score_label()
            self._apply_auto_speed_trainer_bump()
            self.pbar_edu_hold.setValue(100)
            self.pbar_edu_hold.setFormat("🎉 Tamamlandı! (%100)")
            self._start_flowing_accompaniment(reset_pos=True)
            return

        active_targets = set()
        curr_step_idx = 0
        next_guide_notes = set()

        for idx, st in enumerate(steps):
            st_time = st["time"]
            if st_time <= piece_now:
                curr_step_idx = idx
            u_notes, _ = self._get_step_user_and_auto_notes(st)
            for n in u_notes:
                n_dur = max(0.08, st["durs"].get(n, 0.35))
                if st_time <= piece_now <= st_time + n_dur:
                    active_targets.add(n)

        for j in range(curr_step_idx + 1, len(steps)):
            u_j, _ = self._get_step_user_and_auto_notes(steps[j])
            if u_j:
                next_guide_notes = u_j
                break

        self.piece_step_idx = curr_step_idx
        self.edu_target_chord_set = set(active_targets)

        overall_pct = int(min(100.0, (piece_now / max(0.1, total_piece_dur)) * 100))
        self.pbar_edu_hold.setValue(overall_pct)
        self.pbar_edu_hold.setFormat(f"🌊 Akış: %{overall_pct} ({curr_step_idx + 1}/{len(steps)})")

        if curr_step_idx != self.edu_flow_last_step_idx:
            prev_idx = self.edu_flow_last_step_idx
            self.edu_flow_last_step_idx = curr_step_idx
            pedal_mode_txt = self.cmb_edu_pedal.currentText()
            start_scan = max(0, prev_idx + 1) if (0 <= prev_idx < curr_step_idx) else curr_step_idx
            for s_i in range(start_scan, curr_step_idx + 1):
                st_auto = steps[s_i]
                if "Otomatik Pedal" in pedal_mode_txt:
                    self._trigger_auto_step_pedals(st_auto.get("pedals", {}), st_auto.get("pedal_vals", {}))
                else:
                    for pk, pw in self.lbl_pedals.items():
                        if pk in st_auto.get("pedals", {}):
                            pw.set_edu_visual(target=True, guide=False, correct=self.pedal_states.get(pk, False), wrong=False, progress=0.0, extra_text="Bas")
                        else:
                            pw.reset_edu()
                _, auto_n = self._get_step_user_and_auto_notes(st_auto)
                if auto_n:
                    self._trigger_auto_hand_notes(auto_n, st_auto.get("durs", {}), st_auto.get("vels", {}), speed_ratio)
            now_str = " + ".join(midi_to_spn(n) for n in sorted(active_targets)) if active_targets else "Es"
            nxt_str = " + ".join(midi_to_spn(n) for n in sorted(next_guide_notes)) if next_guide_notes else "Son"
            self.lbl_edu_notes_list.setText(f"🟡 Şimdi: {now_str}   |   🟢 Sıradaki: {nxt_str}")
            if self.notation_view:
                self.notation_view.sync_to_ql(steps[curr_step_idx].get("ql", 0.0), state="flowing")

        self.piano_widget.set_education_highlights(
            guide=set(),
            target=active_targets,
            correct=next_guide_notes - active_targets,
            wrong=self.edu_user_held_notes.intersection(self.piano_widget.edu_wrong_notes),
            hold_progress={}
        )

    def _tick_education_hold_timer(self):
        if self.edu_active and "Akıcı Eşlik" in self.cmb_edu_mode.currentText() and self.edu_flow_active:
            self._tick_flowing_accompaniment()

    def _complete_current_onset_step(self):
        if not self.edu_active or self.edu_chord_completed_waiting_release or not self.edu_target_chord_set:
            return
        mode_txt = self.cmb_edu_mode.currentText()
        is_piece_wait = ("Parça Çalışması: Beklemeli" in mode_txt)
        pedal_strict = is_piece_wait and ("Pedal Zorunlu" in self.cmb_edu_pedal.currentText()) and bool(self.edu_step_target_pedals)

        if pedal_strict and not all(self.pedal_states.get(pk, False) for pk in self.edu_step_target_pedals):
            missing_p = " + ".join(pk.upper() for pk in self.edu_step_target_pedals if not self.pedal_states.get(pk, False))
            self.lbl_edu_prompt.setText(f"🦶 Lütfen Pedala da Basın: {missing_p}")
            return

        if not self.edu_target_chord_set.issubset(self.edu_note_hold_done):
            rem = self.edu_target_chord_set - self.edu_note_hold_done
            self.lbl_edu_prompt.setText(f"⏳ Diğer Akor Notalarına da Basın: {' + '.join(midi_to_spn(x) for x in sorted(rem))}")
            return

        self.edu_chord_completed_waiting_release = True
        self.edu_stats["streak"] += 1
        if self.notation_view:
            self.notation_view.set_cursor_state("correct")

        is_ear_mode = ("Kulak Eğitimi" in mode_txt)
        is_chord_mode = ("Akor" in mode_txt)
        is_random = ("Rastgele" in mode_txt) or is_ear_mode

        if is_ear_mode and not self.ear_is_simultaneous:
            self.edu_seq_idx += 1
            if self.edu_seq_idx >= len(self.edu_expected_seq):
                self.edu_stats["completed"] += 1
                self._update_edu_score_label()
                ans_str = " → ".join(midi_to_spn(n) for n in self.edu_expected_seq)
                self.pbar_edu_hold.setValue(100)
                self.pbar_edu_hold.setFormat("🎉 Doğru Duyuş!")
                self.piano_widget.set_education_highlights(
                    guide=set(), target=set(), correct=set(self.edu_expected_seq), wrong=set(), hold_progress={}
                )
                self.lbl_edu_prompt.setText(f"🎉 Tebrikler! Doğru Çaldınız: {ans_str}")
                self.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #06d6a0; padding: 2px;")
                self._schedule_edu_timer(750, lambda: self.setup_edu_exercise(force_new_random=True))
            else:
                nxt_n = self.edu_expected_seq[self.edu_seq_idx]
                self.edu_target_chord_set = {nxt_n}
                self.edu_note_hold_done.clear()
                self.edu_chord_completed_waiting_release = False
                self.metrics_tracker.mark_step_ready()
                self.lbl_edu_prompt.setText(f"👉 Sıradaki ({self.edu_seq_idx + 1}/{len(self.edu_expected_seq)}) notayı kulaktan bulun!")
                self._update_edu_score_label()
            return

        if is_piece_wait:
            steps = self.piece_data.get("steps", []) if self.piece_data else []
            speed_ratio = self.get_current_tempo_ratio()
            delay_ms = 45
            if 0 <= self.piece_step_idx < len(steps) - 1:
                curr_st = steps[self.piece_step_idx]
                next_st = steps[self.piece_step_idx + 1]
                raw_gap = max(0.045, float(next_st["time"]) - float(curr_st["time"]))
                target_gap_ms = (raw_gap / speed_ratio) * 1000.0
                elapsed_ms = max(0.0, (time.perf_counter() - getattr(self, "edu_wait_step_ready_time", time.perf_counter())) * 1000.0)
                delay_ms = max(35, int(target_gap_ms - elapsed_ms))
            self.piece_step_idx += 1
            self._update_edu_score_label()
            self._schedule_edu_timer(delay_ms, lambda: self._prepare_current_piece_step(trigger_auto=True))
        elif is_chord_mode:
            self.edu_stats["completed"] += 1
            self._update_edu_score_label()
            self._apply_auto_speed_trainer_bump()
            self.pbar_edu_hold.setValue(100)
            self.pbar_edu_hold.setFormat("✅ Akor Tamamlandı!")
            self.lbl_edu_prompt.setText("🎉 Harika! Akor Doğru Basıldı!")
            self.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #06d6a0; padding: 2px;")
            self._schedule_edu_timer(450, lambda: self.setup_edu_exercise(force_new_random=is_random))
        else:
            self.edu_seq_idx += 1
            if self.edu_seq_idx >= len(self.edu_expected_seq):
                self.edu_stats["completed"] += 1
                self._update_edu_score_label()
                self._apply_auto_speed_trainer_bump()
                self.pbar_edu_hold.setValue(100)
                self.pbar_edu_hold.setFormat("🎉 Gam Tamamlandı! (%100)")
                self.piano_widget.set_education_highlights(
                    guide=set(), target=set(), correct=set(self.edu_expected_seq), wrong=set(), hold_progress={}
                )
                self.lbl_edu_prompt.setText("🎉 Tebrikler! Gam Tamamlandı!")
                self.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #06d6a0; padding: 2px;")
                self._schedule_edu_timer(420, lambda: self.setup_edu_exercise(force_new_random=is_random))
            else:
                self._update_edu_score_label()
                self._prepare_current_scale_note()

    def _process_education_pedal_input(self, p_type: str, is_down: bool, val: int):
        if not self.edu_active:
            return
        w = self.lbl_pedals.get(p_type)
        if w:
            w.edu_correct = bool(is_down and p_type in self.edu_step_target_pedals)
            w.update()
        if is_down and self.edu_target_chord_set and self.edu_target_chord_set.issubset(self.edu_note_hold_done):
            self._complete_current_onset_step()

    def _is_note_valid_in_flowing_window(self, midi_note: int) -> bool:
        if midi_note in self.edu_target_chord_set:
            return True
        if not self.piece_data or not self.piece_data.get("steps"):
            return False
        speed_ratio = self.get_current_tempo_ratio()
        piece_now = (time.perf_counter() - self.edu_flow_start_time) * speed_ratio
        tol = self.get_note_press_tolerance_sec() * speed_ratio
        for st in self.piece_data["steps"]:
            u_notes, _ = self._get_step_user_and_auto_notes(st)
            if midi_note in u_notes:
                n_dur = max(0.08, st["durs"].get(midi_note, 0.35))
                if (st["time"] - tol) <= piece_now <= (st["time"] + n_dur + tol):
                    return True
        return False

    def _process_education_input(self, midi_note: int, pressed: bool, user_vel: int = 85):
        mode_txt = self.cmb_edu_mode.currentText()
        is_ear = "Kulak Eğitimi" in mode_txt

        if "Parça Çalışması: Akıcı Eşlik" in mode_txt and self.edu_flow_active:
            if pressed:
                self.edu_user_held_notes.add(midi_note)
                speed_ratio = self.get_current_tempo_ratio()
                piece_now = (time.perf_counter() - self.edu_flow_start_time) * speed_ratio
                steps = self.piece_data.get("steps", []) if self.piece_data else []
                curr_st = steps[self.piece_step_idx] if (0 <= self.piece_step_idx < len(steps)) else {}
                tgt_vel = curr_st.get("vels", {}).get(midi_note, 85)
                dt_ms = (piece_now - float(curr_st.get("time", piece_now))) * 1000.0
                if self._is_note_valid_in_flowing_window(midi_note):
                    fb = self.metrics_tracker.record_hit(True, user_vel, tgt_vel, timing_delta_ms=dt_ms)
                    if hasattr(self, "lbl_edu_metrics"):
                        self.lbl_edu_metrics.setText(fb)
                    self.piano_widget.edu_wrong_notes.discard(midi_note)
                    self.piano_widget.edu_correct_notes.add(midi_note)
                    if self.notation_view:
                        self.notation_view.set_cursor_state("correct")
                    self.edu_stats["streak"] += 1
                    self._update_edu_score_label()
                else:
                    self.metrics_tracker.record_hit(False, user_vel, tgt_vel)
                    self.edu_stats["errors"] += 1
                    self.edu_stats["streak"] = 0
                    self._update_edu_score_label()
                    self.piano_widget.edu_wrong_notes.add(midi_note)
                    if self.notation_view:
                        self.notation_view.set_cursor_state("wrong")
                self.piano_widget.request_redraw()
            else:
                self.edu_user_held_notes.discard(midi_note)
                self.piano_widget.edu_wrong_notes.discard(midi_note)
                self.piano_widget.request_redraw()
            return

        if pressed:
            self.edu_user_held_notes.add(midi_note)
            self.edu_grace_held_notes.discard(midi_note)
            if self.edu_chord_completed_waiting_release or not self.edu_target_chord_set:
                return

            steps = self.piece_data.get("steps", []) if (self.piece_data and "Parça Çalışması" in mode_txt) else []
            curr_st = steps[self.piece_step_idx] if (0 <= self.piece_step_idx < len(steps)) else {}
            tgt_vel = curr_st.get("vels", {}).get(midi_note, 85)

            if midi_note in self.edu_target_chord_set:
                fb = self.metrics_tracker.record_hit(True, user_vel, tgt_vel)
                if hasattr(self, "lbl_edu_metrics"):
                    self.lbl_edu_metrics.setText(fb)
                self.piano_widget.edu_wrong_notes.discard(midi_note)
                self.edu_note_hold_done.add(midi_note)
                if is_ear and not self.ear_hint_revealed:
                    self.piano_widget.set_education_highlights(
                        guide={self.ear_Prompt_notes[0]} if self.ear_Prompt_notes else set(),
                        target=set(),
                        correct=set(self.edu_note_hold_done),
                        wrong=set(),
                        hold_progress={}
                    )
                else:
                    all_green = set(self.edu_expected_seq) if "Parça Çalışması" not in mode_txt else (self.piano_widget.edu_correct_notes | self.edu_note_hold_done)
                    self.piano_widget.set_education_highlights(
                        guide=set(),
                        target=(self.edu_target_chord_set - self.edu_note_hold_done) if "Akor" not in mode_txt else set(),
                        correct=all_green,
                        wrong=set(),
                        hold_progress={},
                        fingers=self.piano_widget.edu_finger_hints
                    )
                if "Akor" in mode_txt:
                    hit_cnt = len(self.edu_note_hold_done)
                    tot_cnt = max(1, len(self.edu_target_chord_set))
                    self.pbar_edu_hold.setValue(int((hit_cnt / tot_cnt) * 100))
                    self.pbar_edu_hold.setFormat(f"Akor: {hit_cnt} / {tot_cnt} Nota")
                self._complete_current_onset_step()
            else:
                is_early_next = False
                if "Parça Çalışması" in mode_txt and steps and (self.piece_step_idx + 1 < len(steps)):
                    nxt_st = steps[self.piece_step_idx + 1]
                    nxt_u, _ = self._get_step_user_and_auto_notes(nxt_st)
                    curr_t = float(curr_st.get("time", 0.0))
                    nxt_t = float(nxt_st.get("time", curr_t))
                    speed_ratio = self.get_current_tempo_ratio()
                    tol_sec = self.get_note_press_tolerance_sec() * speed_ratio
                    if (midi_note in nxt_u) and ((nxt_t - curr_t) <= tol_sec or self.edu_target_chord_set.issubset(self.edu_note_hold_done)):
                        is_early_next = True

                if is_early_next:
                    self.piano_widget.edu_wrong_notes.discard(midi_note)
                    self.piano_widget.edu_correct_notes.add(midi_note)
                    self.piano_widget.request_redraw()
                    if hasattr(self, "lbl_edu_metrics"):
                        self.lbl_edu_metrics.setText("⚡ Erken Nota (Tolerans İçi)")
                else:
                    self.metrics_tracker.record_hit(False, user_vel, tgt_vel)
                    self.edu_stats["errors"] += 1
                    self.edu_stats["streak"] = 0
                    self._update_edu_score_label()
                    self.piano_widget.edu_wrong_notes.add(midi_note)
                    if self.notation_view:
                        self.notation_view.set_cursor_state("wrong")
                    self.piano_widget.request_redraw()
                    if is_ear and not self.ear_hint_revealed:
                        self.lbl_edu_prompt.setText(f"❌ {midi_to_spn(midi_note)} değil! '🔁 Sesi Tekrarla' veya '💡 İpucu Göster'i kullanabilirsiniz.")
                    else:
                        exp_str = " + ".join(midi_to_spn(x) for x in sorted(self.edu_target_chord_set))
                        self.lbl_edu_prompt.setText(f"❌ Hatalı Nota ({midi_to_spn(midi_note)})! Beklenen: {exp_str}")
                    self.lbl_edu_prompt.setStyleSheet("font-weight: bold; color: #ef476f; padding: 2px;")
        else:
            self.edu_user_held_notes.discard(midi_note)
            self.edu_grace_held_notes.discard(midi_note)
            self.piano_widget.edu_wrong_notes.discard(midi_note)
            if self.notation_view and not self.piano_widget.edu_wrong_notes:
                self.notation_view.set_cursor_state("target")
            self.piano_widget.request_redraw()

    def scan_sound_profiles(self) -> list:
        os.makedirs(SOUND_PROFILES_DIR, exist_ok=True)
        profs = ["Varsayılan"]
        profs.extend([
            f[:-5] for f in sorted(os.listdir(SOUND_PROFILES_DIR))
            if f.endswith(".json") and f != "Varsayılan.json"
        ])
        return profs

    def load_sound_profile_dict(self, name: str) -> dict:
        prof = copy.deepcopy(DEFAULT_ACOUSTIC_PARAMS)
        if name == "Varsayılan":
            return prof
        path = os.path.join(SOUND_PROFILES_DIR, f"{name}.json")
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    if isinstance((saved := json.load(f)), dict):
                        prof.update(saved)
            except Exception:
                pass
        return prof

    def on_sound_profile_changed(self, name: str):
        if not name:
            return
        self.global_settings["active_sound_profile"] = name
        params = self.load_sound_profile_dict(name)
        self.global_settings["synth_acoustic_params"] = copy.deepcopy(params)
        self._apply_sound_dict_to_sliders(params)
        self._commit_synth_params_to_engine()
        self.clear_all_focus()

    def save_new_sound_profile(self):
        os.makedirs(SOUND_PROFILES_DIR, exist_ok=True)
        name = self.inp_new_sound_profile.text().strip()
        if not name:
            curr = self.cmb_sound_profile.currentText()
            if curr and curr != "Varsayılan":
                name = curr
        if not name or name == "Varsayılan":
            QMessageBox.information(self, "Bilgi", "Lütfen yeni bir ses profili adı yazın (Örn: Parlak Konser, Koyu Jazz).")
            self.clear_all_focus()
            return
        safe_name = "".join(c for c in name if c.isalnum() or c in (" ", "_", "-")).strip()
        if not safe_name:
            return
        path = os.path.join(SOUND_PROFILES_DIR, f"{safe_name}.json")
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.global_settings["synth_acoustic_params"], f, indent=4, ensure_ascii=False)
            if self.cmb_sound_profile.findText(safe_name) < 0:
                self.cmb_sound_profile.addItem(safe_name)
            self.cmb_sound_profile.blockSignals(True)
            self.cmb_sound_profile.setCurrentText(safe_name)
            self.cmb_sound_profile.blockSignals(False)
            self.global_settings["active_sound_profile"] = safe_name
            self.save_global_settings()
            self.inp_new_sound_profile.clear()
        except Exception as e:
            QMessageBox.warning(self, "Hata", f"Ses profili kaydedilemedi:\n{e}")
        self.clear_all_focus()

    def delete_selected_sound_profile(self):
        name = self.cmb_sound_profile.currentText()
        if not name or name == "Varsayılan":
            QMessageBox.warning(self, "Uyarı", "'Varsayılan' ses profili silinemez.")
            self.clear_all_focus()
            return
        path = os.path.join(SOUND_PROFILES_DIR, f"{name}.json")
        if os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass
        idx = self.cmb_sound_profile.findText(name)
        if idx >= 0:
            self.cmb_sound_profile.removeItem(idx)
        self.cmb_sound_profile.setCurrentText("Varsayılan")
        self.clear_all_focus()

    def _on_stereo_perspective_changed(self, idx: int):
        val = 1 if int(idx) == 1 else 0
        self.global_settings["synth_acoustic_params"]["stereo_perspective"] = val
        self.custom_driver.acoustic_params["stereo_perspective"] = val
        self.custom_driver.refresh_active_voices_stereo_pan()
        self.save_global_settings()
        self.clear_all_focus()

    def test_stereo_stage_sweep(self):
        test_notes = [33, 45, 60, 76, 96]
        for i, n in enumerate(test_notes):
            QTimer.singleShot(i * 360, lambda note=n: self.trigger_note(note, True, custom_vel=96, from_sequencer=True))
            QTimer.singleShot(i * 360 + 300, lambda note=n: self.trigger_note(note, False, 0, from_sequencer=True))
        self.clear_all_focus()

    def _apply_sound_dict_to_sliders(self, params_dict: dict):
        if hasattr(self, "cmb_stereo_perspective"):
            persp_v = int(params_dict.get("stereo_perspective", DEFAULT_ACOUSTIC_PARAMS.get("stereo_perspective", 0)))
            self.cmb_stereo_perspective.blockSignals(True)
            self.cmb_stereo_perspective.setCurrentIndex(1 if persp_v == 1 else 0)
            self.cmb_stereo_perspective.blockSignals(False)
        for k, (sld, lbl, unit, btn_ext, norm_min, norm_max, ext_min, ext_max) in self.synth_sliders.items():
            val = int(params_dict.get(k, DEFAULT_ACOUSTIC_PARAMS.get(k, 50)))
            need_ext = (val < norm_min or val > norm_max)
            btn_ext.blockSignals(True)
            btn_ext.setChecked(need_ext)
            btn_ext.blockSignals(False)
            sld.blockSignals(True)
            sld.setRange(ext_min if need_ext else norm_min, ext_max if need_ext else norm_max)
            sld.setValue(int(np.clip(val, sld.minimum(), sld.maximum())))
            sld.blockSignals(False)
            lbl.setText(f"{sld.value()} {unit}")
        if hasattr(self, "stage_xy_pad"):
            self.stage_xy_pad.update()

    BUILTIN_FX_PRESETS = {
        "Varsayılan": DEFAULT_PEDALBOARD_FX_PARAMS.copy(),
        "Konser Salonu (Concert Hall)": {
            **DEFAULT_PEDALBOARD_FX_PARAMS,
            "reverb_enable": 1, "reverb_room_size": 78, "reverb_damping": 38,
            "reverb_wet_level": 36, "reverb_dry_level": 88, "reverb_width": 100,
            "eq_low_shelf_db": 22, "eq_high_shelf_db": 18, "comp_threshold_db": -20, "comp_ratio": 22
        },
        "Yakın Stüdyo (Intimate Dry)": {
            **DEFAULT_PEDALBOARD_FX_PARAMS,
            "reverb_enable": 1, "reverb_room_size": 18, "reverb_damping": 68,
            "reverb_wet_level": 10, "reverb_dry_level": 98,
            "comp_enable": 1, "comp_threshold_db": -22, "comp_ratio": 32,
            "eq_low_mid_db": 18, "eq_high_mid_db": 12
        },
        "Sıcak Vintage Tube": {
            **DEFAULT_PEDALBOARD_FX_PARAMS,
            "drive_enable": 1, "drive_db": 65, "drive_mix": 28,
            "chorus_enable": 1, "chorus_rate_hz": 65, "chorus_depth": 18, "chorus_mix": 16,
            "eq_high_shelf_db": -25, "eq_low_shelf_db": 25, "eq_lpf_hz": 12500
        },
        "Sinematik Ambient Shimmer": {
            **DEFAULT_PEDALBOARD_FX_PARAMS,
            "reverb_enable": 1, "reverb_room_size": 92, "reverb_damping": 25,
            "reverb_wet_level": 52, "reverb_dry_level": 78,
            "delay_enable": 1, "delay_seconds_ms": 380, "delay_feedback": 35, "delay_mix": 22,
            "chorus_enable": 1, "chorus_rate_hz": 55, "chorus_depth": 30, "chorus_mix": 24
        }
    }

    def scan_fx_profiles(self) -> list:
        os.makedirs(FX_PROFILES_DIR, exist_ok=True)
        profs = list(self.BUILTIN_FX_PRESETS.keys())
        for f in sorted(os.listdir(FX_PROFILES_DIR)):
            if f.endswith(".json"):
                name = f[:-5]
                if name not in profs:
                    profs.append(name)
        return profs

    def load_fx_profile_dict(self, name: str) -> dict:
        prof = copy.deepcopy(self.BUILTIN_FX_PRESETS.get(name, DEFAULT_PEDALBOARD_FX_PARAMS))
        path = os.path.join(FX_PROFILES_DIR, f"{name}.json")
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    if isinstance((saved := json.load(f)), dict):
                        prof.update(saved)
            except Exception:
                pass
        return prof

    def on_fx_profile_changed(self, name: str):
        if not name:
            return
        self.global_settings["active_fx_profile"] = name
        params = self.load_fx_profile_dict(name)
        self.global_settings["pedalboard_fx_params"] = copy.deepcopy(params)
        self._apply_fx_dict_to_ui(params)
        self._commit_fx_params_to_engine()
        self.clear_all_focus()

    def save_new_fx_profile(self):
        os.makedirs(FX_PROFILES_DIR, exist_ok=True)
        name = self.inp_new_fx_profile.text().strip()
        if not name:
            curr = self.cmb_fx_profile.currentText()
            if curr and curr not in self.BUILTIN_FX_PRESETS:
                name = curr
        if not name or name == "Varsayılan":
            QMessageBox.information(self, "Bilgi", "Lütfen yeni bir efekt profili adı yazın (Örn: Büyük Katedral, Lo-Fi Piyano).")
            self.clear_all_focus()
            return
        safe_name = "".join(c for c in name if c.isalnum() or c in (" ", "_", "-")).strip()
        if not safe_name:
            return
        path = os.path.join(FX_PROFILES_DIR, f"{safe_name}.json")
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self.global_settings["pedalboard_fx_params"], f, indent=4, ensure_ascii=False)
            if self.cmb_fx_profile.findText(safe_name) < 0:
                self.cmb_fx_profile.addItem(safe_name)
            self.cmb_fx_profile.blockSignals(True)
            self.cmb_fx_profile.setCurrentText(safe_name)
            self.cmb_fx_profile.blockSignals(False)
            self.global_settings["active_fx_profile"] = safe_name
            self.save_global_settings()
            self.inp_new_fx_profile.clear()
        except Exception as e:
            QMessageBox.warning(self, "Hata", f"Efekt profili kaydedilemedi:\n{e}")
        self.clear_all_focus()

    def delete_selected_fx_profile(self):
        name = self.cmb_fx_profile.currentText()
        if not name or name in self.BUILTIN_FX_PRESETS:
            QMessageBox.warning(self, "Uyarı", f"'{name}' yerleşik bir efekt profilidir ve silinemez.")
            self.clear_all_focus()
            return
        path = os.path.join(FX_PROFILES_DIR, f"{name}.json")
        if os.path.exists(path):
            try:
                os.remove(path)
            except Exception:
                pass
        idx = self.cmb_fx_profile.findText(name)
        if idx >= 0:
            self.cmb_fx_profile.removeItem(idx)
        self.cmb_fx_profile.setCurrentText("Varsayılan")
        self.clear_all_focus()

    def _format_fx_val(self, val: int, scale: float, unit: str) -> str:
        if scale == 10.0:
            return f"{val / 10.0:+.1f} {unit}" if "dB" in unit else f"{val / 10.0:.1f} {unit}"
        elif scale == 100.0:
            return f"{val / 100.0:.2f} {unit}"
        return f"{val} {unit}"

    def _apply_fx_dict_to_ui(self, fx_dict: dict):
        if hasattr(self, "fx_checkboxes"):
            for k, chk in self.fx_checkboxes.items():
                chk.blockSignals(True)
                chk.setChecked(bool(int(fx_dict.get(k, DEFAULT_PEDALBOARD_FX_PARAMS.get(k, 0)))))
                chk.blockSignals(False)
        if hasattr(self, "fx_sliders"):
            for k, (sld, lbl, unit, scale) in self.fx_sliders.items():
                val = int(fx_dict.get(k, DEFAULT_PEDALBOARD_FX_PARAMS.get(k, 0)))
                sld.blockSignals(True)
                sld.setValue(int(np.clip(val, sld.minimum(), sld.maximum())))
                sld.blockSignals(False)
                lbl.setText(self._format_fx_val(sld.value(), scale, unit))
        for gw in ("eq_graph_widget", "comp_graph_widget", "reverb_xy_pad", "delay_xy_pad"):
            if hasattr(self, gw):
                getattr(self, gw).update()

    def _commit_fx_params_to_engine(self):
        self.custom_driver.update_fx_params(self.global_settings["pedalboard_fx_params"])
        for gw in ("eq_graph_widget", "comp_graph_widget", "reverb_xy_pad", "delay_xy_pad"):
            if hasattr(self, gw):
                getattr(self, gw).p = self.global_settings["pedalboard_fx_params"]
                getattr(self, gw).update()
        self._save_settings_debounced()

    def _save_settings_debounced(self):
        if not hasattr(self, "_settings_save_timer"):
            self._settings_save_timer = QTimer(self)
            self._settings_save_timer.setSingleShot(True)
            self._settings_save_timer.setInterval(320)
            self._settings_save_timer.timeout.connect(self.save_global_settings)
        self._settings_save_timer.start()

    def reset_fx_params(self):
        if hasattr(self, "cmb_fx_profile"):
            self.cmb_fx_profile.blockSignals(True)
            self.cmb_fx_profile.setCurrentText("Varsayılan")
            self.cmb_fx_profile.blockSignals(False)
        self.global_settings["active_fx_profile"] = "Varsayılan"
        fx_p = self.global_settings.setdefault("pedalboard_fx_params", {})
        fx_p.clear()
        fx_p.update(DEFAULT_PEDALBOARD_FX_PARAMS)
        self._apply_fx_dict_to_ui(DEFAULT_PEDALBOARD_FX_PARAMS)
        self._commit_fx_params_to_engine()
        self.clear_all_focus()

    def setup_tab_engine_and_design(self):
        os.makedirs(SOUND_PROFILES_DIR, exist_ok=True)
        os.makedirs(FX_PROFILES_DIR, exist_ok=True)
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(4, 4, 4, 4)

        eng_splitter = QSplitter(Qt.Orientation.Horizontal)
        eng_splitter.setChildrenCollapsible(False)

        left_scroll = QScrollArea()
        left_scroll.setWidgetResizable(True)
        left_scroll.setFrameShape(QFrame.Shape.NoFrame)
        left_w = QWidget()
        left_w.setMinimumWidth(285)
        left_vl = QVBoxLayout(left_w)

        grp_engine = QGroupBox("Ses Motoru & Çıkış Konfigürasyonu")
        vl_eng = QVBoxLayout(grp_engine)
        self.rb_drv_synth = QRadioButton("⚡ 1. Fiziksel Piyano Motoru")
        self.rb_drv_sfizz = QRadioButton("🎼 2. SFZ Motoru (sfizz + Pedalboard)")
        self.rb_drv_carla = QRadioButton("🎛️ 3. Carla / Harici MIDI (Sessiz)")
        for rb, m_code in [(self.rb_drv_synth, "custom_synth"), (self.rb_drv_sfizz, "sfizz_builtin"), (self.rb_drv_carla, "carla_external")]:
            rb.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            rb.toggled.connect(lambda checked, mc=m_code: self.switch_driver_easy(mc) if checked else None)
            vl_eng.addWidget(rb)

        fl_sub = QFormLayout()
        hl_aud = QHBoxLayout()
        self.cmb_audio_target = QComboBox()
        self.cmb_audio_target.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_audio_target.currentTextChanged.connect(lambda _: self.apply_global_audio_output())
        btn_refresh_aud = QPushButton("🔄 Yenile")
        btn_refresh_aud.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_refresh_aud.clicked.connect(self.refresh_audio_targets_ui)
        hl_aud.addWidget(self.cmb_audio_target, 1)
        hl_aud.addWidget(btn_refresh_aud)
        fl_sub.addRow("Ses Çıkışı:", hl_aud)

        hl_sfz = QHBoxLayout()
        self.inp_sfz_path = QLineEdit(self.global_settings.get("sfz_path", ""))
        self.inp_sfz_path.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        btn_browse_sfz = QPushButton("SFZ Seç...")
        btn_browse_sfz.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_browse_sfz.clicked.connect(self.browse_sfz_file)
        hl_sfz.addWidget(self.inp_sfz_path)
        hl_sfz.addWidget(btn_browse_sfz)
        fl_sub.addRow("SFZ Dosyası:", hl_sfz)

        self.cmb_midi_port = QComboBox()
        self.cmb_midi_port.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_midi_port.addItems(self.get_midi_ports())
        self.cmb_midi_port.currentTextChanged.connect(self.select_midi_port)
        fl_sub.addRow("Harici Çıkış:", self.cmb_midi_port)

        vl_eng.addLayout(fl_sub)
        left_vl.addWidget(grp_engine)

        # --- 1. FİZİKSEL SES TASARIMI PROFİL YÖNETİCİSİ ---
        grp_snd_prof = QGroupBox("🎹 Fiziksel Ses Tasarımı Profilleri")
        vl_sp = QVBoxLayout(grp_snd_prof)
        hl_sp1 = QHBoxLayout()
        hl_sp1.addWidget(QLabel("Ses Profili:"))
        self.cmb_sound_profile = QComboBox()
        self.cmb_sound_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_sound_profile.addItems(self.scan_sound_profiles())
        saved_sp = self.global_settings.get("active_sound_profile", "Varsayılan")
        if self.cmb_sound_profile.findText(saved_sp) >= 0:
            self.cmb_sound_profile.setCurrentText(saved_sp)
        self.cmb_sound_profile.currentTextChanged.connect(self.on_sound_profile_changed)
        hl_sp1.addWidget(self.cmb_sound_profile, 1)
        vl_sp.addLayout(hl_sp1)

        hl_sp2 = QHBoxLayout()
        self.inp_new_sound_profile = QLineEdit()
        self.inp_new_sound_profile.setPlaceholderText("Yeni ses profili adı...")
        self.inp_new_sound_profile.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_new_sound_profile.returnPressed.connect(self.save_new_sound_profile)
        btn_save_sp = QPushButton("💾 Kaydet")
        btn_save_sp.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_save_sp.setStyleSheet("background-color: #2a9d8f; color: white; font-weight: bold;")
        btn_save_sp.clicked.connect(self.save_new_sound_profile)
        btn_del_sp = QPushButton("🗑️ Sil")
        btn_del_sp.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_sp.clicked.connect(self.delete_selected_sound_profile)
        hl_sp2.addWidget(self.inp_new_sound_profile, 1)
        hl_sp2.addWidget(btn_save_sp)
        hl_sp2.addWidget(btn_del_sp)
        vl_sp.addLayout(hl_sp2)
        left_vl.addWidget(grp_snd_prof)

        # --- 2. PEDALBOARD EFEKT (FX) PROFİL YÖNETİCİSİ ---
        grp_fx_prof = QGroupBox("🎛️ Pedalboard Efekt (FX) Profilleri (Ortak)")
        vl_fxp = QVBoxLayout(grp_fx_prof)
        hl_fxp1 = QHBoxLayout()
        hl_fxp1.addWidget(QLabel("FX Profili:"))
        self.cmb_fx_profile = QComboBox()
        self.cmb_fx_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_fx_profile.addItems(self.scan_fx_profiles())
        saved_fxp = self.global_settings.get("active_fx_profile", "Varsayılan")
        if self.cmb_fx_profile.findText(saved_fxp) >= 0:
            self.cmb_fx_profile.setCurrentText(saved_fxp)
        self.cmb_fx_profile.currentTextChanged.connect(self.on_fx_profile_changed)
        hl_fxp1.addWidget(self.cmb_fx_profile, 1)
        vl_fxp.addLayout(hl_fxp1)

        hl_fxp2 = QHBoxLayout()
        self.inp_new_fx_profile = QLineEdit()
        self.inp_new_fx_profile.setPlaceholderText("Yeni efekt profili adı...")
        self.inp_new_fx_profile.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_new_fx_profile.returnPressed.connect(self.save_new_fx_profile)
        btn_save_fxp = QPushButton("💾 Kaydet")
        btn_save_fxp.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_save_fxp.setStyleSheet("background-color: #0077b6; color: white; font-weight: bold;")
        btn_save_fxp.clicked.connect(self.save_new_fx_profile)
        btn_del_fxp = QPushButton("🗑️ Sil")
        btn_del_fxp.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_fxp.clicked.connect(self.delete_selected_fx_profile)
        hl_fxp2.addWidget(self.inp_new_fx_profile, 1)
        hl_fxp2.addWidget(btn_save_fxp)
        hl_fxp2.addWidget(btn_del_fxp)
        vl_fxp.addLayout(hl_fxp2)

        btn_reset_fx = QPushButton("🔄 Tüm Pedalboard Efektlerini Sıfırla")
        btn_reset_fx.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_reset_fx.clicked.connect(self.reset_fx_params)
        vl_fxp.addWidget(btn_reset_fx)
        left_vl.addWidget(grp_fx_prof)

        # Toplu Ekstrem Mod Kontrol Kutusu
        grp_ext_all = QGroupBox("🔥 Ekstrem Deneysel Mod & Sıfırlama")
        vl_ext = QVBoxLayout(grp_ext_all)


        self.btn_unleash_all = QPushButton("🔥 TÜM SINIRLARI KALDIR: EKSTREM MOD (AÇ / KAPAT)")
        self.btn_unleash_all.setCheckable(True)
        self.btn_unleash_all.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_unleash_all.setStyleSheet(
            "QPushButton { background-color: #3d2817; color: #ffb703; font-weight: bold; padding: 8px; border: 1px solid #fb8500; } "
            "QPushButton:checked { background-color: #d62828; color: #ffffff; border: 2px solid #fcbf49; }"
        )
        self.btn_unleash_all.toggled.connect(self.toggle_all_extreme_sliders)
        vl_ext.addWidget(self.btn_unleash_all)

        btn_reset_synth = QPushButton("🔄 Tüm Fiziksel ve Mekanik Ayarları Sıfırla")
        btn_reset_synth.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_reset_synth.clicked.connect(self.reset_synth_params)
        vl_ext.addWidget(btn_reset_synth)

        left_vl.addWidget(grp_ext_all)
        left_vl.addStretch()
        left_scroll.setWidget(left_w)

        # SAĞ PANEL: ALT SEKMELER (1. Fiziksel Piyano Tasarımı | 2. Pedalboard Stüdyo Efektleri)
        right_subtabs = QTabWidget()
        right_subtabs.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        # --- ALT SEKME 1: FİZİKSEL PİYANO VE MEKANİK TASARIM ---
        phys_scroll = QScrollArea()
        phys_scroll.setWidgetResizable(True)
        phys_scroll.setFrameShape(QFrame.Shape.NoFrame)
        right_w = QWidget()
        right_w.setMinimumWidth(440)
        right_vl = QVBoxLayout(right_w)

        grp_tone = QGroupBox("1. Tel, Gövde ve Tını (Timbre) Şekillendirici (Eksiye Çekilebilir)")
        fl_tone = QFormLayout(grp_tone)
        grp_env = QGroupBox("2. Zarf ve Yankı (Fiziksel Motor)")
        fl_env = QFormLayout(grp_env)
        grp_mech = QGroupBox("3. Akustik Sahne Genişliği, Perspektif & Mekanik Tasarım")
        fl_mech = QFormLayout(grp_mech)

        self.synth_sliders = {}

        def add_param_slider(form_layout, key, title, norm_min, norm_max, ext_min, ext_max, unit, realtime_only=False):
            def_val = DEFAULT_ACOUSTIC_PARAMS.get(key, 50)
            val = self.global_settings["synth_acoustic_params"].get(key, def_val)
            is_initially_ext = (val < norm_min or val > norm_max)
            curr_min = ext_min if is_initially_ext else norm_min
            curr_max = ext_max if is_initially_ext else norm_max

            hl = QHBoxLayout()
            hl.setSpacing(4)
            sld = QSlider(Qt.Orientation.Horizontal)
            sld.setRange(curr_min, curr_max)
            sld.setValue(int(np.clip(val, curr_min, curr_max)))
            sld.setFocusPolicy(Qt.FocusPolicy.NoFocus)

            lbl_val = QLabel(f"{sld.value()} {unit}")
            lbl_val.setMinimumWidth(72)
            lbl_val.setStyleSheet("color: #ffd166; font-weight: bold;")

            btn_ext = QPushButton("🔥")
            btn_ext.setCheckable(True)
            btn_ext.setChecked(is_initially_ext)
            btn_ext.setFixedWidth(34)
            btn_ext.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn_ext.setToolTip(f"Ekstrem Sınırları Aç! (Normal: [{norm_min}, {norm_max}]{unit} -> Ekstrem: [{ext_min}, {ext_max}]{unit})")
            btn_ext.setStyleSheet(
                "QPushButton { background-color: #282832; border: 1px solid #454555; padding: 2px; } "
                "QPushButton:checked { background-color: #d62828; color: #fff; border: 1px solid #fcbf49; font-weight: bold; }"
            )

            sld.setProperty("default_val", def_val)
            sld.setProperty("norm_min", norm_min)
            sld.setProperty("norm_max", norm_max)
            sld.setProperty("ext_button", btn_ext)
            sld.setToolTip(f"💡 Çift Tıkla: Varsayılana Dön ({def_val} {unit})")

            lbl_val.setProperty("linked_control", sld)
            lbl_val.setToolTip(f"💡 Çift Tıkla: Varsayılana Dön ({def_val} {unit})")

            def on_change(v, k=key, l=lbl_val, u=unit, rt=realtime_only):
                l.setText(f"{v} {u}")
                self.global_settings["synth_acoustic_params"][k] = v
                if rt:
                    self.custom_driver.acoustic_params[k] = v
                    if k in ("stereo_width", "stereo_perspective", "bass_mono_focus", "pan_curve_tilt", "mech_stereo_link"):
                        self.custom_driver.refresh_active_voices_stereo_pan()
                    if k == "reverb_room":
                        self.custom_driver.update_params({"reverb_room": v})
                    self.save_global_settings()
                else:
                    self.synth_debounce_timer.start(120)

            def on_toggle_ext(checked, s=sld, nmin=norm_min, nmax=norm_max, emin=ext_min, emax=ext_max):
                new_min = emin if checked else nmin
                new_max = emax if checked else nmax
                if not checked:
                    if s.value() > nmax:
                        s.setValue(nmax)
                    elif s.value() < nmin:
                        s.setValue(nmin)
                s.setRange(new_min, new_max)

            sld.valueChanged.connect(on_change)
            btn_ext.toggled.connect(on_toggle_ext)

            lbl_title = QLabel(title)
            lbl_title.setProperty("linked_control", sld)
            lbl_title.setToolTip(f"💡 Çift Tıkla: Varsayılana Dön ({def_val} {unit})")

            hl.addWidget(sld, 1)
            hl.addWidget(lbl_val)
            hl.addWidget(btn_ext)
            form_layout.addRow(lbl_title, hl)
            self.synth_sliders[key] = (sld, lbl_val, unit, btn_ext, norm_min, norm_max, ext_min, ext_max)

        add_param_slider(fl_tone, "sub_bass_boost", "Derin Bas Gücü:", -200, 300, -1500, 2500, "%")
        add_param_slider(fl_tone, "low_mid_warmth", "Orta Frekans Sıcaklığı:", -200, 300, -1500, 2500, "%")
        add_param_slider(fl_tone, "brightness", "Tel Parlaklığı:", -200, 300, -1500, 2500, "%")
        add_param_slider(fl_tone, "high_treble_boost", "Tiz Çınlaması & Gücü:", -200, 300, -1500, 2500, "%")
        add_param_slider(fl_tone, "timbre_tilt", "Harmonik Tını Eğimi (Koyu <-> Cam):", -200, 200, -1000, 1000, "%")
        add_param_slider(fl_tone, "strike_position", "Çekiç Vuruş Noktası (Metalik <-> Oyuk):", -150, 200, -500, 800, "%")
        add_param_slider(fl_tone, "even_harmonics", "Çift/Tek Harmonik (Oyuk <-> Sıcak):", -200, 200, -1000, 1000, "%")
        add_param_slider(fl_tone, "treble_bell_body", "Tiz Çan / Kristal Gövde Kalınlığı:", -200, 300, -1500, 3000, "%")
        add_param_slider(fl_tone, "hammer_click", "88-Tuş Çekiç & Köprü Tokmağı:", -200, 350, -2500, 4000, "%")
        add_param_slider(fl_tone, "detune_width", "Uyumsuzluk & Koro Genişliği:", -150, 250, -1000, 2500, "%")

        add_param_slider(fl_env, "attack_ms", "Atak Hızı (-Punch / +Yumuşak):", -100, 200, -500, 3000, "ms")
        add_param_slider(fl_env, "sustain_decay", "Uzama Süresi (T60):", -90, 300, -200, 3000, "%", realtime_only=True)
        add_param_slider(fl_env, "release_ms", "Bırakma Sönümü:", 10, 4000, 5, 30000, "ms", realtime_only=True)
        add_param_slider(fl_env, "master_gain", "Genel Ses Seviyesi:", 0, 300, 0, 2500, "%", realtime_only=True)

        hl_persp = QHBoxLayout()
        hl_persp.setSpacing(6)
        self.cmb_stereo_perspective = QComboBox()
        self.cmb_stereo_perspective.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_stereo_perspective.addItems([
            "🎹 Piyanist Perspektifi (Baslar Soldan ↔ Tizler Sağdan)",
            "🎟️ İzleyici Perspektifi (Baslar Sağdan ↔ Tizler Soldan)"
        ])
        saved_persp = int(self.global_settings["synth_acoustic_params"].get("stereo_perspective", 0))
        self.cmb_stereo_perspective.setCurrentIndex(1 if saved_persp == 1 else 0)
        self.cmb_stereo_perspective.setProperty("default_val", 0)
        self.cmb_stereo_perspective.setToolTip("💡 Çift Tıkla: Piyanist Perspektifine Dön")
        self.cmb_stereo_perspective.currentIndexChanged.connect(self._on_stereo_perspective_changed)
        hl_persp.addWidget(self.cmb_stereo_perspective, 1)

        btn_test_stage = QPushButton("🔊 Sahneyi Test Et (Bas ➔ Tiz)")
        btn_test_stage.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_test_stage.setStyleSheet("background-color: #3a506b; color: white; font-weight: bold;")
        btn_test_stage.setToolTip("Sol/Sağ sahne yerleşimini duymak için Bas (A1) -> Orta (C4) -> Tiz (C7) sırasıyla çalar")
        btn_test_stage.clicked.connect(self.test_stereo_stage_sweep)
        hl_persp.addWidget(btn_test_stage)

        lbl_persp_title = QLabel("Dinleme Perspektifi (Sahne Yönü):")
        lbl_persp_title.setProperty("linked_control", self.cmb_stereo_perspective)
        fl_mech.addRow(lbl_persp_title, hl_persp)

        add_param_slider(fl_mech, "stereo_width", "↔️ Sahne Genişliği (Bas ↔ Tiz Açılımı):", 0, 100, 0, 150, "%", realtime_only=True)
        add_param_slider(fl_mech, "bass_mono_focus", "🔊 Alt Bas Merkez Odaklama (Sub-Focus):", 0, 100, 0, 100, "%", realtime_only=True)
        add_param_slider(fl_mech, "pan_curve_tilt", "🪑 Sahne Ekseni (Sol ↔ Sağ Koltuk):", -50, 50, -100, 100, "%", realtime_only=True)
        add_param_slider(fl_mech, "mech_stereo_link", "🔨 Mekanik & Pedal Stereo Takibi:", 0, 100, 0, 150, "%", realtime_only=True)
        add_param_slider(fl_mech, "mech_key_down", "Tuş Basma (Keybed & İtici):", 0, 300, -1000, 4000, "%", realtime_only=True)
        add_param_slider(fl_mech, "mech_key_up", "Tuş Bırakma (Backrail):", 0, 300, -1000, 4000, "%", realtime_only=True)
        add_param_slider(fl_mech, "mech_damper", "Damper Keçe Kapanışı:", 0, 300, -1000, 4000, "%", realtime_only=True)
        add_param_slider(fl_mech, "mech_pedal", "Sustain Pedal Mekanizması:", 0, 300, -1000, 4000, "%", realtime_only=True)
        add_param_slider(fl_mech, "mech_unacorda", "Una Corda Kaydırma Sesi:", 0, 300, -1000, 4000, "%", realtime_only=True)
        add_param_slider(fl_mech, "mech_sostenuto", "Sostenuto Mandal Sesi:", 0, 300, -1000, 4000, "%", realtime_only=True)

        # Fiziksel Sahne 2B XY Pad'i (Genişlik & Koltuk Ekseni)
        self.stage_xy_pad = InteractiveXYPadWidget(
            self.global_settings["synth_acoustic_params"],
            "pan_curve_tilt", "stereo_width", (-50, 50), (0, 100),
            "🪑 2B Akustik Sahne & Perspektif Pad'i", "Eksen", "Genişlik",
            DEFAULT_ACOUSTIC_PARAMS, QColor(255, 209, 102)
        )
        def _on_stage_xy(k, v):
            if k in self.synth_sliders:
                self.synth_sliders[k][0].setValue(v)
        self.stage_xy_pad.params_changed.connect(_on_stage_xy)
        fl_mech.addRow(self.stage_xy_pad)

        right_vl.addWidget(grp_tone)
        right_vl.addWidget(grp_env)
        right_vl.addWidget(grp_mech)
        right_vl.addStretch()
        phys_scroll.setWidget(right_w)

        # --- ALT SEKME 2: DETAYLI SPOTIFY PEDALBOARD STÜDYO EFEKTLERİ EKRANI ---
        fx_scroll = QScrollArea()
        fx_scroll.setWidgetResizable(True)
        fx_scroll.setFrameShape(QFrame.Shape.NoFrame)
        fx_w = QWidget()
        fx_w.setMinimumWidth(440)
        fx_vl = QVBoxLayout(fx_w)

        self.fx_sliders = {}
        self.fx_checkboxes = {}
        fx_params_dict = self.global_settings.setdefault("pedalboard_fx_params", DEFAULT_PEDALBOARD_FX_PARAMS.copy())

        def add_fx_checkbox(parent_layout, key, title):
            def_v = int(DEFAULT_PEDALBOARD_FX_PARAMS.get(key, 1))
            curr_v = int(fx_params_dict.get(key, def_v))
            chk = QCheckBox(title)
            chk.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            chk.setChecked(bool(curr_v))
            chk.setProperty("default_val", bool(def_v))
            chk.setStyleSheet("color: #06d6a0; font-weight: bold;")
            def on_chk(checked, k=key):
                self.global_settings["pedalboard_fx_params"][k] = 1 if checked else 0
                self._commit_fx_params_to_engine()
            chk.toggled.connect(on_chk)
            parent_layout.addWidget(chk)
            self.fx_checkboxes[key] = chk
            return chk

        def add_fx_slider(form_layout, key, title, min_v, max_v, unit, scale=1.0):
            def_val = int(DEFAULT_PEDALBOARD_FX_PARAMS.get(key, 0))
            val = int(fx_params_dict.get(key, def_val))
            hl = QHBoxLayout()
            hl.setSpacing(6)
            sld = QSlider(Qt.Orientation.Horizontal)
            sld.setRange(min_v, max_v)
            sld.setValue(int(np.clip(val, min_v, max_v)))
            sld.setFocusPolicy(Qt.FocusPolicy.NoFocus)

            lbl_val = QLabel(self._format_fx_val(sld.value(), scale, unit))
            lbl_val.setMinimumWidth(82)
            lbl_val.setStyleSheet("color: #48cae4; font-weight: bold;")

            sld.setProperty("default_val", def_val)
            sld.setProperty("norm_min", min_v)
            sld.setProperty("norm_max", max_v)
            lbl_val.setProperty("linked_control", sld)

            def on_fx_slide(v, k=key, l=lbl_val, u=unit, sc=scale):
                l.setText(self._format_fx_val(v, sc, u))
                self.global_settings["pedalboard_fx_params"][k] = int(v)
                self._commit_fx_params_to_engine()

            sld.valueChanged.connect(on_fx_slide)
            lbl_title = QLabel(title)
            lbl_title.setProperty("linked_control", sld)
            hl.addWidget(sld, 1)
            hl.addWidget(lbl_val)
            form_layout.addRow(lbl_title, hl)
            self.fx_sliders[key] = (sld, lbl_val, unit, scale)

        # Pedalboard Sekmesinin En Üstüne İnteraktif Grafik Kokpitini Ekle:
        grp_fx_graphs = QGroupBox("📊 İnteraktif Grafiksel Efekt Yönetimi (Sürükle: Ayarla | Sağ Tık: Sıfırla)")
        vl_fxg = QVBoxLayout(grp_fx_graphs)
        self.eq_graph_widget = InteractiveEQGraphWidget(fx_params_dict)
        vl_fxg.addWidget(self.eq_graph_widget)

        hl_sub_graphs = QHBoxLayout()
        self.comp_graph_widget = InteractiveCompressorGraphWidget(fx_params_dict)
        self.reverb_xy_pad = InteractiveXYPadWidget(
            fx_params_dict, "reverb_room_size", "reverb_wet_level", (0, 100), (0, 100),
            "🏛️ Reverb (Salon / Wet)", "Salon", "Wet %",
            DEFAULT_PEDALBOARD_FX_PARAMS, QColor(72, 202, 228)
        )
        self.delay_xy_pad = InteractiveXYPadWidget(
            fx_params_dict, "delay_seconds_ms", "delay_mix", (20, 2000), (0, 100),
            "🌊 Eko (Süre / Mix)", "ms", "Mix %",
            DEFAULT_PEDALBOARD_FX_PARAMS, QColor(155, 93, 229)
        )
        hl_sub_graphs.addWidget(self.comp_graph_widget, 1)
        hl_sub_graphs.addWidget(self.reverb_xy_pad, 1)
        hl_sub_graphs.addWidget(self.delay_xy_pad, 1)
        vl_fxg.addLayout(hl_sub_graphs)

        def _sync_fx_graph_to_slider(k, v):
            if k in self.fx_sliders:
                self.fx_sliders[k][0].setValue(v)

        self.eq_graph_widget.params_changed.connect(_sync_fx_graph_to_slider)
        self.comp_graph_widget.params_changed.connect(_sync_fx_graph_to_slider)
        self.reverb_xy_pad.params_changed.connect(_sync_fx_graph_to_slider)
        self.delay_xy_pad.params_changed.connect(_sync_fx_graph_to_slider)

        hl_graphs_ctrl = QHBoxLayout()
        btn_reset_graphs = QPushButton("🔄 Efekt Grafikleri & Tablolarını Varsayılana Sıfırla")
        btn_reset_graphs.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_reset_graphs.setStyleSheet("background-color: #2b2b36; color: #ffb703; font-weight: bold; padding: 6px;")
        btn_reset_graphs.clicked.connect(self.reset_fx_params)
        hl_graphs_ctrl.addStretch()
        hl_graphs_ctrl.addWidget(btn_reset_graphs)
        vl_fxg.addLayout(hl_graphs_ctrl)

        fx_vl.addWidget(grp_fx_graphs)

        # Master FX Bypass Kutusu
        grp_fx_master = QGroupBox("⚡ Spotify Pedalboard Master Efekt Zinciri (Fiziksel Piyano + SFZ Ortak)")
        vl_fxm = QVBoxLayout(grp_fx_master)
        add_fx_checkbox(vl_fxm, "fx_master_enable", "✅ Pedalboard Stüdyo Efekt Zincirini Aktif Et (Master Bypass)")
        fx_vl.addWidget(grp_fx_master)

        # 1. 6-Bant Parametrik EQ
        grp_fx_eq = QGroupBox("🎚️ 1. 6-Bant Parametrik Stüdyo EQ & Kesim Filtreleri")
        vl_fxeq = QVBoxLayout(grp_fx_eq)
        add_fx_checkbox(vl_fxeq, "eq_enable", "Parametrik EQ Modülünü Aktif Et")
        fl_fxeq = QFormLayout()
        add_fx_slider(fl_fxeq, "eq_hpf_hz", "Alt Kesim (High-Pass Filter):", 15, 400, "Hz")
        add_fx_slider(fl_fxeq, "eq_low_shelf_db", "Bas Rafı Kazancı (Low Shelf):", -180, 180, "dB", scale=10.0)
        add_fx_slider(fl_fxeq, "eq_low_shelf_hz", "Bas Rafı Frekansı:", 40, 350, "Hz")
        add_fx_slider(fl_fxeq, "eq_low_mid_db", "Alt-Orta Gövde (Low-Mid Peak):", -180, 180, "dB", scale=10.0)
        add_fx_slider(fl_fxeq, "eq_low_mid_hz", "Alt-Orta Merkez Frekansı:", 150, 1000, "Hz")
        add_fx_slider(fl_fxeq, "eq_high_mid_db", "Üst-Orta Netlik (High-Mid Peak):", -180, 180, "dB", scale=10.0)
        add_fx_slider(fl_fxeq, "eq_high_mid_hz", "Üst-Orta Merkez Frekansı:", 900, 6000, "Hz")
        add_fx_slider(fl_fxeq, "eq_high_shelf_db", "Tiz Hava Rafı (High Shelf):", -180, 180, "dB", scale=10.0)
        add_fx_slider(fl_fxeq, "eq_high_shelf_hz", "Tiz Hava Frekansı:", 3000, 15000, "Hz")
        add_fx_slider(fl_fxeq, "eq_lpf_hz", "Üst Kesim (Low-Pass Filter):", 2500, 20000, "Hz")
        vl_fxeq.addLayout(fl_fxeq)
        fx_vl.addWidget(grp_fx_eq)

        # 2. Dinamik Kompresör & Harmonik Tube Drive
        grp_fx_comp = QGroupBox("🗜️ 2. Stüdyo Kompresörü & Harmonik Tube Saturation")
        vl_fxcomp = QVBoxLayout(grp_fx_comp)
        add_fx_checkbox(vl_fxcomp, "comp_enable", "Stüdyo Kompresörünü Aktif Et")
        fl_fxcomp = QFormLayout()
        add_fx_slider(fl_fxcomp, "comp_threshold_db", "Kompresör Eşiği (Threshold):", -55, 0, "dB")
        add_fx_slider(fl_fxcomp, "comp_ratio", "Sıkıştırma Oranı (Ratio):", 10, 150, ":1", scale=10.0)
        add_fx_slider(fl_fxcomp, "comp_attack_ms", "Kompresör Atak Süresi:", 1, 200, "ms")
        add_fx_slider(fl_fxcomp, "comp_release_ms", "Kompresör Bırakma Süresi:", 20, 1000, "ms")
        vl_fxcomp.addLayout(fl_fxcomp)

        add_fx_checkbox(vl_fxcomp, "drive_enable", "🔥 Paralel Harmonik Sıcaklık (Tube Overdrive) Aktif Et")
        fl_fxdrv = QFormLayout()
        add_fx_slider(fl_fxdrv, "drive_db", "Harmonik Sürüş Kazancı (Drive):", 0, 300, "dB", scale=10.0)
        add_fx_slider(fl_fxdrv, "drive_mix", "Harmonik Sıcaklık Karışımı (Mix):", 0, 100, "%")
        vl_fxcomp.addLayout(fl_fxdrv)
        fx_vl.addWidget(grp_fx_comp)

        # 3. Stereo Modülasyon (Chorus & Phaser) ve Eko (Delay)
        grp_fx_mod = QGroupBox("🌊 3. Stereo Chorus, Phaser & Eko (Delay)")
        vl_fxmod = QVBoxLayout(grp_fx_mod)
        add_fx_checkbox(vl_fxmod, "chorus_enable", "Stereo Koro (Chorus) Modülünü Aktif Et")
        fl_fxch = QFormLayout()
        add_fx_slider(fl_fxch, "chorus_rate_hz", "Chorus Hızı (Rate):", 10, 600, "Hz", scale=100.0)
        add_fx_slider(fl_fxch, "chorus_depth", "Chorus Derinliği (Depth):", 0, 100, "%")
        add_fx_slider(fl_fxch, "chorus_centre_delay_ms", "Chorus Merkez Gecikmesi:", 1, 25, "ms")
        add_fx_slider(fl_fxch, "chorus_feedback", "Chorus Geri Besleme (Feedback):", -80, 80, "%")
        add_fx_slider(fl_fxch, "chorus_mix", "Chorus Karışım Oranı (Mix):", 0, 100, "%")
        vl_fxmod.addLayout(fl_fxch)

        add_fx_checkbox(vl_fxmod, "phaser_enable", "Stereo Phaser Modülünü Aktif Et")
        fl_fxph = QFormLayout()
        add_fx_slider(fl_fxph, "phaser_rate_hz", "Phaser Hızı (Rate):", 10, 600, "Hz", scale=100.0)
        add_fx_slider(fl_fxph, "phaser_depth", "Phaser Derinliği (Depth):", 0, 100, "%")
        add_fx_slider(fl_fxph, "phaser_centre_hz", "Phaser Merkez Frekansı:", 200, 6000, "Hz")
        add_fx_slider(fl_fxph, "phaser_feedback", "Phaser Geri Besleme:", -80, 80, "%")
        add_fx_slider(fl_fxph, "phaser_mix", "Phaser Karışım Oranı (Mix):", 0, 100, "%")
        vl_fxmod.addLayout(fl_fxph)

        add_fx_checkbox(vl_fxmod, "delay_enable", "Stereo Eko (Delay) Modülünü Aktif Et")
        fl_fxdl = QFormLayout()
        add_fx_slider(fl_fxdl, "delay_seconds_ms", "Eko Gecikme Süresi (Delay Time):", 20, 2000, "ms")
        add_fx_slider(fl_fxdl, "delay_feedback", "Eko Tekrarlama (Feedback):", 0, 92, "%")
        add_fx_slider(fl_fxdl, "delay_mix", "Eko Karışım Oranı (Wet Mix):", 0, 100, "%")
        vl_fxmod.addLayout(fl_fxdl)
        fx_vl.addWidget(grp_fx_mod)

        # 4. Pedalboard Akustik Salon Yankısı (Reverb)
        grp_fx_rev = QGroupBox("🏛️ 4. Pedalboard Akustik Salon Yankısı (Reverb)")
        vl_fxrev = QVBoxLayout(grp_fx_rev)
        add_fx_checkbox(vl_fxrev, "reverb_enable", "Pedalboard Stüdyo Reverb Modülünü Aktif Et")
        add_fx_checkbox(vl_fxrev, "reverb_freeze", "❄️ Sonsuz Yankı Dondurma (Freeze Mode)")
        fl_fxrev = QFormLayout()
        add_fx_slider(fl_fxrev, "reverb_room_size", "Salon Büyüklüğü (Room Size):", 0, 100, "%")
        add_fx_slider(fl_fxrev, "reverb_damping", "Yüksek Frekans Sönümleme (Damping):", 0, 100, "%")
        add_fx_slider(fl_fxrev, "reverb_wet_level", "Yankı Seviyesi (Wet Level):", 0, 100, "%")
        add_fx_slider(fl_fxrev, "reverb_dry_level", "Ham Ses Seviyesi (Dry Level):", 0, 100, "%")
        add_fx_slider(fl_fxrev, "reverb_width", "Stereo Genişlik (Width):", 0, 100, "%")
        vl_fxrev.addLayout(fl_fxrev)
        fx_vl.addWidget(grp_fx_rev)

        # 5. Master Çıkış Kazancı, Soft Clipper ve Limiter
        grp_fx_lim = QGroupBox("🛡️ 5. Master Çıkış, Soft Clipper & Tuğla Duvar Limiter")
        vl_fxlim = QVBoxLayout(grp_fx_lim)
        add_fx_checkbox(vl_fxlim, "clip_enable", "Yumuşak Tepe Kırpıcı (Soft Clipper) Aktif Et")
        add_fx_checkbox(vl_fxlim, "limiter_enable", "Master Limiter Aktif Et")
        fl_fxlim = QFormLayout()
        add_fx_slider(fl_fxlim, "fx_output_gain_db", "FX Çıkış Kazancı (Makeup Gain):", -240, 180, "dB", scale=10.0)
        add_fx_slider(fl_fxlim, "clip_threshold_db", "Soft Clipper Eşiği:", -150, 0, "dB", scale=10.0)
        add_fx_slider(fl_fxlim, "limiter_threshold_db", "Master Limiter Tavanı (Ceiling):", -180, 0, "dB", scale=10.0)
        add_fx_slider(fl_fxlim, "limiter_release_ms", "Master Limiter Bırakma Süresi:", 10, 500, "ms")
        vl_fxlim.addLayout(fl_fxlim)
        fx_vl.addWidget(grp_fx_lim)

        fx_vl.addStretch()
        fx_scroll.setWidget(fx_w)

        right_subtabs.addTab(phys_scroll, "🎹 1. Fiziksel Piyano & Mekanik Tasarım")
        right_subtabs.addTab(fx_scroll, "🎛️ 2. Pedalboard Stüdyo Efektleri (Ortak DSP)")

        eng_splitter.addWidget(left_scroll)
        eng_splitter.addWidget(right_subtabs)
        eng_splitter.setStretchFactor(0, 1)
        eng_splitter.setStretchFactor(1, 2)
        tab_layout.addWidget(eng_splitter)

        self.tabs.addTab(tab, "🎹 Ses Motoru & Efekt Stüdyosu")

    def toggle_all_extreme_sliders(self, checked: bool):
        for k, item in self.synth_sliders.items():
            sld, lbl, unit, btn_ext, norm_min, norm_max, ext_min, ext_max = item
            btn_ext.setChecked(checked)
        self.clear_all_focus()

    def _commit_synth_params_to_engine(self):
        self.custom_driver.update_params(self.global_settings["synth_acoustic_params"])
        self.save_global_settings()

    def reset_synth_params(self):
        if hasattr(self, "btn_unleash_all"):
            self.btn_unleash_all.blockSignals(True)
            self.btn_unleash_all.setChecked(False)
            self.btn_unleash_all.blockSignals(False)
        if hasattr(self, "cmb_sound_profile"):
            self.cmb_sound_profile.blockSignals(True)
            self.cmb_sound_profile.setCurrentText("Varsayılan")
            self.cmb_sound_profile.blockSignals(False)
        self.global_settings["active_sound_profile"] = "Varsayılan"
        self.global_settings["synth_acoustic_params"] = DEFAULT_ACOUSTIC_PARAMS.copy()
        self._apply_sound_dict_to_sliders(DEFAULT_ACOUSTIC_PARAMS)
        self._commit_synth_params_to_engine()
        self.clear_all_focus()

    # --- ŞİDDET (VELOCITY) VE PROFİL ATAMALARI SEKMESİ ---
    def setup_tab_profile_velocity(self):
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(4, 4, 4, 4)

        vel_splitter = QSplitter(Qt.Orientation.Horizontal)
        vel_splitter.setChildrenCollapsible(False)

        grp_pc_vel = QGroupBox("1. PC Klavye Sabit Şiddet Ataması")
        grp_pc_vel.setMinimumWidth(210)
        vl_pc = QVBoxLayout(grp_pc_vel)
        self.tbl_pc_vel = QTableWidget(0, 3)
        self.tbl_pc_vel.setHorizontalHeaderLabels(["Başlangıç/Tekil", "Bitiş (Boş=Tek)", "Şiddet (1-127)"])
        self.tbl_pc_vel.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_pc_vel.itemChanged.connect(self.on_tbl_pc_vel_edited)
        vl_pc.addWidget(self.tbl_pc_vel)

        hl_pc_add = QHBoxLayout()
        self.inp_pc_vel_start = QLineEdit()
        self.inp_pc_vel_start.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_pc_vel_start.setPlaceholderText("Başlangıç (C4)")

        self.inp_pc_vel_end = QLineEdit()
        self.inp_pc_vel_end.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_pc_vel_end.setPlaceholderText("Bitiş (Boş=Tek)")

        self.spn_pc_vel_val = QSpinBox()
        self.spn_pc_vel_val.setRange(1, 127)
        self.spn_pc_vel_val.setValue(100)
        self.spn_pc_vel_val.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        btn_add_pc_vel = QPushButton("Ekle")
        btn_add_pc_vel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_add_pc_vel.clicked.connect(self.add_pc_velocity_rule)

        btn_del_pc_vel = QPushButton("Sil")
        btn_del_pc_vel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_pc_vel.clicked.connect(self.del_pc_velocity_rule)

        hl_pc_add.addWidget(self.inp_pc_vel_start)
        hl_pc_add.addWidget(self.inp_pc_vel_end)
        hl_pc_add.addWidget(self.spn_pc_vel_val)
        hl_pc_add.addWidget(btn_add_pc_vel)
        hl_pc_add.addWidget(btn_del_pc_vel)
        vl_pc.addLayout(hl_pc_add)

        grp_midi_off = QGroupBox("2. MIDI Cihazı Ek Şiddet (+/-) Ataması")
        grp_midi_off.setMinimumWidth(210)
        vl_mo = QVBoxLayout(grp_midi_off)
        self.tbl_midi_offsets = QTableWidget(0, 3)
        self.tbl_midi_offsets.setHorizontalHeaderLabels(["Başlangıç/Tekil", "Bitiş (Boş=Tek)", "Ek Şiddet (+/-)"])
        self.tbl_midi_offsets.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_midi_offsets.itemChanged.connect(self.on_tbl_midi_offsets_edited)
        vl_mo.addWidget(self.tbl_midi_offsets)

        hl_mo_add = QHBoxLayout()
        self.inp_midi_vel_start = QLineEdit()
        self.inp_midi_vel_start.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_midi_vel_start.setPlaceholderText("Başlangıç (C4)")

        self.inp_midi_vel_end = QLineEdit()
        self.inp_midi_vel_end.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_midi_vel_end.setPlaceholderText("Bitiş (Boş=Tek)")

        self.spn_midi_offset = QSpinBox()
        self.spn_midi_offset.setRange(-127, 127)
        self.spn_midi_offset.setValue(0)
        self.spn_midi_offset.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

        btn_add_offset = QPushButton("Ekle")
        btn_add_offset.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_add_offset.clicked.connect(self.add_midi_offset_rule)

        btn_del_offset = QPushButton("Sil")
        btn_del_offset.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_offset.clicked.connect(self.del_midi_offset_rule)

        hl_mo_add.addWidget(self.inp_midi_vel_start)
        hl_mo_add.addWidget(self.inp_midi_vel_end)
        hl_mo_add.addWidget(self.spn_midi_offset)
        hl_mo_add.addWidget(btn_add_offset)
        hl_mo_add.addWidget(btn_del_offset)
        vl_mo.addLayout(hl_mo_add)

        grp_custom_map = QGroupBox("3. Profile Özel Tuş / Akor Ataması")
        grp_custom_map.setMinimumWidth(210)
        vl_cm = QVBoxLayout(grp_custom_map)
        self.tbl_custom_map = QTableWidget(0, 2)
        self.tbl_custom_map.setHorizontalHeaderLabels(["Klavye Tuşu", "Notalar (SPN - Virgülle)"])
        self.tbl_custom_map.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_custom_map.itemChanged.connect(self.on_tbl_custom_map_edited)
        vl_cm.addWidget(self.tbl_custom_map)

        hl_cm_add = QHBoxLayout()
        self.btn_pick_custom_key = QPushButton("Tuş Seç")
        self.btn_pick_custom_key.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_pick_custom_key.clicked.connect(self.pick_key_for_custom_map)
        self.inp_custom_spn = QLineEdit()
        self.inp_custom_spn.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_custom_spn.setPlaceholderText("Örn: C4, E4, G4")
        self.inp_custom_spn.returnPressed.connect(self.add_custom_key_map)
        btn_add_cm = QPushButton("Ekle")
        btn_add_cm.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_add_cm.clicked.connect(self.add_custom_key_map)
        btn_del_cm = QPushButton("Sil")
        btn_del_cm.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_cm.clicked.connect(self.del_custom_key_map)
        hl_cm_add.addWidget(self.btn_pick_custom_key)
        hl_cm_add.addWidget(self.inp_custom_spn)
        hl_cm_add.addWidget(btn_add_cm)
        hl_cm_add.addWidget(btn_del_cm)
        vl_cm.addLayout(hl_cm_add)

        vel_splitter.addWidget(grp_pc_vel)
        vel_splitter.addWidget(grp_midi_off)
        vel_splitter.addWidget(grp_custom_map)
        vel_splitter.setStretchFactor(0, 1)
        vel_splitter.setStretchFactor(1, 1)
        vel_splitter.setStretchFactor(2, 1)
        tab_layout.addWidget(vel_splitter)

        self.tabs.addTab(tab, "Şiddet (Velocity) & Profil Atamaları")

    def setup_tab_midi_calibration(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        layout.setContentsMargins(6, 6, 6, 6)

        hl_prof = QHBoxLayout()
        hl_prof.addWidget(QLabel("Kalibrasyon Profili:"))
        self.cmb_calib_profile = QComboBox()
        self.cmb_calib_profile.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.cmb_calib_profile.addItems(self.calib_profiles)
        self.cmb_calib_profile.setCurrentText(self.current_calib_profile_name)
        self.cmb_calib_profile.currentTextChanged.connect(self.on_calib_profile_changed)
        hl_prof.addWidget(self.cmb_calib_profile)
        self.inp_new_calib_profile = QLineEdit()
        self.inp_new_calib_profile.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_new_calib_profile.setPlaceholderText("Yeni kalibrasyon adı...")
        hl_prof.addWidget(self.inp_new_calib_profile)
        btn_save_calib_prof = QPushButton("Farklı Kaydet")
        btn_save_calib_prof.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_save_calib_prof.clicked.connect(self.save_new_calib_profile)
        hl_prof.addWidget(btn_save_calib_prof)
        btn_del_calib_prof = QPushButton("Sil")
        btn_del_calib_prof.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_calib_prof.clicked.connect(self.delete_calib_profile)
        hl_prof.addWidget(btn_del_calib_prof)
        layout.addLayout(hl_prof)

        hl_dev = QHBoxLayout()
        self.cmb_midi_in = QComboBox()
        self.cmb_midi_in.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.refresh_midi_in_ports()
        self.cmb_midi_in.currentTextChanged.connect(self.select_midi_in_port)
        btn_refresh = QPushButton("Cihazları Yenile")
        btn_refresh.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_refresh.clicked.connect(self.refresh_midi_in_ports)
        hl_dev.addWidget(QLabel("Donanım MIDI Girişi:"))
        hl_dev.addWidget(self.cmb_midi_in, 1)
        hl_dev.addWidget(btn_refresh)
        layout.addLayout(hl_dev)

        self.lbl_calib_status = QLabel("")
        self.lbl_calib_status.setVisible(False)

        calib_splitter = QSplitter(Qt.Orientation.Horizontal)
        calib_splitter.setChildrenCollapsible(False)

        # Sol Panel: 5 Kademeli Dinle/Onayla ve Kaydet
        left_w = QWidget()
        left_w.setMinimumWidth(275)
        left_vl = QVBoxLayout(left_w)
        left_vl.setContentsMargins(0, 0, 4, 0)

        grp_calib = QGroupBox("1. Donanım Tuş Vuruşu Yakalama (5 Kademe)")
        vl_calib = QVBoxLayout(grp_calib)
        targets = ["En Hafif", "Hafif", "Normal", "Ağır", "En Ağır"]

        for level in targets:
            row_layout = QHBoxLayout()
            lbl = QLabel(level)
            lbl.setMinimumWidth(75)
            val = self.calib_profile_data.get(level, "-")
            val_lbl = QLabel(str(val))
            val_lbl.setMinimumWidth(42)
            val_lbl.setStyleSheet("font-weight: bold; color: #ffd166;")
            listen_btn = QPushButton("Dinle")
            listen_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            confirm_btn = QPushButton("Onayla")
            confirm_btn.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            confirm_btn.setEnabled(False)
            listen_btn.clicked.connect(lambda checked, l=level: self.start_listening(l))
            confirm_btn.clicked.connect(lambda checked, l=level: self.confirm_listening(l))
            row_layout.addWidget(lbl)
            row_layout.addWidget(val_lbl)
            row_layout.addWidget(listen_btn)
            row_layout.addWidget(confirm_btn)
            vl_calib.addLayout(row_layout)
            self.calibration_rows[level] = {'val_lbl': val_lbl, 'listen_btn': listen_btn, 'confirm_btn': confirm_btn, 'current_val': val if val != "-" else None}
        left_vl.addWidget(grp_calib)

        btn_save_calib = QPushButton("💾 Aktif Profili Kaydet ve Eğriyi Uygula")
        btn_save_calib.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_save_calib.setStyleSheet("background-color: #2a9d8f; font-weight: bold; color: white; padding: 8px;")
        btn_save_calib.clicked.connect(self.apply_calibration)
        left_vl.addWidget(btn_save_calib)
        left_vl.addStretch()

        # Sağ Panel: İnteraktif Eğri ve Eğim (Slope) Grafiği
        right_w = QWidget()
        right_w.setMinimumWidth(340)
        right_vl = QVBoxLayout(right_w)
        right_vl.setContentsMargins(4, 0, 0, 0)

        grp_graph = QGroupBox("2. İnteraktif Velocity Eğrisi ve Eğim (Slope) Grafiği")
        vl_graph = QVBoxLayout(grp_graph)

        self.calib_graph = VelocityCurveGraphWidget()
        self.calib_graph.load_from_profile_dict(self.calib_profile_data)
        self.calib_graph.curve_changed.connect(self._on_calib_graph_interacted)
        vl_graph.addWidget(self.calib_graph, 1)

        hl_slope_slider = QHBoxLayout()
        hl_slope_slider.addWidget(QLabel("Genel Eğim (Kavis):"))
        self.sld_global_slope = QSlider(Qt.Orientation.Horizontal)
        self.sld_global_slope.setRange(-200, 200)
        self.sld_global_slope.setValue(0)
        self.sld_global_slope.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.lbl_global_slope_val = QLabel("0.00")
        self.lbl_global_slope_val.setMinimumWidth(45)
        self.lbl_global_slope_val.setStyleSheet("color: #48cae4; font-weight: bold;")

        def on_global_slope_slide(v):
            sv = v / 100.0
            self.lbl_global_slope_val.setText(f"{sv:+.2f}")
            self.calib_graph.set_all_slopes(sv)

        self.sld_global_slope.valueChanged.connect(on_global_slope_slide)
        hl_slope_slider.addWidget(self.sld_global_slope, 1)
        hl_slope_slider.addWidget(self.lbl_global_slope_val)
        vl_graph.addLayout(hl_slope_slider)

        hl_presets = QHBoxLayout()
        hl_presets.addWidget(QLabel("Hazır Eğriler:"))
        for title_p, code_p in [
            ("📏 Doğrusal", "linear"),
            ("🪶 Yumuşak (Kolay Forte)", "soft"),
            ("🔨 Ağır (Hassas Piano)", "hard"),
            ("〰️ S-Eğrisi", "scurve")
        ]:
            b_p = QPushButton(title_p)
            b_p.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b_p.clicked.connect(lambda _, cp=code_p: self._apply_calib_preset(cp))
            hl_presets.addWidget(b_p)
        vl_graph.addLayout(hl_presets)

        right_vl.addWidget(grp_graph, 1)

        calib_splitter.addWidget(left_w)
        calib_splitter.addWidget(right_w)
        calib_splitter.setStretchFactor(0, 2)
        calib_splitter.setStretchFactor(1, 3)
        calib_splitter.setSizes([360, 620])
        layout.addWidget(calib_splitter, 1)

        self.tabs.addTab(tab, "🎹 MIDI Kalibrasyon & Eğri Grafiği")
        self.build_velocity_map()

    def _apply_calib_preset(self, preset_code: str):
        self.sld_global_slope.blockSignals(True)
        self.sld_global_slope.setValue(0)
        self.lbl_global_slope_val.setText("0.00")
        self.sld_global_slope.blockSignals(False)
        self.calib_graph.apply_preset(preset_code)
        self.clear_all_focus()

    def _on_calib_graph_interacted(self):
        self.calib_graph.export_to_profile_dict(self.calib_profile_data)
        for idx, level in enumerate(VelocityCurveGraphWidget.LEVEL_NAMES):
            xv = self.calib_graph.x_points[idx]
            self.calibration_rows[level]['current_val'] = xv
            self.calibration_rows[level]['val_lbl'].setText(str(xv))
        self.build_velocity_map()

    def setup_tab_base_keyboard(self):
        tab = QWidget()
        tab_layout = QVBoxLayout(tab)
        tab_layout.setContentsMargins(4, 4, 4, 4)

        kb_splitter = QSplitter(Qt.Orientation.Horizontal)
        kb_splitter.setChildrenCollapsible(False)

        left_w = QWidget()
        left_w.setMinimumWidth(260)
        left_vl = QVBoxLayout(left_w)
        self.chk_pc_active = QCheckBox("Bilgisayar Klavyesini Aktif Et (Tuş Atamaları İçin)")
        self.chk_pc_active.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.chk_pc_active.setChecked(self.global_settings.get("pc_keyboard_active", True))
        self.chk_pc_active.stateChanged.connect(self.save_pc_active)
        left_vl.addWidget(self.chk_pc_active)

        left_vl.addWidget(QLabel("Genel Klavye Haritası: Çift tıklayarak doğrudan değiştirebilirsiniz."))
        self.tbl_base_map = QTableWidget(0, 2)
        self.tbl_base_map.setHorizontalHeaderLabels(["Klavye Tuşu", "Temel Nota (SPN)"])
        self.tbl_base_map.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tbl_base_map.itemChanged.connect(self.on_tbl_base_map_edited)
        left_vl.addWidget(self.tbl_base_map)

        hl_ctrl = QHBoxLayout()
        self.btn_base_pick_key = QPushButton("Tuş Yakala")
        self.btn_base_pick_key.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.btn_base_pick_key.clicked.connect(self.pick_key_for_base_map)

        self.inp_base_spn = QLineEdit()
        self.inp_base_spn.setPlaceholderText("Nota yazın (Örn: C4)")
        self.inp_base_spn.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.inp_base_spn.returnPressed.connect(self.add_or_update_base_keymap)

        btn_update_base = QPushButton("Ekle / Güncelle")
        btn_update_base.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_update_base.clicked.connect(self.add_or_update_base_keymap)
        btn_del_base = QPushButton("Sil")
        btn_del_base.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_del_base.clicked.connect(self.delete_base_keymap)
        btn_reset_base = QPushButton("Varsayılana Sıfırla")
        btn_reset_base.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_reset_base.clicked.connect(self.reset_base_keymap)

        hl_ctrl.addWidget(self.btn_base_pick_key)
        hl_ctrl.addWidget(self.inp_base_spn)
        hl_ctrl.addWidget(btn_update_base)
        hl_ctrl.addWidget(btn_del_base)
        hl_ctrl.addWidget(btn_reset_base)
        left_vl.addLayout(hl_ctrl)

        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QFrame.Shape.NoFrame)

        right_w = QWidget()
        right_w.setMinimumWidth(300)
        right_vl = QVBoxLayout(right_w)
        right_vl.setSpacing(10)

        grp_pedals = QGroupBox("Üç Pedal Ayarları (Klavyeden Bağımsız Çalışır)")
        vl_ped = QVBoxLayout(grp_pedals)
        self.pedal_ui_refs = {}
        pedal_titles = {"sustain": "1. Sustain (Damper - CC 64)", "sostenuto": "2. Sostenuto (CC 66)", "soft": "3. Una Corda / Soft (CC 67)"}
        for p_key, title in pedal_titles.items():
            p_cfg = self.global_settings["pedals"][p_key]
            box = QGroupBox(title)
            hl = QHBoxLayout(box)
            chk_act = QCheckBox("Aktif")
            chk_act.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            chk_act.setChecked(p_cfg["active"])
            chk_act.stateChanged.connect(lambda _, pk=p_key: self.save_pedal_ui(pk))
            hl.addWidget(chk_act)
            cmb_mode = QComboBox()
            cmb_mode.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            cmb_mode.addItems(["hold", "toggle"])
            cmb_mode.setCurrentText(p_cfg["mode"])
            cmb_mode.currentTextChanged.connect(lambda _, pk=p_key: self.save_pedal_ui(pk))
            hl.addWidget(QLabel("Mod:"))
            hl.addWidget(cmb_mode)
            btn_key = QPushButton(f"Tuş: {p_cfg['key']}")
            btn_key.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            btn_key.clicked.connect(lambda _, pk=p_key, b=btn_key: self.assign_pedal_key(pk, b))
            hl.addWidget(btn_key)
            spn_on = QSpinBox()
            spn_on.setRange(0, 127)
            spn_on.setValue(p_cfg["val_on"])
            spn_on.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
            spn_on.valueChanged.connect(lambda _, pk=p_key: self.save_pedal_ui(pk))
            hl.addWidget(QLabel("Açık:"))
            hl.addWidget(spn_on)
            spn_off = QSpinBox()
            spn_off.setRange(0, 127)
            spn_off.setValue(p_cfg["val_off"])
            spn_off.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
            spn_off.valueChanged.connect(lambda _, pk=p_key: self.save_pedal_ui(pk))
            hl.addWidget(QLabel("Kapalı:"))
            hl.addWidget(spn_off)
            self.pedal_ui_refs[p_key] = (chk_act, cmb_mode, btn_key, spn_on, spn_off)
            vl_ped.addWidget(box)
        right_vl.addWidget(grp_pedals)

        # --- 2. EĞİTİM & ŞELALE NOTA BASMA TOLERANSI AYARI ---
        grp_tol = QGroupBox("🎯 Eğitim & Şelale Nota Basma Toleransı")
        vl_tol = QVBoxLayout(grp_tol)
        fl_tol = QFormLayout()
        self.spn_note_tolerance = QSpinBox()
        self.spn_note_tolerance.setRange(20, 1000)
        self.spn_note_tolerance.setSingleStep(10)
        self.spn_note_tolerance.setValue(self.get_note_press_tolerance_ms())
        self.spn_note_tolerance.setSuffix(" ms")
        self.spn_note_tolerance.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.spn_note_tolerance.setToolTip("Şelale ve eğitim modlarında doğru nota algılama zamanlama toleransı penceresi (ms).")
        self.spn_note_tolerance.valueChanged.connect(self.save_note_tolerance)
        fl_tol.addRow("Zamanlama Toleransı:", self.spn_note_tolerance)
        vl_tol.addLayout(fl_tol)

        lbl_tol_info = QLabel("💡 Şelale (akış) ve Dinamik Notasyon / Parça Çalışması modlarında, notanın vuruş çizgisine varmadan önce veya sonra basıldığında doğru sayılacağı zamanlama tolerans penceresini belirler.")
        lbl_tol_info.setStyleSheet("color: #a0a0b0; font-size: 11px;")
        lbl_tol_info.setWordWrap(True)
        vl_tol.addWidget(lbl_tol_info)
        right_vl.addWidget(grp_tol)

        # --- 3. DİĞERLERİ: VERİ YEDEKLEME (İÇE / DIŞA AKTARMA) ---
        grp_backup = QGroupBox("📦 Veri Yedekleme ve Profil Yönetimi (Diğerleri)")
        vl_backup = QVBoxLayout(grp_backup)
        lbl_bk_info = QLabel("Tüm profillerinizi, kütüphanedeki parçalarınızı, MIDI kayıtlarınızı ve stüdyo ayarlarınızı tek bir .zip arşivi olarak dışa aktarabilir veya geri yükleyebilirsiniz.")
        lbl_bk_info.setStyleSheet("color: #a0a0b0; font-size: 11px;")
        lbl_bk_info.setWordWrap(True)
        vl_backup.addWidget(lbl_bk_info)

        hl_backup = QHBoxLayout()
        btn_export_zip = QPushButton("📤 Dışa Aktar (.zip)")
        btn_export_zip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_export_zip.setToolTip("Tüm profillerinizi, parçalarınızı, kayıtlarınızı ve ayarlarınızı tek bir .zip dosyasında yedekler")
        btn_export_zip.setStyleSheet("background-color: #2a9d8f; color: white; font-weight: bold; padding: 6px 14px;")
        btn_export_zip.clicked.connect(self.export_user_data_zip)

        btn_import_zip = QPushButton("📥 İçe Aktar (.zip)")
        btn_import_zip.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        btn_import_zip.setToolTip("Daha önce yedeklediğiniz .zip arşivindeki tüm verileri geri yükler")
        btn_import_zip.setStyleSheet("background-color: #0077b6; color: white; font-weight: bold; padding: 6px 14px;")
        btn_import_zip.clicked.connect(self.import_user_data_zip)

        hl_backup.addWidget(btn_export_zip)
        hl_backup.addWidget(btn_import_zip)
        vl_backup.addLayout(hl_backup)
        right_vl.addWidget(grp_backup)

        right_vl.addStretch()
        right_scroll.setWidget(right_w)

        kb_splitter.addWidget(left_w)
        kb_splitter.addWidget(right_scroll)
        kb_splitter.setStretchFactor(0, 1)
        kb_splitter.setStretchFactor(1, 1)
        tab_layout.addWidget(kb_splitter)

        self.refresh_base_keymap_table()
        self.tabs.addTab(tab, "Klavye, Pedallar ve Diğerleri")

    def get_note_press_tolerance_ms(self) -> int:
        return int(self.global_settings.get("note_press_tolerance_ms", 200))

    def get_note_press_tolerance_sec(self) -> float:
        return max(0.02, self.get_note_press_tolerance_ms() / 1000.0)

    def save_note_tolerance(self, val: int):
        self.global_settings["note_press_tolerance_ms"] = int(val)
        if hasattr(self, "waterfall_view") and self.waterfall_view and hasattr(self.waterfall_view, "canvas"):
            self.waterfall_view.canvas.tolerance_sec = self.get_note_press_tolerance_sec()
        self.save_global_settings()
        self.clear_all_focus()

    def save_pc_active(self, state):
        self.global_settings["pc_keyboard_active"] = (state == 2)
        self.save_global_settings()
        self.clear_all_focus()

    # --- TABLO DÜZENLEME KAYDEDİCİLERİ ---
    def on_tbl_pc_vel_edited(self, item):
        if self._updating_tables:
            return
        new_rules = []
        for row in range(self.tbl_pc_vel.rowCount()):
            it_s = self.tbl_pc_vel.item(row, 0)
            it_e = self.tbl_pc_vel.item(row, 1)
            it_v = self.tbl_pc_vel.item(row, 2)
            if not (it_s and it_v):
                continue
            s_txt = it_s.text().strip().upper()
            e_txt = it_e.text().strip().upper() if it_e else ""
            if spn_to_midi(s_txt) is None:
                continue
            if e_txt and spn_to_midi(e_txt) is None:
                continue
            try:
                vel = max(1, min(127, int(it_v.text().strip())))
            except ValueError:
                vel = 100
            new_rules.append({"start": s_txt, "end": e_txt, "vel": vel})
        self.profile_data["pc_velocity_rules"] = new_rules
        self.save_profile(self.current_profile_name)
        self.clear_all_focus()

    def on_tbl_midi_offsets_edited(self, item):
        if self._updating_tables:
            return
        new_offsets = []
        for row in range(self.tbl_midi_offsets.rowCount()):
            it_s = self.tbl_midi_offsets.item(row, 0)
            it_e = self.tbl_midi_offsets.item(row, 1)
            it_o = self.tbl_midi_offsets.item(row, 2)
            if not (it_s and it_o):
                continue
            s_txt = it_s.text().strip().upper()
            e_txt = it_e.text().strip().upper() if it_e else ""
            if spn_to_midi(s_txt) is None:
                continue
            if e_txt and spn_to_midi(e_txt) is None:
                continue
            try:
                offset = max(-127, min(127, int(it_o.text().strip())))
            except ValueError:
                offset = 0
            if offset != 0:
                new_offsets.append({"start": s_txt, "end": e_txt, "offset": offset})
        self.profile_data["midi_velocity_offsets"] = new_offsets
        self.save_profile(self.current_profile_name)
        self.clear_all_focus()

    def on_tbl_custom_map_edited(self, item):
        if self._updating_tables:
            return
        new_map = {}
        for row in range(self.tbl_custom_map.rowCount()):
            it_k, it_s = self.tbl_custom_map.item(row, 0), self.tbl_custom_map.item(row, 1)
            if not (it_k and it_s):
                continue
            k = it_k.text().strip().lower()
            spns = [s.strip().upper() for s in it_s.text().split(",") if spn_to_midi(s.strip()) is not None]
            if k and spns:
                new_map[k] = spns
        self.profile_data["custom_mapping"] = new_map
        self.save_profile(self.current_profile_name)
        self.clear_all_focus()

    def on_tbl_base_map_edited(self, item):
        if self._updating_tables:
            return
        new_base = {}
        for row in range(self.tbl_base_map.rowCount()):
            it_k, it_s = self.tbl_base_map.item(row, 0), self.tbl_base_map.item(row, 1)
            if not (it_k and it_s):
                continue
            k, m = it_k.text().strip().lower(), spn_to_midi(it_s.text().strip())
            if k and m is not None:
                new_base[k] = m
        self.global_settings["base_keymap"] = new_base
        self.save_global_settings()
        self.clear_all_focus()

    # --- ŞİDDET HESAPLAMA MOTORU ---
    def apply_midi_velocity_offsets(self, midi_note: int, current_vel: int) -> int:
        offset_total = 0
        rules = self.profile_data.get("midi_velocity_offsets", [])
        for r in rules:
            s_m = spn_to_midi(r.get("start", ""))
            e_str = r.get("end", "").strip()
            if s_m is not None and e_str:
                e_m = spn_to_midi(e_str)
                if e_m is not None and min(s_m, e_m) <= midi_note <= max(s_m, e_m):
                    offset_total = r.get("offset", 0)
        for r in rules:
            s_m = spn_to_midi(r.get("start", ""))
            e_str = r.get("end", "").strip()
            if s_m is not None and not e_str and s_m == midi_note:
                offset_total = r.get("offset", 0)
        return max(1, min(127, current_vel + offset_total))

    def calculate_velocity(self, midi_note: int) -> int:
        base_vel = self.profile_data.get("default_velocity", 100)
        rules = self.profile_data.get("pc_velocity_rules", [])
        for r in rules:
            s_m = spn_to_midi(r.get("start", ""))
            e_str = r.get("end", "").strip()
            if s_m is not None and e_str:
                e_m = spn_to_midi(e_str)
                if e_m is not None and min(s_m, e_m) <= midi_note <= max(s_m, e_m):
                    base_vel = r.get("vel", 100)
        for r in rules:
            s_m = spn_to_midi(r.get("start", ""))
            e_str = r.get("end", "").strip()
            if s_m is not None and not e_str and s_m == midi_note:
                base_vel = r.get("vel", 100)

        hum = self.profile_data.get("humanize", 0)
        if hum > 0:
            base_vel += random.randint(-hum, hum)
        return max(1, min(127, base_vel))

    def resolve_keys_to_midi_notes(self, key_name: str) -> list:
        custom = self.profile_data.get("custom_mapping", {})
        if key_name in custom:
            return [m for spn in custom[key_name] if (m := spn_to_midi(spn)) is not None]
        base_map = self.global_settings.get("base_keymap", {})
        if key_name in base_map:
            note = base_map[key_name] + (self.profile_data.get("octave", 4) - 4) * 12
            if self.active_modifiers["shift"] and (note % 12) not in [4, 11]:
                note += 1
            note += self.profile_data.get("transpose", 0)
            if 0 <= note <= 127:
                return [note]
        return []

    def trigger_note(self, midi_note: int, pressed: bool, custom_vel: int = None, from_sequencer: bool = False):
        if pressed:
            vel = custom_vel if custom_vel is not None else self.calculate_velocity(midi_note)
            if self.custom_driver.active:
                self.custom_driver.note_on(midi_note, vel)
            self.send_raw_midi([0x90, midi_note, vel])
            self.piano_widget.set_note_state(midi_note, vel, True)
            now_t = time.perf_counter()
            if not from_sequencer or (now_t - getattr(self, "_last_lbl_note_t", 0.0)) > 0.06:
                self._last_lbl_note_t = now_t
                self.lbl_last_note.setText(f"Son: {midi_to_spn(midi_note)} | Vel: {vel}")
            if self.is_recording and not from_sequencer:
                self.recorded_events.append({"time": now_t - self.record_start_time, "type": "note_on", "note": midi_note, "vel": vel})
            self.update_live_chord_display()
            if self.edu_active and not from_sequencer:
                self._process_education_input(midi_note, True, user_vel=vel)
            if hasattr(self, "waterfall_view") and self.waterfall_view and not from_sequencer:
                self.waterfall_view.on_user_note_event(midi_note, True, user_vel=vel)
        else:
            if self.custom_driver.active:
                self.custom_driver.note_off(midi_note)
            self.send_raw_midi([0x80, midi_note, 0])
            self.piano_widget.set_note_state(midi_note, 0, False)
            self.update_live_chord_display()
            if self.is_recording and not from_sequencer:
                self.recorded_events.append({"time": time.perf_counter() - self.record_start_time, "type": "note_off", "note": midi_note, "vel": 0})
            if self.edu_active and not from_sequencer:
                self._process_education_input(midi_note, False, user_vel=0)
            if hasattr(self, "waterfall_view") and self.waterfall_view and not from_sequencer:
                self.waterfall_view.on_user_note_event(midi_note, False, user_vel=0)

    def update_live_chord_display(self):
        if hasattr(self, "lbl_live_chord") and hasattr(self, "piano_widget"):
            chord_txt = detect_live_chord(self.piano_widget.active_notes.keys())
            self.lbl_live_chord.setText(f"🎶 Akor: {chord_txt}")

    def update_pedal_indicator_ui(self, p_type: str, active: bool, level: float = None):
        lbl = self.lbl_pedals.get(p_type)
        if not lbl:
            return
        if hasattr(lbl, "set_pedal_state"):
            lbl.set_pedal_state(active, level)

    def trigger_pedal(self, p_type: str, key_down: bool):
        cfg = self.global_settings["pedals"][p_type]
        if not cfg.get("active", True):
            return
        current_state = self.pedal_states[p_type]
        if cfg["mode"] == "hold":
            new_state = key_down
        elif cfg["mode"] == "toggle" and key_down:
            new_state = not current_state
        else:
            return
        if new_state != current_state:
            self.pedal_states[p_type] = new_state
            val = cfg["val_on"] if new_state else cfg["val_off"]
            cc = cfg["cc"]
            if self.custom_driver.active:
                self.custom_driver.set_cc(cc, val)
            self.send_raw_midi([0xB0, cc, val])
            self.update_pedal_indicator_ui(p_type, new_state, (val / 127.0) if new_state else 0.0)
            if self.is_recording:
                self.recorded_events.append({"time": time.perf_counter() - self.record_start_time, "type": "cc", "cc": cc, "val": val})
            if self.edu_active:
                self._process_education_pedal_input(p_type, new_state, val)
            if hasattr(self, "waterfall_view") and self.waterfall_view:
                self.waterfall_view.on_user_pedal_event(p_type, new_state)

    def on_sequencer_cc_event(self, cc: int, val: int):
        if self.custom_driver.active:
            self.custom_driver.set_cc(cc, val)
        self.send_raw_midi([0xB0, cc, val])
        for p_type, cfg in self.global_settings["pedals"].items():
            if cfg["cc"] == cc:
                is_on = (val != cfg["val_off"] and val >= 6)
                self.pedal_states[p_type] = is_on
                self.update_pedal_indicator_ui(p_type, is_on, (val / 127.0) if is_on else 0.0)

    def on_key_press(self, key_name: str):
        if not self.isActiveWindow():
            return
        if key_name == "shift":
            self.active_modifiers["shift"] = True

        if key_name == "esc":
            self.waiting_for_key_callback = None
            self.clear_all_focus()
            return

        if self.waiting_for_key_callback:
            cb = self.waiting_for_key_callback
            self.waiting_for_key_callback = None
            cb(key_name)
            return

        if key_name == "enter":
            self.clear_all_focus()

        if self.is_typing_mode():
            return

        is_pedal = False
        for p_type, p_cfg in self.global_settings["pedals"].items():
            if key_name == p_cfg["key"]:
                self.physical_pedal_keys_down.add(p_type)
                self.trigger_pedal(p_type, True)
                is_pedal = True

        if is_pedal:
            return
        if not self.global_settings.get("pc_keyboard_active", True):
            return
        if key_name in self.pressed_keys:
            return

        notes = self.resolve_keys_to_midi_notes(key_name)
        if notes:
            self.pressed_keys[key_name] = notes
            for n in notes:
                self.trigger_note(n, True)

    def on_key_release(self, key_name: str):
        if key_name == "shift":
            self.active_modifiers["shift"] = False

        is_pedal = False
        for p_type, p_cfg in self.global_settings["pedals"].items():
            if key_name == p_cfg["key"]:
                self.physical_pedal_keys_down.discard(p_type)
                self.trigger_pedal(p_type, False)
                is_pedal = True

        if is_pedal:
            return
        if not self.global_settings.get("pc_keyboard_active", True):
            return

        if key_name in self.pressed_keys:
            notes = self.pressed_keys.pop(key_name)
            for n in notes:
                self.trigger_note(n, False)

    def refresh_profile_ui(self):
        self._updating_tables = True
        self.spn_octave.blockSignals(True)
        self.spn_transpose.blockSignals(True)
        self.spn_def_vel.blockSignals(True)
        self.spn_humanize.blockSignals(True)
        self.spn_octave.setValue(self.profile_data.get("octave", 4))
        self.spn_transpose.setValue(self.profile_data.get("transpose", 0))
        self.spn_def_vel.setValue(self.profile_data.get("default_velocity", 100))
        self.spn_humanize.setValue(self.profile_data.get("humanize", 6))
        self.spn_octave.blockSignals(False)
        self.spn_transpose.blockSignals(False)
        self.spn_def_vel.blockSignals(False)
        self.spn_humanize.blockSignals(False)

        self.tbl_pc_vel.setRowCount(0)
        for r in self.profile_data.get("pc_velocity_rules", []):
            row = self.tbl_pc_vel.rowCount()
            self.tbl_pc_vel.insertRow(row)
            self.tbl_pc_vel.setItem(row, 0, QTableWidgetItem(r.get("start", "")))
            self.tbl_pc_vel.setItem(row, 1, QTableWidgetItem(r.get("end", "")))
            self.tbl_pc_vel.setItem(row, 2, QTableWidgetItem(str(r.get("vel", 100))))

        self.tbl_midi_offsets.setRowCount(0)
        for r in self.profile_data.get("midi_velocity_offsets", []):
            row = self.tbl_midi_offsets.rowCount()
            self.tbl_midi_offsets.insertRow(row)
            self.tbl_midi_offsets.setItem(row, 0, QTableWidgetItem(r.get("start", "")))
            self.tbl_midi_offsets.setItem(row, 1, QTableWidgetItem(r.get("end", "")))
            self.tbl_midi_offsets.setItem(row, 2, QTableWidgetItem(str(r.get("offset", 0))))

        self.tbl_custom_map.setRowCount(0)
        for k, spn_list in self.profile_data.get("custom_mapping", {}).items():
            row = self.tbl_custom_map.rowCount()
            self.tbl_custom_map.insertRow(row)
            self.tbl_custom_map.setItem(row, 0, QTableWidgetItem(k))
            self.tbl_custom_map.setItem(row, 1, QTableWidgetItem(", ".join(spn_list)))
        self._updating_tables = False

    def update_profile_from_ui(self):
        self.profile_data["octave"] = self.spn_octave.value()
        self.profile_data["transpose"] = self.spn_transpose.value()
        self.profile_data["default_velocity"] = self.spn_def_vel.value()
        self.profile_data["humanize"] = self.spn_humanize.value()
        self.save_profile(self.current_profile_name)

    def on_profile_changed(self, name):
        if not name:
            return
        self.current_profile_name = name
        if name == "Varsayılan":
            self.profile_data = copy.deepcopy(DEFAULT_PROFILE)
        else:
            self.profile_data = self.load_profile(name)
            self._apply_sound_dict_to_sliders(self.global_settings["synth_acoustic_params"])
            self._apply_fx_dict_to_ui(self.global_settings["pedalboard_fx_params"])
            self._refresh_calib_ui()
            self.build_velocity_map()
            self._commit_synth_params_to_engine()
            self._commit_fx_params_to_engine()
        self.refresh_profile_ui()
        self.clear_all_focus()

    def reset_current_if_default(self):
        self.cmb_profile.setCurrentText("Varsayılan")
        self.profile_data = copy.deepcopy(DEFAULT_PROFILE)
        self.refresh_profile_ui()
        self.clear_all_focus()

    def on_save_profile_clicked(self):
        name = self.inp_new_profile.text().strip()
        if not name or name == "Varsayılan":
            QMessageBox.information(self, "Bilgi", "'Varsayılan' profil değiştirilemez.\nYeni ad yazıp kaydedin.")
            return
        self.current_profile_name = name
        self.save_profile(name)
        self.cmb_profile.setCurrentText(name)
        self.inp_new_profile.clear()
        self.clear_all_focus()

    def add_pc_velocity_rule(self):
        s_txt = self.inp_pc_vel_start.text().strip().upper()
        e_txt = self.inp_pc_vel_end.text().strip().upper()
        vel = self.spn_pc_vel_val.value()

        if spn_to_midi(s_txt) is None:
            QMessageBox.warning(self, "Geçersiz Nota", "Lütfen geçerli bir başlangıç/tekil nota yazın (Örn: C4, F#3).")
            return
        if e_txt and spn_to_midi(e_txt) is None:
            QMessageBox.warning(self, "Geçersiz Bitiş Notası", "Bitiş notası geçersiz! Tek bir nota için ikinci kutuyu tamamen boş bırakın.")
            return

        rules = self.profile_data.setdefault("pc_velocity_rules", [])
        updated = False
        for r in rules:
            if r.get("start") == s_txt and r.get("end", "") == e_txt:
                r["vel"] = vel
                updated = True
                break
        if not updated:
            rules.append({"start": s_txt, "end": e_txt, "vel": vel})

        self.save_profile(self.current_profile_name)
        self.refresh_profile_ui()
        self.inp_pc_vel_start.clear()
        self.inp_pc_vel_end.clear()
        self.clear_all_focus()

    def del_pc_velocity_rule(self):
        if (row := self.tbl_pc_vel.currentRow()) >= 0:
            self.profile_data["pc_velocity_rules"].pop(row)
            self.save_profile(self.current_profile_name)
            self.refresh_profile_ui()
        self.clear_all_focus()

    def add_midi_offset_rule(self):
        s_txt = self.inp_midi_vel_start.text().strip().upper()
        e_txt = self.inp_midi_vel_end.text().strip().upper()
        offset = self.spn_midi_offset.value()

        if spn_to_midi(s_txt) is None:
            QMessageBox.warning(self, "Geçersiz Nota", "Lütfen geçerli bir başlangıç/tekil nota yazın (Örn: C4, A2).")
            return
        if e_txt and spn_to_midi(e_txt) is None:
            QMessageBox.warning(self, "Geçersiz Bitiş Notası", "Bitiş notası geçersiz! Tek bir nota için ikinci kutuyu tamamen boş bırakın.")
            return
        if offset == 0:
            return

        rules = self.profile_data.setdefault("midi_velocity_offsets", [])
        updated = False
        for r in rules:
            if r.get("start") == s_txt and r.get("end", "") == e_txt:
                r["offset"] = offset
                updated = True
                break
        if not updated:
            rules.append({"start": s_txt, "end": e_txt, "offset": offset})

        self.save_profile(self.current_profile_name)
        self.refresh_profile_ui()
        self.inp_midi_vel_start.clear()
        self.inp_midi_vel_end.clear()
        self.spn_midi_offset.setValue(0)
        self.clear_all_focus()

    def del_midi_offset_rule(self):
        if (row := self.tbl_midi_offsets.currentRow()) >= 0:
            self.profile_data["midi_velocity_offsets"].pop(row)
            self.save_profile(self.current_profile_name)
            self.refresh_profile_ui()
        self.clear_all_focus()

    def pick_key_for_custom_map(self):
        if self.waiting_for_key_callback is not None and self.btn_pick_custom_key in self._active_capture_widgets:
            self.cancel_active_listening_modes()
            return
        self.cancel_active_listening_modes()
        self._active_capture_widgets = {self.btn_pick_custom_key}
        self.btn_pick_custom_key.setText("Basın...")
        def captured(k):
            self._active_capture_widgets.clear()
            self.btn_pick_custom_key.setText(k)
        self.waiting_for_key_callback = captured

    def add_custom_key_map(self):
        k = self.btn_pick_custom_key.text()
        if k in ["Tuş Seç", "Basın..."]:
            return
        spns = [s.strip().upper() for s in self.inp_custom_spn.text().split(",") if spn_to_midi(s.strip()) is not None]
        if spns:
            self.profile_data["custom_mapping"][k] = spns
            self.save_profile(self.current_profile_name)
            self.refresh_profile_ui()
            self.inp_custom_spn.clear()
        self.clear_all_focus()

    def del_custom_key_map(self):
        if (row := self.tbl_custom_map.currentRow()) >= 0:
            self.profile_data["custom_mapping"].pop(self.tbl_custom_map.item(row, 0).text(), None)
            self.save_profile(self.current_profile_name)
            self.refresh_profile_ui()
        self.clear_all_focus()

    def save_pedal_ui(self, p_key):
        chk, cmb, _, spn_on, spn_off = self.pedal_ui_refs[p_key]
        self.global_settings["pedals"][p_key]["active"] = chk.isChecked()
        self.global_settings["pedals"][p_key]["mode"] = cmb.currentText()
        self.global_settings["pedals"][p_key]["val_on"] = spn_on.value()
        self.global_settings["pedals"][p_key]["val_off"] = spn_off.value()
        self.save_global_settings()

    def assign_pedal_key(self, p_key, btn):
        if self.waiting_for_key_callback is not None and btn in self._active_capture_widgets:
            self.cancel_active_listening_modes()
            return
        self.cancel_active_listening_modes()
        self._active_capture_widgets = {btn}
        btn.setText("Basın...")
        def captured(k):
            self._active_capture_widgets.clear()
            self.global_settings["pedals"][p_key]["key"] = k
            btn.setText(f"Tuş: {k}")
            self.save_global_settings()
        self.waiting_for_key_callback = captured

    def refresh_base_keymap_table(self):
        self._updating_tables = True
        self.tbl_base_map.setRowCount(0)
        for k, offset in self.global_settings.get("base_keymap", {}).items():
            row = self.tbl_base_map.rowCount()
            self.tbl_base_map.insertRow(row)
            item_k = QTableWidgetItem(k)
            item_k.setFlags(item_k.flags() & ~Qt.ItemFlag.ItemIsEditable)
            self.tbl_base_map.setItem(row, 0, item_k)
            self.tbl_base_map.setItem(row, 1, QTableWidgetItem(midi_to_spn(offset)))
        self._updating_tables = False

    def pick_key_for_base_map(self):
        if self.waiting_for_key_callback is not None and self.btn_base_pick_key in self._active_capture_widgets:
            self.cancel_active_listening_modes()
            return
        self.cancel_active_listening_modes()
        self._active_capture_widgets = {self.btn_base_pick_key}
        self.btn_base_pick_key.setText("Basın...")
        def captured(k):
            self._active_capture_widgets.clear()
            self.btn_base_pick_key.setText(k)
        self.waiting_for_key_callback = captured

    def add_or_update_base_keymap(self):
        k = self.btn_base_pick_key.text()
        if "asın" in k or "akala" in k:
            return
        if (midi_val := spn_to_midi(self.inp_base_spn.text().strip())) is not None:
            self.global_settings["base_keymap"][k] = midi_val
            self.save_global_settings()
            self.refresh_base_keymap_table()
            self.inp_base_spn.clear()
        else:
            QMessageBox.warning(self, "Geçersiz Nota", "Lütfen geçerli bir SPN notası girin (Örn: C4, D#3).")
        self.clear_all_focus()

    def delete_base_keymap(self):
        if (row := self.tbl_base_map.currentRow()) >= 0:
            self.global_settings["base_keymap"].pop(self.tbl_base_map.item(row, 0).text(), None)
            self.save_global_settings()
            self.refresh_base_keymap_table()
        self.clear_all_focus()

    def reset_base_keymap(self):
        self.global_settings["base_keymap"] = DEFAULT_BASE_KEYMAP.copy()
        self.save_global_settings()
        self.refresh_base_keymap_table()
        self.clear_all_focus()

    def on_calib_profile_changed(self, name):
        if not name:
            return
        self.current_calib_profile_name = name
        self.calib_profile_data = self.load_calib_profile(name)
        self.global_settings["active_calibration_profile"] = name
        self.save_global_settings()
        self._refresh_calib_ui()
        self.build_velocity_map()
        self.clear_all_focus()

    def _refresh_calib_ui(self):
        if hasattr(self, "calib_graph"):
            self.calib_graph.load_from_profile_dict(self.calib_profile_data)
        for level in self.calibration_rows.keys():
            val = self.calib_profile_data.get(level, "-")
            self.calibration_rows[level]['current_val'] = val if val != "-" else None
            self.calibration_rows[level]['val_lbl'].setText(str(val))

    def save_new_calib_profile(self):
        name = self.inp_new_calib_profile.text().strip()
        if not name or name == "Varsayılan":
            QMessageBox.information(self, "Bilgi", "Lütfen yeni ve farklı bir kalibrasyon adı girin.")
            return
        if hasattr(self, "calib_graph"):
            self.calib_graph.export_to_profile_dict(self.calib_profile_data)
        self.current_calib_profile_name = name
        self.global_settings["active_calibration_profile"] = name
        self.save_calib_profile(name)
        self.save_global_settings()
        self.cmb_calib_profile.setCurrentText(name)
        self.inp_new_calib_profile.clear()
        self.clear_all_focus()

    def delete_calib_profile(self):
        name = self.cmb_calib_profile.currentText()
        if name == "Varsayılan":
            QMessageBox.warning(self, "Uyarı", "'Varsayılan' profili silinemez.")
            return
        if os.path.exists(path := os.path.join(CALIB_PROFILES_DIR, f"{name}.json")):
            try:
                os.remove(path)
                self.calib_profiles.remove(name)
                self.cmb_calib_profile.removeItem(self.cmb_calib_profile.findText(name))
                self.cmb_calib_profile.setCurrentText("Varsayılan")
            except Exception:
                pass
        self.clear_all_focus()

    def build_velocity_map(self):
        if hasattr(self, "calib_graph"):
            self.calib_graph._recompute_lut()
            self.velocity_map = self.calib_graph.lut.copy()
            return
        pts = self.calib_profile_data
        if all(isinstance(pts.get(k), int) for k in ["En Hafif", "Hafif", "Normal", "Ağır", "En Ağır"]):
            x_points = [0, pts["En Hafif"], pts["Hafif"], pts["Normal"], pts["Ağır"], pts["En Ağır"], 127]
            y_pts = pts.get("y_points", [15, 45, 75, 105, 127])
            y_points = [0] + list(y_pts) + [127]
            self.velocity_map = np.clip(np.interp(np.arange(128), x_points, y_points), 0, 127).astype(int)
        else:
            self.velocity_map = np.arange(128)

    def start_listening(self, level):
        self.cancel_active_listening_modes()
        self.calibration_step = level
        row_w = self.calibration_rows[level]
        self._active_capture_widgets = {row_w['listen_btn'], row_w['confirm_btn']}
        self.lbl_calib_status.setText(f"'{level}' için bekleniyor... Tuşa basın ve uygunsa Onayla'ya tıklayın (İptal: Boşluğa tıklayın).")
        self.lbl_calib_status.setStyleSheet("color: #e76f51; font-weight: bold;")
        for l, widgets in self.calibration_rows.items():
            widgets['listen_btn'].setEnabled(l != level)
            widgets['confirm_btn'].setEnabled(l == level)

    def _save_notation_preferences(self, zoom_pct: int, horizontal: bool, follow_cursor: bool):
        self.global_settings["notation_zoom_pct"] = int(zoom_pct)
        self.global_settings["notation_horizontal"] = bool(horizontal)
        self.global_settings["notation_follow_cursor"] = bool(follow_cursor)
        self.save_global_settings()

    def _save_waterfall_preferences(self):
        if hasattr(self, "waterfall_view") and self.waterfall_view:
            self.global_settings["waterfall_lookahead_ms"] = int(self.waterfall_view.spn_lookahead.value())
            self.global_settings["waterfall_mode"] = int(self.waterfall_view.cmb_mode.currentIndex())
            self.global_settings["waterfall_hand"] = int(self.waterfall_view.cmb_hand.currentIndex())
            self.global_settings["waterfall_pedal"] = int(self.waterfall_view.cmb_pedal.currentIndex())
            self.global_settings["waterfall_tempo_pct"] = int(self.waterfall_view.spn_tempo.value())
            self.save_global_settings()

    def _get_current_piece_key(self) -> str:
        if self.piece_data and self.piece_data.get("title"):
            return str(self.piece_data["title"])
        return "__default_piece__"

    def _update_notation_ab_highlight(self):
        if not self.notation_view:
            return
        is_piece = ("Parça Çalışması" in self.cmb_edu_mode.currentText())
        loop_on = bool(hasattr(self, "chk_edu_ab_loop") and self.chk_edu_ab_loop.isChecked() and is_piece)
        if not loop_on or not self.piece_data or not self.piece_data.get("steps"):
            self.notation_view.set_ab_loop_highlight(False, 0.0, 0.0)
            return
        steps = self.piece_data["steps"]
        idx_a = max(0, min(len(steps) - 1, self.spn_edu_loop_a.value() - 1))
        idx_b = max(idx_a, min(len(steps) - 1, self.spn_edu_loop_b.value() - 1))
        ql_a = float(steps[idx_a].get("ql", 0.0))
        ql_b = float(steps[idx_b].get("ql", ql_a))
        prof_txt = self.cmb_edu_ab_profile.currentText() if hasattr(self, "cmb_edu_ab_profile") else ""
        p_tag = f" ({prof_txt})" if (prof_txt and not prof_txt.startswith("—")) else ""
        self.notation_view.set_ab_loop_highlight(
            True, ql_a, ql_b,
            label_a=f"🔁 A: Adım {idx_a + 1}{p_tag}",
            label_b=f"B: Adım {idx_b + 1} 🔁"
        )

    def on_ab_loop_controls_changed(self, from_waterfall: bool = False):
        if getattr(self, "_syncing_ab_controls", False):
            return
        self._syncing_ab_controls = True
        try:
            if from_waterfall and hasattr(self, "waterfall_view"):
                wf = self.waterfall_view
                loop_en = wf.chk_wf_loop.isChecked()
                val_a = wf.spn_wf_loop_a.value()
                val_b = max(val_a + 1, wf.spn_wf_loop_b.value())
                if wf.spn_wf_loop_b.value() != val_b:
                    wf.spn_wf_loop_b.setValue(val_b)
                spd_en = wf.chk_wf_speed_up.isChecked()
                tgt_t = wf.spn_wf_target_tempo.value()

                self.chk_edu_ab_loop.setChecked(loop_en)
                self.spn_edu_loop_a.setValue(val_a)
                self.spn_edu_loop_b.setValue(val_b)
                self.chk_edu_speed_trainer.setChecked(spd_en)
                self.spn_edu_target_tempo.setValue(tgt_t)
            else:
                loop_en = self.chk_edu_ab_loop.isChecked()
                val_a = self.spn_edu_loop_a.value()
                val_b = max(val_a + 1, self.spn_edu_loop_b.value())
                if self.spn_edu_loop_b.value() != val_b:
                    self.spn_edu_loop_b.setValue(val_b)
                spd_en = self.chk_edu_speed_trainer.isChecked()
                tgt_t = self.spn_edu_target_tempo.value()

                if hasattr(self, "waterfall_view") and self.waterfall_view:
                    wf = self.waterfall_view
                    wf.chk_wf_loop.setChecked(loop_en)
                    wf.spn_wf_loop_a.setValue(val_a)
                    wf.spn_wf_loop_b.setValue(val_b)
                    wf.chk_wf_speed_up.setChecked(spd_en)
                    wf.spn_wf_target_tempo.setValue(tgt_t)

            self.global_settings["edu_ab_loop"] = loop_en
            self.global_settings["edu_loop_a"] = val_a
            self.global_settings["edu_loop_b"] = val_b
            self.global_settings["edu_speed_trainer"] = spd_en
            self.global_settings["edu_target_tempo"] = tgt_t
            self.global_settings["waterfall_ab_loop"] = loop_en
            self.global_settings["waterfall_loop_a"] = val_a
            self.global_settings["waterfall_loop_b"] = val_b
            self.global_settings["waterfall_speed_up"] = spd_en
            self.global_settings["waterfall_target_tempo"] = tgt_t

            if self.piece_data:
                pk = self._get_current_piece_key()
                all_p = self.global_settings.setdefault("piece_ab_profiles", {})
                p_entry = all_p.setdefault(pk, {"active_profile": "", "profiles": {}, "last_state": {}})
                p_entry["last_state"] = {
                    "loop_enabled": loop_en,
                    "a": val_a,
                    "b": val_b,
                    "speed_up": spd_en,
                    "target_tempo": tgt_t
                }

            self._update_notation_ab_highlight()
            self.save_global_settings()
        finally:
            self._syncing_ab_controls = False

    def _load_ab_profiles_for_current_piece(self):
        pk = self._get_current_piece_key()
        all_p = self.global_settings.get("piece_ab_profiles", {})
        p_entry = all_p.get(pk, {})
        profs = p_entry.get("profiles", {})
        active_p = p_entry.get("active_profile", "")
        last_st = p_entry.get("last_state", {})

        for cmb in (getattr(self, "cmb_edu_ab_profile", None), getattr(self.waterfall_view, "cmb_wf_ab_profile", None) if hasattr(self, "waterfall_view") else None):
            if cmb is None:
                continue
            cmb.blockSignals(True)
            cmb.clear()
            cmb.addItem("— Özel Aralık —")
            for pname in sorted(profs.keys()):
                cmb.addItem(pname)
            if active_p and active_p in profs:
                cmb.setCurrentText(active_p)
            cmb.blockSignals(False)

        st_to_apply = profs.get(active_p) if (active_p and active_p in profs) else last_st
        if st_to_apply and self.piece_data:
            tot_st = max(2, len(self.piece_data.get("steps", [])))
            a_v = int(np.clip(st_to_apply.get("a", 1), 1, tot_st - 1))
            b_v = int(np.clip(st_to_apply.get("b", tot_st), a_v + 1, tot_st))
            l_en = bool(st_to_apply.get("loop_enabled", False))
            s_en = bool(st_to_apply.get("speed_up", False))
            t_v = int(np.clip(st_to_apply.get("target_tempo", 100), 50, 250))

            self._syncing_ab_controls = True
            try:
                self.chk_edu_ab_loop.setChecked(l_en)
                self.spn_edu_loop_a.setValue(a_v)
                self.spn_edu_loop_b.setValue(b_v)
                self.chk_edu_speed_trainer.setChecked(s_en)
                self.spn_edu_target_tempo.setValue(t_v)
                if hasattr(self, "waterfall_view") and self.waterfall_view:
                    wf = self.waterfall_view
                    wf.chk_wf_loop.setChecked(l_en)
                    wf.spn_wf_loop_a.setValue(a_v)
                    wf.spn_wf_loop_b.setValue(b_v)
                    wf.chk_wf_speed_up.setChecked(s_en)
                    wf.spn_wf_target_tempo.setValue(t_v)
            finally:
                self._syncing_ab_controls = False
        self._update_notation_ab_highlight()

    def save_ab_profile_for_current_piece(self, from_waterfall: bool = False):
        if not self.piece_data:
            QMessageBox.information(self, "Bilgi", "A-B döngü profili kaydetmek için önce bir parça yükleyin.")
            self.clear_all_focus()
            return
        inp = self.waterfall_view.inp_wf_ab_prof_name if (from_waterfall and hasattr(self, "waterfall_view")) else self.inp_edu_ab_prof_name
        pname = inp.text().strip()
        if not pname:
            cmb = self.waterfall_view.cmb_wf_ab_profile if (from_waterfall and hasattr(self, "waterfall_view")) else self.cmb_edu_ab_profile
            curr_t = cmb.currentText()
            if curr_t and not curr_t.startswith("—"):
                pname = curr_t
        if not pname:
            QMessageBox.information(self, "Bilgi", "Lütfen döngü profili için bir ad yazın (Örn: Giriş, Zor Pasaj).")
            self.clear_all_focus()
            return

        pk = self._get_current_piece_key()
        all_p = self.global_settings.setdefault("piece_ab_profiles", {})
        p_entry = all_p.setdefault(pk, {"active_profile": "", "profiles": {}, "last_state": {}})
        self.chk_edu_ab_loop.setChecked(True)
        if hasattr(self, "waterfall_view") and self.waterfall_view:
            self.waterfall_view.chk_wf_loop.setChecked(True)

        p_entry["profiles"][pname] = {
            "loop_enabled": True,
            "a": self.spn_edu_loop_a.value(),
            "b": self.spn_edu_loop_b.value(),
            "speed_up": self.chk_edu_speed_trainer.isChecked(),
            "target_tempo": self.spn_edu_target_tempo.value()
        }
        p_entry["active_profile"] = pname
        inp.clear()
        self.save_global_settings()
        self._load_ab_profiles_for_current_piece()
        self.clear_all_focus()

    def on_ab_profile_selected(self, from_waterfall: bool = False):
        if not self.piece_data:
            return
        cmb = self.waterfall_view.cmb_wf_ab_profile if (from_waterfall and hasattr(self, "waterfall_view")) else self.cmb_edu_ab_profile
        pname = cmb.currentText()
        pk = self._get_current_piece_key()
        all_p = self.global_settings.setdefault("piece_ab_profiles", {})
        p_entry = all_p.setdefault(pk, {"active_profile": "", "profiles": {}, "last_state": {}})
        if pname.startswith("—"):
            p_entry["active_profile"] = ""
            self.save_global_settings()
            self._update_notation_ab_highlight()
            self.clear_all_focus()
            return
        p_entry["active_profile"] = pname
        self.save_global_settings()
        self._load_ab_profiles_for_current_piece()
        self.clear_all_focus()

    def delete_ab_profile_for_current_piece(self, from_waterfall: bool = False):
        if not self.piece_data:
            return
        cmb = self.waterfall_view.cmb_wf_ab_profile if (from_waterfall and hasattr(self, "waterfall_view")) else self.cmb_edu_ab_profile
        pname = cmb.currentText()
        if not pname or pname.startswith("—"):
            return
        pk = self._get_current_piece_key()
        all_p = self.global_settings.get("piece_ab_profiles", {})
        p_entry = all_p.get(pk, {})
        profs = p_entry.get("profiles", {})
        if pname in profs:
            profs.pop(pname, None)
            if p_entry.get("active_profile") == pname:
                p_entry["active_profile"] = ""
            self.save_global_settings()
            self._load_ab_profiles_for_current_piece()
        self.clear_all_focus()

    def _save_all_ui_state_to_settings(self):
        try:
            self.global_settings["active_workspace_idx"] = int(self.workspace_stack.currentIndex())
            self.global_settings["active_settings_tab_idx"] = int(self.tabs.currentIndex())
            self.global_settings["active_profile_name"] = self.current_profile_name
            self.global_settings["perf_bpm"] = int(self.spn_bpm.value())
            self.global_settings["perf_signature"] = self.cmb_signature.currentText()
            if item := self.lst_recordings.currentItem():
                self.global_settings["last_selected_recording"] = item.data(Qt.ItemDataRole.UserRole) or ""
            self.global_settings["edu_mode_txt"] = self.cmb_edu_mode.currentText()
            self.global_settings["edu_hand_txt"] = self.cmb_edu_hand.currentText()
            self.global_settings["edu_pedal_txt"] = self.cmb_edu_pedal.currentText()
            self.global_settings["edu_tempo_pct"] = int(self.spn_edu_tempo_pct.value())
            self.global_settings["edu_root_txt"] = self.cmb_edu_root.currentText()
            self.global_settings["edu_octave"] = int(self.spn_edu_octave.value())
            self.global_settings["edu_type_txt"] = self.cmb_edu_type.currentText()
            self.global_settings["edu_dir_txt"] = self.cmb_edu_dir.currentText()
            self.global_settings["edu_ab_loop"] = bool(self.chk_edu_ab_loop.isChecked())
            self.global_settings["edu_loop_a"] = int(self.spn_edu_loop_a.value())
            self.global_settings["edu_loop_b"] = int(self.spn_edu_loop_b.value())
            self.global_settings["edu_speed_trainer"] = bool(self.chk_edu_speed_trainer.isChecked())
            self.global_settings["edu_target_tempo"] = int(self.spn_edu_target_tempo.value())
            if hasattr(self, "spn_note_tolerance"):
                self.global_settings["note_press_tolerance_ms"] = int(self.spn_note_tolerance.value())
            if hasattr(self, "waterfall_view") and self.waterfall_view:
                wf = self.waterfall_view
                self.global_settings["waterfall_lookahead_ms"] = int(wf.spn_lookahead.value())
                self.global_settings["waterfall_mode"] = int(wf.cmb_mode.currentIndex())
                self.global_settings["waterfall_hand"] = int(wf.cmb_hand.currentIndex())
                self.global_settings["waterfall_pedal"] = int(wf.cmb_pedal.currentIndex())
                self.global_settings["waterfall_tempo_pct"] = int(wf.spn_tempo.value())
            if hasattr(self, "dockable_sidebar") and not getattr(self, "_canvas_fullscreen_active", False):
                self.global_settings["sidebar_pinned"] = bool(self.dockable_sidebar.is_pinned)
            if hasattr(self, "dockable_top_bar") and not getattr(self, "_canvas_fullscreen_active", False):
                self.global_settings["top_bar_pinned"] = bool(self.dockable_top_bar.is_pinned)
            self.save_global_settings()
        except Exception as e:
            logger.warn(f"Durum kaydetme uyarısı: {e}")

    def _restore_saved_session_state(self):
        try:
            saved_prof = self.global_settings.get("active_profile_name", "Varsayılan")
            if saved_prof in self.profiles:
                self.cmb_profile.setCurrentText(saved_prof)

            self.spn_bpm.setValue(int(self.global_settings.get("perf_bpm", 120)))
            sig_txt = self.global_settings.get("perf_signature", "4/4")
            if self.cmb_signature.findText(sig_txt) >= 0:
                self.cmb_signature.setCurrentText(sig_txt)

            last_rec = self.global_settings.get("last_selected_recording", "")
            if last_rec:
                for i in range(self.lst_recordings.count()):
                    it = self.lst_recordings.item(i)
                    if it and it.data(Qt.ItemDataRole.UserRole) == last_rec:
                        self.lst_recordings.setCurrentRow(i)
                        break

            # Eğitim sekmesi tercihlerini geri yükle
            self.cmb_edu_hand.blockSignals(True)
            h_txt = self.global_settings.get("edu_hand_txt", "")
            if self.cmb_edu_hand.findText(h_txt) >= 0:
                self.cmb_edu_hand.setCurrentText(h_txt)
            self.cmb_edu_hand.blockSignals(False)

            self.cmb_edu_pedal.blockSignals(True)
            p_txt = self.global_settings.get("edu_pedal_txt", "")
            if self.cmb_edu_pedal.findText(p_txt) >= 0:
                self.cmb_edu_pedal.setCurrentText(p_txt)
            self.cmb_edu_pedal.blockSignals(False)

            tempo_v = int(self.global_settings.get("edu_tempo_pct", 100))
            self.spn_edu_tempo_pct.setValue(tempo_v)

            if hasattr(self, "spn_note_tolerance"):
                self.spn_note_tolerance.blockSignals(True)
                self.spn_note_tolerance.setValue(self.get_note_press_tolerance_ms())
                self.spn_note_tolerance.blockSignals(False)
            if hasattr(self, "waterfall_view") and self.waterfall_view and hasattr(self.waterfall_view, "canvas"):
                self.waterfall_view.canvas.tolerance_sec = self.get_note_press_tolerance_sec()

            self.cmb_edu_root.blockSignals(True)
            r_txt = self.global_settings.get("edu_root_txt", "C")
            if self.cmb_edu_root.findText(r_txt) >= 0:
                self.cmb_edu_root.setCurrentText(r_txt)
            self.cmb_edu_root.blockSignals(False)

            self.spn_edu_octave.blockSignals(True)
            self.spn_edu_octave.setValue(int(self.global_settings.get("edu_octave", 4)))
            self.spn_edu_octave.blockSignals(False)

            m_txt = self.global_settings.get("edu_mode_txt", "")
            if self.cmb_edu_mode.findText(m_txt) >= 0:
                self.cmb_edu_mode.blockSignals(True)
                self.cmb_edu_mode.setCurrentText(m_txt)
                self.cmb_edu_mode.blockSignals(False)
            self.on_edu_mode_changed(self.cmb_edu_mode.currentText())

            t_txt = self.global_settings.get("edu_type_txt", "")
            if self.cmb_edu_type.findText(t_txt) >= 0:
                self.cmb_edu_type.blockSignals(True)
                self.cmb_edu_type.setCurrentText(t_txt)
                self.cmb_edu_type.blockSignals(False)

            d_txt = self.global_settings.get("edu_dir_txt", "")
            if self.cmb_edu_dir.findText(d_txt) >= 0:
                self.cmb_edu_dir.blockSignals(True)
                self.cmb_edu_dir.setCurrentText(d_txt)
                self.cmb_edu_dir.blockSignals(False)

            self._syncing_ab_controls = True
            try:
                l_en = bool(self.global_settings.get("edu_ab_loop", False))
                la_v = int(self.global_settings.get("edu_loop_a", 1))
                lb_v = int(self.global_settings.get("edu_loop_b", 16))
                sp_en = bool(self.global_settings.get("edu_speed_trainer", False))
                tt_v = int(self.global_settings.get("edu_target_tempo", 100))
                self.chk_edu_ab_loop.setChecked(l_en)
                self.spn_edu_loop_a.setValue(la_v)
                self.spn_edu_loop_b.setValue(max(la_v + 1, lb_v))
                self.chk_edu_speed_trainer.setChecked(sp_en)
                self.spn_edu_target_tempo.setValue(tt_v)
                if hasattr(self, "waterfall_view") and self.waterfall_view:
                    wf = self.waterfall_view
                    wf.chk_wf_loop.setChecked(l_en)
                    wf.spn_wf_loop_a.setValue(la_v)
                    wf.spn_wf_loop_b.setValue(max(la_v + 1, lb_v))
                    wf.chk_wf_speed_up.setChecked(sp_en)
                    wf.spn_wf_target_tempo.setValue(tt_v)
            finally:
                self._syncing_ab_controls = False

            # En son içe aktarılan parçayı arka planda arayüzü dondurmadan yükle
            last_piece = self.global_settings.get("last_piece_path", "")
            if last_piece and os.path.exists(last_piece):
                QTimer.singleShot(600, lambda: self._load_piece_from_path(last_piece, switch_to_piece_mode=False, silent_warning=True))
            elif "Parça Çalışması" not in self.cmb_edu_mode.currentText() and "Kulak Eğitimi" not in self.cmb_edu_mode.currentText():
                self._refresh_scale_chord_notation_preview()

            # Sekme ve Çalışma Modunu geri yükle
            st_tab = int(np.clip(self.global_settings.get("active_settings_tab_idx", 0), 0, self.tabs.count() - 1))
            self.tabs.setCurrentIndex(st_tab)

            ws_idx = int(np.clip(self.global_settings.get("active_workspace_idx", 0), 0, 3))
            if 0 <= ws_idx < len(self.sidebar_buttons):
                self.sidebar_buttons[ws_idx].setChecked(True)
            self.switch_workspace_mode(ws_idx)
        except Exception as e:
            logger.warn(f"Oturum durumu geri yükleme uyarısı: {e}")

    def _save_splitter_states(self):
        if hasattr(self, "main_splitter"):
            self.global_settings["splitter_main_v"] = self.main_splitter.sizes()
        if hasattr(self, "horizontal_main_splitter"):
            self.global_settings["splitter_main_h"] = self.horizontal_main_splitter.sizes()
        if hasattr(self, "edu_splitter") and getattr(self, "dockable_edu_left", None) and self.dockable_edu_left.is_pinned:
            s_sizes = self.edu_splitter.sizes()
            if len(s_sizes) == 2 and s_sizes[0] > 0 and s_sizes[1] > 0:
                self.global_settings["splitter_edu_h"] = [min(320, s_sizes[0]), s_sizes[1]]
        self.save_global_settings()

    def confirm_listening(self, level):
        val = self.calibration_rows[level]['current_val']
        if val is None:
            return
        if hasattr(self, "calib_graph"):
            self.calib_graph.set_node_x(level, int(val))
            self.calib_graph.export_to_profile_dict(self.calib_profile_data)
            self._refresh_calib_ui()
        else:
            self.calib_profile_data[level] = val
        self.calibration_step = None
        self.build_velocity_map()
        self.lbl_calib_status.setText("Değer onaylandı ve grafiğe işlendi. Diğer kademelere veya kaydetmeye geçebilirsiniz.")
        self.lbl_calib_status.setStyleSheet("color: #06d6a0; font-weight: bold;")
        for l, widgets in self.calibration_rows.items():
            widgets['listen_btn'].setEnabled(True)
            widgets['confirm_btn'].setEnabled(False)

    def apply_calibration(self):
        self.save_calib_profile(self.current_calib_profile_name)
        self.build_velocity_map()
        QMessageBox.information(self, "Başarılı", f"'{self.current_calib_profile_name}' kalibrasyonu uygulandı.")
        self.clear_all_focus()

    def refresh_midi_in_ports(self):
        self.cmb_midi_in.blockSignals(True)
        self.cmb_midi_in.clear()
        if not self.midi_in:
            try:
                self.midi_in = rtmidi.MidiIn()
                self.midi_in.set_callback(self.midi_in_callback)
            except Exception:
                pass
        ports = ["Yok"]
        if self.midi_in:
            ports.extend(self.midi_in.get_ports())
        self.cmb_midi_in.addItems(ports)
        saved = self.global_settings.get("midi_in_port_name", "Yok")
        if saved in ports:
            self.cmb_midi_in.setCurrentText(saved)
        self.cmb_midi_in.blockSignals(False)

    def select_midi_in_port(self, port_name):
        self.global_settings["midi_in_port_name"] = port_name
        self.save_global_settings()
        if self.midi_in:
            self.midi_in.close_port()
            if port_name != "Yok":
                ports = self.midi_in.get_ports()
                if port_name in ports:
                    self.midi_in.open_port(ports.index(port_name))
        self.clear_all_focus()

    def midi_in_callback(self, event, data=None):
        msg, dt = event
        if len(msg) >= 3:
            status = msg[0] & 0xF0
            if status == 0x90 and msg[2] > 0:
                self.midi_note_on_signal.emit(msg[1], msg[2])
            elif status == 0x80 or (status == 0x90 and msg[2] == 0):
                self.midi_note_off_signal.emit(msg[1])
            elif status == 0xB0:
                self.midi_cc_signal.emit(msg[1], msg[2])

    @pyqtSlot(int, int)
    def on_midi_cc(self, cc: int, val: int):
        if self.custom_driver.active:
            self.custom_driver.set_cc(cc, val)
        self.send_raw_midi([0xB0, cc, val])
        if self.is_recording:
            self.recorded_events.append({"time": time.perf_counter() - self.record_start_time, "type": "cc", "cc": cc, "val": val})
        for p_type, cfg in self.global_settings["pedals"].items():
            if cfg["cc"] == cc:
                is_on = (val >= 6)
                self.pedal_states[p_type] = is_on
                self.update_pedal_indicator_ui(p_type, is_on, val / 127.0)
                if self.edu_active:
                    self._process_education_pedal_input(p_type, is_on, val)
                if hasattr(self, "waterfall_view") and self.waterfall_view:
                    self.waterfall_view.on_user_pedal_event(p_type, is_on)

    @pyqtSlot(int, int)
    def on_midi_note_on(self, note, velocity):
        calibrated_vel = int(self.velocity_map[velocity])
        if hasattr(self, "calib_graph"):
            self.calib_graph.set_last_hit(velocity, calibrated_vel)
        if self.calibration_step:
            self.calibration_rows[self.calibration_step]['current_val'] = velocity
            self.calibration_rows[self.calibration_step]['val_lbl'].setText(str(velocity))
        else:
            final_vel = self.apply_midi_velocity_offsets(note, calibrated_vel)
            self.trigger_note(note, True, custom_vel=final_vel)

    @pyqtSlot(int)
    def on_midi_note_off(self, note):
        if not self.calibration_step:
            self.trigger_note(note, False)

    def toggle_metronome(self, checked):
        if checked:
            self.metronome.bpm = self.spn_bpm.value()
            self.metronome.start()
            self.metro_ui_timer.start(40)
            self.btn_metro_toggle.setText("Metronomu Durdur")
        else:
            self.metro_ui_timer.stop()
            self.metronome.stop()
            self.btn_metro_toggle.setText("Metronomu Başlat")
            self.lbl_metro_beat.setText("Vuruş: -")
        self.clear_all_focus()

    def on_bpm_changed(self, val):
        self.metronome.bpm = val

    def on_sig_changed(self, txt):
        self.metronome.beats_per_bar = int(txt.split("/")[0])
        self.clear_all_focus()

    def poll_metronome_beat(self):
        if self.metronome.stream is not None:
            self.lbl_metro_beat.setText(f"Vuruş: {self.metronome.current_beat} / {self.metronome.beats_per_bar}")

    def open_external_file_in_performance(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "MIDI veya MusicXML Dosyası Aç", PIECES_DIR,
            "Desteklenen Dosyalar (*.mid *.midi *.xml *.musicxml *.mxl)"
        )
        if not path:
            self.clear_all_focus()
            return
        ext = os.path.splitext(path)[1].lower()
        target_dir = PIECES_DIR if ext in (".xml", ".musicxml", ".mxl") else RECORDINGS_DIR
        os.makedirs(target_dir, exist_ok=True)
        dst = os.path.join(target_dir, os.path.basename(path))
        if os.path.abspath(path) != os.path.abspath(dst):
            try:
                shutil.copy2(path, dst)
            except Exception:
                dst = path
        self.refresh_recordings_list_ui(select_filename=os.path.basename(dst))
        self.on_recording_selected_from_list()
        self.clear_all_focus()

    def refresh_recordings_list_ui(self, select_filename=None):
        self.lst_recordings.blockSignals(True)
        self.lst_recordings.clear()
        valid_exts = (".mid", ".midi", ".xml", ".musicxml", ".mxl")
        for folder, icon in [(RECORDINGS_DIR, "🎵"), (PIECES_DIR, "🎼")]:
            if not os.path.exists(folder):
                continue
            files = sorted([f for f in os.listdir(folder) if f.lower().endswith(valid_exts)], reverse=True)
            for fname in files:
                full_p = os.path.join(folder, fname)
                item = QListWidgetItem(f"{icon} {fname}")
                item.setData(Qt.ItemDataRole.UserRole, full_p)
                self.lst_recordings.addItem(item)
                if select_filename and fname == select_filename:
                    self.lst_recordings.setCurrentItem(item)
        self.lst_recordings.blockSignals(False)
        if self.lst_recordings.count() > 0 and not self.lst_recordings.currentItem():
            self.lst_recordings.setCurrentRow(0)
            self.on_recording_selected_from_list()

    def on_recording_selected_from_list(self):
        if not (item := self.lst_recordings.currentItem()):
            return
        raw_role = item.data(Qt.ItemDataRole.UserRole)
        fpath = raw_role if os.path.isabs(str(raw_role)) else os.path.join(RECORDINGS_DIR, str(raw_role))
        self.recorded_events = []
        if os.path.exists(fpath):
            fname = os.path.basename(fpath)
            self.lbl_rec_status.setText(f"⏳ Çözümleniyor: {fname}...")
            if hasattr(self, "_rec_loader_thread") and self._rec_loader_thread:
                try:
                    self._rec_loader_thread.piece_ready.disconnect()
                    self._rec_loader_thread.piece_error.disconnect()
                except Exception:
                    pass
                if self._rec_loader_thread.isRunning():
                    try:
                        self._rec_loader_thread.cancel()
                        self._rec_loader_thread.quit()
                        self._rec_loader_thread.wait(100)
                    except Exception:
                        pass

            if not hasattr(self, "_rec_load_token"):
                self._rec_load_token = 0
            self._rec_load_token += 1
            current_token = self._rec_load_token

            thread = PieceLoaderThread(fpath, quantize_ms=45)
            def on_done(parsed, p=fpath, tok=current_token):
                if getattr(self, "_rec_load_token", 0) != tok:
                    return
                self.recorded_events = parsed.get("events", [])
                self.lbl_rec_status.setText(f"Hazır: {os.path.basename(p)} ({len(self.recorded_events)} olay)")
            def on_fail(err, p=fpath, tok=current_token):
                if getattr(self, "_rec_load_token", 0) != tok:
                    return
                logger.error(f"Dosya Okuma Hatası: {err}")
                self.lbl_rec_status.setText(f"Okuma hatası: {os.path.basename(p)}")
            thread.piece_ready.connect(on_done)
            thread.piece_error.connect(on_fail)
            self._rec_loader_thread = thread
            thread.start()

    def rename_selected_recording(self):
        if not (item := self.lst_recordings.currentItem()) or not (new_name := self.inp_rec_name.text().strip()):
            return
        raw_role = item.data(Qt.ItemDataRole.UserRole)
        fpath = raw_role if os.path.isabs(str(raw_role)) else os.path.join(RECORDINGS_DIR, str(raw_role))
        if not os.path.exists(fpath):
            return
        ext = os.path.splitext(fpath)[1]
        parent_dir = os.path.dirname(fpath)
        safe_fname = "".join(c for c in new_name if c.isalnum() or c in (" ", "_", "-")).strip()
        if not safe_fname.lower().endswith(ext.lower()):
            safe_fname += ext
        dst = os.path.join(parent_dir, safe_fname)
        try:
            os.rename(fpath, dst)
            self.inp_rec_name.clear()
            self.refresh_recordings_list_ui(select_filename=safe_fname)
        except Exception as e:
            QMessageBox.warning(self, "Hata", f"Hata: {e}")
        self.clear_all_focus()

    def delete_selected_recording(self):
        if not (item := self.lst_recordings.currentItem()):
            return
        raw_role = item.data(Qt.ItemDataRole.UserRole)
        fpath = raw_role if os.path.isabs(str(raw_role)) else os.path.join(RECORDINGS_DIR, str(raw_role))
        if os.path.exists(fpath):
            try:
                os.remove(fpath)
                self.recorded_events.clear()
                self.refresh_recordings_list_ui()
                self.lbl_rec_status.setText("Dosya silindi.")
            except Exception:
                pass
        self.clear_all_focus()

    def _write_smf_to_disk(self, filepath):
        mid = mido.MidiFile(ticks_per_beat=480)
        track = mido.MidiTrack()
        mid.tracks.append(track)
        track.append(mido.MetaMessage('set_tempo', tempo=500000, time=0))
        last_ticks = 0
        for ev in sorted(self.recorded_events, key=lambda x: x["time"]):
            abs_ticks = int(ev["time"] * 960)
            delta = max(0, abs_ticks - last_ticks)
            last_ticks = abs_ticks
            if ev["type"] == "note_on":
                track.append(mido.Message('note_on', note=ev["note"], velocity=ev["vel"], time=delta))
            elif ev["type"] == "note_off":
                track.append(mido.Message('note_off', note=ev["note"], velocity=0, time=delta))
            elif ev["type"] == "cc":
                track.append(mido.Message('control_change', control=ev["cc"], value=ev["val"], time=delta))
        mid.save(filepath)

    def toggle_recording(self, checked):
        if checked:
            self.stop_playback()
            self.recorded_events.clear()
            self.record_start_time = time.perf_counter()
            for p_type, is_on in self.pedal_states.items():
                if self.global_settings["pedals"][p_type].get("active", True):
                    self.recorded_events.append({"time": 0.0, "type": "cc", "cc": self.global_settings["pedals"][p_type]["cc"], "val": self.global_settings["pedals"][p_type]["val_on"] if is_on else self.global_settings["pedals"][p_type]["val_off"]})
            self.is_recording = True
            self.btn_rec.setText("■ Kaydı Bitir")
            self.lbl_rec_status.setText("🔴 SMF Formatında Kayıt alınıyor...")
        else:
            self.is_recording = False
            self.btn_rec.setText("● Yeni Kayıt")
            if any(e["type"] == "note_on" for e in self.recorded_events):
                end_time = time.perf_counter() - self.record_start_time
                for n in range(21, 109):
                    if n in self.piano_widget.active_notes:
                        self.recorded_events.append({"time": end_time, "type": "note_off", "note": n, "vel": 0})
                custom_title = self.inp_rec_name.text().strip()
                safe_fname = "".join(c for c in (custom_title if custom_title else f"Kayit_{datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}") if c.isalnum() or c in (" ", "_", "-")).strip() + ".mid"
                try:
                    self._write_smf_to_disk(os.path.join(RECORDINGS_DIR, safe_fname))
                    self.inp_rec_name.clear()
                    self.refresh_recordings_list_ui(select_filename=safe_fname)
                    self.lbl_rec_status.setText(f"SMF Olarak Kaydedildi: {safe_fname}")
                except Exception as e:
                    logger.error(f"SMF Yazma Hatası: {e}")
            else:
                self.lbl_rec_status.setText("Kayıt iptal edildi.")
        self.clear_all_focus()

    def play_recorded(self):
        if not self.recorded_events:
            self.on_recording_selected_from_list()
        if not self.recorded_events:
            return
        if self.custom_driver.active:
            self.custom_driver.prewarm_notes(e["note"] for e in self.recorded_events if e.get("type") == "note_on")
        speed_ratio = self.get_current_tempo_ratio() if hasattr(self, "get_current_tempo_ratio") else 1.0
        pct = int(speed_ratio * 100)
        self.perf_playback_paused = False
        self.perf_playback_offset_sec = 0.0
        if hasattr(self, "btn_pause_perf"):
            self.btn_pause_perf.setText("⏸ Duraklat")
        self.lbl_rec_status.setText(f"▶ Oynatılıyor (Tempo: %{pct})...")
        self._start_pedal_bars_for_playback(self.recorded_events, speed_ratio, start_offset=0.0)
        self.sequencer.start_playback(self.recorded_events, speed_ratio=speed_ratio, start_offset=0.0)
        self.clear_all_focus()

    def _clean_all_hanging_voices(self):
        self._release_all_auto_hand_notes()
        self.piano_widget.active_notes.clear()
        self.piano_widget.request_redraw()
        self.custom_driver.panic_all_notes_off()
        self.send_raw_midi([0xB0, 123, 0])
        self.send_raw_midi([0xB0, 120, 0])
        for p_type, cfg in self.global_settings["pedals"].items():
            if cfg["mode"] == "hold" and p_type not in self.physical_pedal_keys_down:
                self.pedal_states[p_type] = False
                if self.custom_driver.active:
                    self.custom_driver.set_cc(cfg["cc"], cfg["val_off"])
                self.send_raw_midi([0xB0, cfg["cc"], cfg["val_off"]])
                self.update_pedal_indicator_ui(p_type, False, 0.0)
            else:
                is_on = self.pedal_states[p_type]
                val = cfg["val_on"] if is_on else cfg["val_off"]
                if self.custom_driver.active:
                    self.custom_driver.set_cc(cfg["cc"], val)
                self.send_raw_midi([0xB0, cfg["cc"], val])
                self.update_pedal_indicator_ui(p_type, is_on, (val / 127.0) if is_on else 0.0)

    def stop_playback(self):
        self.sequencer.stop_playback(reset_pause=True)
        self.pedal_playback_timer.stop()
        self.edu_preview_playing = False
        self.edu_preview_paused = False
        self.perf_playback_paused = False
        self.perf_playback_offset_sec = 0.0
        if hasattr(self, "btn_edu_preview"):
            self.btn_edu_preview.setText("🔊 Örnek Dinle")
        if hasattr(self, "btn_edu_pause"):
            self.btn_edu_pause.setText("⏸️ Duraklat")
        if hasattr(self, "btn_pause_perf"):
            self.btn_pause_perf.setText("⏸ Duraklat")
        self._clean_all_hanging_voices()
        self._reset_all_pedal_edu_visuals()
        self.lbl_rec_status.setText("■ Durduruldu.")
        self.clear_all_focus()

    def on_sequencer_finished(self):
        self.pedal_playback_timer.stop()
        self.piano_widget.active_notes.clear()
        self.piano_widget.request_redraw()
        self._clean_all_hanging_voices()
        self._reset_all_pedal_edu_visuals()
        self.perf_playback_paused = False
        self.perf_playback_offset_sec = 0.0
        if hasattr(self, "btn_pause_perf"):
            self.btn_pause_perf.setText("⏸ Duraklat")
        self.lbl_rec_status.setText("Oynatma tamamlandı.")
        if getattr(self, "edu_preview_playing", False):
            self.edu_preview_playing = False
            self.edu_preview_paused = False
            self.edu_preview_offset_sec = 0.0
            self.piece_step_idx = 0
            if hasattr(self, "btn_edu_preview"):
                self.btn_edu_preview.setText("🔊 Örnek Dinle")
            if hasattr(self, "btn_edu_pause"):
                self.btn_edu_pause.setText("⏸️ Duraklat")

    def export_wav_smart(self):
        if not self.recorded_events:
            self.on_recording_selected_from_list()
        if not self.recorded_events:
            return
        out_wav, _ = QFileDialog.getSaveFileName(self, "WAV Kaydet", "performans.wav", "WAV (*.wav)")
        if not out_wav:
            return
        if self.global_settings.get("driver_mode", "custom_synth") == "sfizz_builtin" and os.path.exists(self.inp_sfz_path.text().strip()) and shutil.which("sfizz_render"):
            item = self.lst_recordings.currentItem()
            mid_file = os.path.join(RECORDINGS_DIR, item.data(Qt.ItemDataRole.UserRole)) if item else None
            if not mid_file or not os.path.exists(mid_file):
                self._write_smf_to_disk((mid_file := os.path.join(CONFIG_DIR, "temp_export.mid")))
            if subprocess.run(["sfizz_render", "--sfz", self.inp_sfz_path.text().strip(), "--midi", mid_file, "--wav", out_wav], capture_output=True, text=True).returncode == 0:
                try:
                    audio_data, sr_wav = sf.read(out_wav, dtype='float32', always_2d=True)
                    mix_l = np.ascontiguousarray(audio_data[:, 0], dtype=np.float32)
                    mix_r = np.ascontiguousarray(audio_data[:, 1] if audio_data.shape[1] > 1 else audio_data[:, 0], dtype=np.float32)
                    self.custom_driver.fx_rack.set_samplerate(sr_wav)
                    self.custom_driver.fx_rack.process_stereo_inplace(mix_l, mix_r, reset=True)
                    sf.write(out_wav, np.column_stack((mix_l, mix_r)), sr_wav)
                except Exception as e:
                    logger.warn(f"SFZ WAV Pedalboard post-process uyarısı: {e}")
                QMessageBox.information(self, "Başarılı", f"SFZ + Pedalboard FX ile aktarıldı:\n{out_wav}")
                return
        self.lbl_rec_status.setText("WAV işleniyor...")
        QApplication.processEvents()
        if self.custom_driver.render_events_offline_to_wav(self.recorded_events, out_wav):
            self.lbl_rec_status.setText(f"Dışa aktarıldı: {os.path.basename(out_wav)}")
            QMessageBox.information(self, "Başarılı", f"Dosya oluşturuldu:\n{out_wav}")

    def _get_pulse_default_monitor(self):
        try:
            if (res := subprocess.run(["pactl", "get-default-sink"], capture_output=True, text=True)).returncode == 0 and res.stdout.strip():
                return f"{res.stdout.strip()}.monitor"
        except Exception:
            pass
        return None

    def export_wav_live_carla(self):
        if not self.recorded_events:
            self.on_recording_selected_from_list()
        if not self.recorded_events:
            return
        out_wav, _ = QFileDialog.getSaveFileName(self, "Canlı Çıkışı Kaydet", "canli_performans.wav", "WAV (*.wav)")
        if not out_wav:
            return
        duration = self.recorded_events[-1]["time"] + 2.0
        self.lbl_rec_status.setText(f"Canlı kaydediliyor ({duration:.1f} sn)...")
        QApplication.processEvents()
        if self.custom_driver.active:
            self.custom_driver.recorded_chunks.clear()
            self.custom_driver.recording_audio = True
            self.sequencer.start_playback(self.recorded_events)
            def finish_internal_live():
                self.custom_driver.recording_audio = False
                if self.custom_driver.recorded_chunks:
                    sf.write(out_wav, np.concatenate(self.custom_driver.recorded_chunks, axis=0), self.custom_driver.sr)
                    self.lbl_rec_status.setText(f"Kaydedildi: {os.path.basename(out_wav)}")
            QTimer.singleShot(int(duration * 1000) + 300, finish_internal_live)
            return
        if (monitor_src := self._get_pulse_default_monitor()) and shutil.which("parec"):
            raw_file = os.path.join(CONFIG_DIR, "temp_capture.raw")
            parec_proc = subprocess.Popen(["parec", f"--device={monitor_src}", "--format=float32le", "--rate=44100", "--channels=2", raw_file])
            self.sequencer.start_playback(self.recorded_events)
            def finish_parec():
                parec_proc.terminate()
                parec_proc.wait()
                if os.path.exists(raw_file):
                    if len(data := np.fromfile(raw_file, dtype=np.float32)) > 0:
                        sf.write(out_wav, data.reshape(-1, 2), 44100)
                    os.remove(raw_file)
                    self.lbl_rec_status.setText(f"Kaydedildi: {os.path.basename(out_wav)}")
            QTimer.singleShot(int(duration * 1000) + 300, finish_parec)
        else:
            QMessageBox.warning(self, "Bilgi", "Linux 'parec' gerekir.")

    def browse_sfz_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "SFZ Seç", "", "SFZ Dosyaları (*.sfz)")
        if path:
            self.inp_sfz_path.setText(path)
            self.global_settings["sfz_path"] = path
            self.save_global_settings()
            if self.global_settings.get("driver_mode") == "sfizz_builtin":
                self.switch_driver_easy("sfizz_builtin")
        self.clear_all_focus()

    def _route_sfizz_through_pedalboard_bridge(self):
        if not (IS_LINUX and self.sfizz_process and self.sfizz_process.poll() is None):
            return
        target_label = self.cmb_audio_target.currentText()
        info = self.unified_audio_outputs.get(target_label, {"pa_sink": None, "pw_left": None, "pw_right": None, "sd_dev": None})
        bridge_ok = False
        if hasattr(self, "sfizz_fx_bridge") and self.sfizz_fx_bridge is not None:
            if not self.sfizz_fx_bridge.active:
                bridge_ok = self.sfizz_fx_bridge.start(device=info.get("sd_dev"), pa_sink=info.get("pa_sink"))
            else:
                bridge_ok = True

        import shutil
        if not shutil.which("pw-link"):
            return
        try:
            import subprocess
            in_ports = [l.strip() for l in subprocess.check_output(["pw-link", "-i"], text=True, stderr=subprocess.DEVNULL).splitlines() if l.strip()]
            out_ports = [l.strip() for l in subprocess.check_output(["pw-link", "-o"], text=True, stderr=subprocess.DEVNULL).splitlines() if l.strip()]
            sfz_out_l = next((p for p in out_ports if "PianoStudioPro_SFZ" in p and any(p.endswith(s) for s in ["output_1", "out_1", "_fl"])), "PianoStudioPro_SFZ:output_1")
            sfz_out_r = next((p for p in out_ports if "PianoStudioPro_SFZ" in p and any(p.endswith(s) for s in ["output_2", "out_2", "_fr"])), "PianoStudioPro_SFZ:output_2")

            sink_in_l = next((p for p in in_ports if SfizzPedalboardBridge.SINK_NAME in p and any(p.endswith(s) for s in ["playback_FL", "input_1", "in_1", "_fl"])), None)
            sink_in_r = next((p for p in in_ports if SfizzPedalboardBridge.SINK_NAME in p and any(p.endswith(s) for s in ["playback_FR", "input_2", "in_2", "_fr"])), None)
            if not sink_in_l:
                sink_in_l = next((p for p in in_ports if "PianoStudioPro_FX_Bridge" in p and any(p.endswith(s) for s in ["input_1", "in_1", "_fl", "capture_1"])), None)
                sink_in_r = next((p for p in in_ports if "PianoStudioPro_FX_Bridge" in p and any(p.endswith(s) for s in ["input_2", "in_2", "_fr", "capture_2"])), None)

            if bridge_ok and sink_in_l and sink_in_r:
                for p in in_ports:
                    if p not in (sink_in_l, sink_in_r):
                        subprocess.run(["pw-link", "-d", sfz_out_l, p], stderr=subprocess.DEVNULL)
                        subprocess.run(["pw-link", "-d", sfz_out_r, p], stderr=subprocess.DEVNULL)
                subprocess.run(["pw-link", sfz_out_l, sink_in_l], stderr=subprocess.DEVNULL)
                subprocess.run(["pw-link", sfz_out_r, sink_in_r], stderr=subprocess.DEVNULL)
                if hasattr(self, "lbl_driver_badge"):
                    self.lbl_driver_badge.setText("🎼 Aktif: SFZ + 🎛️ Pedalboard FX")
            elif info.get("pw_left") and info.get("pw_right"):
                subprocess.run(["pw-link", sfz_out_l, info["pw_left"]], stderr=subprocess.DEVNULL)
                subprocess.run(["pw-link", sfz_out_r, info["pw_right"]], stderr=subprocess.DEVNULL)
        except Exception:
            pass

    def _verify_and_autoconnect_sfizz(self):
        if not self.sfizz_process:
            return
        if self.sfizz_process.poll() is not None:
            self._stop_sfizz_cleanly()
            err_detail = ""
            if os.path.exists(SFIZZ_LOG_PATH):
                try:
                    with open(SFIZZ_LOG_PATH, "r", encoding="utf-8", errors="ignore") as f:
                        err_detail = f.read().strip()[-400:]
                except Exception:
                    pass
            QMessageBox.critical(self, "Hata", f"sfizz kapandı.\n\nDetay:\n{err_detail}")
            self.switch_driver_easy("custom_synth")
            return
        self.lbl_driver_badge.setText("🎼 Aktif: SFZ + 🎛️ Pedalboard FX")
        self.lbl_driver_badge.setStyleSheet("background-color: #06d6a0; color: #000; padding: 4px 10px; border-radius: 4px; font-weight: bold;")
        self.refresh_audio_targets_ui()
        self.apply_global_audio_output()
        self.cmb_midi_port.blockSignals(True)
        self.cmb_midi_port.clear()
        ports = self.get_midi_ports()
        self.cmb_midi_port.addItems(ports)
        if sfz_port_found := next((p for p in ports if "PianoStudioPro_SFZ" in p or "sfizz" in p.lower()), None):
            self.cmb_midi_port.setCurrentText(sfz_port_found)
            self.select_midi_port(sfz_port_found)
        elif shutil.which("pw-link"):
            try:
                out_links = subprocess.check_output(["pw-link", "-o"], text=True).splitlines()
                in_links = subprocess.check_output(["pw-link", "-i"], text=True).splitlines()
                if (midi_src := next((l for l in out_links if "PianoStudio_Out" in l), None)) and (midi_dst := next((l for l in in_links if "PianoStudioPro_SFZ" in l and "input" in l), None)):
                    subprocess.run(["pw-link", midi_src.strip(), midi_dst.strip()], stderr=subprocess.DEVNULL)
            except Exception:
                pass
        self.cmb_midi_port.blockSignals(False)
        self._sync_pedals_to_active_engine()
        self._route_sfizz_through_pedalboard_bridge()

    def export_user_data_zip(self):
        self._save_all_ui_state_to_settings()
        default_name = f"PianoStudioPro_Yedek_{datetime.datetime.now().strftime('%Y-%m-%d_%H-%M')}.zip"
        out_zip, _ = QFileDialog.getSaveFileName(
            self, "Tüm Kullanıcı Verilerini Yedekle (.zip)", default_name, "ZIP Arşivi (*.zip)"
        )
        if not out_zip:
            self.clear_all_focus()
            return
        if not out_zip.lower().endswith(".zip"):
            out_zip += ".zip"
        try:
            target_subdirs = ["profiles", "calibration_profiles", "sound_profiles", "fx_profiles", "recordings", "pieces", "scenes"]
            with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
                settings_file = os.path.join(CONFIG_DIR, "global_settings.json")
                if os.path.exists(settings_file):
                    zf.write(settings_file, arcname="global_settings.json")
                for sub in target_subdirs:
                    sub_path = os.path.join(CONFIG_DIR, sub)
                    if os.path.isdir(sub_path):
                        for root, _, files in os.walk(sub_path):
                            for f in files:
                                full_p = os.path.join(root, f)
                                rel_p = os.path.relpath(full_p, CONFIG_DIR)
                                zf.write(full_p, arcname=rel_p)
            QMessageBox.information(
                self, "Yedekleme Başarılı",
                f"Tüm profiller, kayıtlar, parçalar ve ayarlar başarıyla yedeklendi:\n{out_zip}"
            )
        except Exception as e:
            logger.error(f"Yedekleme hatası: {e}")
            QMessageBox.critical(self, "Yedekleme Hatası", f"Yedek dosyası oluşturulamadı:\n{e}")
        self.clear_all_focus()

    def import_user_data_zip(self):
        in_zip, _ = QFileDialog.getOpenFileName(
            self, "Yedeklenmiş Kullanıcı Verilerini İçe Aktar (.zip)", "", "ZIP Arşivi (*.zip)"
        )
        if not in_zip or not os.path.exists(in_zip):
            self.clear_all_focus()
            return
        ans = QMessageBox.question(
            self, "Verileri İçe Aktar",
            "Seçilen yedek arşivindeki profiller, kayıtlar, parçalar ve ayarlar mevcut verilerinizin üzerine aktarılacak.\nDevam etmek istiyor musunuz?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if ans != QMessageBox.StandardButton.Yes:
            self.clear_all_focus()
            return
        try:
            allowed_roots = {"global_settings.json", "profiles", "calibration_profiles", "sound_profiles", "fx_profiles", "recordings", "pieces", "scenes"}
            with zipfile.ZipFile(in_zip, "r") as zf:
                for member in zf.namelist():
                    norm_m = os.path.normpath(member)
                    if norm_m.startswith("..") or os.path.isabs(norm_m):
                        continue
                    top_part = norm_m.replace("\\", "/").split("/")[0]
                    if top_part in allowed_roots:
                        zf.extract(member, CONFIG_DIR)

            self.global_settings = self.load_global_settings()
            self.profiles = self.scan_profiles()
            self.cmb_profile.blockSignals(True)
            self.cmb_profile.clear()
            self.cmb_profile.addItems(self.profiles)
            self.cmb_profile.blockSignals(False)

            self.calib_profiles = self.scan_calib_profiles()
            self.cmb_calib_profile.blockSignals(True)
            self.cmb_calib_profile.clear()
            self.cmb_calib_profile.addItems(self.calib_profiles)
            self.cmb_calib_profile.blockSignals(False)

            if hasattr(self, "cmb_sound_profile"):
                self.cmb_sound_profile.blockSignals(True)
                self.cmb_sound_profile.clear()
                self.cmb_sound_profile.addItems(self.scan_sound_profiles())
                self.cmb_sound_profile.blockSignals(False)

            if hasattr(self, "cmb_fx_profile"):
                self.cmb_fx_profile.blockSignals(True)
                self.cmb_fx_profile.clear()
                self.cmb_fx_profile.addItems(self.scan_fx_profiles())
                self.cmb_fx_profile.blockSignals(False)

            self.refresh_recordings_list_ui()
            self.refresh_pieces_library_ui()
            self._restore_saved_session_state()
            QMessageBox.information(self, "İçe Aktarma Tamamlandı", "Yedek verileri başarıyla geri yüklendi ve stüdyoya uygulandı.")
        except Exception as e:
            logger.error(f"İçe aktarma hatası: {e}")
            QMessageBox.critical(self, "İçe Aktarma Hatası", f"Yedek arşivi geri yüklenemedi:\n{e}")
        self.clear_all_focus()

    def show_evdev_warning(self):
        if IS_LINUX:
            QMessageBox.warning(self, "Evdev Yetki Uyarısı", "Klavye donanımına erişilemedi.\n'input' grubuna ekleyin: sudo usermod -aG input $USER")

    def closeEvent(self, event):
        self._save_all_ui_state_to_settings()
        self.metro_ui_timer.stop()
        self.metronome.stop()
        self.custom_driver.stop()
        self.sequencer.stop_playback()
        self.kb_bridge.stop()
        self._stop_sfizz_cleanly()
        if self.midi_in:
            self.midi_in.close_port()
        event.accept()

if __name__ == "__main__":
    try:
        app = QApplication(sys.argv)
        splash = StudioStartupSplashScreen()
        splash.show()
        splash.raise_()
        app.processEvents()
        splash.set_progress(10, "⚡ Motor ve sanal ortam başlatılıyor...")

        win = PianoStudioPro(splash_ref=splash)
        splash.set_progress(100, "✨ Piyano Stüdyosu Hazır!")
        app.processEvents()

        # Uygulama asla tam ekran modunda başlamasın
        win.setWindowState(Qt.WindowState.WindowNoState)
        win.showNormal()
        win.raise_()
        app.processEvents()
        splash.finish(win)
        sys.exit(app.exec())
    except Exception:
        exc_t, exc_v, exc_tb = sys.exc_info()
        err_txt = format_crash_with_locals(exc_t, exc_v, exc_tb)
        logger.error(f"Kritik Çökme:\n{err_txt}")
        if sentry_sdk is not None and SENTRY_DSN:
            try:
                sentry_sdk.capture_exception((exc_t, exc_v, exc_tb))
            except Exception:
                pass
        print("\n[!] UYGULAMA HATASI:\n", err_txt)
