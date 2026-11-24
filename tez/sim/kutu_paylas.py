#!/usr/bin/env python3
"""Publishes the true box of the person in every frame of the drone's camera, for the "perfect box" detector of the
vision chain (Vision, m12): what a detector without any error would find. One message for every frame of the camera
(30 a second), on the topic /model/insan/kutu (BOX_TOPIC), as a gz.msgs.Float_V:

    header.stamp    the time of the simulation at which the camera took the frame: the stamp of the frame itself
                    (the chain matches the box with its frame by this stamp)
    data            [u_min, v_min, u_max, v_max, visible]: the box around the person [pixels of the full picture,
                    u from the left edge, v from the top edge], not cut to the picture (it may reach beyond its
                    edges), and the share of the person that is inside the picture (0 ... 1)
                    []: the person is (partly) behind the camera, there is no box

The box is the one of sim-yon (seen_by_camera in sim_ortak.py, the same places of the same frame): the two always
agree. The person is as tall as the plugin of the person tells (INSAN_BOYU); nothing is published until the height
is known (it comes within a second; told nothing for 3 s, the person of 1.72 m is taken and it is said).

When the camera takes a frame is known from the small message camera_info, which Gazebo sends with every frame and
stamps as the picture itself; the picture (2304 x 1296) is not listened to: taking it slows the simulation down.
The places are those of the newest pose message (50 a second) not later than the frame.

It is a script of its own, not a part of sim-yon: the box is needed also while the vision chain itself shares the
direction with PX4 and sim-yon is not running. Start it before or while the simulation runs:

    python3 kutu_paylas.py

Stop it with Ctrl+C.
"""

import argparse
import collections
import signal
import threading
import time
from collections.abc import Callable

from gz.msgs10.camera_info_pb2 import CameraInfo
from gz.msgs10.double_pb2 import Double
from gz.msgs10.float_v_pb2 import Float_V
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.transport13 import Node

from sim_ortak import (
    BODY,
    CAMERA,
    HeightListener,
    Link,
    Matrix,
    Seen,
    Vector,
    add_sim_arguments,
    camera_of,
    camera_topic,
    link_of,
    person_topic,
    pose_topic,
    position_of,
    rotation_of,
    seconds,
    seen_by_camera,
)

BOX_TOPIC = person_topic("kutu")  # /model/insan/kutu: the box of the actor insan of the world
# The places at one moment: time of the simulation [s], place and rotation of the drone model, hip of the person.
Places = tuple[float, Vector, Matrix, Vector]
HISTORY = 50  # pose messages kept (1 s of them): a frame is at most one of their intervals (20 ms) newer
TOLERANCE = 1e-6  # [s] a pose stamped this little after the frame is of the same moment (the steps are 4 ms)


def box_of(seen: Seen) -> list[float]:
    """The data of the message for what the camera sees: [u_min, v_min, u_max, v_max, visible], or [] when (a part
    of) the person is behind the camera."""
    if seen["picture"] is None:
        return []
    _, _, u_min, v_min, u_max, v_max = seen["picture"]
    return [u_min, v_min, u_max, v_max, seen["visible"]]


class Boxes:
    """Keeps where the drone and the person are, and makes the message of the box for every frame of the camera.
    Gazebo calls on_poses and on_camera from its own threads, so both hold a lock. publish: sends a message."""

    def __init__(
        self, drone_name: str, person_name: str, publish: Callable[[Float_V], object], height: HeightListener
    ) -> None:
        self.drone_name, self.person_name = drone_name, person_name
        self.publish = publish
        self.height = height
        self.lock = threading.Lock()
        self.links: dict[str, Link] = {}  # where the body ("base_link") and the camera ("camera_link") sit
        self.history: collections.deque[Places] = collections.deque(maxlen=HISTORY)
        self.sent = 0  # messages published
        self.frames = 0  # frames of the camera seen
        self.last: tuple[float, list[float], float] | None = None  # time of the frame, data, time of the places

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
            # plain numbers: Gazebo's message itself must not be kept after this function returns
            drone, person = found[self.drone_name], found[self.person_name]
            self.history.append((t, position_of(drone), rotation_of(drone.orientation), position_of(person)))

    def places_at(self, t: float) -> Places | None:
        """The places of the newest pose message not later than the time t [s] of the simulation, or None if there
        is none (the lock is held by the caller)."""
        for places in reversed(self.history):
            if places[0] <= t + TOLERANCE:
                return places
        return None

    def on_camera(self, message: CameraInfo) -> None:
        """Publishes the box of the person in the frame the camera has just taken."""
        t = seconds(message.header.stamp)
        person = self.height.person(time.monotonic())
        with self.lock:
            self.frames += 1
            places = self.places_at(t)
            if person is None or places is None:
                return  # the height of the person, or where they are, is not known yet
            seen = seen_by_camera(camera_of(message), self.links, *places[1:], person)
            box = Float_V()
            # the stamp of the frame, to the nanosecond; field by field: CopyFrom() refused the gz.msgs.Time of
            # camera_info as "not the same class" in the tests
            box.header.stamp.sec, box.header.stamp.nsec = message.header.stamp.sec, message.header.stamp.nsec
            box.data.extend(box_of(seen))
            self.publish(box)
            self.sent += 1
            self.last = (t, list(box.data), places[0])


def main() -> None:
    """Publishes the box until Ctrl+C."""
    parser = argparse.ArgumentParser(
        description=f"Simülasyondaki insanın kamera karesindeki gerçek kutusunu her karede {BOX_TOPIC} konusunda "
        "yayınlar (Vision zincirinin kusursuz kutusu için)."
    )
    add_sim_arguments(parser)
    arguments = parser.parse_args()
    # Ctrl+C stops the script also when a shell script started it in the background (which makes Python ignore
    # SIGINT), and kill (SIGTERM) stops it the same way.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, signal.default_int_handler)

    node = Node()
    publisher = node.advertise(BOX_TOPIC, Float_V)
    boxes = Boxes(arguments.dron, arguments.insan, publisher.publish, HeightListener())
    node.subscribe(Pose_V, pose_topic(arguments.dunya), boxes.on_poses)
    node.subscribe(Double, person_topic("boy"), boxes.height.on_height)  # always the actor insan of the world
    node.subscribe(CameraInfo, camera_topic(arguments.dunya, arguments.dron, "camera_info"), boxes.on_camera)
    print(
        f"Kamera kareleri bekleniyor (simülasyon açık olmalı). Kutu {BOX_TOPIC} konusunda yayınlanacak. "
        "Durdurmak için Ctrl+C.",
        flush=True,
    )

    started = shown = time.monotonic()
    count_shown = 0
    try:
        while True:
            time.sleep(0.05)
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
                u_min, v_min, u_max, v_max, visible = data
                what = (
                    f"kutu u {u_min:6.0f} … {u_max:6.0f}, v {v_min:6.0f} … {v_max:6.0f} px   "
                    f"insanın %{100 * visible:3.0f}'i görüntüde"
                )
            else:
                what = "insan kameranın arkasında: boş kutu"
            print(
                f"t = {t:7.1f} s   {what}   saniyede {sent - count_shown} kutu   "
                f"konum karenin {1000 * (t - t_places):2.0f} ms öncesinden",
                flush=True,
            )
            count_shown = sent
    except KeyboardInterrupt:
        print(f"\nKutu yayını durdu: {boxes.sent} mesaj yayınlandı.")


if __name__ == "__main__":
    main()
