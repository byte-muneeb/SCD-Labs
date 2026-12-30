"""Qt widgets for the UIT weekly timetable grid and course summary legend."""

from __future__ import annotations

import hashlib
import re

from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QPainter,
    QPen,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QHeaderView,
    QInputDialog,
    QLabel,
    QStyle,
    QStyleOptionViewItem,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from src.engine.grid_builder import LegendRow, TimetableGrid
from src.models.timetable import ScheduleEntry

_CONFLICT_ROLE = Qt.ItemDataRole.UserRole + 10
_BLOCKS_ROLE = Qt.ItemDataRole.UserRole + 12
_BG_HEX_ROLE = Qt.ItemDataRole.UserRole + 13
_LOCKED_ROLE = Qt.ItemDataRole.UserRole + 14

_TITLE_CODE_RE = re.compile(r"^(?P<title>.+?)\s*\((?P<code>[A-Z]{2,4}-\d{3}(?:\s*\(P\))?)\)\s*$")

_COURSE_PASTELS: tuple[str, ...] = (
    "#EFF6FF",
    "#ECFDF5",
    "#FFF7ED",
    "#FAF5FF",
    "#ECFEFF",
    "#FDF2F8",
    "#FEFCE8",
    "#F5F3FF",
    "#EEF2FF",
    "#F0FDFA",
    "#F7FEE7",
    "#FFF1F2",
)


def _course_pastel(course_code: str) -> str:
    digest = hashlib.md5(course_code.encode("utf-8")).digest()
    return _COURSE_PASTELS[digest[0] % len(_COURSE_PASTELS)]


def _parse_block(block: str) -> tuple[str, str, str, str, list[str], str]:
    """Parse formatted entry text into (code, title, instructor, room, extra_lines, offering)."""
    lines = [ln.strip() for ln in block.splitlines() if ln.strip()]
    if not lines:
        return "", "", "", "", [], ""

    first = lines[0]
    m = _TITLE_CODE_RE.match(first)
    if m:
        title = m.group("title").strip()
        code = m.group("code").strip()
    else:
        code = ""
        title = first

    instructor = lines[1] if len(lines) >= 2 else ""
    room = lines[2] if len(lines) >= 3 else ""
    extra: list[str] = []
    offering = ""
    if len(lines) == 4:
        offering = lines[3]
    elif len(lines) >= 5:
        extra = lines[3:-1]
        offering = lines[-1]

    return code, title, instructor, room, extra, offering


def _block_fonts(base_family: str) -> dict[str, QFont]:
    f_code = QFont(base_family)
    f_code.setPointSizeF(7.6)
    f_code.setWeight(QFont.Weight.Bold)

    f_title = QFont(base_family)
    f_title.setPointSizeF(7.0)
    f_title.setWeight(QFont.Weight.DemiBold)

    f_inst = QFont(base_family)
    f_inst.setPointSizeF(6.8)
    f_inst.setWeight(QFont.Weight.Normal)

    f_room = QFont(base_family)
    f_room.setPointSizeF(6.8)
    f_room.setWeight(QFont.Weight.Bold)

    f_meta = QFont(base_family)
    f_meta.setPointSizeF(6.2)
    f_meta.setWeight(QFont.Weight.Normal)

    return {
        "code": f_code,
        "title": f_title,
        "inst": f_inst,
        "room": f_room,
        "meta": f_meta,
    }


def _measure_blocks_height(
    blocks: list[str], col_width: int, base_family: str
) -> int:
    """Measure exact pixel height for card-style cell blocks with zero vertical clipping."""
    if not blocks:
        return 26
    inner_w = max(col_width - 12, 48)
    flags = int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignHCenter)
    fonts = _block_fonts(base_family)
    fm_code = QFontMetrics(fonts["code"])
    fm_title = QFontMetrics(fonts["title"])
    fm_inst = QFontMetrics(fonts["inst"])
    fm_room = QFontMetrics(fonts["room"])
    fm_meta = QFontMetrics(fonts["meta"])

    total_h = 10  # top + bottom padding
    for b_idx, block in enumerate(blocks):
        if b_idx > 0:
            total_h += 8
        code, title, instructor, room, extra, offering = _parse_block(block)
        if code:
            total_h += fm_code.height() + 1
        if title:
            r = fm_title.boundingRect(QRect(0, 0, inner_w, 600), flags, title)
            # Clamp visual title measurement to max 3 lines (never clipped in practice)
            total_h += min(r.height(), fm_title.lineSpacing() * 3) + 2
        if instructor:
            r = fm_inst.boundingRect(QRect(0, 0, inner_w, 600), flags, instructor)
            total_h += min(r.height(), fm_inst.lineSpacing() * 2) + 2
        if room:
            total_h += fm_room.height() + 6  # pill height + spacing
        for ex in extra:
            total_h += fm_meta.height() + 1
        if offering:
            total_h += fm_meta.height() + 1
    return max(total_h + 2, 74)


class _GridCellDelegate(QStyledItemDelegate):
    """Paints crisp card-style hierarchical timetable cells with room pills and lock badges."""

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index,
    ) -> None:
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = option.rect
        is_conflict = bool(index.data(_CONFLICT_ROLE))
        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        bg_hex = index.data(_BG_HEX_ROLE) or "#FFFFFF"
        blocks: list[str] = index.data(_BLOCKS_ROLE) or []
        locked_flags: list[bool] = index.data(_LOCKED_ROLE) or []

        if is_conflict:
            bg_color = QColor("#FEF2F2")
        elif is_selected:
            bg_color = QColor("#EFF6FF")
        else:
            bg_color = QColor(str(bg_hex))

        painter.fillRect(rect, bg_color)

        if blocks:
            base_family = option.font.family() or "Segoe UI"
            fonts = _block_fonts(base_family)
            inner = rect.adjusted(5, 4, -5, -4)
            wrap_flags = int(
                Qt.TextFlag.TextWordWrap
                | Qt.AlignmentFlag.AlignHCenter
                | Qt.AlignmentFlag.AlignTop
            )
            single_flags = int(
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignVCenter
            )
            y = inner.top()

            for b_idx, block in enumerate(blocks):
                if b_idx > 0:
                    y += 3
                    sep_pen = QPen(QColor("#FCA5A5" if is_conflict else "#CBD5E1"), 1)
                    painter.setPen(sep_pen)
                    painter.drawLine(inner.left() + 6, y, inner.right() - 6, y)
                    y += 4

                code, title, instructor, room, extra, offering = _parse_block(block)
                is_locked = b_idx < len(locked_flags) and locked_flags[b_idx]

                # 1. Course code line (plus [LOCKED] marker if locked)
                if code:
                    code_text = f"{code} [L]" if is_locked else code
                    painter.setFont(fonts["code"])
                    painter.setPen(QColor("#991B1B" if is_conflict else "#1E3A8A"))
                    fm = QFontMetrics(fonts["code"])
                    h = fm.height()
                    painter.drawText(
                        QRect(inner.left(), y, inner.width(), h),
                        single_flags,
                        fm.elidedText(code_text, Qt.TextElideMode.ElideRight, inner.width()),
                    )
                    y += h + 1

                # 2. Course title (cleanly wrapped)
                if title and y < inner.bottom():
                    painter.setFont(fonts["title"])
                    painter.setPen(QColor("#7F1D1D" if is_conflict else "#0F172A"))
                    fm = QFontMetrics(fonts["title"])
                    bounds = fm.boundingRect(
                        QRect(0, 0, inner.width(), 600), wrap_flags, title
                    )
                    draw_h = min(bounds.height(), fm.lineSpacing() * 3, max(0, inner.bottom() - y))
                    if draw_h > 0:
                        painter.drawText(
                            QRect(inner.left(), y, inner.width(), draw_h),
                            wrap_flags,
                            title,
                        )
                        y += draw_h + 2

                # 3. Instructor name & short code
                if instructor and y < inner.bottom():
                    painter.setFont(fonts["inst"])
                    painter.setPen(QColor("#991B1B" if is_conflict else "#334155"))
                    fm = QFontMetrics(fonts["inst"])
                    bounds = fm.boundingRect(
                        QRect(0, 0, inner.width(), 600), wrap_flags, instructor
                    )
                    draw_h = min(bounds.height(), fm.lineSpacing() * 2, max(0, inner.bottom() - y))
                    if draw_h > 0:
                        painter.drawText(
                            QRect(inner.left(), y, inner.width(), draw_h),
                            wrap_flags,
                            instructor,
                        )
                        y += draw_h + 2

                # 4. Crisp Room Pill Badge
                if room and y < inner.bottom():
                    painter.setFont(fonts["room"])
                    fm = QFontMetrics(fonts["room"])
                    pill_h = fm.height() + 4
                    pill_text = fm.elidedText(
                        room, Qt.TextElideMode.ElideRight, max(24, inner.width() - 12)
                    )
                    pill_w = min(inner.width(), fm.horizontalAdvance(pill_text) + 12)
                    pill_x = inner.left() + (inner.width() - pill_w) // 2
                    pill_rect = QRect(pill_x, y, pill_w, min(pill_h, max(12, inner.bottom() - y)))
                    painter.setPen(QPen(QColor("#FCA5A5" if is_conflict else "#BFDBFE"), 1))
                    painter.setBrush(QBrush(QColor("#FEE2E2" if is_conflict else "#EFF6FF")))
                    painter.drawRoundedRect(pill_rect, 4, 4)
                    painter.setPen(QColor("#991B1B" if is_conflict else "#1D4ED8"))
                    painter.drawText(pill_rect, single_flags, pill_text)
                    y += pill_h + 2

                # 5. Optional section line (Instructor/Room/All filter modes)
                for ex in extra:
                    if y >= inner.bottom():
                        break
                    painter.setFont(fonts["meta"])
                    painter.setPen(QColor("#475569"))
                    fm = QFontMetrics(fonts["meta"])
                    h = fm.height()
                    painter.drawText(
                        QRect(inner.left(), y, inner.width(), h),
                        single_flags,
                        fm.elidedText(ex, Qt.TextElideMode.ElideRight, inner.width()),
                    )
                    y += h + 1

                # 6. Single-line elided offering tag (full tag in tooltip & PDF)
                if offering and y < inner.bottom():
                    painter.setFont(fonts["meta"])
                    painter.setPen(QColor("#B91C1C" if is_conflict else "#94A3B8"))
                    fm = QFontMetrics(fonts["meta"])
                    h = fm.height()
                    painter.drawText(
                        QRect(inner.left(), y, inner.width(), h),
                        single_flags,
                        fm.elidedText(offering, Qt.TextElideMode.ElideMiddle, inner.width()),
                    )
                    y += h + 1

        if is_conflict:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#DC2626"), 2))
            painter.drawRect(rect.adjusted(1, 1, -2, -2))
        elif is_selected:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#2563EB"), 2))
            painter.drawRect(rect.adjusted(1, 1, -2, -2))

        painter.restore()


class TimetableGridWidget(QTableWidget):
    """UIT-style weekly Period/Time x Days timetable table widget."""

    cell_edit_requested = Signal(str)
    empty_cell_activated = Signal(str, int)
    entry_selection_changed = Signal(bool)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._grid: TimetableGrid | None = None
        self._cell_entries: dict[tuple[int, int], list[ScheduleEntry]] = {}
        self._cell_blocks: dict[tuple[int, int], list[str]] = {}
        self._conflict_coords: set[tuple[int, int]] = set()

        self.setObjectName("TimetableGridWidget")
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        self.setWordWrap(True)
        self.setShowGrid(True)
        self.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setItemDelegate(_GridCellDelegate(self))

        h_header = self.horizontalHeader()
        h_header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        h_header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        h_header.setStretchLastSection(False)
        h_header.setMinimumSectionSize(74)

        v_header = self.verticalHeader()
        v_header.setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        v_header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        v_header.setFixedWidth(74)

        corner = self.findChild(QAbstractButton)
        if corner is not None:
            corner.setEnabled(False)
            corner_layout = QVBoxLayout(corner)
            corner_layout.setContentsMargins(2, 2, 2, 2)
            corner_label = QLabel("Period/Time\nDays", corner)
            corner_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            corner_label.setStyleSheet(
                "background-color: transparent; color: #334155; "
                "font-weight: 700; font-size: 7.2pt; border: none;"
            )
            corner_layout.addWidget(corner_label)

        self.setStyleSheet(
            """
            QTableWidget#TimetableGridWidget {
                background-color: #FFFFFF;
                gridline-color: #CBD5E1;
                border: 1px solid #94A3B8;
                border-radius: 8px;
                color: #0F172A;
            }
            QTableWidget#TimetableGridWidget QHeaderView::section {
                background-color: #F1F5F9;
                color: #1E293B;
                font-weight: 700;
                font-size: 8pt;
                border: none;
                border-bottom: 1px solid #94A3B8;
                border-right: 1px solid #CBD5E1;
                padding: 3px;
            }
            QTableWidget#TimetableGridWidget QTableCornerButton::section {
                background-color: #F1F5F9;
                border: none;
                border-bottom: 1px solid #94A3B8;
                border-right: 1px solid #94A3B8;
            }
            """
        )

        self.cellDoubleClicked.connect(self._on_cell_double_clicked)
        self.itemSelectionChanged.connect(self._emit_selection_state)

    @property
    def conflict_cell_coords(self) -> set[tuple[int, int]]:
        """Return currently highlighted conflicting (row, col) coordinates."""
        return set(self._conflict_coords)

    def has_selected_entry(self) -> bool:
        """Return True iff the currently selected cell contains at least one entry."""
        row = self.currentRow()
        col = self.currentColumn()
        if row < 0 or col < 0:
            return False
        return bool(self._cell_entries.get((row, col)))

    def _emit_selection_state(self) -> None:
        self.entry_selection_changed.emit(self.has_selected_entry())

    def _recalculate_layout(self) -> None:
        """Recompute responsive column widths and exact row heights for current viewport."""
        if self._grid is None or not self._grid.columns:
            return
        n_cols = len(self._grid.columns)
        vp_w = self.viewport().width()
        available_width = (vp_w - 2) if vp_w >= 520 else 1120
        base_col_w = max(76, available_width // max(1, n_cols))

        # Distribute leftover pixels evenly so all 10 columns fill viewport cleanly
        remainder = max(0, available_width - (base_col_w * n_cols))
        col_widths: list[int] = []
        for col_idx in range(n_cols):
            width = base_col_w + (1 if col_idx < remainder else 0)
            self.setColumnWidth(col_idx, width)
            col_widths.append(width)

        family = self.font().family() or "Segoe UI"
        for row_idx in range(len(self._grid.days)):
            max_h = 26
            for col_idx in range(n_cols):
                blocks = self._cell_blocks.get((row_idx, col_idx), [])
                if blocks:
                    h = _measure_blocks_height(blocks, col_widths[col_idx], family)
                    if h > max_h:
                        max_h = h
            self.setRowHeight(row_idx, max_h)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        if self._grid is not None:
            self._recalculate_layout()

    def render_grid(
        self,
        grid: TimetableGrid,
        conflict_entry_ids: set[str] | None = None,
        color_code: bool = False,
    ) -> None:
        """Render the weekly grid strictly from a TimetableGrid view-model."""
        self._grid = grid
        self._cell_entries.clear()
        self._cell_blocks.clear()
        self._conflict_coords.clear()
        conflict_ids = conflict_entry_ids or set()

        self.clearContents()
        self.setRowCount(len(grid.days))
        self.setColumnCount(len(grid.columns))

        col_labels: list[str] = []
        for col in grid.columns:
            if " - " in col.label:
                start_lbl, end_lbl = col.label.split(" - ", 1)
                col_labels.append(f"{start_lbl} -\n{end_lbl}")
            else:
                col_labels.append(col.label)
        self.setHorizontalHeaderLabels(col_labels)
        self.setVerticalHeaderLabels(grid.days)

        for row_idx, day in enumerate(grid.days):
            for col_idx in range(len(grid.columns)):
                cell = grid.cells.get((day, col_idx))
                entries = list(cell.entries) if cell is not None else []
                texts = list(cell.texts) if cell is not None else []
                self._cell_entries[(row_idx, col_idx)] = entries
                self._cell_blocks[(row_idx, col_idx)] = texts

                display_text = "\n────────\n".join(texts) if texts else ""
                item = QTableWidgetItem(display_text)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                item.setFlags(
                    Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                )

                is_conflict = bool(
                    conflict_ids
                    and any(entry.entry_id in conflict_ids for entry in entries)
                )
                bg_hex = (
                    "#FEF2F2"
                    if is_conflict
                    else (
                        _course_pastel(entries[0].course_code)
                        if (color_code and entries)
                        else "#FFFFFF"
                    )
                )
                item.setData(_CONFLICT_ROLE, is_conflict)
                item.setData(_BLOCKS_ROLE, texts)
                item.setData(_BG_HEX_ROLE, bg_hex)
                item.setData(_LOCKED_ROLE, [bool(e.is_locked) for e in entries])

                if is_conflict:
                    self._conflict_coords.add((row_idx, col_idx))

                if entries:
                    tooltip_blocks: list[str] = []
                    for entry, txt in zip(entries, texts):
                        lock_tag = " [LOCKED]" if entry.is_locked else ""
                        tooltip_blocks.append(f"[{entry.entry_id}{lock_tag}]\n{txt}")
                    tooltip = "\n\n".join(tooltip_blocks)
                    if is_conflict:
                        tooltip += "\n\n⚠ Conflict detected on this slot"
                    tooltip += "\n\nDouble-click to edit"
                    item.setToolTip(tooltip)
                else:
                    item.setToolTip(
                        f"{day} ({grid.columns[col_idx].label})\nDouble-click to schedule a class"
                    )

                self.setItem(row_idx, col_idx, item)

        self.horizontalHeader().setFixedHeight(38)
        self._recalculate_layout()
        self._emit_selection_state()

    def edit_selected_cell(self) -> bool:
        """Open the edit flow for the currently selected cell if it has entries."""
        row = self.currentRow()
        col = self.currentColumn()
        if row < 0 or col < 0:
            return False
        entries = self._cell_entries.get((row, col), [])
        if not entries:
            return False
        self._on_cell_double_clicked(row, col)
        return True

    def _on_cell_double_clicked(self, row: int, col: int) -> None:
        entries = self._cell_entries.get((row, col), [])
        if not entries:
            if self._grid is not None and 0 <= row < len(self._grid.days):
                self.empty_cell_activated.emit(self._grid.days[row], col)
            return
        if len(entries) == 1:
            self.cell_edit_requested.emit(entries[0].entry_id)
            return

        labels: list[str] = [
            f"{idx}. {entry.course_code} ({entry.entry_id})"
            for idx, entry in enumerate(entries, start=1)
        ]
        chosen_label, ok = QInputDialog.getItem(
            self,
            "Select Class to Edit",
            "This cell contains multiple entries. Choose one to edit:",
            labels,
            0,
            False,
        )
        if ok and chosen_label in labels:
            chosen_idx = labels.index(chosen_label)
            self.cell_edit_requested.emit(entries[chosen_idx].entry_id)


class CourseLegendWidget(QTableWidget):
    """UIT-style Theory / Practical course summary legend table."""

    HEADERS: tuple[str, ...] = (
        "Course No.",
        "Course Name",
        "C.Hrs",
        "Lec / Practical",
        "Faculty",
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("CourseLegendWidget")
        self.setColumnCount(len(self.HEADERS))
        self.setHorizontalHeaderLabels(list(self.HEADERS))
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setShowGrid(True)
        self.setWordWrap(True)
        self.verticalHeader().setVisible(False)

        header = self.horizontalHeader()
        header.setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)

        self.setStyleSheet(
            """
            QTableWidget#CourseLegendWidget {
                background-color: #FFFFFF;
                gridline-color: #CBD5E1;
                border: 1px solid #94A3B8;
                border-radius: 8px;
                color: #0F172A;
            }
            QTableWidget#CourseLegendWidget::item {
                padding: 3px 8px;
            }
            QTableWidget#CourseLegendWidget QHeaderView::section {
                background-color: #F1F5F9;
                color: #1E293B;
                font-weight: 700;
                font-size: 8.5pt;
                border: none;
                border-bottom: 1px solid #94A3B8;
                border-right: 1px solid #CBD5E1;
                padding: 5px 8px;
            }
            """
        )

    def render_legend(self, rows: list[LegendRow]) -> None:
        """Render Theory and Practical grouped course summary rows."""
        self.clearContents()
        self.clearSpans()
        self.setRowCount(0)

        if not rows:
            return

        grouped: dict[str, list[LegendRow]] = {}
        for row in rows:
            grouped.setdefault(row.category, []).append(row)

        ordered_categories = [
            cat for cat in ("Theory", "Practical") if cat in grouped
        ] + [cat for cat in grouped if cat not in ("Theory", "Practical")]

        bold_font = QFont(self.font())
        bold_font.setBold(True)
        normal_font = QFont(self.font())

        for category in ordered_categories:
            group_row = self.rowCount()
            self.insertRow(group_row)
            self.setSpan(group_row, 0, 1, len(self.HEADERS))
            cat_item = QTableWidgetItem(category)
            cat_item.setFont(bold_font)
            cat_item.setBackground(QBrush(QColor("#F1F5F9")))
            cat_item.setForeground(QBrush(QColor("#1E293B")))
            cat_item.setFlags(
                Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            )
            self.setItem(group_row, 0, cat_item)
            self.setRowHeight(group_row, 24)

            for item_data in grouped[category]:
                r = self.rowCount()
                self.insertRow(r)
                values = (
                    item_data.course_no,
                    item_data.course_name,
                    item_data.credit_hours,
                    item_data.kind,
                    item_data.faculty,
                )
                for col_idx, val in enumerate(values):
                    cell_item = QTableWidgetItem(val)
                    cell_item.setFont(normal_font)
                    cell_item.setToolTip(val)
                    cell_item.setBackground(QBrush(QColor("#FFFFFF")))
                    cell_item.setForeground(QBrush(QColor("#0F172A")))
                    cell_item.setFlags(
                        Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
                    )
                    self.setItem(r, col_idx, cell_item)
                self.resizeRowToContents(r)
                if self.rowHeight(r) < 25:
                    self.setRowHeight(r, 25)
