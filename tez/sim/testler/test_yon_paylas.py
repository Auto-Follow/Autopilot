"""yon_paylas.py: the AF_LOS messages it sends (packed by pymavlink, read back by its parser), the time of the
simulation it uses, and the option values it refuses."""

import math
import re
import sys
from collections.abc import Callable

import pytest

import sahte
import sim_ortak
import yon_paylas
from sahte import SahteSim

AHEAD = (13.0, 0.0, 1.0)  # the person in the picture, 13 m in front of the drone
BEHIND = (-15.0, 0.0, 1.0)  # behind the camera: not in the picture
FILES_PERSON = sim_ortak.person_of(sim_ortak.MESH_HEIGHT)  # what sahte.scenario tells by default: hip at 1.0 m


def hip(t: float) -> tuple[float, float, float]:
    """In the picture for the first two seconds (and walking to the left), then behind the drone."""
    return (AHEAD[0], 0.5 * t, AHEAD[2]) if t < 2.0 else BEHIND


def run(monkeypatch: pytest.MonkeyPatch, *options: str, rtf: float = 1.0) -> tuple[SahteSim, list]:
    sim = SahteSim(monkeypatch, yon_paylas, sahte.scenario(3.0, hip, rtf=rtf))
    monkeypatch.setattr(sys, "argv", ["yon_paylas.py", *options])
    yon_paylas.main()
    (link,) = sim.links
    return sim, link.messages()


def expected_los(
    t: float,
    where: Callable[[float], tuple[float, float, float]] = hip,
    person: sim_ortak.Person = FILES_PERSON,
) -> tuple[float, float, float]:
    """What the camera sees at the time t, from the same places the scenario sends, of a person of that size."""
    message = sahte.poses(t, where(t))
    places = {pose.name: pose for pose in message.pose}
    links = {name: sim_ortak.link_of(places[name]) for name in (sim_ortak.BODY, sim_ortak.CAMERA)}
    drone = places[sim_ortak.DRONE]
    seen = sim_ortak.seen_by_camera(
        sahte.CAMERA,
        links,
        sim_ortak.position_of(drone),
        sim_ortak.rotation_of(drone.orientation),
        sim_ortak.position_of(places[sim_ortak.PERSON]),
        person,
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
    _, messages = run(monkeypatch, "--gecikme", "80", "--kare-araligi", "2", rtf=0.7)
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


def test_the_clock_from_the_first_message(monkeypatch: pytest.MonkeyPatch) -> None:
    """Adım 33: when PX4 is found the world runs already (PX4 waits for it): the script listens to the clock at
    once, and the age of the first message is measured with it too (12 or 16 ms, see the test below)."""
    _, messages = run(monkeypatch, "--gecikme", "10")
    assert len(messages) > 50
    assert all(12.0 - 1e-3 <= message.data[3] <= 16.0 + 1e-3 for message in messages)


def line_35(listed: list[str]) -> str:
    """The world PX4 takes for running from what `gz topic -l` lists, or "" (then it starts Gazebo): line 35 of
    ROMFS/px4fmu_common/init.d-posix/px4-rc.gzsim (PX4 v1.17), grep -m 1 -e "^/world/.*/clock" and sed."""
    for topic in listed:
        if re.match(r"/world/.*/clock", topic):
            return topic.replace("/world/", "").replace("/clock", "")
    return ""


def test_clock_is_listened_to_only_while_the_world_runs(monkeypatch: pytest.MonkeyPatch) -> None:
    """Adım 33: started before the world (as in a terminal opened together with PX4's), the script does not make PX4
    take the world for running; it listens to the clock while the world runs, and again after it was started anew."""
    clock = sim_ortak.clock_topic(sim_ortak.WORLD)
    # PX4 is found at 1 s (FakeLink); the world opens at 2 s, runs 3 s, closes; it opens again at 7 s, from 0 s
    first = [(real + 2.0, topic, message) for real, topic, message in sahte.scenario(3.0, hip)]
    again = [(real + 7.0, topic, message) for real, topic, message in sahte.scenario(2.0, hip)]
    probes = (0.5, 1.9, 4.0, 5.0 + yon_paylas.WORLD_LOOK + 0.1, 6.9, 7.0 + yon_paylas.WORLD_LOOK + 0.1, 8.9)
    sim = SahteSim(monkeypatch, yon_paylas, first + sahte.closed(5.01) + again, probes)
    monkeypatch.setattr(sys, "argv", ["yon_paylas.py", "--gecikme", "10"])
    yon_paylas.main()

    # no world: nothing listed; world open: Gazebo's own clock (and the script listens too)
    assert [line_35(sim.listed[at]) for at in probes] == ["", "", "duz_alan", "", "", "duz_alan", "duz_alan"]
    assert [clock in sim.listening[at] for at in probes] == [False, False, True, False, False, True, True]
    assert sim.listening[0.5] == sorted(
        [sim_ortak.pose_topic(sim_ortak.WORLD), sahte.world_topics()[2], sim_ortak.person_topic("boy")]
    )

    # The age is measured with the clock: 10 ms late, and the clock steps every 4 ms -> 12 ms, or 16 ms when the
    # frame came 16 ms after the places it carries. Before the first look after the world opened (at most
    # WORLD_LOOK), the time of the places: sent with the next pose, 20 ms later.
    (link,) = sim.links
    runs: list[list] = [[]]
    for message in link.messages():
        if runs[-1] and message.time_usec < runs[-1][-1].time_usec:
            runs.append([])  # the world was started again
        runs[-1].append(message)
    assert [len(run) > 40 for run in runs] == [True, True]
    for run in runs:
        for message in run:
            assert 10.0 - 1e-6 <= message.data[3] <= 20.0 + 1e-6
            if message.time_usec / 1e6 >= yon_paylas.WORLD_LOOK + 0.1:
                assert 12.0 - 1e-3 <= message.data[3] <= 16.0 + 1e-3


@pytest.mark.parametrize(
    ("option", "value", "message"),
    [
        ("--kare-araligi", "0", "--kare-araligi en az 1 olmalı"),
        ("--kare-araligi", "-3", "--kare-araligi en az 1 olmalı"),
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


def test_the_direction_goes_to_the_middle_of_a_person_of_the_height_the_plugin_tells(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """INSAN_BOYU=1.85: the plugin tells the height, and the direction goes to the middle of a person that tall (with
    their soles on the ground), not where a script that took the default height would aim."""
    tall = sim_ortak.person_of(1.85)

    def tall_hip(t: float) -> tuple[float, float, float]:
        return (AHEAD[0], 0.5 * t, tall.hip)

    sim = SahteSim(monkeypatch, yon_paylas, sahte.scenario(2.0, tall_hip, person_height=1.85))
    monkeypatch.setattr(sys, "argv", ["yon_paylas.py"])
    yon_paylas.main()
    (link,) = sim.links
    messages = link.messages()
    assert len(messages) > 20
    for message in messages:
        t = message.time_usec / 1e6
        assert message.data[0:3] == pytest.approx(expected_los(t, tall_hip, tall), abs=1e-6)
        wrong = expected_los(t, tall_hip, sim_ortak.DEFAULT_PERSON)  # soles 7.6 cm above the ground, middle 1 cm high
        assert abs(message.data[2] - wrong[2]) > 3e-4
    assert "İnsanın boyu 1.85 m (Gazebo'daki insan eklentisinin söylediği)." in capsys.readouterr().out


def test_without_the_height_nothing_is_sent_until_the_default_is_taken(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A plugin that does not tell the height (built before it could): nothing is sent for HEIGHT_WAIT seconds,
    then the direction to the middle of a person of the default height, and the script says why."""

    def standing(t: float) -> tuple[float, float, float]:
        return AHEAD

    sim = SahteSim(monkeypatch, yon_paylas, sahte.scenario(6.0, standing, person_height=None))
    monkeypatch.setattr(sys, "argv", ["yon_paylas.py"])
    yon_paylas.main()
    (link,) = sim.links
    messages = link.messages()
    # PX4 is found at 1 s (FakeLink): the first frame after it asks for the height, and waits
    assert 1.0 + sim_ortak.HEIGHT_WAIT - 0.05 <= messages[0].time_usec / 1e6 <= 1.0 + sim_ortak.HEIGHT_WAIT + 0.1
    for message in messages:
        expected = expected_los(message.time_usec / 1e6, standing, sim_ortak.DEFAULT_PERSON)
        assert message.data[0:3] == pytest.approx(expected, abs=1e-6)
    assert "UYARI: Gazebo insanın boyunu söylemedi" in capsys.readouterr().out
