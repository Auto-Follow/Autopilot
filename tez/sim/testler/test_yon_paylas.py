"""yon_paylas.py: the AF_LOS messages it sends (packed by pymavlink, read back by its parser), the time of the
simulation it uses, and the option values it refuses."""

import math
import sys

import pytest

import sahte
import sim_ortak
import yon_paylas
from sahte import SahteSim

AHEAD = (13.0, 0.0, 1.0)  # the person in the picture, 13 m in front of the drone
BEHIND = (-15.0, 0.0, 1.0)  # behind the camera: not in the picture


def hip(t: float) -> tuple[float, float, float]:
    """In the picture for the first two seconds (and walking to the left), then behind the drone."""
    return (AHEAD[0], 0.5 * t, AHEAD[2]) if t < 2.0 else BEHIND


def run(monkeypatch: pytest.MonkeyPatch, *options: str, rtf: float = 1.0) -> tuple[SahteSim, list]:
    sim = SahteSim(monkeypatch, yon_paylas, sahte.scenario(3.0, hip, rtf=rtf))
    monkeypatch.setattr(sys, "argv", ["yon_paylas.py", *options])
    yon_paylas.main()
    (link,) = sim.links
    return sim, link.messages()


def expected_los(t: float) -> tuple[float, float, float]:
    """What the camera sees at the time t, from the same places the scenario sends."""
    message = sahte.poses(t, hip(t))
    places = {pose.name: pose for pose in message.pose}
    links = {name: sim_ortak.link_of(places[name]) for name in (sim_ortak.BODY, sim_ortak.CAMERA)}
    drone = places[sim_ortak.DRONE]
    seen = sim_ortak.seen_by_camera(
        sahte.CAMERA,
        links,
        sim_ortak.position_of(drone),
        sim_ortak.rotation_of(drone.orientation),
        sim_ortak.position_of(places[sim_ortak.PERSON]),
    )
    return seen["los"]


def test_af_los_round_trip(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    sim, messages = run(monkeypatch)
    (link,) = sim.links
    assert link.device == "udpin:127.0.0.1:14540"
    assert (link.mav.srcSystem, link.mav.srcComponent) == (1, 191)  # PX4's system, component "onboard computer"
    assert len(messages) > 50
    present = []
    for counter, message in enumerate(messages, start=1):
        assert message.get_type() == "DEBUG_FLOAT_ARRAY"
        assert message.name == "AF_LOS" and message.array_id == 0
        assert len(message.data) == yon_paylas.DATA_SIZE == 58 and not any(message.data[6:])
        t = message.time_usec / 1e6  # [us] when the direction was true: the time of the places of the frame
        assert message.time_usec % 20_000 == 0  # the poses come every 20 ms
        direction, age, number, flag = message.data[0:3], message.data[3], message.data[4], message.data[5]
        assert number == counter  # 1, 2, 3 ...
        assert 0.0 <= age < 25.0  # [ms] sent at once: only as old as the newest clock is ahead of the places
        assert math.hypot(*direction) == pytest.approx(1.0, abs=1e-6)  # float32 on the wire
        if t < 2.0:
            assert flag == 1.0
            assert direction == pytest.approx(expected_los(t), abs=1e-6)
            present.append(direction)
        else:
            assert flag == 0.0
            assert direction == pytest.approx(present[-1], abs=1e-9)  # the last direction with 1, never NaN
    assert present and len(present) < len(messages)
    assert "Yön paylaşımı durdu" in capsys.readouterr().out


def test_af_los_with_a_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    # 80 ms late, and the simulation slower than real time: the age is measured in the time of the simulation
    _, messages = run(monkeypatch, "--gecikme", "80", "--her", "2", rtf=0.7)
    times = [message.time_usec for message in messages]
    assert times == sorted(times) and len(set(times)) == len(times)
    for message in messages:
        assert 80.0 - 1e-6 <= message.data[3] <= 84.0 + 1e-6  # [ms] the clock steps every 4 ms of simulation


def test_now_comes_from_the_clock_topic() -> None:
    """f1 0001: the time of the simulation is Gazebo's clock, not worked out from the clock of the computer."""
    simulation = yon_paylas.Simulation(sim_ortak.DRONE, sim_ortak.PERSON)
    assert simulation.now() == -math.inf  # nothing yet
    simulation.on_poses(sahte.poses(5.0, AHEAD))
    assert simulation.now() == 5.0  # no clock yet: the time of the newest places
    simulation.on_clock(sahte.clock(5.3))
    assert simulation.now() == pytest.approx(5.3)
    simulation.on_poses(sahte.poses(5.32, AHEAD))
    assert simulation.now() == pytest.approx(5.3)  # the clock counts, even when the places are newer
    simulation.on_clock(sahte.clock(0.004))  # started again
    assert simulation.now() == pytest.approx(0.004)


@pytest.mark.parametrize(
    ("option", "value", "message"),
    [
        ("--her", "0", "--her en az 1 olmalı"),
        ("--her", "-3", "--her en az 1 olmalı"),
        ("--gecikme", "-1", "--gecikme 0 ya da daha büyük bir sayı olmalı"),
        ("--gecikme", "nan", "--gecikme 0 ya da daha büyük bir sayı olmalı"),
        ("--gecikme", "inf", "--gecikme 0 ya da daha büyük bir sayı olmalı"),
        ("--gorunen", "1.5", "--gorunen 0 ile 1 arasında olmalı"),
        ("--gorunen", "-0.1", "--gorunen 0 ile 1 arasında olmalı"),
    ],
)
def test_wrong_values_are_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], option: str, value: str, message: str
) -> None:
    """f1 0009: a wrong value stops the script at once with a Turkish message (exit code 2), before Gazebo."""

    def no_gazebo() -> None:
        raise AssertionError("Gazebo's Node was made")

    monkeypatch.setattr(yon_paylas, "Node", no_gazebo)
    monkeypatch.setattr(sys, "argv", ["yon_paylas.py", option, value])
    with pytest.raises(SystemExit) as stop:
        yon_paylas.main()
    assert stop.value.code == 2
    assert message in capsys.readouterr().err
