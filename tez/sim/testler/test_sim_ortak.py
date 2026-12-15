"""sim_ortak.py: what the camera of the drone sees of the person (seen_by_camera), the rotations, the topics."""

import argparse
import math
import os
import socket
import subprocess
import sys
import threading
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest
from pymavlink import mavutil

import sim_ortak
from sahte import BODY_AT, CAMERA, CAMERA_AT, CX, CY, TILT, WIDTH, F, quaternion
from sim_ortak import Link, rotation_of, seen_by_camera

IDENTITY = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
DRONE = (0.0, 0.0, 9.0)  # the drone model hovers here; its camera is then at (0.09, 0, 9.205)
CAMERA_PLACE = (DRONE[0] + CAMERA_AT[0], DRONE[1] + CAMERA_AT[1], DRONE[2] + CAMERA_AT[2])
# The person of the hand calculations below: 1.72 m tall, the hip 1 m above the soles, the shoulders 0.5 m wide.
PERSON = sim_ortak.Person(height=1.72, hip=1.0, half_width=0.25)


def turn(roll: float, pitch: float, yaw: float) -> sim_ortak.Matrix:
    w, x, y, z = quaternion(roll, pitch, yaw)
    return rotation_of(SimpleNamespace(w=w, x=x, y=y, z=z))


def links(body_turn: sim_ortak.Matrix = IDENTITY) -> dict[str, Link]:
    """The links of the drone model as tez/sim/models/x500_kamera_35 has them: the camera tilted 35 degrees down."""
    return {
        sim_ortak.BODY: Link(BODY_AT, body_turn, (1.0, 0.0, 0.0, 0.0)),
        sim_ortak.CAMERA: Link(CAMERA_AT, turn(0.0, TILT, 0.0), quaternion(0.0, TILT, 0.0)),
    }


def seen(
    hip: tuple[float, float, float], model: sim_ortak.Matrix = IDENTITY, person: sim_ortak.Person = PERSON
) -> sim_ortak.Seen:
    return seen_by_camera(CAMERA, links(), DRONE, model, hip, person)


def length(v: tuple[float, ...]) -> float:
    return math.sqrt(sum(x * x for x in v))


def flat(m: sim_ortak.Matrix) -> list[float]:
    return [x for row in m for x in row]


def test_a_person_on_the_axis_of_the_camera_is_in_the_middle_of_the_picture() -> None:
    # The middle of the person (0.86 m above the ground) where the axis of the camera meets that height:
    # 9.205 - 0.86 m below the camera, so (9.205 - 0.86) / tan 35 deg in front of it.
    ahead = (CAMERA_PLACE[2] - PERSON.height / 2) / math.tan(TILT)
    result = seen((CAMERA_PLACE[0] + ahead, 0.0, PERSON.hip))
    u, v, u_min, v_min, u_max, v_max = result["picture"]
    assert (u, v) == pytest.approx((CX, CY), abs=1e-6)
    assert result["visible"] == 1.0
    assert result["los"] == pytest.approx((math.cos(TILT), 0.0, math.sin(TILT)), abs=1e-9)  # forward, right, down
    assert result["range"] == pytest.approx(ahead / math.cos(TILT), abs=1e-9)
    assert result["feet"] == pytest.approx((CAMERA_PLACE[0] + ahead, 0.0, 0.0))

    # The box, worked out by hand: from the head to the soles, and as wide as the shoulders where the person is
    # nearest to the camera (at the head, because the camera looks down).
    def depth_and_v(z: float) -> tuple[float, float]:
        dx, dz = CAMERA_PLACE[0] + ahead - CAMERA_PLACE[0], z - CAMERA_PLACE[2]
        depth, up = math.cos(TILT) * dx - math.sin(TILT) * dz, math.sin(TILT) * dx + math.cos(TILT) * dz
        return depth, CY - F * up / depth

    head_depth, v_head = depth_and_v(PERSON.height)
    _, v_feet = depth_and_v(0.0)
    half = PERSON.half_width * F / head_depth
    assert (u_min, u_max) == pytest.approx((CX - half, CX + half), abs=1e-6)
    assert (v_min, v_max) == pytest.approx((v_head, v_feet), abs=1e-6)


def test_the_pixel_of_a_known_pose_is_the_one_worked_out_by_hand() -> None:
    # The person's middle at (13, 2, 0.86), the camera at (0.09, 0, 9.205) looking 35 deg down (c = cos, s = sin):
    #   d = (12.91, 2, -8.345); in the camera: forward = c dx - s dz = 15.36175, left = 2, up = s dx + c dz = 0.56904
    #   u = cx - fx * left / forward = 960 - 1478.271 * 2 / 15.36175 = 767.539
    #   v = cy - fy * up / forward = 540 - 1478.271 * 0.56904 / 15.36175 = 485.240
    result = seen((13.0, 2.0, 1.0))
    assert result["picture"][:2] == pytest.approx((767.539, 485.240), abs=1e-3)
    #   los = (12.91, -2, 8.345) / 15.50184 in the body axes of PX4 (forward, right, down): left of the nose, below
    assert result["los"] == pytest.approx((0.832804, -0.129017, 0.538323), abs=1e-6)
    assert result["range"] == pytest.approx(15.501843, abs=1e-6)
    assert result["visible"] == 1.0


def test_a_person_on_the_edge_of_the_picture_is_partly_visible() -> None:
    # Far enough to the right that their middle is just on the right edge of the picture (u = 1920).
    forward = 15.361748  # as in the hand calculation above, for a person 12.91 m ahead
    right = (WIDTH - CX) * forward / F
    result = seen((13.0, -right, 1.0))
    u, _, u_min, _, u_max, _ = result["picture"]
    assert u == pytest.approx(WIDTH, abs=1.0)
    assert u_min < WIDTH < u_max  # the box reaches outside the picture
    assert 0.3 < result["visible"] < 0.7


def test_a_person_behind_the_camera_has_no_picture() -> None:
    # 15 m behind: the camera looks so steeply down that a person only 5 m behind is still in front of it
    result = seen((-15.0, 0.0, 1.0))
    assert result["picture"] is None
    assert result["visible"] == 0.0
    assert result["los"][0] < 0  # behind: the direction points backwards
    assert length(result["los"]) == pytest.approx(1.0, abs=1e-12)


def test_a_person_far_away_is_above_the_picture() -> None:
    # The camera looks 35 deg down and sees 20 deg above and below its axis: nothing less than 15 deg below the
    # horizon. 2 km away the person is 0.25 deg below it.
    result = seen((2000.0, 0.0, 1.0))
    assert result["visible"] == 0.0
    assert result["picture"] is not None and result["picture"][5] < 0  # the whole box is above the top edge
    assert result["range"] == pytest.approx(2000.0, rel=1e-3)
    assert length(result["los"]) == pytest.approx(1.0, abs=1e-12)


@pytest.mark.parametrize(
    ("hip", "expected"),
    [
        # the camera of a drone facing north is at (0, 0.09, 9.205); the middle of the person 0.14 m below the hip
        ((0.0, 30.0, 9.205 + 0.14), (1.0, 0.0, 0.0)),  # north of the camera, as high as it: ahead
        ((30.0, 0.09, 9.205 + 0.14), (0.0, 1.0, 0.0)),  # east of it: to the right of a drone facing north
        ((0.0, 0.09, -20.0), (0.0, 0.0, 1.0)),  # straight below it
    ],
)
def test_los_is_in_the_body_axes_of_px4(hip: tuple[float, float, float], expected: tuple[float, float, float]) -> None:
    # The drone faces north (yaw 90 deg): forward is north, right is east, down is down; the camera's tilt does
    # not count, the drone's turn does.
    result = seen(hip, turn(0.0, 0.0, math.pi / 2))
    assert result["los"] == pytest.approx(expected, abs=1e-9)


def test_los_has_length_one_whatever_the_drone_does() -> None:
    for k in range(50):
        model = turn(0.3 * math.sin(k), 0.2 * math.cos(3 * k), 0.7 * k)
        result = seen((13 * math.cos(k), 13 * math.sin(2 * k), 1.0), model)
        assert length(result["los"]) == pytest.approx(1.0, abs=1e-12)
        assert flat(result["body"]) == pytest.approx(flat(model))  # the body link is not turned in the model


def test_rotations() -> None:
    assert rotation_of(SimpleNamespace(w=1.0, x=0.0, y=0.0, z=0.0)) == IDENTITY
    left = turn(0.0, 0.0, math.pi / 2)  # a quarter turn to the left: x (east) becomes y (north)
    assert sim_ortak.apply(left, (1.0, 0.0, 0.0)) == pytest.approx((0.0, 1.0, 0.0))
    assert sim_ortak.apply_inverse(left, (0.0, 1.0, 0.0)) == pytest.approx((1.0, 0.0, 0.0))
    angles = (0.1, -0.2, 2.5)
    assert sim_ortak.angles_of(turn(*angles)) == pytest.approx(angles)
    a, b = quaternion(0.1, 0.2, 0.3), quaternion(-0.4, 0.5, 1.2)
    ab = sim_ortak.multiply(a, b)
    product = rotation_of(SimpleNamespace(w=ab[0], x=ab[1], y=ab[2], z=ab[3]))
    assert flat(product) == pytest.approx(flat(sim_ortak.times(turn(0.1, 0.2, 0.3), turn(-0.4, 0.5, 1.2))))


def test_pixel_of_a_point_behind_the_camera_is_none() -> None:
    assert sim_ortak.pixel(CAMERA, (0.0, 0.0, 0.0), IDENTITY, (-1.0, 0.0, 0.0)) is None
    assert sim_ortak.pixel(CAMERA, (0.0, 0.0, 0.0), IDENTITY, (10.0, 0.0, 0.0)) == (CX, CY)


def test_topics() -> None:
    assert sim_ortak.pose_topic("duz_alan") == "/world/duz_alan/pose/info"
    assert sim_ortak.clock_topic("duz_alan") == "/world/duz_alan/clock"
    assert (
        sim_ortak.camera_topic("duz_alan", "x500_kamera_35_0", "image")
        == "/world/duz_alan/model/x500_kamera_35_0/link/camera_link/sensor/imager/image"
    )
    assert sim_ortak.person_topic("bolum") == "/model/insan/bolum"
    assert sim_ortak.person_topic("rota", "insan2") == "/model/insan2/rota"


def test_messages_of_gazebo() -> None:
    assert sim_ortak.seconds(SimpleNamespace(sec=12, nsec=345_000_000)) == pytest.approx(12.345, abs=1e-12)
    info = SimpleNamespace(width=2304, height=1296, intrinsics=SimpleNamespace(k=[F, 0, CX, 0, F + 1, CY, 0, 0, 1]))
    assert sim_ortak.camera_of(info) == (2304, 1296, F, F + 1, CX, CY)
    place, still = SimpleNamespace(x=1.0, y=2.0, z=3.0), SimpleNamespace(w=1, x=0, y=0, z=0)
    pose = SimpleNamespace(position=place, orientation=still)
    assert sim_ortak.link_of(pose) == Link((1.0, 2.0, 3.0), IDENTITY, (1, 0, 0, 0))


def test_the_options_of_the_names() -> None:
    parser = argparse.ArgumentParser()
    sim_ortak.add_sim_arguments(parser)
    assert vars(parser.parse_args([])) == {"dunya": "duz_alan", "dron": "x500_kamera_35_0", "insan": "insan_izle"}
    parser = argparse.ArgumentParser()
    sim_ortak.add_sim_arguments(parser, drone=False)
    assert vars(parser.parse_args(["--dunya", "baska"])) == {"dunya": "baska", "insan": "insan_izle"}


def test_a_frame_is_paired_with_the_newest_places_not_later_than_it() -> None:
    history = [(1.00, "a"), (1.02, "b"), (1.04, "c")]
    assert sim_ortak.places_of_frame(history, 1.036) == (1.02, "b")  # not the later 1.04, though it has come
    assert sim_ortak.places_of_frame(history, 1.04) == (1.04, "c")  # the same moment
    assert sim_ortak.places_of_frame(history, 1.04 - 1e-7) == (1.04, "c")  # a float a little off: the same step
    assert sim_ortak.places_of_frame(history, 1.5) == (1.04, "c")
    assert sim_ortak.places_of_frame(history, 0.99) is None
    assert sim_ortak.places_of_frame([], 1.0) is None


# --- --px4-gidince-dur: a helper the interface started stops itself once its sim's PX4 is gone ---------------------


def fake_proc(root: Path, processes: dict[int, tuple[list[str], str | None]]) -> Path:
    """A /proc with these processes: pid -> (its arguments, its GZ_PARTITION or None for none)."""
    (root / "self").mkdir()
    for pid, (arguments, partition) in processes.items():
        folder = root / str(pid)
        folder.mkdir()
        (folder / "cmdline").write_bytes(b"".join(a.encode() + b"\0" for a in arguments))
        environment = ["HOME=/home/ekip"] + ([] if partition is None else [f"GZ_PARTITION={partition}"])
        (folder / "environ").write_bytes(b"".join(e.encode() + b"\0" for e in environment))
    return root


def test_a_px4_of_the_helpers_partition_and_instance_is_found(tmp_path: Path) -> None:
    proc = fake_proc(tmp_path, {
        10: (["/build/bin/px4", "-i", "1", "-d"], None),
        11: (["/build/bin/px4-listener", "--instance", "0"], None),  # a client of PX4, not PX4
        12: (["/build/bin/px4"], "claude_x"),  # another sim's PX4 (an agent's)
        13: (["python3", "px4_kopru.py", "--px4", "0"], None),
    })  # fmt: skip
    assert sim_ortak.px4_running(None, "", proc)
    assert sim_ortak.px4_running(1, "", proc)
    assert not sim_ortak.px4_running(0, "", proc)
    assert sim_ortak.px4_running(0, "claude_x", proc)
    assert not sim_ortak.px4_running(1, "claude_x", proc)
    assert not sim_ortak.px4_running(None, "claude_y", proc)


def test_px4_gone_is_told_once_it_was_seen_and_then_missing_the_seconds() -> None:
    there = [True]
    watch = sim_ortak.Px4Gone(3.0, lambda: there[0])
    assert not watch.gone(0.0)
    there[0] = False
    assert not watch.gone(1.0)  # first missed here
    assert not watch.gone(2.0)
    assert not watch.gone(3.0)
    assert watch.gone(4.0)


def test_a_px4_back_in_time_starts_the_wait_again_and_one_never_seen_stops_nothing() -> None:
    there = [True]
    watch = sim_ortak.Px4Gone(3.0, lambda: there[0])
    watch.gone(0.0)
    there[0] = False
    watch.gone(1.0)
    there[0] = True
    assert not watch.gone(2.0)  # PX4 started again (the "PX4 yeniden başladı" of the bridge)
    there[0] = False
    assert not watch.gone(3.0)
    assert not watch.gone(5.0)
    assert watch.gone(6.0)
    never = sim_ortak.Px4Gone(1.0, lambda: False)  # started before the sim: waits for its PX4, as without the option
    assert not any(never.gone(float(t)) for t in range(100))


def test_px4_is_looked_for_once_a_second_and_not_at_all_without_the_option() -> None:
    looks: list[float] = []
    watch = sim_ortak.Px4Gone(3.0, lambda: looks.append(0.0) or True)
    for t in (0.0, 0.3, 0.9, 1.0, 1.5, 2.1):
        watch.gone(t)
    assert len(looks) == 3  # at 0.0, 1.0, 2.1

    def nobody() -> bool:
        raise AssertionError("looked for PX4 without --px4-gidince-dur")

    off = sim_ortak.Px4Gone(None, nobody)
    assert not any(off.gone(float(t)) for t in range(10))


def test_the_option_and_its_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    def parsed(*options: str) -> float | None:
        parser = argparse.ArgumentParser()
        sim_ortak.add_px4_gone_argument(parser)
        return parser.parse_args(list(options)).px4_gidince_dur

    monkeypatch.delenv(sim_ortak.PX4_GONE_VARIABLE, raising=False)
    assert parsed() is None  # not given: the helper waits for the next PX4, as before
    assert parsed("--px4-gidince-dur", "10") == 10.0
    monkeypatch.setenv(sim_ortak.PX4_GONE_VARIABLE, "7")  # what the interface gives
    assert parsed() == 7.0
    assert parsed("--px4-gidince-dur", "2.5") == 2.5  # the option wins
    for wrong in ("0", "-1", "nan", "inf", "on"):
        with pytest.raises(SystemExit):
            parsed("--px4-gidince-dur", wrong)


# --- One sender at a port (real sockets) ----------------------------------------------------------------------------


@pytest.fixture
def held() -> Iterator[mavutil.mavudp]:
    """A link of pymavlink that holds a free UDP port, as a sender that runs already."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    link = mavutil.mavlink_connection(f"udpin:127.0.0.1:{port}")
    yield link
    link.close()


def device_of(link: mavutil.mavudp) -> str:
    return "udpin:{}:{}".format(*link.port.getsockname())


def test_a_port_is_in_use_while_a_link_of_pymavlink_holds_it_and_free_at_once_after(held: mavutil.mavudp) -> None:
    device, port = device_of(held), held.port.getsockname()[1]
    second = mavutil.mavlink_connection(device)  # pymavlink and Linux let a second program in without a word
    second.close()
    assert sim_ortak.port_in_use(device) == port
    assert sim_ortak.port_in_use(f"udp:127.0.0.1:{port}") == port
    held.close()
    assert sim_ortak.port_in_use(device) is None
    for other in (f"udpout:127.0.0.1:{port}", "/dev/ttyAMA0", f"tcp:127.0.0.1:{port}"):  # they wait at no UDP port
        assert sim_ortak.port_in_use(other) is None


@pytest.mark.parametrize("script", ["yon_paylas.py", "konum_paylas.py"])
def test_a_second_sender_at_a_port_ends_with_the_reason(held: mavutil.mavudp, script: str) -> None:
    """It went on without an error, took PX4's heartbeats from the first one, and both sent to PX4."""
    port = held.port.getsockname()[1]
    done = subprocess.run(
        [sys.executable, str(Path(sim_ortak.__file__).parent / script), "--baglanti", f"udpin:127.0.0.1:{port}"],
        capture_output=True, text=True, timeout=15, env={**os.environ, "GZ_PARTITION": f"test_{os.getpid()}"},
    )  # fmt: skip
    assert done.returncode == 1 and "PX4 bekleniyor" not in done.stdout
    (line,) = done.stderr.splitlines()  # the interface shows the last line of a helper that ends at once
    assert line.startswith(f"HATA: UDP portu {port} kullanımda") and "önce onu kapatın" in line


def test_a_script_started_again_waits_for_the_one_that_is_ending(held: mavutil.mavudp) -> None:
    ending = threading.Timer(0.3, held.close)
    ending.start()
    sim_ortak.need_free_port(device_of(held), "başka bir gönderici")  # no SystemExit
    ending.join()
