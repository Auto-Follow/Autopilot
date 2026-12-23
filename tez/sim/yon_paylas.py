#!/usr/bin/env python3
"""Shares the direction from the drone's camera to the person in the simulation with PX4, the way the Raspberry Pi
will share the direction it finds in the picture: the MAVLink 2 message DEBUG_FLOAT_ARRAY named "AF_LOS", one
message for every frame of the camera (30 a second).

    data[0], data[1], data[2]   the direction camera -> middle of the person, length 1, in the body axes of PX4:
                                forward, right, down (the tilt of the camera is in it, the tilt of the drone is not)
    data[3]                     age [ms]: how old the direction is at the moment the message is sent
    data[4]                     counter: 1, 2, 3 ...
    data[5]                     1 = the person is in the picture, 0 = they are not (the direction is then the last
                                one that was sent with 1; never NaN)

The direction is the truth of the simulation (from the places Gazebo reports), not something found in the picture:
it is what a vision code without any error would send (the same calculation as in gercek_degerler.py:
seen_by_camera in sim_ortak.py). The follow mode in PX4 can be tried with it before the vision code exists. The
middle of the person is that of a person as tall as the plugin of the person tells (INSAN_BOYU); nothing is sent
until the height is known.

Start it before or while the simulation runs (it waits for PX4):

    python3 yon_paylas.py                  # every frame, sent at once
    python3 yon_paylas.py --gecikme 80     # every message 80 ms late, as if the Pi needed that long for a frame
    python3 yon_paylas.py --kare-araligi 2          # every second frame only (15 a second)

Stop it with Ctrl+C.
"""

import argparse
import collections
import math
import os
import signal
import threading
import time

os.environ["MAVLINK20"] = "1"  # data[] exists only in MAVLink 2; pymavlink reads this when it is imported

from gz.msgs10.camera_info_pb2 import CameraInfo
from gz.msgs10.clock_pb2 import Clock
from gz.msgs10.double_pb2 import Double
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.transport13 import Node
from pymavlink import mavutil

from sim_ortak import (
    BODY,
    CAMERA,
    Camera,
    HeightListener,
    Link,
    Matrix,
    Vector,
    add_renamed_option,
    add_sim_arguments,
    camera_of,
    camera_topic,
    clock_topic,
    link_of,
    need_free_port,
    person_topic,
    places_of_frame,
    pose_topic,
    position_of,
    rotation_of,
    run_script,
    seconds,
    seen_by_camera,
)

NAME = b"AF_LOS"
DATA_SIZE = 58  # how many numbers a DEBUG_FLOAT_ARRAY carries; the follow mode reads the first six
# [s] of real time between two looks at whether the world runs (follow_clock). PX4 is started again by hand (Ctrl+C,
# then make again), which takes longer than this.
WORLD_LOOK = 0.5

# The places at one moment: time of the simulation [s], place and rotation of the drone model, hip of the person.
Places = tuple[float, Vector, Matrix, Vector]


class Simulation:
    """Keeps what Gazebo reports: where the drone and the person are, and when the camera takes a frame."""

    def __init__(self, drone_name: str, person_name: str) -> None:
        self.drone_name, self.person_name = drone_name, person_name
        self.lock = threading.Lock()
        self.camera: Camera | None = None  # width, height [pixels]; focal lengths fx, fy; centre of the picture cx, cy
        # where the body ("base_link") and the camera ("camera_link") sit in the drone model
        self.links: dict[str, Link] = {}
        self.newest: Places | None = None  # the places in the newest pose message
        # the places of the pose messages of the last second, oldest first: a frame is paired with one of them by its
        # stamp (places_of_frame), not with the newest that has come
        self.recent: collections.deque[Places] = collections.deque(maxlen=50)
        # frames taken since the last look: the places at that moment. At most 10 s of them: while PX4 is awaited
        # nobody looks, and those frames are thrown away anyway when it is found.
        self.frames: collections.deque[Places] = collections.deque(maxlen=300)
        self.clock: float | None = None  # [s] time of the simulation: Gazebo's clock, every physics step
        self.height = HeightListener()  # the height of the person, as the plugin of the person tells it

    def on_poses(self, message: Pose_V) -> None:
        """Keeps where the drone and the person are (Gazebo calls this 50 times a second)."""
        t = seconds(message.header.stamp)
        found = {}
        for pose in message.pose:
            if pose.name in (self.drone_name, self.person_name):
                found[pose.name] = pose
            elif pose.name in (BODY, CAMERA):  # fixed in the model: the same in every message
                self.links[pose.name] = link_of(pose)
        if len(found) < 2 or len(self.links) < 2:
            return
        with self.lock:
            if self.newest is not None and t < self.newest[0]:  # the simulation was started again
                self.frames.clear()
                self.recent.clear()
                self.clock = None  # the clock of the earlier run, until the clock of this one comes
            # plain numbers: Gazebo's message itself must not be kept after this function returns
            drone, person = found[self.drone_name], found[self.person_name]
            self.newest = (t, position_of(drone), rotation_of(drone.orientation), position_of(person))
            self.recent.append(self.newest)

    def on_clock(self, message: Clock) -> None:
        """Keeps the time of the simulation (Gazebo calls this after every physics step)."""
        with self.lock:
            self.clock = seconds(message.sim)

    def on_camera(self, message: CameraInfo) -> None:
        """Notes a frame of the camera with the places at that moment: those of the newest pose message not later
        than the frame (places_of_frame; sim_kutu_paylas pairs them the same way)."""
        # Gazebo sends this small message with every frame the camera takes, stamped as the picture; the picture
        # itself is not needed.
        with self.lock:
            self.camera = camera_of(message)
            places = places_of_frame(self.recent, seconds(message.header.stamp))
            if places is not None:
                self.frames.append(places)

    def new_frames(self) -> list[Places]:
        """The frames taken since the last call, oldest first."""
        with self.lock:
            frames = list(self.frames)
            self.frames.clear()
        return frames

    def now(self) -> float:
        """The time of the simulation at this moment [s], as Gazebo's clock last told it (every physics step, 4 ms).
        It is not worked out from the clock of this computer: the simulation may run slower than real time, and a
        paused simulation stands still. Until the clock has come (it is listened to only while the world runs, see
        follow_clock): the time of the newest places (50 times a second), which is behind by at most one of their
        intervals, never ahead."""
        with self.lock:
            if self.clock is not None:
                return self.clock
            return self.newest[0] if self.newest is not None else -math.inf


def follow_clock(node: Node, topic: str, simulation: Simulation, listening: bool) -> bool:
    """Listens to Gazebo's clock only while Gazebo publishes it, that is while the world runs; returns whether it
    listens now. PX4 starts Gazebo only if `gz topic -l` lists no /world/*/clock (px4-rc.gzsim), and gz-transport
    lists a topic that is only listened to as well: listening while the world is not up would make PX4 take it for
    running, not start Gazebo and wait for it in vain ("gazebo already running world", then "Waiting for Gazebo
    world"). While Gazebo publishes the clock, the topic is listed anyway."""
    publishers, _ = node.topic_info(topic)
    if publishers and not listening:
        listening = node.subscribe(Clock, topic, simulation.on_clock)
    elif listening and not publishers:  # the world has closed
        node.unsubscribe(topic)
        listening = False
    return listening


def main() -> None:
    """Shares the direction until Ctrl+C."""
    parser = argparse.ArgumentParser(
        description="Yön gönderici (sim_yon_paylas): simülasyondaki insanın ground truth yönünü hedef yönü (AF_LOS) "
        "olarak PX4'e gönderir; Vision zincirinin yerine."
    )
    parser.add_argument(
        "--gecikme",
        type=float,
        default=0.0,
        help="her mesaj bu kadar geç gönderilir [ms]; Pi'nin bir kareyi işleme süresi yerine",
    )
    parser.add_argument(
        "--kare-araligi", type=int, default=1, help="kaç karede bir mesaj: 1 = her kare (saniyede 30), 2 = 15"
    )
    add_renamed_option(parser, "--her", "--kare-araligi")
    parser.add_argument(
        "--gorunen", type=float, default=0.5, help="insanın en az bu kadarı (0 ... 1) görüntüdeyse 'hedef var' denir"
    )
    add_sim_arguments(parser)
    parser.add_argument("--baglanti", default="udpin:127.0.0.1:14540", help="PX4'ün MAVLink bağlantısı")
    arguments = parser.parse_args()
    if arguments.kare_araligi < 1:
        parser.error("--kare-araligi en az 1 olmalı: 1 = her kare, 2 = iki karede bir")
    if not 0 <= arguments.gecikme < math.inf:  # also not NaN
        parser.error("--gecikme 0 ya da daha büyük bir sayı olmalı [ms]: 0 = hemen gönder")
    if not 0 <= arguments.gorunen <= 1:
        parser.error("--gorunen 0 ile 1 arasında olmalı: 0.5 = insanın en az yarısı görüntüde")
    need_free_port(arguments.baglanti, "başka bir yön göndericisi (sim_yon_paylas ya da Vision zinciri)")
    # Ctrl+C stops the script also when a shell script started it in the background (which makes Python ignore
    # SIGINT), and kill (SIGTERM) stops it the same way.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, signal.default_int_handler)

    simulation = Simulation(arguments.dron, arguments.insan)
    node = Node()
    node.subscribe(Pose_V, pose_topic(arguments.dunya), simulation.on_poses)
    clock = clock_topic(arguments.dunya)  # listened to only while the world runs: follow_clock
    node.subscribe(CameraInfo, camera_topic(arguments.dunya, arguments.dron, "camera_info"), simulation.on_camera)
    node.subscribe(Double, person_topic("boy"), simulation.height.on_height)  # always the actor insan of the world

    # PX4 sends its own messages to this port; the first one tells where to send ours. The Pi is a part of the
    # drone: the same system number as PX4 (1), as the component "onboard computer".
    print("PX4 bekleniyor (simülasyon açık olmalı)...", flush=True)
    link = mavutil.mavlink_connection(
        arguments.baglanti, source_system=1, source_component=mavutil.mavlink.MAV_COMP_ID_ONBOARD_COMPUTER
    )
    try:
        link.wait_heartbeat()
        # The first look waits until gz-transport knows the network (2 s after the Node was made): before the
        # frames taken while waiting are forgotten, so that none of them is sent late.
        listening = follow_clock(node, clock, simulation, False)
    except KeyboardInterrupt:
        print("\nYön paylaşımı durdu: 0 mesaj gönderildi.")
        return
    simulation.new_frames()  # the frames taken while waiting are old by now: forget them
    print(
        f"PX4 bulundu. İnsanın yönü AF_LOS adıyla paylaşılıyor ({arguments.kare_araligi} karede bir, "
        f"{arguments.gecikme:g} ms gecikmeyle). Durdurmak için Ctrl+C.",
        flush=True,
    )

    waiting = collections.deque()  # messages that are not due yet: (when to send, time of the places, what is seen)
    direction = (1.0, 0.0, 0.0)  # sent with "not in the picture" until the person has been in the picture once
    counter = frame = count_shown = 0
    shown = time.monotonic()
    started = looked = shown
    last = None  # what the last message said, for the line on the screen

    try:
        while True:
            while link.recv_match(blocking=False) is not None:
                pass  # nothing is needed from PX4; reading keeps the connection alive

            for t, *places in simulation.new_frames():
                person = simulation.height.person(time.monotonic())
                if person is None:
                    continue  # the height of the person is not known yet (it comes within a second)
                frame += 1
                if waiting and t < waiting[-1][1]:
                    waiting.clear()  # the simulation was started again
                if frame % arguments.kare_araligi == 0:
                    seen = seen_by_camera(simulation.camera, simulation.links, *places, person)
                    waiting.append((t + arguments.gecikme / 1000, t, seen))

            while waiting and waiting[0][0] <= simulation.now():
                _, t, seen = waiting.popleft()
                share = seen["visible"]
                present = share >= arguments.gorunen
                if present:
                    direction = seen["los"]
                counter += 1
                age = 1000 * (simulation.now() - t)  # [ms]
                link.mav.debug_float_array_send(
                    int(t * 1e6),  # [us] when the direction was true; PX4 does not use this field
                    NAME,
                    0,
                    list(direction) + [age, counter, 1.0 if present else 0.0] + [0.0] * (DATA_SIZE - 6),
                )
                last = (t, present, share, age)

            if time.monotonic() - looked >= WORLD_LOOK:
                listening = follow_clock(node, clock, simulation, listening)
                looked = time.monotonic()

            if time.monotonic() - shown >= 1.0:
                if last is None:
                    if time.monotonic() - started > 5:
                        print(
                            f"Henüz gönderilecek bir şey yok: '{arguments.dron}' ve '{arguments.insan}' "
                            "simülasyonda var mı, kamera çalışıyor mu?",
                            flush=True,
                        )
                else:
                    t, present, share, age = last
                    right = math.degrees(math.atan2(direction[1], direction[0]))
                    down = math.degrees(math.atan2(direction[2], math.hypot(direction[0], direction[1])))
                    print(
                        f"t = {t:7.1f} sn   yön {abs(right):4.1f}° {'sağda' if right >= 0 else 'solda'}, "
                        f"{abs(down):4.1f}° {'aşağıda' if down >= 0 else 'yukarıda'}   "
                        f"{'hedef var' if present else 'hedef YOK'} (insanın %{100 * share:3.0f}'i görüntüde)   "
                        f"gecikme {age:3.0f} ms   saniyede {counter - count_shown} mesaj   sıra no {counter}",
                        flush=True,
                    )
                shown = time.monotonic()
                count_shown = counter

            time.sleep(0.002)

    except KeyboardInterrupt:
        print(f"\nYön paylaşımı durdu: {counter} mesaj gönderildi.")


if __name__ == "__main__":
    run_script(main)
