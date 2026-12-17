"""Turn reports/final_report.md into reports/final_report.pdf.

Usage:
    python src/build_report.py
"""
import re
from pathlib import Path

import markdown
import matplotlib
from fpdf import FPDF

REPORT = Path("reports/final_report.md")
PDF = Path("reports/final_report.pdf")
FONTS = Path(matplotlib.get_data_path()) / "fonts/ttf"  # DejaVu fonts come with matplotlib
PAGE_WIDTH = 480  # image width in pixels, fits between the margins


def to_html(text):
    """Markdown to HTML, adjusted to what the PDF library can draw."""
    html = markdown.markdown(text, extensions=["tables"])
    # Images: the report uses paths relative to reports/, and they must fit the page.
    html = re.sub(r'src="figures/([^"]+)"', rf'width="{PAGE_WIDTH}" src="reports/figures/\1"', html)
    # Formatting tags inside table cells are not supported, so keep only the text.
    html = re.sub(r"<(td|th)([^>]*)>(.*?)</\1>",
                  lambda m: f'<{m[1]} align="left">{re.sub("<[^>]+>", "", m[3])}</{m[1]}>', html)
    # A paragraph inside a list item loses its bullet, so keep only the item's text.
    html = re.sub(r"<li>\s*<p>(.*?)</p>\s*</li>", r"<li>\1</li>", html, flags=re.DOTALL)
    # Italic captions make the next table italic too, so captions are plain text.
    return html.replace("<em>", "").replace("</em>", "")


def main():
    pdf = FPDF(format="letter")
    pdf.set_margin(20)
    for style, name in {"": "DejaVuSans", "B": "DejaVuSans-Bold",
                        "I": "DejaVuSans-Oblique", "BI": "DejaVuSans-BoldOblique"}.items():
        pdf.add_font("DejaVu", style, FONTS / f"{name}.ttf")
        pdf.add_font("DejaVuMono", style, FONTS / "DejaVuSansMono.ttf")
    pdf.set_font("DejaVu", size=9)
    pdf.add_page()
    pdf.write_html(to_html(REPORT.read_text()), font_family="DejaVu", table_line_separators=True)
    pdf.output(str(PDF))
    print(f"Wrote {PDF} ({pdf.page_no()} pages)")


if __name__ == "__main__":
    main()
