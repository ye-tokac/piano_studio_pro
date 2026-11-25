# Piano Studio Pro — Katman ve Arayüz Sözleşmeleri (`INTERFACES.md`)

> **Not:** Bu belge tek tek her yardımcı fonksiyonun imzasını kopyalamaz; mimari katmanlar arasındaki **temel sözleşmeleri, veri yapılarını ve sinyal/slot akışını** özetler. Kesin imzalar için ilgili kaynak dosyalarındaki Python type hints ve `src/ui/signal_wiring.py` tek doğruluk kaynağıdır.

## 1. Tek Yönlü Bağımlılık Akışı (DAG)

```text
src/utils/
  ├── src/storage/       (JSON ayar & profil depoları, ZIP yedekleme)
  ├── src/audio/         (Fiziksel + Piano162 V2 synth, Pedalboard FX, sfizz, metronom) — SIFIR PyQt6
  └── src/midi/          (rtmidi I/O, evdev/pynput klavye köprüsü, sequencer, velocity eğrisi)
        └── src/education/   (Başsız klasik eğitim, şelale durum makinesi, A-B döngü, otomatik el)
              └── src/ui/widgets/       (Saf görsel bileşenler — SIFIR ses/MIDI/subprocess)
                    └── src/ui/views/   (Yalnızca pyqtSignal yayar & durum yansıtır)
                          └── src/ui/controllers/ + src/ui/main_window.py (Kompozisyon & kablolama)
```

- **İletişim kuralı:** Alt görünümler ana pencereye (`self.studio.*`) erişemez. Görünümler `pyqtSignal` yayar; [`wire_studio_signals`](src/ui/signal_wiring.py) tüm sinyalleri ilgili denetleyicilere bağlar.

---

## 2. Çekirdek Veri Sözleşmeleri

### `piece_data: dict` (`PieceStepParser` → `PieceABController` → `Education` & `Waterfall`)
| Anahtar | Tür | Açıklama |
|---|---|---|
| `title`, `filepath` | `str` | Eser adı ve disk yolu |
| `steps` | `list[dict]` | Kronolojik adımlar: `time`, `ql`, `notes`, `rh`, `lh`, `measure`, `beat`, `duration`, `fingers`, `pedals` |
| `events` | `list[dict]` | Sequencer olayları: `time`, `type` (`note_on`/`note_off`/`cc`), `note`, `vel`, `hand`, `step_idx` |
| `pedal_spans` | `list[dict]` | Pedal aralıkları (sustain/sostenuto/soft görselleştirmesi) |
| `bpm` | `float` | Eser varsayılan temposu |
| `musicxml_str` | `str` | OSMD notasyon görünümü için MusicXML içeriği |
| `is_midi`, `warning` | `bool`, `str` | MIDI kaynak uyarısı |

### `WaterfallActions` (`src/education/waterfall_types.py`)
`WaterfallEngine.tick()` / `on_user_note_event()` / `on_user_pedal_event()` çağrılarının döndürdüğü ve `WaterfallView.actions_produced` sinyaliyle [`WaterfallActionBridge`](src/ui/controllers/waterfall_bridge.py) üzerine iletilen saf komut paketi:
- `auto_hand_triggers`, `auto_pedal_triggers`: Otomatik el/pedal tetikleri
- `sequencer_notes`, `sequencer_ccs`: Ses motoruna gidecek nota/CC olayları
- `piano_highlights`: `{"guide", "target", "correct", "wrong", "fingers"}`
- `pedal_step_targets`, `hit_record`, `mark_step_ready`, `status_text`

### `ABLoopState` (`src/education/ab_loop_manager.py`)
`enabled: bool`, `start_step: int`, `end_step: int`, `speed_up: bool`, `target_tempo: int` — Eğitim ve Şelale A-B panelleri arasında [`ABLoopUIController`](src/ui/controllers/ab_loop_ui_controller.py) tarafından iki yönlü senkronize edilir.

---

## 3. Başsız Servis Sözleşmeleri

| Servis | Dosya | Temel Public Arayüz |
|---|---|---|
| `SettingsStore` | `src/storage/settings_store.py` | `load() -> dict`, `save(settings: dict)` |
| `JsonProfileRepository` / `SceneProfileRepository` | `src/storage/profile_repository.py` | `scan()`, `load(name)`, `save(name, data)`, `delete(name)`, `is_protected(name)` |
| `CustomSynthAudioDriver` | `src/audio/synth/driver.py` | `start(device?)`, `stop()`, `note_on(note, vel)`, `note_off(note)`, `set_cc(cc, val)`, `panic_all_notes_off()`, `update_params(dict)`, `update_fx_params(dict)`, `set_hybrid_v2_enabled(bool)`, `refresh_active_voices_stereo_pan()`, `prewarm_notes(notes)` |
| `SfizzProcessManager` | `src/audio/engine_router.py` | `start(sfz, info)`, `stop_cleanly()`, `is_running()`, `route_through_pedalboard_bridge(info)`, `connect_midi_via_pipewire()`, `read_error_tail()` |
| `MetronomeEngine` | `src/audio/metronome.py` | `start(device?)`, `stop()`, özellikler: `bpm`, `beats_per_bar`, `output_device`, `stream`, `current_beat` |
| `MidiIOManager` | `src/midi/midi_io.py` | `init_outputs()`, `get_output_ports()`, `select_output_port(name)`, `send_raw_midi(msg)`, `get_input_ports(callback?)`, `select_input_port(name)`, `close_all()` |
| `CrossPlatformKeyboardBridge` | `src/midi/keyboard_bridge.py` | Sinyaller: `key_pressed(str)`, `key_released(str)`, `permission_error()` · Metot: `stop()` |
| `SequencerPlayer` | `src/midi/sequencer.py` | Sinyaller: `note_event(int, bool, int)`, `finger_event(int, int)`, `cc_event(int, int)`, `playback_finished()` · Metotlar: `start_playback(...)`, `pause_playback()`, `resume_playback(...)`, `stop_playback(...)`, `is_playing()` |
| `VelocityCurveModel` | `src/midi/velocity_curve.py` | `load_from_profile_dict()`, `export_to_profile_dict()`, `apply_preset(name)`, `set_node_x(...)`, `set_all_slopes(...)`, `map_velocity(vel)` |
| `AutoHandScheduler` | `src/education/auto_hand_scheduler.py` | `clear_step_timers()`, `schedule_step_callback(...)`, `trigger_auto_notes(...)`, `release_all_auto_notes()`, `release_all()` *(adım ve nota bırakma zamanlayıcıları kesin olarak ayrıdır)* |
| `WaterfallEngine` | `src/education/waterfall_engine.py` | `load_piece_data(...)`, `tick(...)`, `on_user_note_event(...)`, `on_user_pedal_event(...)`, `seek_by_delta(...)`, `stop_and_reset()` |

---

## 4. Görünüm Sinyal Sözleşmeleri (`src/ui/views/`)

| Görünüm | Başlıca Sinyaller (`pyqtSignal`) | Hedef Denetleyici / Yönetici |
|---|---|---|
| `TopBarView` | `profile_changed(str)`, `save/delete/reset_profile_requested`, `scale_delta_requested(int)`, `scale_value_changed(int)` | `ProfileController`, `WindowChromeManager` |
| `SidebarView` | `workspace_selected(int)` | `PianoStudioPro.switch_workspace_mode` |
| `PerformanceView` | `bpm_changed(int)`, `signature_changed(str)`, `metronome_toggled(bool)`, `recording_toggled(bool)`, `play/pause/stop_requested`, `tempo_pct_changed(int)`, `export_wav_*_requested` | `PerformanceController`, `EducationPlaybackController`, `ExportController`, `ProfileController` |
| `EngineRoutingPanel` | `driver_selected(str)`, `audio_target_changed`, `midi_out_port_changed(str)`, `sound/fx_profile_changed(str)`, `hybrid_v2_toggled(bool)`, `extreme_mode_toggled(bool)`, `export_88_wav_requested` | `AudioController`, `SoundFxProfileController`, `ExportController`, `AcousticDesignPanel` |
| `AcousticDesignPanel` | `param_changed(str, int, bool)`, `perspective_changed(int)`, `test_stereo_stage_requested` | `AudioController` |
| `FxRackPanel` | `fx_param_changed(str, int)`, `reset_fx_requested` | `AudioController`, `SoundFxProfileController` |
| `EducationView` | `mode_changed(str)`, `hand_changed(str)`, `pedal_mode_changed(str)`, `tempo_changed(int)`, `edu_toggled(bool)`, `preview/pause/reset_to_start_requested`, `load_piece/recording_requested`, `ab_*` | `EducationController`, `EducationPlaybackController`, `PieceABController`, `ABLoopUIController` |
| `WaterfallView` | `actions_produced(object)`, `piece_completed()`, `tempo_changed(int)`, `mode_or_hand_changed()`, `ab_*`, `load_piece/recording_requested`, `clean_voices_requested`, `fullscreen/piano_toggle_requested` | `WaterfallActionBridge`, `EducationController`, `PieceABController`, `ABLoopUIController`, `InputController`, `WindowChromeManager` |
| `ProfileVelocityView` | `pc_vel_*`, `midi_offset_*`, `custom_map_*` | `ProfileController` |
| `MidiCalibrationView` | `calib_profile_*`, `midi_in_port_changed(str)`, `start/confirm_listening_requested(str)`, `apply_calibration_requested`, `curve_interacted`, `preset_requested(str)` | `CalibrationController`, `InputController` |
| `BaseKeyboardView` | `pc_active_changed(int)`, `base_map_*`, `pedal_ui_changed(str)`, `assign_pedal_key_requested(str, QPushButton)`, `note_tolerance_changed(int)`, `export/import_zip_requested` | `KeyboardBackupController` |

---

## 5. Koordinasyon ve Denetleyici Sorumlulukları (`src/ui/`)

- **Giriş & Montaj:** `piano_studio_pro.py` (venv/WebEngine bootstrap + splash) → `PianoStudioPro` (`src/ui/main_window.py`) → `studio_assembler.py` (denetleyici ve görünüm kurulumu) + `signal_wiring.py` (tüm bağlantılar) + `window_chrome.py` (ölçek, tam ekran, hover dock, çift tıkla varsayılana dön) + `session_persistence.py` (oturum kaydet/yükle).
- **Ses & Dışa Aktarım:** `AudioController`, `SoundFxProfileController`, `ExportController`.
- **Girdi, Profil & Kalibrasyon:** `InputController`, `ProfileController`, `CalibrationController`, `KeyboardBackupController`.
- **Performans & Parça:** `PerformanceController`, `PieceABController`, `ABLoopUIController`.
- **Eğitim & Şelale:** `EducationController` (koordinatör) ← `ExerciseSetupRunner`, `PiecePracticeRunner`, `EducationInputEvaluator`, `EducationPlaybackController`, `WaterfallActionBridge`.
