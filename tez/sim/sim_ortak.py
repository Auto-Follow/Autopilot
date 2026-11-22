"""What the scripts of the simulation share, written in one place: the names of things in the world, the size of
the person, the topics of Gazebo, the time of the simulation, and the geometry of what the camera of the drone sees.

gercek_degerler.py, yon_paylas.py, konum_paylas.py and kamera_karesi.py import it by its plain name. Python looks
for it in the folder of the script that runs, so it is found both when a script is started from the root of the
repository (python3 tez/sim/yon_paylas.py) and from tez/sim (python3 yon_paylas.py).

Only the standard library is used here, not Gazebo's Python modules, so that the calculations can be tried without
a simulation (tez/sim/testler). The functions that take a message of Gazebo only read its fields.
"""

import argparse
import math
from collections.abc import Mapping, Sequence
from typing import NamedTuple, Protocol, TypedDict

# --- Names in the simulation ----------------------------------------------------------------------------------------
# The defaults of --dunya, --dron and --insan, and the names of the links of the drone. Each one is also written in
# the file named next to it, and the two have to stay the same (tez/sim/testler/test_tek_kaynak.py checks it).
WORLD = "duz_alan"  # <world name> in tez/sim/worlds/duz_alan.sdf
DRONE = "x500_kamera_35_0"  # how PX4 names the drone in Gazebo: PX4_SIM_MODEL of the airframe
# 22001_gz_x500_kamera_35 (x500_kamera_35), then "_" and the number of the vehicle (0)
PERSON = "insan_izle"  # the model carried along with the person: <follow_model> of the actor in duz_alan.sdf
ACTOR = "insan"  # <actor name> in duz_alan.sdf; its plugin InsanHareket takes its topics /model/insan/... from it
BODY = "base_link"  # the link of the body of the drone (from PX4's model x500)
CAMERA = "camera_link"  # the link of the camera, and its sensor: tez/sim/models/x500_kamera_35/model.sdf
CAMERA_SENSOR = "imager"

# --- The person (tez/sim/models/insan) ------------------------------------------------------------------------------
# Gazebo reports the pose of the person at the hip, HIP_HEIGHT above the soles. The same height is the z of <pose> of
# the actor insan and of the model insan_izle in tez/sim/worlds/duz_alan.sdf, and the animations of the person are
# made for it (tez/sim/models/insan/KAYNAK.md): the three have to stay the same.
HIP_HEIGHT = 1.0  # [m]
PERSON_HEIGHT = 1.72  # [m] from the soles to the top of the head
HALF_WIDTH = 0.25  # [m] half the width of the shoulders

# A place or a direction (x, y, z), and a rotation matrix given by its rows.
Vector = tuple[float, float, float]
Matrix = tuple[Vector, Vector, Vector]
# What the camera is: width, height [pixels]; focal lengths fx, fy [pixels]; centre of the picture cx, cy [pixels].
Camera = tuple[int, int, float, float, float, float]


class Time(Protocol):
    """A time of Gazebo (gz.msgs.Time): whole seconds and nanoseconds."""

    sec: int
    nsec: int


class Point(Protocol):
    """A place of Gazebo (gz.msgs.Vector3d) [m]."""

    x: float
    y: float
    z: float


class Quaternion(Protocol):
    """A rotation of Gazebo (gz.msgs.Quaternion)."""

    w: float
    x: float
    y: float
    z: float


class Pose(Protocol):
    """One entry of gz.msgs.Pose_V: a model or a link, where it is and how it is turned."""

    name: str
    position: Point
    orientation: Quaternion


class Intrinsics(Protocol):
    """The camera matrix of gz.msgs.CameraInfo: k = fx 0 cx / 0 fy cy / 0 0 1, row by row."""

    k: Sequence[float]


class CameraInfo(Protocol):
    """gz.msgs.CameraInfo: the size of the picture and the camera matrix."""

    width: int
    height: int
    intrinsics: Intrinsics


class Link(NamedTuple):
    """Where a link (the body, the camera) sits in the drone model, as Gazebo reports it."""

    position: Vector
    rotation: Matrix
    quaternion: tuple[float, float, float, float]  # w, x, y, z: the same rotation


class Seen(TypedDict):
    """What seen_by_camera() finds; see there."""

    feet: Vector
    body: Matrix
    drone_position: Vector
    camera_position: Vector
    range: float
    los: Vector
    picture: tuple[float, float, float, float, float, float] | None
    visible: float


# --- Topics of Gazebo -----------------------------------------------------------------------------------------------


def pose_topic(world: str) -> str:
    """The topic where Gazebo tells where every model and link of the world is (gz.msgs.Pose_V)."""
    return f"/world/{world}/pose/info"


def clock_topic(world: str) -> str:
    """The topic where Gazebo tells the time of the simulation after every physics step (gz.msgs.Clock)."""
    return f"/world/{world}/clock"


def camera_topic(world: str, drone: str, what: str) -> str:
    """A topic of the camera of the drone: what = "image" (the pictures) or "camera_info" (what the camera is)."""
    return f"/world/{world}/model/{drone}/link/{CAMERA}/sensor/{CAMERA_SENSOR}/{what}"


def person_topic(what: str, actor: str = ACTOR) -> str:
    """A topic of the plugin of the person: cmd_vel, cmd_yon, rota or bolum. The plugin (InsanHareket.cpp,
    Configure) makes the same names from the name of the actor."""
    return f"/model/{actor}/{what}"


def add_sim_arguments(parser: argparse.ArgumentParser, drone: bool = True, person: bool = True) -> None:
    """Adds the options that name things in the simulation: --dunya, and --dron and --insan if asked for."""
    parser.add_argument("--dunya", default=WORLD, help="Gazebo dünyasının adı")
    if drone:
        parser.add_argument("--dron", default=DRONE, help="dron modelinin Gazebo'daki adı")
    if person:
        parser.add_argument("--insan", default=PERSON, help="insanla birlikte taşınan modelin adı")


# --- Messages of Gazebo ---------------------------------------------------------------------------------------------


def seconds(stamp: Time) -> float:
    """A time of Gazebo in seconds."""
    return stamp.sec + stamp.nsec * 1e-9


def camera_of(info: CameraInfo) -> Camera:
    """What the camera is, from the message Gazebo sends with every frame."""
    k = info.intrinsics.k
    return (info.width, info.height, k[0], k[4], k[2], k[5])


def position_of(pose: Pose) -> Vector:
    """The place of a model or a link [m]."""
    return (pose.position.x, pose.position.y, pose.position.z)


def link_of(pose: Pose) -> Link:
    """Where a link sits in the drone model (Gazebo reports the links relative to their model)."""
    q = pose.orientation
    return Link(position_of(pose), rotation_of(q), (q.w, q.x, q.y, q.z))


# --- Geometry -------------------------------------------------------------------------------------------------------
# Plain Python, no NumPy: the scripts run with the Python of the system.


def rotation_of(q: Quaternion) -> Matrix:
    """Rotation matrix (rows) from the quaternion that Gazebo reports: turns a vector of the frame into its parent."""
    w, x, y, z = q.w, q.x, q.y, q.z
    return (
        (1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)),
        (2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)),
        (2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)),
    )


def multiply(a: Sequence[float], b: Sequence[float]) -> tuple[float, float, float, float]:
    """The quaternion (w, x, y, z) of turn b followed by turn a."""
    return (
        a[0] * b[0] - a[1] * b[1] - a[2] * b[2] - a[3] * b[3],
        a[0] * b[1] + a[1] * b[0] + a[2] * b[3] - a[3] * b[2],
        a[0] * b[2] - a[1] * b[3] + a[2] * b[0] + a[3] * b[1],
        a[0] * b[3] + a[1] * b[2] - a[2] * b[1] + a[3] * b[0],
    )


def angles_of(m: Matrix) -> Vector:
    """Roll, pitch and yaw [rad] of a rotation matrix."""
    return math.atan2(m[2][1], m[2][2]), -math.asin(max(-1.0, min(1.0, m[2][0]))), math.atan2(m[1][0], m[0][0])


def apply(m: Matrix, v: Vector) -> Vector:
    """The vector v turned by m (from the frame into its parent)."""
    return tuple(sum(m[i][k] * v[k] for k in range(3)) for i in range(3))


def apply_inverse(m: Matrix, v: Vector) -> Vector:
    """The vector v turned back by m (from the parent into the frame)."""
    return tuple(sum(m[k][i] * v[k] for k in range(3)) for i in range(3))


def times(a: Matrix, b: Matrix) -> Matrix:
    """The rotation b followed by a, as one matrix (a times b)."""
    return tuple(tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3))


def pixel(
    camera: Camera, camera_position: Vector, camera_rotation: Matrix, point: Vector
) -> tuple[float, float] | None:
    """Where the camera sees a point of the world: (u from the left edge, v from the top edge), or None if the
    point is behind the camera. The camera of Gazebo looks along its x axis; y is left, z is up."""
    width, height, fx, fy, cx, cy = camera
    d = apply_inverse(camera_rotation, tuple(point[i] - camera_position[i] for i in range(3)))
    if d[0] <= 0.05:
        return None
    return cx - fx * d[1] / d[0], cy - fy * d[2] / d[0]


def seen_by_camera(
    camera: Camera, links: Mapping[str, Link], model_position: Vector, model: Matrix, hip: Vector
) -> Seen:
    """What the camera of the drone sees of the person at one moment. Used by gercek_degerler.py and by
    yon_paylas.py, so that both always agree.

    camera: width, height, fx, fy, cx, cy;  links: where BODY ("base_link") and CAMERA ("camera_link") sit in the
    drone model;  model_position, model: the place and the rotation matrix of the drone model;  hip: the place of
    the person, all as Gazebo reports them.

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
    body = times(model, links[BODY].rotation)
    drone_position = tuple(model_position[i] + apply(model, links[BODY].position)[i] for i in range(3))
    camera_position = tuple(model_position[i] + apply(model, links[CAMERA].position)[i] for i in range(3))
    camera_rotation = times(model, links[CAMERA].rotation)

    # The direction from the camera to the middle of the person, as the drone sees it.
    center = (feet[0], feet[1], feet[2] + PERSON_HEIGHT / 2)
    to_person = tuple(center[i] - camera_position[i] for i in range(3))
    distance = math.hypot(*to_person)
    forward, left, up = apply_inverse(body, to_person)
    los = (forward / distance, -left / distance, -up / distance)

    # The person in the picture: a box around the body, and the share of the body that is inside the picture.
    # The body is taken as a flat rectangle, PERSON_HEIGHT high and 2 * HALF_WIDTH wide, that faces the camera.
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
    return {
        "feet": feet,
        "body": body,
        "drone_position": drone_position,
        "camera_position": camera_position,
        "range": distance,
        "los": los,
        "picture": picture,
        "visible": inside / total,
    }
