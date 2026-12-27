"""A second, harder test: the same pages as if somebody had photographed them with a phone and sent them on by messenger.

The page lies on a table, is a little bent and seen at an angle, a shadow falls on it, the picture is slightly out of focus,
and the messenger has made it 1600 pixels high. Everything is drawn from a fixed seed per page, so the pictures are always the same.

  python eval/make_photos.py PAGES_FOLDER OUT_FOLDER
"""
import glob, hashlib, io, os, sys

import numpy as np
from PIL import Image, ImageFilter

HIGH = 1600


def photo(img: Image.Image, name: str) -> Image.Image:
    rng = np.random.default_rng(int(hashlib.sha1(("photo " + name).encode()).hexdigest()[:12], 16))
    img = img.convert("L")
    work = 2200 / img.height                                     # the camera sees more than the messenger keeps
    img = img.resize((round(img.width * work), 2200), Image.LANCZOS)
    w, h = img.size
    W, H = round(w * 1.10), round(h * 1.08)
    # where the four corners of the page lie in the photo
    dx, dy = w * 0.035, h * 0.022
    cx, cy = (W - w) / 2, (H - h) / 2
    corners = np.array([[cx, cy], [cx + w, cy], [cx + w, cy + h], [cx, cy + h]], float) + rng.uniform(-1, 1, (4, 2)) * [dx, dy]
    turn = np.radians(rng.uniform(-1.6, 1.6)); mid = corners.mean(0)
    corners = (corners - mid) @ np.array([[np.cos(turn), np.sin(turn)], [-np.sin(turn), np.cos(turn)]]) + mid
    back = _homography(corners, np.array([[0, 0], [w, 0], [w, h], [0, h]], float))
    bend, side = rng.uniform(0.004, 0.011) * h * rng.choice([-1, 1]), rng.uniform(0.35, 0.65)

    def source(x, y):
        p = back @ np.stack([x, y, np.ones_like(x)])
        sx, sy = p[0] / p[2], p[1] / p[2]
        return sx, sy + bend * np.sin(np.pi * np.clip(sx / w, 0, 1) ** (np.log(0.5) / np.log(side)))
    nx, ny = 28, 40
    xs, ys = np.linspace(0, W, nx + 1).round().astype(int), np.linspace(0, H, ny + 1).round().astype(int)
    gx, gy = np.meshgrid(xs, ys)
    sx, sy = source(gx.ravel().astype(float), gy.ravel().astype(float))
    sx, sy = sx.reshape(gx.shape), sy.reshape(gy.shape)
    mesh = []
    for j in range(ny):
        for i in range(nx):
            quad = [sx[j, i], sy[j, i], sx[j + 1, i], sy[j + 1, i], sx[j + 1, i + 1], sy[j + 1, i + 1], sx[j, i + 1], sy[j, i + 1]]
            mesh.append(((int(xs[i]), int(ys[j]), int(xs[i + 1]), int(ys[j + 1])), tuple(float(v) + 40 for v in quad)))
    table = int(rng.integers(60, 120))
    framed = Image.new("L", (w + 80, h + 80), table); framed.paste(img, (40, 40))
    out = np.asarray(framed.transform((W, H), Image.MESH, mesh, Image.BICUBIC, fillcolor=table), dtype=np.float32)
    # light from one side, and the soft shadow of the phone
    y, x = np.mgrid[0:H, 0:W].astype(np.float32); x /= W; y /= H
    a = rng.uniform(0, 2 * np.pi)
    light = 0.86 + 0.13 * (np.cos(a) * (x - 0.5) + np.sin(a) * (y - 0.5)) * 2
    px, py, r = rng.uniform(0.1, 0.9), rng.uniform(0.55, 1.05), rng.uniform(0.25, 0.42)
    light *= 1 - rng.uniform(0.28, 0.45) / (1 + np.exp((np.hypot((x - px) * 0.8, y - py) - r) * 26))
    out = out * light
    soft = Image.fromarray(out.clip(0, 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(float(rng.uniform(1.0, 1.7))))
    small = soft.resize((round(W * HIGH / H), HIGH), Image.LANCZOS)
    noisy = np.asarray(small, dtype=np.float32) + rng.normal(0, rng.uniform(3, 6), (small.height, small.width))
    buf = io.BytesIO()
    Image.fromarray(noisy.clip(0, 255).astype(np.uint8)).save(buf, "JPEG", quality=int(rng.integers(52, 70)))
    return Image.open(io.BytesIO(buf.getvalue()))


def _homography(a, b):
    rows = []
    for (x, y), (u, v) in zip(a, b):
        rows += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -v * x, -v * y]]
    return np.append(np.linalg.solve(np.array(rows), b.ravel()), 1).reshape(3, 3)


if __name__ == "__main__":
    src, dst = sys.argv[1:3]
    os.makedirs(dst, exist_ok=True)
    for f in sorted(glob.glob(os.path.join(src, "*.jpg"))):
        name = os.path.basename(f)[:-4]
        p = photo(Image.open(f), name)
        buf = io.BytesIO(); p.save(os.path.join(dst, name + ".jpg"), quality=88)
    print(len(glob.glob(os.path.join(dst, "*.jpg"))), "photos in", dst)
