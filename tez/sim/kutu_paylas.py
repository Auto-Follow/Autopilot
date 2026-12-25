#!/usr/bin/env python3
"""Publishes the ground truth of the person in every frame of the drone's camera, for the vision chain (Vision, m12):
the true box, what a detector without any error would find (the "perfect box" detector), and the true direction to
the person (the option "ground truth direction" of the slot pikselden_yon). One message for every frame of the camera
(30 a second), on the topic /model/insan/kutu (BOX_TOPIC), as a gz.msgs.Float_V:

    header.stamp    the time of the simulation at which the camera took the frame: the stamp of the frame itself
                    (the chain matches the box with its frame by this stamp)
    data            [u_min, v_min, u_max, v_max, visible, los_x, los_y, los_z]:
                    the box around the person [pixels of the full picture, u from the left edge, v from the top
                    edge], not cut to the picture (it may reach beyond its edges); the share of the person that is
                    inside the picture (0 ... 1); and the direction camera -> middle of the person, length 1, in
                    the body axes of PX4 (forward, right, down), whatever the share (whether the person counts as
                    "in the picture" is for the reader: sim_yon_paylas says so from half of them)
                    []: the person is (partly) behind the camera, there is no box and no direction

The first five numbers are those of the messages before the direction was added (Adım 49): a reader of "at least
five" reads both. The numbers are float32 (Float_V): the direction is off by less than 1e-5 degrees.

The box and the direction are those of sim_yon_paylas (seen_by_camera in sim_ortak.py, the same places of the same
frame): the direction is the one sim_yon_paylas sends for the frame as AF_LOS, and the one gercek_degerler.py writes
as los_x/y/z for those places. The person is as tall as the plugin of the person tells (INSAN_BOYU); nothing is
published until the height is known (it comes within a second; told nothing for 3 s, the person of 1.72 m is taken
and it is said).

When the camera takes a frame is known from the small message camera_info, which Gazebo sends with every frame and
stamps as the picture itself; the picture (1920 x 1080, or 2304 x 1296 with KAMERA_BOYUTU) is not listened to:
taking it slows the simulation down.
The places are those of the newest pose message (50 a second) not later than the frame (places_of_frame in
sim_ortak.py, as sim_yon_paylas pairs them).

To try a short loss of the person (behind a tree), hide them for some seconds of the simulation: in the frames of that
time the share is 0, the box and the direction stay, the camera picture does not change. For 0.8 s:

    gz topic -t /model/insan/sakla -m gz.msgs.Double -p 'data: 0.8'

Twice a second it tells its live state on /auto_follow/sim_durum (sim_ortak.STATUS_TOPIC; the box Ground truth of
the interface, m06 spec requirement 13): the rule of "target" (at least --gorunen of the person in the picture, as
sim_yon_paylas decides; the threshold changes no message on /model/insan/kutu, only the verdict shown), the last box,
direction and distance, the rate, and the metrics of the last 30 sim seconds.

It is a script of its own, not a part of sim_yon_paylas: the box is needed also while the vision chain itself shares the
direction with PX4 and sim_yon_paylas is not running. Start it before or while the simulation runs:

    python3 kutu_paylas.py

Stop it with Ctrl+C.
"""

import argparse
import collections
import math
import signal
import threading
import time
from collections.abc import Callable, Sequence

from gz.msgs10.camera_info_pb2 import CameraInfo
from gz.msgs10.double_pb2 import Double
from gz.msgs10.float_v_pb2 import Float_V
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.stringmsg_pb2 import StringMsg
from gz.transport13 import Node

from sim_ortak import (
    BODY,
    CAMERA,
    STATUS_PERIOD,
    STATUS_TOPIC,
    HeightListener,
    Link,
    Matrix,
    RateCounter,
    Seen,
    Vector,
    Window,
    add_px4_gone_argument,
    add_sim_arguments,
    camera_of,
    camera_topic,
    link_of,
    person_topic,
    places_of_frame,
    pose_topic,
    position_of,
    px4_watch,
    rotation_of,
    rounded,
    run_script,
    seconds,
    seen_by_camera,
    status_entry,
    status_text,
)

BOX_TOPIC = person_topic("kutu")  # /model/insan/kutu: the box of the actor insan of the world
HIDE_TOPIC = person_topic("sakla")  # /model/insan/sakla: hide the person for so many seconds of the simulation
# The places at one moment: time of the simulation [s], place and rotation of the drone model, hip of the person.
Places = tuple[float, Vector, Matrix, Vector]
HISTORY = 50  # pose messages kept (1 s of them): a frame is at most one of their intervals (20 ms) newer
VISIBLE = 0.5  # the default of --gorunen: "target" from half of the person in the picture (as sim_yon_paylas)
FRAMES_GONE = 2.0  # [s] of real time without a frame of the camera: the live state warns


def box_of(seen: Seen) -> list[float]:
    """The data of the message for what the camera sees: [u_min, v_min, u_max, v_max, visible, los_x, los_y,
    los_z], or [] when (a part of) the person is behind the camera."""
    if seen["picture"] is None:
        return []
    _, _, u_min, v_min, u_max, v_max = seen["picture"]
    return [u_min, v_min, u_max, v_max, seen["visible"], *seen["los"]]


def angles(los: Sequence[float]) -> tuple[float, float]:
    """[deg] how far right (+) and down (+) of the nose of the drone a direction (forward, right, down) is."""
    return math.degrees(math.atan2(los[1], los[0])), math.degrees(math.atan2(los[2], math.hypot(los[0], los[1])))


def direction_text(los: list[float]) -> str:
    """The direction as sim_yon_paylas writes it on the screen: "yön  0.5° solda, 33.0° aşağıda"."""
    right, down = angles(los)
    return (
        f"yön {abs(right):4.1f}° {'sağda' if right >= 0 else 'solda'}, "
        f"{abs(down):4.1f}° {'aşağıda' if down >= 0 else 'yukarıda'}"
    )


class Boxes:
    """Keeps where the drone and the person are, and makes the message of the box for every frame of the camera.
    Gazebo calls on_poses and on_camera from its own threads, so both hold a lock. publish: sends a message."""

    def __init__(
        self,
        drone_name: str,
        person_name: str,
        publish: Callable[[Float_V], object],
        height: HeightListener,
        visible: float = VISIBLE,
    ) -> None:
        self.drone_name, self.person_name = drone_name, person_name
        self.publish = publish
        self.height = height
        self.visible = visible  # the threshold of "target" (--gorunen)
        self.lock = threading.Lock()
        self.links: dict[str, Link] = {}  # where the body ("base_link") and the camera ("camera_link") sit
        self.history: collections.deque[Places] = collections.deque(maxlen=HISTORY)
        self.sent = 0  # messages published
        self.frames = 0  # frames of the camera seen
        self.last: tuple[float, list[float], float] | None = None  # time of the frame, data, time of the places
        self.last_seen: Seen | None = None  # what the camera saw in that frame
        # every frame of the last 30 sim seconds: (published, empty, target)
        self.window: Window = Window()
        self.rate = RateCounter()  # messages published, on the real clock
        self.frame_wall: float | None = None  # [s] of real time of the last frame of the camera
        self.hide: float | None = None  # [s] asked for on HIDE_TOPIC, from the next frame on
        self.hidden = (0.0, 0.0)  # sim time from ... until: the person is not seen in these frames

    def on_hide(self, message: Double) -> None:
        """Hides the person for so many sim seconds, from the next frame on."""
        with self.lock:
            self.hide = message.data

    def on_poses(self, message: Pose_V) -> None:
        """Keeps where the drone and the person are (Gazebo calls this 50 times a second)."""
        t = seconds(message.header.stamp)
        found = {}
        links = {}
        for pose in message.pose:
            if pose.name in (self.drone_name, self.person_name):
                found[pose.name] = pose
            elif pose.name in (BODY, CAMERA):  # fixed in the model: the same in every message
                links[pose.name] = link_of(pose)
        with self.lock:
            self.links.update(links)
            if len(found) < 2 or len(self.links) < 2:
                return
            if self.history and t < self.history[-1][0]:  # the simulation was started again
                self.history.clear()
                self.hide, self.hidden = None, (0.0, 0.0)  # asked for in the time before
            # plain numbers: Gazebo's message itself must not be kept after this function returns
            drone, person = found[self.drone_name], found[self.person_name]
            self.history.append((t, position_of(drone), rotation_of(drone.orientation), position_of(person)))

    def on_camera(self, message: CameraInfo) -> None:
        """Publishes the box of the person in the frame the camera has just taken."""
        t = seconds(message.header.stamp)
        now = time.monotonic()
        person = self.height.person(now)
        with self.lock:
            self.frames += 1
            self.frame_wall = now
            places = places_of_frame(self.history, t)
            if person is None or places is None:
                self.window.add(t, (False, False, False))
                return  # the height of the person, or where they are, is not known yet
            seen = seen_by_camera(camera_of(message), self.links, *places[1:], person)
            if self.hide is not None:
                self.hidden, self.hide = (t, t + self.hide), None
                length = f"{self.hidden[1] - t:.1f}".replace(".", ",")
                print(f"t = {t:7.1f} sn   insan {length} sn saklanıyor", flush=True)
            if self.hidden[0] <= t < self.hidden[1]:
                seen["visible"] = 0.0
            box = Float_V()
            # the stamp of the frame, to the nanosecond; field by field: CopyFrom() refused the gz.msgs.Time of
            # camera_info as "not the same class" in the tests
            box.header.stamp.sec, box.header.stamp.nsec = message.header.stamp.sec, message.header.stamp.nsec
            box.data.extend(box_of(seen))
            self.publish(box)
            self.sent += 1
            self.last = (t, list(box.data), places[0])
            self.last_seen = seen
            self.window.add(t, (True, not box.data, seen["visible"] >= self.visible))
            self.rate.tick(now)

    def live_state(self, now: float, status: str | None = None, reason: str | None = None) -> dict[str, object]:
        """The message of the live state at the real time now (the status is found here unless given)."""
        with self.lock:
            frames = self.window.values()
            times = [item[0] for item in self.window.items]
            last, seen, frame_wall, height_known = self.last, self.last_seen, self.frame_wall, self.height.used
            hz = self.rate.per_second(now)
        if status is None:
            if frame_wall is None:
                status, reason = "no_data", "kamera karesi gelmiyor: sim açık mı, dron adı doğru mu?"
            elif now - frame_wall > FRAMES_GONE:
                status, reason = "warning", f"kamera karesi {now - frame_wall:.0f} sn'dir gelmiyor"
            elif last is None:
                status = "no_data"
                reason = (
                    "insanın boyu ya da konumu henüz bilinmiyor" if height_known is None else "insanın konumu gelmiyor"
                )
            else:
                status = "running"
        output = input_ = None
        t = None
        if last is not None and seen is not None:
            t, data, t_places = last
            right, down = angles(seen["los"])
            box = data[:4] if data else None
            output = {
                "t": rounded(t, 4),
                "box": [rounded(x, 1) for x in box] if box else None,
                "visible": rounded(seen["visible"], 3),
                "direction": [rounded(x, 5) for x in data[5:8]] if data else None,
                "right_deg": rounded(right, 2) if data else None,
                "down_deg": rounded(down, 2) if data else None,
                "range_m": rounded(seen["range"], 2),
                "target": seen["visible"] >= self.visible,
            }
            input_ = {"t": rounded(t_places, 4), "age_ms": rounded(1000 * (t - t_places), 1)}
        published = [f for f in frames if f[0]]
        sent = [t for t, f in zip(times, frames, strict=True) if f[0]]  # the span of the messages, not of every frame
        span = sent[-1] - sent[0] if len(sent) > 1 else 0.0
        metrics = {
            "frames": len(frames),
            "msg_hz": rounded((len(published) - 1) / span, 2) if span > 0 and published else None,
            "frames_without_box": len(frames) - len(published),
            "empty_share": rounded(sum(f[1] for f in published) / len(published), 3) if published else None,
            "target_share": rounded(sum(f[2] for f in published) / len(published), 3) if published else None,
        }
        return status_entry(
            "sim_kutu_paylas", rounded(t, 3), "ground_truth", "acik", "kutu_paylas.py", status, reason=reason,
            hz=rounded(hz, 2) if status in ("running", "warning") else None, input=input_, output=output,
            ayarlar={"gorunen_esigi": self.visible}, metrikler=metrics, gercek=False,
        )  # fmt: skip


def main() -> None:
    """Publishes the box until Ctrl+C."""
    parser = argparse.ArgumentParser(
        description="Simülasyondaki insanın kamera karesindeki ground truth kutusunu ve kameradan insana ground truth "
        f"yönünü her karede {BOX_TOPIC} topic'inde yayınlar (Vision zincirinin ground truth kutusu ve yönü için)."
    )
    parser.add_argument(
        "--gorunen", type=float, default=VISIBLE,
        help="'hedef var' kuralı: insanın en az bu kadarı (0 ... 1) görüntüdeyse (sim_yon_paylas --gorunen gibi); "
        "yayınlanan kutuyu değiştirmez, yalnız canlı durumda gösterilen kararı",
    )  # fmt: skip
    add_sim_arguments(parser)
    add_px4_gone_argument(parser)
    arguments = parser.parse_args()
    if not 0 <= arguments.gorunen <= 1:
        parser.error("--gorunen 0 ile 1 arasında olmalı: 0.5 = insanın en az yarısı görüntüde")
    # Ctrl+C stops the script also when a shell script started it in the background (which makes Python ignore
    # SIGINT), and kill (SIGTERM) stops it the same way.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, signal.default_int_handler)

    px4_gone = px4_watch(arguments.px4_yoksa_dur)
    node = Node()
    publisher = node.advertise(BOX_TOPIC, Float_V)
    status_publisher = node.advertise(STATUS_TOPIC, StringMsg)

    def tell(entry: dict[str, object]) -> None:
        message = StringMsg()
        message.data = status_text(entry)
        status_publisher.publish(message)

    boxes = Boxes(arguments.dron, arguments.insan, publisher.publish, HeightListener(), arguments.gorunen)
    node.subscribe(Pose_V, pose_topic(arguments.dunya), boxes.on_poses)
    node.subscribe(Double, person_topic("boy"), boxes.height.on_height)  # always the actor insan of the world
    node.subscribe(Double, HIDE_TOPIC, boxes.on_hide)
    node.subscribe(CameraInfo, camera_topic(arguments.dunya, arguments.dron, "camera_info"), boxes.on_camera)
    print(
        f"Kamera kareleri bekleniyor (simülasyon açık olmalı). Kutu ve yön {BOX_TOPIC} topic'inde yayınlanacak. "
        "Durdurmak için Ctrl+C." + (" " + px4_gone.start_text() if px4_gone.seconds else ""),
        flush=True,
    )

    started = shown = time.monotonic()
    told = -math.inf
    count_shown = 0
    try:
        while True:
            time.sleep(0.05)
            px4_gone.interrupt(time.monotonic())  # as Ctrl+C, with --px4-yoksa-dur
            if time.monotonic() - told >= STATUS_PERIOD:
                told = time.monotonic()
                tell(boxes.live_state(told))
            if time.monotonic() - shown < 1.0:
                continue
            shown = time.monotonic()
            with boxes.lock:
                sent, last = boxes.sent, boxes.last
            if last is None:
                if shown - started > 5:
                    print(
                        f"Henüz yayınlanan kutu yok: simülasyon açık mı, '{arguments.dron}' ve '{arguments.insan}' "
                        "simülasyonda var mı?",
                        flush=True,
                    )
                continue
            t, data, t_places = last
            if data:
                u_min, v_min, u_max, v_max, visible, *los = data
                what = (
                    f"kutu u {u_min:6.0f} … {u_max:6.0f}, v {v_min:6.0f} … {v_max:6.0f} px   "
                    f"{direction_text(los)}   insanın %{100 * visible:3.0f}'i görüntüde"
                )
            else:
                what = "insan kameranın arkasında: boş kutu"
            print(
                f"t = {t:7.1f} sn   {what}   saniyede {sent - count_shown} kutu   "
                f"konum karenin {1000 * (t - t_places):2.0f} ms öncesinden",
                flush=True,
            )
            count_shown = sent
    except KeyboardInterrupt:
        tell(boxes.live_state(time.monotonic(), "off", "durduruldu"))
        print(f"\nKutu yayını durdu: {boxes.sent} mesaj yayınlandı.")


if __name__ == "__main__":
    run_script(main)
