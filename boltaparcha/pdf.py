"""The pages of a PDF as pictures. Scanned papers are one picture per page: then that picture is taken as it is."""
from __future__ import annotations

import pypdfium2 as pdfium
import pypdfium2.raw as raw
from PIL import Image

WIDEST = 2480                     # an A4 page at 300 dots per inch


def pages(source):
    """The pages of a file, given as a path or as bytes."""
    doc = pdfium.PdfDocument(source)
    return [doc[i] for i in range(len(doc))]


def rendered(page, dpi=300, grey=False):
    return page.render(scale=dpi / 72, grayscale=grey).to_pil()


def scan(page):
    """The scan itself when the page is nothing but one picture, else None."""
    found = list(page.get_objects(filter=[raw.FPDF_PAGEOBJ_IMAGE], max_depth=3))
    if len(found) != 1 or page.get_rotation():
        return None
    width, height = page.get_size()
    w, h = found[0].get_px_size()
    return found[0].get_bitmap(render=False).to_pil() if h and abs(w / h - width / height) < 0.03 else None


def picture(page):
    """What the reader gets to see of a page: grey, the scan itself or 300 dpi, never wider than needed."""
    img = (scan(page) or rendered(page)).convert("L")
    return img if img.width <= WIDEST else img.resize((WIDEST, round(img.height * WIDEST / img.width)), Image.LANCZOS)
