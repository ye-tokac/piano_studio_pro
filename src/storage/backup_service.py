"""Kullanıcı verilerini ZIP arşivi olarak dışa ve içe aktarma servisi."""

from __future__ import annotations

import os
import zipfile

BACKUP_SUBDIRS: tuple[str, ...] = (
    "profiles",
    "calibration_profiles",
    "sound_profiles",
    "fx_profiles",
    "recordings",
    "pieces",
    "scenes",
)

ALLOWED_IMPORT_ROOTS: frozenset[str] = frozenset(("global_settings.json", *BACKUP_SUBDIRS))


def export_user_data_archive(config_dir: str, out_zip_path: str) -> int:
    """Kullanıcı yapılandırmasını ve veri klasörlerini ZIP dosyasına arşivler."""
    written = 0
    with zipfile.ZipFile(out_zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        settings_file = os.path.join(config_dir, "global_settings.json")
        if os.path.exists(settings_file):
            zf.write(settings_file, arcname="global_settings.json")
            written += 1
        for sub in BACKUP_SUBDIRS:
            sub_path = os.path.join(config_dir, sub)
            if not os.path.isdir(sub_path):
                continue
            for root, _, files in os.walk(sub_path):
                for filename in files:
                    full_path = os.path.join(root, filename)
                    rel_path = os.path.relpath(full_path, config_dir)
                    zf.write(full_path, arcname=rel_path)
                    written += 1
    return written


def import_user_data_archive(config_dir: str, in_zip_path: str) -> int:
    """ZIP arşivindeki izinli kökleri yol kaçışına karşı doğrulayarak geri yükler."""
    extracted = 0
    os.makedirs(config_dir, exist_ok=True)
    with zipfile.ZipFile(in_zip_path, "r") as zf:
        for member in zf.namelist():
            norm_member = os.path.normpath(member)
            if norm_member.startswith("..") or os.path.isabs(norm_member):
                continue
            top_part = norm_member.replace("\\", "/").split("/")[0]
            if top_part in ALLOWED_IMPORT_ROOTS:
                zf.extract(member, config_dir)
                extracted += 1
    return extracted
