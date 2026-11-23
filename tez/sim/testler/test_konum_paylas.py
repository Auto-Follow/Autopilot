"""konum_paylas.py: the FOLLOW_TARGET messages it sends (packed by pymavlink, read back by its parser), how often it
sends them, and the error of the shared position, which --tohum makes the same in every run."""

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


def run(monkeypatch: pytest.MonkeyPatch, *options: str, events: list[sahte.Event] | None = None) -> list:
    sim = SahteSim(monkeypatch, konum_paylas, sahte.scenario(6.0, hip) if events is None else events)
    monkeypatch.setattr(sys, "argv", ["konum_paylas.py", *options])
    konum_paylas.main()
    (link,) = sim.links
    assert link.device == "udpin:127.0.0.1:14030"  # the payload link of PX4 SITL, not 14540
    assert (link.mav.srcSystem, link.mav.srcComponent) == (254, 191)
    messages = link.messages()
    assert messages and all(message.get_type() == "FOLLOW_TARGET" for message in messages)
    return messages


def times_of(messages: list) -> list[float]:
    """[s] the time of the simulation of each message. The message carries it cut to whole milliseconds, and the
    poses come every 20 ms, so it is put back on the time of its pose."""
    return [round(message.timestamp / 20) * 0.02 for message in messages]


def on_plan(times: list[float]) -> None:
    """The messages go out on a plan of one every 0.25 s from the first one (QGroundControl's 4 a second), each at
    the first pose at or after its planned time: 0.26 s, then 0.24 s, never late by a pose interval (20 ms) or more,
    so that no lateness adds up."""
    for k, t in enumerate(times):
        late = t - (times[0] + k * konum_paylas.SEND_PERIOD)
        assert -1e-9 < late < 0.02, f"message {k} at {t:.2f} s: {late:+.3f} s from its plan"
    for second in range(int(times[-1] - times[0])):
        start = times[0] + second
        assert sum(start - 1e-9 < t < start + 1 - 1e-9 for t in times) == 4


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
    times = times_of(messages)
    on_plan(times)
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


def test_after_a_gap_or_a_restart_the_plan_starts_again(monkeypatch: pytest.MonkeyPatch) -> None:
    """No poses come for 1 s (the script was held up, or the person was not reported): the plan starts again at the
    next pose, with no burst of the messages that were missed. Then the simulation is started again (its time goes
    back to 0): the first message goes out at once, and the plan starts from it."""
    poses = sim_ortak.pose_topic(sim_ortak.WORLD)
    first = [event for event in sahte.scenario(4.0, hip) if not (event[1] == poses and 2.0 <= event[0] < 3.0)]
    again = [(real + 4.5, topic, message) for real, topic, message in sahte.scenario(2.0, hip)]
    times = times_of(run(monkeypatch, "--hata", "0", events=first + again))
    back = [k for k in range(1, len(times)) if times[k] < times[k - 1]]
    assert back, "no message after the restart"
    restart = back[0]
    gap = [k for k in range(1, restart) if times[k] - times[k - 1] > 0.5]
    assert len(gap) == 1, "no message after the gap, or more than one gap"
    assert times[gap[0]] == pytest.approx(3.0)  # the first pose after the gap
    assert times[restart] == pytest.approx(0.0)  # the first pose after the restart
    for part in (times[: gap[0]], times[gap[0] : restart], times[restart:]):
        on_plan(part)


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


def test_the_soles_of_a_person_of_another_height_are_on_the_ground(monkeypatch: pytest.MonkeyPatch) -> None:
    """INSAN_BOYU=1.85: Gazebo reports the person at their hip, which is higher than that of the person of the files;
    the shared height is still that of the soles."""
    tall = sim_ortak.person_of(1.85)

    def tall_hip(t: float) -> tuple[float, float, float]:
        return (13.0 + SPEED * t, 4.0, tall.hip)

    messages = run(monkeypatch, "--hata", "0", events=sahte.scenario(3.0, tall_hip, person_height=1.85))
    assert {round(message.alt - origin()[2], 4) for message in messages} == {0.0}
