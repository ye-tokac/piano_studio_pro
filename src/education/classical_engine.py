"""Klasik eğitim (beklemeli / akıcı eşlik) adım, pencere ve pedal hesaplama motoru."""

import bisect
from typing import Dict, List, Optional, Set, Tuple


def split_step_user_and_auto(step: dict, hand_mode: str) -> Tuple[Set[int], Set[int]]:
    """Seçilen el metnine göre adımın kullanıcı ve otomatik el notalarını ayırır."""
    if "Sadece Sağ El" in hand_mode:
        return set(step.get("rh", ())), set(step.get("lh", ()))
    if "Sadece Sol El" in hand_mode:
        return set(step.get("lh", ())), set(step.get("rh", ()))
    return set(step.get("all", ())), set()


def split_step_by_hand_index(step: dict, hand_idx: int) -> Tuple[Set[int], Set[int]]:
    """El seçimi indeksine göre (0: İki el, 1: Sağ el, 2: Sol el) notaları ayırır."""
    if hand_idx == 1:
        return set(step.get("rh", ())), set(step.get("lh", ()))
    if hand_idx == 2:
        return set(step.get("lh", ())), set(step.get("rh", ()))
    return set(step.get("all", ())), set()


def find_next_user_guide_notes(
    steps: List[dict],
    after_idx: int,
    hand_mode: str,
) -> Set[int]:
    """Verilen adımdan sonra kullanıcının basacağı ilk adımın notalarını döner."""
    for idx in range(after_idx + 1, len(steps)):
        u_notes, _ = split_step_user_and_auto(steps[idx], hand_mode)
        if u_notes:
            return u_notes
    return set()


def compute_total_piece_duration(steps: List[dict], pedal_spans: List[dict]) -> float:
    """Parçanın son nota ve pedal aralıkları dahil toplam süresini hesaplar."""
    if not steps:
        return 0.0
    last_step = steps[-1]
    durs = last_step.get("durs", {})
    tail = max(durs.values(), default=0.5) if durs else 0.5
    total = float(last_step.get("time", 0.0)) + float(tail)
    if pedal_spans:
        total = max(total, max(float(sp["end"]) for sp in pedal_spans))
    return total


def compute_flowing_frame(
    steps: List[dict],
    piece_now: float,
    hand_mode: str,
) -> Tuple[int, Set[int], Set[int]]:
    """Akıcı eşlikte anlık adım indeksini, aktif hedef notaları ve sonraki rehber notaları döner."""
    active_targets: Set[int] = set()
    curr_step_idx = 0
    for idx, step in enumerate(steps):
        st_time = float(step.get("time", 0.0))
        if st_time <= piece_now:
            curr_step_idx = idx
        u_notes, _ = split_step_user_and_auto(step, hand_mode)
        durs = step.get("durs", {})
        for note in u_notes:
            n_dur = max(0.08, float(durs.get(note, 0.35)))
            if st_time <= piece_now <= st_time + n_dur:
                active_targets.add(note)
    next_guide = find_next_user_guide_notes(steps, curr_step_idx, hand_mode)
    return curr_step_idx, active_targets, next_guide


def is_note_valid_in_flowing_window(
    midi_note: int,
    active_targets: Set[int],
    steps: List[dict],
    piece_now: float,
    tol_sec: float,
    hand_mode: str,
) -> bool:
    """Basılan notanın akıcı eşlik tolerans penceresi içinde geçerli olup olmadığını kontrol eder."""
    if midi_note in active_targets:
        return True
    for step in steps:
        u_notes, _ = split_step_user_and_auto(step, hand_mode)
        if midi_note in u_notes:
            st_time = float(step.get("time", 0.0))
            n_dur = max(0.08, float(step.get("durs", {}).get(midi_note, 0.35)))
            if (st_time - tol_sec) <= piece_now <= (st_time + n_dur + tol_sec):
                return True
    return False


def is_early_next_step_note(
    midi_note: int,
    steps: List[dict],
    step_idx: int,
    hand_mode: str,
    tol_sec: float,
    current_step_satisfied: bool,
) -> bool:
    """Beklemeli modda bir sonraki adıma ait notanın erken basım toleransı içinde olup olmadığını döner."""
    if not steps or step_idx < 0 or (step_idx + 1 >= len(steps)):
        return False
    curr_st = steps[step_idx]
    nxt_st = steps[step_idx + 1]
    nxt_u, _ = split_step_user_and_auto(nxt_st, hand_mode)
    if midi_note not in nxt_u:
        return False
    curr_t = float(curr_st.get("time", 0.0))
    nxt_t = float(nxt_st.get("time", curr_t))
    return (nxt_t - curr_t) <= tol_sec or current_step_satisfied


def compute_waiting_step_advance_delay_ms(
    steps: List[dict],
    step_idx: int,
    speed_ratio: float,
    elapsed_ms: float,
) -> int:
    """Beklemeli modda doğru adım sonrası bir sonraki adıma geçiş gecikmesini (ms) hesaplar."""
    if not steps or not (0 <= step_idx < len(steps) - 1):
        return 45
    curr_st = steps[step_idx]
    next_st = steps[step_idx + 1]
    raw_gap = max(0.045, float(next_st["time"]) - float(curr_st["time"]))
    target_gap_ms = (raw_gap / max(0.1, float(speed_ratio))) * 1000.0
    return max(35, int(target_gap_ms - max(0.0, float(elapsed_ms))))


def compute_playback_pedal_visual(
    pedal_spans: List[dict],
    pedal_key: str,
    piece_now: float,
    speed_ratio: float,
) -> Optional[Dict[str, object]]:
    """Kayıt/önizleme oynatımı sırasında belirli pedal için aktif/hazırlık görsel durumunu hesaplar."""
    safe_speed = max(0.1, float(speed_ratio))
    active_sp = None
    next_sp = None
    for sp in pedal_spans:
        if sp.get("pedal") != pedal_key:
            continue
        if sp["start"] <= piece_now <= sp["end"]:
            active_sp = sp
            break
        if sp["start"] > piece_now and (sp["start"] - piece_now) <= 0.8 * safe_speed:
            next_sp = sp
            break

    if active_sp is not None:
        prog = (piece_now - float(active_sp["start"])) / max(0.08, float(active_sp["dur"]))
        rem_s = max(0.0, (float(active_sp["end"]) - piece_now) / safe_speed)
        return {
            "target": True,
            "guide": False,
            "correct": True,
            "wrong": False,
            "progress": prog,
            "extra_text": f"{rem_s:.1f}s",
        }
    if next_sp is not None:
        return {
            "target": False,
            "guide": True,
            "correct": False,
            "wrong": False,
            "progress": 0.0,
            "extra_text": f"({float(next_sp['dur']) / safe_speed:.1f}s)",
        }
    return None


def compute_ql_timeline_position(
    ql_timeline: List[Tuple[float, float]],
    ql_times: List[float],
    piece_now: float,
) -> Tuple[int, float]:
    """Verilen saniye için QL zaman çizelgesindeki (indeks, ql) çiftini ikili aramayla döner."""
    total_pts = len(ql_timeline)
    if total_pts == 0:
        return 0, 0.0
    times_arr = ql_times if len(ql_times) == total_pts else [pt[0] for pt in ql_timeline]
    pos = bisect.bisect_right(times_arr, piece_now + 0.015) - 1
    curr_idx = max(0, min(total_pts - 1, pos))
    return curr_idx, float(ql_timeline[curr_idx][1])


def format_performance_report(rep: Dict[str, object], streak: int, completed: int) -> str:
    """Performans karnesi diyaloğu için biçimlendirilmiş rapor metnini döner."""
    return (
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
        f"🔥 Mevcut Seri (Streak): {streak}  |  Tamamlanan Tur: {completed}"
    )
