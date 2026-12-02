# Piano Studio Pro

Open-source desktop piano studio and learning suite for **Linux** and **Windows 11**, featuring a C++ stereo multi-sample audio engine, Pedalboard FX rack, OpenSheetMusicDisplay notation, and Waterfall + Classical practice modes.

---

## Features

- **Stereo Multi-Sample Audio Engine:** `ctypes` + C++ 4-point Hermite-interpolated stereo sample engine (with automatic NumPy fallback when no C++ compiler is installed), realistic damper/sustain and key-release mechanics, and a Spotify `pedalboard` studio FX rack (EQ, Compressor, Drive, Chorus, Delay, Reverb, Limiter).
- **Dual Sample Pack Support:** Instant in-app switching between **bitKlavier Grand PianoBar** and **Accurate Salamander Grand Piano** (`.pspk`) packs.
- **Classical Practice & Dynamic Notation:** `PyQt6-WebEngine` + OpenSheetMusicDisplay sheet music viewer with fingerings, MusicXML/MIDI tracking, step-by-step waiting & flowing modes, A-B loop, Speed Trainer, and ear training.
- **Waterfall Mode:** Synthesia-style falling-note practice with auto-hand accompaniment and performance scoring.
- **MIDI & PC Keyboard Support:** Hardware MIDI I/O via `python-rtmidi`, 5-point MIDI velocity calibration curve, and cross-platform PC keyboard bridge (`evdev` on Linux, `pynput` on Windows).
- **Recording & Export:** Standard MIDI File (`.mid`) recording/playback and offline WAV rendering.
- **Live Multilingual UI:** Instant switching between **English** (default) and **Turkish**.

---

## Installation & Running

### Requirements
- Python 3.10+
- Linux or Windows 11
- Internet connection on first launch (to automatically bootstrap `uv` and Python dependencies, and to load OpenSheetMusicDisplay if not cached locally)
- Optional: `g++` or `clang++` for compiling the native C++ DSP kernel (falls back automatically to NumPy if unavailable)

### Quick Start
```bash
git clone https://github.com/ye-tokac/piano_studio_pro.git
cd piano_studio_pro
python3 piano_studio_pro.py
```

On first launch, [`src/bootstrap.py`](src/bootstrap.py) automatically installs `uv`, creates `.venv`, and installs all required runtime dependencies (`PyQt6`, `PyQt6-WebEngine`, `sounddevice`, `soundfile`, `numpy`, `mido`, `music21`, `pedalboard`, `python-rtmidi`, etc.). When a C++ compiler is available, [`src/audio/sampler/cpp_sampler_kernel.py`](src/audio/sampler/cpp_sampler_kernel.py) compiles the native DSP kernel automatically at startup.

---

## Audio Sample Packs (`.pspk`)

To keep large binary sample packs out of Git, `.pspk` packs are distributed separately:

### Option 1: Download from GitHub Releases
1. Open the **Releases** section of this repository.
2. Download the sample packs and place them in the `data/` directory:
   - `data/bitklavier_grand.pspk` — **The bitKlavier Grand (Steinway D)** (Default)
   - `data/accurate_salamander.pspk` — **Accurate-Salamander Grand Piano V6.2e (Yamaha C5)** (Alternative)
3. Launch the app and choose your preferred pack in the **Sound Engine & FX Studio** tab.

### Option 2: Build Locally
- **The bitKlavier Grand** (downloads from Archive.org and builds `data/bitklavier_grand.pspk`):
```bash
.venv/bin/python tools/fetch_bitklavier.py --build
```
- **Accurate-Salamander Grand Piano** (builds `data/accurate_salamander.pspk` from a local SFZ folder):
```bash
.venv/bin/python tools/build_sample_pack.py \
  --source /path/to/AccurateSalamanderGrandPianoV6.2e \
  --out data/accurate_salamander.pspk \
  --name "Accurate-Salamander Grand Piano V6.2e (Yamaha C5)" \
  --license "CC BY 3.0" \
  --attribution "Accurate-Salamander Grand Piano V6.2e (Yamaha C5) — Alexander Holm, Chisato Yamauchi & Koji Narikawa (CC BY 3.0)"
```

---

## Architecture & Testing

The codebase follows a strict unidirectional layered architecture (DAG), documented in [`INTERFACES.md`](INTERFACES.md).

```bash
# Run unit, architectural boundary, DAG, audio, and headless Qt wiring tests:
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v

# Verify INTERFACES.md is in sync with the codebase:
.venv/bin/python tools/generate_interfaces_doc.py --check
```

---

## License & Attributions

- **Source Code:** [GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE)
- **The bitKlavier Grand (Steinway D):** Dan Trueman & Princeton University — CC BY 4.0
- **Accurate-Salamander Grand Piano V6.2e (Yamaha C5):** Alexander Holm, Chisato Yamauchi & Koji Narikawa — CC BY 3.0
