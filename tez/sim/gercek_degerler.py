#!/usr/bin/env python3
"""Records the ground truth of the simulation while it runs: where the person and the drone really are, and what
follows from that for the camera of the drone (the true direction to the person, the distance, where the person
is in the picture and how much of them is visible). One line per pose message of Gazebo (50 per second).

The vision code and the follow controller are judged against this file: it is what they should have found.

    python3 gercek_degerler.py                      # writes ~/auto_follow_kayitlar/kayit_<date>_<time>.csv
    python3 gercek_degerler.py --cikti deneme.csv   # writes deneme.csv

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
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.stringmsg_pb2 import StringMsg
from gz.transport13 import Node

# The person (tez/sim/models/insan): the pose that Gazebo reports is the hip, this high above the soles.
HIP_HEIGHT = 1.0      # [m]
PERSON_HEIGHT = 1.72  # [m]
HALF_WIDTH = 0.25     # [m] half the width of the shoulders

# The columns of the file. Places are in the world of Gazebo: x east, y north, z up, in metres. Angles in radians.
COLUMNS = [
    "t",                                                 # [s] time of the simulation
    "person_x", "person_y", "person_z",                  # the soles of the person
    "person_yaw", "person_speed",                        # the way they face (0 = east, + = to the left); [m/s]
    "drone_x", "drone_y", "drone_z",                     # the body of the drone (base_link)
    "drone_roll", "drone_pitch", "drone_yaw",            # as Gazebo counts: yaw 0 = east, + = left; pitch + = nose down
    "drone_qw", "drone_qx", "drone_qy", "drone_qz",      # the same turn as a quaternion: body (x forward, y left,
                                                         # z up) -> world
    "drone_speed",                                       # [m/s]
    "camera_x", "camera_y", "camera_z",                  # the camera
    "ground_distance", "range",                          # drone to person along the ground; camera to their middle
    "bearing", "elevation",                              # the person seen from the drone: + = right of the nose; - = below
    "los_x", "los_y", "los_z",                           # direction camera -> middle of the person, length 1, in the
                                                         # body axes of PX4: forward, right, down
    "center_u", "center_v",                              # [pixels] their middle in the picture: from the left, from the top
    "box_u_min", "box_v_min", "box_u_max", "box_v_max",  # [pixels] box around them; may reach outside the picture
    "visible",                                           # 0 ... 1: the share of the person that is inside the picture
    "route", "section", "progress",                      # where the person is in their route: the route file, the
                                                         # section, [%] of the route done (all empty with no route)
]


def rotation_of(q):
    """Rotation matrix (rows) from the quaternion that Gazebo reports: turns a vector of the frame into its parent."""
    w, x, y, z = q.w, q.x, q.y, q.z
    return ((1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)),
            (2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)),
            (2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)))


def multiply(a, b):
    """The quaternion (w, x, y, z) of turn b followed by turn a."""
    return (a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3],
            a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2],
            a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1],
            a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0])


def angles_of(m):
    """Roll, pitch and yaw [rad] of a rotation matrix."""
    return math.atan2(m[2][1], m[2][2]), -math.asin(max(-1.0, min(1.0, m[2][0]))), math.atan2(m[1][0], m[0][0])


def apply(m, v):
    return tuple(sum(m[i][k] * v[k] for k in range(3)) for i in range(3))


def apply_inverse(m, v):
    return tuple(sum(m[k][i] * v[k] for k in range(3)) for i in range(3))


def times(a, b):
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def pixel(camera, camera_position, camera_rotation, point):
    """Where the camera sees a point of the world: (u from the left edge, v from the top edge), or None if the
    point is behind the camera. The camera of Gazebo looks along its x axis; y is left, z is up."""
    width, height, fx, fy, cx, cy = camera
    d = apply_inverse(camera_rotation, tuple(point[i] - camera_position[i] for i in range(3)))
    if d[0] <= 0.05:
        return None
    return cx - fx * d[1] / d[0], cy - fy * d[2] / d[0]


def seen_by_camera(camera, links, model_position, model, hip):
    """What the camera of the drone sees of the person at one moment. Used by this script and by yon_paylas.py, so
    that both always agree.

    camera: width, height, fx, fy, cx, cy;  links: where "base_link" and "camera_link" sit in the drone model;
    model_position, model: the place and the rotation matrix of the drone model;  hip: the place of the person,
    all as Gazebo reports them.

    Returns a dictionary:
        feet             the soles of the person
        body             rotation matrix: body of the drone (x forward, y left, z up) -> world (east, north, up)
        drone_position   the body of the drone (base_link)
        camera_position  the camera
        range            [m] camera to the middle of the person
        los              direction camera -> middle of the person, length 1, in the body axes of PX4: forward,
                         right, down
        picture          [pixels] the middle of the person (u, v) and the box around them (u_min, v_min, u_max,
                         v_max); None if a part of them is behind the camera
        visible          0 ... 1: the share of the person that is inside the picture
    """
    width, height = camera[0], camera[1]
    feet = (hip[0], hip[1], hip[2] - HIP_HEIGHT)
    # Gazebo reports the pose of the drone model (its foot); the body and the camera sit above it.
    body = times(model, links["base_link"][1])
    drone_position = tuple(model_position[i] + apply(model, links["base_link"][0])[i] for i in range(3))
    camera_position = tuple(model_position[i] + apply(model, links["camera_link"][0])[i] for i in range(3))
    camera_rotation = times(model, links["camera_link"][1])

    # The direction from the camera to the middle of the person, as the drone sees it.
    center = (feet[0], feet[1], feet[2] + PERSON_HEIGHT / 2)
    to_person = tuple(center[i] - camera_position[i] for i in range(3))
    distance = math.hypot(*to_person)
    forward, left, up = apply_inverse(body, to_person)
    los = (forward / distance, -left / distance, -up / distance)

    # The person in the picture: a box around the body, and the share of the body that is inside the picture.
    # The body is taken as 1.72 m high and 0.5 m wide, seen from the side of the camera.
    across = (-(feet[1] - camera_position[1]), feet[0] - camera_position[0])
    norm = math.hypot(*across) or 1.0
    across = (across[0] / norm, across[1] / norm)
    us, vs, inside, total, behind = [], [], 0, 0, False
    for k in range(21):
        for j in range(-5, 6):
            side = HALF_WIDTH * j / 5
            point = (feet[0] + side * across[0], feet[1] + side * across[1], feet[2] + PERSON_HEIGHT * k / 20)
            p = pixel(camera, camera_position, camera_rotation, point)
            total += 1
            if p is None:
                behind = True
                continue
            us.append(p[0])
            vs.append(p[1])
            inside += 0 <= p[0] <= width and 0 <= p[1] <= height
    middle = pixel(camera, camera_position, camera_rotation, center)
    picture = None if behind or middle is None else (middle[0], middle[1], min(us), min(vs), max(us), max(vs))
    return {"feet": feet, "body": body, "drone_position": drone_position, "camera_position": camera_position,
            "range": distance, "los": los, "picture": picture, "visible": inside / total}


class Recorder:
    def __init__(self, arguments):
        self.drone_name, self.person_name = arguments.dron, arguments.insan
        # Told by Gazebo itself, so this script cannot disagree with the simulation:
        self.camera = None  # width, height [pixels]; focal lengths fx, fy; centre of the picture cx, cy
        self.links = {}     # where the body ("base_link") and the camera ("camera_link") sit in the drone model
        self.where = ("", "", "")  # route, section, progress: told by the plugin of the person once a second
        self.file = open(arguments.cikti, "x", newline="")  # "x": a file that is already there is not overwritten
        self.lock = threading.Lock()  # a line and the closing of the file never at the same time
        # csv puts a name with a comma in it (a route or a section) in quotes, so the columns do not shift
        self.writer = csv.writer(self.file, lineterminator="\n")
        self.writer.writerow(COLUMNS)
        self.last = None        # (t, person position, drone position) of the line before
        self.restarted = False  # the time of the simulation went back: it was started again, the record ends
        self.lines = 0
        self.shown = -1.0       # sim time of the last line printed on the screen
        self.summary = {"first": None, "last": None, "whole": 0, "part": 0, "none": 0, "near": math.inf, "far": 0.0}

    def on_camera(self, message):
        k = message.intrinsics.k
        self.camera = (message.width, message.height, k[0], k[4], k[2], k[5])

    def on_route_state(self, message):
        # "model_testi capraz %35" while a route is followed, "rota yok" otherwise; "-": before the first section
        words = message.data.split()
        if len(words) == 3:
            self.where = (words[0], "" if words[1] == "-" else words[1], words[2].lstrip("%"))
        else:
            self.where = ("", "", "")

    def on_poses(self, message):
        # Gazebo calls this from its own thread, also while close() runs and after it: close() waits for the line
        # that is being written, and no line is written after it.
        with self.lock:
            if not self.file.closed:
                self.add_line(message)

    def add_line(self, message):
        poses = {pose.name: pose for pose in message.pose if pose.name in (self.drone_name, self.person_name)}
        for pose in message.pose:
            if pose.name in ("base_link", "camera_link"):  # fixed in the model: the same in every message
                q = pose.orientation
                self.links[pose.name] = ((pose.position.x, pose.position.y, pose.position.z),
                                         rotation_of(q), (q.w, q.x, q.y, q.z))
        if len(poses) < 2 or len(self.links) < 2 or self.camera is None:
            return
        t = message.header.stamp.sec + message.header.stamp.nsec * 1e-9
        if self.restarted:
            return
        if self.last is not None and t <= self.last[0]:
            # the same moment again (paused simulation), or earlier: the simulation was started again, and a record
            # of two runs would not make sense; main() ends this one
            self.restarted = t < self.last[0]
            return
        person, drone = poses[self.person_name], poses[self.drone_name]
        seen = seen_by_camera(self.camera, self.links,
                              (drone.position.x, drone.position.y, drone.position.z), rotation_of(drone.orientation),
                              (person.position.x, person.position.y, person.position.z))
        feet, drone_position, camera_position = seen["feet"], seen["drone_position"], seen["camera_position"]
        distance, los, visible = seen["range"], seen["los"], seen["visible"]
        person_yaw = angles_of(rotation_of(person.orientation))[2]
        roll, pitch, yaw = angles_of(seen["body"])
        q = drone.orientation
        quaternion = multiply((q.w, q.x, q.y, q.z), self.links["base_link"][2])
        person_speed = drone_speed = 0.0
        if self.last is not None:
            dt = t - self.last[0]
            person_speed = math.dist(feet, self.last[1]) / dt
            drone_speed = math.dist(drone_position, self.last[2]) / dt
        self.last = (t, feet, drone_position)

        ground_distance = math.hypot(feet[0] - drone_position[0], feet[1] - drone_position[1])
        bearing = math.atan2(los[1], los[0])                         # [rad] + : the person is to the right
        elevation = math.atan2(-los[2], math.hypot(los[0], los[1]))  # [rad] - : the person is below
        picture = ["", "", "", "", "", ""] if seen["picture"] is None else [f"{value:.1f}" for value in seen["picture"]]

        values = [f"{t:.3f}", f"{feet[0]:.3f}", f"{feet[1]:.3f}", f"{feet[2]:.3f}", f"{person_yaw:.4f}",
                  f"{person_speed:.3f}", f"{drone_position[0]:.3f}", f"{drone_position[1]:.3f}",
                  f"{drone_position[2]:.3f}", f"{roll:.4f}", f"{pitch:.4f}", f"{yaw:.4f}",
                  f"{quaternion[0]:.6f}", f"{quaternion[1]:.6f}", f"{quaternion[2]:.6f}", f"{quaternion[3]:.6f}",
                  f"{drone_speed:.3f}",
                  f"{camera_position[0]:.3f}", f"{camera_position[1]:.3f}", f"{camera_position[2]:.3f}",
                  f"{ground_distance:.3f}", f"{distance:.3f}", f"{bearing:.4f}", f"{elevation:.4f}",
                  f"{los[0]:.5f}", f"{los[1]:.5f}", f"{los[2]:.5f}"] + picture + [f"{visible:.3f}"] + list(self.where)
        self.writer.writerow(values)
        self.lines += 1

        s = self.summary
        s["first"] = t if s["first"] is None else s["first"]
        s["last"] = t
        s["whole" if visible == 1 else "none" if visible == 0 else "part"] += 1
        s["near"], s["far"] = min(s["near"], ground_distance), max(s["far"], ground_distance)
        if t - self.shown >= 1.0:
            self.shown = t
            where = f"görüntüde ({picture[0]}, {picture[1]})" if picture[0] else "kameranın arkasında"
            route, section, progress = self.where
            on_route = f"   {route} {section or '-'} %{progress}" if route else "   rota yok"
            print(f"t = {t:7.1f} s   dron-insan arası {ground_distance:5.1f} m   yön {math.degrees(bearing):+6.1f}°   "
                  f"insanın %{100 * visible:3.0f}'i görünüyor, {where}{on_route}", flush=True)

    def close(self):
        with self.lock:
            self.file.close()
        s = self.summary
        if not self.lines:
            print("Hiç satır yazılmadı: sim çalışıyor mu, dron ve insan adları doğru mu?")
            print(f"  kamera bilgisi geldi mi: {'evet' if self.camera else 'hayır'}   "
                  f"gövde ve kamera bulundu mu: {'evet' if len(self.links) == 2 else 'hayır'}")
            return
        print(f"\n{self.lines} satır yazıldı, {s['last'] - s['first']:.1f} saniye.")
        print(f"Dron-insan arası: en az {s['near']:.1f} m, en çok {s['far']:.1f} m.")
        print(f"İnsanın tamamı görünüyor: %{100 * s['whole'] / self.lines:.0f}   bir kısmı: "
              f"%{100 * s['part'] / self.lines:.0f}   hiç: %{100 * s['none'] / self.lines:.0f}")


def main():
    default = pathlib.Path.home() / "auto_follow_kayitlar" / f"kayit_{datetime.datetime.now():%Y-%m-%d_%H-%M-%S}.csv"
    parser = argparse.ArgumentParser(description="Simülasyondaki gerçek değerleri (insan, dron, kamera) kaydeder.")
    parser.add_argument("--cikti", default=str(default), help="yazılacak CSV dosyası")
    parser.add_argument("--dunya", default="duz_alan", help="Gazebo dünyasının adı")
    parser.add_argument("--dron", default="x500_kamera_35_0", help="dron modelinin Gazebo'daki adı")
    parser.add_argument("--insan", default="insan_izle", help="insanla birlikte taşınan modelin adı")
    arguments = parser.parse_args()
    pathlib.Path(arguments.cikti).parent.mkdir(parents=True, exist_ok=True)

    try:
        recorder = Recorder(arguments)
    except FileExistsError:
        print(f"Bu dosya zaten var: {arguments.cikti}. Başka bir ad verin (--cikti).")
        return 1
    node = Node()
    node.subscribe(CameraInfo, f"/world/{arguments.dunya}/model/{arguments.dron}/link/camera_link/sensor/imager/camera_info",
                   recorder.on_camera)
    node.subscribe(Pose_V, f"/world/{arguments.dunya}/pose/info", recorder.on_poses)
    node.subscribe(StringMsg, "/model/insan/bolum", recorder.on_route_state)
    print(f"Kayıt: {arguments.cikti}\nDurdurmak için Ctrl+C.", flush=True)
    stop = []
    signal.signal(signal.SIGINT, lambda *_: stop.append(True))
    signal.signal(signal.SIGTERM, lambda *_: stop.append(True))
    while not stop and not recorder.restarted:
        time.sleep(0.2)
    if recorder.restarted:
        print("\nSimülasyon yeniden başladı; kayıt durdu. Yeni kayıt için betiği yeniden başlatın.",
              flush=True)
    recorder.close()


if __name__ == "__main__":
    code = main() or 0
    # Leave without shutting Python down: the thread of gz-transport may be inside on_poses with a later message,
    # and Python ends such a thread in a way that makes C++ call std::terminate (exit code 134), as in
    # kamera_karesi.py. The record is closed and the summary printed by now; only the screen has to be written out.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
