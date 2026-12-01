"""PyQt6-independent application-wide internationalization (i18n) manager."""

from __future__ import annotations

import json
import pathlib
from typing import Any, Callable

DEFAULT_LANGUAGE: str = "tr"
SUPPORTED_LANGUAGES: dict[str, str] = {
    "tr": "Türkçe",
    "en": "English",
}
LOCALES_DIR: pathlib.Path = pathlib.Path(__file__).resolve().parent / "locales"


def _flatten_catalog(data: dict[str, Any], prefix: str = "") -> dict[str, str]:
    """Flatten a nested dictionary structure into a dot-notated key map."""
    flat: dict[str, str] = {}
    for key, value in data.items():
        full_key = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, dict):
            flat.update(_flatten_catalog(value, full_key))
        elif isinstance(value, str):
            flat[full_key] = value
    return flat


class I18nManager:
    """Load JSON-based language catalogs, resolve translations, and broadcast language changes."""

    def __init__(
        self,
        locales_dir: pathlib.Path | str = LOCALES_DIR,
        default_language: str = DEFAULT_LANGUAGE,
        supported_languages: dict[str, str] | None = None,
    ) -> None:
        self._locales_dir = pathlib.Path(locales_dir)
        self._supported_languages: dict[str, str] = dict(supported_languages or SUPPORTED_LANGUAGES)
        self._default_language = (
            default_language if default_language in self._supported_languages else DEFAULT_LANGUAGE
        )
        self._language: str = self._default_language
        self._catalogs: dict[str, dict[str, str]] = {}
        self._listeners: list[Callable[[str], None]] = []
        self.reload()

    def reload(self) -> None:
        """Reload JSON catalogs for supported languages from disk."""
        self._catalogs.clear()
        for code in self._supported_languages:
            self._catalogs[code] = self._load_catalog(code)

    def _load_catalog(self, lang_code: str) -> dict[str, str]:
        path = self._locales_dir / f"{lang_code}.json"
        if not path.is_file():
            return {}
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}
        if not isinstance(raw, dict):
            return {}
        return _flatten_catalog(raw)

    def available_languages(self) -> dict[str, str]:
        """Return supported language codes and their display names."""
        return dict(self._supported_languages)

    def get_language(self) -> str:
        """Return the active language code (e.g., 'tr', 'en')."""
        return self._language

    def set_language(self, lang_code: str) -> str:
        """Change the active language and notify subscribers if it changed."""
        normalized = str(lang_code or "").strip().lower()
        target = normalized if normalized in self._supported_languages else self._default_language
        changed = target != self._language
        self._language = target
        if changed:
            for callback in list(self._listeners):
                callback(self._language)
        return self._language

    def subscribe(self, callback: Callable[[str], None]) -> None:
        """Register a listener callback to be invoked when the language changes."""
        if callback not in self._listeners:
            self._listeners.append(callback)

    def unsubscribe(self, callback: Callable[[str], None]) -> None:
        """Remove a registered language-change listener."""
        if callback in self._listeners:
            self._listeners.remove(callback)

    def t(self, key: str, /, **kwargs: Any) -> str:
        """Return the localized text for a key; fall back to the default language and then the key."""
        template = self._catalogs.get(self._language, {}).get(key)
        if template is None:
            template = self._catalogs.get(self._default_language, {}).get(key)
        if template is None:
            template = key
        if not kwargs:
            return template
        try:
            return template.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            return template


i18n = I18nManager()


def t(key: str, /, **kwargs: Any) -> str:
    """Resolve a translation through the default application i18n manager."""
    return i18n.t(key, **kwargs)


def set_language(lang_code: str) -> str:
    """Update the active language on the default application i18n manager."""
    return i18n.set_language(lang_code)


def get_language() -> str:
    """Return the active language code from the default application i18n manager."""
    return i18n.get_language()


def available_languages() -> dict[str, str]:
    """Return the dictionary of supported languages."""
    return i18n.available_languages()


def subscribe_language_change(callback: Callable[[str], None]) -> None:
    """Subscribe to live language-change notifications."""
    i18n.subscribe(callback)


def unsubscribe_language_change(callback: Callable[[str], None]) -> None:
    """Unsubscribe from live language-change notifications."""
    i18n.unsubscribe(callback)
