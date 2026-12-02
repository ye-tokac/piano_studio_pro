# Piano Studio Pro — Module & Interface Contracts (`INTERFACES.md`)

> Auto-generated via AST by [`tools/generate_interfaces_doc.py`](tools/generate_interfaces_doc.py). Do not edit manually.
>
> To regenerate: `.venv/bin/python tools/generate_interfaces_doc.py`

## Layer Dependency Flow (DAG)

`src/utils/` → `src/storage/` · `src/audio/` · `src/midi/` → `src/education/` → `src/ui/widgets/` → `src/ui/views/` → `src/ui/controllers/` → `src/ui/main_window.py`

## Module Map (Quick Index)

**Entry Point, Bootstrap & Facades**
- `piano_studio_pro.py`: Thin application entry point for Piano Studio Pro.
- `src/bootstrap.py`: Cross-platform 'uv'/venv environment bootstrapper and QtWebEngine configuration.

**1. Utilities, Constants & UI Schemas (`src/utils/`)**
- `src/utils/edu_options.py`: Canonical key <-> i18n mappings and QComboBox helpers for education mode selectors.
- `src/utils/i18n.py`: PyQt6-independent application-wide internationalization (i18n) manager.
- `src/utils/logger.py`: Session logging, Sentry integration, and detailed crash reporting tools.
- `src/utils/music_theory.py`: Scientific pitch notation (SPN), scales, intervals, and live chord detection.

**2. Persistence & Profile Repositories (`src/storage/`)**
- `src/storage/backup_service.py`: Service for exporting and importing user data as ZIP archives.
- `src/storage/profile_repository.py`: Generic JSON repository layer for scene, sound, FX, and calibration profiles.
- `src/storage/settings_store.py`: Persistence manager for application-wide settings (global_settings.json).

**3. Audio & DSP Engines (`src/audio/`)**
- `src/audio/engine_router.py`: Audio output scanning, PipeWire/PulseAudio routing, and sfizz process manager (PyQt6-independent).
- `src/audio/metronome.py`: PyQt6-independent metronome audio engine generating real-time click sounds.
- `src/audio/pedalboard_rack.py`: Spotify Pedalboard Studio Effect Chain (shared DSP for Physical Piano Engine and SFZ).
- `src/audio/sample_exporter.py`: Dry (FX-free) WAV export module with a -72 dBFS silence threshold for the physical synthesizer.
- `src/audio/sampler/cpp_sampler_kernel.py`: C++ multi-sample DSP bridge, ctypes structures, sample rate query, and NumPy fallback.
- `src/audio/sampler/driver.py`: MultiSamplePianoDriver: C++ 4-point Hermite stereo multi-sample piano audio driver.
- `src/audio/sampler/offline_renderer.py`: Offline WAV renderer for the Multi-Sample piano engine.
- `src/audio/sampler/sample_pack.py`: Multi-Sample piano pack (.pspk) reader, RAM bank, and note/velocity mapper.
- `src/audio/sampler/voice_engine.py`: Multi-Sample piano engine real-time command processor and audio callback kernel.
- `src/audio/sfizz_bridge.py`: Bridge that captures SFZ Engine (sfizz_jack) audio and routes it through the Pedalboard effect chain.

**4. MIDI, Keyboard Bridge & Score Parser (`src/midi/`)**
- `src/midi/input_mapper.py`: PC keyboard key mapping, velocity rule engine, and MIDI offset calculator.
- `src/midi/keyboard_bridge.py`: Cross-platform (Linux evdev & Windows pynput) background hardware keyboard listener.
- `src/midi/midi_io.py`: rtmidi input/output port management and thread-safe raw MIDI transmission.
- `src/midi/musicxml_builder.py`: MusicXML reading, generation, and pedal span extraction helpers.
- `src/midi/piece_parser.py`: MusicXML (.xml/.musicxml/.mxl) and MIDI (.mid) step-queue and notation parser.
- `src/midi/recorder.py`: SMF (Standard MIDI File) writer and recording/piece library file operations.
- `src/midi/score_extractors.py`: Low-level MusicXML (music21) and MIDI (mido) note, tempo, and track extractors.
- `src/midi/sequencer.py`: Timeline-based MIDI/MusicXML event player (SequencerPlayer).
- `src/midi/velocity_curve.py`: 5-point, 6-segment sloped MIDI velocity curve mathematical model.

**5. Headless Education & Waterfall Engines (`src/education/`)**
- `src/education/ab_loop_manager.py`: A-B loop range calculation, Speed Trainer, and per-piece profile management.
- `src/education/auto_hand_scheduler.py`: Scheduler separating auto-hand note release timers from step advance timers.
- `src/education/classical_engine.py`: Classical education (waiting / flowing accompaniment) step, window, and pedal calculation engine.
- `src/education/ear_training.py`: Ear training (interval, chord, melody) question generator and playback scheduling helpers.
- `src/education/fingering.py`: Anatomical piano fingering engine for scales, chords, and melodic lines.
- `src/education/metrics.py`: Real-time timing (ms) and dynamics (velocity) performance report calculator.
- `src/education/notation_cache.py`: MusicXML fingering injection and disk-based notation cache.
- `src/education/scale_chord_trainer.py`: Pure note-sequence, step, and label generators for scale and chord exercises.
- `src/education/waterfall_engine.py`: UI-independent timing and state machine for the Waterfall education mode.
- `src/education/waterfall_types.py`: Waterfall engine data models and note-bar builder.

**6. Presentational Widgets (`src/ui/widgets/`)**
- `src/ui/widgets/about_dialog.py`: Presentational About, Licenses & Attributions dialog.
- `src/ui/widgets/fx_graphs.py`: Interactive Pedalboard EQ, Compressor, and 2D XY Pad graph control widgets.
- `src/ui/widgets/notation_widget.py`: PyQt6-WebEngine + OpenSheetMusicDisplay dynamic sheet music widget (zero reverse studio dependency).
- `src/ui/widgets/overlays.py`: Loading overlay (AsyncLoadingOverlay), startup splash screen, and dockable slide panel (DockableSlidePanel).
- `src/ui/widgets/pedal_indicator.py`: Pedal indicator widget with hold duration fill bar.
- `src/ui/widgets/piano_keyboard.py`: 88-key visual piano widget with education mode, finger numbers, and hold duration bars.
- `src/ui/widgets/slider_factory.py`: Reusable widget factory for acoustic design and Pedalboard FX slider rows.
- `src/ui/widgets/velocity_curve_graph.py`: Interactive MIDI Velocity Graph Widget with 5 Control Points and 6 Segment Slopes.
- `src/ui/widgets/waterfall_canvas.py`: Synthesia-style Waterfall / Falling Notes drawing canvas.

**7. Views & `pyqtSignal` Contracts (`src/ui/views/`)**
- `src/ui/views/ab_loop_panel.py`: A-B loop and speed trainer control group box for the classic education view.
- `src/ui/views/base_keyboard_view.py`: Base PC keyboard mapping, three-pedal settings, note tolerance, and ZIP backup view.
- `src/ui/views/education_view.py`: Classic education, dynamic notation, A-B loop, and ear training view.
- `src/ui/views/engine_routing_panel.py`: Audio engine selection, output target, Multi-Sample sound pack, and FX profile management left panel.
- `src/ui/views/engine_studio_view.py`: Audio Engine & Effects Studio tab (left routing + right Multi-Sample/FX sub-tabs).
- `src/ui/views/fx_rack_panel.py`: Spotify Pedalboard effect graphs and declarative slider/switch rack panel.
- `src/ui/views/midi_calibration_view.py`: Hardware MIDI input, 5-level calibration, and interactive velocity curve view.
- `src/ui/views/performance_view.py`: Performance and SMF recording/playback view.
- `src/ui/views/profile_velocity_view.py`: Velocity rules and per-profile custom key/chord mapping tab view.
- `src/ui/views/sampler_settings_panel.py`: Multi-Sample piano engine real-time tone, envelope, and stereo perspective settings panel.
- `src/ui/views/sidebar.py`: Left workspace mode navigation menu (Sidebar).
- `src/ui/views/top_bar.py`: Top status, scene profile, metronome, live telemetry, and 3-pedal indicator bar.
- `src/ui/views/waterfall_toolbar.py`: Top toolbar, A-B loop bar, and timeline progress bar for the Waterfall view.
- `src/ui/views/waterfall_view.py`: Waterfall flow and rhythm practice view (zero reverse dependencies).

**8. Domain Controllers (`src/ui/controllers/`)**
- `src/ui/controllers/ab_loop_ui_controller.py`: A-B loop UI synchronization, per-piece loop profiles, and preference persistence controller.
- `src/ui/controllers/audio_controller.py`: Audio engine routing, Multi-Sample sound pack, SFZ bridge, and real-time FX controller.
- `src/ui/controllers/calibration_controller.py`: MIDI calibration profiles, 5-level velocity capture, and velocity curve controller.
- `src/ui/controllers/education_controller.py`: Classical education session state, mode/hand/pedal switching, and sub-runner coordinator.
- `src/ui/controllers/education_input_evaluator.py`: Helper for evaluating classical education user note/pedal presses and step completion.
- `src/ui/controllers/education_playback_controller.py`: Education preview playback, pause/resume, and notation click-to-seek controller.
- `src/ui/controllers/exercise_setup_runner.py`: Scale, chord, and ear training exercise setup and preview runner.
- `src/ui/controllers/export_controller.py`: WAV export, live Carla/PulseAudio capture, and 88-key sample dataset export controller.
- `src/ui/controllers/input_controller.py`: Note, pedal, PC keyboard, hardware MIDI-In/Out, and hanging-voice cleanup controller.
- `src/ui/controllers/keyboard_backup_controller.py`: Base PC keyboard map, three-pedal settings, note tolerance, and ZIP backup controller.
- `src/ui/controllers/performance_controller.py`: Metronome, SMF recording library, play/pause, and playback pedal bar controller.
- `src/ui/controllers/piece_ab_controller.py`: Piece library and background MusicXML/MIDI piece loader controller.
- `src/ui/controllers/piece_practice_runner.py`: Piece practice (waiting step and flowing accompaniment) runner.
- `src/ui/controllers/profile_controller.py`: Scene profiles, PC/MIDI velocity rules, and custom key/chord mapping table controller.
- `src/ui/controllers/sound_fx_profile_controller.py`: Multi-Sample parameter reset and Pedalboard FX profile/preset management controller.
- `src/ui/controllers/waterfall_bridge.py`: Bridge applying actions emitted by WaterfallView to audio/piano/metrics layers.

**9. Main Window, Chrome, Wiring & Session (`src/ui/`)**
- `src/ui/main_window.py`: Piano Studio Pro main application window — thin coordinator (Composition + Signal/Slot).
- `src/ui/session_persistence.py`: Session UI state and splitter geometry save/restore manager.
- `src/ui/signal_wiring.py`: Wiring module connecting all view signals in the main window to their respective controllers.
- `src/ui/studio_assembler.py`: Controller, view, and splitter setup factory for PianoStudioPro.
- `src/ui/window_chrome.py`: Window chrome: fullscreen, keyboard hiding, edge slide-out, UI scaling, and double-click reset.

## Entry Point, Bootstrap & Facades

### `piano_studio_pro.py`
> Thin application entry point for Piano Studio Pro.

**Public Functions:**
- `main() -> int`

### `src/bootstrap.py`
> Cross-platform 'uv'/venv environment bootstrapper and QtWebEngine configuration.

**Public Functions:**
- `configure_webengine_env() -> None`
- `find_or_install_uv(base_dir: str) -> str`
- `ensure_uv_virtualenv(base_dir: str) -> None`

## 1. Utilities, Constants & UI Schemas (`src/utils/`)

### `src/utils/edu_options.py`
> Canonical key <-> i18n mappings and QComboBox helpers for education mode selectors.

**Public Functions:**
- `translate_theory_name(canonical: str) -> str`
- `populate_combo_options(cmb: Any, options: Sequence[OptionSpec], keep_canonical: str = '') -> None`
- `populate_theory_combo(cmb: Any, canonical_names: Sequence[str], keep_canonical: str = '') -> None`
- `retranslate_combo_items(cmb: Any, options: Sequence[OptionSpec]) -> None`
- `retranslate_theory_combo(cmb: Any) -> None`
- `combo_canonical(cmb: Any) -> str`
- `set_combo_canonical(cmb: Any, canonical: str, *, block_signals: bool = True) -> bool`

### `src/utils/i18n.py`
> PyQt6-independent application-wide internationalization (i18n) manager.

#### `class I18nManager`
*Load JSON-based language catalogs, resolve translations, and broadcast language changes.*
- **Methods:**
  - `__init__(locales_dir: pathlib.Path | str = LOCALES_DIR, default_language: str = DEFAULT_LANGUAGE, supported_languages: dict[str, str] | None = None) -> None`
  - `reload() -> None`
  - `available_languages() -> dict[str, str]`
  - `get_language() -> str`
  - `set_language(lang_code: str) -> str`
  - `subscribe(callback: Callable[[str], None]) -> None`
  - `unsubscribe(callback: Callable[[str], None]) -> None`
  - `t(key: str, **kwargs: Any) -> str`

**Public Functions:**
- `t(key: str, **kwargs: Any) -> str`
- `set_language(lang_code: str) -> str`
- `get_language() -> str`
- `available_languages() -> dict[str, str]`
- `subscribe_language_change(callback: Callable[[str], None]) -> None`
- `unsubscribe_language_change(callback: Callable[[str], None]) -> None`

### `src/utils/logger.py`
> Session logging, Sentry integration, and detailed crash reporting tools.

#### `class SessionLogger`
*Simple logger that writes background session logs to disk.*
- **Methods:**
  - `__init__(log_path: str) -> None`
  - `info(msg: str) -> None`
  - `warn(msg: str) -> None`
  - `error(msg: str) -> None`

**Public Functions:**
- `format_crash_with_locals(exc_type: Type[BaseException], exc_value: BaseException, exc_tb: Optional[TracebackType]) -> str`
- `install_global_exception_hook() -> None`

### `src/utils/music_theory.py`
> Scientific pitch notation (SPN), scales, intervals, and live chord detection.

**Public Functions:**
- `midi_to_spn(midi_val: int) -> str`
- `spn_to_midi(spn_str: str) -> Optional[int]`
- `detect_live_chord(midi_notes: Iterable[int]) -> str`

## 2. Persistence & Profile Repositories (`src/storage/`)

### `src/storage/backup_service.py`
> Service for exporting and importing user data as ZIP archives.

**Public Functions:**
- `export_user_data_archive(config_dir: str, out_zip_path: str) -> int`
- `import_user_data_archive(config_dir: str, in_zip_path: str) -> int`

### `src/storage/profile_repository.py`
> Generic JSON repository layer for scene, sound, FX, and calibration profiles.

#### `class JsonProfileRepository`
*Shared CRUD repository for single-folder JSON profiles (sound, FX, calibration).*
- **Methods:**
  - `__init__(directory: str, default_data: dict[str, Any], label: str, builtin_presets: Optional[dict[str, dict[str, Any]]] = None) -> None`
  - `scan() -> list[str]`
  - `is_protected(name: str) -> bool`
  - `load(name: str) -> dict[str, Any]`
  - `save(name: str, data: dict[str, Any]) -> bool`
  - `delete(name: str) -> bool`

#### `class SceneProfileRepository`
*Scene (`scenes/`) and backward-compatible keyboard (`profiles/`) profile repository.*
- **Methods:**
  - `__init__(config_dir: str = CONFIG_DIR, legacy_profiles_dir: str = PROFILES_DIR) -> None`
  - `scan() -> list[str]`
  - `load(name: str) -> tuple[dict[str, Any], Optional[dict[str, Any]]]`
  - `save(name: str, payload: dict[str, Any]) -> bool`
  - `delete(name: str) -> bool`

**Public Functions:**
- `sanitize_profile_name(name: str) -> str`
- `build_default_profile_repositories(config_dir: str = CONFIG_DIR) -> dict[str, Any]`

### `src/storage/settings_store.py`
> Persistence manager for application-wide settings (global_settings.json).

#### `class SettingsStore`
*Repository for reading/writing `global_settings.json` and safely merging with defaults.*
- **Methods:**
  - `__init__(config_dir: str = CONFIG_DIR) -> None`
  - `load() -> dict[str, Any]`
  - `save(settings: dict[str, Any]) -> bool`

## 3. Audio & DSP Engines (`src/audio/`)

### `src/audio/engine_router.py`
> Audio output scanning, PipeWire/PulseAudio routing, and sfizz process manager (PyQt6-independent).

#### `class SfizzProcessManager`
*Manages the external `sfizz_jack` process, log file, and PipeWire/Pedalboard connections.*
- **Methods:**
  - `__init__(fx_bridge: Optional[SfizzPedalboardBridge] = None) -> None`
  - `is_running() -> bool`
  - `stop_cleanly() -> None`
  - `start(sfz_path: str, audio_info: dict[str, Any]) -> None`
  - `read_error_tail() -> str`
  - `route_through_pedalboard_bridge(audio_info: dict[str, Any]) -> bool`
  - `connect_midi_via_pipewire() -> None`

**Public Functions:**
- `scan_unified_audio_outputs() -> dict[str, dict[str, Any]]`
- `apply_pulse_default_sink(pa_sink: Optional[str]) -> None`
- `get_pulse_default_monitor() -> Optional[str]`

### `src/audio/metronome.py`
> PyQt6-independent metronome audio engine generating real-time click sounds.

#### `class MetronomeEngine`
*Sounddevice-based low-latency metronome engine.*
- **Methods:**
  - `__init__() -> None`
  - `start(device: Optional[Any] = None) -> None`
  - `stop() -> None`

### `src/audio/pedalboard_rack.py`
> Spotify Pedalboard Studio Effect Chain (shared DSP for Physical Piano Engine and SFZ).

#### `class PedalboardMasterRack`
*Real-time and offline (WAV export) Spotify Pedalboard Studio Effect Chain*
- **Methods:**
  - `__init__(sr: int = 48000) -> None`
  - `set_samplerate(sr: int) -> None`
  - `update_params(new_params: dict[str, Any]) -> None`
  - `process_stereo_inplace(mix_l: np.ndarray, mix_r: np.ndarray, reset: bool = False) -> None`

### `src/audio/sample_exporter.py`
> Dry (FX-free) WAV export module with a -72 dBFS silence threshold for the physical synthesizer.

**Public Functions:**
- `db_to_linear(db_value: float) -> float`
- `format_sample_filename(midi_note: int, layer_name: str) -> str`
- `build_single_note_events(midi_note: int, velocity: int, hold_sec: Optional[float] = None) -> List[dict]`
- `build_mode_mech_overrides(mode: str, base_params: Optional[Dict[str, Any]] = None, active_mech_key: Optional[str] = None) -> Dict[str, float]`
- `trim_audio_at_threshold(audio: np.ndarray, sample_rate: int, threshold_db: float = DEFAULT_SILENCE_THRESHOLD_DB, min_duration_sec: float = 0.08, fade_out_ms: float = 8.0, trim_leading: bool = False) -> np.ndarray`
- `build_mechanical_export_tasks(layers: Sequence[Tuple[str, int]], base_params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]`
- `build_export_plan(modes: Sequence[str], layers: Sequence[Tuple[str, int]], base_params: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]`
- `export_synth_dataset(render_fn: RenderFn, out_dir: str, modes: Sequence[str], layers: Optional[Sequence[Tuple[str, int]]] = None, base_params: Optional[Dict[str, Any]] = None, threshold_db: float = DEFAULT_SILENCE_THRESHOLD_DB, progress_cb: Optional[ProgressCb] = None) -> Dict[str, int]`

### `src/audio/sampler/cpp_sampler_kernel.py`
> C++ multi-sample DSP bridge, ctypes structures, sample rate query, and NumPy fallback.

**Public Functions:**
- `get_native_samplerate(device: Any = None) -> int`
- `get_or_compile_sampler_cpp() -> Optional[ctypes.CDLL]`
- `render_sampler_voices_numpy(voices: list[dict[str, Any]], mix_l: np.ndarray, mix_r: np.ndarray, frames: int, poly_start: float, poly_end: float, sustain_level: float, sostenuto_level: float, rel_mul: float, retrig_mul: float, half_mul: float, use_half: bool) -> list[dict[str, Any]]`

### `src/audio/sampler/driver.py`
> MultiSamplePianoDriver: C++ 4-point Hermite stereo multi-sample piano audio driver.

#### `class MultiSamplePianoDriver`
*Piano audio driver with C++ stereo multi-sample and Pedalboard FX support.*
- **Methods:**
  - `__init__(pack_path: str = '', auto_load: bool = True, async_load: bool = True) -> None`
  - `has_pack() -> bool`
  - `load_sample_pack(pack_path: str, async_load: bool = True) -> bool`
  - `reload_default_pack(preferred_path: str = '', async_load: bool = True) -> bool`
  - `get_pack_status() -> dict[str, Any]`
  - `update_params(params: dict[str, Any]) -> None`
  - `update_fx_params(fx_p: dict[str, Any]) -> None`
  - `prewarm_notes(notes_iterable: Iterable[int]) -> None`
  - `start(device: Any = None) -> bool`
  - `stop() -> None`
  - `panic_all_notes_off() -> None`
  - `note_on(note: int, vel: int) -> None`
  - `note_off(note: int) -> None`
  - `set_cc(cc: int, val: int) -> None`
  - `render_events_offline_to_wav(events: list[dict[str, Any]], out_wav: str, bypass_fx: bool = False, stop_threshold_db: Optional[float] = None, max_duration_sec: Optional[float] = None, min_duration_sec: float = 0.25, trim_leading: bool = False, **kwargs: Any) -> bool`

### `src/audio/sampler/offline_renderer.py`
> Offline WAV renderer for the Multi-Sample piano engine.

**Public Functions:**
- `create_offline_sampler_driver(source_driver: Any, bypass_fx: bool = False) -> Any`
- `dispatch_offline_sampler_event(driver: Any, ev: dict[str, Any]) -> None`
- `render_events_offline_to_wav(source_driver: Any, events: list[dict[str, Any]], out_wav: str, bypass_fx: bool = False, stop_threshold_db: Optional[float] = None, max_duration_sec: Optional[float] = None, min_duration_sec: float = 0.25, trim_leading: bool = False, **_unused: Any) -> bool`

### `src/audio/sampler/sample_pack.py`
> Multi-Sample piano pack (.pspk) reader, RAM bank, and note/velocity mapper.

#### `class SampleClip`
*Single note/velocity sample held in RAM as int16 stereo.*
- **Fields:** `root_note: int`, `vel_center: float`, `sr: int`, `left: np.ndarray`, `right: np.ndarray`, `gain: float`

#### `class MultiSampleBank`
*Loads stereo samples from a `.pspk` archive into RAM and maps them to 88 keys.*
- **Methods:**
  - `__init__(pack_path: str, async_load: bool = True) -> None`
  - `get_key_release_clip(midi_note: int) -> Optional[SampleClip]`
  - `get_pedal_clip(is_down: bool, round_robin: int = 0) -> Optional[SampleClip]`
  - `load_all_sync() -> None`
  - `close() -> None`
  - `resolve_note_layers(midi_note: int, vel_norm: float, target_sr: int) -> Optional[tuple[SampleClip, float, Optional[SampleClip], float, float]]`
  - `get_status_dict() -> dict[str, Any]`

**Public Functions:**
- `find_default_sample_pack() -> str`
- `scan_available_sample_packs(extra_paths: tuple[str, ...] = ()) -> list[dict[str, Any]]`

### `src/audio/sampler/voice_engine.py`
> Multi-Sample piano engine real-time command processor and audio callback kernel.

**Public Functions:**
- `process_sampler_commands(driver: Any) -> None`
- `sampler_audio_callback(driver: Any, outdata: np.ndarray, frames: int, time_info: Any, status: Any) -> None`

### `src/audio/sfizz_bridge.py`
> Bridge that captures SFZ Engine (sfizz_jack) audio and routes it through the Pedalboard effect chain.

#### `class SfizzPedalboardBridge`
*Bridge that captures sfizz audio with 100% isolation via a PipeWire/PulseAudio*
- **Methods:**
  - `__init__(fx_rack: PedalboardMasterRack) -> None`
  - `recorded_chunks() -> list[np.ndarray]`
  - `recorded_chunks(value: list[np.ndarray]) -> None`
  - `stop_recording() -> list[np.ndarray]`
  - `start(device: Any = None, pa_sink: Optional[str] = None) -> bool`
  - `stop() -> None`
  - `shutdown() -> None`

## 4. MIDI, Keyboard Bridge & Score Parser (`src/midi/`)

### `src/midi/input_mapper.py`
> PC keyboard key mapping, velocity rule engine, and MIDI offset calculator.

**Public Functions:**
- `apply_midi_velocity_offsets(profile_data: dict[str, Any], midi_note: int, current_vel: int) -> int`
- `calculate_pc_velocity(profile_data: dict[str, Any], midi_note: int) -> int`
- `resolve_key_to_midi_notes(key_name: str, profile_data: dict[str, Any], base_keymap: dict[str, int], shift_active: bool = False) -> list[int]`

### `src/midi/keyboard_bridge.py`
> Cross-platform (Linux evdev & Windows pynput) background hardware keyboard listener.

#### `class CrossPlatformKeyboardBridge(QObject)`
*Captures hardware keyboard key events via Linux evdev and Windows pynput.*
- **Signals:** `key_pressed(str)`, `key_released(str)`, `permission_error()`
- **Methods:**
  - `__init__() -> None`
  - `stop() -> None`

### `src/midi/midi_io.py`
> rtmidi input/output port management and thread-safe raw MIDI transmission.

#### `class MidiIOManager`
*Manages the lifecycle of external and virtual MIDI ports.*
- **Methods:**
  - `__init__() -> None`
  - `init_outputs() -> None`
  - `get_output_ports() -> list[str]`
  - `select_output_port(port_text: str) -> None`
  - `send_raw_midi(msg: list[int]) -> None`
  - `get_input_ports(callback: Optional[Callable] = None) -> list[str]`
  - `select_input_port(port_name: str) -> None`
  - `close_all() -> None`

### `src/midi/musicxml_builder.py`
> MusicXML reading, generation, and pedal span extraction helpers.

**Public Functions:**
- `strip_xml_ns(tag: str) -> str`
- `read_raw_musicxml_string(filepath: str) -> str`
- `div_to_xml_type_and_dot(div_val: int) -> tuple[int, str, bool]`
- `steps_to_musicxml(title: str, steps: list[dict[str, Any]]) -> str`
- `extract_pedal_spans_from_events(events: list[dict[str, Any]], total_dur: Optional[float] = None) -> list[dict[str, Any]]`
- `extract_xml_pedal_cc_with_m21_map(root_el: ET.Element, measure_ql_map: dict[int, float], ql_to_sec_fn: Callable[[float], float]) -> list[dict[str, Any]]`

### `src/midi/piece_parser.py`
> MusicXML (.xml/.musicxml/.mxl) and MIDI (.mid) step-queue and notation parser.

#### `class PieceStepParser`
*music21-based MusicXML and MIDI step-queue, pedal, and notation parser.*
- **Methods:**
  - `parse_file(filepath: str, quantize_ms: int = 45) -> dict[str, Any]`
  - `parse_musicxml(filepath: str) -> dict[str, Any]`
  - `parse_midi(filepath: str, quantize_sec: float = 0.045) -> dict[str, Any]`

#### `class PieceLoaderThread(QThread)`
*Background thread that parses MusicXML, MXL, and MIDI files without freezing the UI.*
- **Signals:** `piece_ready(dict)`, `piece_error(str)`
- **Methods:**
  - `__init__(filepath: str, quantize_ms: int = 45) -> None`
  - `cancel() -> None`
  - `run() -> None`

### `src/midi/recorder.py`
> SMF (Standard MIDI File) writer and recording/piece library file operations.

**Public Functions:**
- `write_smf_to_disk(events: list[dict[str, Any]], filepath: str) -> None`
- `list_library_files(recordings_dir: str, pieces_dir: str) -> list[tuple[str, str, str]]`
- `rename_recording_file(filepath: str, new_name: str) -> str`
- `delete_recording_file(filepath: str) -> bool`

### `src/midi/score_extractors.py`
> Low-level MusicXML (music21) and MIDI (mido) note, tempo, and track extractors.

**Public Functions:**
- `sanitize_overlapping_notes(raw_notes: list[tuple[Any, ...]]) -> list[tuple[Any, ...]]`
- `build_m21_tempo_converter(flat_score: Any) -> Callable[[float], float]`
- `build_m21_dynamic_lookup(flat_score: Any, m21_mod: Any) -> Callable[[float], int]`
- `extract_m21_part_notes(part: Any, default_staff_id: int, ql_to_sec: Callable[[float], float], get_dyn_vel_at: Callable[[float], int], xml_fingers: dict[tuple[float, int], int]) -> list[tuple[float, float, int, int, int, float]]`
- `assign_midi_track_staves(mid: mido.MidiFile, active_tracks: list[int]) -> dict[int, int]`
- `ticks_to_sec_with_map(target_tick: int, tempo_map: list[tuple[int, int]], tpb: int) -> float`
- `iter_track_with_abs_ticks(track: Any) -> list[tuple[int, Any]]`

### `src/midi/sequencer.py`
> Timeline-based MIDI/MusicXML event player (SequencerPlayer).

#### `class SequencerPlayer(QObject)`
*Sequencer that dispatches piece events in real time according to the speed ratio.*
- **Signals:** `note_event(int, bool, int)`, `finger_event(int, int)`, `cc_event(int, int)`, `playback_finished()`
- **Methods:**
  - `__init__() -> None`
  - `is_playing() -> bool`
  - `get_current_piece_time() -> float`
  - `start_playback(events: List[dict], speed_ratio: float = 1.0, start_offset: float = 0.0) -> None`
  - `pause_playback() -> float`
  - `resume_playback(speed_ratio: Optional[float] = None) -> float`
  - `stop_playback(reset_pause: bool = True) -> None`

### `src/midi/velocity_curve.py`
> 5-point, 6-segment sloped MIDI velocity curve mathematical model.

#### `class VelocityCurveModel`
*Pure Python/NumPy MIDI velocity curve and 128-entry LUT calculator.*
- **Methods:**
  - `__init__() -> None`
  - `load_from_profile_dict(data: dict[str, Any]) -> None`
  - `export_to_profile_dict(target_dict: dict[str, Any]) -> None`
  - `set_node_x(level_name: str, new_x: int) -> bool`
  - `set_all_slopes(slope_val: float) -> None`
  - `apply_preset(preset_name: str) -> bool`
  - `get_full_anchors() -> tuple[list[int], list[int]]`
  - `eval_segment(t: float, slope: float) -> float`
  - `recompute_lut() -> np.ndarray`
  - `map_velocity(raw_velocity: int) -> int`

## 5. Headless Education & Waterfall Engines (`src/education/`)

### `src/education/ab_loop_manager.py`
> A-B loop range calculation, Speed Trainer, and per-piece profile management.

#### `class ABLoopState`
*A-B loop state synchronized between the Education and Waterfall views.*
- **Fields:** `enabled: bool`, `start_step: int`, `end_step: int`, `speed_up: bool`, `target_tempo: int`

#### `class ABLoopManager`
*Per-piece A-B loop CRUD manager over `global_settings['piece_ab_profiles']`.*
- **Methods:**
  - `get_piece_key(piece_data: Optional[dict]) -> str`
  - `sync_state_to_settings(global_settings: Dict, piece_data: Optional[dict], state: ABLoopState) -> None`
  - `load_piece_profiles(global_settings: Dict, piece_data: Optional[dict]) -> Tuple[List[str], str, Optional[ABLoopState]]`
  - `save_profile(global_settings: Dict, piece_data: dict, profile_name: str, state: ABLoopState) -> None`
  - `select_profile(global_settings: Dict, piece_data: dict, profile_name: str) -> bool`
  - `delete_profile(global_settings: Dict, piece_data: dict, profile_name: str) -> bool`

**Public Functions:**
- `clamp_ab_range(start_step: int, end_step: int, total_steps: int) -> Tuple[int, int]`
- `compute_loop_indices_and_end_sec(steps: List[dict], start_step: int, end_step: int) -> Tuple[int, int, float]`
- `compute_speed_trainer_bump(enabled: bool, current_tempo: int, target_tempo: int, increment: int = 5) -> Optional[int]`
- `build_notation_ab_highlight(enabled: bool, is_piece_mode: bool, steps: List[dict], start_step: int, end_step: int, profile_name: str = '') -> Tuple[bool, float, float, str, str]`

### `src/education/auto_hand_scheduler.py`
> Scheduler separating auto-hand note release timers from step advance timers.

#### `class AutoHandScheduler`
*Lifecycle manager for step timers and auto-hand note release timers.*
- **Methods:**
  - `__init__(note_trigger_cb: Callable[[int, bool, int], None], is_user_holding_cb: Callable[[int], bool], timer_factory: Optional[Callable[[], Any]] = None, parent: Any = None) -> None`
  - `clear_step_timers() -> None`
  - `schedule_step_callback(delay_ms: int, callback: Callable[[], None]) -> Any`
  - `trigger_auto_notes(auto_notes: Iterable[int], durs_dict: Dict[int, float], vels_dict: Dict[int, int], speed_ratio: float) -> None`
  - `release_all_auto_notes() -> None`
  - `release_all() -> None`

### `src/education/classical_engine.py`
> Classical education (waiting / flowing accompaniment) step, window, and pedal calculation engine.

**Public Functions:**
- `split_step_user_and_auto(step: dict, hand_mode: str) -> Tuple[Set[int], Set[int]]`
- `split_step_by_hand_index(step: dict, hand_idx: int) -> Tuple[Set[int], Set[int]]`
- `find_next_user_guide_notes(steps: List[dict], after_idx: int, hand_mode: str) -> Set[int]`
- `compute_total_piece_duration(steps: List[dict], pedal_spans: List[dict]) -> float`
- `compute_flowing_frame(steps: List[dict], piece_now: float, hand_mode: str) -> Tuple[int, Set[int], Set[int]]`
- `is_note_valid_in_flowing_window(midi_note: int, active_targets: Set[int], steps: List[dict], piece_now: float, tol_sec: float, hand_mode: str) -> bool`
- `is_early_next_step_note(midi_note: int, steps: List[dict], step_idx: int, hand_mode: str, tol_sec: float, current_step_satisfied: bool) -> bool`
- `compute_waiting_step_advance_delay_ms(steps: List[dict], step_idx: int, speed_ratio: float, elapsed_ms: float) -> int`
- `compute_playback_pedal_visual(pedal_spans: List[dict], pedal_key: str, piece_now: float, speed_ratio: float) -> Optional[Dict[str, object]]`
- `compute_ql_timeline_position(ql_timeline: List[Tuple[float, float]], ql_times: List[float], piece_now: float) -> Tuple[int, float]`
- `format_performance_report(rep: Dict[str, object], streak: int, completed: int) -> str`

### `src/education/ear_training.py`
> Ear training (interval, chord, melody) question generator and playback scheduling helpers.

#### `class EarQuestion`
*Generated ear-training question.*
- **Fields:** `mode_kind: str`, `root_midi: int`, `notes: List[int]`, `is_simultaneous: bool`, `title: str`, `notes_list_text: str`, `prompt_text: str`

**Public Functions:**
- `generate_ear_question(mode_txt: str, octave: int, rng: Optional[random.Random] = None) -> EarQuestion`
- `build_ear_prompt_schedule(notes: List[int], is_simultaneous: bool) -> List[Tuple[int, int, bool, int]]`
- `format_ear_hint_text(notes: List[int]) -> str`

### `src/education/fingering.py`
> Anatomical piano fingering engine for scales, chords, and melodic lines.

**Public Functions:**
- `compute_chord_fingers(notes: List[int], is_right: bool) -> List[int]`
- `compute_scale_or_chord_Traversal_fingers(seq: List[int], is_chord: bool, root_name: str = 'C', dir_text: str = '') -> List[int]`
- `compute_smart_hand_fingerings_for_steps(steps: List[dict], xml_finger_map: Optional[Dict[Tuple[float, int], int]] = None) -> None`

### `src/education/metrics.py`
> Real-time timing (ms) and dynamics (velocity) performance report calculator.

#### `class PerformanceMetricsTracker`
*Real-Time Timing (ms) and Dynamics (Velocity) Performance Tracker.*
- **Methods:**
  - `__init__() -> None`
  - `reset() -> None`
  - `mark_step_ready() -> None`
  - `record_hit(is_correct: bool, user_vel: int, target_vel: int = 85, timing_delta_ms: Optional[float] = None) -> str`
  - `build_summary_dict() -> Dict[str, object]`

### `src/education/notation_cache.py`
> MusicXML fingering injection and disk-based notation cache.

**Public Functions:**
- `compute_xml_hash(xml_str: str) -> str`
- `inject_fingerings_into_musicxml(xml_str: str, steps: List[dict]) -> str`
- `get_or_build_cached_notation_xml(xml_str: str, steps: List[dict], cache_dir: Optional[str] = None) -> str`

### `src/education/scale_chord_trainer.py`
> Pure note-sequence, step, and label generators for scale and chord exercises.

**Public Functions:**
- `compute_scale_or_chord_notes(mode_txt: str, root_name: str, chosen_type: str, octave: int, dir_or_inv: str) -> Tuple[bool, List[int], str]`
- `build_scale_chord_musicxml_steps(seq: List[int], is_chord: bool, include_arpeggio_preview: bool = False) -> List[Dict[str, set]]`
- `build_scale_progress_html(seq: List[int], current_idx: int) -> str`
- `format_notes_with_fingers(notes: List[int], fingers_map: Dict[int, int]) -> str`

### `src/education/waterfall_engine.py`
> UI-independent timing and state machine for the Waterfall education mode.

#### `class WaterfallEngine`
*Pure-Python rhythm, waiting, A-B loop, and hit evaluation engine for Waterfall mode.*
- **Methods:**
  - `__init__() -> None`
  - `load_piece_data(piece_data: Optional[dict]) -> Tuple[List[dict], List[dict], float, int]`
  - `clear_waiting_state() -> None`
  - `stop_and_reset() -> WaterfallActions`
  - `prepare_resume_if_ended() -> None`
  - `seek_by_delta(delta_sec: float) -> WaterfallActions`
  - `tick(dt: float, cfg: WaterfallConfig, pedal_states: Dict[str, bool]) -> WaterfallActions`
  - `on_user_note_event(midi_note: int, pressed: bool, user_vel: int, cfg: WaterfallConfig, pedal_states: Dict[str, bool]) -> WaterfallActions`
  - `on_user_pedal_event(is_down: bool, cfg: WaterfallConfig, pedal_states: Dict[str, bool]) -> WaterfallActions`

### `src/education/waterfall_types.py`
> Waterfall engine data models and note-bar builder.

#### `class WaterfallConfig`
*Practice configuration passed to the Waterfall engine on every frame/event.*
- **Fields:** `mode_idx: int`, `hand_idx: int`, `pedal_idx: int`, `tempo_pct: int`, `tolerance_sec: float`, `loop: ABLoopState`

#### `class WaterfallActions`
*Side effects produced by the engine for application to the UI and audio layers.*
- **Fields:** `auto_hand_triggers: List[Tuple[Set[int], Dict, Dict, float]]`, `auto_pedal_triggers: List[Tuple[Dict, Dict]]`, `pedal_step_targets: Optional[Set[str]]`, `sequencer_notes: List[Tuple[int, bool, int, Optional[int]]]`, `sequencer_ccs: List[Tuple[int, int]]`, `piano_highlights: Optional[Dict[str, object]]`, `piano_wrong_add: Optional[int]`, `piano_wrong_discard: Optional[int]`, `piano_correct_add: Optional[int]`, `clean_hanging_voices: bool`, `clear_piano_highlights: bool`, `mark_step_ready: bool`, `hit_record: Optional[Dict[str, object]]`, `new_tempo_pct: Optional[int]`, `status_text: Optional[str]`, `completed_piece: bool`, `reset_tick_clock: bool`

**Public Functions:**
- `make_hit_record(is_correct: bool, user_vel: int, target_vel: int, timing_delta_ms: Optional[float] = None, status_prefix: str = '') -> Dict[str, object]`
- `build_waterfall_note_bars(piece_data: Optional[dict]) -> Tuple[List[dict], float]`

## 6. Presentational Widgets (`src/ui/widgets/`)

### `src/ui/widgets/about_dialog.py`
> Presentational About, Licenses & Attributions dialog.

#### `class AboutLicensesDialog(QDialog)`
*Modal dialog displaying application license, sound pack attributions, and library credits.*
- **Methods:**
  - `__init__(pack_status: Optional[Dict[str, Any]] = None, parent: Optional[QWidget] = None) -> None`

### `src/ui/widgets/fx_graphs.py`
> Interactive Pedalboard EQ, Compressor, and 2D XY Pad graph control widgets.

#### `class InteractiveEQGraphWidget(QWidget)`
*Drag-and-drop frequency/gain (Bode Plot) graph for the 6-band Pedalboard EQ.*
- **Signals:** `params_changed(str, int)`
- **Methods:**
  - `__init__(fx_params: dict[str, Any]) -> None`
  - `paintEvent(_event: Any) -> None`
  - `mousePressEvent(event: Any) -> None`
  - `mouseMoveEvent(event: Any) -> None`
  - `mouseReleaseEvent(_event: Any) -> None`

#### `class InteractiveCompressorGraphWidget(_DragSurfaceWidget)`
*Compressor threshold and ratio graphical controller.*
- **Methods:**
  - `__init__(fx_params: dict[str, Any]) -> None`
  - `paintEvent(_event: Any) -> None`

#### `class InteractiveXYPadWidget(_DragSurfaceWidget)`
*2D XY control surface (for Reverb, Echo, or Stereo Stage).*
- **Methods:**
  - `__init__(params_ref: dict[str, Any], x_key: str, y_key: str, x_range: tuple[int, int], y_range: tuple[int, int], title: str, x_lbl: str, y_lbl: str, defaults: dict[str, Any], accent: QColor) -> None`
  - `paintEvent(_event: Any) -> None`

### `src/ui/widgets/notation_widget.py`
> PyQt6-WebEngine + OpenSheetMusicDisplay dynamic sheet music widget (zero reverse studio dependency).

#### `class SilentWebEnginePage(QWebEnginePage)`
*Page subclass that suppresses WebEngine JS console noise.*
- **Methods:**
  - `javaScriptConsoleMessage(_level: Any, _message: str, _line_number: int, _source_id: str) -> None`

#### `class DynamicNotationWidget(QWidget)`
*Interactive sheet music viewer widget based on OpenSheetMusicDisplay.*
- **Signals:** `seek_requested(float)`, `render_will_start(str)`, `preferences_changed(int, bool, bool)`, `piano_toggle_requested()`, `fullscreen_toggle_requested()`
- **Methods:**
  - `__init__(parent: Optional[QWidget] = None) -> None`
  - `showEvent(event: Any) -> None`
  - `apply_saved_preferences(zoom_pct: int, horizontal: bool, follow_cursor: bool) -> None`
  - `load_musicxml(xml_str: str, title: str = '') -> None`
  - `sync_to_ql(ql_val: float, state: str = 'target', force: bool = False) -> None`
  - `set_cursor_state(state: str) -> None`
  - `adjust_zoom(delta: float) -> None`
  - `toggle_follow_cursor(checked: bool) -> None`
  - `retranslate_ui() -> None`
  - `center_cursor() -> None`
  - `set_ab_loop_highlight(enabled: bool, ql_a: float, ql_b: float, label_a: str = 'A', label_b: str = 'B') -> None`

### `src/ui/widgets/overlays.py`
> Loading overlay (AsyncLoadingOverlay), startup splash screen, and dockable slide panel (DockableSlidePanel).

#### `class AsyncLoadingOverlay(QWidget)`
*Loading overlay shown while MusicXML, MXL, and MIDI files are parsed in the background.*
- **Methods:**
  - `__init__(parent: Optional[QWidget] = None) -> None`
  - `paintEvent(_event: Any) -> None`
  - `show_loading(title: str = '', subtitle: str = '') -> None`
  - `hide_loading() -> None`

#### `class StudioStartupSplashScreen(QWidget)`
*Piano studio startup loading splash screen.*
- **Methods:**
  - `__init__() -> None`
  - `set_progress(val: int, message: str = '') -> None`
  - `finish(win: Optional[QWidget]) -> None`

#### `class DockableSlidePanel(QObject)`
*Panel controller providing hide, pin, and slide-out behavior in normal and fullscreen modes.*
- **Methods:**
  - `__init__(target_widget: QWidget, dock_container: Any, dock_type: str, dock_index: int, overlay_parent: QWidget, orientation: str, pin_button: Any, initial_pinned: bool = True, hide_pin_in_normal_mode: bool = True) -> None`
  - `toggle_pinned() -> None`
  - `update_pin_button_text() -> None`
  - `set_pinned(pinned: bool) -> None`
  - `slide_in() -> None`
  - `slide_out() -> None`
  - `start_hide_timer() -> None`
  - `cancel_hide_timer() -> None`

### `src/ui/widgets/pedal_indicator.py`
> Pedal indicator widget with hold duration fill bar.

#### `class PedalIndicatorWidget(QWidget)`
*Visual indicator with education feedback for Sustain, Sostenuto, and Soft pedals.*
- **Methods:**
  - `__init__(title: str, short_title: str = '', parent: Optional[QWidget] = None) -> None`
  - `setText(txt: str) -> None`
  - `set_compact(compact: bool, scale: Optional[float] = None) -> None`
  - `setStyleSheet(_s: str) -> None`
  - `reset_edu() -> None`
  - `set_pedal_state(active: bool, level: Optional[float] = None) -> None`
  - `set_edu_visual(target: bool = False, guide: bool = False, correct: bool = False, wrong: bool = False, progress: float = 0.0, extra_text: str = '') -> None`
  - `paintEvent(_event: Any) -> None`

### `src/ui/widgets/piano_keyboard.py`
> 88-key visual piano widget with education mode, finger numbers, and hold duration bars.

#### `class Piano88Widget(QWidget)`
*88-key interactive piano keyboard and education highlighting component.*
- **Signals:** `note_clicked(int, bool)`, `clicked_anywhere()`
- **Methods:**
  - `__init__() -> None`
  - `request_redraw() -> None`
  - `clear_education_highlights() -> None`
  - `set_education_highlights(guide: Optional[Any] = None, target: Optional[Any] = None, correct: Optional[Any] = None, wrong: Optional[Any] = None, hold_progress: Optional[dict[int, float]] = None, fingers: Optional[dict[int, int]] = None) -> None`
  - `set_note_state(note: int, velocity: int, active: bool) -> None`
  - `paintEvent(_event: Any) -> None`
  - `mousePressEvent(event: Any) -> None`
  - `mouseReleaseEvent(_event: Any) -> None`

### `src/ui/widgets/slider_factory.py`
> Reusable widget factory for acoustic design and Pedalboard FX slider rows.

**Public Functions:**
- `format_fx_value(val: int, scale: float, unit: str) -> str`
- `build_extreme_slider_row(val: int, norm_min: int, norm_max: int, ext_min: int, ext_max: int, unit: str, on_value_changed: Callable[[int, QLabel], None]) -> tuple[QHBoxLayout, QSlider, QLabel, QPushButton]`

### `src/ui/widgets/velocity_curve_graph.py`
> Interactive MIDI Velocity Graph Widget with 5 Control Points and 6 Segment Slopes.

#### `class VelocityCurveGraphWidget(QWidget)`
*Pure visual MIDI velocity curve editor built on VelocityCurveModel.*
- **Signals:** `curve_changed()`
- **Methods:**
  - `__init__(parent: Optional[QWidget] = None) -> None`
  - `x_points() -> list[int]`
  - `x_points(value: list[int]) -> None`
  - `y_points() -> list[int]`
  - `y_points(value: list[int]) -> None`
  - `slopes() -> list[float]`
  - `slopes(value: list[float]) -> None`
  - `lut() -> np.ndarray`
  - `load_from_profile_dict(data: dict[str, Any]) -> None`
  - `export_to_profile_dict(target_dict: dict[str, Any]) -> None`
  - `set_node_x(level_name: str, new_x: int) -> None`
  - `set_all_slopes(slope_val: float) -> None`
  - `apply_preset(preset_name: str) -> None`
  - `set_last_hit(raw_vel: int, out_vel: int) -> None`
  - `paintEvent(_event: Any) -> None`
  - `mousePressEvent(event: Any) -> None`
  - `mouseMoveEvent(event: Any) -> None`
  - `mouseReleaseEvent(_event: Any) -> None`
  - `wheelEvent(event: Any) -> None`

### `src/ui/widgets/waterfall_canvas.py`
> Synthesia-style Waterfall / Falling Notes drawing canvas.

#### `class WaterfallCanvasWidget(QWidget)`
*Canvas rendering falling note blocks, octave guides, and sustain pedal strips.*
- **Signals:** `seek_delta_requested(float)`, `clicked_anywhere()`
- **Methods:**
  - `__init__(piano_widget: Piano88Widget) -> None`
  - `set_visual_data(note_bars: list[dict[str, Any]], pedal_spans: list[dict[str, Any]], total_dur: float) -> None`
  - `paintEvent(_event: Any) -> None`
  - `mousePressEvent(event: Any) -> None`
  - `wheelEvent(event: Any) -> None`

## 7. Views & `pyqtSignal` Contracts (`src/ui/views/`)

### `src/ui/views/ab_loop_panel.py`
> A-B loop and speed trainer control group box for the classic education view.

#### `class ABLoopPanelWidget(QGroupBox)`
*A-B loop profile selection, A/B step controls, and speed trainer group.*
- **Signals:** `ab_profile_selected()`, `ab_profile_save_requested()`, `ab_profile_delete_requested()`, `ab_controls_changed()`
- **Methods:**
  - `__init__(current_step_provider: Callable[[], int], parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/base_keyboard_view.py`
> Base PC keyboard mapping, three-pedal settings, note tolerance, and ZIP backup view.

#### `class BaseKeyboardView(QWidget)`
*General PC keyboard mapping, 3-pedal settings, note tolerance, and data backup tab.*
- **Signals:** `pc_active_changed(int)`, `base_map_item_edited(QTableWidgetItem)`, `pick_base_key_requested()`, `add_or_update_base_requested()`, `delete_base_requested()`, `reset_base_requested()`, `pedal_ui_changed(str)`, `assign_pedal_key_requested(str, QPushButton)`, `note_tolerance_changed(int)`, `export_zip_requested()`, `import_zip_requested()`, `scale_delta_requested(int)`, `scale_value_changed(int)`, `language_changed(str)`
- **Methods:**
  - `__init__(pc_keyboard_active: bool, pedals_cfg: Dict[str, Dict], note_tolerance_ms: int, initial_scale_pct: int = 100, initial_language: str = 'tr', parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`
  - `set_language(lang_code: str) -> None`

### `src/ui/views/education_view.py`
> Classic education, dynamic notation, A-B loop, and ear training view.

#### `class EducationView(QWidget)`
*Left education control panel and right dynamic OSMD notation display.*
- **Signals:** `mode_changed(str)`, `load_piece_requested()`, `load_recording_requested()`, `library_piece_selected(int)`, `refresh_library_requested()`, `hand_changed(str)`, `pedal_mode_changed(str)`, `tempo_changed(int)`, `scale_chord_param_changed()`, `ab_profile_selected()`, `ab_profile_save_requested()`, `ab_profile_delete_requested()`, `ab_controls_changed()`, `edu_toggled(bool)`, `preview_requested()`, `pause_requested()`, `reset_to_start_requested()`, `ear_replay_requested()`, `ear_hint_requested()`, `report_requested()`, `reset_stats_requested()`, `splitter_moved()`
- **Methods:**
  - `__init__(current_step_provider: Callable[[], int] = lambda: 0, parent: QWidget = None) -> None`
  - `set_form_row_visible(field_widget: QWidget, visible: bool) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/engine_routing_panel.py`
> Audio engine selection, output target, Multi-Sample sound pack, and FX profile management left panel.

#### `class EngineRoutingPanel(QWidget)`
*Audio engine driver selection, output device, .pspk pack, SFZ, and FX profile controls.*
- **Signals:** `driver_selected(str)`, `audio_target_changed()`, `refresh_audio_targets_requested()`, `sample_pack_selected(str)`, `browse_sample_pack_requested()`, `reload_sample_pack_requested()`, `browse_sfz_requested()`, `midi_out_port_changed(str)`, `export_88_wav_requested()`, `fx_profile_changed(str)`, `save_fx_profile_requested()`, `about_requested()`, `delete_fx_profile_requested()`, `reset_fx_requested()`
- **Methods:**
  - `__init__(sample_pack_path: str, pack_status: Dict[str, Any], sfz_path: str, midi_ports: List[str], fx_profiles: List[str], active_fx_profile: str, parent: QWidget = None) -> None`
  - `set_available_sample_packs(packs: List[Dict[str, Any]], active_path: str = '') -> None`
  - `update_pack_status(status: Dict[str, Any]) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/engine_studio_view.py`
> Audio Engine & Effects Studio tab (left routing + right Multi-Sample/FX sub-tabs).

#### `class EngineStudioView(QWidget)`
*Combines audio engine routing, Multi-Sample settings, and the Pedalboard FX rack.*
- **Methods:**
  - `__init__(sample_pack_path: str, pack_status: Dict[str, Any], sfz_path: str, midi_ports: List[str], fx_profiles: List[str], active_fx_profile: str, sampler_params: Dict[str, int], fx_params: Dict[str, int], parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/fx_rack_panel.py`
> Spotify Pedalboard effect graphs and declarative slider/switch rack panel.

#### `class FxRackPanel(QWidget)`
*Panel housing Pedalboard EQ/Compressor/XY graphs and all effect sliders.*
- **Signals:** `fx_param_changed(str, int)`, `reset_fx_requested()`
- **Methods:**
  - `__init__(fx_params: Dict[str, int], parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`
  - `apply_params_dict(params: Dict[str, int]) -> None`
  - `refresh_graphs() -> None`

### `src/ui/views/midi_calibration_view.py`
> Hardware MIDI input, 5-level calibration, and interactive velocity curve view.

#### `class MidiCalibrationView(QWidget)`
*MIDI-In port selection, calibration profiles, 5-level capture, and curve graph.*
- **Signals:** `calib_profile_changed(str)`, `save_calib_profile_requested()`, `delete_calib_profile_requested()`, `midi_in_port_changed(str)`, `refresh_midi_in_requested()`, `start_listening_requested(str)`, `confirm_listening_requested(str)`, `apply_calibration_requested()`, `curve_interacted()`, `preset_requested(str)`
- **Methods:**
  - `__init__(calib_profiles: List[str], current_calib_profile: str, calib_profile_data: Dict, parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/performance_view.py`
> Performance and SMF recording/playback view.

#### `class PerformanceView(QWidget)`
*Free-play parameters and SMF recording library view.*
- **Signals:** `profile_params_changed()`, `recording_toggled(bool)`, `open_external_file_requested()`, `recording_selection_changed()`, `play_requested()`, `pause_requested()`, `stop_requested()`, `tempo_pct_changed(int)`, `rename_recording_requested()`, `delete_recording_requested()`, `export_wav_smart_requested()`, `export_wav_live_requested()`
- **Methods:**
  - `__init__(parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/profile_velocity_view.py`
> Velocity rules and per-profile custom key/chord mapping tab view.

#### `class ProfileVelocityView(QWidget)`
*View housing PC fixed velocity, MIDI velocity offset, and custom key/chord tables.*
- **Signals:** `pc_vel_item_edited(QTableWidgetItem)`, `add_pc_vel_requested()`, `del_pc_vel_requested()`, `midi_offset_item_edited(QTableWidgetItem)`, `add_midi_offset_requested()`, `del_midi_offset_requested()`, `custom_map_item_edited(QTableWidgetItem)`, `pick_custom_key_requested()`, `add_custom_map_requested()`, `del_custom_map_requested()`
- **Methods:**
  - `__init__(parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/sampler_settings_panel.py`
> Multi-Sample piano engine real-time tone, envelope, and stereo perspective settings panel.

#### `class SamplerSettingsPanel(QWidget)`
*Lightweight real-time tone/envelope/stereo controls for the Multi-Sample piano engine.*
- **Signals:** `param_changed(str, int)`, `perspective_changed(int)`, `test_stereo_stage_requested()`, `reset_sampler_requested()`
- **Methods:**
  - `__init__(sampler_params: Dict[str, int], parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`
  - `apply_params_dict(params: Dict[str, int]) -> None`

### `src/ui/views/sidebar.py`
> Left workspace mode navigation menu (Sidebar).

#### `class SidebarView(QFrame)`
*Left navigation menu switching between the 4 main workspaces.*
- **Signals:** `workspace_selected(int)`, `about_requested()`
- **Methods:**
  - `__init__(parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/top_bar.py`
> Top status, scene profile, metronome, live telemetry, and 3-pedal indicator bar.

#### `class TopBarView(QWidget)`
*Scene profile selector, metronome, last note/chord readout, and responsive 3-pedal indicators.*
- **Signals:** `profile_changed(str)`, `save_profile_requested()`, `delete_profile_requested()`, `reset_default_requested()`, `open_profiles_folder_requested()`, `bpm_changed(int)`, `signature_changed(str)`, `metronome_toggled(bool)`
- **Methods:**
  - `__init__(profiles: List[str], initial_scale_pct: int = 100, parent: Optional[QWidget] = None) -> None`
  - `set_metronome_active(active: bool) -> None`
  - `update_scale(scale: float) -> None`
  - `apply_responsive_layout(width: Optional[int] = None) -> None`
  - `resizeEvent(event: QResizeEvent) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/waterfall_toolbar.py`
> Top toolbar, A-B loop bar, and timeline progress bar for the Waterfall view.

#### `class WaterfallToolbarWidget(QWidget)`
*Waterfall flow mode top control bar (load piece, mode/hand/pedal, A-B loop, progress).*
- **Signals:** `load_piece_requested()`, `library_piece_selected(int)`, `load_recording_requested()`, `start_pause_requested()`, `stop_reset_requested()`, `mode_or_hand_changed(int)`, `lookahead_changed(int)`, `tempo_changed(int)`, `report_requested()`, `piano_toggle_requested()`, `fullscreen_toggle_requested()`, `ab_controls_changed()`, `ab_profile_selected()`, `ab_profile_save_requested()`, `ab_profile_delete_requested()`
- **Methods:**
  - `__init__(current_step_provider: Callable[[], int], parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/waterfall_view.py`
> Waterfall flow and rhythm practice view (zero reverse dependencies).

#### `class WaterfallView(QWidget)`
*Waterfall note flow and toolbar; emits all side effects strictly as signals.*
- **Signals:** `settings_changed()`, `load_piece_requested()`, `library_piece_selected(int)`, `load_recording_requested()`, `report_requested()`, `piano_toggle_requested()`, `fullscreen_toggle_requested()`, `ab_controls_changed()`, `ab_profile_selected()`, `ab_profile_save_requested()`, `ab_profile_delete_requested()`, `tempo_changed(int)`, `mode_or_hand_changed()`, `clear_focus_requested()`, `clean_voices_requested()`, `actions_produced(object)`, `piece_completed()`
- **Methods:**
  - `__init__(piano_widget: Piano88Widget, pedal_states_provider: Optional[Callable[[], Dict[str, bool]]] = None, tolerance_sec: float = 0.2, parent: QWidget = None) -> None`
  - `piece_data() -> Optional[dict]`
  - `is_running() -> bool`
  - `is_paused() -> bool`
  - `current_sec() -> float`
  - `total_sec() -> float`
  - `step_idx() -> int`
  - `set_tolerance_sec(tol_sec: float) -> None`
  - `apply_saved_preferences(lookahead_ms: int, mode_idx: int, hand_idx: int, pedal_idx: int = 0, tempo_pct: int = 100) -> None`
  - `load_piece_data(piece_data: Optional[dict]) -> None`
  - `toggle_start_pause() -> None`
  - `stop_and_reset() -> None`
  - `retranslate_ui() -> None`
  - `seek_by_delta(delta_sec: float) -> None`
  - `on_user_note_event(midi_note: int, pressed: bool, user_vel: int = 85) -> None`
  - `on_user_pedal_event(_p_type: str, is_down: bool) -> None`

## 8. Domain Controllers (`src/ui/controllers/`)

### `src/ui/controllers/ab_loop_ui_controller.py`
> A-B loop UI synchronization, per-piece loop profiles, and preference persistence controller.

#### `class ABLoopUIController`
*Manages bidirectional synchronization between Education and Waterfall A-B loop controls.*
- **Methods:**
  - `__init__(parent: QWidget, global_settings: Dict[str, Any], get_piece_data_cb: Callable[[], Any], save_settings_cb: Callable[[], None], clear_focus_cb: Callable[[], None]) -> None`
  - `attach_views(*, education_view: Any, waterfall_view: Any) -> None`
  - `save_notation_preferences(zoom_pct: int, horizontal: bool, follow_cursor: bool) -> None`
  - `save_waterfall_preferences() -> None`
  - `apply_ab_state_to_ui(state: ABLoopState) -> None`
  - `update_notation_ab_highlight() -> None`
  - `on_ab_loop_controls_changed(from_waterfall: bool = False) -> None`
  - `load_ab_profiles_for_current_piece() -> None`
  - `save_ab_profile_for_current_piece(from_waterfall: bool = False) -> None`
  - `on_ab_profile_selected(from_waterfall: bool = False) -> None`
  - `delete_ab_profile_for_current_piece(from_waterfall: bool = False) -> None`

### `src/ui/controllers/audio_controller.py`
> Audio engine routing, Multi-Sample sound pack, SFZ bridge, and real-time FX controller.

#### `class AudioController`
*Manages audio driver switching, output devices, Multi-Sample packs, and Pedalboard FX.*
- **Methods:**
  - `__init__(parent: QWidget, global_settings: Dict[str, Any], profile_repos: Dict[str, Any], custom_driver: Any, metronome: Any, sfizz_manager: SfizzProcessManager, save_settings_cb: Callable[[], None], clear_focus_cb: Callable[[], None], sync_pedals_cb: Callable[[], None], trigger_note_cb: Callable[..., None], get_midi_ports_cb: Callable[[], List[str]], select_midi_port_cb: Callable[[str], None]) -> None`
  - `attach_views(engine_view: Any, top_bar: Any) -> None`
  - `refresh_audio_targets_ui() -> None`
  - `apply_global_audio_output() -> None`
  - `stop_sfizz_cleanly() -> None`
  - `switch_driver_easy(mode: str) -> None`
  - `refresh_sample_packs_ui() -> None`
  - `on_sample_pack_selected(pack_path: str) -> None`
  - `browse_sample_pack_file() -> None`
  - `reload_sample_pack() -> None`
  - `browse_sfz_file() -> None`
  - `on_sampler_param_changed(key: str, value: int) -> None`
  - `on_stereo_perspective_changed(idx: int) -> None`
  - `test_stereo_stage_sweep() -> None`
  - `commit_sampler_params_to_engine() -> None`
  - `on_fx_param_changed(key: str, val: int) -> None`
  - `commit_fx_params_to_engine() -> None`

### `src/ui/controllers/calibration_controller.py`
> MIDI calibration profiles, 5-level velocity capture, and velocity curve controller.

#### `class CalibrationController`
*Manages MIDI calibration profiles, 5-level capture, and the velocity LUT map.*
- **Methods:**
  - `__init__(parent: QWidget, global_settings: Dict[str, Any], calib_repo: Any, save_settings_cb: Callable[[], None], clear_focus_cb: Callable[[], None], cancel_all_listening_cb: Callable[[], bool], set_capture_widgets_cb: Callable[[Set[Any]], None]) -> None`
  - `attach_view(midi_calib_view: Any) -> None`
  - `save_calib_profile(name: str) -> None`
  - `on_calib_profile_changed(name: str) -> None`
  - `refresh_calib_ui() -> None`
  - `save_new_calib_profile() -> None`
  - `delete_calib_profile() -> None`
  - `apply_calib_preset(preset_code: str) -> None`
  - `on_calib_graph_interacted() -> None`
  - `build_velocity_map() -> None`
  - `start_listening(level: str) -> None`
  - `confirm_listening(level: str) -> None`
  - `cancel_listening() -> bool`
  - `apply_calibration() -> None`

### `src/ui/controllers/education_controller.py`
> Classical education session state, mode/hand/pedal switching, and sub-runner coordinator.

#### `class EducationController`
*Coordinates classical education session state, mode/hand/pedal transitions, and exercise flow.*
- **Methods:**
  - `__init__(parent: QWidget, global_settings: Dict[str, Any], custom_driver: Any, sequencer: Any, auto_hand_scheduler: AutoHandScheduler, save_settings_cb: Callable[[], None], clear_focus_cb: Callable[[], None], get_note_tolerance_sec_cb: Callable[[], float], update_notation_ab_cb: Callable[[], None]) -> None`
  - `attach_views(*, education_view: Any, performance_view: Any, waterfall_view: Any, top_bar: Any, piano_widget: Any, input_ctrl: Any, perf_ctrl: Any) -> None`
  - `clear_focus() -> None`
  - `get_note_tolerance_sec() -> float`
  - `clear_step_timers() -> None`
  - `release_all_auto_hand_notes() -> None`
  - `clean_all_hanging_voices() -> None`
  - `schedule_step_timer(delay_ms: int, callback: Callable[[], None]) -> None`
  - `trigger_auto_hand_notes(auto_notes: set, durs: dict, vels: dict, speed_ratio: float) -> None`
  - `trigger_auto_step_pedals(pedals_dict: dict, pedal_vals: dict) -> None`
  - `get_current_tempo_ratio() -> float`
  - `sync_tempo_from_perf(val: int) -> None`
  - `on_edu_tempo_changed(val: int) -> None`
  - `sync_tempo_from_waterfall(val: int) -> None`
  - `on_edu_hand_changed(_txt: str) -> None`
  - `on_edu_pedal_changed(txt: str) -> None`
  - `apply_auto_speed_trainer_bump() -> Optional[int]`
  - `update_edu_score_label() -> None`
  - `reset_edu_stats() -> None`
  - `on_scale_chord_param_changed() -> None`
  - `on_edu_mode_changed(mode_txt: str) -> None`
  - `toggle_education_mode(checked: bool) -> None`
  - `on_edu_reset_to_start_clicked() -> None`
  - `setup_edu_exercise(force_new_random: bool = False) -> None`
  - `compute_scale_or_chord() -> Tuple[bool, List[int], str]`
  - `refresh_scale_chord_notation_preview() -> None`
  - `replay_ear_training_prompt() -> None`
  - `reveal_ear_training_hint() -> None`
  - `prepare_current_scale_note() -> None`
  - `start_flowing_accompaniment(reset_pos: bool = True) -> None`
  - `prepare_current_piece_step(trigger_auto: bool = True) -> None`
  - `tick_flowing_accompaniment() -> None`
  - `process_education_pedal_input(p_type: str, is_down: bool, val: int) -> None`
  - `process_education_input(midi_note: int, pressed: bool, user_vel: int = 85) -> None`

### `src/ui/controllers/education_input_evaluator.py`
> Helper for evaluating classical education user note/pedal presses and step completion.

#### `class EducationInputEvaluator`
*Evaluates user note/pedal inputs across waiting, flowing, scale/chord, and ear training modes.*
- **Methods:**
  - `__init__(edu_ctrl: Any) -> None`
  - `complete_current_onset_step() -> None`
  - `process_education_pedal_input(p_type: str, is_down: bool, _val: int) -> None`
  - `process_education_input(midi_note: int, pressed: bool, user_vel: int = 85) -> None`

### `src/ui/controllers/education_playback_controller.py`
> Education preview playback, pause/resume, and notation click-to-seek controller.

#### `class EducationPlaybackController`
*Controller for preview playback, pause/resume, and seeking from notation.*
- **Methods:**
  - `__init__(parent: QWidget, custom_driver: Any, sequencer: Any, input_ctrl: Any, perf_ctrl: Any, edu_ctrl: Any, clear_focus_cb: Callable[[], None]) -> None`
  - `attach_views(*, education_view: Any, performance_view: Any, waterfall_view: Any, top_bar: Any, piano_widget: Any) -> None`
  - `on_sequencer_finger_event(midi_note: int, finger: int) -> None`
  - `on_notation_render_will_start(reason: str) -> None`
  - `toggle_pause_playback(_checked: bool = False, auto_reason: str = '') -> None`
  - `on_notation_seek_requested(target_ql: float) -> None`
  - `preview_current_exercise() -> None`

### `src/ui/controllers/exercise_setup_runner.py`
> Scale, chord, and ear training exercise setup and preview runner.

#### `class ExerciseSetupRunner`
*Runs scale, chord, and ear training question/exercise setup and previews.*
- **Methods:**
  - `__init__(edu_ctrl: Any) -> None`
  - `compute_scale_or_chord() -> Tuple[bool, List[int], str]`
  - `refresh_scale_chord_notation_preview() -> None`
  - `replay_ear_training_prompt() -> None`
  - `reveal_ear_training_hint() -> None`
  - `setup_ear_training_question(mode_txt: str) -> None`
  - `setup_scale_or_chord_exercise(mode_txt: str, force_new_random: bool) -> None`
  - `prepare_current_scale_note() -> None`

### `src/ui/controllers/export_controller.py`
> WAV export, live Carla/PulseAudio capture, and 88-key sample dataset export controller.

#### `class ExportController`
*Smart SMF -> WAV export, live output recording, and batch 88-key WAV export.*
- **Methods:**
  - `__init__(parent: QWidget, global_settings: Dict[str, Any], custom_driver: Any, sequencer: Any, get_recorded_events_cb: Callable[[], List[dict]], ensure_recording_loaded_cb: Callable[[], None], write_smf_cb: Callable[[str], None]) -> None`
  - `attach_views(performance_view: Any, engine_view: Any) -> None`
  - `export_wav_smart() -> None`
  - `export_all_synth_notes_to_wav() -> None`
  - `export_wav_live_carla() -> None`

### `src/ui/controllers/input_controller.py`
> Note, pedal, PC keyboard, hardware MIDI-In/Out, and hanging-voice cleanup controller.

#### `class InputController(QObject)`
*Coordinates all user and sequencer note/pedal/MIDI input-output flow.*
- **Signals:** `midi_note_on_signal(int, int)`, `midi_note_off_signal(int)`, `midi_cc_signal(int, int)`
- **Methods:**
  - `__init__(window: QWidget, global_settings: Dict[str, Any], midi_io: Any, custom_driver: Any, save_settings_cb: Callable[[], None], clear_focus_cb: Callable[[], None], get_profile_data_cb: Callable[[], Dict[str, Any]], get_velocity_map_cb: Callable[[], Any], get_calibration_step_cb: Callable[[], Optional[str]], cancel_calibration_cb: Callable[[], bool], record_event_cb: Callable[[Dict[str, Any]], None], is_recording_cb: Callable[[], bool], get_record_start_time_cb: Callable[[], float], on_edu_note_cb: Callable[[int, bool, int], None], on_edu_pedal_cb: Callable[[str, bool, int], None], release_auto_hand_notes_cb: Callable[[], None]) -> None`
  - `attach_views(*, top_bar: Any, piano_widget: Any, waterfall_view: Any, profile_vel_view: Any, base_kb_view: Any, midi_calib_view: Any) -> None`
  - `is_typing_mode() -> bool`
  - `is_inside_active_capture_widgets(widget: Optional[QWidget]) -> bool`
  - `cancel_active_listening_modes() -> bool`
  - `send_raw_midi(msg: List[int]) -> None`
  - `sync_pedals_to_active_engine() -> None`
  - `update_live_chord_display() -> None`
  - `update_pedal_indicator_ui(p_type: str, active: bool, level: Optional[float] = None) -> None`
  - `trigger_note(midi_note: int, pressed: bool, custom_vel: Optional[int] = None, from_sequencer: bool = False) -> None`
  - `trigger_pedal(p_type: str, key_down: bool) -> None`
  - `on_sequencer_cc_event(cc: int, val: int) -> None`
  - `on_key_press(key_name: str) -> None`
  - `on_key_release(key_name: str) -> None`
  - `refresh_midi_in_ports() -> None`
  - `select_midi_in_port(port_name: str) -> None`
  - `midi_in_callback(event: Any, _data: Any = None) -> None`
  - `on_midi_cc(cc: int, val: int) -> None`
  - `on_midi_note_on(note: int, velocity: int) -> None`
  - `on_midi_note_off(note: int) -> None`
  - `clean_all_hanging_voices() -> None`

### `src/ui/controllers/keyboard_backup_controller.py`
> Base PC keyboard map, three-pedal settings, note tolerance, and ZIP backup controller.

#### `class KeyboardBackupController`
*Global PC keyboard map, pedal settings, timing tolerance, and ZIP data backup.*
- **Methods:**
  - `__init__(parent: QWidget, global_settings: Dict[str, Any], settings_store: Any, profile_repos: Dict[str, Any], profile_ctrl: Any, calib_ctrl: Any, audio_ctrl: Any, input_ctrl: Any, save_settings_cb: Callable[[], None], clear_focus_cb: Callable[[], None], save_all_ui_state_cb: Callable[[], None], on_zip_imported_cb: Callable[[], None]) -> None`
  - `attach_views(*, base_kb_view: Any, top_bar: Any, waterfall_view: Any) -> None`
  - `get_note_press_tolerance_ms() -> int`
  - `get_note_press_tolerance_sec() -> float`
  - `save_note_tolerance(val: int) -> None`
  - `save_pc_active(state: int) -> None`
  - `save_pedal_ui(p_key: str) -> None`
  - `assign_pedal_key(p_key: str, btn: QPushButton) -> None`
  - `refresh_base_keymap_table() -> None`
  - `on_tbl_base_map_edited(_item: QTableWidgetItem) -> None`
  - `pick_key_for_base_map() -> None`
  - `add_or_update_base_keymap() -> None`
  - `delete_base_keymap() -> None`
  - `reset_base_keymap() -> None`
  - `export_user_data_zip() -> None`
  - `import_user_data_zip() -> None`

### `src/ui/controllers/performance_controller.py`
> Metronome, SMF recording library, play/pause, and playback pedal bar controller.

#### `class PerformanceController`
*Manages metronome, recording library CRUD, SMF recording, and playback lifecycle.*
- **Methods:**
  - `__init__(parent: QWidget, global_settings: Dict[str, Any], metronome: Any, sequencer: Any, custom_driver: Any, get_pedal_states_cb: Callable[[], Dict[str, bool]], get_tempo_ratio_cb: Callable[[], float], clean_hanging_voices_cb: Callable[[], None], clear_focus_cb: Callable[[], None]) -> None`
  - `attach_views(*, performance_view: Any, education_view: Any, top_bar: Any, piano_widget: Any, edu_ctrl: Any = None) -> None`
  - `toggle_metronome(checked: bool) -> None`
  - `on_bpm_changed(val: int) -> None`
  - `on_sig_changed(txt: str) -> None`
  - `poll_metronome_beat() -> None`
  - `reset_all_pedal_edu_visuals() -> None`
  - `start_pedal_bars_for_playback(events: List[dict], speed_ratio: float, ql_timeline: Optional[List[Tuple[float, float]]] = None, start_offset: float = 0.0) -> None`
  - `open_external_file_in_performance() -> None`
  - `refresh_recordings_list_ui(select_filename: Optional[str] = None) -> None`
  - `on_recording_selected_from_list() -> None`
  - `rename_selected_recording() -> None`
  - `delete_selected_recording() -> None`
  - `write_smf_to_disk(filepath: str) -> None`
  - `toggle_recording(checked: bool) -> None`
  - `play_recorded() -> None`
  - `stop_playback() -> None`
  - `on_sequencer_finished() -> None`

### `src/ui/controllers/piece_ab_controller.py`
> Piece library and background MusicXML/MIDI piece loader controller.

#### `class PieceABController`
*Controller for MusicXML/MIDI piece loading and library management.*
- **Methods:**
  - `__init__(parent: QWidget, global_settings: Dict[str, Any], custom_driver: Any, sequencer: Any, ab_ui_ctrl: Any, save_settings_cb: Callable[[], None], clear_focus_cb: Callable[[], None], clean_hanging_voices_cb: Callable[[], None]) -> None`
  - `attach_views(*, education_view: Any, waterfall_view: Any, performance_view: Any, piano_widget: Any, loading_overlay: Any, workspace_stack: Any, perf_ctrl: Any, edu_ctrl: Any) -> None`
  - `refresh_pieces_library_ui(select_fname: Optional[str] = None) -> None`
  - `on_edu_library_piece_selected(idx: int) -> None`
  - `on_wf_library_piece_selected(idx: int) -> None`
  - `load_piece_for_education() -> None`
  - `load_selected_recording_for_education() -> None`
  - `load_piece_from_path(path: str, switch_to_piece_mode: bool = True, silent_warning: bool = False) -> None`

### `src/ui/controllers/piece_practice_runner.py`
> Piece practice (waiting step and flowing accompaniment) runner.

#### `class PiecePracticeRunner`
*Runs waiting step preparation and flowing accompaniment loops for piece practice.*
- **Methods:**
  - `__init__(edu_ctrl: Any) -> None`
  - `show_waiting_for_piece_ui() -> None`
  - `start_flowing_accompaniment(reset_pos: bool = True) -> None`
  - `prepare_current_piece_step(trigger_auto: bool = True) -> None`
  - `tick_flowing_accompaniment() -> None`

### `src/ui/controllers/profile_controller.py`
> Scene profiles, PC/MIDI velocity rules, and custom key/chord mapping table controller.

#### `class ProfileController`
*Controller for scene profile CRUD and velocity/custom key mapping table editing.*
- **Methods:**
  - `__init__(parent: QWidget, global_settings: Dict[str, Any], profile_repos: Dict[str, Any], calib_ctrl: Any, audio_ctrl: Any, input_ctrl: Any, clear_focus_cb: Callable[[], None]) -> None`
  - `attach_views(*, top_bar: Any, performance_view: Any, profile_vel_view: Any) -> None`
  - `load_profile(name: str) -> Dict[str, Any]`
  - `save_profile(name: str) -> None`
  - `delete_current_scene_profile() -> None`
  - `open_profiles_folder() -> None`
  - `refresh_profile_ui() -> None`
  - `update_profile_from_ui() -> None`
  - `on_profile_changed(name: str) -> None`
  - `reset_current_if_default() -> None`
  - `on_save_profile_clicked() -> None`
  - `on_tbl_pc_vel_edited(_item: QTableWidgetItem) -> None`
  - `on_tbl_midi_offsets_edited(_item: QTableWidgetItem) -> None`
  - `on_tbl_custom_map_edited(_item: QTableWidgetItem) -> None`
  - `add_pc_velocity_rule() -> None`
  - `del_pc_velocity_rule() -> None`
  - `add_midi_offset_rule() -> None`
  - `del_midi_offset_rule() -> None`
  - `pick_key_for_custom_map() -> None`
  - `add_custom_key_map() -> None`
  - `del_custom_key_map() -> None`

### `src/ui/controllers/sound_fx_profile_controller.py`
> Multi-Sample parameter reset and Pedalboard FX profile/preset management controller.

#### `class SoundFxProfileController`
*Manages Multi-Sample parameter resets and Pedalboard FX profiles (CRUD).*
- **Methods:**
  - `__init__(parent: QWidget, global_settings: Dict[str, Any], profile_repos: Dict[str, Any], custom_driver: Any, audio_ctrl: Any, save_settings_cb: Callable[[], None], clear_focus_cb: Callable[[], None]) -> None`
  - `attach_view(engine_view: Any) -> None`
  - `reset_sampler_params() -> None`
  - `on_fx_profile_changed(name: str) -> None`
  - `save_new_fx_profile() -> None`
  - `delete_selected_fx_profile() -> None`
  - `reset_fx_params() -> None`

### `src/ui/controllers/waterfall_bridge.py`
> Bridge applying actions emitted by WaterfallView to audio/piano/metrics layers.

#### `class WaterfallActionBridge`
*Translates WaterfallActions objects from WaterfallView into side effects.*
- **Methods:**
  - `__init__(parent: QWidget, input_ctrl: Any, edu_ctrl: Any, clear_focus_cb: Callable[[], None]) -> None`
  - `attach_views(*, waterfall_view: Any, top_bar: Any, piano_widget: Any) -> None`
  - `apply_waterfall_actions(actions: WaterfallActions) -> None`
  - `on_waterfall_piece_completed() -> None`
  - `show_performance_report_dialog() -> None`

## 9. Main Window, Chrome, Wiring & Session (`src/ui/`)

### `src/ui/main_window.py`
> Piano Studio Pro main application window — thin coordinator (Composition + Signal/Slot).

#### `class PianoStudioPro(QMainWindow)`
*Main window connecting all services, controllers, and views via composition.*
- **Methods:**
  - `__init__(splash_ref: Any = None, start_hardware: bool = True) -> None`
  - `is_user_holding_note(midi_note: int) -> bool`
  - `save_global_settings() -> None`
  - `set_language(lang_code: str) -> None`
  - `save_splitter_states() -> None`
  - `save_all_ui_state_to_settings() -> None`
  - `restore_saved_session_state() -> None`
  - `on_zip_imported() -> None`
  - `select_midi_port(port_name: str) -> None`
  - `switch_workspace_mode(mode_idx: int) -> None`
  - `focusNextPrevChild(_next_child: bool) -> bool`
  - `clear_all_focus() -> None`
  - `on_focus_changed(_old: Any, _now: Any) -> None`
  - `update_mode_indicator() -> None`
  - `eventFilter(obj: Any, event: Any) -> bool`
  - `wheelEvent(event: Any) -> None`
  - `mousePressEvent(event: Any) -> None`
  - `show_evdev_warning() -> None`
  - `show_about_dialog() -> None`
  - `closeEvent(event: Any) -> None`

### `src/ui/session_persistence.py`
> Session UI state and splitter geometry save/restore manager.

#### `class SessionPersistenceManager`
*Stores and restores the user's last workspace mode, tab, education, and waterfall preferences.*
- **Methods:**
  - `__init__(global_settings: Dict[str, Any], save_settings_cb: Callable[[], None]) -> None`
  - `save_splitter_states(main_splitter: Any, horizontal_main_splitter: Any, education_view: Any) -> None`
  - `save_ui_state(*, workspace_stack: Any, tabs: Any, current_profile_name: str, top_bar: Any, performance_view: Any, education_view: Any, base_kb_view: Any, waterfall_view: Any, chrome: Any) -> None`
  - `restore_session_state(*, profiles: list, top_bar: Any, performance_view: Any, education_view: Any, base_kb_view: Any, waterfall_view: Any, sidebar_view: Any, tabs: Any, get_note_tolerance_ms_cb: Callable[[], int], apply_ab_state_cb: Callable[[ABLoopState], None], on_edu_mode_changed_cb: Callable[[str], None], load_piece_async_cb: Callable[[str], None], refresh_scale_preview_cb: Callable[[], None], switch_workspace_cb: Callable[[int], None]) -> None`

### `src/ui/signal_wiring.py`
> Wiring module connecting all view signals in the main window to their respective controllers.

**Public Functions:**
- `wire_studio_signals(win: Any) -> None`

### `src/ui/studio_assembler.py`
> Controller, view, and splitter setup factory for PianoStudioPro.

**Public Functions:**
- `build_studio_controllers(win: Any) -> None`
- `build_workspace_views(win: Any) -> None`
- `attach_views_and_configure_docks(win: Any, central: QWidget, main_layout: QVBoxLayout) -> None`
- `retranslate_studio_views(win: Any) -> None`

### `src/ui/window_chrome.py`
> Window chrome: fullscreen, keyboard hiding, edge slide-out, UI scaling, and double-click reset.

#### `class WindowChromeManager`
*Manager for main window fullscreen, edge hover drawers, UI scale, and default reset.*
- **Methods:**
  - `__init__(window: QMainWindow, global_settings: Dict[str, Any], save_settings_cb: Callable[[], None], clear_focus_cb: Callable[[], None]) -> None`
  - `attach_views(*, workspace_stack: Any, piano_group: Any, piano_widget: Any, sidebar_frame: Any, top_bar: Any, education_view: Any, waterfall_view: Any, performance_view: Any, midi_calib_view: Any, dockable_sidebar: Any, dockable_top_bar: Any) -> None`
  - `register_all_widget_defaults() -> None`
  - `reset_single_widget_to_default(widget: Optional[QWidget]) -> bool`
  - `adjust_ui_scale(delta: int) -> None`
  - `apply_ui_scale(pct: int) -> None`
  - `toggle_canvas_fullscreen() -> None`
  - `toggle_piano_visibility() -> None`
  - `retranslate_ui() -> None`
  - `handle_edge_hover(lp: QPoint) -> None`
