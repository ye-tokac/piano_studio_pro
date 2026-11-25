"""Multi-Sample piyano ayarları ve Pedalboard FX rafı için bildirimsel (declarative) arayüz tanımları."""

from typing import Tuple

# (key, title, min_v, max_v, unit)
SamplerSliderSpec = Tuple[str, str, int, int, str]

SAMPLER_SLIDERS: Tuple[SamplerSliderSpec, ...] = (
    ("master_gain", "Genel Ses Seviyesi:", 0, 200, "%"),
    ("brightness", "Ton Parlaklığı (Yumuşak ↔ Açık):", 10, 100, "%"),
    ("sustain_decay", "Doğal Uzama Süresi (T60):", 20, 100, "%"),
    ("release_ms", "Damper Bırakma Sönümü:", 20, 2000, "ms"),
    ("stereo_width", "Stereo Sahne Genişliği (M/S):", 0, 150, "%"),
    ("mech_pedal", "Pedal Mekanizması (Gerçek Kayıt):", 0, 200, "%"),
    ("mech_release", "Tuş Bırakma / Hammer Release:", 0, 200, "%"),
)

# (key, title, min_v, max_v, unit, scale)
FxSliderSpec = Tuple[str, str, int, int, str, float]
# (checkbox_list, slider_list)
FxSubBlockSpec = Tuple[Tuple[Tuple[str, str], ...], Tuple[FxSliderSpec, ...]]
# (group_title, sub_blocks)
FxGroupSpec = Tuple[str, Tuple[FxSubBlockSpec, ...]]

FX_RACK_GROUPS: Tuple[FxGroupSpec, ...] = (
    (
        "⚡ Spotify Pedalboard Master Efekt Zinciri (Multi-Sample + SFZ Ortak)",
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
