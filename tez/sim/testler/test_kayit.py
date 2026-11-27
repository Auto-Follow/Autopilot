"""The recording of a trial (kayit.py, sim_kayit) without a simulation: how it finds PX4 and the Gazebo log among the
running programs (a made-up /proc), what it reads of PX4's answers, how it restarts PX4's logger, the events it notes
on the sim clock, and the world and airframe it relies on (LogRecord in duz_alan.sdf, SDLOG_MODE 0)."""

import os
import re
import xml.etree.ElementTree
from pathlib import Path

import pytest

import deneme_klasoru as dk
import kayit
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
        return "INFO  [logger] Running in mode: all" if arguments[0] == "status" else ""

    px4.run = run
    done, _ = px4.restart_logger(now=True)
    assert done
    start = ("logger", "start", "-b", "1000", "-t", "-m", "all")
    assert calls[2:] == [("logger", "stop"), start, ("logger", "on"), ("logger", "status")]
    calls.clear()
    px4.restart_logger(now=False, between=lambda: calls.append("arada"))
    assert ("logger", "on") not in calls
    assert calls[2:4] == [("logger", "stop"), "arada"]  # the closed ULogs are counted before a new one can open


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


def test_the_speed_of_the_simulation_comes_from_its_clock(tmp_path, monkeypatch):
    recording = kayit.Recording(tmp_path, None, None, print)
    wall = iter([100.0, 101.0, 102.0, 103.0])
    monkeypatch.setattr(kayit.time, "monotonic", lambda: next(wall))
    for t in (10.0, 10.9, 11.8):
        recording.on_clock(sahte.clock(t))
    assert recording.speed() == pytest.approx(0.9)
    recording.on_clock(sahte.clock(1.0))  # the time went back: the simulation was started again
    assert recording.restarted


def test_the_height_of_the_person_comes_from_the_plugin_or_is_the_default():
    assert kayit.person_height(1.853)[0] == 1.853
    height, source = kayit.person_height(None)
    assert height == sim_ortak.PERSON_HEIGHT == 1.72
    assert source.startswith("varsayılan") and "/model/insan/boy" in source


def test_the_recipe_of_the_vision_chain_fills_the_model_and_its_sha256():
    card = {"bloklar": {"vision_zinciri": {}}, "yazilim": {"vision": None}}
    recipe = {
        "ad": "kusursuz",
        "algilayici": {"model": "~/modeller/v0.2.onnx", "sha256": "ab" * 32, "guven": 0.25},
        "vision_commit": "91cf65a",
    }
    kayit.merge_recipe(card, recipe)
    chain = card["bloklar"]["vision_zinciri"]
    assert chain["tarif"] == "kusursuz"
    assert chain["model"] == {"dosya": "~/modeller/v0.2.onnx", "sha256": "ab" * 32}
    assert chain["guven_esigi"] == 0.25
    assert card["yazilim"]["vision"] == {"commit": "91cf65a"}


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
