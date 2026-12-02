"""Multi-Sample piano pack (.pspk) reader, RAM bank, and note/velocity mapper."""

from __future__ import annotations

from dataclasses import dataclass
import io
import json
import os
import threading
from typing import Any, Optional
import zipfile

import numpy as np
import soundfile as sf

from src.utils.constants import BASE_DIR, CONFIG_DIR
from src.utils.logger import logger

DEFAULT_PACK_FILENAME: str = "bitklavier_grand.pspk"
LEGACY_PACK_FILENAME: str = "piano_multisample_pack.pspk"
INT16_SCALE: float = 32767.0


@dataclass(slots=True)
class SampleClip:
    """Single note/velocity sample held in RAM as int16 stereo."""

    root_note: int
    vel_center: float
    sr: int
    left: np.ndarray
    right: np.ndarray
    gain: float = 1.0


def find_default_sample_pack() -> str:
    """Checks the default `.pspk` pack locations in order (including legacy filename fallback)."""
    for filename in (DEFAULT_PACK_FILENAME, LEGACY_PACK_FILENAME):
        for cand in (
            os.path.join(BASE_DIR, "data", filename),
            os.path.join(CONFIG_DIR, filename),
            os.path.join(BASE_DIR, filename),
        ):
            if os.path.isfile(cand):
                return cand
    return ""


def scan_available_sample_packs(extra_paths: tuple[str, ...] = ()) -> list[dict[str, Any]]:
    """Returns a manifest summary of all `.pspk` packs in standard folders (data/, CONFIG_DIR)."""
    seen: set[str] = set()
    candidates: list[str] = []
    for folder in (os.path.join(BASE_DIR, "data"), CONFIG_DIR, BASE_DIR):
        if not os.path.isdir(folder):
            continue
        try:
            for fn in sorted(os.listdir(folder)):
                if fn.lower().endswith(".pspk"):
                    full = os.path.abspath(os.path.join(folder, fn))
                    if full not in seen and os.path.isfile(full):
                        seen.add(full)
                        candidates.append(full)
        except OSError:
            continue
    for raw_p in extra_paths:
        if raw_p and os.path.isfile(raw_p):
            full = os.path.abspath(raw_p)
            if full not in seen:
                seen.add(full)
                candidates.append(full)

    packs: list[dict[str, Any]] = []
    for path in candidates:
        try:
            with zipfile.ZipFile(path, "r") as zf:
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
            samples = manifest.get("samples", [])
            by_note: dict[int, int] = {}
            for s in samples:
                n = int(s.get("note", 0))
                by_note[n] = by_note.get(n, 0) + 1
            packs.append({
                "name": str(manifest.get("name", os.path.basename(path))),
                "path": path,
                "license": str(manifest.get("license", "")),
                "attribution": str(manifest.get("attribution", "")),
                "root_notes": len(by_note),
                "velocity_layers": max(by_note.values()) if by_note else 0,
                "sample_rate": int(manifest.get("sample_rate", 44100)),
            })
        except (OSError, zipfile.BadZipFile, KeyError, json.JSONDecodeError) as exc:
            logger.warn(f"Failed to read sample pack manifest ({path}): {exc}")
    packs.sort(key=lambda item: (item["name"].lower(), item["path"].lower()))
    return packs


def _decode_ogg_bytes_to_int16_stereo(raw_bytes: bytes) -> tuple[np.ndarray, np.ndarray, int]:
    """Decodes OGG/FLAC/WAV bytes into C-contiguous int16 L/R arrays."""
    data, sr = sf.read(io.BytesIO(raw_bytes), dtype="float32", always_2d=True)
    if data.shape[1] == 1:
        left_f = data[:, 0]
        right_f = data[:, 0]
    else:
        left_f = data[:, 0]
        right_f = data[:, 1]
    left_i16 = np.ascontiguousarray(np.clip(np.round(left_f * INT16_SCALE), -32768, 32767), dtype=np.int16)
    right_i16 = np.ascontiguousarray(np.clip(np.round(right_f * INT16_SCALE), -32768, 32767), dtype=np.int16)
    return left_i16, right_i16, int(sr)


class MultiSampleBank:
    """Loads stereo samples from a `.pspk` archive into RAM and maps them to 88 keys."""

    def __init__(self, pack_path: str, async_load: bool = True) -> None:
        self.pack_path: str = os.path.abspath(pack_path)
        self.manifest: dict[str, Any] = {}
        self.name: str = ""
        self.source_license: str = ""
        self.attribution: str = ""
        self.sample_rate: int = 44100
        self.entries_by_root: dict[int, list[dict[str, Any]]] = {}
        self.root_notes: list[int] = []
        self.clips_by_root: dict[int, list[SampleClip]] = {}
        self.note_to_root: dict[int, int] = {}
        self.mech_pedal_down: list[SampleClip] = []
        self.mech_pedal_up: list[SampleClip] = []
        self.mech_key_release: dict[int, SampleClip] = {}
        self._lock: threading.Lock = threading.Lock()
        self._cancel_event: threading.Event = threading.Event()
        self._loader_thread: Optional[threading.Thread] = None
        self.total_clips: int = 0
        self.loaded_clips: int = 0
        self.is_ready: bool = False
        self.load_error: str = ""

        self._read_manifest()
        if async_load:
            self._loader_thread = threading.Thread(target=self._load_worker, daemon=True)
            self._loader_thread.start()
        else:
            self.load_all_sync()

    def _read_manifest(self) -> None:
        with zipfile.ZipFile(self.pack_path, "r") as zf:
            raw = zf.read("manifest.json").decode("utf-8")
            self.manifest = json.loads(raw)

        self.name = str(self.manifest.get("name", os.path.basename(self.pack_path)))
        self.source_license = str(self.manifest.get("license", ""))
        self.attribution = str(self.manifest.get("attribution", ""))
        self.sample_rate = int(self.manifest.get("sample_rate", 44100))

        grouped: dict[int, list[dict[str, Any]]] = {}
        for item in self.manifest.get("samples", []):
            note = int(item["note"])
            grouped.setdefault(note, []).append(item)
        for note, items in grouped.items():
            items.sort(key=lambda x: float(x.get("vel_center", 0.5)))

        self.entries_by_root = grouped
        self.root_notes = sorted(grouped.keys())
        self.total_clips = sum(len(v) for v in grouped.values())
        self._rebuild_note_map()

    def _rebuild_note_map(self) -> None:
        if not self.root_notes:
            self.note_to_root = {}
            return
        mapping: dict[int, int] = {}
        for midi_note in range(21, 109):
            nearest = min(self.root_notes, key=lambda r: (abs(r - midi_note), r))
            mapping[midi_note] = nearest
        self.note_to_root = mapping

    def _priority_root_order(self) -> list[int]:
        """Returns loading order prioritizing the middle octave (C3-C6) first, then bass/treble."""
        return sorted(self.root_notes, key=lambda n: abs(n - 64))

    def _load_worker(self) -> None:
        try:
            with zipfile.ZipFile(self.pack_path, "r") as zf:
                for root_note in self._priority_root_order():
                    if self._cancel_event.is_set():
                        return
                    loaded_for_note: list[SampleClip] = []
                    for item in self.entries_by_root.get(root_note, []):
                        if self._cancel_event.is_set():
                            return
                        raw = zf.read(str(item["file"]))
                        left_i16, right_i16, sr = _decode_ogg_bytes_to_int16_stereo(raw)
                        loaded_for_note.append(
                            SampleClip(
                                root_note=root_note,
                                vel_center=float(item.get("vel_center", 0.5)),
                                sr=sr,
                                left=left_i16,
                                right=right_i16,
                                gain=float(item.get("gain", 1.0)),
                            )
                        )
                        self.loaded_clips += 1
                    loaded_for_note.sort(key=lambda c: c.vel_center)
                    with self._lock:
                        self.clips_by_root[root_note] = loaded_for_note
                self._load_mechanics(zf)
            self.is_ready = True
            logger.info(
                f"Multi-Sample pack loaded: {self.name} "
                f"({len(self.root_notes)} root notes, {self.loaded_clips} clips)"
            )
        except Exception as exc:
            self.load_error = str(exc)
            logger.error(f"Error loading Multi-Sample pack ({self.pack_path}): {exc}")

    def _load_mechanics(self, zf: zipfile.ZipFile) -> None:
        """Loads real pedal and key release (hammer release) samples from the pack."""
        mech_cfg = self.manifest.get("mechanics")
        if not isinstance(mech_cfg, dict):
            return
        ped_down: list[SampleClip] = []
        for arc in mech_cfg.get("pedal_down", []):
            if self._cancel_event.is_set():
                return
            left_i16, right_i16, sr = _decode_ogg_bytes_to_int16_stereo(zf.read(str(arc)))
            ped_down.append(SampleClip(root_note=0, vel_center=0.5, sr=sr, left=left_i16, right=right_i16, gain=1.0))

        ped_up: list[SampleClip] = []
        for arc in mech_cfg.get("pedal_up", []):
            if self._cancel_event.is_set():
                return
            left_i16, right_i16, sr = _decode_ogg_bytes_to_int16_stereo(zf.read(str(arc)))
            ped_up.append(SampleClip(root_note=0, vel_center=0.5, sr=sr, left=left_i16, right=right_i16, gain=1.0))

        rel_map: dict[int, SampleClip] = {}
        for note_str, arc in (mech_cfg.get("key_release") or {}).items():
            if self._cancel_event.is_set():
                return
            note_num = int(note_str)
            left_i16, right_i16, sr = _decode_ogg_bytes_to_int16_stereo(zf.read(str(arc)))
            rel_map[note_num] = SampleClip(
                root_note=note_num, vel_center=0.5, sr=sr, left=left_i16, right=right_i16, gain=1.0
            )

        with self._lock:
            self.mech_pedal_down = ped_down
            self.mech_pedal_up = ped_up
            self.mech_key_release = rel_map

    def get_key_release_clip(self, midi_note: int) -> Optional[SampleClip]:
        """Returns the real key release (or nearest note) clip for the given note."""
        with self._lock:
            if not self.mech_key_release:
                return None
            clip = self.mech_key_release.get(midi_note)
            if clip is not None:
                return clip
            nearest = min(self.mech_key_release.keys(), key=lambda n: abs(n - midi_note))
            return self.mech_key_release.get(nearest)

    def get_pedal_clip(self, is_down: bool, round_robin: int = 0) -> Optional[SampleClip]:
        """Returns a real recorded clip for pedal press/release."""
        with self._lock:
            bank = self.mech_pedal_down if is_down else self.mech_pedal_up
            if not bank:
                return None
            return bank[round_robin % len(bank)]

    def load_all_sync(self) -> None:
        """Loads all samples synchronously into RAM (for tests and offline rendering)."""
        self._load_worker()

    def close(self) -> None:
        """Stops the background loader."""
        self._cancel_event.set()

    def resolve_note_layers(
        self,
        midi_note: int,
        vel_norm: float,
        target_sr: int,
    ) -> Optional[tuple[SampleClip, float, Optional[SampleClip], float, float]]:
        """Returns `(clip_a, w_a, clip_b, w_b, pitch_step)` for the given note and velocity."""
        if not self.note_to_root:
            return None
        clamped_note = int(np.clip(midi_note, 21, 108))
        root_note = self.note_to_root.get(clamped_note)
        if root_note is None:
            return None

        with self._lock:
            clips = self.clips_by_root.get(root_note)
            if not clips and self.clips_by_root:
                fallback_root = min(self.clips_by_root.keys(), key=lambda r: abs(r - clamped_note))
                root_note = fallback_root
                clips = self.clips_by_root.get(fallback_root)
        if not clips:
            return None

        v = float(np.clip(vel_norm, 0.01, 1.0))
        pitch_ratio = (2.0 ** ((clamped_note - root_note) / 12.0)) * (float(clips[0].sr) / float(max(1, target_sr)))

        if len(clips) == 1:
            dyn_w = float(0.18 + 0.82 * (v ** 1.15))
            return clips[0], dyn_w, None, 0.0, float(pitch_ratio)

        # Single real layer selection (zero phase cancellation / no comb-filtering) + intra-layer micro-dynamic gain
        best = min(clips, key=lambda c: abs(c.vel_center - v))
        micro_gain = float(np.clip((v / max(0.08, best.vel_center)) ** 0.50, 0.65, 1.35))
        return best, micro_gain, None, 0.0, float(pitch_ratio)

    def get_status_dict(self) -> dict[str, Any]:
        """Returns a pack status summary for the UI and logs."""
        layer_counts = [len(v) for v in self.entries_by_root.values()]
        max_layers = max(layer_counts) if layer_counts else 0
        return {
            "loaded": bool(self.clips_by_root),
            "ready": self.is_ready,
            "name": self.name,
            "path": self.pack_path,
            "root_notes": len(self.root_notes),
            "velocity_layers": max_layers,
            "loaded_clips": self.loaded_clips,
            "total_clips": self.total_clips,
            "has_mechanics": bool(self.mech_pedal_down or self.mech_pedal_up or self.mech_key_release),
            "license": self.source_license,
            "attribution": self.attribution,
            "error": self.load_error,
        }
