"""Creo Keys cheat sheet on 3x3 inch post-its: an A4 PDF with four 76.2 mm squares (Drawing, Part, Assembly, Sketch)
in a 2 x 2 block from the top-left corner of the page.

How to print: print once on plain paper (light grey outlines show where the post-its go), stick a post-it on each
square with its glue strip at the top, put the sheet back in the printer the same way round, print again at
"Actual size" (not "Fit to page").

Usage: python tools/postit.py [config.pro] [out.pdf]   (needs reportlab: pip install reportlab)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas
from creokeys import build

SQ = 76.2 * mm          # standard 3 x 3 inch post-it
PAD = 5 * mm            # most printers can't print the outer 3-4 mm
ORDER = ["drawing", "part", "assembly", "sketch"]
SHORT = {"Sketch OK (done)": "Sketch OK", "Reference dimension": "Reference dim", "Remove (flexible)": "Remove",
         "Open selected part": "Open part"}


def columns(rows):
    """Left: single letters and q/c/e/s/w keys. Right: x keys. Same first letter stays together."""
    rank = lambda k: (0 if len(k) == 1 else 1, k[0], k)
    left = sorted([r for r in rows if not r[0].startswith("x")], key=lambda r: rank(r[0]))
    right = sorted([r for r in rows if r[0].startswith("x")], key=lambda r: rank(r[0]))
    return left, right


def card(c, x0, y_top, title, rows):
    # outline (light, so a second print over the post-it edge doesn't show much)
    c.setStrokeGray(0.8)
    c.setLineWidth(0.3)
    c.setDash(2, 2)
    c.rect(x0, y_top - SQ, SQ, SQ)
    c.setDash()
    ix, iy, iw = x0 + PAD, y_top - PAD, SQ - 2 * PAD
    c.setFillGray(0)
    c.setFont("Helvetica-Bold", 13)
    c.drawString(ix, iy - 11, title.upper())
    c.setFont("Helvetica", 6.5)
    c.setFillGray(0.4)
    c.drawRightString(ix + iw, iy - 11, "Creo Keys")
    c.setStrokeGray(0)
    c.setLineWidth(0.6)
    c.line(ix, iy - 14.5, ix + iw, iy - 14.5)
    left, right = columns(rows)
    n = max(len(left), len(right), 1)
    avail = (SQ - 2 * PAD) - 18
    step = min(avail / n, 14)
    fs = min(9.5, step * 0.78)
    colw = (iw - 3 * mm) / 2
    keyw = stringWidth("WW", "Helvetica-Bold", fs) + 2.2 * mm
    for ci, col in enumerate((left, right)):
        cx = ix + ci * (colw + 3 * mm)
        y = iy - 18 - step * 0.78
        for k, label in col:
            c.setFillGray(0)
            c.setFont("Helvetica-Bold", fs)
            c.drawString(cx, y, k.upper())
            size = fs
            while stringWidth(label, "Helvetica", size) > colw - keyw and size > 5:
                size -= 0.25
            c.setFont("Helvetica", size)
            c.drawString(cx + keyw, y, label)
            y -= step
    if True:
        c.setStrokeGray(0.75)
        c.setLineWidth(0.3)
        c.line(ix + colw + 1.5 * mm, iy - 17, ix + colw + 1.5 * mm, y_top - SQ + PAD)


def make(config_paths, out_pdf, layout=None):
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    r = build.build(layout or os.path.join(root, "keys.json"), config_paths, os.path.join(os.path.dirname(out_pdf) or ".", "_postit_modes"))
    W, H = A4
    c = canvas.Canvas(out_pdf, pagesize=A4)
    c.setTitle("Creo Keys post-it cheat sheet")
    for i, m in enumerate(ORDER):
        rows = r["table"][m]
        rows = [(k, SHORT.get(l, l)) for k, l in rows]
        col, row = i % 2, i // 2
        card(c, col * SQ, H - row * SQ, r["titles"][m], rows)
    # instructions below the squares
    c.setFillGray(0.35)
    c.setFont("Helvetica", 9)
    y = H - 2 * SQ - 12 * mm
    for line in ("1. Print this page on plain paper at Actual size (100%, not Fit to page).",
                 "2. Stick a 3 x 3 in (76 x 76 mm) post-it on each dashed square, glue strip at the top.",
                 "3. Put the sheet back in the printer the same way round and print again.",
                 "Same keys, different job in each mode. Creo Keys switches them when you change window or open Sketcher."):
        c.drawString(12 * mm, y, line)
        y -= 5.5 * mm
    c.showPage()
    c.save()
    return out_pdf


if __name__ == "__main__":
    from creokeys import creoinfo
    cfg = sys.argv[1:2] or creoinfo.default_config_paths()     # only used by modes with keep_config_pro
    print(make(cfg, sys.argv[2] if len(sys.argv) > 2 else "creo-keys-postits.pdf"))
