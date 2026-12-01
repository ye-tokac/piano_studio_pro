"""Declarative UI specifications for Multi-Sample piano settings and the Pedalboard FX rack."""

from typing import Tuple

# (key, title, min_v, max_v, unit)
SamplerSliderSpec = Tuple[str, str, int, int, str]

SAMPLER_SLIDERS: Tuple[SamplerSliderSpec, ...] = (
    ("master_gain", "Master Volume:", 0, 200, "%"),
    ("brightness", "Tone Brightness (Mellow ↔ Bright):", 10, 100, "%"),
    ("sustain_decay", "Natural Sustain Decay (T60):", 20, 100, "%"),
    ("release_ms", "Damper Release Decay:", 20, 2000, "ms"),
    ("stereo_width", "Stereo Stage Width (M/S):", 0, 150, "%"),
    ("mech_pedal", "Pedal Mechanics (Real Sample):", 0, 200, "%"),
    ("mech_release", "Key Release / Hammer Release:", 0, 200, "%"),
)

# (key, title, min_v, max_v, unit, scale)
FxSliderSpec = Tuple[str, str, int, int, str, float]
# (checkbox_list, slider_list)
FxSubBlockSpec = Tuple[Tuple[Tuple[str, str], ...], Tuple[FxSliderSpec, ...]]
# (group_title, sub_blocks)
FxGroupSpec = Tuple[str, Tuple[FxSubBlockSpec, ...]]

FX_RACK_GROUPS: Tuple[FxGroupSpec, ...] = (
    (
        "⚡ Spotify Pedalboard Master FX Chain (Multi-Sample + SFZ Shared)",
        (
            ((("fx_master_enable", "✅ Enable Pedalboard Studio FX Chain (Master Bypass)"),), ()),
        ),
    ),
    (
        "🎚️ 1. 6-Band Parametric Studio EQ & Cut Filters",
        (
            (
                (("eq_enable", "Enable Parametric EQ Module"),),
                (
                    ("eq_hpf_hz", "High-Pass Filter (Low Cut):", 15, 400, "Hz", 1.0),
                    ("eq_low_shelf_db", "Low Shelf Gain:", -180, 180, "dB", 10.0),
                    ("eq_low_shelf_hz", "Low Shelf Frequency:", 40, 350, "Hz", 1.0),
                    ("eq_low_mid_db", "Low-Mid Body (Peak):", -180, 180, "dB", 10.0),
                    ("eq_low_mid_hz", "Low-Mid Center Frequency:", 150, 1000, "Hz", 1.0),
                    ("eq_high_mid_db", "High-Mid Clarity (Peak):", -180, 180, "dB", 10.0),
                    ("eq_high_mid_hz", "High-Mid Center Frequency:", 900, 6000, "Hz", 1.0),
                    ("eq_high_shelf_db", "High Shelf Air:", -180, 180, "dB", 10.0),
                    ("eq_high_shelf_hz", "High Shelf Frequency:", 3000, 15000, "Hz", 1.0),
                    ("eq_lpf_hz", "Low-Pass Filter (High Cut):", 2500, 20000, "Hz", 1.0),
                ),
            ),
        ),
    ),
    (
        "🗜️ 2. Studio Compressor & Harmonic Tube Saturation",
        (
            (
                (("comp_enable", "Enable Studio Compressor"),),
                (
                    ("comp_threshold_db", "Compressor Threshold:", -55, 0, "dB", 1.0),
                    ("comp_ratio", "Compression Ratio:", 10, 150, ":1", 10.0),
                    ("comp_attack_ms", "Compressor Attack Time:", 1, 200, "ms", 1.0),
                    ("comp_release_ms", "Compressor Release Time:", 20, 1000, "ms", 1.0),
                ),
            ),
            (
                (("drive_enable", "🔥 Enable Parallel Harmonic Warmth (Tube Overdrive)"),),
                (
                    ("drive_db", "Harmonic Drive Gain:", 0, 300, "dB", 10.0),
                    ("drive_mix", "Harmonic Warmth Mix:", 0, 100, "%", 1.0),
                ),
            ),
        ),
    ),
    (
        "🌊 3. Stereo Chorus, Phaser & Delay",
        (
            (
                (("chorus_enable", "Enable Stereo Chorus Module"),),
                (
                    ("chorus_rate_hz", "Chorus Rate:", 10, 600, "Hz", 100.0),
                    ("chorus_depth", "Chorus Depth:", 0, 100, "%", 1.0),
                    ("chorus_centre_delay_ms", "Chorus Center Delay:", 1, 25, "ms", 1.0),
                    ("chorus_feedback", "Chorus Feedback:", -80, 80, "%", 1.0),
                    ("chorus_mix", "Chorus Mix:", 0, 100, "%", 1.0),
                ),
            ),
            (
                (("phaser_enable", "Enable Stereo Phaser Module"),),
                (
                    ("phaser_rate_hz", "Phaser Rate:", 10, 600, "Hz", 100.0),
                    ("phaser_depth", "Phaser Depth:", 0, 100, "%", 1.0),
                    ("phaser_centre_hz", "Phaser Center Frequency:", 200, 6000, "Hz", 1.0),
                    ("phaser_feedback", "Phaser Feedback:", -80, 80, "%", 1.0),
                    ("phaser_mix", "Phaser Mix:", 0, 100, "%", 1.0),
                ),
            ),
            (
                (("delay_enable", "Enable Stereo Delay Module"),),
                (
                    ("delay_seconds_ms", "Delay Time:", 20, 2000, "ms", 1.0),
                    ("delay_feedback", "Delay Feedback:", 0, 92, "%", 1.0),
                    ("delay_mix", "Delay Wet Mix:", 0, 100, "%", 1.0),
                ),
            ),
        ),
    ),
    (
        "🏛️ 4. Pedalboard Acoustic Hall Reverb",
        (
            (
                (
                    ("reverb_enable", "Enable Pedalboard Studio Reverb Module"),
                    ("reverb_freeze", "❄️ Infinite Reverb Freeze Mode"),
                ),
                (
                    ("reverb_room_size", "Room Size:", 0, 100, "%", 1.0),
                    ("reverb_damping", "High-Frequency Damping:", 0, 100, "%", 1.0),
                    ("reverb_wet_level", "Wet Level:", 0, 100, "%", 1.0),
                    ("reverb_dry_level", "Dry Level:", 0, 100, "%", 1.0),
                    ("reverb_width", "Stereo Width:", 0, 100, "%", 1.0),
                ),
            ),
        ),
    ),
    (
        "🛡️ 5. Master Output, Soft Clipper & Brickwall Limiter",
        (
            (
                (
                    ("clip_enable", "Enable Soft Clipper"),
                    ("limiter_enable", "Enable Master Limiter"),
                ),
                (
                    ("fx_output_gain_db", "FX Output Gain (Makeup):", -240, 180, "dB", 10.0),
                    ("clip_threshold_db", "Soft Clipper Threshold:", -150, 0, "dB", 10.0),
                    ("limiter_threshold_db", "Master Limiter Ceiling:", -180, 0, "dB", 10.0),
                    ("limiter_release_ms", "Master Limiter Release Time:", 10, 500, "ms", 1.0),
                ),
            ),
        ),
    ),
)
