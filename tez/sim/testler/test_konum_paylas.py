"""konum_paylas.py: the FOLLOW_TARGET messages it sends (packed by pymavlink, read back by its parser) and the error
of the shared position, which --tohum makes the same in every run."""

import math
import sys
import xml.etree.ElementTree
from pathlib import Path

import pytest

import konum_paylas
import sahte
import sim_ortak
from sahte import SahteSim

SPEED = 1.5  # [m/s] the person walks east


def hip(t: float) -> tuple[float, float, float]:
    return (13.0 + SPEED * t, 4.0, sim_ortak.HIP_HEIGHT)


def run(monkeypatch: pytest.MonkeyPatch, *options: str) -> list:
    sim = SahteSim(monkeypatch, konum_paylas, sahte.scenario(6.0, hip))
    monkeypatch.setattr(sys, "argv", ["konum_paylas.py", *options])
    konum_paylas.main()
    (link,) = sim.links
    assert link.device == "udpin:127.0.0.1:14030"  # the payload link of PX4 SITL, not 14540
    assert (link.mav.srcSystem, link.mav.srcComponent) == (254, 191)
    messages = link.messages()
    assert messages and all(message.get_type() == "FOLLOW_TARGET" for message in messages)
    return messages


def origin() -> tuple[float, float, float]:
    """The point (0, 0, 0) of the world on the earth, read here from the world file itself."""
    world = Path(sim_ortak.__file__).resolve().parent / "worlds" / f"{sim_ortak.WORLD}.sdf"
    place = xml.etree.ElementTree.parse(world).getroot().find("world/spherical_coordinates")
    return tuple(float(place.findtext(name)) for name in ("latitude_deg", "longitude_deg", "elevation"))


def east_north(latitude: float, longitude: float) -> tuple[float, float]:
    """[m] east and north of the origin, on the ellipsoid WGS84 (as Gazebo and PX4 use it)."""
    lat0, lon0, _ = origin()
    a, e2 = 6378137.0, (1 / 298.257223563) * (2 - 1 / 298.257223563)
    s = math.sin(math.radians(lat0)) ** 2
    prime = a / math.sqrt(1 - e2 * s)  # radius of curvature east-west
    meridian = a * (1 - e2) / (1 - e2 * s) ** 1.5  # ... north-south
    return (
        math.radians(longitude - lon0) * prime * math.cos(math.radians(lat0)),
        math.radians(latitude - lat0) * meridian,
    )


def test_follow_target_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    messages = run(monkeypatch, "--hata", "0", "--tohum", "1")
    # [ms] the time of the simulation, cut to whole milliseconds; the poses come every 20 ms
    times = [round(message.timestamp / 20) * 0.02 for message in messages]
    # sent when 0.25 s have passed since the last one, at the next pose: every 0.26 s here
    assert all(0.25 <= b - a <= 0.27 for a, b in zip(times, times[1:], strict=False))
    for message, t in zip(messages, times, strict=True):
        assert abs(message.timestamp - 1000 * t) <= 1
        fix = times[0] + math.floor(t - times[0] + 1e-6)  # the phone measures once a second
        # lat and lon are whole numbers of 1e-7 degrees
        east, north = east_north(message.lat * 1e-7, message.lon * 1e-7)
        assert (east, north) == pytest.approx((hip(fix)[0], hip(fix)[1]), abs=0.02)  # 1e-7 deg is about 1 cm
        assert message.alt == pytest.approx(origin()[2] + hip(fix)[2] - sim_ortak.HIP_HEIGHT)  # the soles
        assert list(message.position_cov) == [0.0, 0.0, 0.0]  # --hata 0
        if message.est_capabilities == konum_paylas.POSITION | konum_paylas.VELOCITY:
            assert list(message.vel) == pytest.approx([0.0, SPEED, 0.0], abs=1e-4)  # north, east, down
        else:
            assert message.est_capabilities == konum_paylas.POSITION  # only the first fix: no speed known yet
            assert list(message.vel) == [0.0, 0.0, 0.0]
    assert sum(message.est_capabilities == konum_paylas.POSITION for message in messages) == 4  # first second


def test_the_same_seed_gives_the_same_error(monkeypatch: pytest.MonkeyPatch) -> None:
    def positions(seed: str) -> list[tuple[int, int, int]]:
        return [(m.lat, m.lon, m.timestamp) for m in run(monkeypatch, "--hata", "3", "--tohum", seed)]

    first, again, other = positions("7"), positions("7"), positions("8")
    assert first == again
    assert first != other and [m[2] for m in first] == [m[2] for m in other]
    for lat, lon, timestamp in first:
        east, north = east_north(lat * 1e-7, lon * 1e-7)
        t = timestamp / 1000
        assert math.dist((east, north), hip(t)[:2]) < 15.0  # a few metres off, like a phone
