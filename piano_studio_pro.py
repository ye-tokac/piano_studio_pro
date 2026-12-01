#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Thin application entry point for Piano Studio Pro."""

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
    """Launch the desktop application with a splash screen and run the event loop."""
    try:
        app = QApplication(sys.argv)
        splash = StudioStartupSplashScreen()
        splash.show()
        splash.raise_()
        app.processEvents()
        splash.set_progress(10, "⚡ Initializing engine and virtual environment...")

        win = PianoStudioPro(splash_ref=splash)
        splash.set_progress(100, "✨ Piano Studio Ready!")
        app.processEvents()

        # Never start the application in fullscreen mode
        win.setWindowState(Qt.WindowState.WindowNoState)
        win.showNormal()
        win.raise_()
        app.processEvents()
        splash.finish(win)
        return int(app.exec())
    except Exception:
        exc_t, exc_v, exc_tb = sys.exc_info()
        err_txt = format_crash_with_locals(exc_t, exc_v, exc_tb)
        logger.error(f"Critical Crash:\n{err_txt}")
        if sentry_sdk is not None and SENTRY_DSN:
            try:
                sentry_sdk.capture_exception((exc_t, exc_v, exc_tb))
            except Exception as sentry_exc:
                logger.error(f"Failed to send Sentry report: {sentry_exc}")
        print("\n[!] APPLICATION ERROR:\n", err_txt)
        return 1


if __name__ == "__main__":
    sys.exit(main())
