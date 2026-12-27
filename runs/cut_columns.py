"""Helper for the baselines: give an ordinary OCR engine the same page geometry our converter uses
(page straightened, columns cut apart), so that the comparison is about reading and not about layout.

  python runs/cut_columns.py cut   <page pictures> <folder for the columns>
  python runs/cut_columns.py join  <texts of the columns> <folder for the pages>
"""
import glob, os, sys
from multiprocessing.dummy import Pool

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def cut(src, dst):
    from PIL import Image
    from boltaparcha.pages import column_boxes, prepare

    def one(f):
        img = prepare(Image.open(f).convert("L"))
        for i, b in enumerate(column_boxes(img), 1):
            img.crop(b).save(os.path.join(dst, f"{os.path.basename(f)[:-4]}-c{i}.jpg"), quality=92)
    with Pool(4) as p:
        p.map(one, sorted(glob.glob(os.path.join(src, "*.jpg"))))


def join(src, dst):
    pages = {}
    for f in sorted(glob.glob(os.path.join(src, "*.txt"))):
        pages.setdefault(os.path.basename(f).rsplit("-c", 1)[0], []).append(open(f, encoding="utf-8").read().strip())
    for page, parts in pages.items():
        open(os.path.join(dst, page + ".txt"), "w", encoding="utf-8", newline="\n").write("\n".join(parts) + "\n")
    print(len(pages), "pages")


if __name__ == "__main__":
    what, src, dst = sys.argv[1:4]
    os.makedirs(dst, exist_ok=True)
    {"cut": cut, "join": join}[what](src, dst)
