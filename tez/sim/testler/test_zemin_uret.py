"""zemin_uret.py: the band between the detailed area and the outer picture (no photos and no record needed)."""

import numpy as np
import pytest

import zemin_uret as z

AX, AY = z.CENTRE[0] - z.SIZE / 2, z.CENTRE[1] - z.SIZE / 2  # the south-west corner of the detailed area
DETAILED = (AX, AY, AX + z.SIZE, AY + z.SIZE)  # west, south, east, north [m]


def test_the_band_pieces_cover_the_band_once():
    pieces = [box for _, box in z.band_pieces(AX, AY)]
    area = sum((x1 - x0) * (y1 - y0) for x0, y0, x1, y1 in pieces)
    assert area == pytest.approx((z.SIZE + 2 * z.BLEND) ** 2 - z.SIZE**2)
    for k, (x0, y0, x1, y1) in enumerate(pieces):
        assert AX - z.BLEND <= x0 < x1 <= AX + z.SIZE + z.BLEND
        assert AY - z.BLEND <= y0 < y1 <= AY + z.SIZE + z.BLEND
        assert not (x0 < DETAILED[2] and x1 > DETAILED[0] and y0 < DETAILED[3] and y1 > DETAILED[1])
        for u0, v0, u1, v1 in pieces[k + 1 :]:
            assert not (x0 < u1 and u0 < x1 and y0 < v1 and v0 < y1)


def test_the_outer_ground_begins_where_the_band_ends():
    mesh = z.frame_mesh(AX - z.BLEND, AY - z.BLEND, z.SIZE + 2 * z.BLEND)
    corners = {tuple(float(n) for n in line.split()[1:3]) for line in mesh.splitlines() if line.startswith("v ")}
    west, south, east, north = AX - z.BLEND, AY - z.BLEND, AX + z.SIZE + z.BLEND, AY + z.SIZE + z.BLEND
    assert {(west, south), (east, south), (east, north), (west, north)} <= corners


def test_the_band_begins_as_the_detailed_ground_and_ends_as_the_outer_picture():
    # one row of pixels across the east band, 4 m into the detailed area and 4 m beyond the band
    metres_per_pixel = 0.125
    x0, x1 = DETAILED[2] - 4.0, DETAILED[2] + z.BLEND + 4.0
    columns, rows = round((x1 - x0) / metres_per_pixel), 16
    picture = np.full((rows, columns, 3), 50, np.uint8)
    far = np.full((8, 8, 3), 200, np.uint8)
    mixed = z.into_far(picture, far, x0, 10.0, (x1 - x0, rows * metres_per_pixel), DETAILED)
    x = x0 + (np.arange(columns) + 0.5) * metres_per_pixel
    assert (mixed[:, x < DETAILED[2]] == 50).all()  # the detailed ground is not touched
    assert (mixed[:, x > DETAILED[2] + z.BLEND] == 200).all()  # beyond the band: the outer picture itself
    between = mixed[:, (x > DETAILED[2]) & (x < DETAILED[2] + z.BLEND)]
    assert between.min() >= 50 and between.max() <= 200 and 50 < between.mean() < 200


def test_the_outer_picture_is_read_where_it_lies_on_the_ground():
    # a far picture of 4 x 4 pixels, every one its own grey; a piece of ground far beyond the band with one pixel
    # for every pixel of it, its pixels in the middles of those of the far picture (which repeats every FAR m)
    far = (np.arange(16).reshape(4, 4) * 16)[..., None].repeat(3, axis=2).astype(np.uint8)
    x0 = 3 * z.FAR  # 144 m: more than BLEND east of the detailed area
    assert x0 > DETAILED[2] + z.BLEND
    blank = np.zeros((4, 4, 3), np.uint8)
    assert (z.into_far(blank, far, x0, 0.0, (z.FAR, z.FAR), DETAILED) == far).all()
    # with pixels half as large, two repeats further south, the pixels lie between those of the far picture and
    # are mixed from the two nearest columns; the last column's neighbour is the first (the picture repeats)
    columns = np.array([0, 60, 120, 240], np.uint8)
    far = np.broadcast_to(columns[None, :, None], (4, 4, 3)).copy()
    finer = z.into_far(np.zeros((8, 8, 3), np.uint8), far, x0, -2 * z.FAR, (z.FAR, z.FAR), DETAILED)
    texel = (x0 + (np.arange(8) + 0.5) * z.FAR / 8) / z.FAR * 4 - 0.5  # where each pixel lies in the far picture
    low = np.floor(texel).astype(int)
    share = texel - low
    expected = columns[low % 4] * (1 - share) + columns[(low + 1) % 4] * share
    assert finer[0, :, 0] == pytest.approx(expected, abs=0.5)
    assert sorted(set(share)) == pytest.approx([0.25, 0.75])  # really between pixels, not on them
