"""Render the two-page coauthor decision sheet from its English manuscript."""
import re
import argparse
from pathlib import Path
from xml.sax.saxutils import escape

import reportlab
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from render_coauthor_report import HEIGHT, LEFT, OUTPUT, ROOT, WIDTH, linked, paragraph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("edition", choices=["original", "payment-review", "settlement-clock", "current"], nargs="?", default="current")
    edition = parser.parse_args().edition
    suffix = "" if edition == "original" else f"-{edition}"
    source_name = "coauthor-decisions-current" if edition == "current" else f"2026-11-19-coauthor-decisions{suffix}"
    pdf_name = "coauthor-decisions-current" if edition == "current" else f"coauthor-decisions-2026-11-19{suffix}"
    source = ROOT / "research/audits" / f"{source_name}.md"
    title, *pages = source.read_text(encoding="utf8").strip().split("\n\n## ")
    if len(pages) != 2:
        raise ValueError("Expected two review pages")
    for name, file in (("Nota", "Vera.ttf"), ("NotaB", "VeraBd.ttf")):
        pdfmetrics.registerFont(TTFont(name, str(Path(reportlab.__file__).parent / "fonts" / file)))
    OUTPUT.mkdir(parents=True, exist_ok=True)
    pdf = Canvas(str(OUTPUT / f"{pdf_name}.pdf"), pagesize=(WIDTH, HEIGHT),
                 invariant=True, pageCompression=1)
    pdf.setTitle(title.removeprefix("# "))
    pdf.setAuthor("Liquidity Incentives Research Project")
    for n, page in enumerate(pages, 1):
        heading, *blocks = page.strip().split("\n\n")
        top = paragraph(pdf, "Polymarket International   ·   Coauthor review   ·   19 November 2026",
                        HEIGHT - 43, 9, 12) - 9
        top = paragraph(pdf, escape(heading), top, 15, 19, True) - 13
        for block in blocks:
            if block.startswith("### "):
                top = paragraph(pdf, escape(block[4:]), top - 5, 10.6, 14, True) - 5
            else:
                parts = re.split(r"(\[[^\]]+\]\(https?://[^)]+\))", block)
                for i in range(1, len(parts), 2):
                    label, url = parts[i][1:-1].split("](", 1)
                    parts[i] = linked(label, url)
                parts[::2] = [escape(part) for part in parts[::2]]
                top = paragraph(pdf, "".join(parts), top, 10.1, 14) - 8
        if top < 49:
            raise ValueError(f"Page {n} overlaps the footer")
        pdf.setFont("Nota", 8.5)
        pdf.drawString(LEFT, 33, "Research decisions for Diego")
        pdf.drawRightString(WIDTH - LEFT, 33, f"{n} / {len(pages)}")
        pdf.showPage()
    pdf.save()


if __name__ == "__main__":
    main()
