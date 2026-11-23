#!/usr/bin/env python3
"""Makes the ground of the world duz_alan (tez/sim/models/zemin): grass with a dirt path where the person walks on
the route takip_testi.

    python3 tez/sim/zemin_uret.py <record of the walked route .csv> [<folder of the model> [<folder of the photos>]]

The folder of the model is tez/sim/models/zemin if none is given; the model is named after it (model://<folder>).
The photos are read from tez/sim/models/zemin/kaynak if no folder is given for them.

A real field is not one photo repeated every 1.4 m, and a trodden path is not a strip with a clean edge. The ground
is therefore painted into pictures, one for every 24 m x 24 m piece of the 120 m x 120 m around the route:

    - four photos of ground are mixed: dense grass, lighter and drier grass, worn grass, bare earth;
    - where each one shows is decided by smooth random patterns ("noise"): broad areas of lighter grass, worn
      patches, and the path: bare earth on the path, fading into a strip of worn grass on both sides, with an edge
      that wanders in and out;
    - every photo is laid in small cells, each turned and shifted at random and blended with its neighbours, so
      that the photo's own repeat does not show from above.

Outside the 120 m x 120 m the ground is one picture of 48 m that repeats (seen from far away only). The two do not
look alike (the outer picture has no worn patches and its broad patterns are other ones), so where they met a
straight edge showed. Between them is therefore a band, BLEND m wide and cut into pieces like the detailed area:
at its inner edge it is the detailed ground going on, at its outer edge it is the outer picture pixel for pixel,
and in between the one fades into the other along a line that wanders. The pieces of the detailed area are not
touched by it.

The recorded route is a file written by gercek_degerler.py while the person walked the route once (columns
person_x, person_y, route). The same numbers always give the same pictures. The steps are in
tez/sim/models/zemin/KAYNAK.md.

The recipe is the one of the earlier simulation of this project (its world "cayir"), without the trees.
"""

import csv
import math
import pathlib
import sys

import numpy as np
from PIL import Image

SEED = 3  # the random patterns; another number gives another field
ROUTE = "takip_testi"  # the route whose walked way becomes the dirt path (other rows of the record are left out)
CENTRE = (30.0, 18.0)  # [m] middle of the detailed area: the middle of the route takip_testi
SIZE = 120.0  # [m] side of the detailed area
WHOLE = 500.0  # [m] side of the whole ground
PATH_WIDTH = 3.2  # [m]
PIECE = 24.0  # [m] side of one piece of the detailed area
PIECE_PIXELS = 2048  # one picture: 1.19 cm for every pixel, about what the camera of the drone resolves from 10 m
MARGIN = 16  # [pixels] every picture also holds this much of its neighbours, or thin seams show between them
FAR = 48.0  # [m] side of the repeating picture of the ground outside the detailed area
FAR_PIXELS = 1680
BLEND = 8.0  # [m] width of the band around the detailed area; an even number of metres (whole COARSE steps)
SEAM = 0.15  # how wide neighbouring cells of a photo blend into each other (share of a cell)
COARSE = 8  # [pixels] the noise is worked out this coarsely and filled in between
JPEG_QUALITY = 90

# The photos: file, its real size [m], the mean colour it is brought to, and a number that sets its random pattern.
# The mean colours are those of the earlier simulation times 1.37: the grass of this simulation is that much lighter.
PHOTOS = {
    "grass": ("Grass001_1K-JPG_Color.jpg", 1.4, (0.411, 0.548, 0.247), 0),
    "light_grass": ("Grass004_1K-JPG_Color.jpg", 1.4, (0.548, 0.617, 0.274), 1),
    "worn": ("Ground037_1K-JPG_Color.jpg", 2.1, (0.493, 0.493, 0.301), 2),
    "earth": ("dry_mud_field_001_diff_1k.jpg", 3.0, (0.548, 0.466, 0.356), 4),
}


# --- the path ------------------------------------------------------------------------------------------------------


def route_points(record: str) -> np.ndarray:
    """The walked route ROUTE as points about one metre apart, from the record of gercek_degerler.py."""
    rows = [r for r in csv.DictReader(open(record)) if r["route"] == ROUTE]
    if not rows:
        sys.exit(
            f"Kayıtta {ROUTE} rotasının satırı yok: {record}\nKaydı insan {ROUTE} rotasını yürürken "
            "alın (tez/sim/models/zemin/KAYNAK.md, yeniden üretme adımları)."
        )
    points = [(float(r["person_x"]), float(r["person_y"])) for r in rows]
    kept = [points[0]]
    for p in points[1:]:
        if math.dist(kept[-1], p) >= 1.0:
            kept.append(p)
    kept.append(points[-1])
    return np.array([[float(f"{x:.2f}"), float(f"{y:.2f}")] for x, y in kept])  # to the centimetre


def smooth_line(pts: np.ndarray, step: float = 0.25) -> np.ndarray:
    """A smooth curve through the points (Catmull-Rom), as points about every `step` metres."""
    p = np.vstack([2 * pts[0] - pts[1], pts, 2 * pts[-1] - pts[-2]])
    out = []
    for i in range(1, len(p) - 2):
        n = max(2, int(np.hypot(*(p[i + 1] - p[i])) / step))
        s = np.linspace(0, 1, n, endpoint=False)[:, None]
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        out.append(
            0.5
            * (2 * p1 + (-p0 + p2) * s + (2 * p0 - 5 * p1 + 4 * p2 - p3) * s**2 + (-p0 + 3 * p1 - 3 * p2 + p3) * s**3)
        )
    out.append(pts[-1:])
    return np.vstack(out)


def path_distance(line: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Distance [m] from each point to the edge of the path: negative on the path, positive on the grass."""
    q = np.stack([x.ravel(), y.ravel()], axis=1)
    a, b = line[:-1], line[1:]
    ab = b - a
    ab2 = np.maximum((ab**2).sum(axis=1), 1e-12)
    d = np.full(len(q), np.inf)
    for k in range(0, len(a), 256):  # in portions, to keep the arrays small
        s = slice(k, k + 256)
        t = np.clip(((q[:, None, :] - a[None, s]) * ab[None, s]).sum(axis=2) / ab2[None, s], 0, 1)
        nearest = a[None, s] + t[..., None] * ab[None, s]
        d = np.minimum(d, np.sqrt(((q[:, None, :] - nearest) ** 2).sum(axis=2)).min(axis=1))
    return d.reshape(x.shape) - PATH_WIDTH / 2


# --- noise: smooth random patterns ------------------------------------------------------------------------------------


def scramble(ix: np.ndarray, iy: np.ndarray, seed: int) -> np.ndarray:
    """A number between 0 and 1 for every pair of whole numbers; always the same for the same pair and seed."""
    m = np.uint64(0xFFFFFFFF)
    h = (ix.astype(np.int64).astype(np.uint64) * np.uint64(0x27D4EB2D)) & m
    h = (h ^ (iy.astype(np.int64).astype(np.uint64) * np.uint64(0x165667B1))) & m
    h = (h + np.uint64((seed * 0x9E3779B9) & 0xFFFFFFFF)) & m
    for mult in (0x2C1B3C6D, 0x297A2D39):
        h = (h ^ (h >> np.uint64(15))) & m
        h = (h * np.uint64(mult)) & m
    h = h ^ (h >> np.uint64(15))
    return h.astype(np.float64) / 4294967296.0


def bumps(x: np.ndarray, y: np.ndarray, size: float, seed: int, period: float | None = None) -> np.ndarray:
    """Smooth noise between -1 and 1 with bumps about `size` metres apart; repeats every `period` metres if given."""
    n = max(1, round(period / size)) if period else None
    if n:
        size = period / n  # a whole number of bumps in one period
    gx, gy = x / size, y / size
    ix, iy = np.floor(gx), np.floor(gy)
    fx, fy = gx - ix, gy - iy
    ux, uy = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10)

    def corner(dx: int, dy: int) -> np.ndarray:
        cx, cy = ix + dx, iy + dy
        if n:
            cx, cy = np.mod(cx, n), np.mod(cy, n)
        return scramble(cx, cy, seed)

    top = corner(0, 0) * (1 - ux) + corner(1, 0) * ux
    bottom = corner(0, 1) * (1 - ux) + corner(1, 1) * ux
    return 2 * (top * (1 - uy) + bottom * uy) - 1


def noise(
    x: np.ndarray, y: np.ndarray, size: float, seed: int, layers: int = 3, period: float | None = None
) -> np.ndarray:
    """Bumps of several sizes on top of each other (each layer half as large and half as strong)."""
    total, strength, norm = np.zeros_like(x), 1.0, 0.0
    for k in range(layers):
        total += strength * bumps(x, y, size / 2**k, seed + 1013 * k, period)
        norm += strength * strength
        strength *= 0.5
    return total / math.sqrt(norm) * 1.7


def ramp(start: float, end: float, v: np.ndarray) -> np.ndarray:
    """0 at `start`, 1 at `end`, smooth in between."""
    t = np.clip((v - start) / (end - start), 0, 1)
    return t * t * (3 - 2 * t)


# --- the photos -----------------------------------------------------------------------------------------------------


class Photo:
    """One photo of ground at the size it has in the pictures, turned four ways.

    A photo is a little darker in one corner than in another; repeated, that shows as a grid from above. These
    broad differences are taken out, and the photo is brought to its mean colour."""

    def __init__(
        self,
        file: pathlib.Path,
        size: float,
        mean: tuple[float, float, float],
        metres_per_pixel: float,
        pixels: int | None = None,
    ) -> None:
        n = pixels or max(8, round(size / metres_per_pixel))
        a = np.asarray(Image.open(file).convert("RGB").resize((n, n), Image.LANCZOS), dtype=np.float64) / 255.0
        f = np.fft.fftfreq(n)
        low = np.exp(-2 * (np.pi * n / 4) ** 2 * (f[:, None] ** 2 + f[None, :] ** 2))
        blurred = np.real(np.fft.ifft2(np.fft.fft2(a, axes=(0, 1)) * low[..., None], axes=(0, 1)))
        a = (a - blurred) + a.mean(axis=(0, 1))
        a = a * (np.array(mean) / a.mean(axis=(0, 1)))
        self.n = n
        self.turned = np.stack([np.rot90(a, k) for k in range(4)]).astype(np.float32)

    def laid(self, gx: np.ndarray, gy: np.ndarray, seed: int, period: int | None = None) -> np.ndarray:
        """The colour at the pixels (gx to the east, gy to the north). The ground is cut into cells about 0.7 photos
        wide; each cell shows the photo turned by a random quarter turn and shifted at random, and neighbouring
        cells blend over a narrow seam."""
        m = max(1, round(period / (0.7 * self.n))) if period else None
        cell = period / m if m else 0.7 * self.n
        out = 0.0
        cols, rows = gx / cell, gy / cell
        i0, j0 = np.floor(cols).astype(np.int64), np.floor(rows).astype(np.int64)
        sx, sy = ramp(0.5 - SEAM, 0.5 + SEAM, cols - i0), ramp(0.5 - SEAM, 0.5 + SEAM, rows - j0)
        ci = np.arange(i0.min(), i0.max() + 2)
        cj = np.arange(j0.min(), j0.max() + 2)
        ci_grid, cj_grid = np.meshgrid(np.mod(ci, m) if m else ci, np.mod(cj, m) if m else cj)
        turn = (scramble(ci_grid, cj_grid, seed) * 4).astype(np.int64)
        shift_x = (scramble(ci_grid, cj_grid, seed + 1) * self.n).astype(np.int64)
        shift_y = (scramble(ci_grid, cj_grid, seed + 2) * self.n).astype(np.int64)
        for di, wx in ((0, 1 - sx), (1, sx)):
            for dj, wy in ((0, 1 - sy), (1, sy)):
                a = (i0 + di - ci[0])[None, :]
                b = (j0 + dj - cj[0])[:, None]
                r = np.mod(-gy[:, None] + shift_y[b, a], self.n)
                c = np.mod(gx[None, :] + shift_x[b, a], self.n)
                out = out + self.turned[turn[b, a], r, c] * (wy[:, None] * wx[None, :])[..., None]
        return out


def fill_in(coarse: np.ndarray, step: int, rows: int, columns: int) -> np.ndarray:
    """A field worked out every `step` pixels, filled in to rows x columns pixels."""

    def weights(size: int, m: int) -> np.ndarray:
        pos = (np.arange(size) + 0.5) / step
        i0 = np.clip(np.floor(pos).astype(int), 0, m - 2)
        f = (pos - i0)[:, None]
        w = np.zeros((size, m))
        w[np.arange(size), i0] = 1 - f[:, 0]
        w[np.arange(size), i0 + 1] = f[:, 0]
        return w

    return weights(rows, coarse.shape[0]) @ coarse @ weights(columns, coarse.shape[1]).T


# --- painting ---------------------------------------------------------------------------------------------------------


def paint(
    photos: dict[str, Photo],
    line: np.ndarray,
    x0: float,
    y0: float,
    size: tuple[float, float],
    pixels: tuple[int, int],
    detailed: bool = True,
) -> np.ndarray:
    """The picture of the rectangle of ground [x0, x0 + width] x [y0, y0 + height], size = (width, height), with
    pixels = (columns, rows); the first row is its north edge. Outside the detailed area (detailed = False) there is
    only grass, and the picture (then a square) repeats."""
    (width, height), (columns, rows) = size, pixels
    cx = x0 + np.arange(columns // COARSE + 1) * COARSE * width / columns
    cy = y0 + height - np.arange(rows // COARSE + 1) * COARSE * height / rows
    x, y = np.meshgrid(cx, cy)
    period = None if detailed else width

    # how much of each kind of ground shows where
    light = ramp(-0.6, 0.9, noise(x, y, 18.0, SEED + 101, 3, period))  # broad areas of lighter grass
    worn = 0.7 * ramp(0.9, 1.7, noise(x, y, 7.0, SEED + 202, 4, period))  # worn patches
    tone = 0.09 * noise(x, y, 30.0, SEED + 303, 3, period) + 0.04 * noise(x, y, 4.0, SEED + 404, 2, period)
    if detailed:
        edge = path_distance(line, x, y) + 0.25 * noise(x, y, 1.5, SEED + 505, 2)  # the edge wanders in and out
        earth = ramp(0.15, -0.25, edge)  # bare earth on the path
        beside = ramp(1.2, 0.0, edge) * (1 - earth)  # the worn strip along the path

    def full(field: np.ndarray) -> np.ndarray:
        return fill_in(field, COARSE, rows, columns).astype(np.float32)

    metres_per_pixel = width / columns
    gx = round(x0 / metres_per_pixel) + np.arange(columns)
    gy = round((y0 + height) / metres_per_pixel) - np.arange(rows)
    repeat = None if detailed else columns

    def laid(name: str) -> np.ndarray:
        return photos[name].laid(gx, gy, SEED + 7919 * PHOTOS[name][3], repeat)

    picture = laid("grass")
    layers = [("light_grass", 0.85 * full(light))]
    if detailed:
        layers += [("worn", full(worn)), ("worn", 0.8 * full(beside)), ("earth", full(earth))]
    for name, share in layers:
        if share.max() > 0.002:  # most pieces have no path
            picture = picture + (laid(name) - picture) * share[..., None]
    picture = picture * (1 + full(tone))[..., None]
    return (np.clip(picture, 0, 1) * 255 + 0.5).astype(np.uint8)


def into_far(
    picture: np.ndarray,
    far: np.ndarray,
    x0: float,
    y0: float,
    size: tuple[float, float],
    detailed_area: tuple[float, float, float, float],
) -> np.ndarray:
    """A piece of the band around the detailed area: picture, painted as detailed ground over the rectangle that
    paint() was given (x0, y0, size), fades into far, the outer picture as it lies on the ground (FAR m, repeating
    from the origin of the world), with the distance from detailed_area = (west, south, east, north) [m].

    On the edge of the detailed area the picture stays as it is; BLEND m away from it, it is the outer picture,
    read between its pixels as the graphics card reads it, so that neither edge of the band shows. In between, the
    line along which the two are mixed half and half wanders by a few metres, so that the band is not a straight
    strip either."""
    rows, columns = picture.shape[:2]
    metres_per_pixel = size[0] / columns
    x = (round(x0 / metres_per_pixel) + np.arange(columns) + 0.5) * metres_per_pixel  # middles of the pixels
    y = (round((y0 + size[1]) / metres_per_pixel) - np.arange(rows) - 0.5) * metres_per_pixel
    gx, gy = np.meshgrid(x, y)
    west, south, east, north = detailed_area
    away = np.hypot(np.maximum(np.maximum(west - gx, gx - east), 0), np.maximum(np.maximum(south - gy, gy - north), 0))
    t = np.clip(away / BLEND, 0, 1)
    # the wandering, in bends of up to some 12 m; it fades out towards both edges of the band (and so does its
    # slope), so that along the straight edge of the detailed area the mixing always starts gently
    t = t + 0.45 * noise(gx, gy, 12.0, SEED + 606, 3) * np.sin(np.pi * t) ** 2
    share = ramp(0.0, 1.0, t)[..., None]

    n = far.shape[0]
    col, row = np.mod(x / FAR * n - 0.5, n), np.mod(-y / FAR * n - 0.5, n)  # the first row of far is its north edge
    c0, r0 = np.floor(col), np.floor(row)
    fc, fr = (col - c0)[None, :, None], (row - r0)[:, None, None]
    c0, r0 = c0.astype(np.int64) % n, r0.astype(np.int64) % n
    c1, r1 = (c0 + 1) % n, (r0 + 1) % n
    f = far.astype(np.float32)
    seen = (f[np.ix_(r0, c0)] * (1 - fc) + f[np.ix_(r0, c1)] * fc) * (1 - fr) + (
        f[np.ix_(r1, c0)] * (1 - fc) + f[np.ix_(r1, c1)] * fc
    ) * fr
    mixed = picture.astype(np.float32) * (1 - share) + seen * share
    return (np.clip(mixed, 0, 255) + 0.5).astype(np.uint8)


# --- the model --------------------------------------------------------------------------------------------------------


def rectangle_mesh(
    x0: float, y0: float, x1: float, y1: float, u: tuple[float, float] = (0.0, 1.0), v: tuple[float, float] = (0.0, 1.0)
) -> str:
    """An OBJ mesh of the rectangle [x0, x1] x [y0, y1] at height 0, facing up; the picture spans u[0] ... u[1] from
    west to east and v[0] ... v[1] from south to north."""
    return (
        f"v {x0:.3f} {y0:.3f} 0\nv {x1:.3f} {y0:.3f} 0\nv {x1:.3f} {y1:.3f} 0\nv {x0:.3f} {y1:.3f} 0\n"
        f"vt {u[0]:.6f} {v[0]:.6f}\nvt {u[1]:.6f} {v[0]:.6f}\nvt {u[1]:.6f} {v[1]:.6f}\nvt {u[0]:.6f} {v[1]:.6f}\n"
        "vn 0 0 1\nf 1/1/1 2/2/1 3/3/1\nf 1/1/1 3/3/1 4/4/1\n"
    )


def band_pieces(ax: float, ay: float) -> list[tuple[str, tuple[float, float, float, float]]]:
    """The pieces (name, (west, south, east, north)) of the band around the detailed area whose south-west corner is
    ax, ay: along every side one piece beside every piece of the detailed area; the corners go with the north and
    south pieces."""
    n = round(SIZE / PIECE)
    pieces = []
    for i in range(n):
        x0 = ax + i * PIECE - (BLEND if i == 0 else 0.0)
        x1 = ax + (i + 1) * PIECE + (BLEND if i == n - 1 else 0.0)
        pieces.append((f"zemin_gecis_guney_{i}", (x0, ay - BLEND, x1, ay)))
        pieces.append((f"zemin_gecis_kuzey_{i}", (x0, ay + SIZE, x1, ay + SIZE + BLEND)))
    for j in range(n):
        y0, y1 = ay + j * PIECE, ay + (j + 1) * PIECE
        pieces.append((f"zemin_gecis_bati_{j}", (ax - BLEND, y0, ax, y1)))
        pieces.append((f"zemin_gecis_dogu_{j}", (ax + SIZE, y0, ax + SIZE + BLEND, y1)))
    return pieces


def frame_mesh(ax: float, ay: float, side: float) -> str:
    """The ground between the square [ax, ax + side] x [ay, ay + side] and the outer edge: four rectangles; the
    picture repeats every FAR m."""
    bx, by = ax + side, ay + side
    h = WHOLE / 2
    out, k = [], 0
    for x0, y0, x1, y1 in ((-h, -h, h, ay), (-h, by, h, h), (-h, ay, ax, by), (bx, ay, h, by)):
        for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)):
            out.append(f"v {x:.3f} {y:.3f} 0\nvt {x / FAR:.4f} {y / FAR:.4f}\n")
        out.append(
            f"f {k + 1}/{k + 1}/1 {k + 2}/{k + 2}/1 {k + 3}/{k + 3}/1\n"
            f"f {k + 1}/{k + 1}/1 {k + 3}/{k + 3}/1 {k + 4}/{k + 4}/1\n"
        )
        k += 4
    return "vn 0 0 1\n" + "".join(out)


def visual(name: str, model_name: str) -> str:
    """The <visual> of one piece of the ground in model.sdf: its mesh and its picture."""
    return f"""      <visual name="{name}">
        <cast_shadows>false</cast_shadows>
        <geometry><mesh><uri>model://{model_name}/meshes/{name}.obj</uri></mesh></geometry>
        <material>
          <ambient>1 1 1 1</ambient>
          <diffuse>1 1 1 1</diffuse>
          <specular>0.03 0.03 0.03 1</specular>
          <pbr><metal><albedo_map>model://{model_name}/materials/textures/{name}.jpg</albedo_map><metalness>0</metalness><roughness>0.95</roughness></metal></pbr>
        </material>
      </visual>"""


def main() -> None:
    """Makes the pictures, meshes, model.sdf and model.config of the ground (see the top of this file)."""
    record = sys.argv[1]
    model = (
        pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path(__file__).resolve().parent / "models" / "zemin"
    )
    source = pathlib.Path(__file__).resolve().parent / "models" / "zemin" / "kaynak"
    if len(sys.argv) > 3:
        source = pathlib.Path(sys.argv[3])
    model_name = model.resolve().name  # Gazebo finds a model by its folder: model://<folder>/...
    for folder in ("meshes", "materials/textures"):
        (model / folder).mkdir(parents=True, exist_ok=True)
    line = smooth_line(route_points(record))

    metres_per_pixel = PIECE / (PIECE_PIXELS - 2 * MARGIN)
    photos = {
        name: Photo(source / file, size, mean, metres_per_pixel) for name, (file, size, mean, _) in PHOTOS.items()
    }
    ax, ay = CENTRE[0] - SIZE / 2, CENTRE[1] - SIZE / 2  # the south-west corner of the detailed area
    n = round(SIZE / PIECE)
    names = []
    for j in range(n):
        for i in range(n):
            x0, y0 = ax + i * PIECE, ay + j * PIECE
            name = f"zemin_{i}_{j}"
            print(f"  zemin parçası {j * n + i + 1}/{n * n}", flush=True)
            m = MARGIN * metres_per_pixel
            side = PIECE + 2 * m
            picture = paint(photos, line, x0 - m, y0 - m, (side, side), (PIECE_PIXELS, PIECE_PIXELS))
            Image.fromarray(picture).save(model / "materials" / "textures" / f"{name}.jpg", quality=JPEG_QUALITY)
            uv = (MARGIN / PIECE_PIXELS, 1 - MARGIN / PIECE_PIXELS)
            (model / "meshes" / f"{name}.obj").write_text(rectangle_mesh(x0, y0, x0 + PIECE, y0 + PIECE, uv, uv))
            names.append(name)

    print("  dış zemin", flush=True)
    # outside, every photo is made to fit a whole number of times into the repeating picture
    fits = [d for d in range(1, FAR_PIXELS + 1) if FAR_PIXELS % d == 0]
    far = {
        name: Photo(
            source / file,
            size,
            mean,
            FAR / FAR_PIXELS,
            pixels=FAR_PIXELS // min(fits, key=lambda d: abs(d - FAR / size)),
        )
        for name, (file, size, mean, _) in PHOTOS.items()
    }
    far_file = model / "materials" / "textures" / "zemin_dis.jpg"
    Image.fromarray(paint(far, line, 0.0, 0.0, (FAR, FAR), (FAR_PIXELS, FAR_PIXELS), detailed=False)).save(
        far_file, quality=JPEG_QUALITY
    )
    far_picture = np.asarray(Image.open(far_file).convert("RGB"))  # as saved: what the graphics card gets

    band = band_pieces(ax, ay)
    detailed_area = (ax, ay, ax + SIZE, ay + SIZE)
    m = MARGIN * metres_per_pixel
    for k, (name, (x0, y0, x1, y1)) in enumerate(band, 1):
        print(f"  geçiş şeridi parçası {k}/{len(band)}", flush=True)
        pixels = (round((x1 - x0) / metres_per_pixel) + 2 * MARGIN, round((y1 - y0) / metres_per_pixel) + 2 * MARGIN)
        size = (x1 - x0 + 2 * m, y1 - y0 + 2 * m)
        picture = paint(photos, line, x0 - m, y0 - m, size, pixels)
        picture = into_far(picture, far_picture, x0 - m, y0 - m, size, detailed_area)
        Image.fromarray(picture).save(model / "materials" / "textures" / f"{name}.jpg", quality=JPEG_QUALITY)
        u, v = (MARGIN / pixels[0], 1 - MARGIN / pixels[0]), (MARGIN / pixels[1], 1 - MARGIN / pixels[1])
        (model / "meshes" / f"{name}.obj").write_text(rectangle_mesh(x0, y0, x1, y1, u, v))
        names.append(name)

    (model / "meshes" / "zemin_dis.obj").write_text(frame_mesh(ax - BLEND, ay - BLEND, SIZE + 2 * BLEND))
    names.append("zemin_dis")

    visuals = "\n".join(visual(name, model_name) for name in names)
    (model / "model.sdf").write_text(
        f"""<?xml version="1.0"?>
<sdf version="1.9">
  <!-- Made by tez/sim/zemin_uret.py; do not edit by hand. The picture of the ground of the world duz_alan: grass
       with a dirt path where the person walks on the route takip_testi. Only pictures; the world file holds the
       plane that things stand on. -->
  <model name="{model_name}">
    <static>true</static>
    <link name="zemin">
{visuals}
    </link>
  </model>
</sdf>
""",
        encoding="utf-8",
    )
    (model / "model.config").write_text(
        f"""<?xml version="1.0"?>
<model>
  <name>{model_name}</name>
  <version>1.0</version>
  <sdf version="1.9">model.sdf</sdf>
  <description>duz_alan dünyasının zemini: takip_testi rotası boyunca toprak yolu olan çimen. tez/sim/zemin_uret.py
    ile ambientCG ve Poly Haven fotoğraflarından (CC0) üretildi. Bkz. KAYNAK.md.</description>
</model>
""",
        encoding="utf-8",
    )
    print(f"zemin üretildi: {model} ({n * n} parça + {len(band)} geçiş şeridi parçası + dış zemin)")


if __name__ == "__main__":
    main()
