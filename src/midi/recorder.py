"""SMF (Standard MIDI File) writer and recording/piece library file operations."""

from __future__ import annotations

import os
from typing import Any

import mido

from src.storage.profile_repository import sanitize_profile_name
from src.utils.logger import logger

LIBRARY_VALID_EXTS: tuple[str, ...] = (".mid", ".midi", ".xml", ".musicxml", ".mxl")


def write_smf_to_disk(events: list[dict[str, Any]], filepath: str) -> None:
    """Writes a recorded event list to disk in Standard MIDI File (`.mid`) format."""
    mid = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    mid.tracks.append(track)
    track.append(mido.MetaMessage("set_tempo", tempo=500000, time=0))
    last_ticks = 0
    for ev in sorted(events, key=lambda x: x["time"]):
        abs_ticks = int(ev["time"] * 960)
        delta = max(0, abs_ticks - last_ticks)
        last_ticks = abs_ticks
        ev_type = ev.get("type")
        if ev_type == "note_on":
            track.append(mido.Message("note_on", note=int(ev["note"]), velocity=int(ev["vel"]), time=delta))
        elif ev_type == "note_off":
            track.append(mido.Message("note_off", note=int(ev["note"]), velocity=0, time=delta))
        elif ev_type == "cc":
            track.append(mido.Message("control_change", control=int(ev["cc"]), value=int(ev["val"]), time=delta))
    mid.save(filepath)


def list_library_files(recordings_dir: str, pieces_dir: str) -> list[tuple[str, str, str]]:
    """Lists recording and piece files as `(display_label, filename, full_path)` tuples."""
    entries: list[tuple[str, str, str]] = []
    for folder, icon in ((recordings_dir, "🎵"), (pieces_dir, "🎼")):
        if not os.path.exists(folder):
            continue
        files = sorted(
            [f for f in os.listdir(folder) if f.lower().endswith(LIBRARY_VALID_EXTS)],
            reverse=True,
        )
        for fname in files:
            entries.append((f"{icon} {fname}", fname, os.path.join(folder, fname)))
    return entries


def rename_recording_file(filepath: str, new_name: str) -> str:
    """Renames the selected recording file to a sanitized new name and returns the new filename."""
    ext = os.path.splitext(filepath)[1]
    parent_dir = os.path.dirname(filepath)
    safe_fname = sanitize_profile_name(new_name)
    if not safe_fname:
        raise ValueError("No valid file name was provided.")
    if not safe_fname.lower().endswith(ext.lower()):
        safe_fname += ext
    dst = os.path.join(parent_dir, safe_fname)
    os.rename(filepath, dst)
    return safe_fname


def delete_recording_file(filepath: str) -> bool:
    """Deletes the given recording file from disk."""
    if not os.path.exists(filepath):
        return False
    try:
        os.remove(filepath)
        return True
    except OSError as exc:
        logger.warn(f"Failed to delete recording file ({filepath}): {exc}")
        return False
