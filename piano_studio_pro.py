#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Piano Studio Pro ince uygulama giriş noktası."""

from __future__ import annotations

import faulthandler
import os
import sys

faulthandler.enable()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

from src.bootstrap import (  # noqa: E402
    IS_LINUX,
    IS_WINDOWS,
    REQUIRED_PACKAGES,
    configure_webengine_env,
    ensure_uv_virtualenv,
)

ensure_uv_virtualenv(BASE_DIR)
configure_webengine_env()

from PyQt6.QtCore import Qt  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from src.ui.main_window import PianoStudioPro  # noqa: E402
from src.ui.widgets.overlays import StudioStartupSplashScreen  # noqa: E402
from src.utils.logger import (  # noqa: E402
    SENTRY_DSN,
    format_crash_with_locals,
    install_global_exception_hook,
    logger,
    sentry_sdk,
)

install_global_exception_hook()

__all__ = ["BASE_DIR", "IS_LINUX", "IS_WINDOWS", "REQUIRED_PACKAGES", "PianoStudioPro", "main"]


def main() -> int:
    """Masaüstü uygulamasını splash ekranıyla başlatır ve olay döngüsünü çalıştırır."""
    try:
        app = QApplication(sys.argv)
        splash = StudioStartupSplashScreen()
        splash.show()
        splash.raise_()
        app.processEvents()
        splash.set_progress(10, "⚡ Motor ve sanal ortam başlatılıyor...")

        win = PianoStudioPro(splash_ref=splash)
        splash.set_progress(100, "✨ Piyano Stüdyosu Hazır!")
        app.processEvents()

        # Uygulama asla tam ekran modunda başlamasın
        win.setWindowState(Qt.WindowState.WindowNoState)
        win.showNormal()
        win.raise_()
        app.processEvents()
        splash.finish(win)
        return int(app.exec())
    except Exception:
        exc_t, exc_v, exc_tb = sys.exc_info()
        err_txt = format_crash_with_locals(exc_t, exc_v, exc_tb)
        logger.error(f"Kritik Çökme:\n{err_txt}")
        if sentry_sdk is not None and SENTRY_DSN:
            try:
                sentry_sdk.capture_exception((exc_t, exc_v, exc_tb))
            except Exception as sentry_exc:
                logger.error(f"Sentry bildirimi gönderilemedi: {sentry_exc}")
        print("\n[!] UYGULAMA HATASI:\n", err_txt)
        return 1


if __name__ == "__main__":
    sys.exit(main())
