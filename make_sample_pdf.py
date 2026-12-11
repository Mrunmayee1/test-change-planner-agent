"""Regenerate sample_data/booking_spec_v2.pdf from the .txt source (needs: pip install reportlab)."""
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfgen import canvas

root = Path(__file__).resolve().parent.parent / "sample_data"
lines = (root / "booking_spec_v2.txt").read_text(encoding="utf-8").splitlines()
pdf = canvas.Canvas(str(root / "booking_spec_v2.pdf"), pagesize=A4)
width, height = A4
y = height - 60
for line in lines:
    bold = line.startswith("REQ-")
    font, size = ("Helvetica-Bold", 12) if bold else ("Helvetica", 10)
    pdf.setFont(font, size)
    if not line.strip():
        y -= 8
        continue
    for part in simpleSplit(line, font, size, width - 120):
        pdf.drawString(60, y, part)
        y -= 15
        if y < 60:
            pdf.showPage()
            y = height - 60
pdf.save()
