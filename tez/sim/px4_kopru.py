#!/usr/bin/env python3
"""PX4 köprüsü (sim_px4_kopru): what happens inside PX4, live, for the boxes Takip modu and Dron of the interface
(m20). Only in the simulation. m06 spec requirement 14; the open blocks design, §4.9 and §5.6.

    sim_px4_kopru                 # the PX4 of `make px4_sitl gz_x500_kamera_35_duz_alan` (instance 0)
    sim_px4_kopru --px4 17        # another instance

It is the only one on the extra MAVLink link of the airframe's .post (PX4 listens on 15560 + instance and sends to
24560 + instance). It asks PX4 for its live ULog (MAV_CMD_LOGGING_START) and decodes, as they come, the follow mode's
auto_follow_status (m15; its code is not touched, only read), the drone's attitude, rates, speed and the speed asked
of it, the mode and Follow Target's topics. Ten times a second it sends the boxes' messages to the interface (UDP
5613; the keys of the SİM boxes' messages, sim_ortak.status_entry). From the interface (UDP 5612) it takes the request
for Follow Target to PX4 as DO_SET_MODE (1, 4, 8), and the positions of its on-screen sticks as MANUAL_CONTROL, each as
it comes: PX4 sees an RC over MAVLink, and a lost one when they stop. Its events (the stream started, with the hole it
leaves in PX4's ULog file; stopped, path C ...) go to the terminal and, while sim_kayit records, into the trial's
olaylar.txt.

It also asks PX4 for its mode list (AVAILABLE_MODES) on its own link and puts it into the Dron message
(output.available_modes; m06 Adım 62): PX4 sends the list only when asked, and QGC asks only when it connects, so an
interface opened after QGC had no names for the modes (AUTO FOLLOW was "Dış mod 1").

The four conditions of the stream: (1) LOGGING_STOP, its ACCEPTED, then LOGGING_START; every acked chunk acknowledged at
once; LOGGING_STOP at the end. (2) The stream asked for as soon as PX4 talks (before take-off), again after 5 s of
silence, after a failed try only 10, 20, 40 s later; every start an event. (3) The socket read by the bridge itself,
the chunks by struct (ulog_akisi.py). (4) Two failed tries in a row: path C, px4-listener's one-message call five
times a second, "no live stream". Times are PX4's (in SITL the sim clock): a paused or slow simulation asks nothing
again; the logger's own waits count on that clock too.

Stop it with Ctrl+C (it sends LOGGING_STOP first).
"""

import argparse
import collections
import json
import math
import os
import re
import select
import signal
import socket
import sys
import threading
import time
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any, NamedTuple

import yaml

os.environ["MAVLINK20"] = "1"  # LOGGING_DATA exists only in MAVLink 2; pymavlink reads this when it is imported
from pymavlink import mavutil  # noqa: E402

import deneme_klasoru as dk  # noqa: E402
import ulog_akisi  # noqa: E402
from sim_ortak import (  # noqa: E402
    DRONE,
    Px4Gone,
    RateCounter,
    Window,
    add_px4_gone_argument,
    add_sim_arguments,
    apply,
    link_of,
    pose_topic,
    position_of,
    px4_watch,
    quantile,
    rotation_of,
    seconds,
    status_entry,
    status_text,
)

SIM = Path(__file__).resolve().parent
CATALOGUE = SIM / "bloklar"
PROGRAM = "sim_px4_kopru"
NAME = "px4_kopru.py"
PX4_PORT = 15560  # + instance: where PX4 listens on the link of the .post (none of PX4's own ports)
BRIDGE_PORT = 24560  # + instance: where PX4 sends it, where the bridge listens
INTERFACE = ("127.0.0.1", 5613)  # where the messages of the boxes go (m20 spec: "öneri UDP 5613")
REQUEST_PORT = 5612  # where the bridge takes requests (Vision: 5610 state, 5611 settings; sim_kayit 5614)
SYSTEM = 245  # the bridge's MAVLink system id (free); component: onboard computer, as the sim's other scripts
COMPONENT = mavutil.mavlink.MAV_COMP_ID_ONBOARD_COMPUTER
EVENT_SOURCE = dk.BRIDGE  # kaynak of its lines in olaylar.txt

MESSAGE_PERIOD = 0.1  # [s of real time] between two messages of a box
METRICS_PERIOD = 0.5  # [s of real time] the metrics are counted again
WINDOW_S = 30.0  # [s of sim time] the metrics count (as the SİM boxes)
MESSAGE_LIMIT = 8192  # [bytes] a message is at most this long (UDP, as the Vision chain's state; the gz topic's 2048)
SERIES_MAX = 50  # samples of auto_follow_status a message carries at most (5 at 50 Hz and 10 messages a second)
LINE_PERIOD = 5.0  # [s of real time] between two lines in the terminal
TICK_PERIOD = 0.02  # [s of real time] the main loop lets time pass (tick) at most this often, however many datagrams

# The conditions of the stream, in PX4's seconds (the sim clock) unless said
SILENCE_S = 5.0  # no chunk this long while PX4 talks: the logger was started again, ask again
STOP_WAIT_S = 5.0  # for LOGGING_STOP's ACCEPTED; then LOGGING_START anyway
START_WAIT_S = 10.0  # for the first data chunk after LOGGING_START (its header takes ~1.7 s)
BACKOFF_S = (10.0, 20.0, 40.0)  # before the next try after a failed one (then 40 s again)
FAILS_TO_C = 2  # failed tries in a row before path C
PX4_QUIET_S = 3.0  # [s of real time] nothing at all from PX4: the simulation is paused or PX4 is gone
CLOSE_WAIT_S = 1.0  # [s of real time] for LOGGING_STOP's answer when the bridge ends
REQUEST_TEXT = 100  # [characters] of each text of a request are told back
REQUEST_WAIT_S = 3.0  # [s of real time] for PX4's answer to a request of the interface
LISTENER_PERIOD = 0.2  # [s of real time] between two px4-listener calls of path C (4.7 a second)
FRESH_S = 1.0  # [s of sim time] a value this near to PX4's clock is fresh: shown, and used before the one of MAVLink

# PX4's mode list (Adım 62), in seconds of real time: PX4 answers at once, also while the simulation is slow
MONITOR_INTERVAL_US = 1_000_000  # AVAILABLE_MODES_MONITOR on the bridge's link: once a second (a 4-byte message)
MODES_WAIT_S = 3.0  # for the whole list after asking; then asked again
MODES_DENIED_S = 30.0  # PX4 denied the request (a PX4 without the list): asked again this much later
MODES_NAME_WAIT_S = 1.0  # a selectable external mode came without its name: asked again this much later ...
MODES_NAME_TRIES = 2  # ... at most this many times for one list

LOGGING_START = mavutil.mavlink.MAV_CMD_LOGGING_START
LOGGING_STOP = mavutil.mavlink.MAV_CMD_LOGGING_STOP
DO_SET_MODE = mavutil.mavlink.MAV_CMD_DO_SET_MODE
REQUEST_MESSAGE = mavutil.mavlink.MAV_CMD_REQUEST_MESSAGE
SET_MESSAGE_INTERVAL = mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL
AVAILABLE_MODES = mavutil.mavlink.MAVLINK_MSG_ID_AVAILABLE_MODES  # its stream also sends AVAILABLE_MODES_MONITOR
NOT_SELECTABLE = mavutil.mavlink.MAV_MODE_PROPERTY_NOT_USER_SELECTABLE
ACCEPTED, IN_PROGRESS = 0, 5
RESULTS = {0: "ACCEPTED", 1: "TEMPORARILY_REJECTED", 2: "DENIED", 3: "UNSUPPORTED", 4: "FAILED", 5: "IN_PROGRESS",
           6: "CANCELLED"}  # fmt: skip

# The topics the bridge decodes, and of each the fields it needs (None: all, for the cards)
TOPICS: dict[str, set[str] | None] = {
    "auto_follow_status": None,
    "vehicle_attitude": {"timestamp", "q"},
    "vehicle_angular_velocity": {"timestamp", "xyz"},
    "vehicle_local_position": {"timestamp", "vx", "vy", "vz"},
    "trajectory_setpoint": {"timestamp", "velocity"},
    "vehicle_status": {"timestamp", "nav_state", "arming_state"},
    "manual_control_setpoint": {"timestamp", "valid", "roll", "pitch", "yaw", "throttle"},  # the RC PX4 listens to
    "follow_target": None,
    "follow_target_estimator": None,
    "follow_target_status": None,
}
# PX4 logs these faster than the cards need (with SDLOG_PROFILE's estimator replay vehicle_attitude 250 a second):
# one sample every 20 ms is decoded, the rate of the default logging profile (the measurements were made with it). The
# follow mode's topic (50 a second) is decoded whole.
INTERVALS = {"vehicle_attitude": 0.02, "vehicle_angular_velocity": 0.02, "vehicle_local_position": 0.02}
FOLLOW_TARGET_TOPICS = {"follow_target": "target", "follow_target_estimator": "estimator",
                        "follow_target_status": "status"}  # fmt: skip

# The follow mode's auto_follow_status (msg/AutoFollowStatus.msg of the m15 branch) split into the four steps of the
# mode and its state machine, by the names of its fields (design §4.9; the card shows them as they are). A field
# that is not here goes to "other". test_px4_kopru.py checks the table against the msg file when it is there.
STEPS: dict[str, tuple[str, ...]] = {
    "check": ("los_timestamp", "los_frd", "los_age", "los_seq", "los_target", "check_result", "accept_count",
              "reject_name_count", "reject_nonfinite_count", "reject_norm_count", "reject_seq_count",
              "reject_age_count", "reject_position_count", "reject_depression_count", "reject_range_count",
              "no_target_count", "latency"),
    "geometry": ("los_ned", "depression", "height_diff", "range_meas", "target_meas_ned"),
    "filter": ("target_est_ned", "target_vel_ned", "filter_updated"),
    "guidance": ("range_est", "range_desired", "vel_cmd_law", "vel_cmd", "yaw_cmd", "yaw_frozen", "alt_hold_z"),
    "state_machine": ("mode_nav_state", "mode_active", "state", "time_since_valid", "lost_time",
                      "hold_request_count", "mode_request", "battery_warning", "battery_low_remaining_time",
                      "gps_lost", "failsafe_defer"),
}  # fmt: skip
STATE_NAMES = ("STATE_PASIF", "STATE_TAKIP", "STATE_KAYIP_BEKLE", "STATE_HOLD_ISTENDI")  # the constants of his msg
CHECK_NAMES = ("CHECK_OK", "CHECK_NAME", "CHECK_NONFINITE", "CHECK_NORM", "CHECK_SEQ", "CHECK_AGE", "CHECK_NO_TARGET",
               "CHECK_POSITION", "CHECK_DEPRESSION", "CHECK_RANGE")  # fmt: skip
STICKS = ("roll", "pitch", "yaw", "throttle")  # manual_control_setpoint's names; each -1 ... 1, 0 = centre
TAKIP, KAYIP_BEKLE = 1, 2
EXTERNAL_FIRST = 23  # nav_state of the first external mode (AUTO FOLLOW registers first)
FOLLOW_TARGET, HOLD = 19, 4  # nav_states (dk.NAV_STATES)
ARMED = 2  # vehicle_status.arming_state
HALF = 0.5  # share of the person in the picture that counts as "in view" (ozet.HALF, sim_yon_paylas)
MATCH_S = 0.1  # [s] a value of another topic is used for an instant if it is this near to it
POSES_PER_S = 10  # Gazebo's pose/info (every link of the world) taken this often: at its own ~51 a second (78
# poses each) the Python callback cost ~2.4 % of a core (29.11); the range error needs one pose MATCH_S near each
# sample of the follow mode's topic

# PX4's custom mode in a HEARTBEAT (main, sub) -> nav_state (px4_custom_mode.h), for path C (no vehicle_status)
HEARTBEAT_MODES = {
    (1, 0): 0, (2, 0): 1, (3, 0): 2, (3, 1): 21, (3, 2): 6, (4, 1): 4, (4, 2): 17, (4, 3): 4, (4, 4): 3,
    (4, 5): 5, (4, 6): 18, (4, 8): 19, (4, 9): 20, (4, 10): 22, (5, 0): 10, (6, 0): 14, (7, 0): 15,
    **{(4, 11 + i): EXTERNAL_FIRST + i for i in range(8)},
}  # fmt: skip


# --- Small helpers --------------------------------------------------------------------------------------------------


def compact(value: object, digits: int = 4) -> object:
    """A value for the message: floats rounded (None if not finite), lists element by element."""
    if isinstance(value, float):
        return round(value, digits) if math.isfinite(value) else None
    if isinstance(value, list | tuple):
        return [compact(item, digits) for item in value]
    return value


def tilt_of_quaternion(q: list[float]) -> float:
    """[°] between the body's z axis and the vertical (from the q of vehicle_attitude, w x y z)."""
    return math.degrees(math.acos(max(-1.0, min(1.0, 1.0 - 2.0 * (q[1] * q[1] + q[2] * q[2])))))


def tilt_of_angles(roll: float, pitch: float) -> float:
    """[°] the same angle from the roll and pitch of MAVLink's ATTITUDE."""
    return math.degrees(math.acos(max(-1.0, min(1.0, math.cos(roll) * math.cos(pitch)))))


def fresh(age: float) -> bool:
    """A value of PX4 whose time is age [s] before PX4's clock is fresh: at most FRESH_S older, and at most FRESH_S
    newer (a sample of the stream may be newer than the last ATTITUDE, which comes ten times a second; one from much
    later is of another PX4 than the one whose clock this is)."""
    return abs(age) <= FRESH_S


def af_los_comes(values: dict[str, object]) -> bool:
    """The follow mode's status (published every cycle, in any mode) tells of an AF_LOS that arrived at most FRESH_S
    before it: los_timestamp 0 is none ever (shadow mode, Hold), an older one the last of a chain that stopped (the live
    sim of 13.12). Without the field, or without the times, its los_* values are kept."""
    arrived, stamp = values.get("los_timestamp"), values.get("timestamp")
    if not isinstance(arrived, int | float) or not isinstance(stamp, int | float):
        return True
    return arrived > 0 and fresh((stamp - arrived) * 1e-6)


def speed(v: list[float] | None) -> float:
    """Horizontal speed [m/s] of a NED velocity; NaN without one."""
    return math.hypot(v[0], v[1]) if v is not None else math.nan


def nearest(items: list[tuple[float, Any]], t: float) -> Any:
    """The value of the item whose time is nearest to t, if it is MATCH_S near; None otherwise (items in time
    order)."""
    if not items:
        return None
    low, high = 0, len(items)
    while low < high:
        mid = (low + high) // 2
        if items[mid][0] < t:
            low = mid + 1
        else:
            high = mid
    best = min((i for i in (low - 1, low) if 0 <= i < len(items)), key=lambda i: abs(items[i][0] - t))
    return items[best][1] if abs(items[best][0] - t) <= MATCH_S else None


class CardParameters(NamedTuple):
    """The PX4 parameters an option of a card shows (tez/sim/bloklar/<slot>.yaml): those its params names, in the
    file's order, then every other one whose name begins with its param_prefix, by name (the follow mode's AF_*: a new
    one is shown without a line in the catalogue)."""

    names: tuple[str, ...] = ()
    prefix: str = ""

    def of(self, known: Iterable[str]) -> list[str]:
        """The names of these that PX4 has (known: the names of its parameters), in the card's order."""
        there = set(known)
        named = [name for name in self.names if name in there]
        rest = sorted(name for name in there if self.prefix and name.startswith(self.prefix) and name not in self.names)
        return named + rest


def card_parameters(folder: Path = CATALOGUE) -> dict[str, dict[str, CardParameters]]:
    """slot -> option -> the PX4 parameters its card shows (params and param_prefix of tez/sim/bloklar/<slot>.yaml)."""
    out: dict[str, dict[str, CardParameters]] = {}
    for slot in ("takip_modu", "dron"):
        try:
            card = yaml.safe_load((folder / f"{slot}.yaml").read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError):
            card = {}
        out[slot] = {
            o["option"]: CardParameters(tuple(o.get("params") or {}), str(o.get("param_prefix") or ""))
            for o in card.get("options") or []
            if "option" in o
        }
    return out


def parse_listener(text: str) -> dict[str, object] | None:
    """The values px4-listener prints of one message ("    los_frd: [0.83500, -0.00800, 0.54600]",
    "    timestamp: 73940000 (0.016000 seconds ago)", "    mode_active: True"); None if it printed none."""
    values: dict[str, object] = {}
    for line in text.splitlines():
        match = re.match(r"^\s+([A-Za-z_]\w*): (.+)$", line)
        if not match:
            continue
        name, raw = match.group(1), match.group(2).strip()
        if raw.startswith("["):
            values[name] = [number(item) for item in raw.strip("[]").split(",") if item.strip()]
        elif raw in ("True", "False"):
            values[name] = raw == "True"
        else:
            values[name] = number(raw.split()[0])
    return values or None


def number(text: str) -> int | float:
    text = text.strip()
    try:
        return int(text)
    except ValueError:
        try:
            return float(text)
        except ValueError:
            return math.nan


# --- conditions 1, 2 and 4: when to ask for the stream -------------------------------------------------------------


class StreamControl:
    """When the bridge asks PX4 for the stream, and when it gives up for path C. Times are PX4's [s]. The bridge
    calls tick() often, passes on the answers and the chunks, and does what the methods return ("stop": send
    LOGGING_STOP, "start": begin a new stream and send LOGGING_START). Its events: (t, olay, not)."""

    WAIT, STOPPING, STARTING, STREAMING, BACKING_OFF = "bekliyor", "durduruyor", "başlatıyor", "akıyor", "bekleme"

    def __init__(self) -> None:
        self.phase = self.WAIT
        self.since = 0.0  # PX4 time the phase began
        self.fails = 0  # failed tries in a row
        self.fallback = False  # path C
        self.next_try = 0.0
        self.last_chunk = 0.0
        self.reason: str | None = None  # why the last try failed
        self.tries = 0
        self.events: list[tuple[float, str, str]] = []

    def tick(self, t: float | None, alive: bool) -> list[str]:
        if t is None or not alive:
            return []
        if self.phase == self.WAIT:
            return self.begin(t)
        if self.phase == self.STOPPING and t - self.since > STOP_WAIT_S:
            return self.start(t)  # no answer to LOGGING_STOP (is the logger running?): try anyway
        if self.phase == self.STARTING and t - self.since > START_WAIT_S:
            return self.fail(t, f"LOGGING_START'tan sonra {START_WAIT_S:g} sn veri gelmedi")
        if self.phase == self.STREAMING and t - self.last_chunk > SILENCE_S:
            self.events.append((t, "ULog akışı kesildi", f"{t - self.last_chunk:.1f} sn parça yok; yeniden isteniyor"))
            return self.begin(t)
        if self.phase == self.BACKING_OFF and t >= self.next_try:
            return self.begin(t)
        return []

    def begin(self, t: float) -> list[str]:
        self.phase, self.since = self.STOPPING, t
        self.tries += 1
        return ["stop"]

    def start(self, t: float) -> list[str]:
        self.phase, self.since = self.STARTING, t
        return ["start"]

    def command_ack(self, command: int, result: int, t: float) -> list[str]:
        if command == LOGGING_STOP and self.phase == self.STOPPING and result == ACCEPTED:
            return self.start(t)
        if command == LOGGING_START and self.phase == self.STARTING and result != ACCEPTED:
            return self.fail(t, f"LOGGING_START: {RESULTS.get(result, result)}")
        return []

    def chunk(self, acked: bool, t: float) -> bool:
        """A chunk of the new stream; True when its first data chunk makes the stream run (its header is done)."""
        if self.phase == self.STREAMING:
            self.last_chunk = t
        elif self.phase == self.STARTING and not acked:
            self.phase, self.last_chunk, self.fails, self.reason = self.STREAMING, t, 0, None
            if self.fallback:
                self.fallback = False
                self.events.append((t, "canlı ULog akışı yeniden var", "px4-listener durdu"))
            return True
        return False

    def fail(self, t: float, why: str) -> list[str]:
        self.fails += 1
        self.reason = why
        wait = BACKOFF_S[min(self.fails, len(BACKOFF_S)) - 1]
        self.next_try = t + wait
        self.phase, self.since = self.BACKING_OFF, t
        self.events.append((t, "ULog akışı istenemedi", f"{why}; {wait:g} sn sonra yeniden"))
        if self.fails >= FAILS_TO_C and not self.fallback:
            self.fallback = True
            self.events.append(
                (
                    t,
                    "canlı ULog akışı yok: yedek yola (px4-listener) geçildi",
                    "px4-listener auto_follow_status, saniyede ~5",
                )
            )
        return []

    def restart(self) -> None:
        """PX4 started again (its clock went back): from the beginning, path C kept until a stream runs."""
        fallback = self.fallback
        self.__init__()
        self.fallback = fallback

    def close(self, t: float) -> list[str]:
        if self.phase in (self.STOPPING, self.STARTING, self.STREAMING):
            self.events.append((t, dk.BRIDGE_STOPPED, "LOGGING_STOP; PX4'ün ULog dosyasında ~0,2 sn delik"))
            self.phase = self.WAIT
            return ["stop"]
        return []


# --- What the bridge knows of PX4, and the messages of the two boxes ------------------------------------------------


class Live:
    """The last values and the windows of the last WINDOW_S sim seconds, from the stream (or path C and the MAVLink
    messages of the link) and from the ground truth of the simulation; the messages of the boxes. Thread safe: the
    stream and the requests come in the main thread, Gazebo's messages and path C in threads of their own."""

    def __init__(self, parameters_of_cards: dict[str, dict[str, CardParameters]]) -> None:
        self.lock = threading.Lock()
        self.cards = parameters_of_cards
        self.forget()

    def forget(self) -> None:
        """Everything known of the PX4 (and of its simulation): at the start, and when PX4 started again, so that
        nothing of the old one is shown as the new one's. In place: Gazebo's threads hold this object."""
        with self.lock:
            self.latest: dict[str, tuple[float, dict[str, object]]] = {}  # topic -> (t, values)
            self.parameters: dict[str, float] = {}
            # Two clocks write into the windows of PX4 (the samples of the stream and MAVLink's time_boot_ms, a few
            # hundred ms ahead): an earlier time is put in its place, the windows are forgotten only here
            self.follow = Window(WINDOW_S, in_order=True)  # (t, (state, mode_active, hold_request_count, range_est))
            self.tilt = Window(WINDOW_S, in_order=True)  # (t, tilt [°])
            self.rate = Window(WINDOW_S, in_order=True)  # (t, |angular velocity| [°/s])
            self.velocity = Window(WINDOW_S, in_order=True)  # (t, [vx, vy]) measured
            self.setpoint = Window(WINDOW_S, in_order=True)  # (t, [vx, vy]) asked (trajectory_setpoint)
            self.modes = Window(WINDOW_S, in_order=True)  # (t, nav_state)
            self.in_view = Window(WINDOW_S)  # (t, visible share) ground truth, every frame
            self.distance = Window(WINDOW_S)  # (t, horizontal distance drone - person [m]) ground truth
            self.series: list[tuple[float, float, float, int]] = []  # since the last message: t, speed, tilt, state
            self.source: str | None = None  # "ulog_akisi" | "px4_listener"
            self.nav_state: int | None = None
            self.armed: bool | None = None
            self.mode_at: float = -math.inf  # sim time of the last vehicle_status of the stream
            self.motion_at: float = -math.inf  # ... of the last vehicle_attitude of the stream
            self.velocity_at: float = -math.inf
            self.last_tilt = math.nan
            self.last_rate = math.nan
            self.last_velocity: list[float] | None = None
            self.follow_rate, self.drone_rate = RateCounter(), RateCounter()
            self.truth_wall = -math.inf  # real time of the last message of the ground truth
            self.metrics: dict[str, dict[str, object]] = {"takip_modu": {}, "dron": {}}
            self.truth_counted = False  # the ground truth was there when the metrics were counted
            self.last_request: dict[str, object] | None = None
            self.available_modes: dict[str, object] | None = None  # PX4's mode list (ModeList), for the Dron message

    # -- what comes in

    def sample(self, topic: str, values: dict[str, object], source: str, wall: float) -> float | None:
        """A sample of a topic; its time [s] (PX4's clock) if it has one."""
        stamp = values.get("timestamp")
        t = stamp * 1e-6 if isinstance(stamp, int) and stamp > 0 else None
        with self.lock:
            if t is None:
                return None
            self.latest[topic] = (t, values)
            if topic == "auto_follow_status":
                self.source = source
                cmd = values.get("vel_cmd")
                asked = speed(cmd) if isinstance(cmd, list) else math.nan
                state = int(values.get("state") or 0)
                self.follow.add(t, (state, bool(values.get("mode_active")), int(values.get("hold_request_count") or 0),
                                    float(values.get("range_est", math.nan))))  # fmt: skip
                self.series.append((t, asked, self.last_tilt, state))
                del self.series[:-SERIES_MAX]
                self.follow_rate.tick(wall)
            elif topic == "vehicle_attitude":
                self.last_tilt = tilt_of_quaternion(values["q"])
                self.tilt.add(t, self.last_tilt)
                self.motion_at = t
            elif topic == "vehicle_angular_velocity":
                self.last_rate = math.degrees(math.sqrt(sum(x * x for x in values["xyz"])))
                self.rate.add(t, self.last_rate)
            elif topic == "vehicle_local_position":
                self.last_velocity = [values["vx"], values["vy"], values["vz"]]
                self.velocity.add(t, self.last_velocity[:2])
                self.velocity_at = t
                self.drone_rate.tick(wall)
            elif topic == "trajectory_setpoint":
                self.setpoint.add(t, list(values["velocity"])[:2])
            elif topic == "vehicle_status":
                self.nav_state, self.armed = int(values["nav_state"]), values["arming_state"] == ARMED
                self.modes.add(t, self.nav_state)
                self.mode_at = t
        return t

    def heartbeat(self, nav_state: int | None, armed: bool, t: float | None) -> None:
        """The mode of PX4's HEARTBEAT: used while the stream tells none (path C, or before it runs)."""
        with self.lock:
            if t is not None and not fresh(t - self.mode_at) and nav_state is not None:
                self.nav_state, self.armed = nav_state, armed
                self.modes.add(t, nav_state)

    def attitude(self, t: float, roll: float, pitch: float, rates: tuple[float, float, float]) -> None:
        """MAVLink's ATTITUDE (10 a second on the link): the tilt and the rate while the stream tells none."""
        with self.lock:
            if not fresh(t - self.motion_at):
                self.last_tilt = tilt_of_angles(roll, pitch)
                self.last_rate = math.degrees(math.sqrt(sum(r * r for r in rates)))
                self.tilt.add(t, self.last_tilt)
                self.rate.add(t, self.last_rate)

    def position(self, t: float, velocity: list[float], wall: float) -> None:
        """GLOBAL_POSITION_INT's velocity [m/s, NED] while the stream tells none."""
        with self.lock:
            if not fresh(t - self.velocity_at):
                self.last_velocity = velocity
                self.velocity.add(t, velocity[:2])
                self.drone_rate.tick(wall)

    def truth_in_view(self, t: float, visible: float, wall: float) -> None:
        with self.lock:
            self.in_view.add(t, visible)
            self.truth_wall = wall

    def truth_distance(self, t: float, distance: float) -> None:
        with self.lock:
            self.distance.add(t, distance)

    # -- the metrics (the names of tez/sim/bloklar/takip_modu.yaml and dron.yaml)

    def follow_nav_state(self) -> int:
        """The nav_state of AUTO FOLLOW: what the follow mode says it got, else the first external one."""
        af = self.latest.get("auto_follow_status")
        told = int(af[1].get("mode_nav_state") or 0) if af else 0
        return told or EXTERNAL_FIRST

    def count_metrics(self, wall: float) -> None:
        with self.lock:
            follow, tilt, rate = list(self.follow.items), self.tilt.values(), self.rate.values()
            velocity, setpoint = list(self.velocity.items), list(self.setpoint.items)
            modes, in_view, distance = list(self.modes.items), list(self.in_view.items), list(self.distance.items)
            truth = wall - self.truth_wall <= 2.0
            af_nav = self.follow_nav_state()
        states = [item[1][0] for item in follow]
        times = [item[0] for item in follow]
        waits, start = [], None
        for t, state in zip(times, states, strict=True):
            if state == KAYIP_BEKLE and start is None:
                start = t
            elif state != KAYIP_BEKLE and start is not None:
                waits.append(t - start)
                start = None
        if start is not None:
            waits.append(times[-1] - start + 0.02)
        holds = [item[1][2] for item in follow]
        errors = []
        for t, (state, _, _, range_est) in follow:
            d = nearest(distance, t) if state == TAKIP and math.isfinite(range_est) else None
            if d is not None:
                errors.append(range_est - d)
        following = (af_nav, FOLLOW_TARGET)
        seen = [v for (_, v), nav_state in zip(in_view, modes_at(modes, [t for t, _ in in_view]), strict=True)
                if nav_state in following]  # fmt: skip
        self.metrics["takip_modu"] = {
            "in_view_share": round(100.0 * sum(v >= HALF for v in seen) / len(seen), 1) if seen and truth else None,
            "lost_count": sum(1 for a, b in zip(states, states[1:], strict=False) if a == TAKIP and b == KAYIP_BEKLE),
            "lost_max_s": round(max(waits), 2) if waits else 0.0,
            "range_err_m": compact(quantile(errors, 50), 2) if errors else None,
            "tilt_max_deg": compact(max(tilt), 1) if tilt else None,
            "rate_max_dps": compact(max(rate), 0) if rate else None,
            "hold_count": sum(max(0, b - a) for a, b in zip(holds, holds[1:], strict=False)),
        }
        gaps = []
        for t, asked in setpoint:
            measured = nearest(velocity, t)
            if measured is not None and all(math.isfinite(x) for x in (*asked, *measured)):
                gaps.append(math.hypot(asked[0] - measured[0], asked[1] - measured[1]))
        self.metrics["dron"] = {
            "vel_err_median": compact(quantile(gaps, 50), 2) if gaps else None,
            "tilt_max_deg": compact(max(tilt), 1) if tilt else None,
        }
        self.truth_counted = truth and bool(in_view or distance)

    # -- the messages

    def option(self) -> str:
        """The option of the box Takip modu that runs: the mode as the catalogue names it."""
        if self.nav_state is None:
            return "yok"
        if self.nav_state == self.follow_nav_state():
            return "auto_follow"
        return {FOLLOW_TARGET: "follow_target", HOLD: "hold"}.get(self.nav_state, "yok")

    def mode(self) -> dict[str, object]:
        return {
            "source": self.source,
            "mode": dk.NAV_STATES.get(self.nav_state, f"nav_state {self.nav_state}") if self.nav_state is not None
            else None,
            "nav_state": self.nav_state,
            "armed": self.armed,
        }  # fmt: skip

    def settings(self, slot: str, option: str) -> dict[str, object]:
        """The values of the PX4 parameters the option's card shows, in its order (CardParameters)."""
        names = self.cards.get(slot, {}).get(option, CardParameters()).of(self.parameters)
        return {name: compact(self.parameters[name]) for name in names}

    def fresh_sample(self, topic: str, t_sim: float | None) -> dict[str, object] | None:
        """The values of the last sample of a topic if it is fresh at PX4's clock t_sim (FRESH_S), else None: a
        value that no longer comes is not shown as if it were now (lock held)."""
        last = self.latest.get(topic)
        return last[1] if last is not None and t_sim is not None and fresh(t_sim - last[0]) else None

    def follow_entry(self, t_sim: float | None, wall: float, status: str, reason: str | None) -> dict[str, object]:
        with self.lock:
            af = self.latest.get("auto_follow_status")
            values = self.fresh_sample("auto_follow_status", t_sim)
            option = self.option()
            output: dict[str, object] = self.mode()
            output["auto_follow"] = steps_of(values) if values else None
            # Follow Target's estimator starts and stops with its mode, its last sample says "valid": only
            # what is fresh; none of them, null
            topics = {key: self.fresh_sample(topic, t_sim) for topic, key in FOLLOW_TARGET_TOPICS.items()}
            output["follow_target"] = {key: compact(v) for key, v in topics.items() if v is not None} or None
            series = self.series
            self.series = []
            output["series"] = {
                "t": [round(s[0], 3) for s in series],
                "speed_cmd": [compact(s[1], 2) for s in series],
                "tilt_deg": [compact(s[2], 1) for s in series],
                "state": [s[3] for s in series],
            }
            output["last_request"] = self.last_request
            metrics = dict(self.metrics["takip_modu"])
            truth = self.truth_counted
            hz = self.follow_rate.per_second(wall) if af else None
            settings = self.settings("takip_modu", option)
        given = None
        if values and af_los_comes(values):  # the follow mode's los_* without an AF_LOS that comes are not an input
            given = {"los_seq": values.get("los_seq"), "los_age": compact(values.get("los_age"), 1),
                     "los_target": values.get("los_target")}  # fmt: skip
        return status_entry(PROGRAM, t_sim, "takip_modu", option, NAME, status, reason=reason, hz=hz, input=given,
                            output=output, ayarlar=settings, metrikler=metrics, gercek=truth)  # fmt: skip

    def drone_entry(self, t_sim: float | None, wall: float, status: str, reason: str | None) -> dict[str, object]:
        with self.lock:
            # an old one is not shown as if it were still asked (no mode publishes one, or the stream lost it)
            sp = self.fresh_sample("trajectory_setpoint", t_sim)
            asked = list(sp["velocity"]) if sp is not None else None
            output = self.mode()
            sticks = self.fresh_sample("manual_control_setpoint", t_sim)
            output.update({
                "vel": compact(self.last_velocity, 3),
                "speed_sp": compact(speed(asked), 2),
                "speed": compact(speed(self.last_velocity), 2),
                "tilt_deg": compact(self.last_tilt, 1),
                "rate_dps": compact(self.last_rate, 1),
                "available_modes": self.available_modes,
                "manual_control": None if sticks is None else
                {"valid": bool(sticks["valid"])} | {name: compact(sticks[name], 2) for name in STICKS},
            })  # fmt: skip
            metrics = dict(self.metrics["dron"])
            hz = self.drone_rate.per_second(wall)
            settings = self.settings("dron", "px4")
        return status_entry(PROGRAM, t_sim, "dron", "px4", NAME, status, reason=reason, hz=hz,
                            input={"vel_sp": compact(asked, 3)}, output=output, ayarlar=settings, metrikler=metrics,
                            gercek=False)  # fmt: skip


def modes_at(modes: list[tuple[float, int]], times: list[float]) -> list[int | None]:
    """The nav_state at each of the sim times (in order): the last one told at or before it, None before the first."""
    out, i, found = [], 0, None
    for t in times:
        while i < len(modes) and modes[i][0] <= t:
            found = modes[i][1]
            i += 1
        out.append(found)
    return out


def steps_of(values: dict[str, object]) -> dict[str, object]:
    """auto_follow_status split into the follow mode's steps (STEPS), with the names of the state and of the check."""
    out: dict[str, object] = {}
    state, check = values.get("state"), values.get("check_result")
    out["state_name"] = STATE_NAMES[state] if isinstance(state, int) and 0 <= state < len(STATE_NAMES) else None
    out["check_name"] = CHECK_NAMES[check] if isinstance(check, int) and 0 <= check < len(CHECK_NAMES) else None
    placed = {"timestamp"}
    for step, names in STEPS.items():
        out[step] = {name: compact(values[name]) for name in names if name in values}
        placed.update(names)
    out["other"] = {name: compact(value) for name, value in values.items() if name not in placed}
    return out


# --- PX4's mode list (Adım 62) ---------------------------------------------------------------------------------------


class ModeList:
    """PX4's mode list as the bridge asks for it on its own link. PX4 v1.17 sends AVAILABLE_MODES only when asked
    (MAV_CMD_REQUEST_MESSAGE 435, param2 0: all), on the link that asked (mavlink_receiver.cpp:762,
    AVAILABLE_MODES.hpp); its AVAILABLE_MODES_MONITOR (a seq that counts the changes of the list: an external mode
    registered or left) only on a link whose stream of the list has a rate, which the minimal link has not: the bridge
    sets one (SET_MESSAGE_INTERVAL) once a boot. Asked when PX4 talks, again when the monitor's seq is new, when the
    list did not come whole in MODES_WAIT_S, MODES_DENIED_S after PX4 denied it, and MODES_NAME_WAIT_S after a list
    whose selectable external mode had no name yet (PX4 makes the stream on the first request and gathers the names of
    the external modes in its update, which may come after the answer). Times: real (wall) seconds."""

    def __init__(self) -> None:
        self.forget()

    def forget(self) -> None:
        """At the start, and when PX4 started again."""
        self.seq: int | None = None  # the monitor's last seq
        self.due_at: float | None = -math.inf  # asked from this real time on; None: the list is whole
        self.interval_set = False  # the monitor's rate was asked for, this boot
        self.parts: dict[int, dict[str, object]] = {}  # mode_index -> mode, of the list being read
        self.count = 0  # number_modes of the list being read
        self.name_tries = 0
        self.denied_told = False

    def due(self, now: float) -> bool:
        return self.due_at is not None and now >= self.due_at

    def asked(self, now: float) -> None:
        self.due_at = now + MODES_WAIT_S
        self.parts, self.count = {}, 0

    def denied(self, now: float) -> bool:
        """PX4 denied the request; True the first time (to be said)."""
        self.due_at = now + MODES_DENIED_S
        first, self.denied_told = not self.denied_told, True
        return first

    def monitor(self, seq: int, now: float) -> None:
        if seq != self.seq:
            self.seq = seq
            self.due_at = now
            self.name_tries = 0

    def mode(self, message: Any, now: float) -> list[dict[str, object]] | None:
        """One AVAILABLE_MODES; the whole list (in PX4's order) when this one completed it. A list of another length,
        or one that starts again from its first mode, is a new list."""
        if message.number_modes != self.count or message.mode_index == 1:
            self.parts, self.count = {}, message.number_modes
        self.parts[message.mode_index] = mode_row(message)
        if self.count == 0 or set(self.parts) != set(range(1, self.count + 1)):
            return None
        rows = [self.parts[i] for i in range(1, self.count + 1)]  # the list's order is PX4's (mode_index)
        self.parts, self.count = {}, 0
        nameless = any(row["external"] and row["selectable"] and not row["name"] for row in rows)
        if nameless and self.name_tries < MODES_NAME_TRIES:
            self.name_tries += 1
            self.due_at = now + MODES_NAME_WAIT_S
        else:
            self.due_at = None
        return rows


def mode_row(message: Any) -> dict[str, object]:
    """One mode of the list for the interface (the list in PX4's order, its mode_index): its name as PX4 sent it (a
    standard mode has none: the interface names it, as it does those QGC forwards), its nav_state, whether it is an
    external mode and can be chosen. Short: 31 modes with names of 34 bytes fit in the Dron message (MESSAGE_LIMIT)."""
    custom = message.custom_mode
    nav_state = HEARTBEAT_MODES.get((custom >> 16 & 0xFF, custom >> 24 & 0xFF))
    name = message.mode_name
    if isinstance(name, bytes):
        name = name.split(b"\0", 1)[0].decode("utf-8", "replace")
    return {
        "custom_mode": custom,
        "nav_state": nav_state,
        "name": name,
        "standard_mode": message.standard_mode,
        "external": nav_state is not None and EXTERNAL_FIRST <= nav_state < EXTERNAL_FIRST + 8,
        "selectable": not message.properties & NOT_SELECTABLE,
    }


def modes_line(rows: list[dict[str, object]]) -> str:
    """The terminal's line of a new list: how many, and the external modes by name."""
    external = [f"{row['name'] or '(adsız)'}{'' if row['selectable'] else ' (seçilemez)'}" for row in rows
                if row["external"]]  # fmt: skip
    return f"PX4'ün mod listesi geldi: {len(rows)} mod; dış modlar: {', '.join(external) if external else 'yok'}"


# --- The bridge -----------------------------------------------------------------------------------------------------


class Record:
    """The trial sim_kayit records now (~/auto-follow-kayitlar/denemeler/aktif), for the events of the bridge.
    instance: the bridge's PX4. With two simulations open the trial may be of the other one's PX4 (its card tells
    which): it is none for this bridge, whose events would be among the other flight's."""

    def __init__(self, root: Path, instance: int | None = None) -> None:
        self.root, self.instance = root, instance
        self.recorded: tuple[Path, object] | None = None  # a trial and the PX4 of its card, read once a trial

    def folder(self) -> Path | None:
        link = self.root / dk.ACTIVE
        try:
            folder = link.resolve(strict=True) if link.is_symlink() else None
        except OSError:
            return None
        if folder is None or not folder.is_dir():
            return None
        return folder if self.instance is None or self.px4_of_card(folder) in (None, self.instance) else None

    def px4_of_card(self, folder: Path) -> object:
        """The instance of the PX4 a trial is of (sim.px4_ornegi, in the card before the link is made); None if the
        card does not tell it (an older one, or none): then the trial is taken as this bridge's, as before."""
        if self.recorded is None or self.recorded[0] != folder:
            try:
                told = (dk.read_card(folder).get("sim") or {}).get("px4_ornegi")
            except (OSError, ValueError, AttributeError, yaml.YAMLError):
                told = None
            if told is None:
                return None  # asked again: the card may still come
            self.recorded = (folder, told)
        return self.recorded[1]

    def add(self, events: list[dk.Event]) -> None:
        folder = self.folder()
        if folder is not None and events:
            try:
                dk.add_events(folder, events)
            except OSError:
                pass  # the recording just ended; the terminal still has the event


class Bridge:
    """The PX4 bridge without its sockets: the datagrams of PX4 (datagram), the requests of the interface (request)
    and the passing of time (tick) come in; what goes to PX4, to the interface and to the terminal goes out through the
    functions it is given. wall: the real clock (time.monotonic)."""

    def __init__(
        self,
        send_px4: Callable[[bytes], None],
        send_interface: Callable[[bytes], None],
        say: Callable[[str], None],
        record: Record | None = None,
        wall: Callable[[], float] = time.monotonic,
        cards: dict[str, dict[str, CardParameters]] | None = None,
    ) -> None:
        self.send_px4, self.send_interface, self.say, self.record, self.wall = (
            send_px4,
            send_interface,
            say,
            record,
            wall,
        )
        self.mav = mavutil.mavlink.MAVLink(None, srcSystem=SYSTEM, srcComponent=COMPONENT)
        self.mav.robust_parsing = True  # a message pymavlink does not know is skipped, not an error
        self.control = StreamControl()
        self.live = Live(card_parameters() if cards is None else cards)
        self.nobody = Live(self.live.cards)  # never fed: the boxes while PX4 talks without its clock (clock_awaited)
        self.stream: ulog_akisi.Stream | None = None
        self.announced = False  # the start of this stream was told
        self.restarts_told = 0  # the stream's own restarts that were told (ulog_akisi.Stream.restarts)
        self.target: int | None = None  # PX4's system id
        self.t: float | None = None  # PX4's clock [s] (the sim clock), as far as the bridge knows
        self.heard: float | None = None  # real time of the last message of PX4
        self.clocked = -math.inf  # ... of its last ATTITUDE (its clock)
        self.request_waiting: tuple[Callable[[bytes], None], dict[str, object], float] | None = None
        self.next_message = self.next_metrics = self.next_line = 0.0
        self.sent = collections.Counter()  # messages sent to the interface, by slot
        self.chunks_line = 0
        self.closing = False  # close() was called: no new try
        self.late_done = False  # the logger was started again for Follow Target's late topics (LateTopics), this boot
        self.mode_list = ModeList()  # PX4's mode list (Adım 62)
        self.modes_said: str | None = None  # the last line said of it
        self.px4_gone: Px4Gone | None = None  # --px4-yoksa-dur: finish once PX4 is gone that long (None: never)
        self.finished = False  # ... it was: main() closes the bridge as after Ctrl+C

    def ready(self) -> bool:
        """PX4 talks and its system id is known: the stream can be asked for."""
        return not self.closing and self.target is not None and self.alive()

    # -- from PX4

    def px4_missing(self) -> bool:
        """The bridge's own PX4 (its number and GZ_PARTITION) ran and does not now, as --px4-yoksa-dur's watch last saw:
        what talks on the port then is another sim's PX4 with the same number (the port is by the number alone)."""
        return self.px4_gone is not None and self.px4_gone.missing is not None

    def alive(self) -> bool:
        """PX4 talks, and its clock came in the last PX4_QUIET_S: a PX4 started again often sends its HEARTBEAT before
        its first ATTITUDE, by which the bridge sees the restart; until then its boxes would be live with the old
        PX4's values (seen in a trial of 29.11)."""
        now = self.wall()
        return self.heard is not None and now - self.heard <= PX4_QUIET_S and now - self.clocked <= PX4_QUIET_S

    def clock_awaited(self) -> bool:
        """PX4 talks, but its clock has not come in the last PX4_QUIET_S: until it comes the bridge does not know
        whose values it has (back: a PX4 started again; on: the same one). In a trial PX4 #2's HEARTBEAT came
        3.8 s before its first ATTITUDE; the boxes' output had PX4 #1's values (30.11)."""
        now = self.wall()
        return self.heard is not None and now - self.heard <= PX4_QUIET_S and now - self.clocked > PX4_QUIET_S

    def clock(self, t: float, boot: bool = False) -> None:
        """A time of PX4: it only goes on. boot: the time of ATTITUDE (time_boot_ms): if it went back more than a
        second, PX4 started again (a sample of the stream may be a little older than the link's clock)."""
        if boot and self.t is not None and t < self.t - 1.0:
            self.event(t, "PX4 yeniden başladı", f"saati {self.t:.1f} sn → {t:.1f} sn; akış baştan istenecek")
            self.control.restart()
            self.stream = None
            self.late_done = False
            self.live.forget()  # nothing of the old PX4 is shown as the new one's
            self.mode_list.forget()  # its modes neither: a build without the follow mode may have come
            self.modes_said = None
            self.next_metrics = 0.0  # counted again at once, from the empty windows
            self.t = t
        elif self.t is None or t > self.t:
            self.t = t

    def datagram(self, data: bytes) -> None:
        if self.px4_missing():
            return  # not this sim's PX4; its own is read again within a second of its return
        self.heard = self.wall()
        for frame in ulog_akisi.frames(data):
            if isinstance(frame, ulog_akisi.Chunk):
                self.chunk(frame)
            else:
                for message in self.mav.parse_buffer(frame) or []:
                    self.message(message)

    def chunk(self, chunk: ulog_akisi.Chunk) -> None:
        if chunk.acked and self.target is not None:  # at once, also those of an old stream (condition 1)
            self.send_px4(self.mav.logging_ack_encode(self.target, 1, chunk.sequence).pack(self.mav))
        if self.stream is None or self.control.phase not in (StreamControl.STARTING, StreamControl.STREAMING):
            return
        self.chunks_line += 1
        self.stream.add(chunk)
        if self.control.chunk(chunk.acked, self.t or 0.0):
            self.say(f"ULog akışı geliyor: başlık {self.stream.header_chunks} parça")
        stream = self.stream
        if stream.restarts != self.restarts_told:  # PX4 began a new stream by itself (a logger started again)
            self.restarts_told = stream.restarts
            self.announced = False
            self.say(
                "ULog akışı PX4'te kendiliğinden yeniden başladı (kaydedici yeniden başladı): yeni başlık okunuyor"
            )
        if not self.announced and stream.header_done and stream.first_data_us and stream.started_us:
            self.announced = True
            a, b = stream.started_us * 1e-6, stream.first_data_us * 1e-6
            itself = "; PX4 akışı kendisi yeniden başlattı (kaydedici yeniden başladı)" if stream.restarts else ""
            self.event(a, dk.BRIDGE_STARTED,
                       f"PX4'ün ULog dosyasında delik {a:.3f}–{b:.3f} sn ({b - a:.2f} sn); "
                       f"başlık {stream.header_chunks} parça{itself}")  # fmt: skip
            self.live.parameters = stream.parameters
            for problem in stream.problems:
                self.say(f"UYARI: {problem}")

    def on_sample(self, topic: str, values: dict[str, object]) -> None:
        t = self.live.sample(topic, values, "ulog_akisi", self.wall())
        if t is not None and topic == "auto_follow_status":
            self.clock(t)

    def message(self, m: object) -> None:
        kind = m.get_type()
        if kind == "HEARTBEAT" and m.get_srcComponent() == 1 and m.type != mavutil.mavlink.MAV_TYPE_GCS:
            if self.target is None:
                self.say(f"PX4 bulundu: sistem {m.get_srcSystem()}")
            self.target = m.get_srcSystem()
            main, sub = m.custom_mode >> 16 & 0xFF, m.custom_mode >> 24 & 0xFF
            self.live.heartbeat(HEARTBEAT_MODES.get((main, sub)), bool(m.base_mode & 128), self.t)
        elif kind == "ATTITUDE":
            self.clocked = self.wall()
            self.clock(m.time_boot_ms * 1e-3, boot=True)
            self.live.attitude(m.time_boot_ms * 1e-3, m.roll, m.pitch, (m.rollspeed, m.pitchspeed, m.yawspeed))
        elif kind == "GLOBAL_POSITION_INT" and self.t is not None:
            self.live.position(m.time_boot_ms * 1e-3, [m.vx / 100.0, m.vy / 100.0, m.vz / 100.0], self.wall())
        elif kind == "COMMAND_ACK" and m.target_system == SYSTEM:
            self.command_ack(m.command, m.result)
        elif kind == "STATUSTEXT":
            self.say(f"PX4: {m.text}")
        elif kind in ("AVAILABLE_MODES", "AVAILABLE_MODES_MONITOR") and self.from_px4(m):
            if kind == "AVAILABLE_MODES_MONITOR":
                self.mode_list.monitor(m.seq, self.wall())
            else:
                rows = self.mode_list.mode(m, self.wall())
                if rows is not None:
                    self.modes_came(rows)

    def from_px4(self, m: object) -> bool:
        """A message of the autopilot of the PX4 the bridge talks to."""
        return self.target is not None and m.get_srcSystem() == self.target and m.get_srcComponent() == 1

    def modes_came(self, rows: list[dict[str, object]]) -> None:
        with self.live.lock:
            self.live.available_modes = {"system": self.target, "seq": self.mode_list.seq, "modes": rows}
        line = modes_line(rows)
        if line != self.modes_said:
            self.modes_said = line
            self.say(line)

    def ask_modes(self) -> None:
        """Asks for PX4's mode list when ModeList says so (and PX4 talks: a paused simulation is asked nothing)."""
        now = self.wall()
        if not self.ready() or not self.mode_list.due(now):
            return
        if not self.mode_list.interval_set:
            self.mode_list.interval_set = True
            command = self.mav.command_long_encode(self.target, 1, SET_MESSAGE_INTERVAL, 0, AVAILABLE_MODES,
                                                   MONITOR_INTERVAL_US, 0, 0, 0, 0, 0)  # fmt: skip
            self.send_px4(command.pack(self.mav))
        command = self.mav.command_long_encode(self.target, 1, REQUEST_MESSAGE, 0, AVAILABLE_MODES, 0, 0, 0, 0, 0, 0)
        self.send_px4(command.pack(self.mav))
        self.mode_list.asked(now)

    def command_ack(self, command: int, result: int) -> None:
        t = self.t or 0.0
        if command in (LOGGING_START, LOGGING_STOP):
            if result != IN_PROGRESS:
                self.say(f"{'LOGGING_START' if command == LOGGING_START else 'LOGGING_STOP'}: "
                         f"{RESULTS.get(result, result)}")  # fmt: skip
            self.run(self.control.command_ack(command, result, t))
        elif command == DO_SET_MODE and self.request_waiting is not None:
            reply, asked, _ = self.request_waiting
            self.request_waiting = None
            self.answer(reply, asked, "accepted" if result == ACCEPTED else "rejected",
                        None if result == ACCEPTED else f"PX4: {RESULTS.get(result, result)}")  # fmt: skip
        elif command == REQUEST_MESSAGE and result not in (ACCEPTED, IN_PROGRESS):
            if self.mode_list.denied(self.wall()):
                self.say(
                    f"PX4 mod listesini vermedi ({RESULTS.get(result, result)}); {MODES_DENIED_S:g} sn sonra yeniden"
                )

    def run(self, actions: list[str]) -> None:
        """Does what StreamControl asked for, and tells its events."""
        for action in actions:
            if self.target is None:
                continue
            if action == "start":
                self.stream = ulog_akisi.Stream(TOPICS, self.on_sample, INTERVALS)
                self.announced = False
                self.restarts_told = 0
                command = LOGGING_START
            else:
                command = LOGGING_STOP
            self.send_px4(self.mav.command_long_encode(self.target, 1, command, 0, 0, 0, 0, 0, 0, 0, 0).pack(self.mav))
        events, self.control.events = self.control.events, []
        for t, olay, not_ in events:
            self.event(t, olay, not_)

    def event(self, t: float, olay: str, not_: str) -> None:
        self.say(f"{t:8.1f} sn  {olay}: {not_}")
        if self.record is not None:
            self.record.add([dk.Event(t, EVENT_SOURCE, olay, not_)])

    # -- Follow Target's late topics (LateTopics)

    def late_topics_missing(self) -> list[str]:
        """Follow Target's topics that its logger leaves out while it runs (kayit.LATE_TOPICS not in the stream's
        header), if the bridge is to start the logger again: in Follow Target, the stream's header read, no trial
        recorded (sim_kayit starts the logger again itself), not done yet since PX4 started. [] otherwise."""
        from kayit import LATE_TOPICS

        stream = self.stream
        if self.late_done or stream is None or not stream.header_done or self.live.nav_state != FOLLOW_TARGET:
            return []
        if self.record is not None and self.record.folder() is not None:
            return []
        logged = set(stream.topics.values())
        return [topic for topic in LATE_TOPICS if topic not in logged]

    def late_restarted(self, appeared: list[str], done: bool, said: str) -> None:
        """The logger was started again for them: said once; the stream then comes again (PX4 restarts it by itself,
        or it is asked for again after 5 s of silence), its header with the topics."""
        self.late_done = True
        if done:
            self.event(self.t or 0.0, "Follow Target'ın topic'leri geldi: kaydedici yeniden başlatıldı",
                       f"{', '.join(appeared)}; uçuşun ULog'u iki dosya")  # fmt: skip
        else:
            self.event(self.t or 0.0, "Follow Target'ın topic'leri geldi: kaydedici başlatılamadı", said[-200:])

    # -- from the interface

    def request(self, data: bytes, reply: Callable[[bytes], None]) -> None:
        """A request of the interface: {"request": "mode", "mode": "follow_target"} (AUTO FOLLOW and Hold go through
        px4-commander, m20 spec) or {"request": "sticks", "roll": ..., "pitch": ..., "yaw": ..., "throttle": ...}."""
        try:
            asked = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            asked = None
        if isinstance(asked, dict) and asked.get("request") == "sticks":
            self.sticks(asked, reply)
            return
        if not isinstance(asked, dict) or asked.get("request") != "mode" or asked.get("mode") != "follow_target":
            self.answer(
                reply,
                asked if isinstance(asked, dict) else {},
                "unsupported",
                'yalnız sticks ve {"request": "mode", "mode": "follow_target"}: AUTO FOLLOW ve Hold px4-commander ile',
            )
            return  # fmt: skip
        if self.target is None or not self.alive():
            self.answer(reply, asked, "no_link", "PX4 bağlantısı yok (sim açık mı, .post kurulu mu?)")
            return
        command = self.mav.command_long_encode(self.target, 1, DO_SET_MODE, 0, 1, 4, 8, 0, 0, 0, 0)
        self.send_px4(command.pack(self.mav))
        self.request_waiting = (reply, asked, self.wall())

    def sticks(self, asked: dict[str, object], reply: Callable[[bytes], None]) -> None:
        """The interface's sticks to PX4 as one MANUAL_CONTROL (mavlink_receiver.cpp:2091). Twenty a second come, so one
        that is good is not answered; the bridge repeats none: when the interface falls silent PX4 loses its RC, as with
        a real one."""
        values = [asked.get(name) for name in STICKS]
        if not all(isinstance(v, int | float) and not isinstance(v, bool) and -1.0 <= v <= 1.0 for v in values):
            reason = "roll, pitch, yaw ve throttle −1…1 arasında dört sayı olmalı"
            self.answer(reply, asked, "unsupported", reason)
            return
        if self.target is None or not self.alive():
            return  # no PX4 to steer; the boxes say so
        roll, pitch, yaw, throttle = (round(1000 * v) for v in values)
        message = self.mav.manual_control_encode(self.target, pitch, roll, (throttle + 1000) // 2, yaw, 0)
        self.send_px4(message.pack(self.mav))

    def answer(self, reply: Callable[[bytes], None], asked: dict[str, object], result: str, reason: str | None) -> None:
        # as it was asked, cut short: the answer stays in the messages of the boxes (Live.last_request), and one longer
        # than MESSAGE_LIMIT ends the bridge
        told = {key: None if asked.get(key) is None else str(asked[key])[:REQUEST_TEXT] for key in ("request", "mode")}
        out = told | {"result": result, "reason": reason, "t_sim": compact(self.t, 3)}
        with self.live.lock:
            self.live.last_request = out
        if asked.get("mode") == "follow_target":
            self.event(self.t or 0.0, "istek: Follow Target", f"{result}{f' ({reason})' if reason else ''}")
        reply(json.dumps(out, ensure_ascii=False).encode("utf-8"))

    # -- the passing of time

    def status(self) -> tuple[str, str | None, str, str | None]:
        """(status, reason) of Takip modu and of Dron."""
        control = self.control
        if self.heard is None:
            reason = "PX4 bekleniyor: sim açık mı, airframe'in .post'u kurulu mu (kur.sh)?"
            return "no_data", reason, "no_data", reason
        if not self.alive():
            if self.clock_awaited():
                reason = "PX4 konuşuyor, saati (ATTITUDE) bekleniyor: PX4 yeni açıldıysa değerler baştan gelecek"
                return "no_data", reason, "no_data", reason
            reason = f"PX4'ten {PX4_QUIET_S:g} sn'dir mesaj yok: sim duraklatıldı ya da PX4 kapandı"
            return "stopped", reason, "stopped", reason
        if control.fallback:
            follow = "canlı akış yok: px4-listener, saniyede ~5"
            af = self.live.latest.get("auto_follow_status")
            if self.live.source != "px4_listener" or af is None:
                follow += " (henüz örnek yok)"
            elif self.t is None or not fresh(self.t - af[0]):
                follow += " (son örnek 1 sim-sn'den eski)"
            return "warning", follow, "warning", "canlı akış yok: değerler MAVLink'ten (ATTITUDE, GLOBAL_POSITION_INT)"
        if control.phase == StreamControl.STREAMING:
            af = self.live.latest.get("auto_follow_status")
            if af is None:
                return (
                    "warning",
                    "akışta auto_follow_status yok: bu PX4 derlemesinde takip modu (auto_follow) yok",
                    "running",
                    None,
                )
            if self.t is None or not fresh(self.t - af[0]):
                age = f"{self.t - af[0]:.1f} sim-sn" if self.t is not None else "bir süre"
                return "warning", f"auto_follow_status {age}'dir gelmiyor: akış kesildi mi?", "running", None
            return "running", None, "running", None
        if control.phase == StreamControl.BACKING_OFF:
            reason = (
                f"ULog akışı istenemedi ({control.reason}); yeniden {control.next_try - (self.t or 0):.0f} sn sonra"
            )
            return "no_data", reason, "no_data", reason
        reason = "ULog akışı başlıyor (~1,7 sn)"
        return "no_data", reason, "no_data", reason

    def tick(self) -> None:
        now = self.wall()
        if self.px4_gone is not None and not self.finished and self.px4_gone.gone(now):
            self.finished = True
            self.say(self.px4_gone.text())
        self.run(self.control.tick(self.t, self.ready()))
        self.ask_modes()
        if self.request_waiting is not None and now - self.request_waiting[2] > REQUEST_WAIT_S:
            reply, asked, _ = self.request_waiting
            self.request_waiting = None
            self.answer(reply, asked, "no_answer", f"PX4 {REQUEST_WAIT_S:g} sn'de yanıt vermedi")
        if now >= self.next_metrics:
            self.next_metrics = now + METRICS_PERIOD
            self.live.count_metrics(now)
        if now >= self.next_message:
            # on the beat (ten a second), not ten a second plus the time of the work; after a pause, from now
            self.next_message = max(self.next_message + MESSAGE_PERIOD, now - MESSAGE_PERIOD)
            follow, follow_reason, drone, drone_reason = self.status()
            live = self.nobody if self.clock_awaited() else self.live  # values of no known PX4: none shown
            for entry in (live.follow_entry(self.t, now, follow, follow_reason),
                          live.drone_entry(self.t, now, drone, drone_reason)):  # fmt: skip
                self.send_interface(status_text(entry, MESSAGE_LIMIT).encode("utf-8"))
                self.sent[str(entry["slot"])] += 1
        if now >= self.next_line:
            if self.next_line:
                self.line(now)
            self.next_line = now + LINE_PERIOD

    def line(self, now: float) -> None:
        stream, af = self.stream, self.live.follow_rate.per_second(now)
        path = "yedek yol (px4-listener)" if self.control.fallback else "ULog akışı"
        lost = f", kopan parça {stream.missing}" if stream is not None else ""
        t = f"{self.t:8.1f} sn" if self.t is not None else "       – sn"
        self.say(f"{t}  {path}, {self.control.phase}: {self.chunks_line / LINE_PERIOD:.0f} parça/s, "
                 f"auto_follow_status {af:.0f}/s{lost}")  # fmt: skip
        self.chunks_line = 0

    def answer_awaited(self) -> bool:
        """After close(): PX4 may still answer LOGGING_STOP."""
        return not self.px4_missing()

    def close(self) -> None:
        """LOGGING_STOP (else PX4 goes on sending ~0.3 MB/s to nobody; not once its PX4 is gone: another sim's PX4 with
        the same number may listen there) and the last messages, status off."""
        self.closing = True
        if not self.px4_missing():
            self.run(self.control.close(self.t or 0.0))
        now = self.wall()
        for entry in (self.live.follow_entry(self.t, now, "off", "köprü kapandı"),
                      self.live.drone_entry(self.t, now, "off", "köprü kapandı")):  # fmt: skip
            self.send_interface(status_text(entry, MESSAGE_LIMIT).encode("utf-8"))


# --- Path C: px4-listener -------------------------------------------------------------------------------------------


class Listener(threading.Thread):
    """While the bridge is on path C: px4-listener auto_follow_status (one message a call; its `-n` form spins a core
    of a PX4 started without a terminal and prints nothing) every LISTENER_PERIOD seconds."""

    def __init__(self, bridge: Bridge, instance: int, stop: threading.Event) -> None:
        super().__init__(daemon=True)
        self.bridge, self.instance, self.stop = bridge, instance, stop
        self.told: str | None = None

    def run(self) -> None:
        from kayit import Px4  # finds the PX4 that runs through /proc, and its client programs

        while not self.stop.wait(LISTENER_PERIOD):
            if not self.bridge.control.fallback:
                continue
            found = [p for p in Px4.running() if p.instance == self.instance]
            if not found:
                self.tell(f"yedek yol: PX4 örneği {self.instance} bulunamadı")
                continue
            values = parse_listener(found[0].run("listener", "auto_follow_status"))
            if values is None:
                self.tell(
                    "yedek yol: px4-listener auto_follow_status bir şey yazmadı (bu derlemede takip modu yok mu?)"
                )
                continue
            self.bridge.live.sample("auto_follow_status", values, "px4_listener", time.monotonic())

    def tell(self, text: str) -> None:
        if text != self.told:
            self.told = text
            self.bridge.say(text)


class LateTopics(threading.Thread):
    """Follow Target's estimator and status appear only once the mode runs, and PX4's logger takes an optional topic
    only if it is there when the logger starts (logged_topics.cpp:70-72, 463); a LOGGING_START of the stream does not
    make it look again (logger.cpp:598). Without sim_kayit, which starts the logger again itself, the inside of Follow
    Target was never in the stream (ar2, 29.11). Every LATE_EVERY seconds: if Bridge.late_topics_missing() names some
    and they are published now, the logger is started again once, the way sim_kayit does (kayit.restart_if_appeared),
    with PX4's own options (SDLOG_MODE: the flight's ULog goes on in a second file). find: the PX4 (kayit.Px4)."""

    def __init__(self, bridge: Bridge, find: Callable[[], Any], stop: threading.Event | None = None) -> None:
        super().__init__(daemon=True)
        self.bridge, self.find, self.stop = bridge, find, stop or threading.Event()

    def run(self) -> None:
        from kayit import LATE_EVERY

        while not self.stop.wait(LATE_EVERY):
            self.look()

    def look(self) -> None:
        from kayit import restart_if_appeared

        missing = self.bridge.late_topics_missing()
        px4 = self.find() if missing else None
        if px4 is None:
            return
        appeared, restarted = restart_if_appeared(px4, missing, now=False)
        if restarted is not None:
            self.bridge.late_restarted(appeared, *restarted)


def px4_of(instance: int) -> Any:
    """The PX4 SITL of this instance that runs (kayit.Px4: through /proc), None if there is none."""
    from kayit import Px4

    return next((p for p in Px4.running() if p.instance == instance), None)


# --- The ground truth of the simulation -----------------------------------------------------------------------------


class Truth:
    """What the simulation knows: the share of the person in each frame (sim_kutu_paylas's /model/insan/kutu, the box
    Ground truth) and the horizontal distance between the drone and the person (Gazebo's poses, as
    gercek_degerler.csv's ground_distance). Gazebo's threads call on_box and on_poses."""

    def __init__(self, live: Live, drone: str, person: str) -> None:
        self.live, self.drone, self.person = live, drone, person
        self.links: dict[str, object] = {}

    def on_box(self, message: object) -> None:
        # An empty box: a part of the person is behind the camera (kutu_paylas.box_of). Not in view: ozet counts those
        # frames by gercek_degerler.csv's visible, which was < 0.5 in all 4185 such rows of 41 real runs.
        visible = float(message.data[4]) if len(message.data) >= 5 else 0.0
        self.live.truth_in_view(seconds(message.header.stamp), visible, time.monotonic())

    def on_poses(self, message: object) -> None:
        found = {}
        for pose in message.pose:
            if pose.name in (self.drone, self.person):
                found[pose.name] = pose
            elif pose.name == "base_link":  # sim_ortak.BODY: fixed in the model
                self.links["base_link"] = link_of(pose)
        if len(found) < 2 or "base_link" not in self.links:
            return
        drone = found[self.drone]
        place = position_of(drone)
        body = apply(rotation_of(drone.orientation), self.links["base_link"].position)
        hip = position_of(found[self.person])
        distance = math.hypot(hip[0] - place[0] - body[0], hip[1] - place[1] - body[1])
        self.live.truth_distance(seconds(message.header.stamp), distance)


# --- The program ----------------------------------------------------------------------------------------------------


def address(text: str) -> tuple[str, int]:
    host, _, port = text.rpartition(":")
    return host or "127.0.0.1", int(port)


def main() -> int:
    parser = argparse.ArgumentParser(
        prog=PROGRAM,
        description="PX4 köprüsü: PX4'ün ULog'unu MAVLink'ten canlı alır, Takip modu ve Dron kutularının durumunu "
        "arayüze yollar (UDP 5613), arayüzün Follow Target isteğini PX4'e iletir (UDP 5612). Yalnız simde. "
        "Ctrl+C ile durur.",
    )
    parser.add_argument("--px4", type=int, default=0, help="PX4 örneği (instance; varsayılan 0)")
    parser.add_argument("--arayuz", type=address, default=INTERFACE,
                        help=f"mesajların gideceği adres (varsayılan {INTERFACE[0]}:{INTERFACE[1]})")  # fmt: skip
    parser.add_argument("--istek-portu", type=int, default=REQUEST_PORT,
                        help=f"isteklerin UDP portu (varsayılan {REQUEST_PORT}; 0: istek alma)")  # fmt: skip
    parser.add_argument("--kok", type=Path, default=dk.ROOT, help=f"deneme klasörlerinin yeri (varsayılan {dk.ROOT})")
    add_sim_arguments(parser)
    add_px4_gone_argument(parser)
    arguments = parser.parse_args()
    if arguments.dron == DRONE and arguments.px4:
        arguments.dron = f"{DRONE.rsplit('_', 1)[0]}_{arguments.px4}"  # PX4 names the model by its instance

    def say(text: str) -> None:
        print(text, flush=True)

    link = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        link.bind(("127.0.0.1", BRIDGE_PORT + arguments.px4))
    except OSError as error:
        say(f"HATA: UDP {BRIDGE_PORT + arguments.px4} kullanımda ({error}): başka bir sim_px4_kopru çalışıyor mu?")
        return 1
    link.setblocking(False)
    requests = None
    if arguments.istek_portu:
        requests = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            requests.bind(("127.0.0.1", arguments.istek_portu))
            requests.setblocking(False)
        except OSError as error:
            say(f"NOT: istek portu {arguments.istek_portu} kullanımda ({error}); Follow Target isteği alınmaz")
            requests.close()
            requests = None
    out = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    px4 = {"address": ("127.0.0.1", PX4_PORT + arguments.px4)}

    def send_px4(data: bytes) -> None:
        try:
            link.sendto(data, px4["address"])
        except OSError:
            pass

    def send_interface(data: bytes) -> None:
        try:
            out.sendto(data, arguments.arayuz)
        except OSError:
            pass  # nobody listens: the message is lost, as it should be

    bridge = Bridge(send_px4, send_interface, say, Record(arguments.kok, arguments.px4))
    if arguments.px4_yoksa_dur is not None:
        bridge.px4_gone = px4_watch(arguments.px4_yoksa_dur, arguments.px4)  # only the PX4 of its instance
    stop = threading.Event()
    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, lambda *_: stop.set())
    Listener(bridge, arguments.px4, stop).start()
    LateTopics(bridge, lambda: px4_of(arguments.px4), stop).start()
    node = None
    try:
        from gz.msgs10.float_v_pb2 import Float_V
        from gz.msgs10.pose_v_pb2 import Pose_V
        from gz.transport13 import Node, SubscribeOptions

        truth = Truth(bridge.live, arguments.dron, arguments.insan)
        node = Node()
        node.subscribe(Float_V, "/model/insan/kutu", truth.on_box)
        few = SubscribeOptions()
        few.msgs_per_sec = POSES_PER_S
        node.subscribe(Pose_V, pose_topic(arguments.dunya), truth.on_poses, few)
    except ImportError as error:
        say(f"NOT: Gazebo'nun Python modülleri yok ({error}): ground truth'lu metrikler boş kalır")
    say(f"PX4 köprüsü: PX4 örnek {arguments.px4} (UDP {BRIDGE_PORT + arguments.px4} ← PX4 "
        f"{PX4_PORT + arguments.px4}), arayüze {arguments.arayuz[0]}:{arguments.arayuz[1]}, istekler "
        f"{arguments.istek_portu if requests else 'yok'}. Durdurmak için Ctrl+C.")  # fmt: skip
    if bridge.px4_gone is not None:
        say(bridge.px4_gone.start_text())
    sockets = [s for s in (link, requests) if s is not None]
    next_tick = 0.0
    while not stop.is_set() and not bridge.finished:
        readable, _, _ = select.select(sockets, [], [], 0.02)
        for s in readable:
            while True:
                try:
                    data, sender = s.recvfrom(65535)
                except (BlockingIOError, InterruptedError):
                    break
                except OSError:
                    break
                if s is link:
                    px4["address"] = sender
                    bridge.datagram(data)
                else:
                    bridge.request(data, lambda answer, to=sender: requests.sendto(answer, to))
        now = time.monotonic()
        if now >= next_tick:
            next_tick = now + TICK_PERIOD
            bridge.tick()
    bridge.close()
    deadline = time.monotonic() + (CLOSE_WAIT_S if bridge.answer_awaited() else 0.0)
    while time.monotonic() < deadline:  # the answer to LOGGING_STOP, and the last acked chunks of the stream
        readable, _, _ = select.select([link], [], [], 0.05)
        if readable:
            try:
                data, _ = link.recvfrom(65535)
            except OSError:
                break
            bridge.datagram(data)
    say(f"PX4 köprüsü durdu: arayüze {sum(bridge.sent.values())} mesaj yollandı.")
    return 0


if __name__ == "__main__":
    code = main()
    # As the sim's other scripts: leave without shutting Python down, a thread of gz-transport may be in a callback.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
