#!/usr/bin/env python3
"""Archive.org üzerinden The bitKlavier Grand örneklerini seçici ve çoklu-bağlantıyla hızlı indiren araç.

Özellikler:
- Archive.org Metadata API ile dosya listesini sorgular.
- Tekil WAV dosyaları listeleniyorsa 16 velocity katmanının tamamı yerine yalnızca seçilen
  N katmanı (varsayılan 4: v3, v7, v11, v15) indirerek indirme boyutunu ~%75 azaltır.
- İsteğe bağlı `--include-mech` ile gerçek pedal ve tuş bırakma (hammer release) mekaniklerini indirir.
- Sistemde `aria2c` varsa 8 paralel bağlantı ile (`-x 8 -s 8 -c`), yoksa Python
  `ThreadPoolExecutor` + HTTP Range (yarım kalandan devam / resume) ile hızlandırır.
- `--build` verildiğinde indirme biter bitmez doğrudan `data/piano_multisample_pack.pspk` üretir.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from typing import Any, Optional

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from tools.build_sample_pack import (  # noqa: E402
    AUDIO_EXTS,
    DEFAULT_OUT_PATH,
    MIDI_VEL_RE,
    NOTE_VEL_RE,
    SKIP_MECH_TOKENS,
    build_sample_pack,
)

ARCHIVE_SEARCH_URL = (
    "https://archive.org/advancedsearch.php"
    "?q=title%3A%28bitKlavier+Grand%29&fl[]=identifier&fl[]=title&rows=30&output=json"
)
ARCHIVE_META_URL = "https://archive.org/metadata/{identifier}"
ARCHIVE_DL_URL = "https://archive.org/download/{identifier}/{filepath}"

USER_AGENT = "PianoStudioPro-SampleFetcher/1.0 (+https://archive.org)"


def extract_archive_identifier(item_or_url: str) -> str:
    """Archive.org URL'sinden veya ham identifier'dan kimliği ayıklar."""
    s = item_or_url.strip().rstrip("/")
    m = re.search(r"archive\.org/(?:details|download|metadata)/([^/?#]+)", s)
    return m.group(1) if m else s


def http_get_json(url: str, timeout: float = 30.0) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def search_bitklavier_items() -> list[dict[str, str]]:
    """Archive.org üzerinde mevcut bitKlavier Grand koleksiyonlarını listeler."""
    data = http_get_json(ARCHIVE_SEARCH_URL)
    docs = data.get("response", {}).get("docs", [])
    return [
        {"identifier": str(d.get("identifier", "")), "title": str(d.get("title", ""))}
        for d in docs
        if d.get("identifier")
    ]


def fetch_archive_file_list(identifier: str) -> list[dict[str, Any]]:
    """Bir Archive.org öğesindeki dosya listesini ve boyutlarını döner."""
    meta = http_get_json(ARCHIVE_META_URL.format(identifier=urllib.parse.quote(identifier)))
    files = meta.get("files", [])
    result: list[dict[str, Any]] = []
    for f in files:
        name = str(f.get("name", ""))
        if not name:
            continue
        size = int(f.get("size", 0) or 0)
        result.append({"name": name, "size": size, "format": str(f.get("format", ""))})
    return result


def _parse_vel_rank(filename: str) -> Optional[int]:
    stem = os.path.splitext(os.path.basename(filename))[0]
    m = NOTE_VEL_RE.search(stem)
    if m:
        return int(m.group(3))
    m2 = MIDI_VEL_RE.search(stem)
    if m2:
        return int(m2.group(2))
    return None


def filter_archive_files(
    files: list[dict[str, Any]],
    num_layers: int = 4,
    include_mech: bool = False,
    path_filter: str = "",
) -> tuple[list[dict[str, Any]], str]:
    """İndirilecek dosyaları seçer: tekil WAV'lar varsa seçici velocity, yoksa arşiv dosyası."""
    pf_low = path_filter.lower().strip()
    scoped = [f for f in files if (not pf_low or pf_low in f["name"].lower())]

    audio_files = [f for f in scoped if f["name"].lower().endswith(AUDIO_EXTS)]
    note_files: list[tuple[dict[str, Any], int]] = []
    mech_files: list[dict[str, Any]] = []

    for f in audio_files:
        stem = os.path.splitext(os.path.basename(f["name"]))[0].lower()
        if any(tok in stem for tok in SKIP_MECH_TOKENS):
            if include_mech:
                mech_files.append(f)
            continue
        rank = _parse_vel_rank(f["name"])
        if rank is not None:
            note_files.append((f, rank))

    if note_files:
        ranks = sorted({r for _, r in note_files})
        if len(ranks) <= num_layers:
            chosen_ranks = set(ranks)
        else:
            step = (len(ranks) - 1) / float(max(1, num_layers - 1))
            chosen_ranks = {ranks[int(round(i * step))] for i in range(num_layers)}
        selected = [f for f, r in note_files if r in chosen_ranks]
        selected.extend(mech_files)
        return selected, f"selective_audio (katmanlar: {sorted(chosen_ranks)})"

    # Tekil WAV yoksa (yalnızca .zip / .tar.gz / .7z paketlenmişse) en uygun arşivi seç
    archives = [
        f for f in scoped
        if f["name"].lower().endswith((".zip", ".tar", ".tar.gz", ".tgz", ".7z"))
    ]
    if archives:
        # 44.1k / 16bit olanı varsa önceliklendir
        preferred = [a for a in archives if ("44" in a["name"] or "16" in a["name"])]
        chosen = preferred[0] if preferred else min(archives, key=lambda x: x["size"] or 10**15)
        return [chosen], "archive_bundle"

    return [], "empty"


def _download_one_python(url: str, dest_path: str, expected_size: int = 0) -> tuple[str, int]:
    """HTTP Range (resume) destekli tekil dosya indirici."""
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    existing = os.path.getsize(dest_path) if os.path.isfile(dest_path) else 0
    if expected_size > 0 and existing == expected_size:
        return dest_path, existing

    headers = {"User-Agent": USER_AGENT}
    mode = "wb"
    if existing > 0 and (expected_size == 0 or existing < expected_size):
        headers["Range"] = f"bytes={existing}-"
        mode = "ab"

    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60.0) as resp:
        if resp.status == 200 and mode == "ab":
            mode = "wb"
            existing = 0
        written = existing
        with open(dest_path, mode) as out_f:
            while True:
                chunk = resp.read(256 * 1024)
                if not chunk:
                    break
                out_f.write(chunk)
                written += len(chunk)
    return dest_path, written


def download_files_fast(
    identifier: str,
    files: list[dict[str, Any]],
    dest_dir: str,
    workers: int = 8,
    prefer_aria2: bool = True,
) -> list[str]:
    """aria2c (varsa) veya çoklu-thread Python HTTP Range indiricisi ile dosyaları çeker."""
    os.makedirs(dest_dir, exist_ok=True)
    aria2 = shutil.which("aria2c") if prefer_aria2 else None
    urls_and_paths: list[tuple[str, str, int]] = []
    for f in files:
        rel = f["name"].lstrip("/")
        url = ARCHIVE_DL_URL.format(
            identifier=urllib.parse.quote(identifier),
            filepath=urllib.parse.quote(rel, safe="/"),
        )
        local_path = os.path.join(dest_dir, rel)
        urls_and_paths.append((url, local_path, int(f.get("size", 0))))

    if aria2:
        list_file = os.path.join(dest_dir, "_aria2_input.txt")
        with open(list_file, "w", encoding="utf-8") as handle:
            for url, local_path, _ in urls_and_paths:
                rel_out = os.path.relpath(local_path, dest_dir)
                handle.write(f"{url}\n  out={rel_out}\n")
        cmd = [
            aria2,
            "--input-file", list_file,
            "--dir", dest_dir,
            "--async-dns=false",
            "--continue=true",
            "--auto-file-renaming=false",
            "--max-connection-per-server=8",
            "--split=8",
            "--min-split-size=1M",
            f"--max-concurrent-downloads={max(2, min(8, workers))}",
            "--summary-interval=5",
        ]
        print(f"[ARIA2C] {len(urls_and_paths)} dosya 8 paralel bağlantı ile indiriliyor...")
        subprocess.run(cmd, check=True)
        if os.path.exists(list_file):
            os.remove(list_file)
        return [lp for _, lp, _ in urls_and_paths]

    print(f"[HTTP] {len(urls_and_paths)} dosya {workers} paralel iş parçacığı ile indiriliyor...")
    completed: list[str] = []
    total = len(urls_and_paths)
    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        futs = {
            pool.submit(_download_one_python, url, lp, sz): lp
            for url, lp, sz in urls_and_paths
        }
        for idx, fut in enumerate(as_completed(futs), start=1):
            lp, written = fut.result()
            completed.append(lp)
            if idx % 10 == 0 or idx == total:
                print(f"  [{idx}/{total}] {os.path.basename(lp)} ({written / 1024:.0f} KB)")
    return completed


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Archive.org The bitKlavier Grand hızlı seçici indirici")
    parser.add_argument("--search", action="store_true", help="Archive.org'daki bitKlavier Grand paketlerini listele")
    parser.add_argument("--item", default="", help="Archive.org item kimliği veya URL'si")
    parser.add_argument("--filter", default="", help="Yol/mikrofon filtresi (ör. '44.1' veya 'PianoBar')")
    parser.add_argument("--layers", type=int, default=4, help="Seçilecek velocity katman sayısı (varsayılan: 4)")
    parser.add_argument("--include-mech", action="store_true", help="Gerçek pedal ve release mekaniklerini de indir")
    parser.add_argument("--dest", default=os.path.join(BASE_DIR, "data", "raw_bitklavier"), help="İndirme klasörü")
    parser.add_argument("--workers", type=int, default=8, help="Paralel bağlantı/thread sayısı (varsayılan: 8)")
    parser.add_argument("--dry-run", action="store_true", help="İndirmeden önce seçilen dosyaları ve boyutu göster")
    parser.add_argument("--build", action="store_true", help="İndirme bitince doğrudan .pspk paketini derle")
    parser.add_argument("--out", default=DEFAULT_OUT_PATH, help=f"Derlenecek .pspk yolu (varsayılan: {DEFAULT_OUT_PATH})")
    parser.add_argument("--codec", choices=["vorbis", "flac"], default="vorbis", help="Ses kodeği (varsayılan: vorbis)")
    parser.add_argument("--vorbis-quality", type=float, default=0.9, help="Vorbis kalite seviyesi 0.0..1.0 (varsayılan: 0.9)")
    args = parser.parse_args(argv)

    if args.search:
        items = search_bitklavier_items()
        if not items:
            print("Sonuç bulunamadı.")
            return 1
        print("Archive.org bitKlavier Grand öğeleri:")
        for it in items:
            print(f"  - {it['identifier']}  |  {it['title']}")
        return 0

    if not args.item:
        parser.error("Lütfen `--search` ile mevcut öğeleri listeleyin veya `--item <id_veya_url>` verin.")

    ident = extract_archive_identifier(args.item)
    print(f"[Archive.org] Metadata sorgulanıyor: {ident}")
    all_files = fetch_archive_file_list(ident)
    selected, mode = filter_archive_files(
        all_files,
        num_layers=max(1, args.layers),
        include_mech=args.include_mech,
        path_filter=args.filter,
    )
    if not selected:
        print("Eşleşen ses veya arşiv dosyası bulunamadı. `--filter` değerini kontrol edin.")
        return 1

    total_mb = sum(int(f.get("size", 0)) for f in selected) / (1024.0 * 1024.0)
    print(f"[Seçim] Mod: {mode} | Dosya: {len(selected)} | Tahmini Boyut: {total_mb:.1f} MB")
    if args.dry_run:
        for f in selected[:25]:
            print(f"  - {f['name']} ({int(f.get('size', 0)) / 1024:.0f} KB)")
        if len(selected) > 25:
            print(f"  ... (+{len(selected) - 25} dosya)")
        return 0

    download_files_fast(ident, selected, args.dest, workers=args.workers)

    if args.build and mode.startswith("selective_audio"):
        build_sample_pack(
            source_dir=args.dest,
            out_path=args.out,
            num_layers=max(1, args.layers),
            codec=args.codec,
            vorbis_quality=args.vorbis_quality,
        )
    elif args.build:
        print(
            "[Bilgi] İndirilen dosya bir sıkıştırılmış arşiv. Açtıktan sonra şu komutla derleyin:\n"
            f"  .venv/bin/python tools/build_sample_pack.py --source <acilan_klasor> --out {args.out}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
