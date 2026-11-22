"""Fiziksel sentezleyicinin tüm 88 tuşunu tek tek WAV dosyası olarak dışa aktaran modül."""

import os
from typing import Callable, Dict, List, Optional, Tuple

from src.utils.music_theory import midi_to_spn

VELOCITY_LAYERS_SINGLE: List[Tuple[str, int]] = [("mf", 92)]
VELOCITY_LAYERS_TRIPLE: List[Tuple[str, int]] = [("pp", 42), ("mf", 88), ("ff", 120)]


def build_single_note_events(
    midi_note: int, velocity: int, hold_sec: float = 2.2
) -> List[dict]:
    """Tek bir nota için offline WAV render olay listesi oluşturur."""
    vel = max(1, min(127, int(velocity)))
    return [
        {"time": 0.0, "type": "note_on", "note": int(midi_note), "vel": vel},
        {"time": float(hold_sec), "type": "note_off", "note": int(midi_note), "vel": 0},
    ]


def format_sample_filename(midi_note: int, layer_name: str) -> str:
    """Nota ve dinamik katmanı için sıralı WAV dosya adı üretir."""
    spn = midi_to_spn(midi_note).replace("#", "s")
    return f"{midi_note:03d}_{spn}_{layer_name}.wav"


def export_all_synth_notes(
    render_fn: Callable[[List[dict], str], bool],
    out_dir: str,
    layers: Optional[List[Tuple[str, int]]] = None,
    hold_sec: float = 2.2,
    progress_cb: Optional[Callable[[int, int, str], bool]] = None,
) -> Dict[str, int]:
    """88 tuşun tamamını belirtilen dinamik katmanlarla WAV olarak kaydeder."""
    os.makedirs(out_dir, exist_ok=True)
    active_layers = layers or VELOCITY_LAYERS_SINGLE
    tasks: List[Tuple[int, str, int]] = [
        (midi_note, layer_name, vel)
        for layer_name, vel in active_layers
        for midi_note in range(21, 109)
    ]
    total = len(tasks)
    exported = 0
    for idx, (midi_note, layer_name, vel) in enumerate(tasks, start=1):
        fname = format_sample_filename(midi_note, layer_name)
        if progress_cb is not None and not progress_cb(idx, total, fname):
            break
        out_path = os.path.join(out_dir, fname)
        events = build_single_note_events(midi_note, vel, hold_sec=hold_sec)
        if render_fn(events, out_path):
            exported += 1
    return {"exported": exported, "total": total}
