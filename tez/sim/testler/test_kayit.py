"""The recording of a trial (kayit.py, sim_kayit) without a simulation: how it finds PX4 and the Gazebo log among the
running programs (a made-up /proc), what it reads of PX4's answers, how it restarts PX4's logger, the events it notes
on the sim clock, and the world and airframe it relies on (LogRecord in duz_alan.sdf, SDLOG_MODE 0)."""

import argparse
import datetime
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import time
import xml.etree.ElementTree
from pathlib import Path

import pytest
from gz.msgs10.cmd_vel2d_pb2 import CmdVel2D

import deneme_klasoru as dk
import kayit
import ornek_deneme
import ozet
import sahte
import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent
REPO = SIM.parent.parent
# PX4's server.config: the one PX4 gives Gazebo (gz_env.sh), and the same file in the models submodule
SERVER_CONFIGS = [
    REPO / "src" / "modules" / "simulation" / "gz_bridge" / "server.config",
    REPO / "Tools" / "simulation" / "gz" / "server.config",
]


def process(proc: Path, pid: int, arguments: list[str], cwd: Path, exe: Path, environment: dict[str, str]) -> Path:
    """One made-up process in a made-up /proc."""
    entry = proc / str(pid)
    (entry / "fd").mkdir(parents=True)
    (entry / "cmdline").write_bytes(b"\0".join(a.encode() for a in arguments) + b"\0")
    (entry / "environ").write_bytes(b"\0".join(f"{k}={v}".encode() for k, v in environment.items()) + b"\0")
    os.symlink(cwd, entry / "cwd")
    os.symlink(exe, entry / "exe")
    return entry


# --- PX4 ------------------------------------------------------------------------------------------------------------


def test_the_running_px4_is_found_with_its_instance_folder_and_programs(tmp_path):
    proc = tmp_path / "proc"
    build = tmp_path / "build" / "bin"
    process(proc, 100, [str(build / "px4"), "-i", "4", "-d", "-w", "/w"], tmp_path / "w4", build / "px4", {})
    process(proc, 101, [str(build / "px4")], tmp_path / "rootfs", build / "px4", {})
    process(proc, 102, [str(build / "px4-logger"), "--instance", "4", "status"], tmp_path, build / "px4", {})
    process(proc, 103, ["python3", "x.py"], tmp_path, Path("/usr/bin/python3"), {})
    found = kayit.Px4.running(proc)
    assert [(p.pid, p.instance, p.folder.name, p.programs) for p in found] == [
        (101, 0, "rootfs", build),
        (100, 4, "w4", build),
    ]


def test_what_px4_says_is_read():
    assert kayit.parse_param("x   SDLOG_MODE [608,1052] : 0\n", "SDLOG_MODE") == 0.0
    assert kayit.parse_param("x + FLW_TGT_DST [1,2] : 11.4000\n", "FLW_TGT_DST") == 11.4
    assert kayit.parse_param("parameter not found", "SDLOG_MODE") is None
    folder = Path("/w")
    said = "INFO  [logger] Full File Logging Running:\nINFO  [logger] Log file: ./log/2026-11-24/03_01_02.ulg\n"
    assert kayit.parse_log_file(said, folder) == Path("/w/log/2026-11-24/03_01_02.ulg")
    assert kayit.parse_log_file("INFO  [logger] Not logging", folder) is None


@pytest.mark.parametrize(
    ("mode", "backend", "options"),
    [
        (0, 3, ["-b", "1000", "-t", "-m", "all"]),
        (1, 1, ["-b", "1000", "-t", "-e", "-m", "file"]),
        (2, None, ["-b", "1000", "-t", "-f", "-m", "file"]),
        (None, 3, ["-b", "1000", "-t", "-m", "all"]),
        (0, 0, None),
    ],
)
def test_the_logger_starts_again_with_the_options_rc_logging_gives_it(mode, backend, options):
    assert kayit.logger_options(mode, backend) == options


def test_the_logger_is_stopped_started_and_told_to_log_now(tmp_path):
    px4 = kayit.Px4(1, 4, tmp_path, tmp_path)
    calls = []

    def run(module, *arguments):
        calls.append((module, *arguments))
        if module == "param":
            return {"SDLOG_MODE": "x SDLOG_MODE [1,2] : 0", "SDLOG_BACKEND": "x SDLOG_BACKEND [1,2] : 3"}[arguments[1]]
        return "INFO Running in mode: all\nINFO Log file: ./log/a.ulg" if arguments[0] == "status" else ""

    px4.run = run
    done, _ = px4.restart_logger(now=True)
    assert done
    start = ("logger", "start", "-b", "1000", "-t", "-m", "all")
    assert calls[2:] == [("logger", "stop"), start, ("logger", "on"), ("logger", "status")]
    calls.clear()
    px4.restart_logger(now=False, between=lambda: calls.append("arada"))
    assert ("logger", "on") not in calls
    assert calls[2:4] == [("logger", "stop"), "arada"]  # the closed ULogs are counted before a new one can open


def test_a_ulog_that_opens_a_moment_after_logger_on_is_waited_for(tmp_path, monkeypatch):
    """On the ground PX4 opens the ULog ~0.43 s after `logger on` (measured, 12 of 12): asked at once, the recording
    said "PX4 ULog yazmıyor" to its end, while the ULog was being written."""
    clock = {"now": 0.0}
    monkeypatch.setattr(kayit.time, "monotonic", lambda: clock["now"])
    monkeypatch.setattr(kayit.time, "sleep", lambda s: clock.update(now=clock["now"] + s))
    px4 = kayit.Px4(1, 4, tmp_path, tmp_path)
    opens_at = {"s": 0.43}

    def run(module, *arguments):
        if arguments[0] != "status":
            return ""
        log = "\nINFO Log file: ./log/a.ulg" if clock["now"] >= opens_at["s"] else ""
        return "INFO Running in mode: all" + log

    px4.run = run
    done, said = px4.restart_logger(now=True)
    assert done
    assert "Log file: ./log/a.ulg" in said
    assert px4.log_file() == (tmp_path / "log" / "a.ulg").resolve()
    # not told to log now (the bridge): nothing to wait for
    clock["now"] = 0.0
    px4.restart_logger(now=False)
    assert clock["now"] == 0.0
    # a ULog that never opens: the wait ends, and the caller warns
    opens_at["s"] = 1e9
    done, said = px4.restart_logger(now=True)
    assert done
    assert "Log file" not in said
    assert clock["now"] <= kayit.ULOG_OPENS + 0.2


# --- Gazebo and the blocks ------------------------------------------------------------------------------------------


def test_the_gazebo_log_is_the_state_tlog_the_gazebo_of_this_partition_has_open(tmp_path):
    proc = tmp_path / "proc"
    log = tmp_path / "gz" / "log" / "2026-11-24T03:00:00" / "state.tlog"
    log.parent.mkdir(parents=True)
    log.write_bytes(b"")
    other = tmp_path / "other.tlog"
    mine = process(
        proc, 7, ["ruby", "/usr/bin/gz", "sim", "-s"], tmp_path, Path("/usr/bin/ruby"), {"GZ_PARTITION": "k2"}
    )
    os.symlink(log, mine / "fd" / "12")
    theirs = process(proc, 8, ["ruby", "/usr/bin/gz", "sim"], tmp_path, Path("/usr/bin/ruby"), {"GZ_PARTITION": "x"})
    os.symlink(other, theirs / "fd" / "12")
    assert kayit.gazebo_log("k2", proc) == log
    assert kayit.gazebo_log("y", proc) is None


def test_the_gazebo_log_is_found_when_gz_has_renamed_itself_into_one_line(tmp_path):
    proc = tmp_path / "proc"
    log = tmp_path / "state.tlog"
    log.write_bytes(b"")
    mine = process(proc, 7, ["ruby"], tmp_path, Path("/usr/bin/ruby"), {"GZ_PARTITION": "k2"})
    # what the running gz sim of Gazebo Harmonic has in its cmdline: its $0, words and spaces, NULs after
    (mine / "cmdline").write_bytes(b"gz sim -s -r --headless-rendering -v 3 /w/duz_alan.sdf" + b"\0" * 40)
    os.symlink(log, mine / "fd" / "25")
    assert kayit.gazebo_log("k2", proc) == log


def gazebo(proc: Path, pid: int, partition: str, stream: bool) -> None:
    """A made-up "gz sim" that has the plugin of the stream loaded, or not (the world of a measurement)."""
    entry = process(proc, pid, ["gz", "sim", "-s"], proc, Path("/usr/bin/ruby"), {"GZ_PARTITION": partition})
    library = "/p/build/px4_sitl_default/libGstCameraSystem.so" if stream else "/l/libc.so.6"
    (entry / "maps").write_text(f"7f00-7f01 r-xp 00000000 103:05 42    {library}\n", encoding="utf-8")


def test_the_sims_that_send_the_stream_are_counted(tmp_path):
    proc = tmp_path / "proc"
    proc.mkdir()
    assert kayit.stream_senders(proc) == 0
    gazebo(proc, 7, "a", stream=True)
    gazebo(proc, 8, "b", stream=False)  # a measurement: its world has no stream
    process(proc, 9, ["gz", "sim", "-g"], proc, Path("/usr/bin/ruby"), {})  # its window; no maps to read
    process(proc, 10, ["python3", "x.py"], proc, Path("/usr/bin/python3"), {})
    assert kayit.stream_senders(proc) == 1
    gazebo(proc, 11, "c", stream=True)
    assert kayit.stream_senders(proc) == 2


@pytest.mark.parametrize("senders, asked, taken", [
    (1, "yayin", "yayin"), (0, "yayin", "yayin"), (2, "yayin", "tam"), (2, "720p", "720p"), (2, "yok", "yok"),
])  # fmt: skip
def test_with_two_sims_the_video_comes_from_the_recorded_ones_own_camera(senders, asked, taken):
    video, why = kayit.unmixed_video(asked, senders, 5600)
    assert video == taken
    assert (why is not None) == (asked != taken)
    if why is not None:
        assert "5600" in why and "--video tam" in why


def test_a_second_sim_opened_during_the_recording_is_said_once_and_stays_a_warning(tmp_path):
    px4 = kayit.Px4(1, 0, tmp_path, tmp_path)
    said: list[str] = []
    recording = kayit.Recording(tmp_path, arguments(), px4, said.append)
    recording.on_clock(sahte.clock(10.0))
    state = kayit.RecordState(recording, started=100.0, t_start=10.0)
    mixed = "başka bir sim de görüntüsünü UDP 5600'e yolluyor: videoda iki görüntü karışık"
    recording.look_for_another_stream(1)
    assert not said and mixed not in state.entry(100.5)["warnings"]
    recording.look_for_another_stream(2)
    recording.look_for_another_stream(2)
    recording.look_for_another_stream(1)  # closed again: what was written stays mixed
    assert len(said) == 1 and said[0].startswith("UYARI: ") and mixed in said[0]
    assert mixed in state.entry(101.0)["warnings"]
    assert [(e.kaynak, e.olay) for e in recording.pending] == [("kayit", "video karıştı")]

    own = kayit.Recording(tmp_path, arguments("tam"), px4, said.append)
    own.on_clock(sahte.clock(10.0))
    own.look_for_another_stream(2)  # its frames do not come from the port
    assert len(said) == 1 and not own.pending


def test_the_arguments_of_a_process_are_read_with_nuls_or_as_one_renamed_line():
    assert kayit.command_line(b"python3\0x.py\0--a\0") == ["python3", "x.py", "--a"]
    assert kayit.command_line(b"gz sim -s w.sdf\0\0\0") == ["gz", "sim", "-s", "w.sdf"]
    assert kayit.command_line(b"") == []


def test_the_logger_starts_again_once_a_late_topic_of_the_follow_mode_appears(tmp_path):
    (tmp_path / dk.TERMINAL).mkdir()
    px4 = kayit.Px4(1, 4, tmp_path, tmp_path)
    published = set()
    calls = []

    def run(module, *arguments):
        calls.append((module, *arguments))
        if module == "listener":
            return "TOPIC: x" if arguments[0] in published else "never published\n"
        if module == "param":
            return {"SDLOG_MODE": "x SDLOG_MODE [1,2] : 0", "SDLOG_BACKEND": "x SDLOG_BACKEND [1,2] : 3"}[arguments[1]]
        if arguments[0] == "status":
            return "INFO  [logger] Running in mode: all\nINFO  [logger] Log file: ./log/2026-11-27/14_20_00.ulg\n"
        return ""

    px4.run = run
    recording = kayit.Recording(tmp_path, None, px4, print)
    recording.on_clock(sahte.clock(78.5))
    late = list(kayit.LATE_TOPICS)
    assert kayit.restart_for_late_topics(px4, late, recording) == late  # not there yet: the logger is left alone
    assert ("logger", "stop") not in calls
    published.add("follow_target_estimator")  # Follow Target has started its estimator
    assert kayit.restart_for_late_topics(px4, late, recording) == ["follow_target_status"]
    assert ("logger", "stop") in calls
    assert ("logger", "on") in calls
    recording.flush()
    (event,) = dk.read_events(tmp_path / dk.EVENTS)
    assert (event.t_sim, event.kaynak) == (78.5, "kayit")
    assert event.olay.startswith("PX4 kaydedicisi yeniden başlatıldı")
    assert event.not_ == "follow_target_estimator; 14_20_00.ulg"
    assert "logger" in (tmp_path / dk.TERMINAL / "px4_logger.txt").read_text()


def test_the_block_programs_of_this_partition_go_into_the_card(tmp_path):
    proc = tmp_path / "proc"
    python = Path("/usr/bin/python3")
    env = {"GZ_PARTITION": "k2"}
    process(proc, 10, ["python3", "/r/tez/sim/yon_paylas.py", "--dron", "x500_kamera_35_4"], tmp_path, python, env)
    process(proc, 11, ["python3", "/r/tez/sim/konum_paylas.py"], tmp_path, python, env)
    process(proc, 12, ["python3", "/r/tez/sim/yon_paylas.py"], tmp_path, python, {"GZ_PARTITION": "x"})
    blocks = kayit.block_programs("k2", proc)
    assert blocks == {
        "yon_kaynagi": [
            {
                "ad": "sim_yon_paylas",
                "program": "/r/tez/sim/yon_paylas.py",
                "argumanlar": ["--dron", "x500_kamera_35_4"],
            }
        ],
        "konum_kaynagi": [{"ad": "sim_konum_paylas", "program": "/r/tez/sim/konum_paylas.py", "argumanlar": []}],
    }


@pytest.mark.parametrize(
    ("told", "where"),
    [
        ("takip_testi duz %35", ("takip_testi", "duz")),
        ("takip_testi - %0", ("takip_testi", "")),
        ("takip_testi donus başına gidiyor", ("takip_testi", "başına gidiyor")),
        ("rota yok", ("", "")),
        ("başka bir şey anlatıyor", None),
    ],
)
def test_what_the_plugin_of_the_person_tells_becomes_a_route_and_a_section(told, where):
    assert kayit.route_event(told) == where


def test_the_events_of_gazebo_are_noted_at_the_latest_sim_time(tmp_path):
    recording = kayit.Recording(tmp_path, None, None, print)
    recording.on_route_command(sahte.text("takip_testi"))  # no sim time yet: not noted
    recording.on_clock(sahte.clock(41.5))
    recording.on_route_command(sahte.text("takip_testi"))
    recording.on_route_state(sahte.text("takip_testi duz %1"))
    recording.on_route_state(sahte.text("takip_testi duz %2"))  # the same section: not noted again
    recording.on_clock(sahte.clock(80.25))
    recording.on_route_state(sahte.text("rota yok"))
    recording.flush()
    events = dk.read_events(tmp_path / dk.EVENTS)
    assert [(e.t_sim, e.kaynak, e.olay) for e in events] == [
        (41.5, "gazebo", "komut: rota takip_testi"),
        (41.5, "gazebo", "rota: takip_testi, bölüm duz"),
        (80.25, "gazebo", "rota: bitti ya da yok"),
    ]


def test_a_person_driven_by_the_keys_of_the_interface_is_noted_once_and_when_they_stop(tmp_path, monkeypatch):
    """The interface sends cmd_yon, the record knew only cmd_vel: in the events the route ended without a reason."""
    recording = kayit.Recording(tmp_path, None, None, print)
    wall = [100.0]
    monkeypatch.setattr(kayit.time, "monotonic", lambda: wall[0])

    def key(t: float, speed: float) -> None:
        wall[0] = 100.0 + t
        recording.on_clock(sahte.clock(40.0 + t))
        recording.on_person_direction(CmdVel2D(velocity=speed, theta=0.5))

    key(0.0, 0.0)  # a key let go that was not down: nothing
    for t in (1.0, 1.2, 1.4):
        key(t, 1.4)
    key(1.6, 0.0)
    key(1.8, float("nan"))
    key(9.0, 3.5)
    recording.flush()
    assert [(e.t_sim, e.olay) for e in dk.read_events(tmp_path / dk.EVENTS)] == [
        (41.0, "komut: insan elle yönetiliyor (cmd_yon)"),
        (41.6, "komut: insan dur (cmd_yon 0)"),
        (49.0, "komut: insan elle yönetiliyor (cmd_yon)"),
    ]


def test_the_speed_of_the_simulation_comes_from_its_clock(tmp_path, monkeypatch):
    recording = kayit.Recording(tmp_path, None, None, print)
    wall = iter([100.0, 101.0, 102.0, 103.0])
    monkeypatch.setattr(kayit.time, "monotonic", lambda: next(wall))
    for t in (10.0, 10.9, 11.8):
        recording.on_clock(sahte.clock(t))
    assert recording.speed() == pytest.approx(0.9)
    recording.on_clock(sahte.clock(1.0))  # the time went back: the simulation was started again
    assert recording.restarted


def test_sim_kayit_listens_to_every_command_the_person_takes(tmp_path, monkeypatch):
    """The topic of the keys was not listened to; a test of the handler alone does not see that."""
    heard = {}

    def subscribed(kind, topic, callback):
        heard[topic] = (kind, callback)
        if topic == sim_ortak.clock_topic("duz_alan"):
            callback(sahte.clock(10.0))

    class CardTimeError(Exception):
        pass

    def stop(*arguments):
        raise CardTimeError  # it listens by now; no PX4 is asked for anything

    monkeypatch.setattr(kayit.Px4, "running", staticmethod(lambda proc=None: [kayit.Px4(1, 0, tmp_path, tmp_path)]))
    monkeypatch.setattr(kayit, "Node", lambda: sahte.FakeNode(subscribed))
    monkeypatch.setattr(kayit, "first_card", stop)
    monkeypatch.setattr("sys.argv", ["sim_kayit", "--dunya", "duz_alan", "--kok", str(tmp_path / "denemeler")])
    saved = {n: signal.getsignal(n) for n in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    try:
        with pytest.raises(CardTimeError):
            kayit.main()
    finally:
        for number, handler in saved.items():
            signal.signal(number, handler)
    kinds = {"rota": kayit.StringMsg, "cmd_vel": kayit.Twist, "cmd_yon": CmdVel2D}
    for what, kind in kinds.items():
        assert heard[sim_ortak.person_topic(what)][0] is kind, what
    recording = heard[sim_ortak.person_topic("cmd_yon")][1].__self__
    heard[sim_ortak.person_topic("cmd_yon")][1](CmdVel2D(velocity=1.5, theta=0.0))
    assert recording.pending[-1].olay == "komut: insan elle yönetiliyor (cmd_yon)"


def test_when_the_sim_clock_goes_back_the_record_keeps_the_last_time_before_it(tmp_path, monkeypatch):
    """The world was reset while PX4 ran: the card had an end before its beginning and a mean speed of -5.87."""
    recording = kayit.Recording(tmp_path, None, None, print)
    wall = [0.0]
    monkeypatch.setattr(kayit.time, "monotonic", lambda: wall[0])
    for i in range(101):
        wall[0] = 0.5 * i
        recording.on_clock(sahte.clock(300.0 + 0.5 * i))
        recording.on_camera(sahte.camera_info(300.0 + 0.5 * i))
    for i in range(1, 5):
        wall[0] = 50.0 + i
        recording.on_clock(sahte.clock(0.4 * i))
        recording.on_camera(sahte.camera_info(0.4 * i))
    recording.note("kayit", "kayıt durdu", "sim yeniden başladı")
    recording.flush()
    assert recording.restarted and recording.t_sim == 350.0
    assert recording.speed() == pytest.approx(1.0)
    assert dk.read_events(tmp_path / dk.EVENTS)[-1].t_sim == 350.0
    assert recording.gazebo_frames(300.0, 350.0, 0.0) == 101


def test_the_card_and_the_summary_tell_the_same_route(tmp_path):
    """The walk to where the route begins was part of the route in the card, as it was in the summary."""
    walked = ornek_deneme.flight(tmp_path, "uzak", walk=ornek_deneme.WALK_S)
    again = ornek_deneme.make(tmp_path, "yeniden", minute=1)
    ornek_deneme.restart_route(again, at=7.0, walk=1.0, percent=0)
    before = ornek_deneme.make(tmp_path, "eski", minute=2)  # a record of before the percent column
    ornek_deneme.read_rows(before).drop(columns="progress").to_csv(before / dk.TRUTH, index=False)
    told = ornek_deneme.make(
        tmp_path, "komutla", minute=3, events=(dk.Event(6.49, "gazebo", "komut: rota takip_testi"),)
    )
    rows = ornek_deneme.read_rows(told)  # the person stands where the route begins; started again there at 6.5
    rows.loc[rows.t.between(5.0, 7.0), "progress"] = "0"
    rows.to_csv(told / dk.TRUTH, index=False)
    for folder, start in ((walked, 19.0), (again, 8.0), (before, 5.0), (told, 6.5)):
        route = ozet.write_summary(folder)["rota"]
        assert kayit.route_span(folder / dk.TRUTH) == (route["ad"], route["basi_sim_s"], route["sonu_sim_s"])
        assert route["basi_sim_s"] == start, folder.name
    assert kayit.route_span(tmp_path / "yok.csv") == (None, None, None)


def test_the_height_of_the_person_comes_from_the_plugin_or_is_the_default():
    assert kayit.person_height(1.853)[0] == 1.853
    height, source = kayit.person_height(None)
    assert height == sim_ortak.PERSON_HEIGHT == 1.72
    assert source.startswith("varsayılan") and "/model/insan/boy" in source


def test_the_recipe_of_the_vision_chain_fills_the_model_and_its_sha256():
    card = {"bloklar": {"vision_zinciri": {}}, "yazilim": {"vision": None}}
    recipe = {
        "ad": "ground_truth",
        "algilayici": {"model": "~/modeller/v0.2.onnx", "sha256": "ab" * 32, "guven": 0.25},
        "vision_commit": "91cf65a",
    }
    kayit.merge_recipe(card, recipe)
    chain = card["bloklar"]["vision_zinciri"]
    assert chain["tarif"] == "ground_truth"
    assert chain["model"] == {"dosya": "~/modeller/v0.2.onnx", "sha256": "ab" * 32}
    assert chain["guven_esigi"] == 0.25
    assert card["yazilim"]["vision"] == {"commit": "91cf65a"}


def m12_recipe(settings: dict, detector_block: dict) -> dict:
    """tarif.yaml of a record folder as the Vision chain writes it (Vision src/vision/zincir/ana.py, tarif_kaydi and
    blok_bilgisi): the settings that ran under "tarif", each block's name with its file and full sha256 under
    "bloklar"."""
    return {
        "tarif": settings,
        "dosyalar": {"tarif": f"/v/config/tarifler/{settings['ad']}.yaml", "profil": "/v/config/profiller/sim.yaml"},
        "bloklar": {"algilayici": detector_block, "hedef_secici": {"ad": "en_guvenli"}, "pikselden_yon": {"ad": "m10"}},
        "vision_commit": "b9d26f8",
        "baslangic_duvar": "2026-12-01T21:00:00",
        "baslangic_kaynak_saati": 12.5,
    }


def test_the_recipe_the_vision_chain_writes_gives_the_card_the_name_of_its_preset():
    """With the chain's own tarif.yaml the card got the whole "tarif" mapping where the name of the preset
    belongs, so the interface's Kayıtlar showed "—" and replaying from the record did not find the preset."""
    card = {"bloklar": {"vision_zinciri": {}}, "yazilim": {"vision": None}}
    settings = {
        "ad": "v02_onnx",
        "profil": "sim",
        "kip": "golge",
        "algilayici": {
            "tur": "opencv_onnx",
            "model": "~/auto-follow-modeller/v0.2_384x640.onnx",
            "giris": [384, 640],
            "guven": 0.25,
        },
    }
    model = {"ad": "opencv_onnx", "dosya": "/home/u/auto-follow-modeller/v0.2_384x640.onnx", "sha256": "cd" * 32}
    kayit.merge_recipe(card, m12_recipe(settings, model))
    chain = card["bloklar"]["vision_zinciri"]
    assert chain["tarif"] == "v02_onnx"
    assert chain["model"] == {"dosya": "/home/u/auto-follow-modeller/v0.2_384x640.onnx", "sha256": "cd" * 32}
    assert chain["guven_esigi"] == 0.25
    assert card["yazilim"]["vision"] == {"commit": "b9d26f8"}


def test_the_ground_truth_preset_has_no_model_file():
    card = {"bloklar": {"vision_zinciri": {}}, "yazilim": {"vision": None}}
    settings = {
        "ad": "ground_truth",
        "profil": "sim",
        "kip": "golge",
        "algilayici": {"tur": "kusursuz_kutu", "gorunen_esigi": 0.5},
    }
    kayit.merge_recipe(card, m12_recipe(settings, {"ad": "kusursuz_kutu"}))
    chain = card["bloklar"]["vision_zinciri"]
    assert chain["tarif"] == "ground_truth"
    assert chain["model"] == {"dosya": None, "sha256": None}
    assert chain["guven_esigi"] is None


# --- The world and the airframe -------------------------------------------------------------------------------------


def systems(plugins: list[xml.etree.ElementTree.Element]) -> list[tuple[str, str, tuple]]:
    """(filename, name, what is inside) of every system."""
    return [(p.get("filename"), p.get("name"), tuple((c.tag, (c.text or "").strip()) for c in p)) for p in plugins]


@pytest.mark.parametrize("config", SERVER_CONFIGS, ids=lambda p: str(p.relative_to(REPO)))
def test_the_world_has_every_system_of_px4s_server_config_with_the_same_settings(config):
    """A world with a system of its own (LogRecord) gets none of server.config: if one were missing, a sensor of the
    drone would quietly not work."""
    world = xml.etree.ElementTree.parse(SIM / "worlds" / f"{sim_ortak.WORLD}.sdf").getroot().find("world")
    in_world = systems(world.findall("plugin"))
    in_config = systems(xml.etree.ElementTree.parse(config).getroot().findall("plugins/plugin"))
    assert len(in_config) == 13
    camera = ("libGstCameraSystem.so", "custom::GstCameraSystem", ())
    assert camera in in_config
    # the one setting the world adds: QGroundControl's video to the broadcast address (kamera_kaydi.py records it)
    expected = [(*camera[:2], (("udpHost", "127.255.255.255"),)) if s == camera else s for s in in_config]
    assert in_world[: len(in_config)] == expected  # all of them, in their order, with their settings
    assert in_world[len(in_config) :] == [("gz-sim-log-system", "gz::sim::systems::LogRecord", ())]


def test_the_log_of_the_world_gets_a_new_folder_every_session():
    world = (SIM / "worlds" / f"{sim_ortak.WORLD}.sdf").read_text(encoding="utf-8-sig")
    assert "<record_path>" not in world  # no fixed path: the next session would write over it


def test_the_airframe_logs_only_while_armed():
    airframe = (SIM / "airframes" / "22001_gz_x500_kamera_35").read_text()
    assert re.search(r"^param set-default SDLOG_MODE 0$", airframe, re.MULTILINE)


# --- The live state of the box Kayıt, the stream delay and the list of the slots (Adım 51) ---------------------------


def write(path: Path, size: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * size)
    return path


def arguments(video: str = "yayin") -> argparse.Namespace:
    return argparse.Namespace(video=video, video_portu=5600, dunya="duz_alan", dron="x500_kamera_35_0", amac=None)


def test_the_files_of_the_trial_and_their_sizes(tmp_path):
    ulog = write(tmp_path / "px4" / "log" / "a.ulg", 1_500_000)
    write(tmp_path / dk.TRUTH, 250_000)
    write(tmp_path / dk.EVENTS, 1000)
    files = kayit.recorded_files(tmp_path, ulog)
    assert files == {
        dk.ULOG: 1.5, dk.VIDEO: None, dk.TRUTH: 0.25, dk.EVENTS: 0.001, dk.DETECTIONS: None, dk.LOS: None
    }  # fmt: skip
    assert kayit.recorded_files(tmp_path, None)[dk.ULOG] is None


def test_the_live_state_of_the_record_and_its_warnings(tmp_path):
    """Twice a second: recording, how long, which files with how many MB; a file that stops growing is a warning in
    Turkish (here the video: its frames do not come), and so is a recorder that died."""
    px4 = kayit.Px4(1, 0, tmp_path, tmp_path)
    px4.log_file_seen = write(tmp_path / "log" / "a.ulg", 100)
    recording = kayit.Recording(tmp_path, arguments(), px4, print)
    recording.on_clock(sahte.clock(10.0))
    state = kayit.RecordState(recording, started=100.0, t_start=10.0)
    for name in (dk.TRUTH, dk.FRAMES, dk.EVENTS):
        write(tmp_path / name, 100)
    entry = state.entry(101.0)
    assert (entry["slot"], entry["option"], entry["program"], entry["status"]) == (
        "kayit",
        "yayin",
        "sim_kayit",
        "running",
    )
    assert entry["output"]["recording"] is True and entry["output"]["folder"] == tmp_path.name
    assert entry["output"]["files"][dk.ULOG] == 0.0001 and entry["warnings"] == []
    # 6 s later the ground truth and the ULog have grown, the frames of the video have not
    recording.on_clock(sahte.clock(16.0))
    write(tmp_path / dk.TRUTH, 200)
    write(px4.log_file_seen, 300)
    entry = state.entry(107.0)
    assert entry["status"] == "warning"
    assert entry["warnings"] == [
        "video yayını gelmiyor: 6 sn'dir yeni kare yok (GstCameraSystem UDP 5600'e yolluyor mu?)"
    ]
    assert entry["reason"] == entry["warnings"][0]
    assert entry["output"]["duration_s"] == 6.0 and entry["metrikler"]["duration_s"] == 6.0
    assert entry["metrikler"]["files_ok"] == 3  # px4.ulg, gercek_degerler.csv, olaylar.txt (not yet the video, card)

    class Dead:
        def poll(self):
            return 1

    recording.children["kamera"] = Dead()
    assert "kamera kaydedicisi kapandı (terminal/kamera.txt)" in state.entry(107.5)["warnings"]
    final = state.entry(108.0, "off", "kayıt bitti")
    assert final["status"] == "off" and final["output"]["recording"] is False
    assert len(sim_ortak.status_text(final).encode()) <= sim_ortak.STATUS_LIMIT


def test_without_a_video_no_video_warning_and_without_a_ulog_a_warning(tmp_path):
    px4 = kayit.Px4(1, 0, tmp_path, tmp_path)
    recording = kayit.Recording(tmp_path, arguments("yok"), px4, print)
    state = kayit.RecordState(recording, started=100.0, t_start=0.0)
    entry = state.entry(120.0)
    assert entry["warnings"][0] == "PX4 ULog yazmıyor (px4_logger.txt'ye bak)"
    assert not any("video" in w for w in entry["warnings"])


@pytest.mark.parametrize(
    ("video", "delay"), [("yayin", 60.0), ("720p", 0.0), ("1080p", 0.0), ("tam", 0.0), ("yok", None)]
)
def test_the_stream_delay_of_the_card(video, delay):
    ms, source = dk.stream_delay(video)
    assert ms == delay and source


def test_the_card_tells_the_slots_by_the_names_of_the_catalogues(tmp_path):
    """Without the status of the Vision chain its six slots are "yok"; the SİM slots from what the record knows and
    from the live state of the other scripts (with their settings)."""
    card = {
        "bloklar": {"takipci": {"ad": "Follow Target"}},
        "sim": {"dunya": "duz_alan", "rota": "takip_testi", "insan_boyu_m": 1.85},
    }
    sim = kayit.SimStates()
    message = sim_ortak.status_entry(
        "sim_konum_paylas", 5.0, "konum_kaynagi", "sim_konum_paylas", "konum_paylas.py", "running",
        ayarlar={"hata": 3.0, "tohum": 7},
    )  # fmt: skip
    sim.on_message(sahte.text(sim_ortak.status_text(message)))
    sim.on_message(sahte.text("bozuk {"))  # not JSON: left
    vision = kayit.VisionStatus(0)
    slots = kayit.slot_list(card, arguments("720p"), vision, sim, {})
    assert list(slots) == list(kayit.SLOTS)  # the 13 slots in the order of the pipeline
    for slot in kayit.SLOTS[:6]:
        assert slots[slot]["option"] == "yok" and "gelmedi" in slots[slot]["kaynak"]
    assert slots["takip_modu"]["option"] == "follow_target"
    assert slots["dron"]["option"] == "px4"
    assert slots["dunya_insan"] == {
        "option": "duz_alan",
        "name": None,
        "kaynak": "kayıt",
        "ayarlar": {"insan_boyu": 1.85},
    }
    assert slots["rota"]["option"] == "takip_testi"
    assert slots["ground_truth"]["option"] == "kapali"
    assert slots["kayit"]["option"] == "720p"
    assert slots["konum_kaynagi"]["option"] == "sim_konum_paylas"
    assert slots["konum_kaynagi"]["ayarlar"] == {"hata": 3.0, "tohum": 7}


def test_the_vision_slots_come_from_its_status_on_a_port_of_their_own():
    """The chain's status version 2 sent to the port of sim_kayit (the interface keeps 5610): the option of every
    slot; a slot whose option changed during the trial says so."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    vision = kayit.VisionStatus(port)
    assert vision.reason is None

    def packet(detector: str) -> bytes:
        slots = [{"slot": s, "option": "x", "name": None, "ayarlar": {}} for s in kayit.SLOTS[:6]]
        slots[1] = {"slot": "algilayici", "option": detector, "name": "yolov8s.onnx@3f2a", "ayarlar": {"guven": 0.25}}
        return json.dumps({"surum": 2, "yuvalar": slots}).encode()

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as chain:
        chain.sendto(packet("kusursuz_kutu"), ("127.0.0.1", port))
        chain.sendto(b"not json", ("127.0.0.1", port))
        chain.sendto(json.dumps({"surum": 1}).encode(), ("127.0.0.1", port))  # version 1: no slots
        chain.sendto(packet("opencv_onnx"), ("127.0.0.1", port))
    for _ in range(50):
        vision.poll()
        if vision.packets == 4:
            break
        time.sleep(0.01)
    vision.close()
    assert vision.packets == 4
    slots = kayit.slot_list({}, arguments(), vision, kayit.SimStates(), {})
    detector = slots["algilayici"]
    assert (detector["option"], detector["name"], detector["ayarlar"]) == (
        "opencv_onnx",
        "yolov8s.onnx@3f2a",
        {"guven": 0.25},
    )
    assert detector["degisti"] == ["kusursuz_kutu", "opencv_onnx"]
    assert slots["kare_kaynagi"]["kaynak"] == f"Vision durumu (UDP {port})"


def test_a_port_already_taken_is_said_not_stolen():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as taken:
        taken.bind(("127.0.0.1", 0))
        vision = kayit.VisionStatus(taken.getsockname()[1])
        assert vision.reason and "kullanımda" in vision.reason
        vision.poll()
        vision.close()


# --- The ending of a recording when its terminal is gone (Adım 53) -----------------------------------------


class GoneTerminal:
    """print() to a terminal whose window was closed: OSError 5 (shown with a pseudo terminal)."""

    def __init__(self) -> None:
        self.tried = 0

    def __call__(self, text: str) -> None:
        self.tried += 1
        raise OSError(5, "Input/output error")


def fake_px4(folder: Path) -> tuple[kayit.Px4, list[tuple]]:
    """A PX4 whose logger writes log/b.ulg; every command it is given, in order."""
    write(folder / "log" / "b.ulg", 2000)
    px4 = kayit.Px4(os.getpid(), 0, folder, folder)
    calls = []

    def run(module, *arguments):
        calls.append((module, *arguments))
        if module == "param":
            return {"SDLOG_MODE": "x SDLOG_MODE [1,2] : 0", "SDLOG_BACKEND": "x SDLOG_BACKEND [1,2] : 3"}[arguments[1]]
        return "INFO  [logger] Running in mode: all" if arguments[:1] == ("status",) else ""

    px4.run = run
    return px4, calls


def test_the_recording_ends_whole_when_its_terminal_has_closed(tmp_path):
    """The window of sim_kayit closed (SIGHUP): every print fails, but the ending runs to its end: the logger is
    started again (PX4 back to logging from arming to disarming), the ULog is put into the folder, the card says
    "bitti", the link aktif is gone, and what it would have printed is in terminal/sim_kayit.txt."""
    root = tmp_path / "denemeler"
    folder = dk.new_folder(root, "deneme", datetime.datetime(2026, 11, 29, 1, 0, 0))
    px4, calls = fake_px4(tmp_path / "px4")
    (tmp_path / "proc").mkdir()  # no Gazebo, no block program runs
    terminal = GoneTerminal()
    screen = kayit.Screen(terminal)
    screen.keep(folder / dk.TERMINAL / kayit.SCREEN_FILE)
    recording = kayit.Recording(folder, arguments(), px4, screen)
    recording.on_clock(sahte.clock(30.0))
    card = kayit.first_card(folder, argparse.Namespace(**vars(arguments()), kok=root), px4, datetime.datetime.now())
    dk.write_card(folder, card)
    (root / dk.ACTIVE).symlink_to(folder.name)
    state = kayit.RecordState(recording, time.monotonic(), 30.0)
    told = []
    kayit.close_recording(
        recording, card, state, kayit.VisionStatus(0), told.append, set(), "terminal kapandı", root / dk.ACTIVE,
        proc=tmp_path / "proc", summarize_with=lambda folder, say: say("özet"),
    )  # fmt: skip
    assert terminal.tried == 1  # once it failed, the terminal is not tried again
    assert ("logger", "stop") in calls and ("logger", "start", "-b", "1000", "-t", "-m", "all") in calls
    assert (folder / dk.ULOG).is_file()
    assert dk.read_card(folder)["deneme"]["durum"] == "bitti"
    assert not (root / dk.ACTIVE).is_symlink()
    said = (folder / dk.TERMINAL / kayit.SCREEN_FILE).read_text(encoding="utf-8")
    assert "Kayıt duruyor (terminal kapandı)" in said and "Kayıt bitti" in said and "özet" in said
    assert [entry["status"] for entry in told] == ["off", "off"]


def test_a_step_of_the_ending_that_fails_does_not_stop_the_others(tmp_path):
    """Even if the recorders cannot be stopped, the logger has been started again and the card is written."""
    root = tmp_path / "denemeler"
    folder = dk.new_folder(root, "deneme", datetime.datetime(2026, 11, 29, 1, 0, 0))
    px4, calls = fake_px4(tmp_path / "px4")
    (tmp_path / "proc").mkdir()  # no Gazebo, no block program runs
    recording = kayit.Recording(folder, arguments(), px4, print)
    recording.on_clock(sahte.clock(30.0))

    def broken() -> None:
        raise RuntimeError("bozuk")

    recording.stop_children = broken
    card = kayit.first_card(folder, argparse.Namespace(**vars(arguments()), kok=root), px4, datetime.datetime.now())
    state = kayit.RecordState(recording, time.monotonic(), 30.0)
    kayit.close_recording(
        recording, card, state, kayit.VisionStatus(0), lambda entry: None, set(), "Ctrl+C", root / dk.ACTIVE,
        proc=tmp_path / "proc", summarize_with=lambda folder, say: None,
    )  # fmt: skip
    assert ("logger", "start", "-b", "1000", "-t", "-m", "all") in calls
    assert dk.read_card(folder)["deneme"]["durum"] == "bitti"


def test_after_the_late_restart_of_the_logger_the_live_state_follows_the_new_ulog(tmp_path):
    """Follow Target's topics come late, the logger is started again and writes a second ULog; the
    live state went on watching the first, closed one: "PX4 ULog'u N sn'dir büyümüyor" until the end, and its MB."""
    (tmp_path / dk.TERMINAL).mkdir()
    logs = tmp_path / "log"
    current = {"file": "a.ulg"}
    published = set()
    write(logs / "a.ulg", 100)
    px4 = kayit.Px4(1, 0, tmp_path, tmp_path)

    def run(module, *a):
        if module == "listener":
            return "TOPIC" if a[0] in published else "never published\n"
        if module == "param":
            return {"SDLOG_MODE": "x SDLOG_MODE [1,2] : 0", "SDLOG_BACKEND": "x SDLOG_BACKEND [1,2] : 3"}[a[1]]
        if module == "logger" and a[0] == "start":
            current["file"] = "b.ulg"
            write(logs / "b.ulg", 10)
        if a and a[0] == "status":
            return f"INFO Running in mode: all\nINFO Log file: ./log/{current['file']}\n"
        return ""

    px4.run = run
    px4.log_file_seen = px4.log_file()
    recording = kayit.Recording(tmp_path, arguments("yok"), px4, print)
    recording.on_clock(sahte.clock(10.0))
    state = kayit.RecordState(recording, started=100.0, t_start=10.0)
    write(tmp_path / dk.TRUTH, 100)
    write(tmp_path / dk.EVENTS, 10)
    assert state.entry(101.0)["status"] == "running"
    published.add("follow_target_estimator")
    kayit.restart_for_late_topics(px4, list(kayit.LATE_TOPICS), recording)
    assert px4.log_file_seen == logs / "b.ulg"
    for now, size in ((103.0, 5000), (109.0, 90000)):
        write(logs / "b.ulg", size)
        write(tmp_path / dk.TRUTH, int(now * 100))
        entry = state.entry(now)
        assert entry["status"] == "running" and entry["warnings"] == [], now
        assert entry["output"]["files"][dk.ULOG] == pytest.approx((100 + size) / 1e6)  # both ULogs of the trial
    assert "ULog 0.1 MB" in kayit.status_line(recording, 100.0)
    write(tmp_path / dk.TRUTH, 20000)
    assert state.entry(116.0)["warnings"] == ["PX4 ULog'u 7 sn'dir büyümüyor"]  # the new one stops: said


@pytest.mark.parametrize("video", ["720", "yayın", "640x480"])
def test_a_video_option_that_is_not_one_is_refused_before_anything_starts(video, tmp_path, monkeypatch, capsys):
    """--video 720 started the recording; kamera_kaydi.py died at once and the card said 720."""
    monkeypatch.setattr(kayit.Px4, "running", staticmethod(lambda proc=None: []))  # never a real PX4
    monkeypatch.setattr("sys.argv", ["sim_kayit", "--video", video, "--kok", str(tmp_path / "denemeler")])
    with pytest.raises(SystemExit) as stopped:
        kayit.main()
    assert stopped.value.code == 2 and "--video" in capsys.readouterr().err
    assert not (tmp_path / "denemeler").exists()


def test_a_ctrl_c_while_the_logger_restarts_still_starts_it_again(tmp_path):
    """A Ctrl+C between `logger stop` and `logger start` left PX4 without its logger."""
    px4 = kayit.Px4(1, 4, tmp_path, tmp_path)
    calls = []

    def run(module, *arguments):
        calls.append((module, *arguments))
        if module == "param":
            return {"SDLOG_MODE": "x SDLOG_MODE [1,2] : 0", "SDLOG_BACKEND": "x SDLOG_BACKEND [1,2] : 3"}[arguments[1]]
        if arguments == ("stop",):
            raise KeyboardInterrupt
        return ""

    px4.run = run
    with pytest.raises(KeyboardInterrupt):
        px4.restart_logger(now=True)
    assert ("logger", "start", "-b", "1000", "-t", "-m", "all") in calls


def test_ctrl_c_before_the_recording_runs_is_heard_not_raised(tmp_path, monkeypatch, capsys):
    """Ctrl+C in the first second or two (finding PX4, waiting for the clock, restarting the logger) came as
    KeyboardInterrupt, before sim_kayit listened for it: the logger could stay off, the folder half made."""
    saved = {n: signal.getsignal(n) for n in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}

    def interrupted(proc=None):
        os.kill(os.getpid(), signal.SIGINT)  # Ctrl+C while PX4 is looked for
        time.sleep(0.05)
        return []

    monkeypatch.setattr(kayit.Px4, "running", staticmethod(interrupted))
    monkeypatch.setattr("sys.argv", ["sim_kayit", "--kok", str(tmp_path / "denemeler")])
    try:
        assert kayit.main() == 1
    finally:
        for number, handler in saved.items():
            signal.signal(number, handler)
    assert "açık bir PX4 yok" in capsys.readouterr().out


def test_the_card_tells_the_blocks_that_ran_during_the_trial_not_only_at_its_end(tmp_path):
    """The blocks were read once, at the end: sim_yon_paylas stopped before the end was not on the card, a
    program started in the middle looked as if it had run from the start, and a slot whose last message was "off"
    was "acik"."""
    proc = tmp_path / "proc"
    python = Path("/usr/bin/python3")
    env = {"GZ_PARTITION": "k2"}
    direction = process(proc, 10, ["python3", "/r/tez/sim/yon_paylas.py"], tmp_path, python, env)
    watch = kayit.BlockWatch("k2", proc)
    watch.look(10.0)
    watch.look(20.0)
    import shutil as files

    files.rmtree(direction)  # sim_yon_paylas stops at 20 s
    process(proc, 11, ["python3", "/r/tez/sim/konum_paylas.py"], tmp_path, python, env)  # sim_konum_paylas starts
    watch.look(30.0)
    watch.look(40.0)
    blocks = watch.blocks()
    assert blocks["yon_kaynagi"][0]["ad"] == "sim_yon_paylas" and blocks["yon_kaynagi"][0]["calisti_sim_s"] == [10, 20]
    assert blocks["konum_kaynagi"][0]["calisti_sim_s"] == [30, 40]
    times = iter([12.0, 25.0, 31.0])
    sim = kayit.SimStates(lambda: next(times))
    for status in ("running", "off"):  # sim_kutu_paylas runs, then stops in the middle of the trial
        sim.on_message(sahte.text(sim_ortak.status_text(sim_ortak.status_entry(
            "sim_kutu_paylas", 1.0, "ground_truth", "acik", "kutu_paylas.py", status))))  # fmt: skip
    sim.on_message(sahte.text(sim_ortak.status_text(sim_ortak.status_entry(
        "sim_konum_paylas", 1.0, "konum_kaynagi", "sim_konum_paylas", "konum_paylas.py", "running"))))  # fmt: skip
    card = {"bloklar": {"takipci": {}}, "sim": {"dunya": "duz_alan"}, "saat": {"kayit_basi_sim_s": 10.0}}
    slots = kayit.slot_list(card, arguments(), kayit.VisionStatus(0), sim, blocks)
    assert slots["ground_truth"]["option"] == "acik"
    assert slots["ground_truth"]["not"] == "deneme sırasında kapandı (sim 25,0 sn)"
    assert slots["konum_kaynagi"]["not"] == "deneme sırasında başladı (sim 31,0 sn)"


# --- What the box Kayıt tells of the camera's stream (Adım 53; design §6 "Kamera yayını") ---------------------------


def test_the_live_state_tells_the_stream_its_delay_and_the_frames_gazebo_made(tmp_path):
    """yayin: the delay of its sim times (60 ms, measured once), how many frames the video has,
    how many Gazebo made in the same span (camera_info: one a frame): the frames missing are their difference. No
    copies are counted: the stream has none (GstCameraSystem repeats no frame), so not 0 but null."""
    px4 = kayit.Px4(1, 0, tmp_path, tmp_path)
    px4.log_file_seen = write(tmp_path / "log" / "a.ulg", 100)
    recording = kayit.Recording(tmp_path, arguments(), px4, print)
    recording.on_clock(sahte.clock(20.0))
    for n in range(32):  # Gazebo's frames, 30.3 a sim second, from 9.94 s on
        recording.on_camera(sahte.camera_info(9.94 + n * 0.033))
    rows = [(n, 10.0 + n * 0.033) for n in range(30) if n != 12]  # 29 frames of the stream, the 13th lost
    (tmp_path / dk.FRAMES).write_text(
        "kare_no,t_sim,t_duvar,kopya\n" + "".join(f"{i},{t:.3f},0,0\n" for i, (_, t) in enumerate(rows))
    )
    recording.count_frames()
    entry = kayit.RecordState(recording, started=100.0, t_start=10.0).entry(101.0)
    assert entry["output"]["stream"] == {"delay_ms": 60.0, "frames": 29, "gazebo_frames": 30, "copies": None}
    assert entry["metrikler"]["missing_frames"] == 1
    assert len(sim_ortak.status_text(entry).encode()) <= sim_ortak.STATUS_LIMIT


def test_a_re_encoded_video_tells_its_copies_and_no_delay(tmp_path):
    px4 = kayit.Px4(1, 0, tmp_path, tmp_path)
    recording = kayit.Recording(tmp_path, arguments("720p"), px4, print)
    for n in range(10):
        recording.on_camera(sahte.camera_info(10.0 + n / 30))
    (tmp_path / dk.FRAMES).write_text(
        "kare_no,t_sim,t_duvar,kopya\n" + "".join(f"{n},{10.0 + n / 30:.3f},0,{int(n in (4, 5))}\n" for n in range(10))
    )
    recording.count_frames()
    entry = kayit.RecordState(recording, started=100.0, t_start=10.0).entry(101.0)
    assert entry["output"]["stream"] == {"delay_ms": 0.0, "frames": 10, "gazebo_frames": 10, "copies": 2}
    assert entry["metrikler"]["missing_frames"] == 2  # two frames of Gazebo did not come: filled by copies


def test_the_live_state_of_the_record_has_the_metrics_of_its_card():
    entry = kayit.RecordState(
        kayit.Recording(Path("/nowhere"), arguments(), kayit.Px4(1, 0, Path("/nowhere"), Path("/nowhere")), print),
        started=0.0, t_start=None,
    ).entry(1.0)  # fmt: skip
    import yaml

    card = yaml.safe_load((SIM / "bloklar" / "kayit.yaml").read_text(encoding="utf-8"))
    assert set(entry["metrikler"]) - {"window_s"} == set(card["metrikler"])  # window_s: of every box (sim_ortak)


@pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="ffmpeg yok")
def test_the_card_tells_how_the_video_is_encoded(tmp_path):
    video = tmp_path / dk.VIDEO
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=64x48:rate=30:duration=1", "-c:v",
         "libx264", "-pix_fmt", "yuv444p", str(video)],
        check=True,
    )  # fmt: skip
    assert kayit.video_codec(video) == "h264 High 4:4:4 Predictive, yuv444p, 64×48"
    assert kayit.video_codec(tmp_path / "yok.mkv") is None


def test_the_frames_are_counted_as_the_file_grows_reading_only_what_is_new(tmp_path):
    recording = kayit.Recording(tmp_path, arguments(), kayit.Px4(1, 0, tmp_path, tmp_path), print)
    path = tmp_path / dk.FRAMES
    path.write_text("kare_no,t_sim,t_duvar,kopya\n0,10.000,1.0,0\n1,10.033,1.0,0\n2,10.0")  # the last line half written
    assert recording.count_frames() == 2 and recording.frames_state == (2, 10.0, 10.033, 0)
    with path.open("a") as file:
        file.write("66,1.0,0\n3,10.099,1.0,1\n")
    assert recording.count_frames() == 4 and recording.frames_state == (4, 10.0, 10.099, 1)
    assert recording.count_frames() == 4  # nothing new
