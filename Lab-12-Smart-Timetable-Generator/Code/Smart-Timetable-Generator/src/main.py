"""Desktop application entry point for the UIT Smart University Timetable Generator."""

from __future__ import annotations

import argparse
import io
import os
import sys
import tempfile
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from src.storage.file_database import FileDatabase
from src.ui.main_window import MainWindow
from src.ui.theme import LIGHT_APP_QSS, apply_light_theme, load_app_icon

_APP_QSS = LIGHT_APP_QSS


def _set_windows_app_id() -> None:
    """Assign an explicit AppUserModelID so Windows taskbar uses our white-card UIT icon."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
            "UITUniversity.SmartTimetableGenerator.1.0"
        )
    except Exception:
        pass


def ensure_offscreen_fonts() -> None:
    """Register standard Windows TrueType fonts when running with QT_QPA_PLATFORM=offscreen."""
    if os.environ.get("QT_QPA_PLATFORM", "").lower() != "offscreen":
        return
    for font_file in (
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\segoeuib.ttf",
        r"C:\Windows\Fonts\seguisb.ttf",
        r"C:\Windows\Fonts\seguisym.ttf",
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
    ):
        if Path(font_file).is_file():
            QFontDatabase.addApplicationFont(font_file)


def main(argv: list[str] | None = None) -> int:
    """Launch the UIT Smart University Timetable Generator desktop GUI."""
    if sys.stdout is None:
        sys.stdout = io.StringIO()
    if sys.stderr is None:
        sys.stderr = io.StringIO()

    parser = argparse.ArgumentParser(
        description="UIT Smart University Timetable Generator"
    )
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Start the GUI briefly and exit cleanly with code 0.",
    )
    parser.add_argument(
        "--screenshot",
        type=str,
        default="",
        help="Render the GUI, save a screenshot to PATH, and exit.",
    )
    args = parser.parse_args(argv)

    _set_windows_app_id()

    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv[:1])
    assert isinstance(app, QApplication)

    ensure_offscreen_fonts()
    apply_light_theme(app)

    app_icon = load_app_icon()
    if not app_icon.isNull():
        app.setWindowIcon(app_icon)

    use_ephemeral = bool(args.smoke or args.screenshot)
    tmp_ctx = tempfile.TemporaryDirectory() if use_ephemeral else None
    try:
        db = (
            FileDatabase(base_dir=tmp_ctx.name)
            if tmp_ctx is not None
            else FileDatabase()
        )
        ds = db.load_dataset()
        timetables = db.load_timetables()

        window = MainWindow(db, ds, timetables)
        window.setMinimumSize(900, 520)
        if not app_icon.isNull():
            window.setWindowIcon(app_icon)

        if args.screenshot:
            out_path = Path(args.screenshot)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            window.resize(1280, 746)
            window.show()

            def _capture_and_quit() -> None:
                window.render_timetable_grid()
                app.processEvents()
                window.grab().save(str(out_path))
                app.quit()

            QTimer.singleShot(400, _capture_and_quit)
        elif args.smoke:
            window.resize(1200, 700)
            window.show()
            QTimer.singleShot(1500, app.quit)
        else:
            screen = app.primaryScreen()
            avail = screen.availableGeometry() if screen is not None else None
            if avail is not None:
                norm_w = min(1160, max(900, int(avail.width() * 0.88)))
                norm_h = min(680, max(540, int(avail.height() * 0.86)))
                window.resize(norm_w, norm_h)
                window.move(
                    avail.x() + (avail.width() - norm_w) // 2,
                    avail.y() + (avail.height() - norm_h) // 2,
                )
            else:
                window.resize(1160, 680)
            window.showMaximized()

        return app.exec()
    finally:
        if tmp_ctx is not None:
            tmp_ctx.cleanup()


if __name__ == "__main__":
    raise SystemExit(main())
