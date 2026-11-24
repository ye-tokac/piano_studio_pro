"""Akustik tasarım sürgüleri ve Pedalboard FX rafı için bildirimsel (declarative) arayüz tanımları."""

from typing import Tuple

# (key, title, norm_min, norm_max, ext_min, ext_max, unit, realtime_only)
AcousticSliderSpec = Tuple[str, str, int, int, int, int, str, bool]

ACOUSTIC_TONE_SLIDERS: Tuple[AcousticSliderSpec, ...] = (
    ("sub_bass_boost", "Derin Bas Gücü:", -200, 300, -1500, 2500, "%", False),
    ("low_mid_warmth", "Orta Frekans Sıcaklığı:", -200, 300, -1500, 2500, "%", False),
    ("brightness", "Tel Parlaklığı:", -200, 300, -1500, 2500, "%", False),
    ("high_treble_boost", "Tiz Çınlaması & Gücü:", -200, 300, -1500, 2500, "%", False),
    ("timbre_tilt", "Harmonik Tını Eğimi (Koyu <-> Cam):", -200, 200, -1000, 1000, "%", False),
    ("strike_position", "Çekiç Vuruş Noktası (Metalik <-> Oyuk):", -150, 200, -500, 800, "%", False),
    ("even_harmonics", "Çift/Tek Harmonik (Oyuk <-> Sıcak):", -200, 200, -1000, 1000, "%", False),
    ("treble_bell_body", "Tiz Çan / Kristal Gövde Kalınlığı:", -200, 300, -1500, 3000, "%", False),
    ("hammer_click", "88-Tuş Çekiç & Köprü Tokmağı:", -200, 350, -2500, 4000, "%", False),
    ("detune_width", "Uyumsuzluk & Koro Genişliği:", -150, 250, -1000, 2500, "%", False),
)

ACOUSTIC_ENV_SLIDERS: Tuple[AcousticSliderSpec, ...] = (
    ("attack_ms", "Atak Hızı (-Punch / +Yumuşak):", -100, 200, -500, 3000, "ms", False),
    ("sustain_decay", "Uzama Süresi (T60):", -90, 300, -200, 3000, "%", True),
    ("release_ms", "Bırakma Sönümü:", 10, 4000, 5, 30000, "ms", True),
    ("master_gain", "Genel Ses Seviyesi:", 0, 300, 0, 2500, "%", True),
)

ACOUSTIC_MECH_SLIDERS: Tuple[AcousticSliderSpec, ...] = (
    ("stereo_width", "↔️ Sahne Genişliği (Bas ↔ Tiz Açılımı):", 0, 100, 0, 150, "%", True),
    ("bass_mono_focus", "🔊 Alt Bas Merkez Odaklama (Sub-Focus):", 0, 100, 0, 100, "%", True),
    ("pan_curve_tilt", "🪑 Sahne Ekseni (Sol ↔ Sağ Koltuk):", -50, 50, -100, 100, "%", True),
    ("mech_stereo_link", "🔨 Mekanik & Pedal Stereo Takibi:", 0, 100, 0, 150, "%", True),
    ("mech_key_down", "Tuş Basma (Keybed & İtici):", 0, 300, -1000, 4000, "%", True),
    ("mech_key_up", "Tuş Bırakma (Backrail):", 0, 300, -1000, 4000, "%", True),
    ("mech_damper", "Damper Keçe Kapanışı:", 0, 300, -1000, 4000, "%", True),
    ("mech_pedal", "Sustain Pedal Mekanizması:", 0, 300, -1000, 4000, "%", True),
    ("mech_unacorda", "Una Corda Kaydırma Sesi:", 0, 300, -1000, 4000, "%", True),
    ("mech_sostenuto", "Sostenuto Mandal Sesi:", 0, 300, -1000, 4000, "%", True),
)

STEREO_REALTIME_KEYS: frozenset = frozenset(
    {"stereo_width", "stereo_perspective", "bass_mono_focus", "pan_curve_tilt", "mech_stereo_link"}
)

# (key, title, min_v, max_v, unit, scale)
FxSliderSpec = Tuple[str, str, int, int, str, float]
# (checkbox_list, slider_list)
FxSubBlockSpec = Tuple[Tuple[Tuple[str, str], ...], Tuple[FxSliderSpec, ...]]
# (group_title, sub_blocks)
FxGroupSpec = Tuple[str, Tuple[FxSubBlockSpec, ...]]

FX_RACK_GROUPS: Tuple[FxGroupSpec, ...] = (
    (
        "⚡ Spotify Pedalboard Master Efekt Zinciri (Fiziksel Piyano + SFZ Ortak)",
        (
            ((("fx_master_enable", "✅ Pedalboard Stüdyo Efekt Zincirini Aktif Et (Master Bypass)"),), ()),
        ),
    ),
    (
        "🎚️ 1. 6-Bant Parametrik Stüdyo EQ & Kesim Filtreleri",
        (
            (
                (("eq_enable", "Parametrik EQ Modülünü Aktif Et"),),
                (
                    ("eq_hpf_hz", "Alt Kesim (High-Pass Filter):", 15, 400, "Hz", 1.0),
                    ("eq_low_shelf_db", "Bas Rafı Kazancı (Low Shelf):", -180, 180, "dB", 10.0),
                    ("eq_low_shelf_hz", "Bas Rafı Frekansı:", 40, 350, "Hz", 1.0),
                    ("eq_low_mid_db", "Alt-Orta Gövde (Low-Mid Peak):", -180, 180, "dB", 10.0),
                    ("eq_low_mid_hz", "Alt-Orta Merkez Frekansı:", 150, 1000, "Hz", 1.0),
                    ("eq_high_mid_db", "Üst-Orta Netlik (High-Mid Peak):", -180, 180, "dB", 10.0),
                    ("eq_high_mid_hz", "Üst-Orta Merkez Frekansı:", 900, 6000, "Hz", 1.0),
                    ("eq_high_shelf_db", "Tiz Hava Rafı (High Shelf):", -180, 180, "dB", 10.0),
                    ("eq_high_shelf_hz", "Tiz Hava Frekansı:", 3000, 15000, "Hz", 1.0),
                    ("eq_lpf_hz", "Üst Kesim (Low-Pass Filter):", 2500, 20000, "Hz", 1.0),
                ),
            ),
        ),
    ),
    (
        "🗜️ 2. Stüdyo Kompresörü & Harmonik Tube Saturation",
        (
            (
                (("comp_enable", "Stüdyo Kompresörünü Aktif Et"),),
                (
                    ("comp_threshold_db", "Kompresör Eşiği (Threshold):", -55, 0, "dB", 1.0),
                    ("comp_ratio", "Sıkıştırma Oranı (Ratio):", 10, 150, ":1", 10.0),
                    ("comp_attack_ms", "Kompresör Atak Süresi:", 1, 200, "ms", 1.0),
                    ("comp_release_ms", "Kompresör Bırakma Süresi:", 20, 1000, "ms", 1.0),
                ),
            ),
            (
                (("drive_enable", "🔥 Paralel Harmonik Sıcaklık (Tube Overdrive) Aktif Et"),),
                (
                    ("drive_db", "Harmonik Sürüş Kazancı (Drive):", 0, 300, "dB", 10.0),
                    ("drive_mix", "Harmonik Sıcaklık Karışımı (Mix):", 0, 100, "%", 1.0),
                ),
            ),
        ),
    ),
    (
        "🌊 3. Stereo Chorus, Phaser & Eko (Delay)",
        (
            (
                (("chorus_enable", "Stereo Koro (Chorus) Modülünü Aktif Et"),),
                (
                    ("chorus_rate_hz", "Chorus Hızı (Rate):", 10, 600, "Hz", 100.0),
                    ("chorus_depth", "Chorus Derinliği (Depth):", 0, 100, "%", 1.0),
                    ("chorus_centre_delay_ms", "Chorus Merkez Gecikmesi:", 1, 25, "ms", 1.0),
                    ("chorus_feedback", "Chorus Geri Besleme (Feedback):", -80, 80, "%", 1.0),
                    ("chorus_mix", "Chorus Karışım Oranı (Mix):", 0, 100, "%", 1.0),
                ),
            ),
            (
                (("phaser_enable", "Stereo Phaser Modülünü Aktif Et"),),
                (
                    ("phaser_rate_hz", "Phaser Hızı (Rate):", 10, 600, "Hz", 100.0),
                    ("phaser_depth", "Phaser Derinliği (Depth):", 0, 100, "%", 1.0),
                    ("phaser_centre_hz", "Phaser Merkez Frekansı:", 200, 6000, "Hz", 1.0),
                    ("phaser_feedback", "Phaser Geri Besleme:", -80, 80, "%", 1.0),
                    ("phaser_mix", "Phaser Karışım Oranı (Mix):", 0, 100, "%", 1.0),
                ),
            ),
            (
                (("delay_enable", "Stereo Eko (Delay) Modülünü Aktif Et"),),
                (
                    ("delay_seconds_ms", "Eko Gecikme Süresi (Delay Time):", 20, 2000, "ms", 1.0),
                    ("delay_feedback", "Eko Tekrarlama (Feedback):", 0, 92, "%", 1.0),
                    ("delay_mix", "Eko Karışım Oranı (Wet Mix):", 0, 100, "%", 1.0),
                ),
            ),
        ),
    ),
    (
        "🏛️ 4. Pedalboard Akustik Salon Yankısı (Reverb)",
        (
            (
                (
                    ("reverb_enable", "Pedalboard Stüdyo Reverb Modülünü Aktif Et"),
                    ("reverb_freeze", "❄️ Sonsuz Yankı Dondurma (Freeze Mode)"),
                ),
                (
                    ("reverb_room_size", "Salon Büyüklüğü (Room Size):", 0, 100, "%", 1.0),
                    ("reverb_damping", "Yüksek Frekans Sönümleme (Damping):", 0, 100, "%", 1.0),
                    ("reverb_wet_level", "Yankı Seviyesi (Wet Level):", 0, 100, "%", 1.0),
                    ("reverb_dry_level", "Ham Ses Seviyesi (Dry Level):", 0, 100, "%", 1.0),
                    ("reverb_width", "Stereo Genişlik (Width):", 0, 100, "%", 1.0),
                ),
            ),
        ),
    ),
    (
        "🛡️ 5. Master Çıkış, Soft Clipper & Tuğla Duvar Limiter",
        (
            (
                (
                    ("clip_enable", "Yumuşak Tepe Kırpıcı (Soft Clipper) Aktif Et"),
                    ("limiter_enable", "Master Limiter Aktif Et"),
                ),
                (
                    ("fx_output_gain_db", "FX Çıkış Kazancı (Makeup Gain):", -240, 180, "dB", 10.0),
                    ("clip_threshold_db", "Soft Clipper Eşiği:", -150, 0, "dB", 10.0),
                    ("limiter_threshold_db", "Master Limiter Tavanı (Ceiling):", -180, 0, "dB", 10.0),
                    ("limiter_release_ms", "Master Limiter Bırakma Süresi:", 10, 500, "ms", 1.0),
                ),
            ),
        ),
    ),
)
