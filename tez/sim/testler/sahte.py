"""Stand-ins for Gazebo and PX4, so that the scripts of tez/sim can be tried without a simulation.

SahteSim runs the main() of a script against a scripted simulation: Gazebo's Node is replaced by one that hands
the messages of the scenario to the callbacks of the script, the MAVLink connection by one that keeps every packed
message, and time.sleep / time.monotonic by a virtual clock. The messages are the real ones of gz.msgs10, made by
the functions below. The scenario also opens and closes the world (OPENS, CLOSES): what the Node then tells of its
topics is what gz-transport tells. Everything runs in the thread of the test, so a run gives the same result every
time.
"""

import io
import math
import signal
import struct
import time
from collections.abc import Callable, Sequence
from typing import NamedTuple

from gz.msgs10.camera_info_pb2 import CameraInfo
from gz.msgs10.clock_pb2 import Clock
from gz.msgs10.double_pb2 import Double
from gz.msgs10.image_pb2 import Image
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.stringmsg_pb2 import StringMsg
from pymavlink import mavutil

import sim_ortak

# The camera of tez/sim/models/x500_kamera_35: 1920 x 1080 pixels, horizontal field of view 1.151917 rad, so
# fx = fy = 960 / tan(1.151917 / 2) = 1478.271 (what Gazebo puts into camera_info; test_kamera_boyutu.py checks it).
WIDTH, HEIGHT, F, CX, CY = 1920, 1080, 1478.271, 960.0, 540.0
CAMERA = (WIDTH, HEIGHT, F, F, CX, CY)  # as sim_ortak.camera_of() gives it
TILT = 0.610865  # [rad] the camera looks 35 degrees down
# Where Gazebo reports the links of the drone model (relative to the model): the body 0.24 m above the foot of the
# model, the camera 0.09 m in front of it and 0.035 m below it.
BODY_AT = (0.0, 0.0, 0.24)
CAMERA_AT = (0.09, 0.0, 0.205)

Event = tuple[float, str, object]  # (real time [s], topic, message)


class WorldChange(NamedTuple):
    """Not a message, an event of the scenario: Gazebo starts publishing the topic of the event (the world opens) or
    stops (it closes)."""

    opens: bool


OPENS, CLOSES = WorldChange(True), WorldChange(False)


def stamp(field: object, t: float) -> None:
    """Writes the time t [s] into a gz.msgs.Time."""
    field.sec = int(math.floor(t))
    field.nsec = int(round((t - math.floor(t)) * 1e9))
    if field.nsec >= 1_000_000_000:
        field.sec += 1
        field.nsec -= 1_000_000_000


def quaternion(roll: float, pitch: float, yaw: float) -> tuple[float, float, float, float]:
    """(w, x, y, z) of the turn roll about x, then pitch about y, then yaw about z (as Gazebo counts them)."""
    cr, sr = math.cos(roll / 2), math.sin(roll / 2)
    cp, sp = math.cos(pitch / 2), math.sin(pitch / 2)
    cy, sy = math.cos(yaw / 2), math.sin(yaw / 2)
    return (
        cr * cp * cy + sr * sp * sy,
        sr * cp * cy - cr * sp * sy,
        cr * sp * cy + sr * cp * sy,
        cr * cp * sy - sr * sp * cy,
    )


def poses(
    t: float,
    hip: tuple[float, float, float],
    drone: tuple[float, float, float] = (0.0, 0.0, 9.0),
    drone_turn: tuple[float, float, float, float] = (1.0, 0.0, 0.0, 0.0),
    person_turn: tuple[float, float, float, float] = (1.0, 0.0, 0.0, 0.0),
    drone_name: str = sim_ortak.DRONE,
    person_name: str = sim_ortak.PERSON,
) -> Pose_V:
    """A pose message of Gazebo at the time t: the drone model, the person (at the hip) and the two links."""
    message = Pose_V()
    stamp(message.header.stamp, t)
    for name, place, (w, x, y, z) in (
        ("ground_plane", (0.0, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0)),
        (drone_name, drone, drone_turn),
        (person_name, hip, person_turn),
        (sim_ortak.BODY, BODY_AT, (1.0, 0.0, 0.0, 0.0)),
        (sim_ortak.CAMERA, CAMERA_AT, quaternion(0.0, TILT, 0.0)),
    ):
        pose = message.pose.add()
        pose.name = name
        pose.position.x, pose.position.y, pose.position.z = place
        pose.orientation.w, pose.orientation.x, pose.orientation.y, pose.orientation.z = w, x, y, z
    return message


def camera_info(t: float = 0.0) -> CameraInfo:
    """The message Gazebo sends with every frame of the camera."""
    info = CameraInfo()
    stamp(info.header.stamp, t)
    info.width, info.height = WIDTH, HEIGHT
    info.intrinsics.k.extend([F, 0, CX, 0, F, CY, 0, 0, 1])
    return info


def clock(t: float) -> Clock:
    """Gazebo's clock at the time t."""
    message = Clock()
    stamp(message.sim, t)
    return message


def text(data: str) -> StringMsg:
    """A gz.msgs.StringMsg, as the plugin of the person sends on /model/insan/bolum."""
    message = StringMsg()
    message.data = data
    return message


def height(metres: float) -> Double:
    """The height of the person, as the plugin of the person tells it on /model/insan/boy."""
    message = Double()
    message.data = metres
    return message


def image(t: float, width: int = 8, height: int = 4, pixel_format: int = 3) -> Image:
    """A small picture of the camera at the time t (pixel_format 3 = RGB_INT8), with a known pattern."""
    message = Image()
    stamp(message.header.stamp, t)
    message.width, message.height, message.pixel_format_type = width, height, pixel_format
    message.data = bytes((7 * u + 13 * v + 50 * c) % 256 for v in range(height) for u in range(width) for c in range(3))
    return message


def scenario(
    duration: float,
    hip: Callable[[float], tuple[float, float, float]],
    rtf: float = 1.0,
    world: str = sim_ortak.WORLD,
    drone_name: str = sim_ortak.DRONE,
    person_height: float | None = sim_ortak.MESH_HEIGHT,
) -> list[Event]:
    """The messages of a simulation that runs for `duration` seconds of its own time, as Gazebo sends them:
    the clock after every physics step (4 ms), the poses 50 times a second, a frame of the camera 30 times a
    second, the height of the person once a second of real time. hip(t): where the person is. rtf: how fast the
    simulation runs compared with real time. person_height: the height the plugin of the person tells (None: it
    tells none, as an older plugin); by default the person of the files, whose hip is at sim_ortak.HIP_HEIGHT. The
    world opens at the start (OPENS for its topics) and is still open after the last message."""
    camera = sim_ortak.camera_topic(world, drone_name, "camera_info")
    events: list[Event] = [(0.0, topic, OPENS) for topic in world_topics(world, drone_name)]
    frame = -1
    told = -1
    for step in range(round(duration / 0.004) + 1):
        t = step * 0.004
        real = t / rtf
        if person_height is not None and int(real) != told:
            told = int(real)
            events.append((real, sim_ortak.person_topic("boy"), height(person_height)))
        events.append((real, sim_ortak.clock_topic(world), clock(t)))
        if step % 5 == 0:
            events.append((real, sim_ortak.pose_topic(world), poses(t, hip(t), drone_name=drone_name)))
        if int(t * 30) != frame:
            frame = int(t * 30)
            events.append((real, camera, camera_info(t)))
    return events


def world_topics(world: str = sim_ortak.WORLD, drone_name: str = sim_ortak.DRONE) -> list[str]:
    """The topics of the scenario that Gazebo publishes while the world runs."""
    return [
        sim_ortak.clock_topic(world),
        sim_ortak.pose_topic(world),
        sim_ortak.camera_topic(world, drone_name, "camera_info"),
    ]


def closed(at: float, world: str = sim_ortak.WORLD, drone_name: str = sim_ortak.DRONE) -> list[Event]:
    """The world closes at the real time `at` [s]: Gazebo stops publishing its topics."""
    return [(at, topic, CLOSES) for topic in world_topics(world, drone_name)]


class FakePublisher:
    """Takes the place of the Publisher that Node.advertise() gives: keeps every message the script publishes."""

    def __init__(self, topic: str, message_type: type) -> None:
        self.topic, self.message_type = topic, message_type
        self.messages: list = []

    def publish(self, message: object) -> bool:
        """Keeps a copy of the message (as gz-transport, which sends it at once): the script may change its own."""
        assert isinstance(message, self.message_type)
        copy = self.message_type()
        copy.CopyFrom(message)
        self.messages.append(copy)
        return True


class FakeNode:
    """Takes the place of gz.transport13.Node: keeps the callbacks of the script by topic, tells which topics
    the simulation publishes (published: changed by OPENS and CLOSES), and keeps what the script publishes
    (publishers, by topic)."""

    def __init__(self, on_subscribe: Callable[[type, str, Callable], None] | None = None) -> None:
        self.callbacks: dict[str, list[Callable]] = {}
        self.on_subscribe = on_subscribe
        self.published: set[str] = set()
        self.publishers: dict[str, FakePublisher] = {}

    def advertise(self, topic: str, message_type: type) -> FakePublisher:
        """A publisher of the topic, as Node.advertise."""
        assert topic not in self.publishers
        self.publishers[topic] = FakePublisher(topic, message_type)
        return self.publishers[topic]

    def subscribe(self, message_type: type, topic: str, callback: Callable) -> bool:
        """Keeps the callback; the scenario calls it."""
        self.callbacks.setdefault(topic, []).append(callback)
        if self.on_subscribe is not None:
            self.on_subscribe(message_type, topic, callback)
        return True

    def unsubscribe(self, topic: str) -> bool:
        """Forgets the callbacks of the topic, as Node.unsubscribe."""
        return self.callbacks.pop(topic, None) is not None

    def subscribed_topics(self) -> list[str]:
        """The topics the script listens to, as Node.subscribed_topics."""
        return sorted(self.callbacks)

    def topic_info(self, topic: str) -> tuple[list[str], list[str]]:
        """(publishers, subscribers) of the topic, as Node.topic_info: here only who they are."""
        return (["gazebo"] if topic in self.published else []), (["script"] if topic in self.callbacks else [])

    def topic_list(self) -> list[str]:
        """What `gz topic -l` lists: gz-transport 13 lists a topic that is published, and one that is only
        listened to as well."""
        return sorted(self.published | set(self.callbacks))

    def deliver(self, topic: str, message: object) -> None:
        """Hands a message to the callbacks of its topic."""
        for callback in self.callbacks.get(topic, []):
            callback(message)


class FakeLink:
    """Takes the place of the MAVLink connection of pymavlink: PX4 answers at once, and every message the script
    sends is packed by pymavlink itself and kept."""

    def __init__(self, sim: "SahteSim", device: str, source_system: int = 255, source_component: int = 0) -> None:
        self.sim, self.device = sim, device
        self.sent = io.BytesIO()
        self.mav = mavutil.mavlink.MAVLink(self.sent, srcSystem=source_system, srcComponent=source_component)
        self.found_at: float | None = None  # [s] of the virtual clock: when PX4's first heartbeat comes

    def wait_heartbeat(self, timeout: float | None = None) -> object | None:
        """PX4 is found one second after the first call; the simulation goes on meanwhile. As pymavlink: the
        heartbeat, or None if `timeout` seconds went by first."""
        if self.found_at is None:
            self.found_at = self.sim.now + 1.0
        start = self.sim.now
        while self.sim.now < self.found_at - 1e-9:
            if timeout is not None and self.sim.now - start >= timeout - 1e-9:
                return None
            self.sim.sleep(0.01)
        return "HEARTBEAT"

    def recv_match(self, blocking: bool = False) -> None:
        """PX4 sends nothing the scripts need."""
        return None

    def messages(self) -> list:
        """The messages the script sent, read back by the MAVLink parser of pymavlink."""
        return mavutil.mavlink.MAVLink(None).parse_buffer(self.sent.getvalue()) or []


class SahteSim:
    """Runs a script against a scenario (see scenario()). After the last message the script gets a Ctrl+C.
    probes: real times [s] at which what `gz topic -l` lists, and what the script listens to, are noted in `listed`
    and `listening`."""

    def __init__(self, monkeypatch: object, module: object, events: list[Event], probes: Sequence[float] = ()) -> None:
        self.events, self.cursor, self.now = events, 0, 0.0
        self.probes = sorted(probes)
        self.listed: dict[float, list[str]] = {}
        self.listening: dict[float, list[str]] = {}
        self.end = (events[-1][0] if events else 0.0) + 0.01
        self.interrupted = False
        self.node = FakeNode()
        self.links: list[FakeLink] = []
        self.handlers: dict[int, Callable] = {}
        monkeypatch.setattr(module, "Node", lambda: self.node)
        if hasattr(module, "mavutil"):
            monkeypatch.setattr(module.mavutil, "mavlink_connection", self.connect)
        monkeypatch.setattr(sim_ortak, "port_in_use", lambda link: None)  # FakeLink opens no port of this computer
        monkeypatch.setattr(time, "sleep", self.sleep)
        monkeypatch.setattr(time, "monotonic", lambda: 1000.0 + self.now)
        # the handlers the script sets up for SIGINT / SIGTERM are kept here, not given to the test process
        monkeypatch.setattr(signal, "signal", lambda number, handler: self.handlers.__setitem__(number, handler))

    def connect(self, device: str, **options: int) -> FakeLink:
        """What mavutil.mavlink_connection() gives the script."""
        link = FakeLink(self, device, **options)
        self.links.append(link)
        return link

    def sleep(self, seconds: float) -> None:
        """Lets the virtual time go on and hands over the messages that are due; Ctrl+C after the last one."""
        self.now += max(seconds, 1e-4)
        while self.cursor < len(self.events) and self.events[self.cursor][0] <= self.now:
            _, topic, message = self.events[self.cursor]
            self.cursor += 1
            if message is OPENS:
                self.node.published.add(topic)
            elif message is CLOSES:
                self.node.published.discard(topic)
            else:
                self.node.deliver(topic, message)
        while self.probes and self.probes[0] <= self.now:
            at = self.probes.pop(0)
            self.listed[at], self.listening[at] = self.node.topic_list(), self.node.subscribed_topics()
        if self.now >= self.end and not self.interrupted:
            self.interrupted = True
            self.handlers.get(signal.SIGINT, signal.default_int_handler)(signal.SIGINT, None)


# --- A stand-in for PX4's live ULog (the PX4 bridge, px4_kopru.py / ulog_akisi.py) ----------------------------------
# PX4's logger writes the messages of the ULog format; the MAVLink side cuts them into chunks of 249 bytes and tells
# in each where its first message begins (255: none begins in it). The header goes in chunks PX4 waits an
# acknowledgement for (LOGGING_DATA_ACKED), the data in plain ones (LOGGING_DATA).

CHUNK_DATA = 249  # [bytes] the data of one LOGGING_DATA
ULOG_MAGIC = b"ULog\x01\x12\x35"
# The fields of the follow mode's auto_follow_status (msg/AutoFollowStatus.msg of the m15 branch) as the ULog's format
# message would list them: only names and types matter to the bridge; the order here is the msg file's, PX4's would
# differ.
AUTO_FOLLOW_FIELDS = [
    ("uint64_t", "timestamp"), ("uint8_t", "mode_nav_state"), ("bool", "mode_active"), ("uint8_t", "state"),
    ("uint64_t", "los_timestamp"), ("float[3]", "los_frd"), ("float", "los_age"), ("uint32_t", "los_seq"),
    ("bool", "los_target"), ("uint8_t", "check_result"), ("uint32_t", "accept_count"),
    ("uint32_t", "reject_name_count"), ("uint32_t", "reject_nonfinite_count"), ("uint32_t", "reject_norm_count"),
    ("uint32_t", "reject_seq_count"), ("uint32_t", "reject_age_count"), ("uint32_t", "reject_position_count"),
    ("uint32_t", "reject_depression_count"), ("uint32_t", "reject_range_count"), ("uint32_t", "no_target_count"),
    ("float", "latency"), ("float[3]", "los_ned"), ("float", "depression"), ("float", "height_diff"),
    ("float", "range_meas"), ("float[2]", "target_meas_ned"), ("float[2]", "target_est_ned"),
    ("float[2]", "target_vel_ned"), ("bool", "filter_updated"), ("float", "range_est"), ("float", "range_desired"),
    ("float[2]", "vel_cmd_law"), ("float[2]", "vel_cmd"), ("float", "yaw_cmd"), ("bool", "yaw_frozen"),
    ("float", "alt_hold_z"), ("float", "time_since_valid"), ("float", "lost_time"), ("uint8_t", "hold_request_count"),
    ("uint8_t", "mode_request"), ("uint8_t", "battery_warning"), ("bool", "battery_low_remaining_time"),
    ("bool", "gps_lost"), ("bool", "failsafe_defer"),
]  # fmt: skip
# A few of PX4's own topics, only the fields the bridge reads and some around them
PX4_FIELDS = {
    "vehicle_attitude": [("uint64_t", "timestamp"), ("uint64_t", "timestamp_sample"), ("float[4]", "q"),
                         ("float[4]", "delta_q_reset"), ("uint8_t", "quat_reset_counter"), ("uint8_t[7]", "_padding0")],
    "vehicle_angular_velocity": [("uint64_t", "timestamp"), ("uint64_t", "timestamp_sample"), ("float[3]", "xyz"),
                                 ("float[3]", "xyz_derivative")],
    "vehicle_local_position": [("uint64_t", "timestamp"), ("float", "x"), ("float", "y"), ("float", "z"),
                               ("float", "vx"), ("float", "vy"), ("float", "vz"), ("bool", "xy_valid")],
    "trajectory_setpoint": [("uint64_t", "timestamp"), ("float[3]", "position"), ("float[3]", "velocity"),
                            ("float[3]", "acceleration"), ("float", "yaw")],
    "vehicle_status": [("uint64_t", "timestamp"), ("uint8_t", "nav_state"), ("uint8_t", "arming_state"),
                       ("char[10]", "name")],
    "manual_control_setpoint": [("uint64_t", "timestamp"), ("uint64_t", "timestamp_sample"), ("float", "roll"),
                                ("float", "pitch"), ("float", "yaw"), ("float", "throttle"), ("bool", "valid")],
}  # fmt: skip
STRUCT_CODES = {
    "int8_t": "b", "uint8_t": "B", "int16_t": "h", "uint16_t": "H", "int32_t": "i", "uint32_t": "I",
    "int64_t": "q", "uint64_t": "Q", "float": "f", "double": "d", "bool": "?", "char": "s",
}  # fmt: skip


def ulog_message(kind: str, body: bytes) -> bytes:
    """One message of the ULog format: size, type, body."""
    return struct.pack("<HB", len(body), ord(kind)) + body


def ulog_format(name: str, fields: list[tuple[str, str]]) -> bytes:
    return ulog_message("F", f"{name}:{''.join(f'{kind} {field};' for kind, field in fields)}".encode())


def ulog_subscription(msg_id: int, name: str, multi_id: int = 0) -> bytes:
    return ulog_message("A", struct.pack("<BH", multi_id, msg_id) + name.encode())


def ulog_parameter(name: str, value: float) -> bytes:
    """A parameter message: float if value is a float, else int32_t (as PX4 writes them)."""
    kind, code = ("float", "<f") if isinstance(value, float) else ("int32_t", "<i")
    key = f"{kind} {name}".encode()
    return ulog_message("P", bytes([len(key)]) + key + struct.pack(code, value))


def ulog_data(msg_id: int, fields: list[tuple[str, str]], values: dict) -> bytes:
    """A data message of a topic of these fields; a field not in values is 0 (NaN for floats)."""
    body = struct.pack("<H", msg_id)
    for kind, name in fields:
        base, count = kind[:-1].split("[") if kind.endswith("]") else (kind, "1")
        count = int(count)
        code = STRUCT_CODES[base]
        value = values.get(name)
        if base == "char":
            body += struct.pack(f"{count}s", (value or "").encode())
            continue
        default = math.nan if base in ("float", "double") else 0
        items = value if isinstance(value, list | tuple) else [default if value is None else value] * count
        body += struct.pack(f"<{count}{code}", *items)
    return ulog_message("D", body)


class FakeUlog:
    """The bytes of one stream, message by message, and the chunks PX4 would send them in."""

    def __init__(self, start_us: int = 40_000_000) -> None:
        self.start_us = start_us
        self.messages: list[bytes] = []
        self.header_messages = 0  # how many of the messages belong to the header (acked chunks)
        self.ids: dict[str, tuple[int, list[tuple[str, str]]]] = {}

    def topic(self, name: str, fields: list[tuple[str, str]] | None = None) -> "FakeUlog":
        """Adds the format and the subscription of a topic (of AUTO_FOLLOW_FIELDS or PX4_FIELDS)."""
        fields = fields or (AUTO_FOLLOW_FIELDS if name == "auto_follow_status" else PX4_FIELDS[name])
        msg_id = len(self.ids)
        self.ids[name] = (msg_id, fields)
        self.messages += [ulog_format(name, fields), ulog_subscription(msg_id, name)]
        return self

    def header(self, **parameters: float) -> "FakeUlog":
        """Ends the header: the parameters, then the flag-bits-like info message; what comes after is data."""
        self.messages += [ulog_parameter(name, value) for name, value in parameters.items()]
        self.messages.append(ulog_message("I", b"\x0bchar[3] ver" + b"1.0"))
        self.header_messages = len(self.messages)
        return self

    def data(self, name: str, **values: object) -> "FakeUlog":
        msg_id, fields = self.ids[name]
        self.messages.append(ulog_data(msg_id, fields, values))
        return self

    def chunks(self, first_sequence: int = 0) -> list[tuple[bool, int, int, bytes]]:
        """(acked, sequence, first_message_offset, data) of every chunk: the file header and the header messages in
        acked chunks, the rest in plain ones; a chunk holds at most CHUNK_DATA bytes and does not mix the two."""
        file_header = ULOG_MAGIC + b"\x01" + struct.pack("<Q", self.start_us)
        parts = [(True, file_header + b"".join(self.messages[: self.header_messages]), True)]
        parts.append((False, b"".join(self.messages[self.header_messages :]), False))
        out = []
        sequence = first_sequence
        for acked, blob, has_file_header in parts:
            starts, pos = set(), len(file_header) if has_file_header else 0
            for message in self.messages[: self.header_messages] if acked else self.messages[self.header_messages :]:
                starts.add(pos)
                pos += len(message)
            for begin in range(0, len(blob), CHUNK_DATA):
                piece = blob[begin : begin + CHUNK_DATA]
                inside = sorted(s - begin for s in starts if begin <= s < begin + len(piece))
                offset = 0 if (has_file_header and begin == 0) else (inside[0] if inside else 255)
                out.append((acked, sequence & 0xFFFF, offset, piece))
                sequence += 1
        return out


def chunk_frame(mav: object, acked: bool, sequence: int, offset: int, data: bytes, target: int = 245) -> bytes:
    """A chunk as PX4 sends it: a MAVLink 2 frame packed by pymavlink (which cuts the zeros at the end)."""
    padded = list(data.ljust(CHUNK_DATA, b"\0"))
    encode = mav.logging_data_acked_encode if acked else mav.logging_data_encode
    return encode(target, 191, sequence, len(data), offset, padded).pack(mav)
