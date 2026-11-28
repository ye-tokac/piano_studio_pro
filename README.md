# Piano Studio Pro

> **TR:** Linux ve Windows 11 için C++ stereo multi-sample ses motoruna, Pedalboard efekt zincirine, OpenSheetMusicDisplay notasyonuna ve Şelale (Waterfall) + Klasik eğitim modlarına sahip açık kaynaklı piyano stüdyosu ve eğitim uygulaması.
>
> **EN:** Open-source desktop piano studio and learning suite for Linux and Windows 11, featuring a C++ stereo multi-sample audio engine, Pedalboard FX rack, OpenSheetMusicDisplay notation, and Waterfall + Classical practice modes.

---

## Özellikler / Features

- **Stereo Multi-Sample Piyano Motoru / Audio Engine:** `ctypes` + C++ 4-nokta Hermite interpolasyonlu stereo sample motoru, gerçek pedal/tuş-bırakma (key-off) mekaniği ve Spotify `pedalboard` stüdyo FX zinciri (EQ, Kompresör, Reverb, Limiter).
- **Çoklu Ses Paketi Desteği / Dual Sample Packs:** **bitKlavier Grand PianoBar** ve **Accurate Salamander Grand Piano** (`.pspk`) paketleri arasında uygulama içinden anlık geçiş.
- **Klasik Eğitim & Dinamik Notasyon / Classical Practice & Notation:** PyQt6-WebEngine + OpenSheetMusicDisplay ile parmak numaralı MusicXML/MIDI takibi, beklemeli/akıcı modlar, A-B döngüsü, hız artırıcı (Speed Trainer) ve kulak eğitimi.
- **Şelale (Waterfall) Modu:** Synthesia benzeri düşen nota akışı, otomatik el eşliği ve performans karnesi.
- **MIDI & Klavye Desteği / Input & Calibration:** `python-rtmidi` donanım MIDI desteği, 5 kademeli MIDI velocity kalibrasyon eğrisi ve Linux (`evdev`) / Windows (`pynput`) PC klavyesi köprüsü.
- **Kayıt & Dışa Aktarım / Recording & Export:** SMF (`.mid`) kayıt/oynatma ve çevrimdışı WAV dışa aktarımı.

---

## Kurulum ve Çalıştırma / Installation & Running

### Gereksinimler / Requirements
- Python 3.10+
- Linux veya Windows 11
- İnternet bağlantısı (ilk çalıştırmada `uv` ve Python bağımlılıklarını otomatik kurmak için)

### Başlatma / Launch
```bash
git clone https://github.com/<KULLANICI_ADINIZ>/piano_studio_pro.git
cd piano_studio_pro
python3 piano_studio_pro.py
```

İlk çalıştırmada [`src/bootstrap.py`](src/bootstrap.py) otomatik olarak `uv` paket yöneticisini ve `.venv` sanal ortamını kurup tüm bağımlılıkları (`PyQt6`, `PyQt6-WebEngine`, `sounddevice`, `pedalboard`, `music21`, `python-rtmidi`, vb.) yükleyecektir.

---

## Ses Paketleri Kurulumu / Audio Sample Packs (Önemli / Important)

Büyük ikili dosyaları depodan uzak tutmak için piyano ses paketleri (`.pspk`) **GitHub Releases** sayfasında paylaşılmaktadır.

1. Bu deponun sağ tarafındaki **Releases** bölümüne gidin.
2. Aşağıdaki `.pspk` ses paketlerini indirip proje içindeki `data/` klasörüne kopyalayın:
   - `data/piano_multisample_pack.pspk` — **bitKlavier Grand PianoBar** (Varsayılan / Default)
   - `data/accurate_salamander.pspk` — **Accurate Salamander Grand Piano** (Alternatif / Alternative)
3. Uygulamayı başlattıktan sonra **Ses Motoru & Efekt Stüdyosu** sekmesindeki ses paketi listesinden dilediğiniz paketi seçebilirsiniz.

> **EN:** Download `piano_multisample_pack.pspk` (bitKlavier Grand PianoBar) and `accurate_salamander.pspk` (Accurate Salamander Grand Piano) from the **Releases** page and place both files into the `data/` directory before launching.

---

## Geliştirme ve Testler / Development & Tests

```bash
# Mimari kuralları, DAG sınırlarını, ses ve arayüz testlerini çalıştırın:
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -v

# INTERFACES.md sözleşme senkronizasyonunu kontrol edin:
.venv/bin/python tools/generate_interfaces_doc.py --check
```

Proje mimarisi ve katman sınırları hakkında ayrıntılı bilgi için [`AGENTS.md`](AGENTS.md) ve [`INTERFACES.md`](INTERFACES.md) dosyalarına bakabilirsiniz.

---

## Lisans ve Atıflar / License & Attributions

- **Kaynak Kod / Source Code:** [GNU Affero General Public License v3.0 (AGPL-3.0)](LICENSE)
- **bitKlavier Grand PianoBar:** CC BY 4.0
- **Salamander Grand Piano:** Alexander Holm — CC BY 3.0
