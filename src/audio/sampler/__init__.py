"""Embedded C++ Stereo Multi-Sample Piano Engine package."""

from src.audio.sampler.cpp_sampler_kernel import get_native_samplerate, get_or_compile_sampler_cpp
from src.audio.sampler.driver import MultiSamplePianoDriver
from src.audio.sampler.sample_pack import (
    DEFAULT_PACK_FILENAME,
    MultiSampleBank,
    SampleClip,
    find_default_sample_pack,
)

__all__ = [
    "DEFAULT_PACK_FILENAME",
    "MultiSampleBank",
    "MultiSamplePianoDriver",
    "SampleClip",
    "find_default_sample_pack",
    "get_native_samplerate",
    "get_or_compile_sampler_cpp",
]
