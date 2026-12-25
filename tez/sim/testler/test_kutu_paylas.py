"""kutu_paylas.py: the messages of the box it publishes (one for every frame, stamped as the frame), the box itself
(the one of sim_yon_paylas, not cut to the picture, empty behind the camera), the ground truth direction next to it
(the AF_LOS of sim_yon_paylas and the los_x/y/z of the record for the same places), and the height of the person it
uses."""

import argparse
import csv
import json
import math
import re
import signal
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import pytest
from gz.msgs10.double_pb2 import Double
from gz.msgs10.float_v_pb2 import Float_V

import gercek_degerler
import kutu_paylas
import sahte
import sim_ortak
import yon_paylas
from sahte import SahteSim

AHEAD = (13.0, 0.0, 1.0)  # the person in the picture, 13 m in front of the drone
BEHIND = (-15.0, 0.0, 1.0)  # behind the camera: not in the picture
FILES_PERSON = sim_ortak.person_of(sim_ortak.MESH_HEIGHT)  # what sahte.scenario tells by default: hip at 1.0 m
Hip = Callable[[float], tuple[float, float, float]]


def hip(t: float) -> tuple[float, float, float]:
    """In the picture for the first two seconds (and walking to the left), then behind the drone."""
    return (AHEAD[0], 0.5 * t, AHEAD[2]) if t < 2.0 else BEHIND


def run(monkeypatch: pytest.MonkeyPatch, events: list, *options: str) -> tuple[SahteSim, list[Float_V]]:
    """Runs the script against the events; what it published on /model/insan/kutu."""
    sim = SahteSim(monkeypatch, kutu_paylas, events)
    monkeypatch.setattr(sys, "argv", ["kutu_paylas.py", *options])
    kutu_paylas.main()
    publisher = sim.node.publishers[kutu_paylas.BOX_TOPIC]
    assert publisher.message_type is Float_V
    return sim, publisher.messages


def seen_at(t: float, where: Hip = hip, person: sim_ortak.Person = FILES_PERSON) -> sim_ortak.Seen:
    """What the camera sees at the time t, from the places the scenario sends at t, of a person of that size."""
    message = sahte.poses(t, where(t))
    places = {pose.name: pose for pose in message.pose}
    links = {name: sim_ortak.link_of(places[name]) for name in (sim_ortak.BODY, sim_ortak.CAMERA)}
    drone = places[sim_ortak.DRONE]
    return sim_ortak.seen_by_camera(
        sahte.CAMERA,
        links,
        sim_ortak.position_of(drone),
        sim_ortak.rotation_of(drone.orientation),
        sim_ortak.position_of(places[sim_ortak.PERSON]),
        person,
    )


def angle_deg(a: Sequence[float], b: Sequence[float]) -> float:
    """The angle between two directions [degrees] (atan2 of the cross and the dot product: exact also for tiny
    angles, where acos of the dot product is not)."""
    cross = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    return math.degrees(math.atan2(math.hypot(*cross), sum(x * y for x, y in zip(a, b, strict=True))))


def places_time(frame: float) -> float:
    """The time of the newest pose message of the scenario not later than the frame: sahte.scenario steps every
    4 ms and sends the poses every fifth step (20 ms), before the frame of the same step."""
    step = round(frame / 0.004)
    return (step - step % 5) * 0.004


def frame_stamps(events: list) -> list[tuple[int, int]]:
    """The stamps of the frames (camera_info) of the events: (sec, nsec)."""
    camera = sim_ortak.camera_topic(sim_ortak.WORLD, sim_ortak.DRONE, "camera_info")
    return [
        (m.header.stamp.sec, m.header.stamp.nsec) for _, topic, m in events if topic == camera and m is not sahte.OPENS
    ]


def test_the_topic_is_that_of_the_person() -> None:
    assert kutu_paylas.BOX_TOPIC == "/model/insan/kutu"


def test_one_message_for_every_frame_stamped_as_the_frame(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    events = sahte.scenario(3.0, hip)
    _, messages = run(monkeypatch, events)
    stamps = [(m.header.stamp.sec, m.header.stamp.nsec) for m in messages]
    # every frame, to the nanosecond, in order; the first only once the height is told (the scenario tells it at 0 s)
    assert stamps == frame_stamps(events)
    assert len(messages) == 91  # 3 s at 30 frames a second, and the frame at 0 s
    in_picture = behind = 0
    for message in messages:
        t = sim_ortak.seconds(message.header.stamp)
        seen = seen_at(places_time(t))
        if t < 2.0:
            assert len(message.data) == 8
            u_min, v_min, u_max, v_max, visible, *los = message.data
            assert (u_min, v_min, u_max, v_max) == pytest.approx(seen["picture"][2:], abs=1e-3)  # float32
            assert visible == pytest.approx(seen["visible"], abs=1e-6)
            assert u_min < u_max and v_min < v_max and 0 < visible <= 1
            assert angle_deg(los, seen["los"]) < 1e-5  # the ground truth direction, float32
            assert math.hypot(*los) == pytest.approx(1.0, abs=1e-6)
            in_picture += 1
        else:
            assert list(message.data) == []  # behind the camera: no box
            behind += 1
    assert in_picture == 60 and behind == 31
    out = capsys.readouterr().out
    assert "Kutu ve yön /model/insan/kutu topic'inde yayınlanacak" in out
    assert re.search(r"insanın %100'i görüntüde   saniyede (29|30|31) kutu   konum karenin [ 1]\d ms öncesinden", out)
    assert "insan kameranın arkasında: boş kutu" in out
    # the direction as sim_yon_paylas writes it: the person walks to the left, below the camera
    assert re.search(r"yön +\d+\.\d° solda, +\d+\.\d° aşağıda   insanın %100'i görüntüde", out)
    assert "Kutu yayını durdu: 91 mesaj yayınlandı." in out


def test_the_box_is_not_cut_to_the_picture(monkeypatch: pytest.MonkeyPatch) -> None:
    """At the right edge of the picture: the box reaches beyond it, and the share inside is less than all."""

    def at_the_edge(t: float) -> tuple[float, float, float]:
        return (13.0, -9.95, 1.0)  # y to the right: the middle of the person at the right edge (u ~ 2301)

    _, messages = run(monkeypatch, sahte.scenario(0.5, at_the_edge))
    assert messages
    for message in messages:
        u_min, v_min, u_max, v_max, visible, *los = message.data
        assert u_min < sahte.WIDTH < u_max  # not cut
        assert 0.2 < visible < 0.8
        seen = seen_at(places_time(sim_ortak.seconds(message.header.stamp)), at_the_edge)
        assert u_max == pytest.approx(seen["picture"][4], abs=1e-3)
        assert angle_deg(los, seen["los"]) < 1e-5  # the direction also when only a part of the person is seen


def early_poses(events: list) -> tuple[list, int]:
    """The events with every third pose message that comes 4 ms after a frame handed over just before that frame,
    as Gazebo was seen to do (the poses and the frames come from different threads); and how many were moved."""
    camera = sahte.world_topics()[2]
    out = list(events)
    found = moved = 0
    for i in range(len(out) - 1, 0, -1):
        if out[i][1] != sim_ortak.pose_topic(sim_ortak.WORLD) or out[i][2] is sahte.OPENS:
            continue
        before = [j for j in range(max(0, i - 3), i) if out[j][1] == camera and out[j][2] is not sahte.OPENS]
        if before:
            found += 1
            if found % 3 == 0:
                out.insert(before[-1], out.pop(i))
                moved += 1
    return out, moved


def test_the_box_is_the_one_of_sim_yon() -> None:
    """The frames and the places sim_yon_paylas notes (yon_paylas.Simulation) are those the box is made of, also when a
    pose message stamped after a frame comes before it: both pair the frame by its stamp (places_of_frame)."""
    events, moved = early_poses(sahte.scenario(2.0, hip))
    assert moved >= 5
    simulation = yon_paylas.Simulation(sim_ortak.DRONE, sim_ortak.PERSON)
    node = sahte.FakeNode()
    node.subscribe(None, sim_ortak.pose_topic(sim_ortak.WORLD), simulation.on_poses)
    node.subscribe(None, sahte.world_topics()[2], simulation.on_camera)
    published: list[Float_V] = []
    boxes = kutu_paylas.Boxes(sim_ortak.DRONE, sim_ortak.PERSON, published.append, sim_ortak.HeightListener())
    node.subscribe(None, sim_ortak.pose_topic(sim_ortak.WORLD), boxes.on_poses)
    node.subscribe(None, sahte.world_topics()[2], boxes.on_camera)
    node.subscribe(None, sim_ortak.person_topic("boy"), boxes.height.on_height)
    for _, topic, message in events:
        if message is not sahte.OPENS:
            node.deliver(topic, message)
    frames = simulation.new_frames()
    assert len(frames) == len(published) == 61
    for (t, *places), box in zip(frames, published, strict=True):
        assert t == pytest.approx(places_time(sim_ortak.seconds(box.header.stamp)), abs=1e-9)  # not a later pose
        seen = sim_ortak.seen_by_camera(simulation.camera, simulation.links, *places, FILES_PERSON)
        assert list(box.data) == pytest.approx(kutu_paylas.box_of(seen), abs=1e-3)


def test_the_places_are_not_later_than_the_frame() -> None:
    """A pose message stamped after the frame may come before its camera_info: the box is made of the places of
    the newest pose not later than the frame, and stamped as the frame."""
    published: list[Float_V] = []
    height = sim_ortak.HeightListener()
    height.on_height(sahte.height(sim_ortak.MESH_HEIGHT))
    boxes = kutu_paylas.Boxes(sim_ortak.DRONE, sim_ortak.PERSON, published.append, height)

    def walking(t: float) -> tuple[float, float, float]:
        return (AHEAD[0], 5.0 * t, AHEAD[2])  # fast, so that 20 ms make a difference

    boxes.on_camera(sahte.camera_info(1.0))  # nothing known yet: nothing published
    assert published == []
    boxes.on_poses(sahte.poses(1.02, walking(1.02)))
    boxes.on_poses(sahte.poses(1.04, walking(1.04)))
    boxes.on_camera(sahte.camera_info(1.036))  # the frame at 1.036 s comes after the poses of 1.02 and 1.04 s
    (box,) = published
    assert (box.header.stamp.sec, box.header.stamp.nsec) == (1, 36_000_000)
    assert list(box.data) == pytest.approx(kutu_paylas.box_of(seen_at(1.02, walking)), abs=1e-3)
    assert list(box.data) != pytest.approx(kutu_paylas.box_of(seen_at(1.04, walking)), abs=1e-3)
    boxes.on_camera(sahte.camera_info(1.04))  # a frame of the same moment as a pose: that pose
    assert list(published[1].data) == pytest.approx(kutu_paylas.box_of(seen_at(1.04, walking)), abs=1e-3)
    boxes.on_poses(sahte.poses(0.02, walking(0.02)))  # the simulation was started again: the earlier places go
    boxes.on_camera(sahte.camera_info(0.01))
    assert len(published) == 2


def test_box_of() -> None:
    seen = seen_at(0.0)
    assert kutu_paylas.box_of(seen) == [*seen["picture"][2:], seen["visible"], *seen["los"]]
    assert kutu_paylas.box_of({**seen, "picture": None, "visible": 0.4}) == []  # partly behind the camera


def test_the_direction_is_there_also_outside_the_picture(monkeypatch: pytest.MonkeyPatch) -> None:
    """In front of the camera but out of the picture (none of the person seen): the box and the direction are
    there, the visible share is 0; whether it is "in the picture" is for the reader to decide (sim_yon_paylas: at
    least half of the person)."""

    def far_to_the_side(t: float) -> tuple[float, float, float]:
        return (13.0, -30.0, 1.0)  # 30 m to the right, 13 m ahead: beyond the right edge of the picture

    _, messages = run(monkeypatch, sahte.scenario(0.3, far_to_the_side))
    assert messages
    for message in messages:
        assert len(message.data) == 8 and message.data[4] == 0.0
        seen = seen_at(places_time(sim_ortak.seconds(message.header.stamp)), far_to_the_side)
        assert angle_deg(message.data[5:], seen["los"]) < 1e-5
        assert message.data[6] > 0.8  # [forward, right, down]: well to the right


def test_the_direction_is_that_of_sim_yon_paylas_and_of_the_record(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """The same scenario through the three scripts: for every frame the direction of sim_kutu_paylas is the one
    sim_yon_paylas sends as AF_LOS (data[0..2], matched by time_usec, the time of the places of the frame), and the
    los_x/y/z of gercek_degerler.csv in the line of those places (written with 5 decimals)."""
    events = sahte.scenario(3.0, hip)
    _, boxes = run(monkeypatch, events)
    sent = SahteSim(monkeypatch, yon_paylas, events)
    monkeypatch.setattr(sys, "argv", ["yon_paylas.py"])
    yon_paylas.main()
    (link,) = sent.links
    # sim_yon_paylas sends from the frames after it has found PX4 (sahte: after 1 s) and gz-transport (2 s)
    af_los = {m.time_usec: m.data[0:3] for m in link.messages() if m.data[5] == 1.0}

    names = argparse.Namespace(cikti_dosyasi=str(tmp_path / "kayit.csv"), dron=sim_ortak.DRONE, insan=sim_ortak.PERSON)
    record = gercek_degerler.Recorder(names)
    record.on_camera(sahte.camera_info())
    record.height.on_height(sahte.height(sim_ortak.MESH_HEIGHT))
    for _, topic, message in events:
        if topic == sim_ortak.pose_topic(sim_ortak.WORLD) and message is not sahte.OPENS:
            record.on_poses(message)
    record.close()
    with open(tmp_path / "kayit.csv", newline="") as file:
        lines = {line["t"]: line for line in csv.DictReader(file)}

    matched = 0
    for box in boxes:
        if not box.data:
            continue
        t = places_time(sim_ortak.seconds(box.header.stamp))
        los = box.data[5:]
        line = lines[f"{t:.3f}"]
        recorded = [float(line[name]) for name in ("los_x", "los_y", "los_z")]
        assert los == pytest.approx(recorded, abs=5.1e-6)  # the record rounds to 5 decimals
        if round(t * 1e6) in af_los:  # sim_yon_paylas said "in the picture": the direction of this very frame
            assert angle_deg(los, af_los[round(t * 1e6)]) < 1e-5  # both float32
            matched += 1
    assert matched == len(af_los) >= 10


def test_a_hidden_person_is_not_in_the_picture_for_that_long_only(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """/model/insan/sakla: 0.2 sim seconds behind a tree. The frames of that time say 0 % of the person; the box and
    the direction in them, and every other frame, are those of a person who is not hidden."""
    events = sahte.scenario(1.0, lambda t: AHEAD)
    _, plain = run(monkeypatch, events)
    hide = Double()
    hide.data = 0.2
    middle = len(events) // 2
    at = events[middle][0]
    hidden = [*events[:middle], (at, kutu_paylas.HIDE_TOPIC, hide), *events[middle:]]
    _, boxes = run(monkeypatch, hidden)
    assert "0,2 sn saklanıyor" in capsys.readouterr().out
    assert [b.header.stamp for b in boxes] == [b.header.stamp for b in plain]
    times = [sim_ortak.seconds(b.header.stamp) for b, was in zip(boxes, plain, strict=True) if b.data != was.data]
    assert len(times) in (6, 7)  # 30 frames a second
    assert times[-1] - times[0] < 0.2
    for box, was in zip(boxes, plain, strict=True):
        assert [*box.data[:4], *box.data[5:]] == [*was.data[:4], *was.data[5:]]
        assert box.data[4] == (0 if sim_ortak.seconds(box.header.stamp) in times else was.data[4])


def test_a_person_hidden_before_the_simulation_started_again_is_seen_in_the_new_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The time they were hidden in is of the old simulation: the new one comes to the same time again."""
    events = sahte.scenario(1.0, lambda t: AHEAD)
    hide = Double()
    hide.data = 0.2
    middle = len(events) // 2
    first = [*events[:middle], (events[middle][0], kutu_paylas.HIDE_TOPIC, hide), *events[middle:]]
    _, plain = run(monkeypatch, events)
    again = [(real + 1.1, topic, message) for real, topic, message in events]
    _, boxes = run(monkeypatch, [*first, *again])
    assert [list(b.data) for b in boxes[-len(plain) :]] == [list(b.data) for b in plain]


def test_the_box_is_that_of_a_person_of_the_height_the_plugin_tells(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    tall = sim_ortak.person_of(1.85)

    def tall_hip(t: float) -> tuple[float, float, float]:
        return (AHEAD[0], 0.5 * t, tall.hip)

    _, messages = run(monkeypatch, sahte.scenario(1.0, tall_hip, person_height=1.85))
    assert len(messages) == 31
    for message in messages:
        t = places_time(sim_ortak.seconds(message.header.stamp))
        assert list(message.data) == pytest.approx(kutu_paylas.box_of(seen_at(t, tall_hip, tall)), abs=1e-3)
        wrong = kutu_paylas.box_of(seen_at(t, tall_hip, sim_ortak.DEFAULT_PERSON))
        assert abs(message.data[1] - wrong[1]) > 4  # [pixels] the top of the head (4.7 px at 1920 x 1080)
    assert "İnsanın boyu 1.85 m (Gazebo'daki insan eklentisinin söylediği)." in capsys.readouterr().out


def test_without_the_height_nothing_is_published_until_the_default_is_taken(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def standing(t: float) -> tuple[float, float, float]:
        return AHEAD

    _, messages = run(monkeypatch, sahte.scenario(5.0, standing, person_height=None))
    first = sim_ortak.seconds(messages[0].header.stamp)
    assert sim_ortak.HEIGHT_WAIT - 0.05 <= first <= sim_ortak.HEIGHT_WAIT + 0.05  # asked at the first frame (0 s)
    for message in messages:
        expected = seen_at(places_time(sim_ortak.seconds(message.header.stamp)), standing, sim_ortak.DEFAULT_PERSON)
        assert list(message.data) == pytest.approx(kutu_paylas.box_of(expected), abs=1e-3)
    assert "UYARI: Gazebo insanın boyunu söylemedi" in capsys.readouterr().out


def test_without_a_simulation_it_says_so(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    _, messages = run(monkeypatch, [(7.0, "/nothing", None)])
    assert messages == []
    out = capsys.readouterr().out
    assert "Henüz yayınlanan kutu yok: simülasyon açık mı" in out
    assert "Kutu yayını durdu: 0 mesaj yayınlandı." in out


# --- The live state of the box Ground truth (Adım 51, m06 spec requirement 13) ---------------------------------------


def run_with_status(monkeypatch: pytest.MonkeyPatch, events: list, *options: str) -> tuple[list[Float_V], list[dict]]:
    """The boxes and the messages of the live state (as dicts) of a run."""
    sim, boxes = run(monkeypatch, events, *options)
    status = [json.loads(message.data) for message in sim.node.publishers[sim_ortak.STATUS_TOPIC].messages]
    return boxes, status


def test_the_live_state(monkeypatch: pytest.MonkeyPatch) -> None:
    """Twice a second: the rule of "target", the last box, direction and distance, the rate; the metrics of the last
    30 sim seconds. Two seconds in front of the camera, two behind it: half the messages empty, half with a target."""
    boxes, status = run_with_status(monkeypatch, sahte.scenario(4.0, hip))
    assert status[-1]["status"] == "off"
    running = [s for s in status if s["status"] == "running"]
    assert len(running) >= 7
    first = running[0]
    assert (first["surum"], first["program"], first["slot"], first["option"], first["name"]) == (
        1, "sim_kutu_paylas", "ground_truth", "acik", "kutu_paylas.py"
    )  # fmt: skip
    assert first["ayarlar"] == {"gorunen_esigi": 0.5} and first["gercek"] is False
    ahead = [s for s in running if s["output"]["box"] is not None]
    behind = [s for s in running if s["output"]["box"] is None]
    assert ahead and behind
    out = ahead[0]["output"]
    seen = seen_at(places_time(out["t"]))
    assert out["box"] == pytest.approx(list(seen["picture"][2:]), abs=0.05)
    assert out["direction"] == pytest.approx(list(seen["los"]), abs=1e-4)
    assert out["range_m"] == pytest.approx(seen["range"], abs=0.01)
    assert out["visible"] == 1.0 and out["target"] is True
    assert out["right_deg"] < 0 and out["down_deg"] > 0  # walking to the left, below the camera
    assert behind[-1]["output"]["target"] is False and behind[-1]["output"]["direction"] is None
    assert 0 <= first["input"]["age_ms"] < 20
    metrics = status[-1]["metrikler"]
    assert metrics["frames"] == len(boxes) and metrics["frames_without_box"] == 0
    assert metrics["msg_hz"] == pytest.approx(30.0, abs=0.5)
    assert metrics["empty_share"] == pytest.approx(0.5, abs=0.02)
    assert metrics["target_share"] == pytest.approx(0.5, abs=0.02)
    assert running[-1]["hz"] == pytest.approx(30.0, abs=1.0)
    for s in status:
        assert len(sim_ortak.status_text(s).encode()) <= sim_ortak.STATUS_LIMIT


def test_the_visible_threshold_is_the_rule_of_target_only(monkeypatch: pytest.MonkeyPatch) -> None:
    """--gorunen is the rule of sim_yon_paylas (target = at least this share in the picture): it changes the verdict
    the box shows, never the boxes published."""
    boxes, _ = run_with_status(monkeypatch, sahte.scenario(4.0, hip))
    same, status = run_with_status(monkeypatch, sahte.scenario(4.0, hip), "--gorunen", "0")
    assert [list(b.data) for b in boxes] == [list(b.data) for b in same]
    assert status[-1]["ayarlar"] == {"gorunen_esigi": 0.0}
    assert status[-1]["metrikler"]["target_share"] == 1.0  # at least 0 % in the picture: always


@pytest.mark.parametrize("value", ["-0.1", "1.5"])
def test_a_wrong_threshold_is_refused(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture, value) -> None:
    SahteSim(monkeypatch, kutu_paylas, [])
    monkeypatch.setattr(sys, "argv", ["kutu_paylas.py", "--gorunen", value])
    with pytest.raises(SystemExit):
        kutu_paylas.main()
    assert "--gorunen" in capsys.readouterr().err


def test_without_frames_the_state_says_why(monkeypatch: pytest.MonkeyPatch) -> None:
    """No frame of the camera: no_data and why; the frames that come without a known height are counted."""
    poses = sim_ortak.pose_topic(sim_ortak.WORLD)
    no_frames = [e for e in sahte.scenario(2.0, hip) if e[1] in (poses, sim_ortak.person_topic("boy"))]
    _, status = run_with_status(monkeypatch, no_frames)
    assert {s["status"] for s in status[:-1]} == {"no_data"}
    assert "kamera karesi gelmiyor" in status[0]["reason"]
    _, status = run_with_status(monkeypatch, sahte.scenario(2.0, hip, person_height=None))
    waiting = [s for s in status if s["status"] == "no_data" and s["metrikler"]["frames"]]
    assert waiting and "boyu" in waiting[0]["reason"]
    assert waiting[-1]["metrikler"]["frames_without_box"] == waiting[-1]["metrikler"]["frames"]


def test_the_message_rate_counts_the_time_of_the_messages_only() -> None:
    """The span of msg_hz was that of every frame of the window, the messages only those published: a
    window whose first second had no messages yet (the height not known) gave ~29 instead of 30."""
    boxes = kutu_paylas.Boxes("dron", "insan", lambda message: None, sim_ortak.HeightListener(lambda text: None))
    for n in range(300):  # 10 s of frames, 30 a second; in the first second no box yet
        boxes.window.add(n / 30, (n >= 30, False, True))
    metrics = boxes.live_state(0.0)["metrikler"]
    assert metrics["frames"] == 300 and metrics["frames_without_box"] == 30
    assert metrics["msg_hz"] == pytest.approx(30.0)


def test_with_px4_yoksa_dur_it_stops_as_after_ctrl_c_once_px4_is_gone(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    monkeypatch.delenv(sim_ortak.PX4_GONE_VARIABLE, raising=False)
    events = sahte.scenario(20.0, lambda t: AHEAD)
    sim = SahteSim(monkeypatch, kutu_paylas, events)
    monkeypatch.setattr(sim_ortak, "px4_running", lambda instance=None, partition="": sim.now < 1.5)
    monkeypatch.setattr(sys, "argv", ["kutu_paylas.py", "--px4-yoksa-dur", "3"])
    kutu_paylas.main()
    out = capsys.readouterr().out
    assert not sim.interrupted  # it stopped by itself, before the Ctrl+C at the end of the scenario
    assert 4.4 <= sim.now <= 6.0  # first missed within a second after 1.5 s, gone 3 s later
    assert "PX4 3 sn'dir çalışmıyor (--px4-yoksa-dur 3)" in out
    assert re.search(r"Kutu yayını durdu: \d+ mesaj yayınlandı\.\s*$", out)  # the same last line as after Ctrl+C


def test_without_the_option_it_waits_for_the_next_px4(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(sim_ortak.PX4_GONE_VARIABLE, raising=False)
    events = sahte.scenario(20.0, lambda t: AHEAD)
    sim = SahteSim(monkeypatch, kutu_paylas, events)
    monkeypatch.setattr(sim_ortak, "px4_running", lambda instance=None, partition="": sim.now < 1.5)
    monkeypatch.setattr(sys, "argv", ["kutu_paylas.py"])
    kutu_paylas.main()
    assert sim.interrupted


def test_a_ctrl_c_while_it_stops_by_itself_does_not_cut_the_ending_short(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture
) -> None:
    """As in test_konum_paylas: the interface's Ctrl+C during the script's own stop must not raise out of main()."""
    monkeypatch.delenv(sim_ortak.PX4_GONE_VARIABLE, raising=False)
    sim = SahteSim(monkeypatch, kutu_paylas, sahte.scenario(20.0, lambda t: AHEAD))
    monkeypatch.setattr(sim_ortak, "px4_running", lambda instance=None, partition="": sim.now < 1.5)
    monkeypatch.setattr(sys, "argv", ["kutu_paylas.py", "--px4-yoksa-dur", "3"])

    def print_with_a_ctrl_c(*values: object, **options: object) -> None:
        if any("durdu" in str(v) for v in values):  # the last line: the stop is under way
            handler = sim.handlers.get(signal.SIGINT)
            if callable(handler):
                handler(signal.SIGINT, None)
        print(*values, **options)  # type: ignore[call-overload]

    monkeypatch.setattr(kutu_paylas, "print", print_with_a_ctrl_c, raising=False)
    try:
        kutu_paylas.main()
    except KeyboardInterrupt:
        pytest.fail("the second Ctrl+C left main(): run_script exits with 130 and a traceback")
    assert not sim.interrupted
    assert re.search(r"Kutu yayını durdu: \d+ mesaj yayınlandı\.\s*$", capsys.readouterr().out)
