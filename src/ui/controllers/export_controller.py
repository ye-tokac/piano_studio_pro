"""WAV dışa aktarımı, canlı Carla/PulseAudio yakalama ve 88-tuş örnek veri seti dışa aktarım denetleyicisi."""

import datetime
import os
import shutil
import subprocess
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
import soundfile as sf
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QLabel,
    QMessageBox,
    QProgressDialog,
    QWidget,
)

from src.audio.engine_router import get_pulse_default_monitor
from src.audio.sample_exporter import (
    DEFAULT_SILENCE_THRESHOLD_DB,
    EXPORT_MODE_PIANO,
    VELOCITY_LAYERS_SINGLE,
    VELOCITY_LAYERS_TRIPLE,
    build_export_plan,
    export_synth_dataset,
)
from src.utils.constants import CONFIG_DIR, RECORDINGS_DIR
from src.utils.logger import logger


class ExportController:
    """SMF -> WAV akıllı aktarım, canlı çıkış kaydı ve toplu 88-tuş WAV dışa aktarımı."""

    def __init__(
        self,
        parent: QWidget,
        global_settings: Dict[str, Any],
        custom_driver: Any,
        sequencer: Any,
        get_recorded_events_cb: Callable[[], List[dict]],
        ensure_recording_loaded_cb: Callable[[], None],
        write_smf_cb: Callable[[str], None],
    ) -> None:
        self.parent = parent
        self.global_settings = global_settings
        self.custom_driver = custom_driver
        self.sequencer = sequencer
        self._get_recorded_events_cb = get_recorded_events_cb
        self._ensure_recording_loaded_cb = ensure_recording_loaded_cb
        self._write_smf_cb = write_smf_cb

        self.performance_view: Any = None
        self.engine_view: Any = None

    def attach_views(self, performance_view: Any, engine_view: Any) -> None:
        self.performance_view = performance_view
        self.engine_view = engine_view

    def export_wav_smart(self) -> None:
        events = self._get_recorded_events_cb()
        if not events:
            self._ensure_recording_loaded_cb()
            events = self._get_recorded_events_cb()
        if not events:
            return
        out_wav, _ = QFileDialog.getSaveFileName(self.parent, "Save WAV", "performance.wav", "WAV (*.wav)")
        if not out_wav:
            return

        sfz_path = self.engine_view.routing_panel.inp_sfz_path.text().strip()
        if (
            self.global_settings.get("driver_mode", "multisample") == "sfizz_builtin"
            and os.path.exists(sfz_path)
            and shutil.which("sfizz_render")
        ):
            item = self.performance_view.lst_recordings.currentItem()
            mid_file = os.path.join(RECORDINGS_DIR, item.data(Qt.ItemDataRole.UserRole)) if item else None
            if not mid_file or not os.path.exists(mid_file):
                mid_file = os.path.join(CONFIG_DIR, "temp_export.mid")
                self._write_smf_cb(mid_file)
            proc = subprocess.run(
                ["sfizz_render", "--sfz", sfz_path, "--midi", mid_file, "--wav", out_wav],
                capture_output=True,
                text=True,
            )
            if proc.returncode == 0:
                try:
                    audio_data, sr_wav = sf.read(out_wav, dtype="float32", always_2d=True)
                    mix_l = np.ascontiguousarray(audio_data[:, 0], dtype=np.float32)
                    mix_r = np.ascontiguousarray(
                        audio_data[:, 1] if audio_data.shape[1] > 1 else audio_data[:, 0],
                        dtype=np.float32,
                    )
                    self.custom_driver.fx_rack.set_samplerate(sr_wav)
                    self.custom_driver.fx_rack.process_stereo_inplace(mix_l, mix_r, reset=True)
                    sf.write(out_wav, np.column_stack((mix_l, mix_r)), sr_wav)
                except Exception as exc:
                    logger.warn(f"SFZ WAV Pedalboard post-process warning: {exc}")
                QMessageBox.information(self.parent, "Success", f"Exported with SFZ + Pedalboard FX:\n{out_wav}")
                return

        self.performance_view.lbl_rec_status.setText("Rendering WAV...")
        QApplication.processEvents()
        if self.custom_driver.render_events_offline_to_wav(events, out_wav):
            self.performance_view.lbl_rec_status.setText(f"Exported: {os.path.basename(out_wav)}")
            QMessageBox.information(self.parent, "Success", f"File created:\n{out_wav}")

    def _prompt_synth_export_options(self) -> Optional[Tuple[List[str], List[Tuple[str, int]]]]:
        dlg = QDialog(self.parent)
        dlg.setWindowTitle("Multi-Sample Piano WAV Export")
        layout = QFormLayout(dlg)
        info = QLabel("All effects (Pedalboard/Reverb) are bypassed; samples are trimmed at the -72 dBFS threshold.")
        info.setWordWrap(True)
        layout.addRow(info)

        cmb_vel = QComboBox(dlg)
        vel_map = [
            ("3 Velocity Layers (pp / mf / ff)", VELOCITY_LAYERS_TRIPLE),
            ("Single Velocity Layer (mf)", VELOCITY_LAYERS_SINGLE),
        ]
        for label, _layers in vel_map:
            cmb_vel.addItem(label)
        layout.addRow("Velocity Layers:", cmb_vel)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel, dlg)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addRow(buttons)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return None
        return [EXPORT_MODE_PIANO], vel_map[cmb_vel.currentIndex()][1]

    def export_all_synth_notes_to_wav(self) -> None:
        if not self.custom_driver.has_pack:
            QMessageBox.warning(
                self.parent,
                "No Sound Pack",
                "A Multi-Sample sound pack (.pspk) must be loaded first to export 88-key WAVs.",
            )
            return
        selection = self._prompt_synth_export_options()
        if selection is None:
            return
        modes, layers = selection
        out_dir = QFileDialog.getExistingDirectory(self.parent, "Select Export Folder", RECORDINGS_DIR)
        if not out_dir:
            return
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        target_dir = os.path.join(out_dir, f"piano_export_{stamp}")
        base_params = self.custom_driver.sampler_params.copy()
        total_cnt = len(build_export_plan(modes, layers, base_params))

        prog = QProgressDialog("Rendering dry WAV samples...", "Cancel", 0, total_cnt, self.parent)
        prog.setWindowTitle("Multi-Sample Piano Export")
        prog.setWindowModality(Qt.WindowModality.WindowModal)
        prog.setMinimumDuration(0)

        def on_progress(idx: int, _total: int, rel_name: str) -> bool:
            prog.setValue(idx - 1)
            prog.setLabelText(f"Exporting ({idx}/{total_cnt}): {rel_name}")
            QApplication.processEvents()
            return not prog.wasCanceled()

        try:
            res = export_synth_dataset(
                self.custom_driver.render_events_offline_to_wav,
                target_dir,
                modes=modes,
                layers=layers,
                base_params=base_params,
                threshold_db=DEFAULT_SILENCE_THRESHOLD_DB,
                progress_cb=on_progress,
            )
            prog.setValue(total_cnt)
            QMessageBox.information(
                self.parent,
                "Completed",
                f"Saved {res['exported']}/{res['total']} dry WAV files:\n{target_dir}",
            )
        except Exception as exc:
            QMessageBox.critical(self.parent, "Error", f"Export failed: {exc}")

    def export_wav_live_carla(self) -> None:
        events = self._get_recorded_events_cb()
        if not events:
            self._ensure_recording_loaded_cb()
            events = self._get_recorded_events_cb()
        if not events:
            return
        out_wav, _ = QFileDialog.getSaveFileName(self.parent, "Save Live Output", "live_performance.wav", "WAV (*.wav)")
        if not out_wav:
            return
        duration = events[-1]["time"] + 2.0
        self.performance_view.lbl_rec_status.setText(f"Recording live output ({duration:.1f}s)...")
        QApplication.processEvents()

        if self.custom_driver.active:
            self.custom_driver.recorded_chunks.clear()
            self.custom_driver.recording_audio = True
            self.sequencer.start_playback(events)

            def finish_internal_live() -> None:
                self.custom_driver.recording_audio = False
                if self.custom_driver.recorded_chunks:
                    sf.write(out_wav, np.concatenate(self.custom_driver.recorded_chunks, axis=0), self.custom_driver.sr)
                    self.performance_view.lbl_rec_status.setText(f"Saved: {os.path.basename(out_wav)}")

            QTimer.singleShot(int(duration * 1000) + 300, finish_internal_live)
            return

        if (monitor_src := get_pulse_default_monitor()) and shutil.which("parec"):
            raw_file = os.path.join(CONFIG_DIR, "temp_capture.raw")
            parec_proc = subprocess.Popen(
                ["parec", f"--device={monitor_src}", "--format=float32le", "--rate=44100", "--channels=2", raw_file]
            )
            self.sequencer.start_playback(events)

            def finish_parec() -> None:
                parec_proc.terminate()
                parec_proc.wait()
                if os.path.exists(raw_file):
                    if len(data := np.fromfile(raw_file, dtype=np.float32)) > 0:
                        sf.write(out_wav, data.reshape(-1, 2), 44100)
                    os.remove(raw_file)
                    self.performance_view.lbl_rec_status.setText(f"Saved: {os.path.basename(out_wav)}")

            QTimer.singleShot(int(duration * 1000) + 300, finish_parec)
        else:
            QMessageBox.warning(self.parent, "Info", "Linux 'parec' is required.")
