"""Piano in 162 SFZ dosya indeksleyici ve bölge (region) ayrıştırıcısı."""

from __future__ import annotations

from collections import defaultdict
import os
import re
from typing import Any, Optional

HEADER_RE = re.compile(r"<(control|global|master|group|region|curve|effect|midi)>", re.IGNORECASE)
OPCODE_RE = re.compile(r"(?<!\S)([a-zA-Z][a-zA-Z0-9_]*)\s*=")
NOTE_BASE_SEMITONE: dict[str, int] = {"c": 0, "d": 2, "e": 4, "f": 5, "g": 7, "a": 9, "b": 11}
NOTE_NAMES: list[str] = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def midi_name(note: int) -> str:
    return f"{NOTE_NAMES[note % 12]}{(note // 12) - 1}"


def parse_sfz_note(val: Optional[str]) -> Optional[int]:
    if not val:
        return None
    s = val.strip().lower()
    if s.lstrip("-").isdigit():
        num = int(s)
        return num if 0 <= num <= 127 else None
    match = re.match(r"^([a-g])([#b]?)(-?\d)$", s)
    if not match:
        return None
    letter, acc, oct_s = match.groups()
    semi = NOTE_BASE_SEMITONE[letter] + (1 if acc == "#" else (-1 if acc == "b" else 0))
    midi = (int(oct_s) + 1) * 12 + semi
    return midi if 0 <= midi <= 127 else None


def parse_float(val: Optional[str], default: float = 0.0) -> float:
    try:
        return float(val.strip()) if val is not None else default
    except ValueError:
        return default


def parse_int(val: Optional[str], default: int = 0) -> int:
    try:
        return int(float(val.strip())) if val is not None else default
    except ValueError:
        return default


def _build_file_map(root_dir: str) -> tuple[list[str], dict[str, str], dict[str, list[str]]]:
    sfz_files: list[str] = []
    rel_map: dict[str, str] = {}
    base_map: dict[str, list[str]] = defaultdict(list)
    root_abs = os.path.abspath(root_dir)
    for dirpath, dirnames, filenames in os.walk(root_abs):
        dirnames.sort()
        for fn in sorted(filenames):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, root_abs).replace("\\", "/")
            rel_map[rel.lower()] = full
            base_map[fn.lower()].append(full)
            if fn.lower().endswith(".sfz"):
                sfz_files.append(full)
    return sfz_files, rel_map, base_map


def _resolve_sample(
    root_abs: str,
    sfz_dir: str,
    rel_map: dict[str, str],
    base_map: dict[str, list[str]],
    raw: str,
) -> Optional[str]:
    cleaned = raw.strip().strip('"').strip("'").replace("\\", "/")
    if not cleaned:
        return None
    cand = os.path.normpath(os.path.join(sfz_dir, cleaned))
    if os.path.isfile(cand):
        return cand
    try:
        rel_r = os.path.relpath(cand, root_abs).replace("\\", "/").lower()
        if rel_r in rel_map:
            return rel_map[rel_r]
    except ValueError:
        rel_r = ""
    hit = rel_map.get(cleaned.lstrip("./").lower())
    if hit:
        return hit
    cands = base_map.get(os.path.basename(cleaned).lower(), [])
    if len(cands) == 1:
        return cands[0]
    if len(cands) > 1:
        parts = {p.lower() for p in cleaned.split("/") if p}
        return max(cands, key=lambda c: len(parts & set(c.replace("\\", "/").lower().split("/"))))
    return None


def parse_sfz_regions(root_dir: str) -> list[dict[str, Any]]:
    """Verilen SFZ klasöründeki tüm Close/Ambient/Pedal attack bölgelerini ayrıştırır."""
    root_abs = os.path.abspath(root_dir)
    sfz_files, rel_map, base_map = _build_file_map(root_abs)
    all_regs: list[dict[str, Any]] = []

    for sfz_path in sfz_files:
        try:
            with open(sfz_path, "r", encoding="utf-8", errors="replace") as handle:
                raw = handle.read()
        except OSError:
            continue
        raw = re.sub(r"/\*.*?\*/", "", raw, flags=re.DOTALL)
        text = "\n".join(line.split("//", 1)[0] for line in raw.splitlines())
        sfz_dir = os.path.dirname(sfz_path)
        sfz_name = os.path.basename(sfz_path).lower()

        default_path = ""
        g_ops: dict[str, str] = {}
        m_ops: dict[str, str] = {}
        grp_ops: dict[str, str] = {}

        parts = HEADER_RE.split(text)
        for i in range(1, len(parts), 2):
            hdr = parts[i].lower()
            body = parts[i + 1] if i + 1 < len(parts) else ""
            matches = list(OPCODE_RE.finditer(body))
            ops: dict[str, str] = {}
            for j, match in enumerate(matches):
                k = match.group(1).lower()
                v_end = matches[j + 1].start() if j + 1 < len(matches) else len(body)
                ops[k] = " ".join(body[match.end():v_end].strip().split())

            if hdr == "control" and "default_path" in ops:
                default_path = ops["default_path"].replace("\\", "/")
            elif hdr == "global":
                g_ops, m_ops, grp_ops = ops, {}, {}
            elif hdr == "master":
                m_ops, grp_ops = ops, {}
            elif hdr == "group":
                grp_ops = ops
            elif hdr == "region":
                merged = {**g_ops, **m_ops, **grp_ops, **ops}
                s_raw = merged.get("sample", "")
                if not s_raw or s_raw.startswith("*") or merged.get("trigger", "attack").lower() != "attack":
                    continue
                comb = (
                    os.path.join(default_path, s_raw.replace("\\", "/"))
                    if (default_path and not os.path.isabs(s_raw))
                    else s_raw.replace("\\", "/")
                )
                path = _resolve_sample(root_abs, sfz_dir, rel_map, base_map, comb) or _resolve_sample(
                    root_abs, sfz_dir, rel_map, base_map, s_raw
                )
                if not path:
                    continue
                note = (
                    parse_sfz_note(merged.get("pitch_keycenter"))
                    or parse_sfz_note(merged.get("key"))
                    or parse_sfz_note(merged.get("lokey"))
                )
                if note is None or not (21 <= note <= 108):
                    continue
                lovel = parse_int(merged.get("lovel"), 0)
                hivel = parse_int(merged.get("hivel"), 127)
                rel_s = os.path.relpath(path, root_abs).replace("\\", "/").lower()
                tag_str = f"{sfz_name} {merged.get('group_label', '').lower()} {rel_s}"
                mic = "close" if "close" in tag_str else ("ambient" if ("ambient" in tag_str or "room" in tag_str) else "other")

                locc64 = merged.get("locc64") or merged.get("lo_cc64")
                hicc64 = merged.get("hicc64") or merged.get("hi_cc64")
                if locc64 is not None and parse_int(locc64, 0) >= 64:
                    pedal = "pedal_on"
                elif hicc64 is not None and parse_int(hicc64, 127) <= 63:
                    pedal = "pedal_off"
                elif "pedalon" in tag_str or "pedal_on" in tag_str:
                    pedal = "pedal_on"
                else:
                    pedal = "pedal_off"

                all_regs.append({
                    "note": note,
                    "path": path,
                    "mic": mic,
                    "pedal": pedal,
                    "lovel": lovel,
                    "hivel": hivel,
                    "vel_mid": 0.5 * (lovel + hivel),
                    "tune_cents": parse_float(merged.get("tune"), 0.0),
                    "volume_db": parse_float(merged.get("volume"), 0.0),
                    "offset": parse_int(merged.get("offset"), 0),
                    "seq_pos": parse_int(merged.get("seq_position"), 1),
                    "lorand": parse_float(merged.get("lorand"), 0.0),
                })
    return all_regs
