"""Official UIT University PDF timetable exporter using ReportLab."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.engine.grid_builder import (
    LegendRow,
    TimetableGrid,
    build_grid,
    build_legend,
)
from src.export.base import TimetableExporter
from src.models.timetable import SchoolDataset, Timetable
from src.paths import resource_path

_HEADER_BG = colors.HexColor("#F2F4F7")
_DAY_COL_WIDTH = 20 * mm
_MARGIN = 10 * mm
_BORDER_WIDTH = 0.8


class UITPDFExporter(TimetableExporter):
    """Render official UIT University timetable PDFs matching the reference sheet."""

    def __init__(
        self,
        page_orientation: str = "LANDSCAPE",
        include_legend_table: bool = True,
    ) -> None:
        """Configure page orientation ('LANDSCAPE' or 'PORTRAIT') and legend table."""
        self.page_orientation = page_orientation
        self.include_legend_table = include_legend_table

    def export(
        self,
        tt: Timetable,
        ds: SchoolDataset,
        out_path: Path | str,
        section_id: str = "",
    ) -> Path:
        """Export one or all sections of a timetable to a formatted PDF document."""
        dest = Path(out_path)
        dest.parent.mkdir(parents=True, exist_ok=True)

        is_landscape = str(self.page_orientation).strip().upper() == "LANDSCAPE"
        pagesize = landscape(A4) if is_landscape else A4

        doc = SimpleDocTemplate(
            str(dest),
            pagesize=pagesize,
            leftMargin=_MARGIN,
            rightMargin=_MARGIN,
            topMargin=_MARGIN,
            bottomMargin=_MARGIN,
            title=f"Time Table: {tt.term_name}",
        )
        usable_width = pagesize[0] - (2 * _MARGIN)
        styles = self._build_styles()
        logo_path = resource_path("src/ui/assets/uitu_logo.png")

        sections = self._resolve_sections(tt, ds, section_id)
        story: list[Any] = []

        if not sections:
            story.extend(
                self._build_header(
                    title=f"Time Table: {tt.term_name}",
                    subtitle="",
                    usable_width=usable_width,
                    logo_path=logo_path,
                    styles=styles,
                )
            )
            story.append(Spacer(1, 8 * mm))
            story.append(Paragraph("No scheduled entries.", styles["empty"]))
        else:
            for idx, sec_id in enumerate(sections):
                if idx > 0:
                    story.append(PageBreak())
                story.extend(
                    self._build_section_page(
                        tt=tt,
                        ds=ds,
                        section_id=sec_id,
                        usable_width=usable_width,
                        logo_path=logo_path,
                        styles=styles,
                    )
                )

        doc.build(story)
        return dest

    @staticmethod
    def _resolve_sections(
        tt: Timetable,
        ds: SchoolDataset,
        section_id: str,
    ) -> list[str]:
        """Return the ordered list of section IDs to render."""
        if section_id:
            return [section_id]
        return sorted({sec for entry in tt.entries if (sec := entry.section_code(ds))})

    @staticmethod
    def _build_styles() -> dict[str, ParagraphStyle]:
        """Create reusable ParagraphStyle instances for the UIT sheet."""
        return {
            "title": ParagraphStyle(
                name="UITTitle",
                fontName="Helvetica-Bold",
                fontSize=10,
                leading=13,
                alignment=TA_CENTER,
                textColor=colors.black,
            ),
            "subtitle": ParagraphStyle(
                name="UITSubtitle",
                fontName="Helvetica-Bold",
                fontSize=11,
                leading=14,
                alignment=TA_CENTER,
                textColor=colors.black,
            ),
            "grid_header": ParagraphStyle(
                name="UITGridHeader",
                fontName="Helvetica-Bold",
                fontSize=7.5,
                leading=9.5,
                alignment=TA_CENTER,
                textColor=colors.black,
            ),
            "day_cell": ParagraphStyle(
                name="UITDayCell",
                fontName="Helvetica",
                fontSize=7.5,
                leading=9.5,
                alignment=TA_CENTER,
                textColor=colors.black,
            ),
            "grid_cell": ParagraphStyle(
                name="UITGridCell",
                fontName="Helvetica-Bold",
                fontSize=6.5,
                leading=8.0,
                alignment=TA_CENTER,
                textColor=colors.black,
            ),
            "legend_header": ParagraphStyle(
                name="UITLegendHeader",
                fontName="Helvetica-Bold",
                fontSize=8.0,
                leading=10.0,
                alignment=TA_LEFT,
                textColor=colors.black,
            ),
            "legend_category": ParagraphStyle(
                name="UITLegendCategory",
                fontName="Helvetica-Bold",
                fontSize=7.5,
                leading=9.5,
                alignment=TA_LEFT,
                textColor=colors.black,
            ),
            "legend_cell": ParagraphStyle(
                name="UITLegendCell",
                fontName="Helvetica",
                fontSize=7.5,
                leading=9.5,
                alignment=TA_LEFT,
                textColor=colors.black,
            ),
            "empty": ParagraphStyle(
                name="UITEmpty",
                fontName="Helvetica-Oblique",
                fontSize=10,
                leading=14,
                alignment=TA_CENTER,
                textColor=colors.HexColor("#4B5563"),
            ),
        }

    def _build_section_page(
        self,
        tt: Timetable,
        ds: SchoolDataset,
        section_id: str,
        usable_width: float,
        logo_path: Path,
        styles: dict[str, ParagraphStyle],
    ) -> list[Any]:
        """Build flowables for a single section page."""
        grid = build_grid(
            tt,
            ds,
            filter_mode="SECTION",
            filter_id=section_id,
            include_empty_days=False,
        )
        flowables: list[Any] = self._build_header(
            title=grid.title,
            subtitle=grid.subtitle,
            usable_width=usable_width,
            logo_path=logo_path,
            styles=styles,
        )
        flowables.append(Spacer(1, 3 * mm))

        if not grid.days or not grid.columns:
            flowables.append(Spacer(1, 6 * mm))
            flowables.append(Paragraph("No scheduled entries.", styles["empty"]))
        else:
            flowables.append(self._build_grid_table(grid, usable_width, styles))

        if self.include_legend_table:
            legend_rows = build_legend(tt, ds, section_id=section_id)
            if legend_rows:
                flowables.append(Spacer(1, 5 * mm))
                flowables.append(
                    self._build_legend_table(legend_rows, usable_width, styles)
                )

        return flowables

    def _build_header(
        self,
        title: str,
        subtitle: str,
        usable_width: float,
        logo_path: Path,
        styles: dict[str, ParagraphStyle],
    ) -> list[Any]:
        """Build top header with optional left-aligned logo and centered titles."""
        logo_flowable: Any = ""
        side_width = 32 * mm

        if logo_path.is_file():
            try:
                img_w, img_h = ImageReader(str(logo_path)).getSize()
                if img_w > 0 and img_h > 0:
                    target_h = 12.5 * mm
                    target_w = target_h * (img_w / img_h)
                    logo_flowable = Image(str(logo_path), width=target_w, height=target_h)
                    side_width = max(target_w + 4 * mm, 32 * mm)
            except OSError:
                logo_flowable = ""

        center_width = max(usable_width - (2 * side_width), 40 * mm)
        center_items: list[Any] = [Paragraph(escape(title), styles["title"])]
        if subtitle:
            center_items.append(Spacer(1, 1.5 * mm))
            center_items.append(Paragraph(escape(subtitle), styles["subtitle"]))

        header_table = Table(
            [[logo_flowable, center_items, ""]],
            colWidths=[side_width, center_width, side_width],
        )
        header_table.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("ALIGN", (0, 0), (0, 0), "LEFT"),
                    ("ALIGN", (1, 0), (1, 0), "CENTER"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        return [header_table]

    def _build_grid_table(
        self,
        grid: TimetableGrid,
        usable_width: float,
        styles: dict[str, ParagraphStyle],
    ) -> Table:
        """Build the weekly period-by-day grid table from a TimetableGrid."""
        header_row: list[Paragraph] = [
            Paragraph("Period/Time<br/>Days", styles["grid_header"])
        ]
        for col in grid.columns:
            if " - " in col.label:
                start_lbl, end_lbl = col.label.split(" - ", 1)
                lbl_html = f"{escape(start_lbl)} -<br/>{escape(end_lbl)}"
            else:
                lbl_html = escape(col.label)
            header_row.append(Paragraph(lbl_html, styles["grid_header"]))

        rows: list[list[Any]] = [header_row]
        for day in grid.days:
            row: list[Any] = [Paragraph(escape(day), styles["day_cell"])]
            for col_idx in range(len(grid.columns)):
                cell = grid.cells.get((day, col_idx))
                if cell is None or not cell.texts:
                    row.append("")
                else:
                    formatted_entries = [
                        escape(text).replace("\n", "<br/>") for text in cell.texts
                    ]
                    divider = '<br/><font size="5" color="#6B7280">────────</font><br/>'
                    cell_html = divider.join(formatted_entries)
                    row.append(Paragraph(cell_html, styles["grid_cell"]))
            rows.append(row)

        col_widths = self._compute_grid_col_widths(grid, usable_width)
        table = Table(rows, colWidths=col_widths, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("GRID", (0, 0), (-1, -1), _BORDER_WIDTH, colors.black),
                    ("BOX", (0, 0), (-1, -1), _BORDER_WIDTH, colors.black),
                    ("BACKGROUND", (0, 0), (-1, 0), _HEADER_BG),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.white),
                    ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
                    ("VALIGN", (0, 1), (-1, -1), "TOP"),
                    ("ALIGN", (0, 0), (-1, -1), "CENTER"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 2.5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 2.5),
                    ("TOPPADDING", (0, 0), (-1, -1), 3.5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                ]
            )
        )
        return table

    @staticmethod
    def _compute_grid_col_widths(
        grid: TimetableGrid,
        usable_width: float,
    ) -> list[float]:
        """Allocate proportional column widths across usable page width."""
        day_width = min(_DAY_COL_WIDTH, usable_width * 0.2)
        if not grid.columns:
            return [usable_width]

        remaining = max(usable_width - day_width, 1.0)
        weights = [1.12 if col.is_lab_block else 1.0 for col in grid.columns]
        total_weight = sum(weights)
        period_widths = [remaining * (w / total_weight) for w in weights]
        return [day_width, *period_widths]

    def _build_legend_table(
        self,
        legend_rows: list[LegendRow],
        usable_width: float,
        styles: dict[str, ParagraphStyle],
    ) -> Table:
        """Build the bottom Course Summary Legend table grouped by Theory/Practical."""
        headers = ["Course No.", "Course Name", "C.Hrs", "Lec / Practical", "Faculty"]
        table_rows: list[list[Any]] = [
            [Paragraph(escape(h), styles["legend_header"]) for h in headers]
        ]

        style_commands: list[tuple[Any, ...]] = [
            ("GRID", (0, 0), (-1, -1), _BORDER_WIDTH, colors.black),
            ("BOX", (0, 0), (-1, -1), _BORDER_WIDTH, colors.black),
            ("BACKGROUND", (0, 0), (-1, 0), _HEADER_BG),
            ("BACKGROUND", (0, 1), (-1, -1), colors.white),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ("RIGHTPADDING", (0, 0), (-1, -1), 4),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]

        grouped: dict[str, list[LegendRow]] = {}
        for row in legend_rows:
            grouped.setdefault(row.category, []).append(row)

        ordered_categories = [
            cat for cat in ("Theory", "Practical") if cat in grouped
        ] + [cat for cat in grouped if cat not in ("Theory", "Practical")]

        for category in ordered_categories:
            group_row_idx = len(table_rows)
            table_rows.append(
                [Paragraph(escape(category), styles["legend_category"]), "", "", "", ""]
            )
            style_commands.append(("SPAN", (0, group_row_idx), (-1, group_row_idx)))
            style_commands.append(
                ("BACKGROUND", (0, group_row_idx), (-1, group_row_idx), _HEADER_BG)
            )

            for item in grouped[category]:
                table_rows.append(
                    [
                        Paragraph(escape(item.course_no), styles["legend_cell"]),
                        Paragraph(escape(item.course_name), styles["legend_cell"]),
                        Paragraph(escape(item.credit_hours), styles["legend_cell"]),
                        Paragraph(escape(item.kind), styles["legend_cell"]),
                        Paragraph(escape(item.faculty), styles["legend_cell"]),
                    ]
                )

        col_widths = [
            usable_width * 0.14,
            usable_width * 0.39,
            usable_width * 0.08,
            usable_width * 0.16,
            usable_width * 0.23,
        ]
        table = Table(table_rows, colWidths=col_widths, repeatRows=1)
        table.setStyle(TableStyle(style_commands))
        return table
