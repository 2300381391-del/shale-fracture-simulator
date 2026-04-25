from __future__ import annotations

import argparse
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MARKDOWN = ROOT / "docs" / "user-manual-zh.md"
DEFAULT_OUTPUT = Path.home() / "Desktop" / "页岩裂缝微流控模拟器使用说明书.pdf"
FONT_PATHS = [
    Path("C:/Windows/Fonts/NotoSansSC-VF.ttf"),
    Path("C:/Windows/Fonts/msyh.ttc"),
    Path("C:/Windows/Fonts/simhei.ttf"),
    Path("C:/Windows/Fonts/simsun.ttc"),
]


def register_font() -> str:
    for path in FONT_PATHS:
        if path.exists():
            pdfmetrics.registerFont(TTFont("ManualCJK", str(path)))
            return "ManualCJK"
    return "Helvetica"


def esc(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def inline_markup(text: str) -> str:
    text = esc(text)
    text = re.sub(r"`([^`]+)`", r"<font name='Courier'>\1</font>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    return text


def build_styles(font_name: str) -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "ManualTitle",
            parent=base["Title"],
            fontName=font_name,
            fontSize=22,
            leading=30,
            spaceAfter=12,
            textColor=colors.HexColor("#18252d"),
        ),
        "h1": ParagraphStyle(
            "ManualH1",
            parent=base["Heading1"],
            fontName=font_name,
            fontSize=17,
            leading=23,
            spaceBefore=12,
            spaceAfter=8,
            textColor=colors.HexColor("#147b7e"),
        ),
        "h2": ParagraphStyle(
            "ManualH2",
            parent=base["Heading2"],
            fontName=font_name,
            fontSize=13.5,
            leading=19,
            spaceBefore=8,
            spaceAfter=6,
            textColor=colors.HexColor("#18252d"),
        ),
        "body": ParagraphStyle(
            "ManualBody",
            parent=base["BodyText"],
            fontName=font_name,
            fontSize=9.6,
            leading=15,
            spaceAfter=5,
            alignment=TA_LEFT,
        ),
        "bullet": ParagraphStyle(
            "ManualBullet",
            parent=base["BodyText"],
            fontName=font_name,
            fontSize=9.4,
            leading=14,
            leftIndent=14,
            firstLineIndent=-8,
            spaceAfter=3,
        ),
        "code": ParagraphStyle(
            "ManualCode",
            parent=base["Code"],
            fontName="Courier",
            fontSize=8,
            leading=10,
            backColor=colors.HexColor("#f1f4f4"),
            borderPadding=5,
            spaceAfter=7,
        ),
        "table": ParagraphStyle(
            "ManualTable",
            parent=base["BodyText"],
            fontName=font_name,
            fontSize=8.2,
            leading=11,
        ),
    }


def parse_markdown(md: str, styles: dict[str, ParagraphStyle]) -> list:
    story = []
    lines = md.splitlines()
    i = 0
    in_code = False
    code_lines: list[str] = []
    while i < len(lines):
        line = lines[i].rstrip()
        if line.startswith("```"):
            if in_code:
                story.append(Preformatted("\n".join(code_lines), styles["code"]))
                code_lines = []
                in_code = False
            else:
                in_code = True
            i += 1
            continue
        if in_code:
            code_lines.append(line)
            i += 1
            continue
        if not line.strip():
            i += 1
            continue
        if line.startswith("|") and i + 1 < len(lines) and lines[i + 1].startswith("|"):
            table_lines = []
            while i < len(lines) and lines[i].startswith("|"):
                table_lines.append(lines[i])
                i += 1
            table = markdown_table(table_lines, styles)
            if table:
                story.append(table)
                story.append(Spacer(1, 5))
            continue
        if line.startswith("# "):
            story.append(Paragraph(inline_markup(line[2:].strip()), styles["title"]))
        elif line.startswith("## "):
            story.append(Paragraph(inline_markup(line[3:].strip()), styles["h1"]))
        elif line.startswith("### "):
            story.append(Paragraph(inline_markup(line[4:].strip()), styles["h2"]))
        elif line.startswith("- "):
            story.append(Paragraph("• " + inline_markup(line[2:].strip()), styles["bullet"]))
        elif re.match(r"^\d+\.\s+", line):
            story.append(Paragraph(inline_markup(line), styles["bullet"]))
        else:
            story.append(Paragraph(inline_markup(line), styles["body"]))
        if line.startswith("## ") and line[:5] in {"## 7.", "## 12", "## 16"}:
            story.append(Spacer(1, 4))
        i += 1
    return story


def markdown_table(lines: list[str], styles: dict[str, ParagraphStyle]) -> Table | None:
    rows = []
    for line in lines:
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if cells and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells):
            continue
        rows.append([Paragraph(inline_markup(cell), styles["table"]) for cell in cells])
    if not rows:
        return None
    col_count = max(len(row) for row in rows)
    for row in rows:
        while len(row) < col_count:
            row.append(Paragraph("", styles["table"]))
    table = Table(rows, repeatRows=1, hAlign="LEFT")
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e6f2ef")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#18252d")),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5d5")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return table


def footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#66747b"))
    canvas.drawRightString(200 * mm, 10 * mm, f"Page {doc.page}")
    canvas.drawString(15 * mm, 10 * mm, "Shale Fracture Simulator User Manual")
    canvas.restoreState()


def export_pdf(markdown_path: Path, output_path: Path) -> Path:
    font = register_font()
    styles = build_styles(font)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    md = markdown_path.read_text(encoding="utf-8")
    story = parse_markdown(md, styles)
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        rightMargin=14 * mm,
        leftMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=16 * mm,
        title="页岩裂缝微流控模拟器使用说明书",
        author="Shale Fracture Simulator contributors",
    )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Export the Chinese user manual as a PDF.")
    parser.add_argument("--markdown", default=str(DEFAULT_MARKDOWN))
    parser.add_argument("--out", default=str(DEFAULT_OUTPUT))
    args = parser.parse_args()
    out = export_pdf(Path(args.markdown), Path(args.out))
    print(out)


if __name__ == "__main__":
    main()
