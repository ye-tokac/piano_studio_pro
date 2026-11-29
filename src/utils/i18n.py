"""Uygulama genelinde kullanılan PyQt6-bağımsız çoklu dil (i18n) yöneticisi."""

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
    """İç içe sözlük yapısını nokta notasyonlu düz anahtar tablosuna çevirir."""
    flat: dict[str, str] = {}
    for key, value in data.items():
        full_key = f"{prefix}.{key}" if prefix else str(key)
        if isinstance(value, dict):
            flat.update(_flatten_catalog(value, full_key))
        elif isinstance(value, str):
            flat[full_key] = value
    return flat


class I18nManager:
    """JSON tabanlı dil kataloglarını yükler, çevirileri çözer ve dil değişimlerini yayınlar."""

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
        """Desteklenen dillerin JSON kataloglarını diskten yeniden yükler."""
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
        """Desteklenen dil kodlarını ve görünen adlarını döner."""
        return dict(self._supported_languages)

    def get_language(self) -> str:
        """Aktif dil kodunu döner (örn. 'tr', 'en')."""
        return self._language

    def set_language(self, lang_code: str) -> str:
        """Aktif dili değiştirir ve değiştiyse dinleyicileri bilgilendirir."""
        normalized = str(lang_code or "").strip().lower()
        target = normalized if normalized in self._supported_languages else self._default_language
        changed = target != self._language
        self._language = target
        if changed:
            for callback in list(self._listeners):
                callback(self._language)
        return self._language

    def subscribe(self, callback: Callable[[str], None]) -> None:
        """Dil değiştiğinde çağrılacak dinleyici fonksiyonu kaydeder."""
        if callback not in self._listeners:
            self._listeners.append(callback)

    def unsubscribe(self, callback: Callable[[str], None]) -> None:
        """Kayıtlı dil değişim dinleyicisini kaldırır."""
        if callback in self._listeners:
            self._listeners.remove(callback)

    def t(self, key: str, /, **kwargs: Any) -> str:
        """Anahtar için aktif dildeki metni döner; yoksa varsayılan dile ve anahtara düşer."""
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
    """Varsayılan uygulama i18n yöneticisi üzerinden çeviri çözer."""
    return i18n.t(key, **kwargs)


def set_language(lang_code: str) -> str:
    """Varsayılan uygulama i18n yöneticisinde aktif dili günceller."""
    return i18n.set_language(lang_code)


def get_language() -> str:
    """Varsayılan uygulama i18n yöneticisinin aktif dil kodunu döner."""
    return i18n.get_language()


def available_languages() -> dict[str, str]:
    """Desteklenen diller sözlüğünü döner."""
    return i18n.available_languages()


def subscribe_language_change(callback: Callable[[str], None]) -> None:
    """Canlı dil değişimi bildirimine abone olur."""
    i18n.subscribe(callback)


def unsubscribe_language_change(callback: Callable[[str], None]) -> None:
    """Canlı dil değişimi aboneliğini iptal eder."""
    i18n.unsubscribe(callback)
