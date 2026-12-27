"""Bad copies of our own model paper: a copy of a copy, scanned coarsely, or a phone photo.   python sample/make_copies.py DPI OUT.pdf [--photo]
copyA 110 dpi, copyB 84, copyC 72, copyD 60, copyE 50, photo: see eval/copies.py, which judges what comes out of them."""
import io, os, sys; import numpy as np; from PIL import Image, ImageFilter
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); sys.path[:0] = [R, os.path.join(R, "eval")]
import pypdfium2 as pdfium
def copy(img, dpi, seed, soft=1.0, cut=172, speckle=0.30):
    rng = np.random.default_rng(seed); w, h = img.size; k = dpi / 200
    a = np.asarray(img.convert("L").filter(ImageFilter.GaussianBlur(soft)), float)
    speck = Image.fromarray((rng.random((h // 3, w // 3)) * 255).astype("uint8")).resize((w, h), Image.BICUBIC); a = a + (np.asarray(speck, float) - 128) * speckle
    a = np.where(a < cut, 25, 238).astype("uint8")                                         # the first copy: black or white
    small = Image.fromarray(a).filter(ImageFilter.GaussianBlur(1.0)).resize((round(w * k), round(h * k)), Image.BILINEAR)
    b = np.asarray(small, float) + rng.normal(0, 9, (small.height, small.width)); b = np.clip((b - 70) * 1.35, 0, 255).astype("uint8")
    buf = io.BytesIO(); Image.fromarray(b).save(buf, "JPEG", quality=38); return Image.open(buf).convert("L")
dpi, out = int(sys.argv[1]), sys.argv[2]; d = pdfium.PdfDocument(os.path.join(R, "sample", "model-paper-scan.pdf")); pages = []
for i in range(len(d)):
    img = d[i].render(scale=200 / 72).to_pil().convert("L")
    if "--photo" in sys.argv:
        from make_photos import photo; img = photo(img, f"copy{i}"); pages.append(img)
    else: pages.append(copy(img, dpi, i, *[float(x) for x in sys.argv[3:6]]))
pages[0].save(out, "PDF", resolution=dpi, save_all=True, append_images=pages[1:]); print(out, len(pages), pages[1].size, os.path.getsize(out) // 1000, "kB")
