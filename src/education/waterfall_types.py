"""Şelale (Waterfall) motoru veri modelleri ve nota çubuğu oluşturucusu."""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from src.education.ab_loop_manager import ABLoopState

WHITE_SEMITONES: frozenset = frozenset({0, 2, 4, 5, 7, 9, 11})


@dataclass
class WaterfallConfig:
    """Şelale motoruna her kare/olayda iletilen çalışma yapılandırması."""

    mode_idx: int = 0  # 0: Beklemeli, 1: Akıcı, 2: Oto-Oynat
    hand_idx: int = 0  # 0: İki el, 1: Sağ el (Sol oto), 2: Sol el (Sağ oto)
    pedal_idx: int = 0  # 0: Rehber, 1: Zorunlu, 2: Otomatik
    tempo_pct: int = 100
    tolerance_sec: float = 0.20
    loop: ABLoopState = field(default_factory=ABLoopState)


@dataclass
class WaterfallActions:
    """Motorun arayüz ve ses katmanına uygulanmak üzere ürettiği yan etkiler."""

    auto_hand_triggers: List[Tuple[Set[int], Dict, Dict, float]] = field(default_factory=list)
    auto_pedal_triggers: List[Tuple[Dict, Dict]] = field(default_factory=list)
    pedal_step_targets: Optional[Set[str]] = None
    sequencer_notes: List[Tuple[int, bool, int, Optional[int]]] = field(default_factory=list)
    sequencer_ccs: List[Tuple[int, int]] = field(default_factory=list)
    piano_highlights: Optional[Dict[str, object]] = None
    piano_wrong_add: Optional[int] = None
    piano_wrong_discard: Optional[int] = None
    piano_correct_add: Optional[int] = None
    clean_hanging_voices: bool = False
    clear_piano_highlights: bool = False
    mark_step_ready: bool = False
    hit_record: Optional[Dict[str, object]] = None
    new_tempo_pct: Optional[int] = None
    status_text: Optional[str] = None
    completed_piece: bool = False
    reset_tick_clock: bool = False


def make_hit_record(
    is_correct: bool,
    user_vel: int,
    target_vel: int,
    timing_delta_ms: Optional[float] = None,
    status_prefix: str = "",
) -> Dict[str, object]:
    """Metrik izleyici için standart vuruş kaydı sözlüğü üretir."""
    return {
        "is_correct": is_correct,
        "user_vel": user_vel,
        "target_vel": target_vel,
        "timing_delta_ms": timing_delta_ms,
        "status_prefix": status_prefix,
    }


def build_waterfall_note_bars(piece_data: Optional[dict]) -> Tuple[List[dict], float]:
    """Parça olaylarından şelale nota çubuklarını ve toplam süreyi üretir."""
    if not piece_data or not piece_data.get("events"):
        return [], 1.0

    note_bars: List[dict] = []
    max_end = 1.0
    for ev in piece_data["events"]:
        if ev.get("type") != "note_on":
            continue
        start_t = float(ev["time"])
        dur = max(0.05, float(ev.get("dur", 0.25)))
        end_t = start_t + dur
        if end_t > max_end:
            max_end = end_t
        midi_n = int(ev["note"])
        note_bars.append(
            {
                "note": midi_n,
                "start": start_t,
                "end": end_t,
                "dur": dur,
                "vel": int(ev.get("vel", 85)),
                "staff": int(ev.get("staff", 1 if midi_n >= 60 else 2)),
                "is_black": (midi_n % 12) not in WHITE_SEMITONES,
                "finger": int(ev.get("finger", 0)),
            }
        )
    return note_bars, max_end + 0.5
