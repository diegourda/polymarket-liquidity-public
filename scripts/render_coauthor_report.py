"""Render the dated Spanish coauthor notes from their editable manuscript."""
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr
import re

import reportlab
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Paragraph

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "research/audits/2026-11-18-informe-diego.md"
OUTPUT = ROOT / "output/pdf"
LEFT = 56
WIDTH, HEIGHT = A4
TEXT_WIDTH = WIDTH - 2 * LEFT
CITATION = re.compile(r"\[(\d+)\]\[f(\d+)\]")
DATE = "18 de noviembre de 2026"


def linked(text, url):
    return f"<link color='black' href={quoteattr(url)}>{escape(text)}</link>"


def paragraph(canvas, text, top, size, leading, bold=False):
    style = ParagraphStyle("body", fontName="NotaB" if bold else "Nota",
                           fontSize=size, leading=leading, textColor="black")
    para = Paragraph(text, style)
    _, height = para.wrap(TEXT_WIDTH, HEIGHT)
    para.drawOn(canvas, LEFT, top - height)
    return top - height


def render(name, sections, refs, full):
    path = OUTPUT / (name + ".pdf")
    canvas = Canvas(str(path), pagesize=A4, invariant=True, pageCompression=1)
    canvas.setTitle("Incentivos de liquidez en Polymarket International" if full else sections[0][0])
    canvas.setAuthor("Proyecto de incentivos de liquidez")
    numbers = list(refs)
    ref_groups = [numbers[:27], numbers[27:]] if full else []
    total = len(sections) + len(ref_groups)

    def finish_page(n):
        canvas.setFont("Nota", 8.8)
        canvas.drawString(LEFT, 31, "Polymarket International")
        canvas.drawCentredString(WIDTH / 2, 31, DATE)
        canvas.drawRightString(WIDTH - LEFT, 31, f"{n} / {total}")
        canvas.showPage()

    def anchor(title, n):
        canvas.bookmarkPage(f"p{n}")
        canvas.addOutlineEntry(title, f"p{n}", 0)

    def cite(match):
        number, target = match.groups()
        if number != target:
            raise ValueError(f"Mismatched citation {match.group(0)}")
        return linked(f"[{number}]", refs[int(target)][0])

    for n, (title, label, body) in enumerate(sections, 1):
        anchor(title, n)
        y = paragraph(canvas, escape(label), HEIGHT - 43, 9.4, 12) - 7
        y = paragraph(canvas, escape(title), y, 15.5, 19, True) - 12
        for block in body.split("\n\n"):
            heading = block.startswith("### ")
            if heading:
                if "\n" in block:
                    raise ValueError(f"Missing blank line after a heading on page {n}")
                y = paragraph(canvas, escape(block[4:]), y - 3, 11, 14, True) - 4
            else:
                text = CITATION.sub(cite, escape(block))
                y = paragraph(canvas, text, y, 10.6, 14.4) - 7
        if not full:
            chosen = [14, 42, 4] if name.startswith("revision") else [17, 21, 44]
            brief_links = "   ·   ".join(linked(refs[i][1], refs[i][0]) for i in chosen)
            y = paragraph(canvas, brief_links, y - 4, 8.9, 11.8)
        if y < 50:
            raise ValueError(f"Page {n} ({title}) exceeds the text area: {y}")
        finish_page(n)

    for offset, group in enumerate(ref_groups, 1):
        n = len(sections) + offset
        title = f"Fuentes {group[0]} a {group[-1]}"
        anchor(title, n)
        y = paragraph(canvas, "Referencias documentales", HEIGHT - 43, 9.4, 12) - 7
        y = paragraph(canvas, title, y, 15.5, 19, True) - 14
        for i in group:
            url, label = refs[i]
            y = paragraph(canvas, linked(f"[{i}]  {label}", url), y, 10.6, 14.4) - 6
        if y < 50:
            raise ValueError(f"References reach footer on page {n}")
        finish_page(n)
    canvas.save()
    print(f"{path.name}: {total} pages")


def main():
    # Use the same family for the Spanish text, citations and numerals.
    for name, font in (("Nota", "Vera.ttf"), ("NotaB", "VeraBd.ttf")):
        pdfmetrics.registerFont(TTFont(name, str(Path(reportlab.__file__).parent / "fonts" / font)))
    manuscript, bibliography = SOURCE.read_text(encoding="utf-8").split("\n## Referencias documentales\n")
    refs = {int(i): (url, label) for i, url, label in
            re.findall(r'^\[f(\d+)\]: (\S+) "([^"]+)"$', bibliography, re.M)}
    sections = []
    for chapter in manuscript.split("\n## ")[1:]:
        title, label, body = chapter.strip().split("\n\n", 2)
        sections.append((title, label.strip("*"), body))
    if not sections or set(refs) != {int(i) for _, i in CITATION.findall(manuscript)}:
        raise ValueError("Check source references and manuscript headings")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    render("informe-incentivos-polymarket-2026", sections, refs, True)
    render("revision-incentivos-polymarket", sections[:1], refs, False)
    render("propuesta-s2-recompensas-y-ejecuciones", sections[1:2], refs, False)


if __name__ == "__main__":
    main()
