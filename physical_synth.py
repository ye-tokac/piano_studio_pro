"""Fiziksel Piyano Sentezleyici cephe (re-export facade) modülü.

Uygulamadaki gerçek modüler fiziksel motoru (`src/audio/synth/` + Piano162 V2 +
Pedalboard Master Rack + C++/Faust DSP) tek noktadan dışa aktarır.
"""

from src.audio.cpp_dsp import get_native_samplerate
from src.audio.pedalboard_rack import PedalboardMasterRack
from src.audio.synth.driver import CustomSynthAudioDriver
from src.utils.constants import DEFAULT_ACOUSTIC_PARAMS, DEFAULT_PEDALBOARD_FX_PARAMS

__all__ = [
    "CustomSynthAudioDriver",
    "PedalboardMasterRack",
    "DEFAULT_ACOUSTIC_PARAMS",
    "DEFAULT_PEDALBOARD_FX_PARAMS",
    "get_native_samplerate",
]
