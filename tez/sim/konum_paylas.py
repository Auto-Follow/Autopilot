#!/usr/bin/env python3
"""Shares the position of the person in the simulation with PX4, the way a phone that runs QGroundControl shares
its own position for the Follow Me flight mode: the MAVLink message FOLLOW_TARGET, four times a second, with a
position that is renewed once a second and is a few metres off, like the GPS of a phone.

Start it while the simulation runs, then choose the mode in QGroundControl (PX4 v1.17 calls it Follow Target):

    python3 konum_paylas.py              # the shared position is about 3 m off
    python3 konum_paylas.py --hata 0     # the shared position is exact

The error model is the settings --hata (how far off, on average), --hata-suresi (how long the error takes to wander to
another one), --guncelleme (how often the "phone" measures a new position), --hiz-gurultusu (how much the speed it
reports is off) and --seed (the same number gives the same errors); their defaults are the model of before they were
settings (Adım 51). Twice a second it tells its live state on /auto_follow/sim_durum (sim_ortak.STATUS_TOPIC, the box
Konum kaynağı of the interface): the settings, the shared and the true position, and the position error of the last
30 sim seconds.

It talks to PX4 over the MAVLink link that PX4 SITL keeps for a payload on board (UDP 14030; 14031 for a PX4
started with -i 1), not over 14540: in the team's standard 14540 is the link of the code of the Raspberry Pi
(yon_paylas.py plays it here), and two programs listening on one port take each other's messages. So this
script and yon_paylas.py can run together, started in any order.

Stop it with Ctrl+C.
"""

import argparse
import math
import pathlib
import random
import signal
import threading
import time
import xml.etree.ElementTree
from collections.abc import Callable, Sequence

from gz.msgs10.double_pb2 import Double
from gz.msgs10.pose_v_pb2 import Pose_V
from gz.msgs10.stringmsg_pb2 import StringMsg
from gz.transport13 import Node
from pymavlink import mavutil

from sim_ortak import (
    STATUS_PERIOD,
    STATUS_TOPIC,
    HeightListener,
    RateCounter,
    Window,
    add_px4_gone_argument,
    add_renamed_option,
    add_sim_arguments,
    need_free_port,
    person_topic,
    pose_topic,
    px4_watch,
    quantile,
    rounded,
    run_script,
    seconds,
    status_entry,
    status_text,
)

SEND_PERIOD = 0.25  # [s] QGroundControl sends FOLLOW_TARGET this often
ON_TIME = 1e-6  # [s] a pose this little before the planned time counts as on time (both are sums of decimals)
# The defaults of the settings of the error model (--guncelleme, --hata-suresi, --hiz-gurultusu; --hata below)
FIX_PERIOD = 1.0  # [s] the GPS of a phone gives a new position this often
DRIFT_TIME = 60.0  # [s] the error of a GPS wanders slowly: after about this long it is a different error
SPEED_NOISE = 0.03  # [m/s per metre of position error] the speed a phone reports is much better than its position
POSITION_ERROR = 3.0  # [m] how far off the shared position is, on average (the root of the mean square)
MOVING_SPEED = 0.3  # [m/s] slower than this a phone reports no heading, and QGroundControl then sends no speed
POSITION = 1  # bits of est_capabilities: which parts of the message are valid
VELOCITY = 2

# The earth as Gazebo models it (WGS84). [m]
EQUATOR_RADIUS = 6378137.0
FLATTENING = 1 / 298.257223563


def origin_of(world: str) -> tuple[float, float, float]:
    """Latitude [deg], longitude [deg] and height [m] of the point (0, 0, 0) of the world, from its world file."""
    file = pathlib.Path(__file__).resolve().parent / "worlds" / f"{world}.sdf"
    place = xml.etree.ElementTree.parse(file).getroot().find("world/spherical_coordinates")
    return (
        float(place.findtext("latitude_deg")),
        float(place.findtext("longitude_deg")),
        float(place.findtext("elevation")),
    )


def latitude_longitude(origin: Sequence[float], east: float, north: float) -> tuple[float, float]:
    """Latitude and longitude [deg] of the point this many metres east and north of the origin of the world."""
    latitude = math.radians(origin[0])
    squashed = FLATTENING * (2 - FLATTENING) * math.sin(latitude) ** 2
    # how many metres one radian of longitude (along the equator's direction) and of latitude are at this place
    across = EQUATOR_RADIUS / math.sqrt(1 - squashed)
    along = across * (1 - FLATTENING * (2 - FLATTENING)) / (1 - squashed)
    return (origin[0] + math.degrees(north / along), origin[1] + math.degrees(east / (across * math.cos(latitude))))


class Person:
    """Keeps the newest place of the person that Gazebo reports, and their height (which tells how far above the
    soles Gazebo reports their place: at the hip)."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.lock = threading.Lock()
        # (time of the simulation [s], east [m], north [m], height of the hip [m])
        self.newest: tuple[float, float, float, float] | None = None
        self.height = HeightListener()  # as the plugin of the person tells it

    def on_poses(self, message: Pose_V) -> None:
        """Keeps where the person is (Gazebo calls this 50 times a second)."""
        for pose in message.pose:
            if pose.name == self.name:
                t = seconds(message.header.stamp)
                with self.lock:
                    self.newest = (t, pose.position.x, pose.position.y, pose.position.z)
                return

    def place(self) -> tuple[float, float, float, float] | None:
        """The newest place: time of the simulation [s], east [m], north [m], height of the soles [m]; None until
        the place and the height of the person are known."""
        with self.lock:
            newest = self.newest
        size = self.height.person(time.monotonic()) if newest is not None else None
        if size is None:
            return None
        t, east, north, hip = newest
        return t, east, north, hip - size.hip


class LiveState:
    """What the box Konum kaynağı of the interface shows (m06 spec requirement 13): the settings, the true and the
    shared position, and the metrics of the last 30 sim seconds. publish: sends one message (a JSON line)."""

    def __init__(self, settings: dict[str, float | int | None], publish: Callable[[str], object]) -> None:
        self.settings, self.publish = settings, publish
        self.position_errors = Window()  # [m] at every message: shared position <-> true position at that moment
        self.model_errors = Window()  # [m] at every fix: the error the model gave
        self.message_times = Window()  # [s] of sim time of the messages sent
        self.rate = RateCounter()
        self.shown = -math.inf  # [s] of real time of the last message of the live state
        self.input: dict | None = None
        self.output: dict | None = None
        self.t: float | None = None

    def fixed(self, t: float, error: Sequence[float]) -> None:
        self.model_errors.add(t, math.hypot(*error))

    def sent(self, t: float, now: float, truth: Sequence[float], fix: Sequence[float], error: Sequence[float]) -> None:
        """A message went out at the sim time t (real time now): the person truly at truth (east, north), the shared
        position fix (t, east, north, height, speed east, speed north), the model's error now."""
        self.position_errors.add(t, math.hypot(fix[1] - truth[0], fix[2] - truth[1]))
        self.message_times.add(t, t)
        self.rate.tick(now)
        self.t = t
        self.input = {"t": rounded(t, 3), "position": [rounded(truth[0], 2), rounded(truth[1], 2)]}
        self.output = {
            "position": [rounded(fix[1], 2), rounded(fix[2], 2)],
            "speed": [rounded(fix[4], 3), rounded(fix[5], 3)],
            "model_error_m": rounded(math.hypot(*error), 3),
        }

    def metrics(self) -> dict[str, float | int | None]:
        times = self.message_times.values()
        span = times[-1] - times[0] if len(times) > 1 else 0.0
        return {
            "messages": len(times),
            "msg_hz": rounded((len(times) - 1) / span, 2) if span > 0 else None,
            "pos_err_median_m": rounded(quantile(self.position_errors.values(), 50), 3),
            "pos_err_p95_m": rounded(quantile(self.position_errors.values(), 95), 3),
            "model_err_median_m": rounded(quantile(self.model_errors.values(), 50), 3),
        }

    def tell(self, now: float, status: str, reason: str | None = None, force: bool = False) -> None:
        """Publishes the live state if STATUS_PERIOD has gone by since the last time (or if forced)."""
        if not force and now - self.shown < STATUS_PERIOD:
            return
        self.shown = now
        running = status == "running"
        entry = status_entry(
            "sim_konum_paylas", rounded(self.t, 3), "konum_kaynagi", "sim_konum_paylas", "konum_paylas.py", status,
            reason=reason, hz=rounded(self.rate.per_second(now), 2) if running else None, input=self.input,
            output=self.output, ayarlar=self.settings, metrikler=self.metrics(), gercek=self.input is not None,
        )  # fmt: skip
        self.publish(status_text(entry))


def settings_of(arguments: argparse.Namespace) -> dict[str, float | int | None]:
    """The settings of the error model as the live state tells them (the names of the catalogue)."""
    return {
        "hata": arguments.hata,
        "dolasma": arguments.hata_suresi,
        "guncelleme": arguments.guncelleme,
        "hiz_gurultusu": arguments.hiz_gurultusu,
        "tohum": arguments.seed,
    }


def main() -> None:
    """Shares the position until Ctrl+C."""
    parser = argparse.ArgumentParser(
        description="Konum gönderici (sim_konum_paylas): simülasyondaki insanın konumunu FOLLOW_TARGET mesajıyla "
        "PX4'e gönderir; Follow Target modu bu konumu izler. Gerçek uçuşta bu işi telefondaki QGroundControl yapar."
    )
    parser.add_argument(
        "--hata", type=float, default=POSITION_ERROR, help="paylaşılan konumun ortalama hatası [m]; 0 = hatasız"
    )
    parser.add_argument(
        "--hata-suresi", type=float, default=DRIFT_TIME,
        help="hatanın değişme süresi [sn]: hata yavaşça değişir, yaklaşık bu kadar saniyede bir başka hataya döner",
    )  # fmt: skip
    parser.add_argument("--guncelleme", type=float, default=FIX_PERIOD, help="telefonun yeni konum ölçme aralığı [sn]")
    parser.add_argument(
        "--hiz-gurultusu", type=float, default=SPEED_NOISE,
        help="bildirilen hızın gürültüsü [m/s, konum hatasının metresi başına]",
    )  # fmt: skip
    parser.add_argument("--seed", type=int, help="tekrar numarası: aynı sayı her seferinde aynı hata dizisini verir")
    for old, new in (("--tohum", "--seed"), ("--dolasma", "--hata-suresi")):
        add_renamed_option(parser, old, new)
    add_sim_arguments(parser, drone=False)
    add_px4_gone_argument(parser)
    parser.add_argument(
        "--baglanti",
        default="udpin:127.0.0.1:14030",
        help="PX4'ün MAVLink bağlantısı (%(default)s: SITL'in yük (onboard payload) "
        "bağlantısı); 14540 ekipte Pi kodunundur (yon_paylas.py), ikisi aynı portu "
        "paylaşmasın. PX4 -i 1 ile açıldıysa udpin:127.0.0.1:14031",
    )
    arguments = parser.parse_args()
    above, at_least = "sıfırdan büyük", "sıfır ya da daha büyük"
    for name, value, rule, wanted in (
        ("--hata", arguments.hata, arguments.hata >= 0, at_least),
        ("--hata-suresi", arguments.hata_suresi, arguments.hata_suresi > 0, above),
        ("--guncelleme", arguments.guncelleme, arguments.guncelleme > 0, above),
        ("--hiz-gurultusu", arguments.hiz_gurultusu, arguments.hiz_gurultusu >= 0, at_least),
    ):
        if not (math.isfinite(value) and rule):
            parser.error(f"{name} {value:g}: {wanted} bir sayı olmalı")
    need_free_port(arguments.baglanti, "başka bir sim_konum_paylas")
    # Ctrl+C stops the script also when a shell script started it in the background (which makes Python ignore
    # SIGINT), and kill (SIGTERM) stops it the same way.
    signal.signal(signal.SIGINT, signal.default_int_handler)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    random.seed(arguments.seed)
    px4_gone = px4_watch(arguments.px4_yoksa_dur)

    origin = origin_of(arguments.dunya)
    person = Person(arguments.insan)
    node = Node()
    node.subscribe(Pose_V, pose_topic(arguments.dunya), person.on_poses)
    node.subscribe(Double, person_topic("boy"), person.height.on_height)  # always the actor insan of the world
    status_publisher = node.advertise(STATUS_TOPIC, StringMsg)

    def publish(text: str) -> None:
        message = StringMsg()
        message.data = text
        status_publisher.publish(message)

    live = LiveState(settings_of(arguments), publish)

    # PX4 sends its own messages to this port; the first one tells where to send ours.
    print(" ".join(filter(None, ["PX4 bekleniyor (simülasyon açık olmalı)...", px4_gone.start_text()])), flush=True)
    link = mavutil.mavlink_connection(
        arguments.baglanti, source_system=254, source_component=mavutil.mavlink.MAV_COMP_ID_ONBOARD_COMPUTER
    )
    try:
        while link.wait_heartbeat(timeout=STATUS_PERIOD) is None:
            live.tell(time.monotonic(), "no_data", "PX4 bekleniyor")
            px4_gone.interrupt(time.monotonic())
    except KeyboardInterrupt:
        live.tell(time.monotonic(), "off", "durduruldu", force=True)
        print("\nKonum paylaşımı durdu.")
        return
    print(
        f"PX4 bulundu. İnsanın konumu saniyede {1 / SEND_PERIOD:.0f} kez paylaşılıyor "
        f"(hata yaklaşık {arguments.hata:g} m, {arguments.hata_suresi:g} sn'de bir değişir, "
        f"{arguments.guncelleme:g} sn'de bir yeni konum).\n"
        "Şimdi QGroundControl'den Follow Target moduna geçebilirsin. Durdurmak için Ctrl+C.",
        flush=True,
    )

    # The error of the shared position: wanders slowly, on average as far off as --hata says.
    each_axis = arguments.hata / math.sqrt(2)
    keep = math.exp(-arguments.guncelleme / arguments.hata_suresi)
    error = [random.gauss(0, each_axis), random.gauss(0, each_axis)]  # east, north [m]
    fix = None  # the last position the "phone" measured: (t, east, north, height, speed east, speed north)
    truth = None  # where the person really was at that time: (t, east, north)
    planned = shown = -math.inf  # [s] when the next message is due; when the last line was printed

    try:
        while True:
            px4_gone.interrupt(time.monotonic())  # as Ctrl+C, with --px4-yoksa-dur

            while link.recv_match(blocking=False) is not None:
                pass  # nothing is needed from PX4; reading keeps the connection alive

            newest = person.place()

            if newest is None:
                live.tell(time.monotonic(), "no_data", "insanın konumu ya da boyu henüz gelmedi")
                time.sleep(0.01)
                continue

            t, east, north, height = newest

            if fix is not None and t < fix[0]:
                fix = truth = None  # the simulation was started again
                planned = shown = -math.inf

            # A new measurement of the phone, once a second (--guncelleme).
            if fix is None or t - fix[0] >= arguments.guncelleme:
                speed_east = speed_north = 0.0

                if truth is not None:
                    # a phone measures its speed directly, not from two positions: the true speed, a little off
                    noise = arguments.hiz_gurultusu * arguments.hata
                    speed_east = (east - truth[1]) / (t - truth[0]) + random.gauss(0, noise)
                    speed_north = (north - truth[2]) / (t - truth[0]) + random.gauss(0, noise)

                    if math.hypot(speed_east, speed_north) < MOVING_SPEED:
                        speed_east = speed_north = 0.0

                    for axis in (0, 1):
                        error[axis] = keep * error[axis] + math.sqrt(1 - keep * keep) * random.gauss(0, each_axis)

                truth = (t, east, north)
                fix = (t, east + error[0], north + error[1], height, speed_east, speed_north)
                live.fixed(t, error)

            # The same measurement goes out four times a second, as QGroundControl does. The poses come every
            # 20 ms, so a message goes out at the first pose at or after its planned time; the next one is planned
            # SEND_PERIOD after the planned time, not after the pose, or every message would be up to 20 ms late
            # and there would be only 3.85 a second. After a pause of a period or more (no poses came, or this
            # loop was held up) the plan starts again from now, so the missed messages do not go out in a burst.
            if t >= planned - ON_TIME:
                planned = planned + SEND_PERIOD if t - planned < SEND_PERIOD else t + SEND_PERIOD
                latitude, longitude = latitude_longitude(origin, fix[1], fix[2])
                moving = fix[4] != 0.0 or fix[5] != 0.0
                link.mav.follow_target_send(
                    int(t * 1000),  # [ms]
                    POSITION | (VELOCITY if moving else 0),
                    int(round(latitude * 1e7)),
                    int(round(longitude * 1e7)),
                    origin[2] + fix[3],  # [m] above sea level
                    [fix[5], fix[4], 0.0],  # [m/s] north, east, down
                    [0.0, 0.0, 0.0],  # acceleration: unknown
                    [0.0, 0.0, 0.0, 0.0],  # attitude: unknown
                    [0.0, 0.0, 0.0],  # rates: unknown
                    [arguments.hata, arguments.hata, 0.0],  # [m] how good the position is
                    0,
                )
                live.sent(t, time.monotonic(), (east, north), fix, error)

            live.tell(time.monotonic(), "running")

            if t - shown >= 1.0:
                shown = t
                print(
                    f"t = {t:.1f} sn   insan {east:+.1f} m doğu, {north:+.1f} m kuzey   "
                    f"paylaşılan konum {math.hypot(error[0], error[1]):.1f} m hatalı   "
                    f"hız {math.hypot(fix[4], fix[5]):.1f} m/s",
                    flush=True,
                )

            time.sleep(0.01)

    except KeyboardInterrupt:
        live.tell(time.monotonic(), "off", "durduruldu", force=True)
        print("\nKonum paylaşımı durdu.")


if __name__ == "__main__":
    run_script(main)
