#!/usr/bin/env python3
"""Records the ground truth of the simulation while it runs: where the person and the drone really are, and what
follows from that for the camera of the drone (the true direction to the person, the distance, where the person
is in the picture and how much of them is visible). One line per pose message of Gazebo (50 per second). The height
of the person is the one the plugin of the person tells (INSAN_BOYU); the record begins once it is known.

The vision code and the follow controller are judged against this file: it is what they should have found.

    python3 gercek_degerler.py                      # writes ~/auto-follow-kayitlar/kayit_<date>_<time>.csv
    python3 gercek_degerler.py --cikti-dosyasi deneme.csv   # writes deneme.csv

Stop it with Ctrl+C. The columns are explained next to their names below.
"""

import argparse
import csv
import datetime
import math
import os
import pathlib
import signal
import sys
import threading
import time

from gz.msgs10.camera_info_pb2 import CameraInfo
from gz.msgs10.double_pb2 import Double
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.stringmsg_pb2 import StringMsg
from gz.transport13 import Node

from sim_ortak import (
    BODY,
    CAMERA,
    Camera,
    HeightListener,
    Link,
    Vector,
    add_renamed_option,
    add_sim_arguments,
    angles_of,
    camera_of,
    camera_topic,
    link_of,
    multiply,
    person_topic,
    pose_topic,
    position_of,
    rotation_of,
    seconds,
    seen_by_camera,
)

# The columns of the file, in their order, each with how its value is written: a number with this many decimals,
# or "" for a text. Places are in the world of Gazebo: x east, y north, z up, in metres. Angles in radians.
# fmt: off
COLUMNS = {
    "t": ".3f",                                               # [s] time of the simulation
    "person_x": ".3f", "person_y": ".3f", "person_z": ".3f",  # the soles of the person
    "person_yaw": ".4f", "person_speed": ".3f",               # the way they face (0 = east, + = to the left); [m/s]
    "person_height": ".3f",                                   # [m] their height, as the plugin of the person tells it
    "drone_x": ".3f", "drone_y": ".3f", "drone_z": ".3f",     # the body of the drone (base_link)
    "drone_roll": ".4f", "drone_pitch": ".4f",                # as Gazebo counts: yaw 0 = east, + = left;
    "drone_yaw": ".4f",                                       # pitch + = nose down
    "drone_qw": ".6f", "drone_qx": ".6f",                     # the same turn as a quaternion: body (x forward,
    "drone_qy": ".6f", "drone_qz": ".6f",                     # y left, z up) -> world
    "drone_speed": ".3f",                                     # [m/s]
    "camera_x": ".3f", "camera_y": ".3f", "camera_z": ".3f",  # the camera
    "ground_distance": ".3f", "range": ".3f",                 # drone to person along the ground; camera to their middle
    "bearing": ".4f", "elevation": ".4f",                     # the person seen from the drone: + = right of the nose;
                                                              # - = below
    "los_x": ".5f", "los_y": ".5f", "los_z": ".5f",           # direction camera -> middle of the person, length 1, in
                                                              # the body axes of PX4: forward, right, down
    "center_u": ".1f", "center_v": ".1f",                     # [pixels] their middle in the picture: from the left,
                                                              # from the top (empty: part of them is behind the camera)
    "box_u_min": ".1f", "box_v_min": ".1f",                   # [pixels] box around them; may reach outside the
    "box_u_max": ".1f", "box_v_max": ".1f",                   # picture (empty as center_u)
    "visible": ".3f",                                         # 0 ... 1: the share of the person inside the picture
    "route": "", "section": "", "progress": "",               # where the person is in their route: the route file,
                                                              # the section, [%] of the route done (all empty with no
                                                              # route; section and progress empty while the person
                                                              # goes to where the route or the section begins: that
                                                              # is not part of the route)
}
# fmt: on

# What the plugin of the person tells on /model/insan/bolum while the person goes to where the route or the section
# begins, after the names of the route and the section (InsanHareket::Announce in InsanHareket.cpp).
APPROACH = "başına gidiyor"


def cell(value: float | str | None, form: str) -> str:
    """One value as it is written in the file: a number with the decimals of its column, a text as it is, and
    nothing for no value."""
    return "" if value is None else format(value, form)


class Recorder:
    """Writes the record: a line of COLUMNS for every pose message of Gazebo, once the camera and the links of the
    drone are known, and a summary on the screen at the end. arguments: the options of main() (cikti, dron, insan)."""

    def __init__(self, arguments: argparse.Namespace) -> None:
        self.drone_name, self.person_name = arguments.dron, arguments.insan
        # Told by Gazebo itself, so this script cannot disagree with the simulation:
        self.camera: Camera | None = None  # width, height [pixels]; focal lengths fx, fy; centre of the picture cx, cy
        # where the body ("base_link") and the camera ("camera_link") sit in the drone model
        self.links: dict[str, Link] = {}
        # route, section, progress, and the message itself (for the screen): told by the plugin of the person once a
        # second
        self.where = ("", "", "", "rota yok")
        self.height = HeightListener()  # the height of the person: told by the plugin too, once a second
        self.file = open(arguments.cikti_dosyasi, "x", newline="")  # "x": never over a file that is already there
        self.lock = threading.Lock()  # a line and the closing of the file never at the same time
        # csv puts a name with a comma in it (a route or a section) in quotes, so the columns do not shift
        self.writer = csv.writer(self.file, lineterminator="\n")
        self.writer.writerow(list(COLUMNS))
        self.last: tuple[float, Vector, Vector] | None = None  # (t, person position, drone position): line before
        self.restarted = False  # the time of the simulation went back: it was started again, the record ends
        self.lines = 0
        self.shown = -1.0  # sim time of the last line printed on the screen
        self.summary = {"first": None, "last": None, "whole": 0, "part": 0, "none": 0, "near": math.inf, "far": 0.0}

    def on_camera(self, message: CameraInfo) -> None:
        """Keeps what the camera is (Gazebo sends it with every frame)."""
        self.camera = camera_of(message)

    def on_route_state(self, message: StringMsg) -> None:
        """Keeps where the person is in their route, as the plugin of the person tells it once a second."""
        # "model_testi capraz %35" while a route is followed, "model_testi capraz başına gidiyor" while the person goes
        # to where it or the section begins, "rota yok" otherwise; "-": before the first section. The plugin of the
        # person writes it (InsanHareket::Announce in InsanHareket.cpp): the two have to agree.
        words = message.data.split()
        if len(words) == 3:
            where = (words[0], "" if words[1] == "-" else words[1], words[2].lstrip("%"))
        elif len(words) == 4 and " ".join(words[2:]) == APPROACH:
            where = (words[0], "", "")  # on the route, but not yet in it: in no section, no percent
        else:
            where = ("", "", "")
        self.where = (*where, message.data)

    def on_poses(self, message: Pose_V) -> None:
        """Writes the line of a pose message (Gazebo calls this 50 times a second)."""
        # Gazebo calls this from its own thread, also while close() runs and after it: close() waits for the line
        # that is being written, and no line is written after it.
        with self.lock:
            if not self.file.closed:
                self.add_line(message)

    def add_line(self, message: Pose_V) -> None:
        """Works out and writes the line of one pose message; called with the lock held."""
        poses = {pose.name: pose for pose in message.pose if pose.name in (self.drone_name, self.person_name)}
        for pose in message.pose:
            if pose.name in (BODY, CAMERA):  # fixed in the model: the same in every message
                self.links[pose.name] = link_of(pose)
        if len(poses) < 2 or len(self.links) < 2 or self.camera is None:
            return
        person = self.height.person(time.monotonic())
        if person is None:  # the height of the person is not known yet (it comes within a second)
            return
        t = seconds(message.header.stamp)
        if self.restarted:
            return
        if self.last is not None and t <= self.last[0]:
            # the same moment again (paused simulation), or earlier: the simulation was started again, and a record
            # of two runs would not make sense; main() ends this one
            self.restarted = t < self.last[0]
            return
        hip, drone = poses[self.person_name], poses[self.drone_name]
        seen = seen_by_camera(
            self.camera, self.links, position_of(drone), rotation_of(drone.orientation), position_of(hip), person
        )
        feet, drone_position, camera_position = seen["feet"], seen["drone_position"], seen["camera_position"]
        distance, los, visible = seen["range"], seen["los"], seen["visible"]
        person_yaw = angles_of(rotation_of(hip.orientation))[2]
        roll, pitch, yaw = angles_of(seen["body"])
        q = drone.orientation
        quaternion = multiply((q.w, q.x, q.y, q.z), self.links[BODY].quaternion)
        person_speed = drone_speed = 0.0
        if self.last is not None:
            dt = t - self.last[0]
            person_speed = math.dist(feet, self.last[1]) / dt
            drone_speed = math.dist(drone_position, self.last[2]) / dt
        self.last = (t, feet, drone_position)

        ground_distance = math.hypot(feet[0] - drone_position[0], feet[1] - drone_position[1])
        bearing = math.atan2(los[1], los[0])  # [rad] + : the person is to the right
        elevation = math.atan2(-los[2], math.hypot(los[0], los[1]))  # [rad] - : the person is below
        u, v, u_min, v_min, u_max, v_max = seen["picture"] or (None,) * 6  # None: a part of them is behind the camera
        route, section, progress, told = self.where

        # One value for every column, by its name; a column without a value would stop here (KeyError), not shift
        # the columns after it.
        row = {
            "t": t,
            "person_x": feet[0],
            "person_y": feet[1],
            "person_z": feet[2],
            "person_yaw": person_yaw,
            "person_speed": person_speed,
            "person_height": person.height,
            "drone_x": drone_position[0],
            "drone_y": drone_position[1],
            "drone_z": drone_position[2],
            "drone_roll": roll,
            "drone_pitch": pitch,
            "drone_yaw": yaw,
            "drone_qw": quaternion[0],
            "drone_qx": quaternion[1],
            "drone_qy": quaternion[2],
            "drone_qz": quaternion[3],
            "drone_speed": drone_speed,
            "camera_x": camera_position[0],
            "camera_y": camera_position[1],
            "camera_z": camera_position[2],
            "ground_distance": ground_distance,
            "range": distance,
            "bearing": bearing,
            "elevation": elevation,
            "los_x": los[0],
            "los_y": los[1],
            "los_z": los[2],
            "center_u": u,
            "center_v": v,
            "box_u_min": u_min,
            "box_v_min": v_min,
            "box_u_max": u_max,
            "box_v_max": v_max,
            "visible": visible,
            "route": route,
            "section": section,
            "progress": progress,
        }
        cells = {name: cell(row[name], form) for name, form in COLUMNS.items()}
        self.writer.writerow(cells.values())
        self.lines += 1

        s = self.summary
        s["first"] = t if s["first"] is None else s["first"]
        s["last"] = t
        s["whole" if visible == 1 else "none" if visible == 0 else "part"] += 1
        s["near"], s["far"] = min(s["near"], ground_distance), max(s["far"], ground_distance)
        if t - self.shown >= 1.0:
            self.shown = t
            where = f"görüntüde ({cells['center_u']}, {cells['center_v']})" if u is not None else "kameranın arkasında"
            on_route = f"   {told}"  # "takip_testi donus %12", "takip_testi donus başına gidiyor" or "rota yok"
            print(
                f"t = {t:7.1f} sn   dron-insan arası {ground_distance:5.1f} m   "
                f"sağ-sol açısı {math.degrees(bearing):+6.1f}°   "
                f"insanın %{100 * visible:3.0f}'i görünüyor, {where}{on_route}",
                flush=True,
            )

    def close(self) -> None:
        """Closes the file and prints the summary."""
        with self.lock:
            self.file.close()
        s = self.summary
        if not self.lines:
            print("Hiç satır yazılmadı: sim çalışıyor mu, dron ve insan adları doğru mu?")
            print(
                f"  kamera bilgisi geldi mi: {'evet' if self.camera else 'hayır'}   "
                f"gövde ve kamera bulundu mu: {'evet' if len(self.links) == 2 else 'hayır'}   "
                f"insanın boyu biliniyor mu: {'evet' if self.height.used else 'hayır'}"
            )
            return
        print(f"\n{self.lines} satır yazıldı, {s['last'] - s['first']:.1f} saniye.")
        print(f"Dron-insan arası: en az {s['near']:.1f} m, en çok {s['far']:.1f} m.")
        print(
            f"İnsanın tamamı görünüyor: %{100 * s['whole'] / self.lines:.0f}   bir kısmı: "
            f"%{100 * s['part'] / self.lines:.0f}   hiç: %{100 * s['none'] / self.lines:.0f}"
        )


def main() -> int | None:
    """Records until Ctrl+C (or until the simulation starts again); 1 if the file is there already."""
    default = pathlib.Path.home() / "auto-follow-kayitlar" / f"kayit_{datetime.datetime.now():%Y-%m-%d_%H-%M-%S}.csv"
    parser = argparse.ArgumentParser(description="Simülasyonun ground truth'unu (insan, dron, kamera) kaydeder.")
    parser.add_argument("--cikti-dosyasi", default=str(default), help="yazılacak CSV dosyası")
    add_renamed_option(parser, "--cikti", "--cikti-dosyasi")
    add_sim_arguments(parser)
    arguments = parser.parse_args()
    pathlib.Path(arguments.cikti_dosyasi).parent.mkdir(parents=True, exist_ok=True)

    try:
        recorder = Recorder(arguments)
    except FileExistsError:
        print(f"Bu dosya zaten var: {arguments.cikti_dosyasi}. Başka bir ad ver (--cikti-dosyasi).")
        return 1
    node = Node()
    node.subscribe(CameraInfo, camera_topic(arguments.dunya, arguments.dron, "camera_info"), recorder.on_camera)
    node.subscribe(Pose_V, pose_topic(arguments.dunya), recorder.on_poses)
    # always the actor insan of the world, whatever --insan says (that names the model carried along with it)
    node.subscribe(StringMsg, person_topic("bolum"), recorder.on_route_state)
    node.subscribe(Double, person_topic("boy"), recorder.height.on_height)
    print(f"Kayıt: {arguments.cikti_dosyasi}\nDurdurmak için Ctrl+C.", flush=True)
    stop = []
    signal.signal(signal.SIGINT, lambda *_: stop.append(True))
    signal.signal(signal.SIGTERM, lambda *_: stop.append(True))
    while not stop and not recorder.restarted:
        time.sleep(0.2)
    if recorder.restarted:
        print("\nSimülasyon yeniden başladı; kayıt durdu. Yeni kayıt için betiği yeniden başlat.", flush=True)
    recorder.close()


if __name__ == "__main__":
    code = main() or 0
    # Leave without shutting Python down: the thread of gz-transport may be inside on_poses with a later message,
    # and Python ends such a thread in a way that makes C++ call std::terminate (exit code 134), as in
    # kamera_karesi.py. The record is closed and the summary printed by now; only the screen has to be written out.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
