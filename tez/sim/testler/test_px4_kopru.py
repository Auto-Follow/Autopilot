"""px4_kopru.py, the PX4 bridge (sim_px4_kopru; m06 spec requirement 14): the four conditions of the stream, the mapping
of the follow mode's auto_follow_status to the steps of his mode, the metrics, the messages to the interface, the
request for Follow Target and the events. PX4 is played by FakePx4 (MAVLink frames packed by pymavlink, made-up ULog
streams of sahte.FakeUlog); no simulation, no follow module.

The follow mode's msg file is read only by the test of the mapping: msg/AutoFollowStatus.msg when it is in this tree,
else the file AUTO_FOLLOW_STATUS_MSG names (e.g. a merged trial tree); without either that test is skipped and says why.
"""

import json
import math
import os
import re
import time
from pathlib import Path

import pytest
import yaml
from pymavlink import mavutil  # MAVLink 2: conftest.py sets MAVLINK20 before any test imports pymavlink

import deneme_klasoru as dk
import px4_kopru
import sim_ortak
from px4_kopru import Bridge, Live, StreamControl
from sahte import AUTO_FOLLOW_FIELDS, FakeUlog, chunk_frame, poses, stamp

REPO = Path(px4_kopru.__file__).resolve().parents[2]
STATUS_MSG = Path("msg/AutoFollowStatus.msg")
STATUS_MSG_ENV = "AUTO_FOLLOW_STATUS_MSG"
MODE_LIST_COMMANDS = (mavutil.mavlink.MAV_CMD_REQUEST_MESSAGE, mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL)
SLOT_KEYS = ["surum", "program", "t_sim", "slot", "option", "name", "status", "reason", "hz", "ms", "input", "output",
             "ayarlar", "metrikler", "gercek"]  # fmt: skip


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


class FakePx4:
    """PX4 on the bridge's link: its frames packed by pymavlink; what the bridge sends read back."""

    def __init__(self, record: px4_kopru.Record | None = None) -> None:
        self.mav = mavutil.mavlink.MAVLink(None, srcSystem=1, srcComponent=1)
        self.clock = Clock()
        self.got: list = []  # what the bridge sent to PX4, parsed
        self.parser = mavutil.mavlink.MAVLink(None)
        self.interface: list[dict] = []
        self.said: list[str] = []
        self.bridge = Bridge(
            self.receive, self.ui, self.said.append, record, self.clock, cards=px4_kopru.card_parameters()
        )
        self.t = 30.0  # PX4's clock [s]

    def receive(self, data: bytes) -> None:
        self.got += self.parser.parse_buffer(data) or []

    def ui(self, data: bytes) -> None:
        assert len(data) <= px4_kopru.MESSAGE_LIMIT
        self.interface.append(json.loads(data))

    def send(self, *frames: bytes) -> None:
        self.bridge.datagram(b"".join(frames))

    def heartbeat(self, main: int = 4, sub: int = 3, armed: bool = False) -> bytes:
        return self.mav.heartbeat_encode(2, 12, 128 if armed else 0, main << 16 | sub << 24, 3).pack(self.mav)

    def attitude(self) -> bytes:
        return self.mav.attitude_encode(int(self.t * 1000), 0.0, 0.1, 0.0, 0.0, 0.0, 0.0).pack(self.mav)

    def ack(self, command: int, result: int) -> bytes:
        return self.mav.command_ack_encode(command, result, 0, 0, px4_kopru.SYSTEM, px4_kopru.COMPONENT).pack(self.mav)

    def chunks(self, ulog: FakeUlog, first_sequence: int = 0) -> list[bytes]:
        return [chunk_frame(self.mav, *c) for c in ulog.chunks(first_sequence)]

    def wait(self, seconds: float, step: float = 0.1) -> None:
        """Time goes on: PX4 sends ATTITUDE (its clock) and a heartbeat now and then; the bridge ticks."""
        for _ in range(round(seconds / step)):
            self.t += step
            self.clock.now += step
            self.send(self.attitude(), self.heartbeat())
            self.bridge.tick()

    def commands(self) -> list[int]:
        """The commands of the stream and of the requests; the two of the mode list (Adım 62) are in mode_asks()."""
        return [m.command for m in self.got if m.get_type() == "COMMAND_LONG" and m.command not in MODE_LIST_COMMANDS]

    def mode_asks(self) -> list[tuple[int, float, float]]:
        """The mode list's commands the bridge sent: (command, param1, param2), to PX4's autopilot."""
        found = [m for m in self.got if m.get_type() == "COMMAND_LONG" and m.command in MODE_LIST_COMMANDS]
        assert all((m.target_system, m.target_component) == (1, 1) for m in found)
        return [(m.command, m.param1, m.param2) for m in found]

    def modes(
        self, rows: list[tuple[int, str, int]], count: int | None = None, properties: dict[int, int] | None = None
    ) -> list[bytes]:
        """PX4's answer to the request: one AVAILABLE_MODES a mode (custom mode, its name as PX4 sends it, standard
        mode), mode_index from 1."""
        count = len(rows) if count is None else count
        return [self.mav.available_modes_encode(count, i, standard, custom, (properties or {}).get(i, 0),
                                                name.encode()).pack(self.mav)
                for i, (custom, name, standard) in enumerate(rows, start=1)]  # fmt: skip

    def monitor(self, seq: int) -> bytes:
        return self.mav.available_modes_monitor_encode(seq).pack(self.mav)

    def acks(self) -> list[int]:
        return [m.sequence for m in self.got if m.get_type() == "LOGGING_ACK"]

    def last(self, slot: str) -> dict:
        return [m for m in self.interface if m["slot"] == slot][-1]

    def start_stream(self, ulog: FakeUlog) -> None:
        """PX4 talks; the bridge asks: STOP is answered, START is answered, the stream comes."""
        self.wait(0.2)
        assert self.commands()[-1] == px4_kopru.LOGGING_STOP
        self.send(self.ack(px4_kopru.LOGGING_STOP, 0))
        assert self.commands()[-1] == px4_kopru.LOGGING_START
        self.send(self.ack(px4_kopru.LOGGING_START, 0))
        for frame in self.chunks(ulog):
            self.send(frame)


def flight(n: int = 50, t0_us: int = 29_000_000, nav_state: int = 23, **values: object) -> FakeUlog:
    """A stream of n samples of auto_follow_status and PX4's topics at 50 Hz, AUTO FOLLOW following; it began 0.5 s
    before its first sample (the hole its header leaves). PX4's clock (FakePx4.t) is ahead of the samples, as in
    PX4: the logger writes what was published before."""
    ulog = FakeUlog(start_us=t0_us - 500_000)
    for topic in ("auto_follow_status", "vehicle_attitude", "vehicle_angular_velocity", "vehicle_local_position",
                  "trajectory_setpoint", "vehicle_status"):  # fmt: skip
        ulog.topic(topic)
    ulog.header(AF_VEL_MAX=5.0, AF_K_FF=1.0, MPC_XY_VEL_MAX=12.0, SDLOG_MODE=0)
    for i in range(n):
        t = t0_us + 20_000 * i
        ulog.data("vehicle_status", timestamp=t, nav_state=nav_state, arming_state=2)
        ulog.data("vehicle_attitude", timestamp=t, q=[math.cos(0.05), math.sin(0.05), 0.0, 0.0])  # 5.73° roll
        ulog.data("vehicle_angular_velocity", timestamp=t, xyz=[0.0, 0.0, 0.5])
        ulog.data("vehicle_local_position", timestamp=t, vx=1.0, vy=0.0, vz=0.0)
        ulog.data("trajectory_setpoint", timestamp=t, velocity=[1.5, 0.0, math.nan])
        ulog.data("auto_follow_status", timestamp=t, mode_nav_state=23, mode_active=True, state=1,
                  vel_cmd=[1.5, 0.0], range_est=11.0, accept_count=i, los_seq=100 + i, los_age=16.0,
                  los_target=True, los_timestamp=t - 16_000, **values)  # fmt: skip
    return ulog


# --- StreamControl --------------------------------------------------------------------------------------------------


def test_the_stream_is_asked_for_by_stop_its_accepted_then_start():
    c = StreamControl()
    assert c.tick(None, True) == []  # PX4's clock not known yet
    assert c.tick(10.0, False) == []  # PX4 silent
    assert c.tick(10.0, True) == ["stop"]
    assert c.command_ack(px4_kopru.LOGGING_STOP, px4_kopru.IN_PROGRESS, 10.1) == []  # an old stream's last chunks
    assert c.command_ack(px4_kopru.LOGGING_START, 0, 10.1) == []
    assert c.command_ack(px4_kopru.LOGGING_STOP, 0, 10.3) == ["start"]
    assert c.chunk(True, 10.4) is False  # the header
    assert c.chunk(False, 12.0) is True and c.phase == StreamControl.STREAMING


def test_an_unanswered_stop_is_followed_by_start_after_five_seconds():
    c = StreamControl()
    c.tick(10.0, True)
    assert c.tick(14.9, True) == []
    assert c.tick(15.1, True) == ["start"]


def test_failed_tries_back_off_and_two_in_a_row_go_to_path_c():
    c = StreamControl()
    waits = []
    for k in range(4):
        t = c.next_try if k else 10.0
        assert c.tick(t, True) == ["stop"]
        c.command_ack(px4_kopru.LOGGING_STOP, 0, t)
        assert c.command_ack(px4_kopru.LOGGING_START, 1, t) == []  # TEMPORARILY_REJECTED
        waits.append(c.next_try - t)
        assert c.fallback is (k >= 1)
    assert waits == [10.0, 20.0, 40.0, 40.0]
    olaylar = [e[1] for e in c.events]
    assert olaylar.count("canlı ULog akışı yok: yedek yola (px4-listener) geçildi") == 1
    assert olaylar.count("ULog akışı istenemedi") == 4


def test_no_data_ten_seconds_after_start_is_a_failed_try():
    c = StreamControl()
    c.tick(10.0, True)
    c.command_ack(px4_kopru.LOGGING_STOP, 0, 10.0)
    assert c.tick(19.9, True) == []
    c.tick(20.1, True)
    assert c.phase == StreamControl.BACKING_OFF and "10 sn veri gelmedi" in c.reason


def test_five_seconds_of_silence_ask_again_and_a_stream_that_runs_ends_path_c():
    c = StreamControl()
    c.fallback, c.fails = True, 2
    c.tick(10.0, True)
    c.command_ack(px4_kopru.LOGGING_STOP, 0, 10.0)
    c.chunk(False, 11.7)
    assert not c.fallback and c.fails == 0
    assert c.tick(16.6, True) == []
    assert c.tick(16.6, False) == []  # paused: PX4's clock stands, nothing is asked
    assert c.tick(16.8, True) == ["stop"]
    assert [e[1] for e in c.events] == ["canlı ULog akışı yeniden var", "ULog akışı kesildi"]


def test_closing_stops_a_stream_that_runs():
    c = StreamControl()
    assert c.close(5.0) == []
    c.tick(10.0, True)
    c.command_ack(px4_kopru.LOGGING_STOP, 0, 10.0)
    c.chunk(False, 11.7)
    assert c.close(12.0) == ["stop"]
    assert c.events[-1][1] == "ULog akışı durduruldu"


# --- The bridge against a stand-in PX4 ------------------------------------------------------------------------------


def test_the_bridge_acknowledges_the_header_decodes_the_stream_and_tells_the_boxes():
    px4 = FakePx4()
    assert px4.interface == [] and px4.commands() == []
    px4.wait(0.2)
    assert px4.last("takip_modu")["status"] == "no_data"
    ulog = flight()
    px4.start_stream(ulog)
    header = [c for c in ulog.chunks() if c[0]]
    assert px4.acks() == [c[1] for c in header]  # every acked chunk, at once, in order
    assert any("ULog akışı başladı" in line for line in px4.said)
    px4.clock.now += 0.2
    px4.bridge.tick()
    follow, drone = px4.last("takip_modu"), px4.last("dron")
    assert list(follow) == SLOT_KEYS and list(drone) == SLOT_KEYS
    assert follow["status"] == "running" and follow["option"] == "auto_follow"
    assert follow["program"] == "sim_px4_kopru" and follow["name"] == "px4_kopru.py"
    out = follow["output"]
    assert out["source"] == "ulog_akisi" and out["mode"] == "AUTO FOLLOW" and out["armed"] is True
    assert out["auto_follow"]["state_name"] == "STATE_TAKIP"
    assert out["auto_follow"]["guidance"]["vel_cmd"] == [1.5, 0.0]
    assert out["auto_follow"]["other"] == {}
    assert follow["input"] == {"los_seq": 149, "los_age": 16.0, "los_target": True}
    assert follow["ayarlar"] == {"AF_VEL_MAX": 5.0, "AF_K_FF": 1.0}
    assert len(out["series"]["t"]) == px4_kopru.SERIES_MAX
    assert out["series"]["tilt_deg"][-1] == pytest.approx(5.7, abs=0.1)
    assert drone["input"]["vel_sp"][:2] == [1.5, 0.0] and drone["input"]["vel_sp"][2] is None
    assert drone["output"]["speed"] == 1.0 and drone["output"]["rate_dps"] == pytest.approx(28.6, abs=0.1)
    assert drone["ayarlar"] == {"MPC_XY_VEL_MAX": 12.0}
    assert follow["t_sim"] == pytest.approx(30.4, abs=0.01)  # PX4's clock: two waits of 0.2 s


def test_the_start_of_the_stream_is_told_with_the_hole_it_leaves(tmp_path):
    folder = tmp_path / "2026-11-28_05-00-00_deneme"
    folder.mkdir()
    (tmp_path / dk.ACTIVE).symlink_to(folder.name)
    px4 = FakePx4(px4_kopru.Record(tmp_path))
    px4.start_stream(flight())
    events = dk.read_events(folder / dk.EVENTS)
    assert [(e.kaynak, e.olay) for e in events] == [("kopru", "ULog akışı başladı")]
    assert events[0].t_sim == pytest.approx(28.5)
    assert "delik 28.500–29.000 sn (0.50 sn)" in events[0].not_


@pytest.mark.parametrize(
    ("card", "written"),
    [({"sim": {"px4_ornegi": 0}}, False), ({"sim": {"px4_ornegi": 1}}, True), ({"sim": {}}, True), (None, True)],
    ids=["of the other PX4", "of this one", "an older card", "no card"],
)
def test_the_bridge_writes_only_into_the_trial_of_its_own_px4(tmp_path, card, written):
    """Two simulations open: the events of the second one's bridge (--px4 1) went into the trial of the first."""
    folder = tmp_path / "2026-11-28_05-00-00_deneme"
    folder.mkdir()
    if card is not None:
        dk.write_card(folder, card)
    (tmp_path / dk.ACTIVE).symlink_to(folder.name)
    record = px4_kopru.Record(tmp_path, 1)
    FakePx4(record).start_stream(flight())
    assert (folder / dk.EVENTS).exists() == written
    assert (record.folder() == folder) == written  # LateTopics: the other PX4's trial does not keep it waiting


def test_the_next_trial_is_asked_for_its_own_px4(tmp_path):
    record = px4_kopru.Record(tmp_path, 1)
    for name, instance in (("2026-11-28_05-00-00_a", 0), ("2026-11-28_06-00-00_b", 1), ("2026-11-28_07-00-00_c", 0)):
        (tmp_path / name).mkdir()
        dk.write_card(tmp_path / name, {"sim": {"px4_ornegi": instance}})
        (tmp_path / dk.ACTIVE).unlink(missing_ok=True)
        (tmp_path / dk.ACTIVE).symlink_to(name)
        assert record.folder() == (tmp_path / name if instance == 1 else None)


def test_no_event_goes_anywhere_without_a_recording(tmp_path):
    px4 = FakePx4(px4_kopru.Record(tmp_path))
    px4.start_stream(flight())
    assert list(tmp_path.iterdir()) == []


def test_start_waits_for_the_accepted_of_stop_and_the_old_streams_chunks_are_acknowledged():
    """A START sent before STOP is ACCEPTED is lost and the logger waits 2.5 s per chunk."""
    px4 = FakePx4()
    px4.wait(0.2)
    px4.send(px4.ack(px4_kopru.LOGGING_STOP, px4_kopru.IN_PROGRESS))
    old = [chunk_frame(px4.mav, True, 900 + i, 0, b"perf") for i in range(3)]
    px4.send(*old)
    assert px4.acks() == [900, 901, 902]
    assert px4.commands() == [px4_kopru.LOGGING_STOP]
    px4.wait(1.0)
    assert px4.commands() == [px4_kopru.LOGGING_STOP]
    px4.send(px4.ack(px4_kopru.LOGGING_STOP, 0))
    assert px4.commands() == [px4_kopru.LOGGING_STOP, px4_kopru.LOGGING_START]


def test_after_five_seconds_without_a_chunk_the_stream_is_asked_for_again():
    px4 = FakePx4()
    px4.start_stream(flight())
    px4.wait(4.8)
    assert px4.commands().count(px4_kopru.LOGGING_STOP) == 1
    px4.wait(0.4)
    assert px4.commands().count(px4_kopru.LOGGING_STOP) == 2
    assert any("ULog akışı kesildi" in line for line in px4.said)


def test_a_silent_px4_is_not_asked_again_and_its_boxes_say_so():
    px4 = FakePx4()
    px4.start_stream(flight())
    for _ in range(100):  # 10 s of real time, nothing from PX4 (paused simulation)
        px4.clock.now += 0.1
        px4.bridge.tick()
    assert px4.commands().count(px4_kopru.LOGGING_STOP) == 1
    assert px4.last("takip_modu")["status"] == "stopped"
    assert "sim duraklatıldı" in px4.last("dron")["reason"]


def test_two_rejected_starts_go_to_path_c_and_the_boxes_say_no_live_stream():
    px4 = FakePx4()
    px4.wait(0.2)
    for _ in range(2):
        px4.send(px4.ack(px4_kopru.LOGGING_STOP, 0))
        px4.send(px4.ack(px4_kopru.LOGGING_START, 2))  # DENIED
        px4.wait(10.1)
    assert px4.bridge.control.fallback
    follow = px4.last("takip_modu")
    assert follow["status"] == "warning" and follow["reason"].startswith("canlı akış yok: px4-listener")
    px4.bridge.live.sample("auto_follow_status", {"timestamp": 50_000_000, "state": 2, "mode_active": True},
                           "px4_listener", px4.clock.now)  # fmt: skip
    px4.clock.now += 0.2
    px4.bridge.tick()
    out = px4.last("takip_modu")["output"]
    assert out["source"] == "px4_listener" and out["auto_follow"]["state_name"] == "STATE_KAYIP_BEKLE"


def test_a_px4_without_the_follow_module_is_a_warning_of_its_box():
    px4 = FakePx4()
    ulog = FakeUlog().topic("vehicle_attitude").header()
    ulog.data("vehicle_attitude", timestamp=29_000_000, q=[1.0, 0.0, 0.0, 0.0])
    px4.start_stream(ulog)
    px4.clock.now += 0.2
    px4.bridge.tick()
    assert px4.last("takip_modu")["status"] == "warning"
    assert "auto_follow_status yok" in px4.last("takip_modu")["reason"]
    assert px4.last("dron")["status"] == "running"


def test_px4_started_again_is_asked_from_the_beginning():
    px4 = FakePx4()
    px4.start_stream(flight())
    px4.t = 2.0
    px4.wait(0.2)
    assert px4.commands()[-1] == px4_kopru.LOGGING_STOP
    assert any("PX4 yeniden başladı" in line for line in px4.said)


def restart_px4(px4: FakePx4, ulog: FakeUlog) -> None:
    """PX4 starts again (its clock from 2 s): the bridge sees it in ATTITUDE, asks from the beginning
    (STOP, its ACCEPTED, START) and the new stream comes."""
    px4.t = 2.0
    px4.wait(0.2)
    assert px4.commands()[-1] == px4_kopru.LOGGING_STOP
    px4.send(px4.ack(px4_kopru.LOGGING_STOP, 0))
    assert px4.commands()[-1] == px4_kopru.LOGGING_START
    px4.send(px4.ack(px4_kopru.LOGGING_START, 0))
    for frame in px4.chunks(ulog):
        px4.send(frame)
    px4.wait(0.5)


def test_px4_started_again_without_the_follow_module_shows_nothing_of_the_old_px4():
    """PX4 #1 flew AUTO FOLLOW with the follow module, armed, asked 1.5 m/s; PX4 #2 (a build without the
    module) is on the ground in Hold, disarmed, and its stream has only vehicle_attitude. Nothing of PX4 #1 may look
    like PX4 #2's: none of the follow mode's values, no speed asked, the mode of its HEARTBEAT, no parameters."""
    px4 = FakePx4()
    px4.start_stream(flight())
    px4.clock.now += 0.2
    px4.bridge.tick()
    assert px4.last("takip_modu")["output"]["mode"] == "AUTO FOLLOW" and px4.last("dron")["output"]["speed_sp"] == 1.5
    px4.t = 2.0
    px4.wait(0.2)  # the restart is seen; nothing of the new stream yet
    follow, drone = px4.last("takip_modu"), px4.last("dron")
    assert follow["status"] == "no_data" and drone["status"] == "no_data"
    assert follow["output"]["auto_follow"] is None and follow["input"] is None and follow["ayarlar"] == {}
    assert drone["input"]["vel_sp"] is None and drone["output"]["speed_sp"] is None
    assert (follow["output"]["mode"], follow["output"]["armed"]) == ("Hold", False)  # its HEARTBEAT
    assert follow["metrikler"]["lost_count"] == 0 and drone["metrikler"]["vel_err_median"] is None
    ulog = FakeUlog(start_us=2_100_000).topic("vehicle_attitude").header()
    ulog.data("vehicle_attitude", timestamp=2_200_000, q=[1.0, 0.0, 0.0, 0.0])
    restart_px4(px4, ulog)
    follow, drone = px4.last("takip_modu"), px4.last("dron")
    assert follow["status"] == "warning" and "auto_follow_status yok" in follow["reason"]
    assert follow["option"] == "hold" and follow["output"]["auto_follow"] is None
    assert (drone["status"], drone["output"]["speed_sp"], drone["output"]["armed"]) == ("running", None, False)
    assert px4.commands().count(px4_kopru.LOGGING_START) == 2  # the same order again: STOP, its ACCEPTED, START


def test_the_new_px4s_first_heartbeat_does_not_make_the_old_values_live():
    """Seen in a trial (29.11): PX4 #2's first message was a HEARTBEAT, 0.2 s before its first ATTITUDE (the clock by
    which the bridge sees the restart); for that message the boxes were warning / running with PX4 #1's values. PX4 is
    alive only once its clock comes again."""
    px4 = FakePx4()
    px4.start_stream(flight())
    for _ in range(50):  # 5 s of real time: PX4 #1 is gone
        px4.clock.now += 0.1
        px4.bridge.tick()
    assert px4.last("dron")["status"] == "stopped"
    px4.send(px4.heartbeat())  # PX4 #2 talks: its heartbeat first
    px4.clock.now += 0.2
    px4.bridge.tick()
    for slot in ("takip_modu", "dron"):
        assert px4.last(slot)["status"] == "no_data" and "saati (ATTITUDE) bekleniyor" in px4.last(slot)["reason"]
    px4.t = 2.0
    px4.wait(0.1)  # its ATTITUDE: the restart is seen, nothing of PX4 #1 is kept
    assert px4.last("dron")["status"] == "no_data" and px4.last("dron")["output"]["speed_sp"] is None


def test_a_px4_without_its_clock_has_no_values_in_its_boxes_until_the_clock_tells_whose_they_are():
    """Seen in another trial (30.11): PX4 #2's HEARTBEAT came 3.8 s before its first ATTITUDE; the boxes were no_data,
    but their output had PX4 #1's values (armed, the speed asked), which the interface shows greyed. Until PX4's clock
    comes the bridge does not know whose they are: no values. A paused simulation (stopped) keeps its last values;
    the same PX4 going on (its clock goes on) has them again."""
    px4 = FakePx4()
    px4.start_stream(flight())
    for _ in range(50):  # 5 s of real time: no message
        px4.clock.now += 0.1
        px4.bridge.tick()
    assert px4.last("dron")["status"] == "stopped" and px4.last("dron")["output"]["speed_sp"] == 1.5
    px4.send(px4.heartbeat())  # a HEARTBEAT (Hold, disarmed), no ATTITUDE yet
    px4.clock.now += 0.2
    px4.bridge.tick()
    follow, drone = px4.last("takip_modu"), px4.last("dron")
    assert follow["status"] == drone["status"] == "no_data"
    for slot in (follow, drone):
        assert slot["output"]["mode"] is None and slot["output"]["armed"] is None, slot["output"]
    assert drone["output"]["speed_sp"] is None and drone["input"]["vel_sp"] is None
    assert follow["output"]["auto_follow"] is None and follow["input"] is None and follow["option"] == "yok"
    px4.wait(0.1)  # the same PX4's ATTITUDE: its clock went on, its values are its own again
    assert px4.last("dron")["output"]["armed"] is True and px4.last("dron")["output"]["speed_sp"] == 1.5


def test_px4_started_again_of_the_same_build_has_no_speed_asked_before_it_asks_one():
    """The new PX4 has the follow module, is in Hold, disarmed, and publishes no trajectory_setpoint yet."""
    px4 = FakePx4()
    px4.start_stream(flight())
    ulog = FakeUlog(start_us=2_100_000)
    for topic in ("auto_follow_status", "vehicle_status", "vehicle_local_position"):
        ulog.topic(topic)
    ulog.header()
    for i in range(20):
        t = 2_200_000 + 20_000 * i
        ulog.data("vehicle_status", timestamp=t, nav_state=4, arming_state=1)
        ulog.data("vehicle_local_position", timestamp=t, vx=0.0, vy=0.0, vz=0.0)
        ulog.data("auto_follow_status", timestamp=t, mode_nav_state=23, mode_active=False, state=0)
    restart_px4(px4, ulog)
    follow, drone = px4.last("takip_modu"), px4.last("dron")
    assert (follow["status"], follow["option"], follow["output"]["armed"]) == ("running", "hold", False)
    assert follow["output"]["auto_follow"]["state_name"] == "STATE_PASIF"
    assert drone["input"]["vel_sp"] is None and drone["output"]["speed_sp"] is None and drone["output"]["speed"] == 0.0


def test_follow_values_that_stopped_coming_are_not_shown_as_running():
    """The stream goes quiet (a logger starting again: ~5-7 s until the stream is asked again): after a second the
    box Takip modu says so, and shows none of the old values as if they were now."""
    px4 = FakePx4()
    px4.start_stream(flight())
    px4.clock.now += 0.2
    px4.bridge.tick()
    assert px4.last("takip_modu")["status"] == "running"
    px4.wait(1.5)  # no chunk: its last sample (29.98 s) is 1.7 s old, the stream is not asked again before 5 s
    follow = px4.last("takip_modu")
    assert follow["status"] == "warning" and "auto_follow_status 1.7 sim-sn" in follow["reason"]
    assert follow["output"]["auto_follow"] is None and follow["input"] is None


def test_a_value_a_little_newer_than_the_clock_of_mavlink_is_fresh():
    """The stream's samples can be newer than the last ATTITUDE (10 a second): a speed asked 0.05 s after PX4's
    clock is shown; one from a clock that went back (an old PX4) is not."""
    live = Live({})
    live.sample("trajectory_setpoint", {"timestamp": 30_050_000, "velocity": [1.0, 0.0, 0.0]}, "u", 0)
    assert live.drone_entry(30.0, 0.0, "running", None)["input"]["vel_sp"] == [1.0, 0.0, 0.0]
    assert live.drone_entry(2.0, 0.0, "running", None)["input"]["vel_sp"] is None


def follow_status(t_us: int, los_timestamp: int, los_seq: int) -> dict[str, object]:
    """auto_follow_status as the follow module publishes it every cycle, in any mode (AutoFollow.hpp)."""
    return {"timestamp": t_us, "mode_nav_state": 23, "mode_active": False, "state": 0, "los_timestamp": los_timestamp,
            "los_seq": los_seq, "los_age": 0.0, "los_target": False}  # fmt: skip


def test_a_follow_status_with_no_af_los_ever_gives_the_follow_mode_no_input():
    """In the live sim of 13.12, in shadow mode Vision sends no AF_LOS, but the follow module publishes its
    status every cycle (50/s) with los_timestamp 0. The input of Takip modu was "los_seq 0 · los_age 0 ms · geliyor",
    and the arrow "PX4'e gönder → Takip modu" green under the text "shadow: gitmez": it is null (no AF_LOS came)."""
    live = Live({})
    live.sample("auto_follow_status", follow_status(30_000_000, 0, 0), "ulog_akisi", 0)
    follow = live.follow_entry(30.0, 0.0, "running", None)
    assert follow["output"]["auto_follow"] is not None  # the status itself is fresh: the mode's side is shown
    assert follow["input"] is None


def test_an_af_los_that_stopped_coming_is_not_the_follow_modes_input():
    """AUTO FOLLOW, then the chain stops (or goes back to shadow mode): the follow mode's status keeps coming with the
    last AF_LOS's los_seq; a second later the input is null, as the other values of PX4 that no longer come."""
    live = Live({})
    live.sample("auto_follow_status", follow_status(30_000_000, 29_984_000, 393), "ulog_akisi", 0)
    assert live.follow_entry(30.0, 0.0, "running", None)["input"]["los_seq"] == 393  # 16 ms old: it comes
    live.sample("auto_follow_status", follow_status(31_500_000, 29_984_000, 393), "ulog_akisi", 0)
    assert live.follow_entry(31.5, 0.0, "running", None)["input"] is None  # 1.5 s without an AF_LOS


def test_a_mode_of_the_stream_older_than_the_heartbeats_keeps_the_window():
    """2 s without vehicle_status in the stream (a logger starting again), the HEARTBEAT's mode is
    added at the bridge's clock; the stream's next vehicle_status is a little older. The window of the modes (by which
    in_view_share counts the frames) is kept, in time order; it was forgotten."""
    px4 = FakePx4()
    px4.start_stream(flight(n=50))  # samples 29.00-29.98 s, PX4's clock 30.2 s
    px4.wait(0.2)
    live = px4.bridge.live
    px4.wait(2.0)  # the HEARTBEAT's mode (Hold) at the bridge's clock, once the stream's mode is a second old
    count, last = len(live.modes.items), live.modes.items[-1][0]
    assert count > 50
    live.sample("vehicle_status", {"timestamp": int((last - 0.2) * 1e6), "nav_state": 23, "arming_state": 2},
                "ulog_akisi", px4.clock.now)  # fmt: skip
    times = [t for t, _ in live.modes.items]
    assert len(times) == count + 1 and times == sorted(times)
    px4.t = 2.0  # PX4 started again: now the windows are forgotten
    px4.wait(0.1)
    assert [nav for _, nav in live.modes.items] == [4]  # only the new PX4's HEARTBEAT


ESTIMATOR = [("uint64_t", "timestamp"), ("bool", "valid"), ("bool", "stale"), ("float[3]", "pos_est")]


def test_follow_targets_values_are_shown_while_they_come_and_null_after_the_mode():
    """Follow Target's estimator starts and stops with its mode (FlightTaskAutoFollowTarget.cpp:57, 63);
    its last sample says valid. 1 s of Follow Target, then Hold: two seconds later output.follow_target is null, not
    an estimator that looks alive."""
    px4 = FakePx4()
    ulog = FakeUlog(start_us=28_500_000).topic("vehicle_status").topic("follow_target_estimator", ESTIMATOR).header()
    for i in range(50):  # 29.00-29.98 s: Follow Target
        t = 29_000_000 + 20_000 * i
        ulog.data("vehicle_status", timestamp=t, nav_state=19, arming_state=2)
        ulog.data("follow_target_estimator", timestamp=t, valid=True, stale=False, pos_est=[10.0, 2.0, 0.0])
    px4.start_stream(ulog)
    px4.clock.now += 0.2
    px4.bridge.tick()
    follow = px4.last("takip_modu")
    assert follow["option"] == "follow_target"
    assert follow["output"]["follow_target"]["estimator"]["valid"] is True
    assert follow["output"]["follow_target"]["estimator"]["pos_est"] == [10.0, 2.0, 0.0]
    px4.wait(2.0)  # the mode ended (the HEARTBEAT says Hold), the estimator was stopped: no new sample
    follow = px4.last("takip_modu")
    assert follow["option"] == "hold" and follow["output"]["follow_target"] is None


def test_each_of_follow_targets_topics_is_shown_only_while_it_is_fresh():
    live = Live({})
    live.sample("follow_target", {"timestamp": 29_000_000, "lat": 1}, "u", 0)
    live.sample("follow_target_status", {"timestamp": 30_000_000, "follow_angle": 0.5}, "u", 0)
    assert set(live.follow_entry(30.2, 0.0, "running", None)["output"]["follow_target"]) == {"status"}
    assert live.follow_entry(31.5, 0.0, "running", None)["output"]["follow_target"] is None


def test_closing_sends_stop_and_the_last_messages_are_off():
    px4 = FakePx4()
    px4.start_stream(flight())
    px4.bridge.close()
    assert px4.commands()[-1] == px4_kopru.LOGGING_STOP
    assert px4.last("takip_modu")["status"] == "off" and px4.last("dron")["status"] == "off"
    px4.wait(10.0)  # nothing more is asked once it closes
    assert px4.commands().count(px4_kopru.LOGGING_STOP) == 2


# --- Requests -------------------------------------------------------------------------------------------------------


def request(px4: FakePx4, data: bytes) -> list[dict]:
    answers: list[dict] = []
    px4.bridge.request(data, lambda answer: answers.append(json.loads(answer)))
    return answers


def test_follow_target_is_asked_of_px4_as_do_set_mode_1_4_8_and_answered():
    px4 = FakePx4()
    px4.wait(0.2)
    answers = request(px4, b'{"request": "mode", "mode": "follow_target"}')
    long = [m for m in px4.got if m.get_type() == "COMMAND_LONG" and m.command == px4_kopru.DO_SET_MODE][0]
    assert (long.param1, long.param2, long.param3, long.target_system) == (1, 4, 8, 1)
    assert answers == []
    px4.send(px4.ack(px4_kopru.DO_SET_MODE, 0))
    assert answers[0]["result"] == "accepted" and answers[0]["mode"] == "follow_target"
    px4.clock.now += 0.2
    px4.bridge.tick()
    assert px4.last("takip_modu")["output"]["last_request"]["result"] == "accepted"


def test_a_request_px4_does_not_answer_is_told_after_three_seconds():
    px4 = FakePx4()
    px4.wait(0.2)
    answers = request(px4, b'{"request": "mode", "mode": "follow_target"}')
    px4.wait(3.2)
    assert [a["result"] for a in answers] == ["no_answer"]


@pytest.mark.parametrize(
    "data", [b'{"request": "mode", "mode": "auto_follow"}', b"follow_target", b'["mode"]', b"\xff"]
)
def test_only_follow_target_is_taken(data):
    px4 = FakePx4()
    px4.wait(0.2)
    answers = request(px4, data)
    assert [a["result"] for a in answers] == ["unsupported"]
    assert not any(m.get_type() == "COMMAND_LONG" and m.command == px4_kopru.DO_SET_MODE for m in px4.got)


@pytest.mark.parametrize("asked", [{"mode": "x" * 9000}, {"request": "ş" * 9000}, {"mode": ["y" * 9000]}])
def test_a_request_with_a_very_long_text_does_not_end_the_bridge(asked):
    """The answer is in the state messages; with 9000 letters in it they were longer than MESSAGE_LIMIT: ValueError."""
    px4 = FakePx4()
    px4.start_stream(flight())
    answers = request(px4, json.dumps({"request": "mode", "mode": "hold"} | asked, ensure_ascii=False).encode())
    px4.wait(0.5)
    assert [a["result"] for a in answers] == ["unsupported"]
    assert px4.last("takip_modu")["status"] == "running"


def test_without_px4_a_request_has_no_link():
    px4 = FakePx4()
    answers = request(px4, b'{"request": "mode", "mode": "follow_target"}')
    assert [a["result"] for a in answers] == ["no_link"]


# --- The interface's sticks -----------------------------------------------------------------------------------------


def sticks(**changed: object) -> bytes:
    return json.dumps({"request": "sticks", "roll": 0.0, "pitch": 0.0, "yaw": 0.0, "throttle": 0.0} | changed).encode()


def manual(px4: FakePx4) -> list[tuple]:
    return [(m.target, m.x, m.y, m.z, m.r, m.buttons) for m in px4.got if m.get_type() == "MANUAL_CONTROL"]


def test_the_sticks_go_to_px4_as_manual_control_at_once_and_unanswered():
    px4 = FakePx4()
    px4.wait(0.2)
    answers = request(px4, sticks())
    answers += request(px4, sticks(roll=0.25, pitch=-1, yaw=1.0, throttle=-1.0))
    answers += request(px4, sticks(throttle=1))
    # x forward, y right, z throttle from 0, r yaw (mavlink_receiver.cpp:2091)
    assert manual(px4) == [(1, 0, 0, 500, 0, 0), (1, -1000, 250, 0, 1000, 0), (1, 0, 0, 1000, 0, 0)]
    assert answers == []


def test_the_bridge_repeats_no_stick():
    px4 = FakePx4()
    px4.wait(0.2)
    request(px4, sticks(roll=0.5))
    px4.wait(2.0)
    assert len(manual(px4)) == 1


@pytest.mark.parametrize(
    "bad", [{"roll": 1.01}, {"pitch": None}, {"yaw": "0"}, {"throttle": True}, {"roll": math.nan}, {"yaw": -math.inf}]
)
def test_a_stick_that_is_no_number_in_range_moves_nothing(bad):
    px4 = FakePx4()
    px4.wait(0.2)
    answers = request(px4, sticks(**bad))
    assert [(a["request"], a["result"]) for a in answers] == [("sticks", "unsupported")]
    assert manual(px4) == []


def test_without_px4_the_sticks_go_nowhere():
    px4 = FakePx4()
    assert request(px4, sticks(roll=0.5)) == [] and manual(px4) == []


def test_the_dron_message_tells_the_sticks_px4_took_while_they_are_fresh():
    px4 = FakePx4()
    ulog = flight()
    ulog.topic("manual_control_setpoint")
    ulog.data("manual_control_setpoint", timestamp=29_990_000, valid=True, roll=0.254, pitch=-1.0, yaw=0.0,
              throttle=0.5)  # fmt: skip
    px4.start_stream(ulog)
    px4.wait(0.2)
    assert px4.last("dron")["output"]["manual_control"] == {
        "valid": True, "roll": 0.25, "pitch": -1.0, "yaw": 0.0, "throttle": 0.5}  # fmt: skip
    px4.wait(1.5)
    assert px4.last("dron")["output"]["manual_control"] is None


# --- The mapping and the metrics ------------------------------------------------------------------------------------


def status_msg() -> Path:
    here = REPO / STATUS_MSG
    if here.is_file():
        return here
    told = os.environ.get(STATUS_MSG_ENV)
    if told and Path(told).is_file():
        return Path(told)
    pytest.skip(f"Takip modunun {STATUS_MSG}'si bu ağaçta yok ve {STATUS_MSG_ENV} bir dosya göstermiyor")


def test_the_steps_hold_every_field_of_the_status_message_once():
    text = status_msg().read_text(encoding="utf-8")
    fields = re.findall(r"^\w+(?:\[\d+\])? (\w+)\s*(?:#|$)", text, re.MULTILINE)
    constants = re.findall(r"^uint8 ((?:STATE|CHECK)_\w+) = (\d+)", text, re.MULTILINE)
    placed = [name for names in px4_kopru.STEPS.values() for name in names]
    assert sorted(placed) == sorted(set(fields) - {"timestamp"})
    assert len(placed) == len(set(placed))
    assert [n for n, v in sorted(constants, key=lambda c: int(c[1])) if n.startswith("STATE")] == list(
        px4_kopru.STATE_NAMES
    )
    assert [n for n, v in sorted(constants, key=lambda c: int(c[1])) if n.startswith("CHECK")] == list(
        px4_kopru.CHECK_NAMES
    )


def test_the_stand_in_of_the_status_topic_has_the_fields_of_the_steps():
    names = {name for _, name in AUTO_FOLLOW_FIELDS if not name.startswith("_")} - {"timestamp"}
    assert names == {name for names in px4_kopru.STEPS.values() for name in names}


def test_a_field_the_mode_adds_is_shown_under_other():
    steps = px4_kopru.steps_of({"timestamp": 1, "state": 9, "check_result": 5, "new_field": 2.5, "accept_count": 3})
    assert steps["other"] == {"new_field": 2.5}
    assert steps["state_name"] is None and steps["check_name"] == "CHECK_AGE"
    assert steps["check"] == {"check_result": 5, "accept_count": 3}


def af(t: float, state: int, holds: int = 0, range_est: float = 11.0, active: bool = True) -> dict:
    return {"timestamp": round(t * 1e6), "state": state, "mode_active": active, "hold_request_count": holds,
            "range_est": range_est, "vel_cmd": [1.0, 0.0], "mode_nav_state": 23}  # fmt: skip


def test_the_metrics_count_as_g1_and_the_catalogue_name_them():
    live = Live(px4_kopru.card_parameters())
    states = [1] * 10 + [2] * 5 + [1] * 10 + [2] * 3 + [3] * 2  # two losses (0.1 s and 0.06 s), then Hold asked
    for i, state in enumerate(states):
        t = 100.0 + 0.02 * i
        live.sample("auto_follow_status", af(t, state, holds=1 if state == 3 else 0, range_est=12.0), "ulog_akisi", 0)
        live.sample("vehicle_status", {"timestamp": round(t * 1e6), "nav_state": 23, "arming_state": 2}, "u", 0)
        live.sample("vehicle_attitude", {"timestamp": round(t * 1e6), "q": [math.cos(0.1), 0.0, math.sin(0.1), 0.0]},
                    "u", 0)  # fmt: skip
        live.sample("vehicle_angular_velocity", {"timestamp": round(t * 1e6), "xyz": [0.0, 1.0, 0.0]}, "u", 0)
        live.truth_in_view(t, 1.0 if i % 4 else 0.2, 0.0)  # 3 of every 4 frames at least half in view
        live.truth_distance(t, 11.5)
        live.sample("trajectory_setpoint", {"timestamp": round(t * 1e6), "velocity": [2.0, 0.0, 0.0]}, "u", 0)
        live.sample("vehicle_local_position", {"timestamp": round(t * 1e6), "vx": 1.0, "vy": 0.0, "vz": 0.0}, "u", 0)
    live.count_metrics(0.5)
    m = live.metrics["takip_modu"]
    assert m["lost_count"] == 2
    assert m["lost_max_s"] == pytest.approx(0.1)
    assert m["hold_count"] == 1
    assert m["range_err_m"] == pytest.approx(0.5)
    assert m["tilt_max_deg"] == pytest.approx(11.5, abs=0.05)  # 2 × 0.1 rad pitch
    assert m["rate_max_dps"] == 57
    assert m["in_view_share"] == 73.3  # 8 of the 30 frames (every 4th) below half
    assert live.metrics["dron"] == {"vel_err_median": 1.0, "tilt_max_deg": pytest.approx(11.5, abs=0.05)}
    assert live.truth_counted
    for slot in ("takip_modu", "dron"):
        card = yaml.safe_load((px4_kopru.CATALOGUE / f"{slot}.yaml").read_text(encoding="utf-8"))
        assert set(live.metrics[slot]) == set(card["metrikler"])


def test_without_the_ground_truth_its_metrics_are_empty():
    live = Live({})
    for i in range(10):
        live.sample("auto_follow_status", af(100.0 + 0.02 * i, 1), "ulog_akisi", 0)
    live.count_metrics(0.5)
    assert live.metrics["takip_modu"]["in_view_share"] is None
    assert live.metrics["takip_modu"]["range_err_m"] is None
    assert not live.truth_counted


def test_the_share_in_view_counts_only_while_a_follow_mode_is_on():
    live = Live({})
    for i in range(20):
        t = 100.0 + 0.1 * i
        live.sample("vehicle_status", {"timestamp": round(t * 1e6), "nav_state": 2 if i < 10 else 19,
                                       "arming_state": 2}, "u", 0)  # fmt: skip
        live.truth_in_view(t + 0.01, 0.0 if i < 10 else 1.0, 0.0)
    live.count_metrics(0.5)
    assert live.metrics["takip_modu"]["in_view_share"] == 100.0


def test_a_frame_with_the_person_partly_behind_the_camera_counts_as_not_in_view():
    """sim_kutu_paylas sends an empty box when a part of the person is behind the camera (kutu_paylas.box_of);
    those frames were left out of in_view_share, which ozet counts from gercek_degerler.csv's visible (in 41 real runs
    all 4185 such rows had visible < 0.5). They count as not in view."""
    from gz.msgs10.float_v_pb2 import Float_V

    live = Live({})
    truth = px4_kopru.Truth(live, "x500_kamera_35_0", "insan_izle")
    for i in range(20):
        t = 100.0 + 0.1 * i
        live.sample("vehicle_status", {"timestamp": round(t * 1e6), "nav_state": 23, "arming_state": 2}, "u", 0)
        box = Float_V()
        stamp(box.header.stamp, t + 0.01)
        box.data.extend([] if i % 2 else [10.0, 20.0, 30.0, 40.0, 1.0, 1.0, 0.0, 0.0])
        truth.on_box(box)
    live.count_metrics(time.monotonic())
    assert live.metrics["takip_modu"]["in_view_share"] == 50.0


def test_the_horizontal_distance_of_the_ground_truth_is_drone_body_to_person():
    live = Live({})
    truth = px4_kopru.Truth(live, "x500_kamera_35_0", "insan_izle")
    truth.on_poses(poses(12.0, hip=(13.0, 4.0, 1.0), drone=(1.0, -1.0, 9.0)))
    assert live.distance.items[0] == (12.0, pytest.approx(13.0))


def test_the_option_follows_the_mode():
    live = Live({})
    assert live.option() == "yok"
    for nav_state, option in ((23, "auto_follow"), (19, "follow_target"), (4, "hold"), (2, "yok")):
        live.nav_state = nav_state
        assert live.option() == option
    live.sample("auto_follow_status", af(1.0, 0) | {"mode_nav_state": 24}, "ulog_akisi", 0)
    live.nav_state = 24
    assert live.option() == "auto_follow"


def test_the_heartbeat_tells_the_mode_only_while_the_stream_tells_none():
    live = Live({})
    live.heartbeat(19, True, 10.0)
    assert (live.nav_state, live.armed) == (19, True)
    live.sample("vehicle_status", {"timestamp": 10_500_000, "nav_state": 23, "arming_state": 2}, "u", 0)
    live.heartbeat(4, True, 10.9)
    assert live.nav_state == 23
    live.heartbeat(4, True, 11.6)
    assert live.nav_state == 4


def test_the_custom_modes_of_px4_become_nav_states():
    assert px4_kopru.HEARTBEAT_MODES[(4, 8)] == 19
    assert px4_kopru.HEARTBEAT_MODES[(4, 11)] == 23
    assert px4_kopru.HEARTBEAT_MODES[(4, 3)] == 4


def test_the_listener_text_of_one_message_is_read():
    text = """
TOPIC: auto_follow_status
 auto_follow_status
    timestamp: 73940000 (0.016000 seconds ago)
    los_timestamp: 73936000 (0.020000 seconds ago)
    los_frd: [0.83500, -0.00800, 0.54600]
    mode_active: True
    state: 1
    latency: 28.00000
    range_est: nan
"""
    values = px4_kopru.parse_listener(text)
    assert values["timestamp"] == 73940000 and values["los_timestamp"] == 73936000
    assert values["los_frd"] == [0.835, -0.008, 0.546]
    assert values["mode_active"] is True and values["state"] == 1 and values["latency"] == 28.0
    assert math.isnan(values["range_est"])
    assert px4_kopru.parse_listener("never published\n") is None


def test_the_cards_give_the_parameters_of_each_option():
    cards = px4_kopru.card_parameters()
    assert "AF_VEL_MAX" in cards["takip_modu"]["auto_follow"].names
    assert cards["takip_modu"]["auto_follow"].prefix == "AF_"
    assert "FLW_TGT_DST" in cards["takip_modu"]["follow_target"].names
    assert cards["takip_modu"]["follow_target"].prefix == ""
    assert cards["takip_modu"]["hold"] == px4_kopru.CardParameters()
    assert "MPC_XY_VEL_MAX" in cards["dron"]["px4"].names


def test_the_card_gives_every_parameter_of_the_modes_prefix_after_the_named_ones():
    """The module gets a parameter (AF_YENI) and AF_ENABLE is in PX4: the box's values give them without a line in the
    catalogue, after the catalogue's names (in its order), by name; another prefix's or a missing name is not given."""
    cards = px4_kopru.card_parameters()
    named = list(yaml.safe_load((px4_kopru.CATALOGUE / "takip_modu.yaml").read_text())["options"][0]["params"])
    live = Live(cards)
    live.parameters = {name: 1.0 for name in named if name != "AF_GND_OFS"}  # one name of the card PX4 does not have
    live.parameters |= {"AF_YENI": 0.5, "AF_ENABLE": 1, "AFX_OTHER": 2.0, "MPC_XY_VEL_MAX": 12.0, "FLW_TGT_NEW": 3.0}
    given = list(live.settings("takip_modu", "auto_follow"))
    assert given == [name for name in named if name != "AF_GND_OFS"] + ["AF_ENABLE", "AF_YENI"]
    assert live.settings("takip_modu", "auto_follow")["AF_YENI"] == 0.5
    assert "FLW_TGT_NEW" not in live.settings("takip_modu", "follow_target")  # Follow Target names its parameters
    assert list(live.settings("dron", "px4")) == ["MPC_XY_VEL_MAX"]


def test_the_message_of_a_full_box_stays_under_its_limit():
    """The worst case: every field of the follow mode's topic, Follow Target's three topics, a full series."""
    live = Live(px4_kopru.card_parameters())
    values = {name: (12345.678901 if "[" not in kind else [12345.678901] * int(kind[kind.index("[") + 1 : -1]))
              for kind, name in AUTO_FOLLOW_FIELDS if not name.startswith("_")}  # fmt: skip
    for i in range(px4_kopru.SERIES_MAX + 5):
        live.sample("auto_follow_status", values | {"timestamp": 1_000_000 + 20_000 * i}, "ulog_akisi", 0)
    for topic in px4_kopru.FOLLOW_TARGET_TOPICS:
        live.sample(topic, {"timestamp": 1_000_000, **{f"field_{k}": [123.456789] * 3 for k in range(8)}}, "u", 0)
    # every AF_ of PX4 is on the card (its param_prefix): twice as many as the module's 19 of 06.12
    live.parameters = {f"AF_PARAM_{k}": 12345.678901 for k in range(40)} | {"AF_VEL_MAX": 5.0}
    live.count_metrics(0.0)
    text = px4_kopru.status_text(live.follow_entry(1.0, 0.0, "running", None), px4_kopru.MESSAGE_LIMIT)
    assert len(text.encode()) <= px4_kopru.MESSAGE_LIMIT


def test_a_stream_px4_begins_again_by_itself_is_followed_and_told(tmp_path):
    """sim_kayit starts the logger again; the new logger handles the bridge's last LOGGING_START again and sends a
    new header without being asked (seen 28.11): the bridge reads the new header, asks nothing, tells the hole."""
    folder = tmp_path / "2026-11-28_05-00-00_deneme"
    folder.mkdir()
    (tmp_path / dk.ACTIVE).symlink_to(folder.name)
    px4 = FakePx4(px4_kopru.Record(tmp_path))
    px4.start_stream(flight())
    again = flight(n=10, t0_us=31_000_000)
    for frame in px4.chunks(again, first_sequence=0):
        px4.send(frame)
    assert px4.commands() == [px4_kopru.LOGGING_STOP, px4_kopru.LOGGING_START]
    events = [e for e in dk.read_events(folder / dk.EVENTS) if e.olay == dk.BRIDGE_STARTED]
    assert [round(e.t_sim, 1) for e in events] == [28.5, 30.5]
    assert "kendisi yeniden başlattı" in events[1].not_
    px4.clock.now += 0.2
    px4.bridge.tick()
    assert px4.last("takip_modu")["input"]["los_seq"] == 109  # the samples of the new stream


def test_after_the_logger_starts_again_the_drone_box_has_the_speed_of_the_new_stream():
    """ar2's finding in the trial of 28.11 (52d's bridge): after sim_kayit started the logger again, the speed asked
    of the drone stayed at Hold's last 0 all through AUTO FOLLOW. The new logger numbers its topics anew; the bridge
    must take the new numbers, and trajectory_setpoint's velocity is the follow mode's vel_cmd (z NaN: altitude
    held)."""
    px4 = FakePx4()
    px4.start_stream(flight(n=10))
    again = FakeUlog(start_us=30_500_000)
    for topic in ("trajectory_setpoint", "vehicle_status", "vehicle_local_position", "auto_follow_status"):
        again.topic(topic)  # another order: other msg_ids than the first stream's
    again.header()
    for i in range(10):
        t = 31_000_000 + 20_000 * i
        again.data("vehicle_status", timestamp=t, nav_state=23, arming_state=2)
        again.data("vehicle_local_position", timestamp=t, vx=0.0, vy=3.9, vz=0.0)
        again.data("trajectory_setpoint", timestamp=t, velocity=[0.0, 4.0, math.nan])
        again.data("auto_follow_status", timestamp=t, mode_nav_state=23, mode_active=True, state=1,
                   vel_cmd=[0.0, 4.0], los_seq=500 + i)  # fmt: skip
    px4.t = 31.4
    for frame in px4.chunks(again, first_sequence=0):
        px4.send(frame)
    px4.clock.now += 0.2
    px4.bridge.tick()
    drone = px4.last("dron")
    assert drone["input"]["vel_sp"] == [0.0, 4.0, None]
    assert drone["output"]["speed_sp"] == 4.0 and drone["output"]["speed"] == 3.9
    assert px4.last("takip_modu")["output"]["auto_follow"]["guidance"]["vel_cmd"] == [0.0, 4.0]


def test_a_speed_asked_more_than_a_second_ago_is_not_shown():
    """A trajectory_setpoint that no longer comes (no mode publishes one, or the bridge lost its number) is not shown
    as if it were still asked: the box says nothing (null) rather than an old value."""
    px4 = FakePx4()
    px4.start_stream(flight())
    px4.clock.now += 0.2
    px4.bridge.tick()
    assert px4.last("dron")["output"]["speed_sp"] == 1.5  # its last sample (29.98 s) is 0.22 s old
    px4.wait(1.0)  # no new chunk: 1.22 s old
    drone = px4.last("dron")
    assert drone["input"]["vel_sp"] is None and drone["output"]["speed_sp"] is None


def test_ten_poses_a_second_are_enough_for_the_range_error():
    """Gazebo's pose/info (every link of the world) is taken ten times a second (POSES_PER_S; its Python callback was
    the bridge's second costliest work, 29.11): each sample of the follow mode's topic still finds a ground truth
    MATCH_S near."""
    assert 0.5 / px4_kopru.POSES_PER_S <= px4_kopru.MATCH_S
    live = Live({})
    for i in range(50):
        t = 100.0 + 0.02 * i
        live.sample("auto_follow_status", af(t, 1, range_est=12.0), "ulog_akisi", 0)
        live.sample("vehicle_status", {"timestamp": round(t * 1e6), "nav_state": 23, "arming_state": 2}, "u", 0)
        if i % 5 == 0:  # 10 a second
            live.truth_distance(t + 0.013, 11.0)
    live.count_metrics(0.5)
    assert live.metrics["takip_modu"]["range_err_m"] == pytest.approx(1.0)


# --- Follow Target's late topics (Adım 53t) ---------------------------------------------------------------------------


def logger_px4(folder: Path) -> tuple[object, list[tuple], set[str]]:
    """PX4's client programs as kayit.Px4 runs them: px4-listener knows the topics published, the logger answers."""
    import kayit

    client = kayit.Px4(1, 17, folder, folder)
    calls, published = [], set()

    def run(module, *arguments):
        calls.append((module, *arguments))
        if module == "listener":
            return "TOPIC" if arguments[0] in published else "never published\n"
        if module == "param":
            return {"SDLOG_MODE": "x SDLOG_MODE [1,2] : 0", "SDLOG_BACKEND": "x SDLOG_BACKEND [1,2] : 3"}[arguments[1]]
        return "INFO  [logger] Running in mode: all" if arguments[:1] == ("status",) else ""

    client.run = run
    return client, calls, published


def test_follow_targets_late_topics_start_the_logger_again_once_when_no_trial_records(tmp_path):
    """The logger takes an optional topic only if it is there when it starts (logged_topics.cpp:70-72, 463; a
    LOGGING_START does not make it look again, logger.cpp:598): without sim_kayit the inside of Follow Target was never
    in the stream (ar2, 29.11: output.follow_target null). In Follow Target, its estimator not in the stream, no trial
    recorded: once the topics are there the bridge starts the logger again as sim_kayit does, with PX4's own options
    (no `logger on`), and says so; once."""
    px4 = FakePx4(px4_kopru.Record(tmp_path))
    px4.start_stream(flight(nav_state=px4_kopru.FOLLOW_TARGET))
    client, calls, published = logger_px4(tmp_path)
    late = px4_kopru.LateTopics(px4.bridge, lambda: client)
    late.look()  # Follow Target runs, its estimator not published yet: nothing
    assert ("logger", "stop") not in calls
    published.update({"follow_target_estimator", "follow_target_status"})
    late.look()
    assert ("logger", "stop") in calls and ("logger", "start", "-b", "1000", "-t", "-m", "all") in calls
    assert ("logger", "on") not in calls  # SDLOG_MODE as PX4 has it: the flight's ULog goes on in a second file
    told = [line for line in px4.said if "Follow Target'ın topic'leri geldi" in line]
    assert len(told) == 1 and "kaydedici yeniden başlatıldı" in told[0] and "iki dosya" in told[0]
    calls.clear()
    late.look()
    assert calls == []  # once


def test_while_sim_kayit_records_the_bridge_leaves_the_logger_alone(tmp_path):
    folder = tmp_path / "2026-11-29_01-00-00_deneme"
    folder.mkdir()
    (tmp_path / dk.ACTIVE).symlink_to(folder.name)
    px4 = FakePx4(px4_kopru.Record(tmp_path))
    px4.start_stream(flight(nav_state=px4_kopru.FOLLOW_TARGET))
    client, calls, published = logger_px4(tmp_path)
    published.update({"follow_target_estimator", "follow_target_status"})
    px4_kopru.LateTopics(px4.bridge, lambda: client).look()
    assert calls == []  # sim_kayit starts the logger again itself (kayit.restart_for_late_topics)


def test_outside_follow_target_the_logger_is_left_alone(tmp_path):
    px4 = FakePx4(px4_kopru.Record(tmp_path))
    px4.start_stream(flight())  # AUTO FOLLOW
    client, calls, published = logger_px4(tmp_path)
    published.update({"follow_target_estimator", "follow_target_status"})
    px4_kopru.LateTopics(px4.bridge, lambda: client).look()
    assert calls == []


# --- PX4's mode list (m06 Adım 62, mk 01.12) ------------------------------------------------------------------------
# PX4 v1.17 sends AVAILABLE_MODES only when asked, on the link that asked (mavlink_receiver.cpp:762,
# AVAILABLE_MODES.hpp); QGC asks when it connects, so an interface opened after QGC never got the list (seen
# 01.12). The bridge asks on its own link and puts the list into its Dron message.

REQUEST_MESSAGE = mavutil.mavlink.MAV_CMD_REQUEST_MESSAGE
SET_MESSAGE_INTERVAL = mavutil.mavlink.MAV_CMD_SET_MESSAGE_INTERVAL
EXT1, EXT2, HOLD_MODE, POSITION = 4 << 16 | 11 << 24, 4 << 16 | 12 << 24, 4 << 16 | 3 << 24, 3 << 16
LIST = [(POSITION, "", 1), (HOLD_MODE, "Hold", 0), (EXT1, "AUTO FOLLOW", 0)]


def listed(px4: FakePx4) -> dict | None:
    px4.clock.now += 0.2
    px4.bridge.tick()
    return px4.last("dron")["output"]["available_modes"]


def test_the_mode_list_is_asked_for_on_the_bridges_link_once_px4_talks():
    px4 = FakePx4()
    px4.bridge.tick()
    assert px4.mode_asks() == []  # PX4 not heard yet
    px4.wait(0.2)
    # the monitor of the list once a second on this link (minimal mode has none), then the whole list (param2 0)
    assert px4.mode_asks() == [(SET_MESSAGE_INTERVAL, 435, 1_000_000), (REQUEST_MESSAGE, 435, 0)]
    assert px4.last("dron")["output"]["available_modes"] is None  # nothing before the whole list
    px4.wait(2.0)
    assert len(px4.mode_asks()) == 2  # not asked again while the answer may still come


def test_the_whole_list_goes_to_the_interface_in_the_dron_message():
    px4 = FakePx4()
    px4.wait(0.2)
    px4.send(*px4.modes(LIST))
    modes = listed(px4)
    assert modes["system"] == 1 and modes["seq"] is None
    assert modes["modes"] == [
        {"custom_mode": POSITION, "nav_state": 2, "name": "", "standard_mode": 1, "external": False,
         "selectable": True},
        {"custom_mode": HOLD_MODE, "nav_state": 4, "name": "Hold", "standard_mode": 0, "external": False,
         "selectable": True},
        {"custom_mode": EXT1, "nav_state": 23, "name": "AUTO FOLLOW", "standard_mode": 0, "external": True,
         "selectable": True},
    ]  # fmt: skip
    assert list(px4.last("dron")) == SLOT_KEYS  # a new key of the output, the envelope as it was
    assert any("mod listesi" in line and "AUTO FOLLOW" in line for line in px4.said)
    px4.wait(5.0)
    assert len(px4.mode_asks()) == 2  # a whole list is not asked again by itself


def test_a_list_that_does_not_come_whole_is_asked_again_after_three_seconds():
    px4 = FakePx4()
    px4.wait(0.2)
    px4.send(*px4.modes(LIST)[:2])  # the last one lost
    assert listed(px4) is None
    px4.wait(2.6)
    assert px4.mode_asks()[-1] == (REQUEST_MESSAGE, 435, 0) and len(px4.mode_asks()) == 2
    px4.wait(0.4)
    assert px4.mode_asks().count((REQUEST_MESSAGE, 435, 0)) == 2
    assert px4.mode_asks().count((SET_MESSAGE_INTERVAL, 435, 1_000_000)) == 1  # once a boot
    px4.send(*px4.modes(LIST))
    assert len(listed(px4)["modes"]) == 3


def test_a_new_seq_of_the_monitor_asks_for_the_list_again_and_the_new_list_replaces_the_old():
    px4 = FakePx4()
    px4.wait(0.2)
    px4.send(*px4.modes(LIST))
    px4.send(px4.monitor(4))
    px4.bridge.tick()
    assert px4.mode_asks().count((REQUEST_MESSAGE, 435, 0)) == 2
    px4.send(*px4.modes(LIST))
    px4.send(px4.monitor(4))  # the same seq, a second later
    px4.wait(1.0)
    assert px4.mode_asks().count((REQUEST_MESSAGE, 435, 0)) == 2
    px4.send(px4.monitor(5))  # an external mode registered or left (PX4 counts the changes)
    px4.bridge.tick()
    assert px4.mode_asks().count((REQUEST_MESSAGE, 435, 0)) == 3
    shorter = [(POSITION, "", 1), (HOLD_MODE, "Hold", 0)]
    px4.send(*px4.modes(shorter))
    modes = listed(px4)
    assert [m["custom_mode"] for m in modes["modes"]] == [POSITION, HOLD_MODE] and modes["seq"] == 5


def test_an_external_mode_whose_name_did_not_come_yet_is_asked_for_once_more():
    """PX4 makes the list's stream on the first request; the names of the external modes are gathered in the stream's
    update, which may come after the answer: a selectable external mode without a name (the interface would show
    "Dış mod 1") is asked for again a second later, at most twice."""
    px4 = FakePx4()
    px4.wait(0.2)
    nameless = [(POSITION, "", 1), (EXT1, "", 0)]
    px4.send(*px4.modes(nameless))
    assert listed(px4)["modes"][1]["name"] == ""  # what came is shown meanwhile
    px4.wait(1.2)
    assert px4.mode_asks().count((REQUEST_MESSAGE, 435, 0)) == 2
    px4.send(*px4.modes(nameless))
    px4.wait(1.2)
    assert px4.mode_asks().count((REQUEST_MESSAGE, 435, 0)) == 3
    px4.send(*px4.modes(nameless))
    px4.wait(5.0)
    assert px4.mode_asks().count((REQUEST_MESSAGE, 435, 0)) == 3
    # a mode PX4 says cannot be chosen (not registered) has no name to wait for
    px4 = FakePx4()
    px4.wait(0.2)
    px4.send(*px4.modes([(EXT2, "(Mode not available)", 0)], properties={1: 2}))
    px4.wait(3.0)
    assert listed(px4)["modes"][0]["selectable"] is False
    assert px4.mode_asks().count((REQUEST_MESSAGE, 435, 0)) == 1


def test_a_denied_request_is_tried_again_only_after_thirty_seconds():
    px4 = FakePx4()
    px4.wait(0.2)
    px4.send(px4.ack(REQUEST_MESSAGE, 2))  # DENIED: a PX4 without the list
    px4.wait(29.0)
    assert px4.mode_asks().count((REQUEST_MESSAGE, 435, 0)) == 1
    px4.wait(1.2)
    assert px4.mode_asks().count((REQUEST_MESSAGE, 435, 0)) == 2
    assert sum("mod listesi" in line for line in px4.said) == 1  # said once


def test_px4_started_again_forgets_its_list_and_is_asked_from_the_beginning():
    px4 = FakePx4()
    px4.wait(0.2)
    px4.send(*px4.modes(LIST))
    px4.send(px4.monitor(9))
    px4.bridge.tick()
    px4.send(*px4.modes(LIST))
    assert listed(px4) is not None
    px4.t = 2.0  # PX4 opened again: a build without the follow mode may come
    px4.wait(0.2)
    assert listed(px4) is None
    assert px4.mode_asks()[-2:] == [(SET_MESSAGE_INTERVAL, 435, 1_000_000), (REQUEST_MESSAGE, 435, 0)]
    px4.send(px4.monitor(0))  # the new PX4 counts from 0: a new seq for the bridge as well
    px4.bridge.tick()
    assert px4.mode_asks()[-1] == (REQUEST_MESSAGE, 435, 0) and len(px4.mode_asks()) == 6


def test_modes_of_another_sender_are_not_taken():
    px4 = FakePx4()
    px4.wait(0.2)
    camera = mavutil.mavlink.MAVLink(None, srcSystem=1, srcComponent=100)
    other = mavutil.mavlink.MAVLink(None, srcSystem=2, srcComponent=1)
    for mav in (camera, other):
        px4.send(*[mav.available_modes_encode(3, i, s, c, 0, n.encode()).pack(mav)
                   for i, (c, n, s) in enumerate(LIST, start=1)])  # fmt: skip
    assert listed(px4) is None


def test_a_paused_px4_and_a_closed_bridge_ask_for_nothing():
    px4 = FakePx4()
    px4.wait(0.2)
    px4.send(*px4.modes(LIST[:1], count=3))
    for _ in range(35):  # PX4 falls silent: 3 s later it is not taken as talking (PX4_QUIET_S)
        px4.clock.now += 0.1
        px4.bridge.tick()
    asked = len(px4.mode_asks())
    for _ in range(100):  # 10 s more, nothing from PX4: the incomplete list is not asked for
        px4.clock.now += 0.1
        px4.bridge.tick()
    assert len(px4.mode_asks()) == asked
    px4.bridge.close()
    px4.wait(10.0)
    assert len(px4.mode_asks()) == asked


def test_the_dron_message_with_every_mode_px4_can_have_stays_under_the_limit():
    """NAVIGATION_STATE_MAX (31) modes with names of 34 letters (mode_name is char[35]), beside the Dron box's own
    values; FakePx4.ui checks MESSAGE_LIMIT."""
    px4 = FakePx4()
    px4.wait(0.2)
    rows = [(4 << 16 | (11 + i % 8) << 24 if i < 8 else (i + 1) << 16, "W" * 34, 0) for i in range(31)]
    px4.send(*px4.modes(rows))
    modes = listed(px4)
    assert len(modes["modes"]) == 31 and modes["modes"][0]["name"] == "W" * 34


# --- --px4-yoksa-dur ----------------------------------------------------------------------------------------------


def test_with_px4_yoksa_dur_the_bridge_finishes_once_px4_is_gone():
    px4 = FakePx4()
    there = [True]
    px4.bridge.px4_gone = sim_ortak.Px4Gone(3.0, lambda: there[0])
    px4.start_stream(flight())
    px4.wait(2.0)
    assert not px4.bridge.finished
    there[0] = False
    for _ in range(25):  # PX4 is gone: nothing comes from it, the bridge only ticks
        px4.clock.now += 0.1
        px4.bridge.tick()
    assert not px4.bridge.finished  # 2.5 s
    for _ in range(20):
        px4.clock.now += 0.1
        px4.bridge.tick()
    assert px4.bridge.finished  # main() then closes it as after Ctrl+C
    assert sum("PX4 3 sn'dir çalışmıyor (--px4-yoksa-dur 3)" in line for line in px4.said) == 1


def bridge_whose_px4_is_gone() -> tuple[FakePx4, list[bool]]:
    """A bridge that streamed, whose own PX4 (its number and GZ_PARTITION) has just been missed; what still comes to
    its port is from another sim's PX4 with the same number."""
    px4 = FakePx4()
    there = [True]
    px4.bridge.px4_gone = sim_ortak.Px4Gone(10.0, lambda: there[0])
    px4.start_stream(flight())
    px4.wait(2.0)
    there[0] = False
    for _ in range(15):
        px4.clock.now += 0.1
        px4.bridge.tick()
    assert not px4.bridge.finished
    return px4, there


def test_closing_after_its_px4_is_gone_sends_nothing_to_the_port():
    """Another sim's PX4 with the same number may listen there by then: its stream would be stopped."""
    px4, _ = bridge_whose_px4_is_gone()
    before = len(px4.got)
    px4.bridge.close()
    assert px4.got[before:] == []
    assert not px4.bridge.answer_awaited()  # main() then ends at once
    assert not any("LOGGING_STOP;" in line for line in px4.said)  # no hole: that logger does not run any more
    assert px4.last("takip_modu")["status"] == "off" and px4.last("dron")["status"] == "off"


def test_another_sims_px4_with_the_same_number_is_not_read():
    px4, there = bridge_whose_px4_is_gone()
    before, t = len(px4.got), px4.bridge.t
    px4.t = 0.0  # it has just started
    px4.wait(5.0)
    assert px4.got[before:] == [] and px4.bridge.t == t
    assert not any("PX4 yeniden başladı" in line for line in px4.said)
    assert px4.last("dron")["status"] == "stopped"
    there[0] = True  # its own PX4 started again: read as before
    px4.wait(2.0)
    assert any("PX4 yeniden başladı" in line for line in px4.said)
    assert px4.commands()[-1] == px4_kopru.LOGGING_STOP and px4.bridge.answer_awaited()


def test_without_the_option_the_bridge_waits_for_the_next_px4():
    px4 = FakePx4()
    assert px4.bridge.px4_gone is None
    px4.start_stream(flight())
    px4.clock.now += 60.0
    px4.bridge.tick()
    assert not px4.bridge.finished
