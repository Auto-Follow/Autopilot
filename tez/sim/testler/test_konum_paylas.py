"""konum_paylas.py: the FOLLOW_TARGET messages it sends (packed by pymavlink, read back by its parser), how often it
sends them, and the error of the shared position, which --seed makes the same in every run."""

import json
import math
import signal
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
    messages = run(monkeypatch, "--hata", "0", "--seed", "1")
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
        return [(m.lat, m.lon, m.timestamp) for m in run(monkeypatch, "--hata", "3", "--seed", seed)]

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


# --- The settings of the error model and the live state (Adım 51, m06 spec requirement 13) ---------------------------


def run_with_status(
    monkeypatch: pytest.MonkeyPatch, *options: str, events: list[sahte.Event] | None = None
) -> tuple[list, list[dict]]:
    """The FOLLOW_TARGET messages and the messages of the live state (as dicts) of a run."""
    sim = SahteSim(monkeypatch, konum_paylas, sahte.scenario(6.0, hip) if events is None else events)
    monkeypatch.setattr(sys, "argv", ["konum_paylas.py", *options])
    konum_paylas.main()
    publisher = sim.node.publishers[sim_ortak.STATUS_TOPIC]
    return sim.links[0].messages(), [json.loads(message.data) for message in publisher.messages]


def test_the_defaults_are_the_named_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """The error model of before Adım 51 is the default of the settings: naming them changes nothing."""
    default = [(m.lat, m.lon, tuple(m.vel)) for m in run(monkeypatch, "--seed", "5")]
    named = run(monkeypatch, "--seed", "5", "--hata-suresi", "60", "--guncelleme", "1", "--hiz-gurultusu", "0.03")
    assert default == [(m.lat, m.lon, tuple(m.vel)) for m in named]
    assert (konum_paylas.DRIFT_TIME, konum_paylas.FIX_PERIOD, konum_paylas.SPEED_NOISE) == (60.0, 1.0, 0.03)


def test_the_update_interval_is_a_setting(monkeypatch: pytest.MonkeyPatch) -> None:
    """--guncelleme 0.5: a new position twice a second (still four messages a second)."""
    messages = run(monkeypatch, "--hata", "0", "--guncelleme", "0.5")
    on_plan(times_of(messages))
    positions = [(m.lat, m.lon) for m in messages]
    changes = sum(a != b for a, b in zip(positions, positions[1:], strict=False))
    assert changes == pytest.approx(2 * (len(messages) / 4), abs=2)  # every second message is a new position


def test_the_wander_time_and_the_speed_noise_are_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """A very long --hata-suresi keeps the error as it is; --hiz-gurultusu 0 reports the true speed."""
    _, status = run_with_status(
        monkeypatch, "--hata", "3", "--seed", "2", "--hata-suresi", "1e9", "--hiz-gurultusu", "0"
    )
    errors = [s["output"]["model_error_m"] for s in status if s["status"] == "running"]
    assert max(errors) - min(errors) < 0.01  # the same error at every fix (it moves by ~1e-4 m)
    speeds = [s["output"]["speed"] for s in status if s["status"] == "running" and s["output"]["speed"] != [0, 0]]
    assert speeds and all(speed == pytest.approx([SPEED, 0.0], abs=1e-6) for speed in speeds)


@pytest.mark.parametrize(
    "option", [("--hata", "-1"), ("--hata-suresi", "0"), ("--guncelleme", "0"), ("--hiz-gurultusu", "-0.1")]
)
def test_a_wrong_setting_is_refused(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture, option) -> None:
    SahteSim(monkeypatch, konum_paylas, [])
    monkeypatch.setattr(sys, "argv", ["konum_paylas.py", *option])
    with pytest.raises(SystemExit):
        konum_paylas.main()
    assert option[0] in capsys.readouterr().err


def test_the_live_state(monkeypatch: pytest.MonkeyPatch) -> None:
    """Twice a second on /auto_follow/sim_durum, with the keys of a slot of the Vision chain: first PX4 is waited
    for (no_data), then the shared and the true position, the settings and the metrics; off when it stops."""
    messages, status = run_with_status(monkeypatch, "--hata", "3", "--seed", "4")
    assert status[0]["status"] == "no_data" and status[0]["reason"] == "PX4 bekleniyor"
    assert status[-1]["status"] == "off"
    running = [s for s in status if s["status"] == "running"]
    assert len(running) >= 9  # 6 s of the scenario, two a second, after PX4 was found (1 s)
    last = running[-1]
    assert (last["surum"], last["program"], last["slot"], last["option"]) == (
        1, "sim_konum_paylas", "konum_kaynagi", "sim_konum_paylas"
    )  # fmt: skip
    assert last["ayarlar"] == {"hata": 3.0, "dolasma": 60.0, "guncelleme": 1.0, "hiz_gurultusu": 0.03, "tohum": 4}
    assert last["gercek"] is True and last["hz"] == pytest.approx(4.0, abs=0.5)
    t, east, north = last["input"]["t"], *last["input"]["position"]
    assert (east, north) == pytest.approx(hip(t)[:2], abs=0.01)
    metrics = status[-1]["metrikler"]  # the last one, sent when it stopped, counts every message
    assert metrics["window_s"] == 30 and metrics["messages"] == len(messages)
    assert metrics["msg_hz"] == pytest.approx(4.0, abs=0.05)
    for s in status:
        assert len(sim_ortak.status_text(s).encode()) <= sim_ortak.STATUS_LIMIT


def test_the_position_error_metric(monkeypatch: pytest.MonkeyPatch) -> None:
    """--hata 0: the shared position is the true one of the last fix, so its error is only how far the person walked
    since (1.5 m/s, a fix a second, messages at 0, 0.25, 0.5 and 0.75 s after it); the model's error is 0. With an
    error that does not wander, the model's error is that error, and the position error is about it."""
    _, status = run_with_status(monkeypatch, "--hata", "0")
    metrics = status[-1]["metrikler"]
    assert metrics["model_err_median_m"] == 0.0
    walked = [SPEED * after for after in (0.0, 0.26, 0.5, 0.76)]  # the messages: the first pose at or after the plan
    assert walked[1] - 1e-3 <= metrics["pos_err_median_m"] <= walked[2] + 1e-3  # the middle of the four
    assert walked[2] < metrics["pos_err_p95_m"] <= walked[3] + 1e-3

    _, status = run_with_status(monkeypatch, "--hata", "3", "--seed", "9", "--hata-suresi", "1e9")
    last = [s for s in status if s["status"] == "running"][-1]
    error = last["output"]["model_error_m"]
    assert last["metrikler"]["model_err_median_m"] == pytest.approx(error, abs=1e-3)
    assert abs(last["metrikler"]["pos_err_median_m"] - error) <= SPEED  # at most a second of walking off


def run_px4_gone(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture, *options: str
) -> tuple[SahteSim, list, str]:
    """PX4 runs for the first 1.5 s of a 20 s simulation, then it is gone (its process, as the interface sees it)."""
    monkeypatch.delenv(sim_ortak.PX4_GONE_VARIABLE, raising=False)
    sim = SahteSim(monkeypatch, konum_paylas, sahte.scenario(20.0, hip))
    monkeypatch.setattr(sim_ortak, "px4_running", lambda instance=None, partition="": sim.now < 1.5)
    monkeypatch.setattr(sys, "argv", ["konum_paylas.py", *options])
    konum_paylas.main()
    return sim, sim.links[0].messages(), capsys.readouterr().out


def test_with_px4_yoksa_dur_it_stops_as_after_ctrl_c_once_px4_is_gone(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    sim, messages, out = run_px4_gone(monkeypatch, capsys, "--px4-yoksa-dur", "3")
    assert not sim.interrupted  # it stopped by itself, before the Ctrl+C at the end of the scenario
    assert 4.4 <= sim.now <= 6.0  # first missed within a second after 1.5 s (a look a second), gone 3 s later
    assert max(times_of(messages)) <= 6.0
    assert "PX4 3 sn'dir çalışmıyor (--px4-yoksa-dur 3)" in out
    assert out.rstrip().endswith("Konum paylaşımı durdu.")  # the same last line as after Ctrl+C


def test_the_interfaces_variable_does_the_same(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture) -> None:
    monkeypatch.setenv(sim_ortak.PX4_GONE_VARIABLE, "3")
    sim = SahteSim(monkeypatch, konum_paylas, sahte.scenario(20.0, hip))
    monkeypatch.setattr(sim_ortak, "px4_running", lambda instance=None, partition="": sim.now < 1.5)
    monkeypatch.setattr(sys, "argv", ["konum_paylas.py"])
    konum_paylas.main()
    assert not sim.interrupted and sim.now <= 6.0


def test_without_the_option_it_waits_for_the_next_px4(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    sim, messages, out = run_px4_gone(monkeypatch, capsys)
    assert sim.interrupted  # only the Ctrl+C at the end stopped it
    assert max(times_of(messages)) >= 19.0
    assert "çalışmıyor" not in out


def test_a_ctrl_c_while_it_stops_by_itself_does_not_cut_the_ending_short(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    """The interface's Ctrl+C may come while the script stops by itself (--px4-yoksa-dur): its stop is already on,
    the second one must not raise out of main() (run_script would exit with 130 and a traceback)."""
    monkeypatch.delenv(sim_ortak.PX4_GONE_VARIABLE, raising=False)
    sim = SahteSim(monkeypatch, konum_paylas, sahte.scenario(20.0, hip))
    monkeypatch.setattr(sim_ortak, "px4_running", lambda instance=None, partition="": sim.now < 1.5)
    monkeypatch.setattr(sys, "argv", ["konum_paylas.py", "--px4-yoksa-dur", "3"])

    def print_with_a_ctrl_c(*values: object, **options: object) -> None:
        if any("durdu" in str(v) for v in values):  # the last line: the stop is under way
            handler = sim.handlers.get(signal.SIGINT)
            if callable(handler):
                handler(signal.SIGINT, None)
        print(*values, **options)  # type: ignore[call-overload]

    monkeypatch.setattr(konum_paylas, "print", print_with_a_ctrl_c, raising=False)
    try:
        konum_paylas.main()
    except KeyboardInterrupt:
        pytest.fail("the second Ctrl+C left main(): run_script exits with 130 and a traceback")
    assert not sim.interrupted
    assert capsys.readouterr().out.rstrip().endswith("Konum paylaşımı durdu.")
