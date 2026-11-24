"""SettingsStore, ProfileRepository ve BackupService birim testleri."""

from __future__ import annotations

import os
import tempfile
import unittest
import zipfile

from src.storage.backup_service import export_user_data_archive, import_user_data_archive
from src.storage.profile_repository import (
    BUILTIN_FX_PRESETS,
    build_default_profile_repositories,
    sanitize_profile_name,
)
from src.storage.settings_store import SettingsStore


class TestStorageLayer(unittest.TestCase):
    def test_settings_store_roundtrip_and_merge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = SettingsStore(tmp)
            data = store.load()
            self.assertEqual(data["driver_mode"], "custom_synth")

            data["ui_scale_pct"] = 120
            data["pedals"]["sustain"]["cc"] = 64
            data["synth_acoustic_params"]["brightness"] = 88
            self.assertTrue(store.save(data))

            reloaded = store.load()
            self.assertEqual(reloaded["ui_scale_pct"], 120)
            self.assertEqual(reloaded["synth_acoustic_params"]["brightness"], 88)
            self.assertIn("sostenuto", reloaded["pedals"])

    def test_profile_repositories_crud_and_protection(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            repos = build_default_profile_repositories(tmp)
            sound_repo = repos["sound"]
            self.assertEqual(sound_repo.scan(), ["Varsayılan"])
            self.assertTrue(sound_repo.is_protected("Varsayılan"))
            self.assertFalse(sound_repo.save("Varsayılan", {"brightness": 90}))
            self.assertTrue(sound_repo.save("Koyu Jazz", {"brightness": 42}))
            self.assertIn("Koyu Jazz", sound_repo.scan())
            self.assertEqual(sound_repo.load("Koyu Jazz")["brightness"], 42)
            self.assertTrue(sound_repo.delete("Koyu Jazz"))
            self.assertNotIn("Koyu Jazz", sound_repo.scan())

            fx_repo = repos["fx"]
            self.assertTrue(fx_repo.is_protected("Konser Salonu (Concert Hall)"))
            self.assertFalse(fx_repo.delete("Konser Salonu (Concert Hall)"))
            self.assertEqual(
                fx_repo.load("Konser Salonu (Concert Hall)")["reverb_room_size"],
                BUILTIN_FX_PRESETS["Konser Salonu (Concert Hall)"]["reverb_room_size"],
            )

            scene_repo = repos["scene"]
            self.assertTrue(scene_repo.save("Konser", {"keyboard_profile": {"base_octave": 4}}))
            prof, extras = scene_repo.load("Konser")
            self.assertEqual(prof["base_octave"], 4)
            self.assertIsNotNone(extras)
            self.assertTrue(scene_repo.delete("Konser"))
            self.assertNotIn("Konser", scene_repo.scan())

    def test_sanitize_profile_name(self) -> None:
        self.assertEqual(sanitize_profile_name("  Koyu/Jazz:*123  "), "KoyuJazz123")
        self.assertEqual(sanitize_profile_name("Konser_2026 - A"), "Konser_2026 - A")

    def test_backup_archive_roundtrip_and_traversal_guard(self) -> None:
        with tempfile.TemporaryDirectory() as src_dir, tempfile.TemporaryDirectory() as dst_dir:
            store = SettingsStore(src_dir)
            settings = store.load()
            settings["ui_scale_pct"] = 115
            store.save(settings)

            repos = build_default_profile_repositories(src_dir)
            repos["sound"].save("TestSes", {"brightness": 61})

            zip_path = os.path.join(src_dir, "backup.zip")
            count = export_user_data_archive(src_dir, zip_path)
            self.assertGreaterEqual(count, 2)

            # Kötü niyetli path-traversal girdisi ekle
            with zipfile.ZipFile(zip_path, "a") as zf:
                zf.writestr("../evil.txt", "blocked")
                zf.writestr("disallowed_root/x.txt", "ignored")

            extracted = import_user_data_archive(dst_dir, zip_path)
            self.assertGreaterEqual(extracted, 2)
            self.assertFalse(os.path.exists(os.path.join(os.path.dirname(dst_dir), "evil.txt")))
            self.assertFalse(os.path.exists(os.path.join(dst_dir, "disallowed_root")))

            dst_store = SettingsStore(dst_dir)
            self.assertEqual(dst_store.load()["ui_scale_pct"], 115)


if __name__ == "__main__":
    unittest.main()
