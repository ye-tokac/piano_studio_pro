"""A-B loop range calculation, Speed Trainer, and per-piece profile management."""

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from src.utils.i18n import t


@dataclass
class ABLoopState:
    """A-B loop state synchronized between the Education and Waterfall views."""

    enabled: bool = False
    start_step: int = 1
    end_step: int = 16
    speed_up: bool = False
    target_tempo: int = 100


def clamp_ab_range(start_step: int, end_step: int, total_steps: int) -> Tuple[int, int]:
    """Clamp 1-based A and B step values within valid bounds."""
    tot = max(2, int(total_steps))
    a_val = max(1, min(tot - 1, int(start_step)))
    b_val = max(a_val + 1, min(tot, int(end_step)))
    return a_val, b_val


def compute_loop_indices_and_end_sec(
    steps: List[dict],
    start_step: int,
    end_step: int,
) -> Tuple[int, int, float]:
    """Compute 0-based A/B indices and the end timestamp (seconds) of step B."""
    if not steps:
        return 0, 0, 0.0
    idx_a = max(0, min(len(steps) - 1, int(start_step) - 1))
    idx_b = max(idx_a, min(len(steps) - 1, int(end_step) - 1))
    durs = steps[idx_b].get("durs", {})
    tail_dur = max(durs.values(), default=0.35) if durs else 0.35
    end_loop_sec = float(steps[idx_b]["time"]) + float(tail_dur)
    return idx_a, idx_b, end_loop_sec


def compute_speed_trainer_bump(
    enabled: bool,
    current_tempo: int,
    target_tempo: int,
    increment: int = 5,
) -> Optional[int]:
    """Return the next tempo percentage if Speed Trainer is enabled, or None if disabled/at target."""
    if not enabled:
        return None
    cur_v = int(current_tempo)
    tgt_v = int(target_tempo)
    if cur_v < tgt_v:
        return min(tgt_v, cur_v + int(increment))
    return None


def build_notation_ab_highlight(
    enabled: bool,
    is_piece_mode: bool,
    steps: List[dict],
    start_step: int,
    end_step: int,
    profile_name: str = "",
) -> Tuple[bool, float, float, str, str]:
    """Compute A-B loop highlight parameters for the notation view."""
    if not enabled or not is_piece_mode or not steps:
        return False, 0.0, 0.0, "", ""
    idx_a = max(0, min(len(steps) - 1, int(start_step) - 1))
    idx_b = max(idx_a, min(len(steps) - 1, int(end_step) - 1))
    ql_a = float(steps[idx_a].get("ql", 0.0))
    ql_b = float(steps[idx_b].get("ql", ql_a))
    p_tag = f" ({profile_name})" if (profile_name and not profile_name.startswith("—")) else ""
    return True, ql_a, ql_b, t("ab_loop.marker_a", step=idx_a + 1, tag=p_tag), t("ab_loop.marker_b", step=idx_b + 1)


class ABLoopManager:
    """Per-piece A-B loop CRUD manager over `global_settings['piece_ab_profiles']`."""

    DEFAULT_PIECE_KEY = "__default_piece__"

    @classmethod
    def get_piece_key(cls, piece_data: Optional[dict]) -> str:
        """Return a stable profile key for the active piece."""
        if piece_data and piece_data.get("title"):
            return str(piece_data["title"])
        return cls.DEFAULT_PIECE_KEY

    @classmethod
    def sync_state_to_settings(
        cls,
        global_settings: Dict,
        piece_data: Optional[dict],
        state: ABLoopState,
    ) -> None:
        """Write A-B loop settings to both global settings and the piece's last state."""
        val_a = int(state.start_step)
        val_b = max(val_a + 1, int(state.end_step))
        global_settings["edu_ab_loop"] = bool(state.enabled)
        global_settings["edu_loop_a"] = val_a
        global_settings["edu_loop_b"] = val_b
        global_settings["edu_speed_trainer"] = bool(state.speed_up)
        global_settings["edu_target_tempo"] = int(state.target_tempo)
        global_settings["waterfall_ab_loop"] = bool(state.enabled)
        global_settings["waterfall_loop_a"] = val_a
        global_settings["waterfall_loop_b"] = val_b
        global_settings["waterfall_speed_up"] = bool(state.speed_up)
        global_settings["waterfall_target_tempo"] = int(state.target_tempo)

        if piece_data:
            pk = cls.get_piece_key(piece_data)
            all_p = global_settings.setdefault("piece_ab_profiles", {})
            p_entry = all_p.setdefault(pk, {"active_profile": "", "profiles": {}, "last_state": {}})
            p_entry["last_state"] = {
                "loop_enabled": bool(state.enabled),
                "a": val_a,
                "b": val_b,
                "speed_up": bool(state.speed_up),
                "target_tempo": int(state.target_tempo),
            }

    @classmethod
    def load_piece_profiles(
        cls,
        global_settings: Dict,
        piece_data: Optional[dict],
    ) -> Tuple[List[str], str, Optional[ABLoopState]]:
        """Return saved profile names, active profile name, and state to apply for the piece."""
        pk = cls.get_piece_key(piece_data)
        all_p = global_settings.get("piece_ab_profiles", {})
        p_entry = all_p.get(pk, {})
        profs = p_entry.get("profiles", {})
        active_p = str(p_entry.get("active_profile", ""))
        last_st = p_entry.get("last_state", {})
        names = sorted(profs.keys())

        raw_state = profs.get(active_p) if (active_p and active_p in profs) else last_st
        if not raw_state or not piece_data:
            return names, active_p if active_p in profs else "", None

        tot_st = max(2, len(piece_data.get("steps", [])))
        a_val, b_val = clamp_ab_range(
            int(raw_state.get("a", 1)),
            int(raw_state.get("b", tot_st)),
            tot_st,
        )
        t_val = max(50, min(250, int(raw_state.get("target_tempo", 100))))
        state = ABLoopState(
            enabled=bool(raw_state.get("loop_enabled", False)),
            start_step=a_val,
            end_step=b_val,
            speed_up=bool(raw_state.get("speed_up", False)),
            target_tempo=t_val,
        )
        return names, active_p if active_p in profs else "", state

    @classmethod
    def save_profile(
        cls,
        global_settings: Dict,
        piece_data: dict,
        profile_name: str,
        state: ABLoopState,
    ) -> None:
        """Save and activate a named A-B loop profile for the piece."""
        pk = cls.get_piece_key(piece_data)
        all_p = global_settings.setdefault("piece_ab_profiles", {})
        p_entry = all_p.setdefault(pk, {"active_profile": "", "profiles": {}, "last_state": {}})
        p_entry["profiles"][profile_name] = {
            "loop_enabled": True,
            "a": int(state.start_step),
            "b": max(int(state.start_step) + 1, int(state.end_step)),
            "speed_up": bool(state.speed_up),
            "target_tempo": int(state.target_tempo),
        }
        p_entry["active_profile"] = profile_name

    @classmethod
    def select_profile(
        cls,
        global_settings: Dict,
        piece_data: dict,
        profile_name: str,
    ) -> bool:
        """Select the active A-B profile; return False if a custom range is chosen."""
        pk = cls.get_piece_key(piece_data)
        all_p = global_settings.setdefault("piece_ab_profiles", {})
        p_entry = all_p.setdefault(pk, {"active_profile": "", "profiles": {}, "last_state": {}})
        if not profile_name or profile_name.startswith("—"):
            p_entry["active_profile"] = ""
            return False
        p_entry["active_profile"] = profile_name
        return True

    @classmethod
    def delete_profile(
        cls,
        global_settings: Dict,
        piece_data: dict,
        profile_name: str,
    ) -> bool:
        """Delete the specified A-B loop profile; return True if a deletion occurred."""
        if not profile_name or profile_name.startswith("—"):
            return False
        pk = cls.get_piece_key(piece_data)
        all_p = global_settings.get("piece_ab_profiles", {})
        p_entry = all_p.get(pk, {})
        profs = p_entry.get("profiles", {})
        if profile_name not in profs:
            return False
        profs.pop(profile_name, None)
        if p_entry.get("active_profile") == profile_name:
            p_entry["active_profile"] = ""
        return True
