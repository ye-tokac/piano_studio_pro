"""Kulak eğitimi (aralık, akor, melodi) soru üreteci ve dinleti zamanlama yardımcıları."""

from dataclasses import dataclass
import random
from typing import List, Optional, Tuple

from src.utils.music_theory import CHORDS_DICT, midi_to_spn

EAR_TRAINING_CHORD_POOL: Tuple[str, ...] = (
    "Majör Üçlü (Maj)",
    "Minör Üçlü (Min)",
    "Eksik Üçlü (Dim)",
    "Artmış Üçlü (Aug)",
    "Askıda Dörtlü (Sus4)",
    "Majör Yedili (Maj7)",
    "Minör Yedili (Min7)",
)


@dataclass(frozen=True)
class EarQuestion:
    """Üretilen kulak eğitimi sorusu."""

    mode_kind: str
    root_midi: int
    notes: List[int]
    is_simultaneous: bool
    title: str
    notes_list_text: str
    prompt_text: str


def generate_ear_question(
    mode_txt: str,
    octave: int,
    rng: Optional[random.Random] = None,
) -> EarQuestion:
    """Verilen kulak eğitimi moduna ve oktava göre rastgele yeni soru üretir."""
    rand = rng if rng is not None else random
    root_pc = rand.randint(0, 11)
    root_midi = (int(octave) + 1) * 12 + root_pc
    root_spn = midi_to_spn(root_midi)

    if "Aralık Bulma" in mode_txt:
        semi = rand.choice([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12])
        notes = [root_midi, min(108, root_midi + semi)]
        return EarQuestion(
            mode_kind="interval",
            root_midi=root_midi,
            notes=notes,
            is_simultaneous=False,
            title=f"👂 Kulak Eğitimi: Aralık Bulma (Kök: {root_spn})",
            notes_list_text=(
                f"🔵 Başlangıç Notası: {root_spn}  |  "
                f"❓ İkinci notayı duyduğunuz sese göre piyanoda bulun!"
            ),
            prompt_text=f"👉 Önce kök notaya ({root_spn}), ardından duyduğunuz 2. notaya basın.",
        )

    if "Akor Tanıma" in mode_txt:
        c_name = rand.choice(EAR_TRAINING_CHORD_POOL)
        ivs = CHORDS_DICT[c_name]
        notes = [root_midi + iv for iv in ivs if 21 <= root_midi + iv <= 108]
        return EarQuestion(
            mode_kind="chord",
            root_midi=root_midi,
            notes=notes,
            is_simultaneous=True,
            title=f"👂 Kulak Eğitimi: Akor Tanıma (Kök: {root_spn})",
            notes_list_text=(
                f"🔵 Akor Kök Notası: {root_spn} ({len(notes)} sesli akor)  |  "
                f"❓ Duyduğunuz akorun tüm seslerine basın!"
            ),
            prompt_text=f"👉 Duyduğunuz {len(notes)} notalı akoru piyanoda basın (Kök: {root_spn}).",
        )

    scale_ivs = [0, 2, 4, 5, 7, 9, 11]
    mel_len = 4
    notes = [root_midi]
    for _ in range(mel_len - 1):
        notes.append(min(108, root_midi + rand.choice(scale_ivs)))
    return EarQuestion(
        mode_kind="melody",
        root_midi=root_midi,
        notes=notes,
        is_simultaneous=False,
        title=f"👂 Kulak Eğitimi: 4 Notalı Melodi (Başlangıç: {root_spn})",
        notes_list_text=(
            f"🔵 İlk Nota: {root_spn}  |  "
            f"❓ Toplam {mel_len} notalık melodiyi sırasıyla çalın!"
        ),
        prompt_text=f"👉 1/{mel_len}: İlk nota {root_spn} ile başlayın.",
    )


def build_ear_prompt_schedule(
    notes: List[int],
    is_simultaneous: bool,
) -> List[Tuple[int, int, bool, int]]:
    """Kulak sorusunun çalınma zamanlamasını `(delay_ms, midi_note, pressed, vel)` listesi olarak döner."""
    events: List[Tuple[int, int, bool, int]] = []
    if is_simultaneous:
        for idx, note in enumerate(notes):
            vel = 92 if idx == 0 else 84
            events.append((0, int(note), True, vel))
            events.append((950, int(note), False, 0))
    else:
        for idx, note in enumerate(notes):
            delay_on = idx * 420
            events.append((delay_on, int(note), True, 90))
            events.append((delay_on + 360, int(note), False, 0))
    return events


def format_ear_hint_text(notes: List[int]) -> str:
    """Kulak eğitimi ipucu metnini oluşturur."""
    spn_s = " + ".join(midi_to_spn(n) for n in notes)
    return f"💡 İpucu Açıldı: {spn_s}"
