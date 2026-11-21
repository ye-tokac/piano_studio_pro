"""Oturum loglama, Sentry entegrasyonu ve detaylı çökme raporu araçları."""

import datetime
import os
import sys
import traceback
from types import TracebackType
from typing import Any, Optional, Type

from src.utils.constants import CONFIG_DIR, LOG_FILE_PATH


class SessionLogger:
    """Arka plan oturum loglarını dosyaya yazan basit kaydedici."""

    def __init__(self, log_path: str) -> None:
        self.log_path: str = log_path
        os.makedirs(os.path.dirname(self.log_path), exist_ok=True)
        try:
            with open(self.log_path, "w", encoding="utf-8") as handle:
                ts = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                handle.write(
                    f"=== Piano Studio Pro Oturum Başlangıcı: {ts} ({sys.platform}) ===\n"
                )
        except OSError as exc:
            sys.stderr.write(f"[SessionLogger] Log dosyası başlatılamadı: {exc}\n")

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
            sys.stderr.write(f"[SessionLogger] Log yazılamadı: {exc}\n")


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
        logger.info("Sentry hata izleme sistemi aktif edildi.")
except Exception as exc:
    sentry_sdk = None
    if SENTRY_DSN:
        logger.warn(f"Sentry başlatılamadı: {exc}")


def _safe_repr_value(val: Any, max_len: int = 180) -> str:
    """Değişken değerini çökme raporu için güvenli şekilde metne çevirir."""
    try:
        if hasattr(val, "shape") and hasattr(val, "dtype"):
            return f"<ndarray shape={val.shape} dtype={val.dtype}>"
        rendered = repr(val)
        return (rendered[:max_len] + "...[kesildi]") if len(rendered) > max_len else rendered
    except Exception:
        return "<repr hatası>"


def format_crash_with_locals(
    exc_type: Type[BaseException],
    exc_value: BaseException,
    exc_tb: Optional[TracebackType],
) -> str:
    """Hata izini ve çağrı yığınındaki yerel değişkenleri biçimlendirir."""
    lines = ["=== DETAYLI HATA VE DEĞİŞKEN RAPORU (CRASH DUMP) ==="]
    lines.extend(traceback.format_exception(exc_type, exc_value, exc_tb))
    lines.append("\n--- ÇÖKME ANINDAKİ YEREL DEĞİŞKENLER (LOCAL VARIABLES) ---")
    tb_curr = exc_tb
    frame_idx = 0
    while tb_curr is not None:
        frame = tb_curr.tb_frame
        func_name = frame.f_code.co_name
        file_name = os.path.basename(frame.f_code.co_filename)
        line_no = tb_curr.tb_lineno
        lines.append(f"\n[Kare #{frame_idx}] {file_name}:{line_no} -> {func_name}()")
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
    """Yakalanmayan istisnaları loglar ve çökme raporu dosyasına kaydeder."""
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
        sys.stderr.write(f"[CrashInspector] Çökme raporu yazılamadı: {exc}\n")
    if sentry_sdk is not None and SENTRY_DSN:
        try:
            sentry_sdk.capture_exception((exc_type, exc_value, exc_tb))
        except Exception as exc:
            sys.stderr.write(f"[CrashInspector] Sentry gönderimi başarısız: {exc}\n")
    sys.__excepthook__(exc_type, exc_value, exc_tb)


def install_global_exception_hook() -> None:
    """Global hata yakalayıcıyı Python çalışma zamanına bağlar."""
    sys.excepthook = _global_exception_hook
