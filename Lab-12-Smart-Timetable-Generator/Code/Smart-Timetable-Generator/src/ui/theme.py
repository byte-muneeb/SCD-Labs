"""Explicit Light Theme engine (ColorScheme + QPalette + QSS) and icon helpers."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPalette, QPixmap
from PySide6.QtWidgets import QApplication

from src.paths import resource_path


def build_light_palette() -> QPalette:
    """Return a complete light QPalette immune to OS dark-mode defaults."""
    palette = QPalette()

    active_colors: dict[QPalette.ColorRole, str] = {
        QPalette.ColorRole.Window: "#F8FAFC",
        QPalette.ColorRole.WindowText: "#0F172A",
        QPalette.ColorRole.Base: "#FFFFFF",
        QPalette.ColorRole.AlternateBase: "#F8FAFC",
        QPalette.ColorRole.ToolTipBase: "#FFFFFF",
        QPalette.ColorRole.ToolTipText: "#0F172A",
        QPalette.ColorRole.Text: "#0F172A",
        QPalette.ColorRole.Button: "#FFFFFF",
        QPalette.ColorRole.ButtonText: "#0F172A",
        QPalette.ColorRole.BrightText: "#FFFFFF",
        QPalette.ColorRole.Light: "#FFFFFF",
        QPalette.ColorRole.Midlight: "#F1F5F9",
        QPalette.ColorRole.Mid: "#CBD5E1",
        QPalette.ColorRole.Dark: "#94A3B8",
        QPalette.ColorRole.Shadow: "#64748B",
        QPalette.ColorRole.Highlight: "#DBEAFE",
        QPalette.ColorRole.HighlightedText: "#1E3A8A",
        QPalette.ColorRole.PlaceholderText: "#94A3B8",
        QPalette.ColorRole.Link: "#1D4ED8",
        QPalette.ColorRole.LinkVisited: "#1E40AF",
    }
    if hasattr(QPalette.ColorRole, "Accent"):
        active_colors[QPalette.ColorRole.Accent] = "#1D4ED8"

    for group in (QPalette.ColorGroup.Active, QPalette.ColorGroup.Inactive):
        for role, hex_color in active_colors.items():
            palette.setColor(group, role, QColor(hex_color))

    disabled_overrides: dict[QPalette.ColorRole, str] = {
        QPalette.ColorRole.Window: "#F8FAFC",
        QPalette.ColorRole.WindowText: "#94A3B8",
        QPalette.ColorRole.Base: "#F1F5F9",
        QPalette.ColorRole.AlternateBase: "#F1F5F9",
        QPalette.ColorRole.Text: "#94A3B8",
        QPalette.ColorRole.Button: "#F1F5F9",
        QPalette.ColorRole.ButtonText: "#94A3B8",
        QPalette.ColorRole.Highlight: "#E2E8F0",
        QPalette.ColorRole.HighlightedText: "#64748B",
        QPalette.ColorRole.PlaceholderText: "#CBD5E1",
    }
    for role, hex_color in active_colors.items():
        palette.setColor(
            QPalette.ColorGroup.Disabled,
            role,
            QColor(disabled_overrides.get(role, hex_color)),
        )

    return palette


def build_light_qss() -> str:
    """Return the complete light-theme QSS stylesheet with resolved local icon assets."""
    check_path = resource_path("src/ui/assets/check_white.png")
    chevron_path = resource_path("src/ui/assets/chevron_down.png")

    check_rule = (
        f'image: url("{check_path.as_posix()}");'
        if check_path.is_file()
        else ""
    )
    chevron_rule = (
        f'image: url("{chevron_path.as_posix()}"); width: 12px; height: 12px;'
        if chevron_path.is_file()
        else ""
    )

    return f"""
QMainWindow, QDialog, QMessageBox, QInputDialog {{
    background-color: #F8FAFC;
    color: #0F172A;
}}
QWidget {{
    color: #0F172A;
    font-family: "Segoe UI", "Segoe UI Symbol", Arial, sans-serif;
    font-size: 9.5pt;
}}
QFrame#AppHeaderCard {{
    background-color: #FFFFFF;
    border-bottom: 1px solid #E2E8F0;
}}
QFrame#AppHeaderCard QPushButton,
QFrame#AppHeaderCard QToolButton {{
    padding: 5px 10px;
    font-size: 9pt;
}}
QFrame#HorizontalDivider {{
    background-color: #E2E8F0;
    max-height: 1px;
    min-height: 1px;
}}
QFrame#FilterBarCard {{
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
}}
QFrame#SheetTitleCard {{
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
}}
QFrame#BannerCard {{
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
}}
QFrame#EmptyGuideCard {{
    background-color: #FFFFFF;
    border: 1px dashed #CBD5E1;
    border-radius: 8px;
}}
QFrame#VerticalDivider {{
    background-color: #E2E8F0;
    max-width: 1px;
    min-width: 1px;
}}

/* Buttons — Clear visual hierarchy */
QPushButton, QToolButton {{
    background-color: #FFFFFF;
    color: #1E293B;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 12px;
    font-weight: 600;
}}
QPushButton:hover, QToolButton:hover {{
    background-color: #F1F5F9;
    border-color: #94A3B8;
}}
QPushButton:pressed, QToolButton:pressed {{
    background-color: #E2E8F0;
}}
QPushButton:disabled, QToolButton:disabled {{
    background-color: #F1F5F9;
    color: #94A3B8;
    border-color: #E2E8F0;
}}
QPushButton[accent="true"] {{
    background-color: #1D4ED8;
    color: #FFFFFF;
    border: 1px solid #1D4ED8;
}}
QPushButton[accent="true"]:hover {{
    background-color: #1E40AF;
    border-color: #1E40AF;
}}
QPushButton[accent="true"]:pressed {{
    background-color: #1E3A8A;
}}
QPushButton[variant="success"] {{
    background-color: #059669;
    color: #FFFFFF;
    border: 1px solid #059669;
}}
QPushButton[variant="success"]:hover {{
    background-color: #047857;
    border-color: #047857;
}}
QPushButton[accent="true"]:disabled,
QPushButton[variant="success"]:disabled {{
    background-color: #F1F5F9;
    color: #94A3B8;
    border: 1px solid #E2E8F0;
}}
QPushButton[variant="danger"] {{
    background-color: #FFFFFF;
    color: #DC2626;
    border: 1px solid #FCA5A5;
}}
QPushButton[variant="danger"]:hover {{
    background-color: #FEF2F2;
    border-color: #DC2626;
}}
QPushButton[variant="danger"]:disabled {{
    background-color: #F8FAFC;
    color: #CBD5E1;
    border-color: #E2E8F0;
}}
QPushButton[variant="ai"] {{
    background-color: #F8FAFC;
    color: #1E3A8A;
    border: 1px solid #BFDBFE;
}}
QPushButton[variant="ai"]:hover {{
    background-color: #EFF6FF;
    border-color: #60A5FA;
}}
QPushButton[variant="ai"]:checked {{
    background-color: #EFF6FF;
    color: #1D4ED8;
    border: 1.5px solid #2563EB;
}}
QPushButton[variant="chip"] {{
    background-color: #F1F5F9;
    color: #1E293B;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 4px 10px;
    font-size: 8.5pt;
    font-weight: 500;
    text-align: left;
}}
QPushButton[variant="chip"]:hover {{
    background-color: #EFF6FF;
    color: #1D4ED8;
    border-color: #93C5FD;
}}
QFrame#SegmentedBar {{
    background-color: #F1F5F9;
    border: 1px solid #E2E8F0;
    border-radius: 7px;
    padding: 2px;
}}
QPushButton[variant="segment"] {{
    background-color: transparent;
    color: #475569;
    border: none;
    border-radius: 5px;
    padding: 3px 9px;
    font-size: 8pt;
    font-weight: 600;
}}
QPushButton[variant="segment"]:hover {{
    color: #0F172A;
    background-color: #E2E8F0;
}}
QPushButton[variant="segment"]:checked {{
    background-color: #FFFFFF;
    color: #1D4ED8;
    border: 1px solid #CBD5E1;
}}
QPushButton[variant="stepper"] {{
    background-color: #FFFFFF;
    color: #334155;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 3px 0px;
    min-width: 28px;
    max-width: 30px;
    font-weight: 700;
}}
QPushButton[variant="stepper"]:hover {{
    background-color: #EFF6FF;
    color: #1D4ED8;
    border-color: #93C5FD;
}}
QToolButton::menu-indicator {{
    subcontrol-origin: padding;
    subcontrol-position: right center;
    right: 6px;
}}

/* Inputs, Combos, Spinners — strictly crisp white */
QLineEdit, QComboBox, QSpinBox, QTimeEdit {{
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 5px 10px;
    min-height: 20px;
    selection-background-color: #DBEAFE;
    selection-color: #1E3A8A;
}}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QTimeEdit:hover {{
    border-color: #94A3B8;
}}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTimeEdit:focus {{
    border: 1.5px solid #2563EB;
}}
QLineEdit:read-only, QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QTimeEdit:disabled {{
    background-color: #F1F5F9;
    color: #64748B;
    border-color: #E2E8F0;
}}
QComboBox {{
    padding-right: 26px;
}}
QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border: none;
    background-color: transparent;
}}
QComboBox::down-arrow {{
    {chevron_rule}
}}
QComboBox QAbstractItemView {{
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 4px;
    outline: 0;
    selection-background-color: #DBEAFE;
    selection-color: #1E3A8A;
}}
QSpinBox::up-button, QSpinBox::down-button,
QTimeEdit::up-button, QTimeEdit::down-button {{
    background-color: #F1F5F9;
    border-left: 1px solid #E2E8F0;
    width: 18px;
}}
QSpinBox::up-button:hover, QSpinBox::down-button:hover,
QTimeEdit::up-button:hover, QTimeEdit::down-button:hover {{
    background-color: #E2E8F0;
}}

/* Checkboxes — clean white square + blue check */
QCheckBox {{
    background-color: transparent;
    color: #334155;
    spacing: 6px;
    font-weight: 500;
}}
QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    background-color: #FFFFFF;
    border: 1.5px solid #94A3B8;
    border-radius: 4px;
}}
QCheckBox::indicator:hover {{
    border-color: #2563EB;
}}
QCheckBox::indicator:checked {{
    background-color: #1D4ED8;
    border: 1.5px solid #1D4ED8;
    {check_rule}
}}

/* Tables, Lists, Text Areas — never dark */
QTableWidget, QTableView, QListWidget, QTextEdit, QPlainTextEdit {{
    background-color: #FFFFFF;
    alternate-background-color: #F8FAFC;
    color: #0F172A;
    gridline-color: #E2E8F0;
    border: 1px solid #CBD5E1;
    border-radius: 8px;
    selection-background-color: #DBEAFE;
    selection-color: #1E3A8A;
    outline: 0;
}}
QAbstractScrollArea::corner {{
    background-color: #F1F5F9;
}}
QTableWidget::item, QTableView::item {{
    padding: 5px 8px;
}}
QTableWidget::item:selected, QTableView::item:selected {{
    background-color: #DBEAFE;
    color: #1E3A8A;
}}
QHeaderView {{
    background-color: #F1F5F9;
}}
QHeaderView::section {{
    background-color: #F1F5F9;
    color: #334155;
    font-weight: 600;
    font-size: 9pt;
    border: none;
    border-bottom: 1px solid #CBD5E1;
    border-right: 1px solid #E2E8F0;
    padding: 7px 8px;
}}
QTableCornerButton::section {{
    background-color: #F1F5F9;
    border: none;
    border-bottom: 1px solid #CBD5E1;
    border-right: 1px solid #CBD5E1;
}}

/* Tabs — crisp modern navigation */
QTabWidget::pane {{
    border: none;
    border-top: 1px solid #E2E8F0;
    background-color: #F8FAFC;
}}
QTabBar {{
    background-color: #F8FAFC;
}}
QTabBar::tab {{
    background-color: transparent;
    color: #475569;
    padding: 9px 16px;
    margin-right: 2px;
    border: none;
    border-bottom: 2.5px solid transparent;
    font-weight: 600;
}}
QTabBar::tab:selected {{
    background-color: #FFFFFF;
    color: #1D4ED8;
    border-bottom: 2.5px solid #1D4ED8;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}}
QTabBar::tab:hover:!selected {{
    background-color: #F1F5F9;
    color: #0F172A;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
}}

/* Dock Widget & Group Boxes */
QDockWidget {{
    background-color: #F8FAFC;
    color: #0F172A;
    font-weight: 600;
}}
QDockWidget::title {{
    background-color: #FFFFFF;
    color: #0F172A;
    border-bottom: 1px solid #E2E8F0;
    border-left: 1px solid #E2E8F0;
    padding: 8px 12px;
    font-weight: 700;
}}
QGroupBox {{
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 8px;
    margin-top: 10px;
    padding: 12px 10px 10px 10px;
    font-weight: 600;
    color: #1E293B;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    background-color: #FFFFFF;
    color: #1E3A8A;
}}

/* Menus, Tooltips, Splitters, StatusBar */
QMenu {{
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 4px;
}}
QMenu::item {{
    padding: 6px 20px 6px 12px;
    border-radius: 4px;
}}
QMenu::item:selected {{
    background-color: #EFF6FF;
    color: #1D4ED8;
}}
QToolTip {{
    background-color: #FFFFFF;
    color: #0F172A;
    border: 1px solid #CBD5E1;
    border-radius: 6px;
    padding: 6px 8px;
}}
QSplitter::handle {{
    background-color: #E2E8F0;
}}
QSplitter::handle:vertical {{
    height: 4px;
    margin: 2px 0;
    border-radius: 2px;
}}
QSplitter::handle:hover {{
    background-color: #93C5FD;
}}
QStatusBar {{
    background-color: #FFFFFF;
    color: #475569;
    border-top: 1px solid #E2E8F0;
    padding: 2px 8px;
}}
QStatusBar::item {{
    border: none;
}}

/* Slim Modern Light Scrollbars */
QScrollBar:vertical {{
    background-color: #F8FAFC;
    width: 10px;
    margin: 0;
    border: none;
}}
QScrollBar::handle:vertical {{
    background-color: #CBD5E1;
    min-height: 28px;
    border-radius: 5px;
    margin: 2px;
}}
QScrollBar::handle:vertical:hover {{
    background-color: #94A3B8;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    height: 0;
    background: none;
    border: none;
}}
QScrollBar:horizontal {{
    background-color: #F8FAFC;
    height: 10px;
    margin: 0;
    border: none;
}}
QScrollBar::handle:horizontal {{
    background-color: #CBD5E1;
    min-width: 28px;
    border-radius: 5px;
    margin: 2px;
}}
QScrollBar::handle:horizontal:hover {{
    background-color: #94A3B8;
}}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    width: 0;
    background: none;
    border: none;
}}
"""


LIGHT_APP_QSS: str = build_light_qss()


def apply_light_theme(app: QApplication) -> None:
    """Enforce Light ColorScheme, explicit light QPalette, and light QSS on app."""
    app.setStyle("Fusion")
    hints = app.styleHints()
    if hasattr(hints, "setColorScheme") and hasattr(Qt, "ColorScheme"):
        hints.setColorScheme(Qt.ColorScheme.Light)
    app.setPalette(build_light_palette())
    app.setStyleSheet(build_light_qss())


def load_app_icon() -> QIcon:
    """Load the white-card UIT application/taskbar icon."""
    for rel in (
        "src/ui/assets/uitu_app_icon.ico",
        "src/ui/assets/uitu_app_icon.png",
        "src/ui/assets/uitu_logo_white.png",
        "src/ui/assets/uitu_logo.png",
    ):
        path = resource_path(rel)
        if path.is_file():
            icon = QIcon(str(path))
            if not icon.isNull():
                return icon
    return QIcon()


def load_header_logo_pixmap(target_height: int = 38) -> QPixmap:
    """Load the crisp white-background UIT University logo scaled to target_height."""
    for rel in (
        "src/ui/assets/uitu_logo_white.png",
        "src/ui/assets/uitu_logo.png",
    ):
        path = resource_path(rel)
        if path.is_file():
            pix = QPixmap(str(path))
            if not pix.isNull():
                return pix.scaledToHeight(
                    target_height, Qt.TransformationMode.SmoothTransformation
                )
    return QPixmap()
