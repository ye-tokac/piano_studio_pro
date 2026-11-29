# Piano Studio Pro — Modül ve Arayüz Sözleşmeleri (`INTERFACES.md`)

> Bu dosya [`tools/generate_interfaces_doc.py`](tools/generate_interfaces_doc.py) tarafından AST ile otomatik üretilmiştir. Elle düzenlemeyin.
>
> Yeniden üretmek için: `.venv/bin/python tools/generate_interfaces_doc.py`

## Katman Bağımlılık Akışı (DAG)

`src/utils/` → `src/storage/` · `src/audio/` · `src/midi/` → `src/education/` → `src/ui/widgets/` → `src/ui/views/` → `src/ui/controllers/` → `src/ui/main_window.py`

## Modül Haritası (Hızlı İndeks)

**Giriş Noktası, Bootstrap ve Cepheler**
- `piano_studio_pro.py`: Piano Studio Pro ince uygulama giriş noktası.
- `src/bootstrap.py`: Çapraz platform 'uv'/venv ortam başlatıcısı ve QtWebEngine yapılandırması.

**1. Yardımcılar, Sabitler ve UI Şemaları (`src/utils/`)**
- `src/utils/edu_options.py`: Eğitim modu seçicileri için kanonik anahtar ↔ i18n eşlemeleri ve QComboBox yardımcıları.
- `src/utils/i18n.py`: Uygulama genelinde kullanılan PyQt6-bağımsız çoklu dil (i18n) yöneticisi.
- `src/utils/logger.py`: Oturum loglama, Sentry entegrasyonu ve detaylı çökme raporu araçları.
- `src/utils/music_theory.py`: Bilimsel perde notasyonu (SPN), gamlar, aralıklar ve canlı akor tespiti.

**2. Kalıcılık ve Profil Depoları (`src/storage/`)**
- `src/storage/backup_service.py`: Kullanıcı verilerini ZIP arşivi olarak dışa ve içe aktarma servisi.
- `src/storage/profile_repository.py`: Sahne, ses, FX ve kalibrasyon profilleri için genel JSON depo katmanı.
- `src/storage/settings_store.py`: Uygulama genel ayarlarının (global_settings.json) kalıcılık yöneticisi.

**3. Ses ve DSP Motorları (`src/audio/`)**
- `src/audio/engine_router.py`: Ses çıkış tarama, PipeWire/PulseAudio yönlendirme ve sfizz süreç yöneticisi (PyQt6 bağımsız).
- `src/audio/metronome.py`: Gerçek zamanlı tıklama (click) üreten PyQt6-bağımsız metronom ses motoru.
- `src/audio/pedalboard_rack.py`: Spotify Pedalboard Stüdyo Efekt Zinciri (Fiziksel Piyano Motoru ve SFZ Ortak DSP).
- `src/audio/sample_exporter.py`: Fiziksel sentezleyici için kuru (FX'siz) ve -72 dBFS eşikli WAV dışa aktarım modülü.
- `src/audio/sampler/cpp_sampler_kernel.py`: C++ multi-sample DSP köprüsü, ctypes yapıları, örneklem hızı sorgusu ve NumPy yedeği.
- `src/audio/sampler/driver.py`: MultiSamplePianoDriver: C++ 4-nokta Hermite stereo multi-sample piyano ses sürücüsü.
- `src/audio/sampler/offline_renderer.py`: Multi-Sample piyano motoru için çevrimdışı (offline) WAV işleyici.
- `src/audio/sampler/sample_pack.py`: Multi-Sample piyano paketi (.pspk) okuyucu, RAM bankası ve nota/velocity eşleyici.
- `src/audio/sampler/voice_engine.py`: Multi-Sample piyano motoru gerçek zamanlı komut işleyicisi ve ses callback çekirdeği.
- `src/audio/sfizz_bridge.py`: SFZ Motoru (sfizz_jack) sesini yakalayıp Pedalboard efekt zincirinden geçiren köprü.

**4. MIDI, Klavye Köprüsü ve Parça Ayrıştırıcı (`src/midi/`)**
- `src/midi/input_mapper.py`: PC klavye tuş eşleme, velocity kural motoru ve MIDI offset hesaplayıcısı.
- `src/midi/keyboard_bridge.py`: Çapraz platform (Linux evdev & Windows pynput) arka plan donanım klavye dinleyicisi.
- `src/midi/midi_io.py`: rtmidi giriş/çıkış port yönetimi ve iş parçacığı güvenli ham MIDI gönderimi.
- `src/midi/musicxml_builder.py`: MusicXML okuma, oluşturma ve pedal aralığı çıkarma yardımcıları.
- `src/midi/piece_parser.py`: MusicXML (.xml/.musicxml/.mxl) ve MIDI (.mid) adım kuyruğu ve notasyon çözümleyicisi.
- `src/midi/recorder.py`: SMF (Standard MIDI File) yazıcı ve kayıt/parça kütüphanesi dosya işlemleri.
- `src/midi/score_extractors.py`: MusicXML (music21) ve MIDI (mido) düşük seviyeli nota/tempo/iz çıkarıcıları.
- `src/midi/sequencer.py`: Zaman çizelgesi tabanlı MIDI/MusicXML olay oynatıcı (SequencerPlayer).
- `src/midi/velocity_curve.py`: 5-noktalı ve 6-segment eğimli (slope) MIDI velocity eğrisi matematik modeli.

**5. Başsız Eğitim ve Şelale Motorları (`src/education/`)**
- `src/education/ab_loop_manager.py`: A-B döngü aralığı hesaplama, hız artırıcı (Speed Trainer) ve parça bazlı profil yönetimi.
- `src/education/auto_hand_scheduler.py`: Otomatik el nota bırakma zamanlayıcıları ile adım geçiş zamanlayıcılarını ayıran yönetici.
- `src/education/classical_engine.py`: Klasik eğitim (beklemeli / akıcı eşlik) adım, pencere ve pedal hesaplama motoru.
- `src/education/ear_training.py`: Kulak eğitimi (aralık, akor, melodi) soru üreteci ve dinleti zamanlama yardımcıları.
- `src/education/fingering.py`: Piyano gam, akor ve melodi akışı için anatomik parmak numarası motoru.
- `src/education/metrics.py`: Gerçek zamanlama (ms) ve dinamik (velocity) performans karnesi hesaplayıcısı.
- `src/education/notation_cache.py`: MusicXML parmak numarası enjeksiyonu ve disk tabanlı notasyon önbelleği.
- `src/education/scale_chord_trainer.py`: Gam ve akor egzersizleri için saf nota dizisi, adım ve etiket üreteçleri.
- `src/education/waterfall_engine.py`: Şelale (Waterfall) eğitim modunun arayüzden bağımsız zamanlama ve durum makinesi.
- `src/education/waterfall_types.py`: Şelale (Waterfall) motoru veri modelleri ve nota çubuğu oluşturucusu.

**6. Saf Görsel Bileşenler (`src/ui/widgets/`)**
- `src/ui/widgets/fx_graphs.py`: Pedalboard EQ, Kompresör ve 2B XY Pad interaktif grafik kontrol widget'ları.
- `src/ui/widgets/notation_widget.py`: PyQt6-WebEngine + OpenSheetMusicDisplay dinamik nota kağıdı widget'ı (sıfır studio ters bağımlılığı).
- `src/ui/widgets/overlays.py`: Yükleme katmanı (AsyncLoadingOverlay), açılış ekranı (Splash) ve kayar panel (DockableSlidePanel).
- `src/ui/widgets/pedal_indicator.py`: Süre dolum çubuklu pedal gösterge widget'ı.
- `src/ui/widgets/piano_keyboard.py`: Eğitim modu, parmak numarası ve süre çubuklu 88 tuş görsel piyano widget'ı.
- `src/ui/widgets/slider_factory.py`: Akustik tasarım ve Pedalboard FX slider satırları için yeniden kullanılabilir widget fabrikası.
- `src/ui/widgets/velocity_curve_graph.py`: 5 Kontrol Noktalı ve 6 Segment Eğimli İnteraktif MIDI Velocity Grafiği Widget'ı.
- `src/ui/widgets/waterfall_canvas.py`: Synthesia benzeri Waterfall / Falling Notes (Kayan Notalar) çizim tuvali.

**7. Görünümler ve `pyqtSignal` Sözleşmeleri (`src/ui/views/`)**
- `src/ui/views/ab_loop_panel.py`: Klasik eğitim ekranı için A-B döngü ve hız artırıcı kontrol kutusu.
- `src/ui/views/base_keyboard_view.py`: Temel bilgisayar klavyesi haritası, üç pedal ayarı, nota toleransı ve ZIP yedekleme görünümü.
- `src/ui/views/education_view.py`: Klasik eğitim, dinamik notasyon, A-B döngüsü ve kulak eğitimi görünümü.
- `src/ui/views/engine_routing_panel.py`: Ses motoru seçimi, çıkış hedefi, Multi-Sample ses paketi ve FX profil yönetim sol paneli.
- `src/ui/views/engine_studio_view.py`: Ses Motoru & Efekt Stüdyosu sekmesi (sol yönlendirme + sağ Multi-Sample/FX alt sekmeleri).
- `src/ui/views/fx_rack_panel.py`: Spotify Pedalboard efekt grafikleri ve bildirimsel sürgü/anahtar rafı paneli.
- `src/ui/views/midi_calibration_view.py`: Donanım MIDI girişi, 5 kademeli kalibrasyon ve interaktif velocity eğrisi görünümü.
- `src/ui/views/performance_view.py`: Performans, metronom ve SMF kayıt/çalma görünümü.
- `src/ui/views/profile_velocity_view.py`: Şiddet (Velocity) kuralları ve profile özel tuş/akor ataması sekme görünümü.
- `src/ui/views/sampler_settings_panel.py`: Multi-Sample piyano motoru gerçek zamanlı ton, zarf ve stereo perspektif ayar paneli.
- `src/ui/views/sidebar.py`: Sol çalışma modu gezinti menüsü (Sidebar).
- `src/ui/views/top_bar.py`: Üst durum, sahne profili, ölçek ve 3 pedal göstergesi çubuğu.
- `src/ui/views/waterfall_toolbar.py`: Şelale (Waterfall) ekranının üst araç çubuğu, A-B döngü satırı ve ilerleme çubuğu.
- `src/ui/views/waterfall_view.py`: Şelale (Waterfall) akış ve ritim pratiği görünümü (sıfır ters bağımlılık).

**8. Alan Denetleyicileri (`src/ui/controllers/`)**
- `src/ui/controllers/ab_loop_ui_controller.py`: A-B döngü arayüz senkronizasyonu, parça bazlı döngü profilleri ve tercih kaydedici.
- `src/ui/controllers/audio_controller.py`: Ses motoru yönlendirme, Multi-Sample ses paketi, SFZ köprüsü ve gerçek zamanlı FX denetleyicisi.
- `src/ui/controllers/calibration_controller.py`: MIDI kalibrasyon profilleri, 5 kademeli vuruş yakalama ve velocity eğrisi denetleyicisi.
- `src/ui/controllers/education_controller.py`: Klasik eğitim oturum durumu, mod/el/pedal geçişi ve alt çalıştırıcı koordinatörü.
- `src/ui/controllers/education_input_evaluator.py`: Klasik eğitim kullanıcı nota/pedal basımlarını ve adım tamamlamayı değerlendiren yardımcı.
- `src/ui/controllers/education_playback_controller.py`: Eğitim örnek dinleme, duraklatma ve notasyona tıklayıp sıçrama denetleyicisi.
- `src/ui/controllers/exercise_setup_runner.py`: Gam, akor ve kulak eğitimi egzersiz kurulumu ve önizleme çalıştırıcısı.
- `src/ui/controllers/export_controller.py`: WAV dışa aktarımı, canlı Carla/PulseAudio yakalama ve 88-tuş örnek veri seti dışa aktarım denetleyicisi.
- `src/ui/controllers/input_controller.py`: Nota, pedal, PC klavye, donanım MIDI-In/Out ve asılı ses temizleme denetleyicisi.
- `src/ui/controllers/keyboard_backup_controller.py`: Temel PC klavyesi haritası, üç pedal ayarı, nota toleransı ve ZIP yedekleme denetleyicisi.
- `src/ui/controllers/performance_controller.py`: Metronom, SMF kayıt kütüphanesi, oynatma/duraklatma ve oynatma pedal barları denetleyicisi.
- `src/ui/controllers/piece_ab_controller.py`: Parça kütüphanesi ve arka plan MusicXML/MIDI parça yükleyici denetleyicisi.
- `src/ui/controllers/piece_practice_runner.py`: Parça çalışması (beklemeli adım ve akıcı eşlik) çalıştırıcısı.
- `src/ui/controllers/profile_controller.py`: Sahne profilleri, PC/MIDI şiddet kuralları ve özel tuş/akor tablosu denetleyicisi.
- `src/ui/controllers/sound_fx_profile_controller.py`: Multi-Sample ayar sıfırlama ve Pedalboard FX profil/önayar yönetimi denetleyicisi.
- `src/ui/controllers/waterfall_bridge.py`: Şelale görünümünün (WaterfallView) ürettiği eylemleri ses/piyano/metrik katmanlarına uygulayan köprü.

**9. Ana Pencere, Chrome, Kablolama ve Oturum (`src/ui/`)**
- `src/ui/main_window.py`: Piano Studio Pro ana uygulama penceresi — ince koordinatör (Composition + Signal/Slot).
- `src/ui/session_persistence.py`: Oturum arayüz durumu ve splitter boyutları kaydetme/geri yükleme yöneticisi.
- `src/ui/signal_wiring.py`: Ana penceredeki tüm görünüm sinyallerini ilgili denetleyicilere bağlayan kablolama modülü.
- `src/ui/studio_assembler.py`: PianoStudioPro için denetleyici, görünüm ve splitter kurulum fabrikası.
- `src/ui/window_chrome.py`: Pencere çerçevesi: tam ekran, klavye gizleme, kenar kaydırma, UI ölçekleme ve çift tık sıfırlama.

## Giriş Noktası, Bootstrap ve Cepheler

### `piano_studio_pro.py`
> Piano Studio Pro ince uygulama giriş noktası.

**Public Functions:**
- `main() -> int`

### `src/bootstrap.py`
> Çapraz platform 'uv'/venv ortam başlatıcısı ve QtWebEngine yapılandırması.

**Public Functions:**
- `configure_webengine_env() -> None`
- `find_or_install_uv(base_dir: str) -> str`
- `ensure_uv_virtualenv(base_dir: str) -> None`

## 1. Yardımcılar, Sabitler ve UI Şemaları (`src/utils/`)

### `src/utils/edu_options.py`
> Eğitim modu seçicileri için kanonik anahtar ↔ i18n eşlemeleri ve QComboBox yardımcıları.

**Public Functions:**
- `translate_theory_name(canonical: str) -> str`
- `populate_combo_options(cmb: Any, options: Sequence[OptionSpec], keep_canonical: str = '') -> None`
- `populate_theory_combo(cmb: Any, canonical_names: Sequence[str], keep_canonical: str = '') -> None`
- `retranslate_combo_items(cmb: Any, options: Sequence[OptionSpec]) -> None`
- `retranslate_theory_combo(cmb: Any) -> None`
- `combo_canonical(cmb: Any) -> str`
- `set_combo_canonical(cmb: Any, canonical: str, *, block_signals: bool = True) -> bool`

### `src/utils/i18n.py`
> Uygulama genelinde kullanılan PyQt6-bağımsız çoklu dil (i18n) yöneticisi.

#### `class I18nManager`
*JSON tabanlı dil kataloglarını yükler, çevirileri çözer ve dil değişimlerini yayınlar.*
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
> Oturum loglama, Sentry entegrasyonu ve detaylı çökme raporu araçları.

#### `class SessionLogger`
*Arka plan oturum loglarını dosyaya yazan basit kaydedici.*
- **Methods:**
  - `__init__(log_path: str) -> None`
  - `info(msg: str) -> None`
  - `warn(msg: str) -> None`
  - `error(msg: str) -> None`

**Public Functions:**
- `format_crash_with_locals(exc_type: Type[BaseException], exc_value: BaseException, exc_tb: Optional[TracebackType]) -> str`
- `install_global_exception_hook() -> None`

### `src/utils/music_theory.py`
> Bilimsel perde notasyonu (SPN), gamlar, aralıklar ve canlı akor tespiti.

**Public Functions:**
- `midi_to_spn(midi_val: int) -> str`
- `spn_to_midi(spn_str: str) -> Optional[int]`
- `detect_live_chord(midi_notes: Iterable[int]) -> str`

## 2. Kalıcılık ve Profil Depoları (`src/storage/`)

### `src/storage/backup_service.py`
> Kullanıcı verilerini ZIP arşivi olarak dışa ve içe aktarma servisi.

**Public Functions:**
- `export_user_data_archive(config_dir: str, out_zip_path: str) -> int`
- `import_user_data_archive(config_dir: str, in_zip_path: str) -> int`

### `src/storage/profile_repository.py`
> Sahne, ses, FX ve kalibrasyon profilleri için genel JSON depo katmanı.

#### `class JsonProfileRepository`
*Tek klasörlü JSON profilleri (ses, FX, kalibrasyon) için ortak CRUD deposu.*
- **Methods:**
  - `__init__(directory: str, default_data: dict[str, Any], label: str, builtin_presets: Optional[dict[str, dict[str, Any]]] = None) -> None`
  - `scan() -> list[str]`
  - `is_protected(name: str) -> bool`
  - `load(name: str) -> dict[str, Any]`
  - `save(name: str, data: dict[str, Any]) -> bool`
  - `delete(name: str) -> bool`

#### `class SceneProfileRepository`
*Sahne (scenes/) ve geriye uyumlu klavye (profiles/) profil deposu.*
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
> Uygulama genel ayarlarının (global_settings.json) kalıcılık yöneticisi.

#### `class SettingsStore`
*`global_settings.json` okuma/yazma ve varsayılanlarla güvenli birleştirme deposu.*
- **Methods:**
  - `__init__(config_dir: str = CONFIG_DIR) -> None`
  - `load() -> dict[str, Any]`
  - `save(settings: dict[str, Any]) -> bool`

## 3. Ses ve DSP Motorları (`src/audio/`)

### `src/audio/engine_router.py`
> Ses çıkış tarama, PipeWire/PulseAudio yönlendirme ve sfizz süreç yöneticisi (PyQt6 bağımsız).

#### `class SfizzProcessManager`
*Harici `sfizz_jack` sürecini, log dosyasını ve PipeWire/Pedalboard bağlantılarını yönetir.*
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
> Gerçek zamanlı tıklama (click) üreten PyQt6-bağımsız metronom ses motoru.

#### `class MetronomeEngine`
*Sounddevice tabanlı, düşük gecikmeli metronom motoru.*
- **Methods:**
  - `__init__() -> None`
  - `start(device: Optional[Any] = None) -> None`
  - `stop() -> None`

### `src/audio/pedalboard_rack.py`
> Spotify Pedalboard Stüdyo Efekt Zinciri (Fiziksel Piyano Motoru ve SFZ Ortak DSP).

#### `class PedalboardMasterRack`
*Hem Fiziksel Piyano Motoru hem de SFZ (sfizz) ses akışı için gerçek zamanlı ve*
- **Methods:**
  - `__init__(sr: int = 48000) -> None`
  - `set_samplerate(sr: int) -> None`
  - `update_params(new_params: dict[str, Any]) -> None`
  - `process_stereo_inplace(mix_l: np.ndarray, mix_r: np.ndarray, reset: bool = False) -> None`

### `src/audio/sample_exporter.py`
> Fiziksel sentezleyici için kuru (FX'siz) ve -72 dBFS eşikli WAV dışa aktarım modülü.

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
> C++ multi-sample DSP köprüsü, ctypes yapıları, örneklem hızı sorgusu ve NumPy yedeği.

**Public Functions:**
- `get_native_samplerate(device: Any = None) -> int`
- `get_or_compile_sampler_cpp() -> Optional[ctypes.CDLL]`
- `render_sampler_voices_numpy(voices: list[dict[str, Any]], mix_l: np.ndarray, mix_r: np.ndarray, frames: int, poly_start: float, poly_end: float, sustain_level: float, sostenuto_level: float, rel_mul: float, retrig_mul: float, half_mul: float, use_half: bool) -> list[dict[str, Any]]`

### `src/audio/sampler/driver.py`
> MultiSamplePianoDriver: C++ 4-nokta Hermite stereo multi-sample piyano ses sürücüsü.

#### `class MultiSamplePianoDriver`
*C++ stereo multi-sample ve Pedalboard FX destekli piyano ses sürücüsü.*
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
> Multi-Sample piyano motoru için çevrimdışı (offline) WAV işleyici.

**Public Functions:**
- `create_offline_sampler_driver(source_driver: Any, bypass_fx: bool = False) -> Any`
- `dispatch_offline_sampler_event(driver: Any, ev: dict[str, Any]) -> None`
- `render_events_offline_to_wav(source_driver: Any, events: list[dict[str, Any]], out_wav: str, bypass_fx: bool = False, stop_threshold_db: Optional[float] = None, max_duration_sec: Optional[float] = None, min_duration_sec: float = 0.25, trim_leading: bool = False, **_unused: Any) -> bool`

### `src/audio/sampler/sample_pack.py`
> Multi-Sample piyano paketi (.pspk) okuyucu, RAM bankası ve nota/velocity eşleyici.

#### `class SampleClip`
*RAM'de int16 stereo olarak tutulan tek bir nota/velocity örneği.*
- **Fields:** `root_note: int`, `vel_center: float`, `sr: int`, `left: np.ndarray`, `right: np.ndarray`, `gain: float`

#### `class MultiSampleBank`
*`.pspk` arşivinden stereo örnekleri RAM'e yükler ve 88 tuşa eşler.*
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
> Multi-Sample piyano motoru gerçek zamanlı komut işleyicisi ve ses callback çekirdeği.

**Public Functions:**
- `process_sampler_commands(driver: Any) -> None`
- `sampler_audio_callback(driver: Any, outdata: np.ndarray, frames: int, time_info: Any, status: Any) -> None`

### `src/audio/sfizz_bridge.py`
> SFZ Motoru (sfizz_jack) sesini yakalayıp Pedalboard efekt zincirinden geçiren köprü.

#### `class SfizzPedalboardBridge`
*SFZ Motoru (sfizz_jack) aktifken PipeWire/PulseAudio sanal ses lavabosu (null-sink)*
- **Methods:**
  - `__init__(fx_rack: PedalboardMasterRack) -> None`
  - `recorded_chunks() -> list[np.ndarray]`
  - `recorded_chunks(value: list[np.ndarray]) -> None`
  - `stop_recording() -> list[np.ndarray]`
  - `start(device: Any = None, pa_sink: Optional[str] = None) -> bool`
  - `stop() -> None`
  - `shutdown() -> None`

## 4. MIDI, Klavye Köprüsü ve Parça Ayrıştırıcı (`src/midi/`)

### `src/midi/input_mapper.py`
> PC klavye tuş eşleme, velocity kural motoru ve MIDI offset hesaplayıcısı.

**Public Functions:**
- `apply_midi_velocity_offsets(profile_data: dict[str, Any], midi_note: int, current_vel: int) -> int`
- `calculate_pc_velocity(profile_data: dict[str, Any], midi_note: int) -> int`
- `resolve_key_to_midi_notes(key_name: str, profile_data: dict[str, Any], base_keymap: dict[str, int], shift_active: bool = False) -> list[int]`

### `src/midi/keyboard_bridge.py`
> Çapraz platform (Linux evdev & Windows pynput) arka plan donanım klavye dinleyicisi.

#### `class CrossPlatformKeyboardBridge(QObject)`
*Linux evdev ve Windows pynput üzerinden donanım klavye tuşlarını yakalar.*
- **Signals:** `key_pressed(str)`, `key_released(str)`, `permission_error()`
- **Methods:**
  - `__init__() -> None`
  - `stop() -> None`

### `src/midi/midi_io.py`
> rtmidi giriş/çıkış port yönetimi ve iş parçacığı güvenli ham MIDI gönderimi.

#### `class MidiIOManager`
*Harici ve sanal MIDI portlarının yaşam döngüsünü yönetir.*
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
> MusicXML okuma, oluşturma ve pedal aralığı çıkarma yardımcıları.

**Public Functions:**
- `strip_xml_ns(tag: str) -> str`
- `read_raw_musicxml_string(filepath: str) -> str`
- `div_to_xml_type_and_dot(div_val: int) -> tuple[int, str, bool]`
- `steps_to_musicxml(title: str, steps: list[dict[str, Any]]) -> str`
- `extract_pedal_spans_from_events(events: list[dict[str, Any]], total_dur: Optional[float] = None) -> list[dict[str, Any]]`
- `extract_xml_pedal_cc_with_m21_map(root_el: ET.Element, measure_ql_map: dict[int, float], ql_to_sec_fn: Callable[[float], float]) -> list[dict[str, Any]]`

### `src/midi/piece_parser.py`
> MusicXML (.xml/.musicxml/.mxl) ve MIDI (.mid) adım kuyruğu ve notasyon çözümleyicisi.

#### `class PieceStepParser`
*music21 tabanlı MusicXML ve MIDI Adım Kuyruğu, Pedal ve Notasyon Çözümleyicisi.*
- **Methods:**
  - `parse_file(filepath: str, quantize_ms: int = 45) -> dict[str, Any]`
  - `parse_musicxml(filepath: str) -> dict[str, Any]`
  - `parse_midi(filepath: str, quantize_sec: float = 0.045) -> dict[str, Any]`

#### `class PieceLoaderThread(QThread)`
*MusicXML, MXL ve MIDI dosyalarını arayüzü dondurmadan arka planda çözümleyen iş parçacığı.*
- **Signals:** `piece_ready(dict)`, `piece_error(str)`
- **Methods:**
  - `__init__(filepath: str, quantize_ms: int = 45) -> None`
  - `cancel() -> None`
  - `run() -> None`

### `src/midi/recorder.py`
> SMF (Standard MIDI File) yazıcı ve kayıt/parça kütüphanesi dosya işlemleri.

**Public Functions:**
- `write_smf_to_disk(events: list[dict[str, Any]], filepath: str) -> None`
- `list_library_files(recordings_dir: str, pieces_dir: str) -> list[tuple[str, str, str]]`
- `rename_recording_file(filepath: str, new_name: str) -> str`
- `delete_recording_file(filepath: str) -> bool`

### `src/midi/score_extractors.py`
> MusicXML (music21) ve MIDI (mido) düşük seviyeli nota/tempo/iz çıkarıcıları.

**Public Functions:**
- `sanitize_overlapping_notes(raw_notes: list[tuple[Any, ...]]) -> list[tuple[Any, ...]]`
- `build_m21_tempo_converter(flat_score: Any) -> Callable[[float], float]`
- `build_m21_dynamic_lookup(flat_score: Any, m21_mod: Any) -> Callable[[float], int]`
- `extract_m21_part_notes(part: Any, default_staff_id: int, ql_to_sec: Callable[[float], float], get_dyn_vel_at: Callable[[float], int], xml_fingers: dict[tuple[float, int], int]) -> list[tuple[float, float, int, int, int, float]]`
- `assign_midi_track_staves(mid: mido.MidiFile, active_tracks: list[int]) -> dict[int, int]`
- `ticks_to_sec_with_map(target_tick: int, tempo_map: list[tuple[int, int]], tpb: int) -> float`
- `iter_track_with_abs_ticks(track: Any) -> list[tuple[int, Any]]`

### `src/midi/sequencer.py`
> Zaman çizelgesi tabanlı MIDI/MusicXML olay oynatıcı (SequencerPlayer).

#### `class SequencerPlayer(QObject)`
*Parça olaylarını tempo oranına göre gerçek zamanlı olarak yayan sıralayıcı.*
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
> 5-noktalı ve 6-segment eğimli (slope) MIDI velocity eğrisi matematik modeli.

#### `class VelocityCurveModel`
*Saf Python/NumPy MIDI velocity eğrisi ve 128-elemanlı LUT hesaplayıcısı.*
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

## 5. Başsız Eğitim ve Şelale Motorları (`src/education/`)

### `src/education/ab_loop_manager.py`
> A-B döngü aralığı hesaplama, hız artırıcı (Speed Trainer) ve parça bazlı profil yönetimi.

#### `class ABLoopState`
*Eğitim ve Şelale ekranları arasında senkronize edilen A-B döngü durumu.*
- **Fields:** `enabled: bool`, `start_step: int`, `end_step: int`, `speed_up: bool`, `target_tempo: int`

#### `class ABLoopManager`
*`global_settings['piece_ab_profiles']` üzerinde parça bazlı A-B döngü CRUD yöneticisi.*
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
> Otomatik el nota bırakma zamanlayıcıları ile adım geçiş zamanlayıcılarını ayıran yönetici.

#### `class AutoHandScheduler`
*Adım zamanlayıcıları ve otomatik el nota serbest bırakma yaşam döngüsü.*
- **Methods:**
  - `__init__(note_trigger_cb: Callable[[int, bool, int], None], is_user_holding_cb: Callable[[int], bool], timer_factory: Optional[Callable[[], Any]] = None, parent: Any = None) -> None`
  - `clear_step_timers() -> None`
  - `schedule_step_callback(delay_ms: int, callback: Callable[[], None]) -> Any`
  - `trigger_auto_notes(auto_notes: Iterable[int], durs_dict: Dict[int, float], vels_dict: Dict[int, int], speed_ratio: float) -> None`
  - `release_all_auto_notes() -> None`
  - `release_all() -> None`

### `src/education/classical_engine.py`
> Klasik eğitim (beklemeli / akıcı eşlik) adım, pencere ve pedal hesaplama motoru.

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
> Kulak eğitimi (aralık, akor, melodi) soru üreteci ve dinleti zamanlama yardımcıları.

#### `class EarQuestion`
*Üretilen kulak eğitimi sorusu.*
- **Fields:** `mode_kind: str`, `root_midi: int`, `notes: List[int]`, `is_simultaneous: bool`, `title: str`, `notes_list_text: str`, `prompt_text: str`

**Public Functions:**
- `generate_ear_question(mode_txt: str, octave: int, rng: Optional[random.Random] = None) -> EarQuestion`
- `build_ear_prompt_schedule(notes: List[int], is_simultaneous: bool) -> List[Tuple[int, int, bool, int]]`
- `format_ear_hint_text(notes: List[int]) -> str`

### `src/education/fingering.py`
> Piyano gam, akor ve melodi akışı için anatomik parmak numarası motoru.

**Public Functions:**
- `compute_chord_fingers(notes: List[int], is_right: bool) -> List[int]`
- `compute_scale_or_chord_Traversal_fingers(seq: List[int], is_chord: bool, root_name: str = 'C', dir_text: str = '') -> List[int]`
- `compute_smart_hand_fingerings_for_steps(steps: List[dict], xml_finger_map: Optional[Dict[Tuple[float, int], int]] = None) -> None`

### `src/education/metrics.py`
> Gerçek zamanlama (ms) ve dinamik (velocity) performans karnesi hesaplayıcısı.

#### `class PerformanceMetricsTracker`
*Gerçek Zamanlama (ms) ve Dinamik (Velocity) Karnesi Hesaplayıcısı.*
- **Methods:**
  - `__init__() -> None`
  - `reset() -> None`
  - `mark_step_ready() -> None`
  - `record_hit(is_correct: bool, user_vel: int, target_vel: int = 85, timing_delta_ms: Optional[float] = None) -> str`
  - `build_summary_dict() -> Dict[str, object]`

### `src/education/notation_cache.py`
> MusicXML parmak numarası enjeksiyonu ve disk tabanlı notasyon önbelleği.

**Public Functions:**
- `compute_xml_hash(xml_str: str) -> str`
- `inject_fingerings_into_musicxml(xml_str: str, steps: List[dict]) -> str`
- `get_or_build_cached_notation_xml(xml_str: str, steps: List[dict], cache_dir: Optional[str] = None) -> str`

### `src/education/scale_chord_trainer.py`
> Gam ve akor egzersizleri için saf nota dizisi, adım ve etiket üreteçleri.

**Public Functions:**
- `compute_scale_or_chord_notes(mode_txt: str, root_name: str, chosen_type: str, octave: int, dir_or_inv: str) -> Tuple[bool, List[int], str]`
- `build_scale_chord_musicxml_steps(seq: List[int], is_chord: bool, include_arpeggio_preview: bool = False) -> List[Dict[str, set]]`
- `build_scale_progress_html(seq: List[int], current_idx: int) -> str`
- `format_notes_with_fingers(notes: List[int], fingers_map: Dict[int, int]) -> str`

### `src/education/waterfall_engine.py`
> Şelale (Waterfall) eğitim modunun arayüzden bağımsız zamanlama ve durum makinesi.

#### `class WaterfallEngine`
*Şelale akışı için saf Python ritim, bekleme, A-B döngü ve vuruş değerlendirme motoru.*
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
> Şelale (Waterfall) motoru veri modelleri ve nota çubuğu oluşturucusu.

#### `class WaterfallConfig`
*Şelale motoruna her kare/olayda iletilen çalışma yapılandırması.*
- **Fields:** `mode_idx: int`, `hand_idx: int`, `pedal_idx: int`, `tempo_pct: int`, `tolerance_sec: float`, `loop: ABLoopState`

#### `class WaterfallActions`
*Motorun arayüz ve ses katmanına uygulanmak üzere ürettiği yan etkiler.*
- **Fields:** `auto_hand_triggers: List[Tuple[Set[int], Dict, Dict, float]]`, `auto_pedal_triggers: List[Tuple[Dict, Dict]]`, `pedal_step_targets: Optional[Set[str]]`, `sequencer_notes: List[Tuple[int, bool, int, Optional[int]]]`, `sequencer_ccs: List[Tuple[int, int]]`, `piano_highlights: Optional[Dict[str, object]]`, `piano_wrong_add: Optional[int]`, `piano_wrong_discard: Optional[int]`, `piano_correct_add: Optional[int]`, `clean_hanging_voices: bool`, `clear_piano_highlights: bool`, `mark_step_ready: bool`, `hit_record: Optional[Dict[str, object]]`, `new_tempo_pct: Optional[int]`, `status_text: Optional[str]`, `completed_piece: bool`, `reset_tick_clock: bool`

**Public Functions:**
- `make_hit_record(is_correct: bool, user_vel: int, target_vel: int, timing_delta_ms: Optional[float] = None, status_prefix: str = '') -> Dict[str, object]`
- `build_waterfall_note_bars(piece_data: Optional[dict]) -> Tuple[List[dict], float]`

## 6. Saf Görsel Bileşenler (`src/ui/widgets/`)

### `src/ui/widgets/fx_graphs.py`
> Pedalboard EQ, Kompresör ve 2B XY Pad interaktif grafik kontrol widget'ları.

#### `class InteractiveEQGraphWidget(QWidget)`
*6-Bant Pedalboard EQ için sürükle-bırak frekans/kazanç (Bode Plot) grafiği.*
- **Signals:** `params_changed(str, int)`
- **Methods:**
  - `__init__(fx_params: dict[str, Any]) -> None`
  - `paintEvent(_event: Any) -> None`
  - `mousePressEvent(event: Any) -> None`
  - `mouseMoveEvent(event: Any) -> None`
  - `mouseReleaseEvent(_event: Any) -> None`

#### `class InteractiveCompressorGraphWidget(_DragSurfaceWidget)`
*Kompresör eşik (Threshold) ve oran (Ratio) grafik kontrolcüsü.*
- **Methods:**
  - `__init__(fx_params: dict[str, Any]) -> None`
  - `paintEvent(_event: Any) -> None`

#### `class InteractiveXYPadWidget(_DragSurfaceWidget)`
*2 Boyutlu XY kontrol yüzeyi (Reverb, Eko veya Stereo Sahne için).*
- **Methods:**
  - `__init__(params_ref: dict[str, Any], x_key: str, y_key: str, x_range: tuple[int, int], y_range: tuple[int, int], title: str, x_lbl: str, y_lbl: str, defaults: dict[str, Any], accent: QColor) -> None`
  - `paintEvent(_event: Any) -> None`

### `src/ui/widgets/notation_widget.py`
> PyQt6-WebEngine + OpenSheetMusicDisplay dinamik nota kağıdı widget'ı (sıfır studio ters bağımlılığı).

#### `class SilentWebEnginePage(QWebEnginePage)`
*WebEngine JS konsol gürültüsünü bastıran sayfa alt sınıfı.*
- **Methods:**
  - `javaScriptConsoleMessage(_level: Any, _message: str, _line_number: int, _source_id: str) -> None`

#### `class DynamicNotationWidget(QWidget)`
*OpenSheetMusicDisplay tabanlı interaktif nota görüntüleyici widget.*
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
> Yükleme katmanı (AsyncLoadingOverlay), açılış ekranı (Splash) ve kayar panel (DockableSlidePanel).

#### `class AsyncLoadingOverlay(QWidget)`
*MusicXML, MXL ve MIDI dosyaları arka planda çözümlenirken gösterilen yükleme ekranı.*
- **Methods:**
  - `__init__(parent: Optional[QWidget] = None) -> None`
  - `paintEvent(_event: Any) -> None`
  - `show_loading(title: str = '', subtitle: str = '') -> None`
  - `hide_loading() -> None`

#### `class StudioStartupSplashScreen(QWidget)`
*Piyano stüdyosu açılış yükleme ekranı.*
- **Methods:**
  - `__init__() -> None`
  - `set_progress(val: int, message: str = '') -> None`
  - `finish(win: Optional[QWidget]) -> None`

#### `class DockableSlidePanel(QObject)`
*Normal ve tam ekran modlarında gizleme, sabitleme ve kayarak açılma sağlayan panel kontrolcüsü.*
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
> Süre dolum çubuklu pedal gösterge widget'ı.

#### `class PedalIndicatorWidget(QWidget)`
*Sustain, Sostenuto ve Soft pedalları için eğitim geri bildirimli görsel gösterge.*
- **Methods:**
  - `__init__(title: str) -> None`
  - `setText(txt: str) -> None`
  - `setStyleSheet(_s: str) -> None`
  - `reset_edu() -> None`
  - `set_pedal_state(active: bool, level: Optional[float] = None) -> None`
  - `set_edu_visual(target: bool = False, guide: bool = False, correct: bool = False, wrong: bool = False, progress: float = 0.0, extra_text: str = '') -> None`
  - `paintEvent(_event: Any) -> None`

### `src/ui/widgets/piano_keyboard.py`
> Eğitim modu, parmak numarası ve süre çubuklu 88 tuş görsel piyano widget'ı.

#### `class Piano88Widget(QWidget)`
*88 tuşlu interaktif piyano klavyesi ve eğitim vurgulama bileşeni.*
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
> Akustik tasarım ve Pedalboard FX slider satırları için yeniden kullanılabilir widget fabrikası.

**Public Functions:**
- `format_fx_value(val: int, scale: float, unit: str) -> str`
- `build_extreme_slider_row(val: int, norm_min: int, norm_max: int, ext_min: int, ext_max: int, unit: str, on_value_changed: Callable[[int, QLabel], None]) -> tuple[QHBoxLayout, QSlider, QLabel, QPushButton]`

### `src/ui/widgets/velocity_curve_graph.py`
> 5 Kontrol Noktalı ve 6 Segment Eğimli İnteraktif MIDI Velocity Grafiği Widget'ı.

#### `class VelocityCurveGraphWidget(QWidget)`
*VelocityCurveModel üzerine kurulu saf görsel MIDI velocity eğri düzenleyici.*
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
> Synthesia benzeri Waterfall / Falling Notes (Kayan Notalar) çizim tuvali.

#### `class WaterfallCanvasWidget(QWidget)`
*Kayan nota bloklarını, oktav kılavuzlarını ve sustain pedal şeritlerini çizen tuval.*
- **Signals:** `seek_delta_requested(float)`, `clicked_anywhere()`
- **Methods:**
  - `__init__(piano_widget: Piano88Widget) -> None`
  - `set_visual_data(note_bars: list[dict[str, Any]], pedal_spans: list[dict[str, Any]], total_dur: float) -> None`
  - `paintEvent(_event: Any) -> None`
  - `mousePressEvent(event: Any) -> None`
  - `wheelEvent(event: Any) -> None`

## 7. Görünümler ve `pyqtSignal` Sözleşmeleri (`src/ui/views/`)

### `src/ui/views/ab_loop_panel.py`
> Klasik eğitim ekranı için A-B döngü ve hız artırıcı kontrol kutusu.

#### `class ABLoopPanelWidget(QGroupBox)`
*A-B döngüsü profil seçimi, A/B adım ayarları ve hız artırıcı grubu.*
- **Signals:** `ab_profile_selected()`, `ab_profile_save_requested()`, `ab_profile_delete_requested()`, `ab_controls_changed()`
- **Methods:**
  - `__init__(current_step_provider: Callable[[], int], parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/base_keyboard_view.py`
> Temel bilgisayar klavyesi haritası, üç pedal ayarı, nota toleransı ve ZIP yedekleme görünümü.

#### `class BaseKeyboardView(QWidget)`
*Genel PC klavye haritası, 3 pedal ayarları, nota toleransı ve veri yedekleme sekmesi.*
- **Signals:** `pc_active_changed(int)`, `base_map_item_edited(QTableWidgetItem)`, `pick_base_key_requested()`, `add_or_update_base_requested()`, `delete_base_requested()`, `reset_base_requested()`, `pedal_ui_changed(str)`, `assign_pedal_key_requested(str, QPushButton)`, `note_tolerance_changed(int)`, `export_zip_requested()`, `import_zip_requested()`
- **Methods:**
  - `__init__(pc_keyboard_active: bool, pedals_cfg: Dict[str, Dict], note_tolerance_ms: int, parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/education_view.py`
> Klasik eğitim, dinamik notasyon, A-B döngüsü ve kulak eğitimi görünümü.

#### `class EducationView(QWidget)`
*Sol eğitim kontrol paneli ve sağ dinamik OSMD notasyon ekranı.*
- **Signals:** `mode_changed(str)`, `load_piece_requested()`, `load_recording_requested()`, `library_piece_selected(int)`, `refresh_library_requested()`, `hand_changed(str)`, `pedal_mode_changed(str)`, `tempo_changed(int)`, `scale_chord_param_changed()`, `ab_profile_selected()`, `ab_profile_save_requested()`, `ab_profile_delete_requested()`, `ab_controls_changed()`, `edu_toggled(bool)`, `preview_requested()`, `pause_requested()`, `reset_to_start_requested()`, `ear_replay_requested()`, `ear_hint_requested()`, `report_requested()`, `reset_stats_requested()`, `splitter_moved()`
- **Methods:**
  - `__init__(current_step_provider: Callable[[], int] = lambda: 0, parent: QWidget = None) -> None`
  - `set_form_row_visible(field_widget: QWidget, visible: bool) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/engine_routing_panel.py`
> Ses motoru seçimi, çıkış hedefi, Multi-Sample ses paketi ve FX profil yönetim sol paneli.

#### `class EngineRoutingPanel(QWidget)`
*Ses motoru sürücü seçimi, çıkış aygıtı, .pspk paketi, SFZ ve FX profil barları.*
- **Signals:** `driver_selected(str)`, `audio_target_changed()`, `refresh_audio_targets_requested()`, `sample_pack_selected(str)`, `browse_sample_pack_requested()`, `reload_sample_pack_requested()`, `browse_sfz_requested()`, `midi_out_port_changed(str)`, `export_88_wav_requested()`, `fx_profile_changed(str)`, `save_fx_profile_requested()`, `delete_fx_profile_requested()`, `reset_fx_requested()`
- **Methods:**
  - `__init__(sample_pack_path: str, pack_status: Dict[str, Any], sfz_path: str, midi_ports: List[str], fx_profiles: List[str], active_fx_profile: str, parent: QWidget = None) -> None`
  - `set_available_sample_packs(packs: List[Dict[str, Any]], active_path: str = '') -> None`
  - `update_pack_status(status: Dict[str, Any]) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/engine_studio_view.py`
> Ses Motoru & Efekt Stüdyosu sekmesi (sol yönlendirme + sağ Multi-Sample/FX alt sekmeleri).

#### `class EngineStudioView(QWidget)`
*Ses motoru yönlendirme, Multi-Sample ayarları ve Pedalboard FX rafını birleştirir.*
- **Methods:**
  - `__init__(sample_pack_path: str, pack_status: Dict[str, Any], sfz_path: str, midi_ports: List[str], fx_profiles: List[str], active_fx_profile: str, sampler_params: Dict[str, int], fx_params: Dict[str, int], parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/fx_rack_panel.py`
> Spotify Pedalboard efekt grafikleri ve bildirimsel sürgü/anahtar rafı paneli.

#### `class FxRackPanel(QWidget)`
*Pedalboard EQ/Compressor/XY grafikleri ve tüm efekt sürgülerini barındıran panel.*
- **Signals:** `fx_param_changed(str, int)`, `reset_fx_requested()`
- **Methods:**
  - `__init__(fx_params: Dict[str, int], parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`
  - `apply_params_dict(params: Dict[str, int]) -> None`
  - `refresh_graphs() -> None`

### `src/ui/views/midi_calibration_view.py`
> Donanım MIDI girişi, 5 kademeli kalibrasyon ve interaktif velocity eğrisi görünümü.

#### `class MidiCalibrationView(QWidget)`
*MIDI-In port seçimi, kalibrasyon profilleri, 5 kademeli yakalama ve eğri grafiği.*
- **Signals:** `calib_profile_changed(str)`, `save_calib_profile_requested()`, `delete_calib_profile_requested()`, `midi_in_port_changed(str)`, `refresh_midi_in_requested()`, `start_listening_requested(str)`, `confirm_listening_requested(str)`, `apply_calibration_requested()`, `curve_interacted()`, `preset_requested(str)`
- **Methods:**
  - `__init__(calib_profiles: List[str], current_calib_profile: str, calib_profile_data: Dict, parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/performance_view.py`
> Performans, metronom ve SMF kayıt/çalma görünümü.

#### `class PerformanceView(QWidget)`
*Serbest çalım parametreleri, dahili metronom ve SMF kayıt kütüphanesi görünümü.*
- **Signals:** `profile_params_changed()`, `bpm_changed(int)`, `signature_changed(str)`, `metronome_toggled(bool)`, `recording_toggled(bool)`, `open_external_file_requested()`, `recording_selection_changed()`, `play_requested()`, `pause_requested()`, `stop_requested()`, `tempo_pct_changed(int)`, `rename_recording_requested()`, `delete_recording_requested()`, `export_wav_smart_requested()`, `export_wav_live_requested()`
- **Methods:**
  - `__init__(parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/profile_velocity_view.py`
> Şiddet (Velocity) kuralları ve profile özel tuş/akor ataması sekme görünümü.

#### `class ProfileVelocityView(QWidget)`
*PC sabit şiddet, MIDI ek şiddet ve özel tuş/akor tablolarını barındıran görünüm.*
- **Signals:** `pc_vel_item_edited(QTableWidgetItem)`, `add_pc_vel_requested()`, `del_pc_vel_requested()`, `midi_offset_item_edited(QTableWidgetItem)`, `add_midi_offset_requested()`, `del_midi_offset_requested()`, `custom_map_item_edited(QTableWidgetItem)`, `pick_custom_key_requested()`, `add_custom_map_requested()`, `del_custom_map_requested()`
- **Methods:**
  - `__init__(parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/sampler_settings_panel.py`
> Multi-Sample piyano motoru gerçek zamanlı ton, zarf ve stereo perspektif ayar paneli.

#### `class SamplerSettingsPanel(QWidget)`
*Multi-Sample piyano motoru için hafif, gerçek zamanlı ton/zarf/stereo kontrolleri.*
- **Signals:** `param_changed(str, int)`, `perspective_changed(int)`, `test_stereo_stage_requested()`, `reset_sampler_requested()`
- **Methods:**
  - `__init__(sampler_params: Dict[str, int], parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`
  - `apply_params_dict(params: Dict[str, int]) -> None`

### `src/ui/views/sidebar.py`
> Sol çalışma modu gezinti menüsü (Sidebar).

#### `class SidebarView(QFrame)`
*4 ana çalışma alanı arasında geçiş sağlayan sol menü.*
- **Signals:** `workspace_selected(int)`
- **Methods:**
  - `__init__(parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/top_bar.py`
> Üst durum, sahne profili, ölçek ve 3 pedal göstergesi çubuğu.

#### `class TopBarView(QWidget)`
*Sahne profil seçimi, arayüz ölçeği, son nota/akor ve 3 pedal göstergesi.*
- **Signals:** `profile_changed(str)`, `save_profile_requested()`, `delete_profile_requested()`, `reset_default_requested()`, `open_profiles_folder_requested()`, `scale_delta_requested(int)`, `scale_value_changed(int)`, `language_changed(str)`
- **Methods:**
  - `__init__(profiles: List[str], initial_scale_pct: int = 100, initial_language: str = 'tr', parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`
  - `set_language(lang_code: str) -> None`

### `src/ui/views/waterfall_toolbar.py`
> Şelale (Waterfall) ekranının üst araç çubuğu, A-B döngü satırı ve ilerleme çubuğu.

#### `class WaterfallToolbarWidget(QWidget)`
*Şelale akış modu üst kontrol çubuğu (parça yükle, mod/el/pedal, A-B döngü, ilerleme).*
- **Signals:** `load_piece_requested()`, `library_piece_selected(int)`, `load_recording_requested()`, `start_pause_requested()`, `stop_reset_requested()`, `mode_or_hand_changed(int)`, `lookahead_changed(int)`, `tempo_changed(int)`, `report_requested()`, `piano_toggle_requested()`, `fullscreen_toggle_requested()`, `ab_controls_changed()`, `ab_profile_selected()`, `ab_profile_save_requested()`, `ab_profile_delete_requested()`
- **Methods:**
  - `__init__(current_step_provider: Callable[[], int], parent: QWidget = None) -> None`
  - `retranslate_ui() -> None`

### `src/ui/views/waterfall_view.py`
> Şelale (Waterfall) akış ve ritim pratiği görünümü (sıfır ters bağımlılık).

#### `class WaterfallView(QWidget)`
*Şelale nota akışı ve araç çubuğu; yan etkileri yalnızca sinyal olarak yayar.*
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

## 8. Alan Denetleyicileri (`src/ui/controllers/`)

### `src/ui/controllers/ab_loop_ui_controller.py`
> A-B döngü arayüz senkronizasyonu, parça bazlı döngü profilleri ve tercih kaydedici.

#### `class ABLoopUIController`
*Eğitim ve Şelale A-B döngü kontrolleri arasındaki iki yönlü senkronizasyonu yönetir.*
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
> Ses motoru yönlendirme, Multi-Sample ses paketi, SFZ köprüsü ve gerçek zamanlı FX denetleyicisi.

#### `class AudioController`
*Ses sürücüsü geçişi, çıkış aygıtları, Multi-Sample paketi ve Pedalboard FX yönetimi.*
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
> MIDI kalibrasyon profilleri, 5 kademeli vuruş yakalama ve velocity eğrisi denetleyicisi.

#### `class CalibrationController`
*MIDI kalibrasyon profillerini, 5 kademeli yakalamayı ve velocity LUT haritasını yönetir.*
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
> Klasik eğitim oturum durumu, mod/el/pedal geçişi ve alt çalıştırıcı koordinatörü.

#### `class EducationController`
*Klasik eğitim oturum durumu, mod/el/pedal geçişi ve egzersiz akışı koordinatörü.*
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
> Klasik eğitim kullanıcı nota/pedal basımlarını ve adım tamamlamayı değerlendiren yardımcı.

#### `class EducationInputEvaluator`
*Kullanıcı nota/pedal girdilerini beklemeli, akıcı, gam/akor ve kulak modlarında değerlendirir.*
- **Methods:**
  - `__init__(edu_ctrl: Any) -> None`
  - `complete_current_onset_step() -> None`
  - `process_education_pedal_input(p_type: str, is_down: bool, _val: int) -> None`
  - `process_education_input(midi_note: int, pressed: bool, user_vel: int = 85) -> None`

### `src/ui/controllers/education_playback_controller.py`
> Eğitim örnek dinleme, duraklatma ve notasyona tıklayıp sıçrama denetleyicisi.

#### `class EducationPlaybackController`
*Örnek dinleme, duraklatma/devam ve notasyondan sıçrama denetleyicisi.*
- **Methods:**
  - `__init__(parent: QWidget, custom_driver: Any, sequencer: Any, input_ctrl: Any, perf_ctrl: Any, edu_ctrl: Any, clear_focus_cb: Callable[[], None]) -> None`
  - `attach_views(*, education_view: Any, performance_view: Any, waterfall_view: Any, top_bar: Any, piano_widget: Any) -> None`
  - `on_sequencer_finger_event(midi_note: int, finger: int) -> None`
  - `on_notation_render_will_start(reason: str) -> None`
  - `toggle_pause_playback(_checked: bool = False, auto_reason: str = '') -> None`
  - `on_notation_seek_requested(target_ql: float) -> None`
  - `preview_current_exercise() -> None`

### `src/ui/controllers/exercise_setup_runner.py`
> Gam, akor ve kulak eğitimi egzersiz kurulumu ve önizleme çalıştırıcısı.

#### `class ExerciseSetupRunner`
*Gam, akor ve kulak eğitimi soru/alıştırma kurulumu ve önizlemesini yürütür.*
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
> WAV dışa aktarımı, canlı Carla/PulseAudio yakalama ve 88-tuş örnek veri seti dışa aktarım denetleyicisi.

#### `class ExportController`
*SMF -> WAV akıllı aktarım, canlı çıkış kaydı ve toplu 88-tuş WAV dışa aktarımı.*
- **Methods:**
  - `__init__(parent: QWidget, global_settings: Dict[str, Any], custom_driver: Any, sequencer: Any, get_recorded_events_cb: Callable[[], List[dict]], ensure_recording_loaded_cb: Callable[[], None], write_smf_cb: Callable[[str], None]) -> None`
  - `attach_views(performance_view: Any, engine_view: Any) -> None`
  - `export_wav_smart() -> None`
  - `export_all_synth_notes_to_wav() -> None`
  - `export_wav_live_carla() -> None`

### `src/ui/controllers/input_controller.py`
> Nota, pedal, PC klavye, donanım MIDI-In/Out ve asılı ses temizleme denetleyicisi.

#### `class InputController(QObject)`
*Tüm kullanıcı ve sequencer nota/pedal/MIDI giriş-çıkış akışını koordine eder.*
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
> Temel PC klavyesi haritası, üç pedal ayarı, nota toleransı ve ZIP yedekleme denetleyicisi.

#### `class KeyboardBackupController`
*Genel PC klavyesi haritası, pedal ayarları, zamanlama toleransı ve ZIP veri yedekleme.*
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
> Metronom, SMF kayıt kütüphanesi, oynatma/duraklatma ve oynatma pedal barları denetleyicisi.

#### `class PerformanceController`
*Metronom, kayıt kütüphanesi CRUD, SMF kayıt ve oynatma yaşam döngüsünü yönetir.*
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
> Parça kütüphanesi ve arka plan MusicXML/MIDI parça yükleyici denetleyicisi.

#### `class PieceABController`
*MusicXML/MIDI parça yükleme ve kütüphane yönetimi denetleyicisi.*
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
> Parça çalışması (beklemeli adım ve akıcı eşlik) çalıştırıcısı.

#### `class PiecePracticeRunner`
*Parça çalışmasının beklemeli adım hazırlama ve akıcı eşlik döngülerini yürütür.*
- **Methods:**
  - `__init__(edu_ctrl: Any) -> None`
  - `show_waiting_for_piece_ui() -> None`
  - `start_flowing_accompaniment(reset_pos: bool = True) -> None`
  - `prepare_current_piece_step(trigger_auto: bool = True) -> None`
  - `tick_flowing_accompaniment() -> None`

### `src/ui/controllers/profile_controller.py`
> Sahne profilleri, PC/MIDI şiddet kuralları ve özel tuş/akor tablosu denetleyicisi.

#### `class ProfileController`
*Sahne profili CRUD ve şiddet/özel tuş ataması tablo düzenleme denetleyicisi.*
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
> Multi-Sample ayar sıfırlama ve Pedalboard FX profil/önayar yönetimi denetleyicisi.

#### `class SoundFxProfileController`
*Multi-Sample ayar sıfırlama ve Pedalboard FX profillerini (CRUD) yönetir.*
- **Methods:**
  - `__init__(parent: QWidget, global_settings: Dict[str, Any], profile_repos: Dict[str, Any], custom_driver: Any, audio_ctrl: Any, save_settings_cb: Callable[[], None], clear_focus_cb: Callable[[], None]) -> None`
  - `attach_view(engine_view: Any) -> None`
  - `reset_sampler_params() -> None`
  - `on_fx_profile_changed(name: str) -> None`
  - `save_new_fx_profile() -> None`
  - `delete_selected_fx_profile() -> None`
  - `reset_fx_params() -> None`

### `src/ui/controllers/waterfall_bridge.py`
> Şelale görünümünün (WaterfallView) ürettiği eylemleri ses/piyano/metrik katmanlarına uygulayan köprü.

#### `class WaterfallActionBridge`
*WaterfallView'den gelen WaterfallActions nesnelerini yan etkilere çevirir.*
- **Methods:**
  - `__init__(parent: QWidget, input_ctrl: Any, edu_ctrl: Any, clear_focus_cb: Callable[[], None]) -> None`
  - `attach_views(*, waterfall_view: Any, top_bar: Any, piano_widget: Any) -> None`
  - `apply_waterfall_actions(actions: WaterfallActions) -> None`
  - `on_waterfall_piece_completed() -> None`
  - `show_performance_report_dialog() -> None`

## 9. Ana Pencere, Chrome, Kablolama ve Oturum (`src/ui/`)

### `src/ui/main_window.py`
> Piano Studio Pro ana uygulama penceresi — ince koordinatör (Composition + Signal/Slot).

#### `class PianoStudioPro(QMainWindow)`
*Tüm servis, denetleyici ve görünümleri kompozisyonla birbirine bağlayan ana pencere.*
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
  - `closeEvent(event: Any) -> None`

### `src/ui/session_persistence.py`
> Oturum arayüz durumu ve splitter boyutları kaydetme/geri yükleme yöneticisi.

#### `class SessionPersistenceManager`
*Kullanıcının son çalışma modu, sekme, eğitim ve şelale tercihlerini saklar ve geri yükler.*
- **Methods:**
  - `__init__(global_settings: Dict[str, Any], save_settings_cb: Callable[[], None]) -> None`
  - `save_splitter_states(main_splitter: Any, horizontal_main_splitter: Any, education_view: Any) -> None`
  - `save_ui_state(*, workspace_stack: Any, tabs: Any, current_profile_name: str, performance_view: Any, education_view: Any, base_kb_view: Any, waterfall_view: Any, chrome: Any) -> None`
  - `restore_session_state(*, profiles: list, top_bar: Any, performance_view: Any, education_view: Any, base_kb_view: Any, waterfall_view: Any, sidebar_view: Any, tabs: Any, get_note_tolerance_ms_cb: Callable[[], int], apply_ab_state_cb: Callable[[ABLoopState], None], on_edu_mode_changed_cb: Callable[[str], None], load_piece_async_cb: Callable[[str], None], refresh_scale_preview_cb: Callable[[], None], switch_workspace_cb: Callable[[int], None]) -> None`

### `src/ui/signal_wiring.py`
> Ana penceredeki tüm görünüm sinyallerini ilgili denetleyicilere bağlayan kablolama modülü.

**Public Functions:**
- `wire_studio_signals(win: Any) -> None`

### `src/ui/studio_assembler.py`
> PianoStudioPro için denetleyici, görünüm ve splitter kurulum fabrikası.

**Public Functions:**
- `build_studio_controllers(win: Any) -> None`
- `build_workspace_views(win: Any) -> None`
- `attach_views_and_configure_docks(win: Any, central: QWidget, main_layout: QVBoxLayout) -> None`
- `retranslate_studio_views(win: Any) -> None`

### `src/ui/window_chrome.py`
> Pencere çerçevesi: tam ekran, klavye gizleme, kenar kaydırma, UI ölçekleme ve çift tık sıfırlama.

#### `class WindowChromeManager`
*Ana pencerenin tam ekran, kenar hover çekmeceleri, ölçek ve varsayılan sıfırlama yöneticisi.*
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
