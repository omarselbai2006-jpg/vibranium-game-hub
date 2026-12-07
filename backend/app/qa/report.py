"""Есепті PDF және DOCX пішімінде жасау: python -m app.qa.report"""

import json
import shutil
import tempfile
import threading
from html import escape
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from matplotlib.patches import FancyBboxPatch
from PIL import Image as PILImage
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Frame,
    Image,
    KeepTogether,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)
from reportlab.platypus.tableofcontents import TableOfContents

from app.config import ROOT
from app.qa.report_content import SECTIONS, Block, build_blocks, title_page
from app.qa.summary import REPORTS, build_summary

VIOLET, CYAN, INK, GRID = "#6D35E0", "#0788A5", "#1B1D2A", "#D9DBE6"
TEXT_WIDTH = 16.5 * cm
_lock = threading.Lock()


def _font_files() -> tuple[Path, Path]:
    """Times New Roman, болмаса DejaVu Serif. Екеуінде де қазақ әріптері бар."""
    windows = Path("C:/Windows/Fonts")
    if (windows / "times.ttf").exists():
        return windows / "times.ttf", windows / "timesbd.ttf"
    bundled = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
    return bundled / "DejaVuSerif.ttf", bundled / "DejaVuSerif-Bold.ttf"


# ---------- Графиктер ----------


def _axes(width: float, height: float, columns: int = 1) -> tuple[Any, Any]:
    figure, axes = plt.subplots(1, columns, figsize=(width, height), dpi=170, layout="constrained")
    for axis in axes if columns > 1 else [axes]:
        axis.spines[["top", "right"]].set_visible(False)
        axis.grid(axis="y", color=GRID, linewidth=0.8)
        axis.set_axisbelow(True)
    return figure, axes


def _architecture_chart(path: Path) -> None:
    data = json.loads((ROOT / "docs" / "architecture.json").read_text("utf-8"))
    nodes = {c["id"]: c for c in data["components"]}
    pairs = {(link["from"], link["to"]) for link in data["links"]}
    figure, axis = plt.subplots(figsize=(9, 4.2), dpi=170, layout="constrained")
    axis.set(xlim=(10, 980), ylim=(450, 10))
    axis.axis("off")
    for start, end in sorted(pairs):
        a, b = nodes[start], nodes[end]
        dx, dy = b["x"] - a["x"], b["y"] - a["y"]
        # Көрсеткі қораптың шетінен басталып, келесі қораптың шетінде бітеді (қорап 190 x 68).
        edge = min(100 / abs(dx) if dx else 1, 40 / abs(dy) if dy else 1)
        shift = (10 if dx > 0 else -10) if (end, start) in pairs else 0
        axis.annotate(
            "",
            xy=(b["x"] - dx * edge, b["y"] - dy * edge + shift),
            xytext=(a["x"] + dx * edge, a["y"] + dy * edge + shift),
            arrowprops={
                "arrowstyle": "-|>",
                "color": VIOLET,
                "lw": 1.3,
                "shrinkA": 0,
                "shrinkB": 0,
            },
        )
    for node in nodes.values():
        box = FancyBboxPatch(
            (node["x"] - 95, node["y"] - 34),
            190,
            68,
            boxstyle="round,pad=0,rounding_size=8",
            facecolor="#F1EDFD",
            edgecolor=VIOLET,
            lw=1.4,
            zorder=3,
        )
        axis.add_patch(box)
        style: dict[str, Any] = {"ha": "center", "va": "center", "color": INK, "zorder": 4}
        axis.text(node["x"], node["y"] - 9, node["title"], fontsize=11, weight="bold", **style)
        axis.text(node["x"], node["y"] + 14, node["tech"], fontsize=6.6, **style)
    figure.savefig(path)
    plt.close(figure)


def _tests_chart(summary: dict[str, Any], path: Path) -> None:
    categories = summary["tests"]["categories"][::-1]
    figure, axis = _axes(8, 3.4)
    axis.grid(visible=False)
    bars = axis.barh(
        [c["title"] for c in categories], [c["passed"] for c in categories], color=CYAN, height=0.6
    )
    failed = [c["failed"] for c in categories]
    axis.barh(
        range(len(categories)),
        failed,
        left=[c["passed"] for c in categories],
        color="#C62828",
        height=0.6,
    )
    axis.bar_label(bars, labels=[f"{c['passed']}/{c['total']}" for c in categories], padding=4)
    axis.set_xlabel("Сәтті өткен тест саны")
    figure.savefig(path)
    plt.close(figure)


def _load_charts(stages: list[dict[str, Any]], compare: Path, timeline: Path) -> None:
    users = [str(s["users"]) for s in stages]
    figure, axes = _axes(9, 3.2, 2)
    for axis, key, color, title in (
        (axes[0], "p95_ms", VIOLET, "P95 жауап уақыты, мс"),
        (axes[1], "rps", CYAN, "Секундтағы сұраныс"),
    ):
        axis.bar_label(
            axis.bar(users, [s[key] for s in stages], color=color, width=0.55), padding=3
        )
        axis.set_title(title, fontsize=11)
        axis.set_xlabel("Виртуалды пайдаланушы саны")
    figure.savefig(compare)
    plt.close(figure)

    peak = stages[-1]
    seconds = [p["t"] for p in peak["series"]]
    figure, axes = _axes(9, 3.2, 2)
    axes[0].plot(
        seconds, [p["median"] for p in peak["series"]], color=CYAN, lw=1.6, label="Медиана"
    )
    axes[0].plot(seconds, [p["p95"] for p in peak["series"]], color=VIOLET, lw=1.6, label="P95")
    axes[0].legend(frameon=False)
    axes[0].set_title(f"Жауап уақыты, мс ({peak['users']} пайдаланушы)", fontsize=11)
    cpu = [(p["t"], p["cpu"]) for p in peak["series"] if p["cpu"] is not None]
    axes[1].plot([t for t, _ in cpu], [c for _, c in cpu], color="#B8327A", lw=1.6)
    axes[1].set_title("Сервер CPU жүктемесі, %", fontsize=11)
    for axis in axes:
        axis.set_xlabel("Секунд")
        axis.set_ylim(bottom=0)
    figure.savefig(timeline)
    plt.close(figure)


def _draw_charts(summary: dict[str, Any], folder: Path) -> dict[str, Path]:
    charts = {
        name: folder / f"{name}.png" for name in ("architecture", "tests", "load", "timeline")
    }
    _architecture_chart(charts["architecture"])
    if summary["tests"]["total"]:
        _tests_chart(summary, charts["tests"])
    if summary["load"]:
        _load_charts(summary["load"], charts["load"], charts["timeline"])
    return charts


# ---------- PDF ----------


class _PdfTemplate(BaseDocTemplate):
    def afterFlowable(self, flowable: Any) -> None:
        if getattr(getattr(flowable, "style", None), "name", "") == "h1":
            self.notify("TOCEntry", (0, flowable.getPlainText(), self.page))


def _page_number(canvas: Any, document: Any) -> None:
    if document.page > 1:
        canvas.setFont("Body", 11)
        canvas.drawCentredString(A4[0] / 2, 1.1 * cm, str(document.page))


def write_pdf(blocks: list[Block], target: Path) -> None:
    regular, bold = _font_files()
    pdfmetrics.registerFont(TTFont("Body", regular))
    pdfmetrics.registerFont(TTFont("BodyBold", bold))
    pdfmetrics.registerFontFamily(
        "Body", normal="Body", bold="BodyBold", italic="Body", boldItalic="BodyBold"
    )

    body = ParagraphStyle(
        "p",
        fontName="Body",
        fontSize=13,
        leading=19,
        alignment=TA_JUSTIFY,
        firstLineIndent=1 * cm,
        spaceAfter=6,
    )
    h1 = ParagraphStyle(
        "h1",
        fontName="BodyBold",
        fontSize=16,
        leading=21,
        spaceBefore=16,
        spaceAfter=10,
        keepWithNext=1,
    )
    h2 = ParagraphStyle(
        "h2",
        fontName="BodyBold",
        fontSize=13,
        leading=18,
        spaceBefore=10,
        spaceAfter=5,
        keepWithNext=1,
    )
    bullet = ParagraphStyle(
        "ul", parent=body, firstLineIndent=0, leftIndent=1 * cm, bulletIndent=0.4 * cm, spaceAfter=2
    )
    caption = ParagraphStyle(
        "caption", fontName="Body", fontSize=11, leading=15, alignment=TA_CENTER, spaceAfter=12
    )
    table_title = ParagraphStyle(
        "tt", fontName="Body", fontSize=11, leading=15, spaceBefore=8, spaceAfter=4
    )
    center = ParagraphStyle("center", fontName="Body", fontSize=14, leading=21, alignment=TA_CENTER)
    right = ParagraphStyle("right", parent=center, alignment=TA_RIGHT)

    title = title_page()
    story: list[Any] = [Paragraph(line, center) for line in title["top"]]
    story += [
        Spacer(1, 5 * cm),
        Paragraph(title["kind"], center),
        Spacer(1, 0.8 * cm),
        Paragraph(
            title["project"],
            ParagraphStyle("big", parent=center, fontName="BodyBold", fontSize=26, leading=34),
        ),
        Spacer(1, 0.6 * cm),
        Paragraph(title["topic"], center),
        Spacer(1, 4 * cm),
        *[Paragraph(line, right) for line in title["people"]],
        Spacer(1, 4 * cm),
        Paragraph(title["year"], center),
        PageBreak(),
        Paragraph("Мазмұны", ParagraphStyle("contents", parent=h1)),
    ]
    contents = TableOfContents()
    contents.levelStyles = [ParagraphStyle("toc", fontName="Body", fontSize=13, leading=22)]
    story += [contents, PageBreak()]

    previous = ""
    figures = tables = 0
    for kind, *data in blocks:
        # Тақырып пен кесте басы бет соңында жалғыз қалмайды, ал ұзын кесте беттерге бөлінеді.
        if kind in ("h1", "h2"):
            story.append(CondPageBreak(6 * cm))
        elif kind == "table" and previous not in ("h1", "h2"):
            story.append(CondPageBreak(4 * cm))
        previous = kind
        if kind in ("h1", "h2", "p"):
            story.append(Paragraph(escape(data[0]), {"h1": h1, "h2": h2, "p": body}[kind]))
        elif kind == "ul":
            story += [Paragraph(escape(item), bullet, bulletText="–") for item in data[0]]
            story.append(Spacer(1, 6))
        elif kind == "img":
            figures += 1
            width, height = PILImage.open(data[0]).size
            scale = min(TEXT_WIDTH / width, 11 * cm / height)
            picture = Image(data[0], width * scale, height * scale)
            story.append(
                KeepTogether(
                    [
                        Spacer(1, 6),
                        picture,
                        Paragraph(f"{figures}-сурет. {escape(data[1])}", caption),
                    ]
                )
            )
        elif kind == "table":
            tables += 1
            name, header, rows, shares = data
            size = 7.6 if len(header) > 6 else 10
            cell = ParagraphStyle(
                "cell", fontName="Body", fontSize=size, leading=size * 1.25, splitLongWords=True
            )
            head = ParagraphStyle("head", parent=cell, fontName="BodyBold")
            grid = [[Paragraph(escape(str(h)), head) for h in header]]
            grid += [[Paragraph(escape(str(v)), cell) for v in row] for row in rows]
            table = Table(grid, colWidths=[TEXT_WIDTH * s / 100 for s in shares], repeatRows=1)
            table.setStyle(
                TableStyle(
                    [
                        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#8A8DA0")),
                        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#ECE7FB")),
                        ("VALIGN", (0, 0), (-1, -1), "TOP"),
                        ("LEFTPADDING", (0, 0), (-1, -1), 4),
                        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                        ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
                    ]
                )
            )
            story += [
                Paragraph(f"{tables}-кесте. {escape(name)}", table_title),
                table,
                Spacer(1, 10),
            ]

    document = _PdfTemplate(
        str(target),
        pagesize=A4,
        leftMargin=3 * cm,
        rightMargin=1.5 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title="VIBRANIUM GAME HUB, №8 зертханалық жұмыс",
        author="Селбай Омар",
    )
    frame = Frame(
        document.leftMargin, document.bottomMargin, TEXT_WIDTH, A4[1] - 4 * cm, 0, 0, 0, 0
    )
    document.addPageTemplates(PageTemplate("main", [frame], onPage=_page_number))
    document.multiBuild(story)


# ---------- DOCX ----------


def _field(paragraph: Any, instruction: str, placeholder: str) -> None:
    for kind, text in (
        ("begin", None),
        (None, instruction),
        ("separate", None),
        ("text", placeholder),
        ("end", None),
    ):
        run = paragraph.add_run()
        if kind == "text":
            for number, line in enumerate((text or "").split("\n")):
                if number:
                    run.add_break()
                run.add_text(line)
            continue
        element = OxmlElement("w:instrText" if kind is None else "w:fldChar")
        if kind is None:
            element.set(qn("xml:space"), "preserve")
            element.text = text
        else:
            element.set(qn("w:fldCharType"), kind)
        run._r.append(element)


def _docx_table(document: Any, header: list[str], rows: list[list[Any]], shares: list[int]) -> None:
    size = Pt(7.5 if len(header) > 6 else 10)
    table = document.add_table(rows=1 + len(rows), cols=len(header))
    table.style = "Table Grid"
    table.autofit = False
    widths = [Cm(16.5 * share / 100) for share in shares]
    for column, width in zip(table.columns, widths, strict=True):
        column.width = width
    for number, (row, values) in enumerate(zip(table.rows, [header, *rows], strict=True)):
        for cell, value, width in zip(row.cells, values, widths, strict=True):
            cell.width = width
            paragraph = cell.paragraphs[0]
            paragraph.paragraph_format.first_line_indent = Cm(0)
            paragraph.paragraph_format.space_after = Pt(0)
            paragraph.paragraph_format.line_spacing = 1
            paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
            run = paragraph.add_run(str(value))
            run.font.size = size
            run.bold = number == 0
            if number == 0:
                shade = OxmlElement("w:shd")
                shade.set(qn("w:val"), "clear")
                shade.set(qn("w:fill"), "ECE7FB")
                cell._tc.get_or_add_tcPr().append(shade)
        properties = row._tr.get_or_add_trPr()
        properties.append(OxmlElement("w:cantSplit"))
        if number == 0:
            properties.append(OxmlElement("w:tblHeader"))


def write_docx(blocks: list[Block], target: Path) -> None:
    document = Document()
    document.core_properties.author = "Селбай Омар"
    document.core_properties.title = "VIBRANIUM GAME HUB, №8 зертханалық жұмыс"
    section = document.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin, section.right_margin = Cm(3), Cm(1.5)
    section.top_margin = section.bottom_margin = Cm(2)
    section.different_first_page_header_footer = True
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _field(footer, "PAGE", "2")

    for name, size in (("Normal", 14), ("Heading 1", 16), ("Heading 2", 14)):
        style = document.styles[name]
        style.font.name, style.font.size = "Times New Roman", Pt(size)
        style.font.color.rgb = RGBColor(0, 0, 0)
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        for attribute in list(fonts.attrib):
            if "Theme" in attribute or "theme" in attribute:
                del fonts.attrib[attribute]
        for attribute in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            fonts.set(qn(attribute), "Times New Roman")
        style.paragraph_format.space_after = Pt(6)
    document.styles["Normal"].paragraph_format.line_spacing = 1.15

    def line(text: str, align: Any, size: int = 14, bold: bool = False, before: int = 0) -> None:
        paragraph = document.add_paragraph()
        paragraph.alignment = align
        paragraph.paragraph_format.space_before = Pt(before)
        run = paragraph.add_run(text)
        run.font.size, run.bold = Pt(size), bold

    center, right = WD_ALIGN_PARAGRAPH.CENTER, WD_ALIGN_PARAGRAPH.RIGHT
    title = title_page()
    for text in title["top"]:
        line(text, center)
    line(title["kind"], center, before=130)
    line(title["project"], center, 26, True, before=14)
    line(title["topic"], center)
    for number, text in enumerate(title["people"]):
        line(text, right, before=0 if number else 110)
    line(title["year"], center, before=100)
    document.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    line("Мазмұны", WD_ALIGN_PARAGRAPH.LEFT, 16, True)
    static = "\n".join(f"{n}. {name}" for n, name in enumerate(SECTIONS, 1))
    _field(document.add_paragraph(), r'TOC \o "1-1" \h \z \u', static)
    document.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)

    figures = tables = 0
    for kind, *data in blocks:
        if kind in ("h1", "h2"):
            document.add_heading(data[0], 1 if kind == "h1" else 2)
        elif kind == "p":
            paragraph = document.add_paragraph(data[0])
            paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            paragraph.paragraph_format.first_line_indent = Cm(1)
        elif kind == "ul":
            for item in data[0]:
                document.add_paragraph(item, style="List Bullet")
        elif kind == "img":
            figures += 1
            width, height = PILImage.open(data[0]).size
            document.add_picture(str(data[0]), width=Cm(min(16.5, 11 * width / height)))
            document.paragraphs[-1].alignment = center
            document.paragraphs[-1].paragraph_format.keep_with_next = True
            line(f"{figures}-сурет. {data[1]}", center, 12)
        elif kind == "table":
            tables += 1
            line(f"{tables}-кесте. {data[0]}", WD_ALIGN_PARAGRAPH.LEFT, 12, before=6)
            document.paragraphs[-1].paragraph_format.keep_with_next = True
            _docx_table(document, *data[1:])
            document.add_paragraph().paragraph_format.space_after = Pt(0)
    document.save(str(target))


def build_reports() -> None:
    """Алдымен уақытша бумада жасалады: қате шықса, бұрынғы есеп бүлінбейді."""
    with _lock, tempfile.TemporaryDirectory(prefix="vgh-report-") as name:
        folder = Path(name)
        summary = build_summary()
        # Осы құжаттың өзі 8-критерийдің дәлелі.
        summary["criteria"][-1] |= {"status": "done", "evidence": "PDF және DOCX файлдары дайын"}
        blocks = build_blocks(summary, _draw_charts(summary, folder))
        write_pdf(blocks, folder / "report.pdf")
        write_docx(blocks, folder / "report.docx")
        REPORTS.mkdir(exist_ok=True)
        for file in ("report.pdf", "report.docx"):
            shutil.copyfile(folder / file, REPORTS / file)


if __name__ == "__main__":
    build_reports()
