"""What the scripts of the simulation share, written in one place: the names of things in the world, the size of
the person (and the height the plugin of the person tells), the topics of Gazebo, the time of the simulation, the
geometry of what the camera of the drone sees, the message of the live state of the boxes of the SİM row
(status_entry: what sim_konum_paylas, sim_kutu_paylas and sim_kayit publish on STATUS_TOPIC), and how a script that
shares something until Ctrl+C is run and left (run_script).

gercek_degerler.py, yon_paylas.py, konum_paylas.py and kamera_karesi.py import it by its plain name. Python looks
for it in the folder of the script that runs, so it is found both when a script is started from the root of the
repository (python3 tez/sim/yon_paylas.py) and from tez/sim (python3 yon_paylas.py).

Only the standard library is used here, not Gazebo's Python modules, so that the calculations can be tried without
a simulation (tez/sim/testler). The functions that take a message of Gazebo only read its fields.
"""

import argparse
import bisect
import collections
import contextlib
import errno
import json
import math
import os
import signal
import socket
import sys
import threading
import time
import traceback
from collections.abc import Callable, Iterable, Mapping, MutableMapping, Sequence
from typing import Any, NamedTuple, NoReturn, Protocol, TypedDict

# --- gz-transport's queues ------------------------------------------------------------------------------------------
# gz-transport (ZeroMQ) keeps up to 1000 messages a connection by default, at the sender (GZ_TRANSPORT_SNDHWM) and at
# the receiver (GZ_TRANSPORT_RCVHWM). A 1920x1080 frame of the camera is 6.2 MB, so one subscriber that fell behind took
# 13 GiB in about a minute (Follow/3_m06_Simulasyon/Deneme/ram_0612). 50 messages are 1.7 s of the 30 Hz camera, at
# most ~310 MB a connection; a subscriber further behind loses its oldest messages, the others go on. gz-transport
# reads the variables when the first Node() of the process is made, so they are set when this module is imported: every
# script of tez/sim imports it at its top (test_gz_kuyruklari.py). The airframe gives the same to the gz server.
GZ_QUEUE_LIMIT = 50  # [messages]
GZ_QUEUE_VARIABLES = ("GZ_TRANSPORT_SNDHWM", "GZ_TRANSPORT_RCVHWM")


def limit_gz_queues(environ: MutableMapping[str, str] = os.environ) -> None:
    """GZ_QUEUE_LIMIT for each of GZ_QUEUE_VARIABLES the user has not set (or set empty); a value set stays."""
    for name in GZ_QUEUE_VARIABLES:
        if not environ.get(name):
            environ[name] = str(GZ_QUEUE_LIMIT)


limit_gz_queues()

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
# The person of the files is MESH_HEIGHT tall. The plugin of the person (InsanHareket) makes them as tall as
# INSAN_BOYU asks when the simulation starts (INSAN_BOYU=1.85 make px4_sitl ...), PERSON_HEIGHT without it, and
# tells the height on /model/insan/boy (HeightListener). A person `scale` times as tall as the files is so in every
# way (person_of): Gazebo reports their pose at the hip, HIP_HEIGHT * scale above the soles, and their shoulders are
# 2 * HALF_WIDTH * scale wide. HIP_HEIGHT is also the z of <pose> of the actor insan and of the model insan_izle in
# tez/sim/worlds/duz_alan.sdf, and the animations of the person are made for it (tez/sim/models/insan/KAYNAK.md).
# The plugin has the same numbers (plugins/insan_hareket/InsanBoyu.hpp); test_tek_kaynak.py checks all of them.
MESH_HEIGHT = 1.716  # [m] from the soles to the top of the head, the person of the files as they are
PERSON_HEIGHT = 1.72  # [m] ... the height without INSAN_BOYU, the same for everyone (AF_TGT_HGT is half of it)
HIP_HEIGHT = 1.0  # [m] the hip of the person of the files above their soles
HALF_WIDTH = 0.25  # [m] half the width of the shoulders of the person of the files
HEIGHT_WAIT = 3.0  # [s] of real time: the plugin tells the height once a second; told nothing for this long, the
# scripts take PERSON_HEIGHT (the plugin is an older one, built before it told the height: HeightListener)

# The speed of the routes, chosen live (05.12): a speed sent to /model/insan/hiz (gz.msgs.Double, m/s) replaces the
# speed of every "git" line of the routes, at once; 0 gives them their own back (InsanHareket.hpp). The plugin takes 0
# or one from CHOSEN_SPEED_MIN to CHOSEN_SPEED_MAX (RotaDosyasi.hpp, kChosenSpeedMin and kChosenSpeedMax) and tells the
# one in force in the message of the box Rota (ayarlar.secilen_hiz_m_s, null: the route's own). sim_rota --hiz and the
# interface (Rota: Hız) send it; the record notes when it changed (deneme.yaml sim.insan_hizi).
CHOSEN_SPEED_MIN = 0.3  # [m/s] a slow walk
CHOSEN_SPEED_MAX = 6.0  # [m/s] the fastest run of the plugin
SPEED_PRESETS = {"yuruyus": 1.4, "kosu": 3.5}  # [m/s] the walk and the run of the interface's Hız
ROUTE_OWN = "rotadaki gibi"  # the words for the route's own speeds


def speed_text(speed: float | None) -> str:
    """A chosen speed as the record and the summaries write it: "3,5 m/s", or ROUTE_OWN for None or 0."""
    return ROUTE_OWN if not speed else f"{speed:g}".replace(".", ",") + " m/s"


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


class Person(NamedTuple):
    """The size of the person in the simulation (person_of)."""

    height: float  # [m] from the soles to the top of the head
    hip: float  # [m] the hip above the soles: where Gazebo reports the pose of the person
    half_width: float  # [m] half the width of the shoulders


class HeightMessage(Protocol):
    """What the plugin of the person tells on /model/insan/boy (gz.msgs.Double): the height [m]."""

    data: float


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


def metres(height: float) -> str:
    """A height as the scripts print it: two decimals, three if a millimetre needs them ("1.85", "1.716")."""
    text = f"{height:.3f}"
    return text[:-1] if text.endswith("0") else text


def person_of(height: float) -> Person:
    """The person of the files made `height` [m] tall, as the plugin makes them: larger in every way."""
    scale = height / MESH_HEIGHT
    return Person(height, HIP_HEIGHT * scale, HALF_WIDTH * scale)


DEFAULT_PERSON = person_of(PERSON_HEIGHT)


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
    """A topic of the person: cmd_vel, cmd_yon, rota, hiz, bolum or boy of their plugin (InsanHareket.cpp, Configure and
    SetHeight make the same names from the name of the actor), or kutu, their box in the picture and the direction to
    them (kutu_paylas.py)."""
    return f"/model/{actor}/{what}"


# --- The height of the person ---------------------------------------------------------------------------------------


class HeightListener:
    """The height of the person in the running simulation, as the plugin of the person tells it on /model/insan/boy
    (once a second). The scripts subscribe on_height to that topic and ask person() whenever they need the size of the
    person; Gazebo calls on_height from its own thread, so both hold a lock.

    Until the height is told, person() gives None: the scripts wait (and write or send nothing) rather than use a
    height that may be wrong. Told nothing for HEIGHT_WAIT seconds after the first question (the scripts ask once the
    world runs), it gives the person of PERSON_HEIGHT and says so: the plugin is then one that does not tell the
    height (built before it could). A new height, told later, takes over and is said too: the simulation was started
    again with another INSAN_BOYU (its plugin tells it within a second of the start; until then the earlier height
    is used). say: where the messages go (the screen)."""

    def __init__(self, say: Callable[[str], None] = lambda text: print(text, flush=True)) -> None:
        self.say = say
        self.lock = threading.Lock()
        self.told: float | None = None  # [m] the last height the plugin told
        self.used: Person | None = None  # the person person() gives
        self.asked: float | None = None  # [s] of real time: the first question since the height was not known

    def on_height(self, message: HeightMessage) -> None:
        """Keeps the height the plugin tells; a value that is not a height (not finite, not above zero) is left."""
        if math.isfinite(message.data) and message.data > 0:
            with self.lock:
                self.told = message.data

    def person(self, now: float) -> Person | None:
        """The person to work with at the real time `now` [s] (time.monotonic()), or None while waiting."""
        with self.lock:
            if self.told is not None:
                if self.used is None or self.used.height != self.told:
                    self.used = person_of(self.told)
                    self.say(f"İnsanın boyu {metres(self.told)} m (Gazebo'daki insan eklentisinin söylediği).")
                return self.used
            if self.asked is None:
                self.asked = now
            if self.used is None and now - self.asked >= HEIGHT_WAIT:
                self.used = DEFAULT_PERSON
                self.say(
                    f"UYARI: Gazebo insanın boyunu söylemedi ({person_topic('boy')} topic'inden {HEIGHT_WAIT:g} "
                    "saniyede bir şey gelmedi): insan eklentisi eski olabilir, tez/sim/kur.sh'ı yeniden çalıştır. "
                    f"Varsayılan boy {metres(PERSON_HEIGHT)} m kullanılıyor."
                )
            return self.used


def add_sim_arguments(parser: argparse.ArgumentParser, drone: bool = True, person: bool = True) -> None:
    """Adds the options that name things in the simulation: --dunya, and --dron and --insan if asked for."""
    parser.add_argument("--dunya", default=WORLD, help="Gazebo dünyasının adı")
    if drone:
        parser.add_argument("--dron", default=DRONE, help="dron modelinin Gazebo'daki adı")
    if person:
        parser.add_argument("--insan", default=PERSON, help="insanla birlikte taşınan modelin adı")


# --- Options by their old names -------------------------------------------------------------------------------------


class _RenamedOption(argparse.Action):
    """The old name of an option: sets the option and says its new name."""

    def __init__(self, option_strings: Sequence[str], dest: str, new: str = "", **settings: Any) -> None:
        super().__init__(option_strings, dest, **settings)
        self.new = new

    def __call__(
        self,
        parser: argparse.ArgumentParser,
        namespace: argparse.Namespace,
        values: Any,
        option_string: str | None = None,
    ) -> None:
        print(f"Not: {option_string} seçeneğinin yeni adı {self.new}; eskisi bir süre daha çalışır.", file=sys.stderr)
        setattr(namespace, self.dest, values)


def add_renamed_option(parser: argparse.ArgumentParser, old: str, new: str) -> None:
    """Lets parser go on taking an option by its old name (not in --help). The names of before 23.12.2026 go after the
    next tag (tez-sitl-*): m06 spec "Adlandırma düzeni"."""
    named = parser._option_string_actions[new]
    parser.add_argument(
        old, dest=named.dest, type=named.type, action=_RenamedOption, new=new, default=argparse.SUPPRESS,
        help=argparse.SUPPRESS,
    )  # fmt: skip


# --- A helper that stops once its sim's PX4 is gone (--px4-yoksa-dur) ------------------------------------------------
# The interface stops the helpers it started (sim_px4_kopru, sim_kutu_paylas, sim_konum_paylas) with Ctrl+C 5 s after
# its sim's PX4 is gone, but only while it is open: closed before the sim, or within those 5 s, it left them running
# for ever, and a bridge left behind joined later PX4s and cut 1.68 s holes in their ULogs (yardimci_0712). With the
# option a helper stops by itself, as after Ctrl+C, once a PX4 of its own GZ_PARTITION (and instance) was seen and has
# been missing that long; without it, it waits for the next PX4 as before (the bridge's "PX4 yeniden başladı"). The
# interface gives it as the variable, not as the option: a helper of an older Autopilot ignores a variable it does
# not know, where an option it does not know would stop it at its start (argparse), and no helper would run.
PX4_GONE_OPTION = "--px4-yoksa-dur"
PX4_GONE_VARIABLE = "AUTO_FOLLOW_PX4_YOKSA_DUR"  # [s] the default of the option, set by the interface for its helpers
OLD_PX4_GONE_VARIABLE = "SIM_PX4_GIDINCE_DUR"  # what an interface of before 23.12.2026 sets
PX4_LOOK_PERIOD = 1.0  # [s] of real time between two looks for PX4 (/proc), as the interface's process finder


def instance_of(arguments: Sequence[str]) -> int:
    """The instance number a PX4 was started with (px4 -i N ...), 0 without -i."""
    for i, argument in enumerate(arguments[:-1]):
        if argument == "-i" and arguments[i + 1].isdigit():
            return int(arguments[i + 1])
    return 0


def px4_running(instance: int | None = None, partition: str = "", proc: str = "/proc") -> bool:
    """Whether a PX4 SITL (the px4 program itself, not its clients px4-*) of this GZ_PARTITION ("" = none) runs, of
    this instance (None: of any). A process whose environment cannot be read counts: better on than stopped."""
    try:
        entries = [e for e in os.listdir(proc) if e.isdigit()]
    except OSError:
        return True
    for entry in entries:
        try:
            with open(os.path.join(proc, entry, "cmdline"), "rb") as file:
                arguments = file.read().decode(errors="replace").split("\0")[:-1]
        except OSError:
            continue
        if not arguments or os.path.basename(arguments[0]) != "px4":
            continue
        if instance is not None and instance_of(arguments) != instance:
            continue
        try:
            with open(os.path.join(proc, entry, "environ"), "rb") as file:
                environment = file.read().decode(errors="replace").split("\0")
        except OSError:
            return True
        own = next((e[len("GZ_PARTITION=") :] for e in environment if e.startswith("GZ_PARTITION=")), "")
        if own == partition:
            return True
    return False


class Px4Gone:
    """gone(now): True once PX4 was seen and has been missing `seconds` (None: never; PX4 is then not looked for).
    find(): does PX4 run now; looked at once every PX4_LOOK_PERIOD. A PX4 that comes back starts the wait again; one
    never seen stops nothing (a helper started before its sim waits for it)."""

    def __init__(self, seconds: float | None, find: Callable[[], bool]) -> None:
        self.seconds, self.find = seconds, find
        self.seen = False
        self.missing: float | None = None  # [s] when PX4 was first missed
        self.next_look = -math.inf

    def gone(self, now: float) -> bool:
        if self.seconds is None or now < self.next_look:
            return False
        self.next_look = now + PX4_LOOK_PERIOD
        if self.find():
            self.seen, self.missing = True, None
            return False
        if not self.seen:
            return False
        if self.missing is None:
            self.missing = now
        return now - self.missing >= self.seconds

    def interrupt(self, now: float) -> None:
        """For a script that stops on KeyboardInterrupt (Ctrl+C): says why and raises it once PX4 is gone. From then on
        Ctrl+C and kill are ignored: the interface's may come while the script stops, and a second KeyboardInterrupt
        inside its ending would leave main() (run_script: exit 130 and a traceback)."""
        if self.gone(now):
            for number in (signal.SIGINT, signal.SIGTERM):
                signal.signal(number, signal.SIG_IGN)
            print(self.text(), flush=True)
            raise KeyboardInterrupt

    def text(self) -> str:
        """The line a helper says when it stops for it."""
        return f"PX4 {self.seconds:g} sn'dir çalışmıyor ({PX4_GONE_OPTION} {self.seconds:g}): Ctrl+C almış gibi duruyor"

    def start_text(self) -> str:
        """The line a helper says at its start ("" without the option)."""
        if self.seconds is None:
            return ""
        return f"PX4 kapanınca {self.seconds:g} sn sonra kendiliğinden durur ({PX4_GONE_OPTION} {self.seconds:g})."


def px4_watch(seconds: float | None, instance: int | None = None) -> Px4Gone:
    """The watch of a helper: a PX4 of its own GZ_PARTITION (of this instance; None: of any)."""
    partition = os.environ.get("GZ_PARTITION", "")
    return Px4Gone(seconds, lambda: px4_running(instance, partition))


def px4_gone_seconds(text: str) -> float:
    """--px4-yoksa-dur's value: seconds, more than zero."""
    try:
        value = float(text)
    except ValueError:
        value = math.nan
    if not (math.isfinite(value) and value > 0):
        raise argparse.ArgumentTypeError(f"{text}: sıfırdan büyük bir saniye olmalı")
    return value


def add_px4_gone_argument(parser: argparse.ArgumentParser) -> None:
    """--px4-yoksa-dur SN; its default is AUTO_FOLLOW_PX4_YOKSA_DUR (the interface's), else none."""
    given = os.environ.get(PX4_GONE_VARIABLE) or os.environ.get(OLD_PX4_GONE_VARIABLE)
    parser.add_argument(
        PX4_GONE_OPTION, type=px4_gone_seconds, default=given, metavar="SN",
        help="PX4 bir kez görüldükten sonra SN saniye çalışmazsa Ctrl+C almış gibi durur (aynı GZ_PARTITION'daki "
        f"PX4); verilmezse {PX4_GONE_VARIABLE} ortam değişkeni (arayüz kendi başlattığına verir), o da yoksa durmaz: "
        "yeni PX4'ü bekler",
    )  # fmt: skip
    add_renamed_option(parser, "--px4-gidince-dur", PX4_GONE_OPTION)


# --- Messages of Gazebo ---------------------------------------------------------------------------------------------


def seconds(stamp: Time) -> float:
    """A time of Gazebo in seconds."""
    return stamp.sec + stamp.nsec * 1e-9


# [s] a pose stamped this little after a frame is of the same moment as the frame (the physics steps are 4 ms)
FRAME_TOLERANCE = 1e-6


def place_index(entries: Sequence, t: float, key: Callable[[Any], float] | None = None) -> int:
    """The one rule that pairs a frame of the camera taken at the time t [s] of the simulation with a moment of the
    poses: the index of the newest of `entries` (in the order of their times, oldest first; their times, or key gives
    them) not later than t, -1 if there is none. Never a later one, even if it has come before the frame: Gazebo
    sends the poses (50 a second) and the frames (30 a second) from different threads, and a pose message of up to
    4 ms after a frame was seen to come before it (15 of 1818 frames). With the stamp, not the order of arrival,
    sim_yon_paylas and sim_kutu_paylas pair every frame with the same places, in any process and run after run, and
    ozet pairs it with the same line of gercek_degerler.csv (one line a pose message): the ground truth preset of the
    Vision chain then has no error at all (Adım 53, rv's O2)."""
    return bisect.bisect_right(entries, t + FRAME_TOLERANCE, key=key) - 1


def places_of_frame(history: Sequence[tuple], t: float) -> tuple | None:
    """The places a frame of the camera taken at the time t [s] of the simulation is paired with (place_index): of
    `history` (the places of the pose messages, oldest first, each starting with its time), or None."""
    i = place_index(history, t, key=lambda places: places[0])
    return history[i] if i >= 0 else None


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
    camera: Camera,
    links: Mapping[str, Link],
    model_position: Vector,
    model: Matrix,
    hip: Vector,
    person: Person = DEFAULT_PERSON,
) -> Seen:
    """What the camera of the drone sees of the person at one moment. Used by gercek_degerler.py and by
    yon_paylas.py, so that both always agree.

    camera: width, height, fx, fy, cx, cy;  links: where BODY ("base_link") and CAMERA ("camera_link") sit in the
    drone model;  model_position, model: the place and the rotation matrix of the drone model;  hip: the place of
    the person, all as Gazebo reports them;  person: their size (the height the plugin tells: HeightListener).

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
    feet = (hip[0], hip[1], hip[2] - person.hip)
    # Gazebo reports the pose of the drone model (its foot); the body and the camera sit above it.
    body = times(model, links[BODY].rotation)
    drone_position = tuple(model_position[i] + apply(model, links[BODY].position)[i] for i in range(3))
    camera_position = tuple(model_position[i] + apply(model, links[CAMERA].position)[i] for i in range(3))
    camera_rotation = times(model, links[CAMERA].rotation)

    # The direction from the camera to the middle of the person, as the drone sees it.
    center = (feet[0], feet[1], feet[2] + person.height / 2)
    to_person = tuple(center[i] - camera_position[i] for i in range(3))
    distance = math.hypot(*to_person)
    forward, left, up = apply_inverse(body, to_person)
    los = (forward / distance, -left / distance, -up / distance)

    # The person in the picture: a box around the body, and the share of the body that is inside the picture.
    # The body is taken as a flat rectangle, as high as the person and as wide as their shoulders, that faces the
    # camera.
    across = (-(feet[1] - camera_position[1]), feet[0] - camera_position[0])
    norm = math.hypot(*across) or 1.0
    across = (across[0] / norm, across[1] / norm)
    us, vs, inside, total, behind = [], [], 0, 0, False
    for k in range(21):
        for j in range(-5, 6):
            side = person.half_width * j / 5
            point = (feet[0] + side * across[0], feet[1] + side * across[1], feet[2] + person.height * k / 20)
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


# --- The live state of the boxes of the SİM row (m06 spec requirement 13) -------------------------------------------
# The box of the SİM row and of the position line that a script is (its slot in tez/sim/bloklar/) tells its live state
# on one topic, twice a second: one JSON line in a gz.msgs.StringMsg, with the keys of a slot of the Vision chain's
# status version 2 (yuvalar in the m12 spec) behind three of its own. The interface (m20) keeps the last message of
# every slot; none for 2 s and the box is "no information". Only in the simulation: these scripts do not fly.

STATUS_TOPIC = "/auto_follow/sim_durum"
STATUS_VERSION = 1  # surum of the message
STATUS_PERIOD = 0.5  # [s] of real time between two messages of a script
STATUS_WINDOW = 30.0  # [s] of sim time the metrics count (as the live metrics of the Vision chain)
STATUS_LIMIT = 2048  # [bytes] a message is at most this long
RATE_WINDOW = 2.0  # [s] of real time the rate (hz) counts, as the Vision chain's
STATUSES = ("running", "warning", "no_data", "stopped", "off")


def status_entry(
    program: str,
    t_sim: float | None,
    slot: str,
    option: str,
    name: str | None,
    status: str,
    *,
    reason: str | None = None,
    hz: float | None = None,
    input: object = None,  # noqa: A002 - the key of the message
    output: object = None,
    ayarlar: Mapping[str, object] | None = None,
    metrikler: Mapping[str, object] | None = None,
    gercek: bool = False,
    **extra: object,
) -> dict[str, object]:
    """One message of the live state: the envelope (surum, program, t_sim) and the keys of a slot of the Vision
    chain's status version 2, always all of them, in its order; extra keys (warnings of the record) after them."""
    if status not in STATUSES:
        raise ValueError(f"status {status!r}: one of {', '.join(STATUSES)}")
    entry: dict[str, object] = {
        "surum": STATUS_VERSION,
        "program": program,
        "t_sim": t_sim,
        "slot": slot,
        "option": option,
        "name": name,
        "status": status,
        "reason": reason,
        "hz": hz,
        "ms": None,  # these scripts do no work per frame worth timing
        "input": input,
        "output": output,
        "ayarlar": dict(ayarlar or {}),
        "metrikler": {"window_s": round(STATUS_WINDOW), **(metrikler or {})},
        "gercek": gercek,
    }
    entry.update(extra)
    return entry


def _finite(value: object) -> object:
    """The value with every number that is not finite (NaN, inf) made None, in lists and dicts too: JSON has none."""
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {key: _finite(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_finite(item) for item in value]
    return value


def status_text(entry: Mapping[str, object], limit: int = STATUS_LIMIT) -> str:
    """The message as one line of JSON (Turkish letters as they are). Raises ValueError above limit bytes (the PX4
    bridge's messages, on UDP, may be longer than the SİM boxes' on the gz topic)."""
    text = json.dumps(_finite(dict(entry)), ensure_ascii=False, separators=(", ", ": "), allow_nan=False)
    if len(text.encode()) > limit:
        raise ValueError(f"durum mesajı {len(text.encode())} bayt, en çok {limit}")
    return text


def rounded(value: float | None, digits: int) -> float | None:
    """A number for the message: rounded, None if there is none or it is not finite."""
    if value is None or not math.isfinite(value):
        return None
    return round(value, digits)


def quantile(values: Iterable[float], percent: float) -> float | None:
    """The percentile of the finite values, linear between two (as numpy.percentile); None if there are none."""
    data = sorted(v for v in values if math.isfinite(v))
    if not data:
        return None
    place = (len(data) - 1) * percent / 100
    low = math.floor(place)
    high = min(low + 1, len(data) - 1)
    return data[low] + (data[high] - data[low]) * (place - low)


class Window:
    """The values of the last `span` seconds of sim time, oldest first. A time earlier than the last one means the
    simulation was started again: what was kept is forgotten. in_order: the values come from two clocks of one
    simulation (the PX4 bridge: the samples of PX4's stream and the times of its MAVLink messages, a few hundred ms
    apart): an earlier time is put in its place, and the owner forgets the window itself when the simulation starts
    again."""

    def __init__(self, span: float = STATUS_WINDOW, in_order: bool = False) -> None:
        self.span = span
        self.in_order = in_order
        self.items: collections.deque[tuple[float, object]] = collections.deque()

    def add(self, t: float, value: object) -> None:
        if self.items and t < self.items[-1][0]:
            if not self.in_order:
                self.items.clear()
            else:
                self.items.insert(bisect.bisect_right([item[0] for item in self.items], t), (t, value))
        if not self.items or t >= self.items[-1][0]:
            self.items.append((t, value))
        while self.items[0][0] < self.items[-1][0] - self.span:
            self.items.popleft()

    def values(self) -> list:
        return [value for _, value in self.items]


class RateCounter:
    """How many things a second happened over the last RATE_WINDOW seconds of real time (time.monotonic())."""

    def __init__(self) -> None:
        self.times: collections.deque[float] = collections.deque()

    def tick(self, now: float) -> None:
        self.times.append(now)
        self._forget(now)

    def per_second(self, now: float) -> float:
        self._forget(now)
        return len(self.times) / RATE_WINDOW

    def _forget(self, now: float) -> None:
        while self.times and self.times[0] <= now - RATE_WINDOW:
            self.times.popleft()


# --- Running a script that listens to Gazebo until Ctrl+C -----------------------------------------------------------

PORT_WAIT = 1.0  # [s] a script that was just stopped still holds its port while it ends (SEND_WAIT)


def port_in_use(link: str) -> int | None:
    """The UDP port of a link of pymavlink ("udpin:127.0.0.1:14540") if another program holds it, else None; also None
    for a link that does not wait at a port. pymavlink opens its port with SO_REUSEADDR, so that Linux gives the port
    to a second program too, and takes PX4's messages away from the first: no error, two senders. Asked here without
    SO_REUSEADDR, the port is refused while anyone holds it (as udp_kapisi_bos_mu of the Vision chain); a program that
    ended, even a moment ago, holds no UDP port."""
    kind, _, place = link.partition(":")
    host, _, port = place.rpartition(":")
    if kind not in ("udp", "udpin") or not host or not port.isdigit():
        return None
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as trial:
        try:
            trial.bind((host, int(port)))
        except OSError as error:
            return int(port) if error.errno == errno.EADDRINUSE else None
    return None


def need_free_port(link: str, others: str) -> None:
    """Ends the script (exit code 1, one line) if another program holds the UDP port of the link, also after
    PORT_WAIT. others: which programs that may be. To be called before the script listens to Gazebo."""
    end = time.monotonic() + PORT_WAIT
    while (port := port_in_use(link)) is not None:
        if time.monotonic() >= end:
            raise SystemExit(
                f"HATA: UDP portu {port} kullanımda: {others} çalışıyor olmalı. İkisi birden PX4'e gönderemez: önce "
                "onu kapat (çalıştığı terminalde Ctrl+C), sonra bu komutu yeniden başlat."
            )
        time.sleep(0.1)


# [s] gz-transport sends from its own thread: the last message must go out before os._exit (as in kayit.py)
SEND_WAIT = 0.3


def run_script(main: Callable[[], None]) -> NoReturn:
    """Runs the main() of a script that listens to Gazebo, then leaves without shutting Python down: the thread of
    gz-transport may be inside a callback with a later message, and Python ends such a thread in a way that makes C++
    call std::terminate ("terminate called without an active exception", exit code 134), as in kamera_karesi.py.

    The exit code is the one Python gives: 0, or 1 after an error and 130 after a Ctrl+C that main() did not expect,
    both with their traceback. A wrong option (argparse's SystemExit) is left to Python: main() does not listen to
    Gazebo yet."""
    code = 0
    try:
        main()
    except (Exception, KeyboardInterrupt) as error:  # the thread of gz-transport runs after an error too
        code = 130 if isinstance(error, KeyboardInterrupt) else 1
        with contextlib.suppress(OSError):  # the terminal may be gone
            traceback.print_exc()
    for number in (signal.SIGINT, signal.SIGTERM):  # a second Ctrl+C must not cut the ending short
        signal.signal(number, signal.SIG_IGN)
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(OSError):
            stream.flush()
    time.sleep(SEND_WAIT)
    os._exit(code)
