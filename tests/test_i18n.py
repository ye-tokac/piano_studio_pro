"""Unit tests for the multi-language (i18n) manager and language setting persistence."""

from __future__ import annotations

import json
import pathlib
import tempfile
import unittest

from src.storage.settings_store import SettingsStore
from src.utils.i18n import DEFAULT_LANGUAGE, I18nManager


class TestI18nManager(unittest.TestCase):
    """Tests I18nManager translation resolution, fallback, formatting, and subscription."""

    def test_default_locales_load_and_switch(self) -> None:
        mgr = I18nManager()
        self.assertEqual(mgr.get_language(), DEFAULT_LANGUAGE)
        self.assertIn("tr", mgr.available_languages())
        self.assertIn("en", mgr.available_languages())

        en_title = mgr.t("app.title")
        self.assertIn("Studio", en_title)

        self.assertEqual(mgr.set_language("tr"), "tr")
        tr_title = mgr.t("app.title")
        self.assertIn("Stüdyo", tr_title)
        self.assertNotEqual(en_title, tr_title)

    def test_invalid_language_falls_back_to_default(self) -> None:
        mgr = I18nManager()
        mgr.set_language("en")
        self.assertEqual(mgr.set_language("fr"), DEFAULT_LANGUAGE)
        self.assertEqual(mgr.get_language(), DEFAULT_LANGUAGE)

    def test_fallback_chain_and_formatting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            locales = pathlib.Path(tmp)
            (locales / "tr.json").write_text(
                json.dumps(
                    {
                        "greet": "Merhaba {name}",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (locales / "en.json").write_text(
                json.dumps(
                    {
                        "greet": "Hello {name}",
                        "only_en": "Only English",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            mgr = I18nManager(locales_dir=locales)
            mgr.set_language("tr")
            self.assertEqual(mgr.t("greet", name="Piano"), "Merhaba Piano")
            self.assertEqual(mgr.t("only_en"), "Only English")
            self.assertEqual(mgr.t("missing.key"), "missing.key")
            self.assertEqual(mgr.t("greet", wrong_param="X"), "Merhaba {name}")

    def test_language_change_listeners(self) -> None:
        mgr = I18nManager()
        events: list[str] = []

        def on_change(lang: str) -> None:
            events.append(lang)

        mgr.subscribe(on_change)
        mgr.set_language("en")
        self.assertEqual(events, [])

        mgr.set_language("tr")
        self.assertEqual(events, ["tr"])

        mgr.unsubscribe(on_change)
        mgr.set_language("en")
        self.assertEqual(events, ["tr"])

    def test_settings_store_persists_language(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = SettingsStore(config_dir=tmp)
            loaded = store.load()
            self.assertEqual(loaded["language"], DEFAULT_LANGUAGE)

            loaded["language"] = "en"
            self.assertTrue(store.save(loaded))

            reloaded = store.load()
            self.assertEqual(reloaded["language"], "en")

    def test_tr_and_en_catalogs_have_identical_keys(self) -> None:
        mgr = I18nManager()
        tr_keys = set(mgr._catalogs["tr"].keys())
        en_keys = set(mgr._catalogs["en"].keys())
        self.assertEqual(tr_keys, en_keys)
        self.assertGreater(len(tr_keys), 100)


if __name__ == "__main__":
    unittest.main()
