"""Session logging, Sentry integration, and detailed crash reporting tools."""

import datetime
import os
import sys
import traceback
from types import TracebackType
from typing import Any, Optional, Type

from src.utils.constants import CONFIG_DIR, LOG_FILE_PATH


class SessionLogger:
    """Simple logger that writes background session logs to disk."""

    def __init__(self, log_path: str) -> None:
        self.log_path: str = log_path
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        try:
            with open(self.log_path, "w", encoding="utf-8") as handle:
                ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                handle.write(
                    f"=== Piano Studio Pro Session Start: {ts} ({sys.platform}) ===\n"
                )
        except OSError as exc:
            sys.stderr.write(f"[SessionLogger] Failed to initialize log file: {exc}\n")

    def info(self, msg: str) -> None:
        self._write("INFO", msg)

    def warn(self, msg: str) -> None:
        self._write("WARN", msg)

    def error(self, msg: str) -> None:
        self._write("ERROR", msg)

    def _write(self, level: str, msg: str) -> None:
        ts = datetime.datetime.now().strftime("%H:%M:%S.%f")[:-3]
        try:
            with open(self.log_path, "a", encoding="utf-8") as handle:
                handle.write(f"[{ts}] [{level}] {msg}\n")
        except OSError as exc:
            sys.stderr.write(f"[SessionLogger] Failed to write log: {exc}\n")


logger: SessionLogger = SessionLogger(LOG_FILE_PATH)

SENTRY_DSN: str = os.environ.get("PIANO_SENTRY_DSN", "").strip()
try:
    import sentry_sdk  # type: ignore

    if SENTRY_DSN:
        sentry_sdk.init(
            dsn=SENTRY_DSN,
            traces_sample_rate=0.2,
            include_local_variables=True,
            release="piano-studio-pro@1.0.0",
        )
        logger.info("Sentry error tracking enabled.")
except Exception as exc:
    sentry_sdk = None
    if SENTRY_DSN:
        logger.warn(f"Failed to initialize Sentry: {exc}")


def _safe_repr_value(val: Any, max_len: int = 180) -> str:
    """Safely convert a variable value to text for crash reporting."""
    try:
        if hasattr(val, "shape") and hasattr(val, "dtype"):
            return f"<ndarray shape={val.shape} dtype={val.dtype}>"
        rendered = repr(val)
        return (rendered[:max_len] + "...[truncated]") if len(rendered) > max_len else rendered
    except Exception:
        return "<repr error>"


def format_crash_with_locals(
    exc_type: Type[BaseException],
    exc_value: BaseException,
    exc_tb: Optional[TracebackType],
) -> str:
    """Format the stack trace and local variables across frames."""
    lines = ["=== DETAILED ERROR AND VARIABLE REPORT (CRASH DUMP) ==="]
    lines.extend(traceback.format_exception(exc_type, exc_value, exc_tb))
    lines.append("\n--- LOCAL VARIABLES AT CRASH ---")
    tb_curr = exc_tb
    frame_idx = 0
    while tb_curr is not None:
        frame = tb_curr.tb_frame
        func_name = frame.f_code.co_name
        file_name = os.path.basename(frame.f_code.co_filename)
        line_no = tb_curr.tb_lineno
        lines.append(f"\n[Frame #{frame_idx}] {file_name}:{line_no} -> {func_name}()")
        for key, value in list(frame.f_locals.items())[:25]:
            if key.startswith("__"):
                continue
            lines.append(f"    {key} = {_safe_repr_value(value)}")
        tb_curr = tb_curr.tb_next
        frame_idx += 1
    return "\n".join(lines)


def _global_exception_hook(
    exc_type: Type[BaseException],
    exc_value: BaseException,
    exc_tb: Optional[TracebackType],
) -> None:
    """Log uncaught exceptions and save a crash report file."""
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return
    detailed_report = format_crash_with_locals(exc_type, exc_value, exc_tb)
    logger.error(detailed_report)
    crash_file = os.path.join(
        CONFIG_DIR,
        f"crash_report_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.log",
    )
    try:
        with open(crash_file, "w", encoding="utf-8") as handle:
            handle.write(detailed_report)
    except OSError as exc:
        sys.stderr.write(f"[CrashInspector] Failed to write crash report: {exc}\n")
    if sentry_sdk is not None and SENTRY_DSN:
        try:
            sentry_sdk.capture_exception((exc_type, exc_value, exc_tb))
        except Exception as exc:
            sys.stderr.write(f"[CrashInspector] Sentry submission failed: {exc}\n")
    sys.__excepthook__(exc_type, exc_value, exc_tb)


def install_global_exception_hook() -> None:
    """Attach the global exception hook to the Python runtime."""
    sys.excepthook = _global_exception_hook
