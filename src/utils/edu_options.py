"""Canonical key <-> i18n mappings and QComboBox helpers for education mode selectors."""

from __future__ import annotations

from typing import Any, Sequence, Tuple

from src.utils.i18n import t

OptionSpec = Tuple[str, str]

EDU_MODE_OPTIONS: Tuple[OptionSpec, ...] = (
    ("Parça Çalışması: Beklemeli (Adım Adım)", "edu_opts.mode_piece_waiting"),
    ("Parça Çalışması: Akıcı Eşlik (Canlı Akış)", "edu_opts.mode_piece_flowing"),
    ("Gam Çalışması (Sıralı)", "edu_opts.mode_scale"),
    ("Akor Çalışması (Eşzamanlı)", "edu_opts.mode_chord"),
    ("Rastgele Gam Sınavı (Quiz)", "edu_opts.mode_quiz_scale"),
    ("Rastgele Akor Sınavı (Quiz)", "edu_opts.mode_quiz_chord"),
    ("👂 Kulak Eğitimi: Aralık Bulma (Interval)", "edu_opts.mode_ear_interval"),
    ("👂 Kulak Eğitimi: Akor Tanıma (Chord Ear)", "edu_opts.mode_ear_chord"),
    ("👂 Kulak Eğitimi: Melodi Tekrarı (Melodic)", "edu_opts.mode_ear_melody"),
)

EDU_HAND_OPTIONS: Tuple[OptionSpec, ...] = (
    ("İki El Birlikte (Tam)", "edu_opts.hand_both"),
    ("Sadece Sağ El (Sol Otomatik)", "edu_opts.hand_right"),
    ("Sadece Sol El (Sağ Otomatik)", "edu_opts.hand_left"),
)

EDU_PEDAL_OPTIONS: Tuple[OptionSpec, ...] = (
    ("Pedal Rehberi (Görsel + Serbest)", "edu_opts.pedal_guide"),
    ("Pedal Zorunlu (Pedala Basmayı Bekle)", "edu_opts.pedal_required"),
    ("Otomatik Pedal (Program Basar)", "edu_opts.pedal_auto"),
)

EDU_SCALE_DIR_OPTIONS: Tuple[OptionSpec, ...] = (
    ("Çıkıcı ve İnici (Tam)", "edu_opts.dir_asc_desc"),
    ("Yalnızca Çıkıcı (Ascending)", "edu_opts.dir_asc"),
    ("Yalnızca İnici (Descending)", "edu_opts.dir_desc"),
)

EDU_CHORD_DIR_OPTIONS: Tuple[OptionSpec, ...] = (
    ("Kök Durumu (Root Position)", "edu_opts.inv_root"),
    ("1. Çevrim (1st Inversion)", "edu_opts.inv_1"),
    ("2. Çevrim (2nd Inversion)", "edu_opts.inv_2"),
)

THEORY_KEY_MAP: dict[str, str] = {
    "Majör (Ionian)": "theory.scale_major",
    "Doğal Minör (Aeolian)": "theory.scale_natural_minor",
    "Harmonik Minör": "theory.scale_harmonic_minor",
    "Melodik Minör": "theory.scale_melodic_minor",
    "Dorian": "theory.scale_dorian",
    "Phrygian": "theory.scale_phrygian",
    "Lydian": "theory.scale_lydian",
    "Mixolydian": "theory.scale_mixolydian",
    "Majör Pentatonik": "theory.scale_major_pentatonic",
    "Minör Pentatonik": "theory.scale_minor_pentatonic",
    "Blues Gamı": "theory.scale_blues",
    "Kromatik (Yarım Ses)": "theory.scale_chromatic",
    "Majör Üçlü (Maj)": "theory.chord_maj",
    "Minör Üçlü (Min)": "theory.chord_min",
    "Eksik Üçlü (Dim)": "theory.chord_dim",
    "Artmış Üçlü (Aug)": "theory.chord_aug",
    "Askıda İkili (Sus2)": "theory.chord_sus2",
    "Askıda Dörtlü (Sus4)": "theory.chord_sus4",
    "Majör Yedili (Maj7)": "theory.chord_maj7",
    "Minör Yedili (Min7)": "theory.chord_min7",
    "Dominant Yedili (Dom7)": "theory.chord_dom7",
    "Yarı Eksik Yedili (m7b5)": "theory.chord_m7b5",
    "Tam Eksik Yedili (Dim7)": "theory.chord_dim7",
}


def translate_theory_name(canonical: str) -> str:
    """Translate a canonical scale or chord name into the active language."""
    key = THEORY_KEY_MAP.get(canonical)
    return t(key) if key else canonical


def populate_combo_options(cmb: Any, options: Sequence[OptionSpec], keep_canonical: str = "") -> None:
    """Populate QComboBox items with (localized label, canonical itemData) pairs."""
    prev = keep_canonical or combo_canonical(cmb)
    cmb.blockSignals(True)
    cmb.clear()
    for canonical, i18n_key in options:
        cmb.addItem(t(i18n_key), canonical)
    if prev:
        set_combo_canonical(cmb, prev, block_signals=False)
    cmb.blockSignals(False)


def populate_theory_combo(cmb: Any, canonical_names: Sequence[str], keep_canonical: str = "") -> None:
    """Populate a scale/chord QComboBox with translated labels and canonical itemData."""
    prev = keep_canonical or combo_canonical(cmb)
    cmb.blockSignals(True)
    cmb.clear()
    for canonical in canonical_names:
        cmb.addItem(translate_theory_name(canonical), canonical)
    if prev:
        set_combo_canonical(cmb, prev, block_signals=False)
    cmb.blockSignals(False)


def retranslate_combo_items(cmb: Any, options: Sequence[OptionSpec]) -> None:
    """Update only the displayed text of existing QComboBox options."""
    key_by_canonical = dict(options)
    cmb.blockSignals(True)
    for idx in range(cmb.count()):
        data = cmb.itemData(idx)
        if isinstance(data, str) and data in key_by_canonical:
            cmb.setItemText(idx, t(key_by_canonical[data]))
    cmb.blockSignals(False)


def retranslate_theory_combo(cmb: Any) -> None:
    """Update scale/chord QComboBox displayed labels based on their canonical itemData."""
    cmb.blockSignals(True)
    for idx in range(cmb.count()):
        data = cmb.itemData(idx)
        if isinstance(data, str) and data:
            cmb.setItemText(idx, translate_theory_name(data))
    cmb.blockSignals(False)


def combo_canonical(cmb: Any) -> str:
    """Return the canonical value (itemData if present, otherwise text) for the selected QComboBox item."""
    if cmb is None or cmb.count() == 0:
        return ""
    data = cmb.currentData()
    if isinstance(data, str) and data:
        return data
    return str(cmb.currentText() or "")


def set_combo_canonical(cmb: Any, canonical: str, *, block_signals: bool = True) -> bool:
    """Select the QComboBox item matching a canonical value (checking itemData first, then text)."""
    if cmb is None or not canonical:
        return False
    idx = cmb.findData(canonical)
    if idx < 0:
        idx = cmb.findText(canonical)
    if idx < 0:
        return False
    if block_signals:
        cmb.blockSignals(True)
    cmb.setCurrentIndex(idx)
    if block_signals:
        cmb.blockSignals(False)
    return True
