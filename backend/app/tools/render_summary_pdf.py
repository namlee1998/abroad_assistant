from pathlib import Path
import re

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont


ROOT = Path(__file__).resolve().parents[3]
SOURCE = ROOT / "docs" / "AI_ENGINEERING_SENIOR_SUMMARY.md"
OUTPUT = ROOT / "artifacts" / "AI_ENGINEERING_SENIOR_SUMMARY.pdf"


def register_font() -> str:
    candidates = [
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/calibri.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
    ]
    for path in candidates:
        if path.exists():
            name = f"AboardSummary-{path.stem}"
            if name not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(name, str(path)))
            return name
    return "Helvetica"


def escape(value: str) -> str:
    return value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def inline_format(value: str) -> str:
    value = escape(value)
    value = re.sub(r"`([^`]+)`", r"<font name='Courier'>\1</font>", value)
    value = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", value)
    return value


def render() -> None:
    font = register_font()
    styles = getSampleStyleSheet()
    title = ParagraphStyle("TitleVi", parent=styles["Title"], fontName=font, fontSize=20, leading=26, spaceAfter=8)
    h2 = ParagraphStyle("H2Vi", parent=styles["Heading2"], fontName=font, fontSize=14, leading=18, spaceBefore=10, spaceAfter=6)
    body = ParagraphStyle("BodyVi", parent=styles["BodyText"], fontName=font, fontSize=9.5, leading=14, spaceAfter=5)
    bullet = ParagraphStyle("BulletVi", parent=body, leftIndent=8 * mm, firstLineIndent=-4 * mm)
    code = ParagraphStyle("CodeVi", parent=body, fontName="Courier", fontSize=8.5, leading=12, leftIndent=4 * mm, backColor="#f2f2f2")

    document = SimpleDocTemplate(
        str(OUTPUT),
        pagesize=A4,
        rightMargin=16 * mm,
        leftMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title="AI Engineering Senior Summary",
    )

    story = []
    in_code = False
    code_lines: list[str] = []
    for raw in SOURCE.read_text(encoding="utf-8").splitlines():
        line = raw.rstrip()
        if line.startswith("```"):
            if in_code:
                story.append(Paragraph(escape("<br/>".join(code_lines)), code))
                story.append(Spacer(1, 4))
                code_lines = []
                in_code = False
            else:
                in_code = True
            continue
        if in_code:
            code_lines.append(line)
            continue
        if not line:
            story.append(Spacer(1, 4))
            continue
        if line.startswith("# "):
            story.append(Paragraph(inline_format(line[2:]), title))
            continue
        if line.startswith("## "):
            story.append(Paragraph(inline_format(line[3:]), h2))
            continue
        if line.startswith("- "):
            story.append(Paragraph(f"• {inline_format(line[2:])}", bullet))
            continue
        if re.match(r"^\d+\. ", line):
            story.append(Paragraph(inline_format(line), body))
            continue
        story.append(Paragraph(inline_format(line), body))

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document.build(story)
    print(OUTPUT)


if __name__ == "__main__":
    render()
