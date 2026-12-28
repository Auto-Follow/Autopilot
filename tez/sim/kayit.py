#!/usr/bin/env python3
"""Records one trial of the running simulation into its own folder (deneme_klasoru.py): PX4's log (ULog), the ground
truth (gercek_degerler.py), the camera of the drone as a video (kamera_kaydi.py), what happened on the sim clock
(olaylar.txt), where the Gazebo log of the session is, and a card of what was tried (deneme.yaml). When it stops it
writes the summary (ozet.py). This is what sim_kayit runs.

    sim_kayit                      # ~/auto-follow-kayitlar/denemeler/<date>_<time>_deneme/
    sim_kayit ft_hizli             # ..._ft_hizli/
    sim_kayit ft_hizli --amac "FLW_TGT_MAX_VEL 5 ile"

Twice a second it tells its live state on /auto_follow/sim_durum (sim_ortak.STATUS_TOPIC; the box Kayıt of the
interface, m06 spec requirement 13): recording or not, how long, the files and their MB, warnings (a file that does not
grow: no video stream, no ULog). The card gets the stream delay of the video (saat.yayin_gecikmesi_ms) and which
option ran in which slot (bloklar.yuvalar): the six of the Vision chain from its status, if the chain sends it to the
port of --vision-durum (5614; the interface keeps 5610), the SİM ones from the live state of the other scripts.

Stop it with Ctrl+C. What it does to PX4: it starts PX4's logger again (logger stop, logger start, logger on), so
that the ULog begins with the recording and has the topics of Follow Target (the logger lists the topics it writes
once, when it starts: a topic that did not exist then, as follow_target before sim_konum_paylas runs, is never written).
When it stops it starts the logger again (logger stop, logger start): the ULog of the trial is closed, and PX4 logs
as it did before (SDLOG_MODE: in this simulation from arming to disarming).
"""

import argparse
import bisect
import contextlib
import csv
import ctypes
import datetime
import json
import math
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

import yaml
from gz.msgs10.camera_info_pb2 import CameraInfo
from gz.msgs10.clock_pb2 import Clock
from gz.msgs10.cmd_vel2d_pb2 import CmdVel2D
from gz.msgs10.double_pb2 import Double
from gz.msgs10.stringmsg_pb2 import StringMsg
from gz.msgs10.twist_pb2 import Twist
from gz.transport13 import Node

import deneme_klasoru as dk
import ekran_karti
from kamera_kaydi import FPS, SIZES, STREAM
from sim_ortak import (
    PERSON_HEIGHT,
    STATUS_PERIOD,
    STATUS_TOPIC,
    add_sim_arguments,
    camera_of,
    camera_topic,
    clock_topic,
    instance_of,
    person_topic,
    rounded,
    seconds,
    speed_text,
    status_entry,
    status_text,
)

SIM = Path(__file__).resolve().parent
REPO = SIM.parent.parent
WAIT_CLOCK = 10.0  # [s] of real time for the first clock message of the world: none, and the simulation is not open
SHOW_EVERY = 2.0  # [s] of real time between two lines on the screen
CHILD_STOP = 20.0  # [s] a recorder of this one gets to finish after Ctrl+C (the video writes out its queue)
# SDLOG_MODE and SDLOG_BACKEND -> the options of `logger start`, as ROMFS/px4fmu_common/init.d/rc.logging makes them
LOGGER_MODE = {0: [], 1: ["-e"], 2: ["-f"], 3: ["-x"], 4: ["-a"]}
LOGGER_BACKEND = {1: ["-m", "file"], 2: ["-m", "mavlink"], 3: ["-m", "all"]}
LOGGER_BUFFER = "1000"  # [KiB] LOGGER_BUF of ROMFS/px4fmu_common/init.d-posix/rcS
# Optional topics of PX4's logger that ozet reads and that appear only once their mode runs (Follow Target's
# estimator starts with the mode): the logger takes an optional topic only if it exists when the logger starts
# (logged_topics.cpp:70-72, 463), so the recording starts the logger again once they appear.
LATE_TOPICS = ("follow_target_estimator", "follow_target_status")
LATE_EVERY = 2.0  # [s] of real time between two looks for them
ULOG_OPENS = 3.0  # [s] of real time PX4 gets to open its ULog after `logger on` (on the ground 0.43 s at RTF 1)
# The programs that may be running next to the simulation, by the file they run, and the block they are (deneme.yaml)
BLOCK_PROGRAMS = {
    "yon_paylas.py": ("yon_kaynagi", "sim_yon_paylas"),
    "af_los_gonder.py": ("yon_kaynagi", "af_los_gonder.py (m15)"),
    "konum_paylas.py": ("konum_kaynagi", "sim_konum_paylas"),
    "kutu_paylas.py": ("ground_truth", "sim_kutu_paylas"),
}
# The slots of the pipeline, the SİM row and the position line, in their order: the six of the Vision chain
# (config/bloklar/ of Vision, m12) and the seven of tez/sim/bloklar/ (the names the card's bloklar.yuvalar uses)
SLOTS = (
    "kare_kaynagi", "algilayici", "hedef_secici", "pikselden_yon", "bozucu", "gonderici",
    "takip_modu", "dron", "dunya_insan", "rota", "ground_truth", "kayit", "konum_kaynagi",
)  # fmt: skip
FOLLOWERS = {"AUTO FOLLOW": "auto_follow", "Follow Target": "follow_target"}  # mode -> option of takip_modu
VISION_STATUS_PORT = 5614  # [UDP] where the Vision chain may send its status for the record too (the interface: 5610)
STALL = 5.0  # [s] of real time a file that should grow does not: the live state warns
START_LATE = 3.0  # [s] of sim time: a box first heard later than this after the recording began started in it
SLOW = 0.9  # a sim speed (RTF) below this over 10 s is a warning
APPROACH = "başına gidiyor"  # what the plugin of the person tells while it goes to where a route begins
STREAM_PLUGIN = "/libGstCameraSystem.so"  # a Gazebo that has it loaded sends its camera to STREAM_PORT
VIDEO_CHOICES = (STREAM, *SIZES, "tam", "yok")  # --video: the options of the catalogue (bloklar/kayit.yaml)


# --- PX4 ------------------------------------------------------------------------------------------------------------


def command_line(raw: bytes) -> list[str]:
    """The arguments of a process from its /proc/<pid>/cmdline. A program that renames itself (the gz command, a
    Ruby script, sets $0 to "gz sim ...") leaves one line of words separated by spaces, padded with NULs."""
    parts = [p for p in raw.decode(errors="replace").split("\0") if p]
    return parts[0].split() if len(parts) == 1 else parts


class Px4:
    """A PX4 SITL that runs on this computer, found through /proc: its working folder (where it writes log/) and its
    client programs (px4-logger, px4-param ... next to the px4 that runs), which talk to it by its instance."""

    def __init__(self, pid: int, instance: int, folder: Path, programs: Path) -> None:
        self.pid, self.instance, self.folder, self.programs = pid, instance, folder, programs
        self.log_file_seen: Path | None = None  # the ULog the logger writes for the recording now
        self.earlier_logs: list[Path] = []  # the recording's ULogs before it (the logger was started again)

    @staticmethod
    def running(proc: Path = Path("/proc")) -> list["Px4"]:
        """Every PX4 SITL that runs (the px4 program itself, not its short-lived clients px4-*)."""
        found = []
        for entry in proc.iterdir():
            if not entry.name.isdigit():
                continue
            try:
                arguments = (entry / "cmdline").read_bytes().decode(errors="replace").split("\0")[:-1]
                if not arguments or Path(arguments[0]).name != "px4":
                    continue
                folder = Path(os.readlink(entry / "cwd"))
                programs = Path(os.readlink(entry / "exe")).parent
            except OSError:
                continue
            found.append(Px4(int(entry.name), instance_of(arguments), folder, programs))
        return sorted(found, key=lambda p: p.instance)

    def alive(self) -> bool:
        """Whether this PX4 still runs."""
        return Path(f"/proc/{self.pid}").exists()

    def run(self, module: str, *arguments: str) -> str:
        """What a command of the pxh> line prints (px4-<module> --instance N ...)."""
        command = [str(self.programs / f"px4-{module}"), "--instance", str(self.instance), *arguments]
        try:
            done = subprocess.run(command, capture_output=True, text=True, timeout=20, cwd=self.folder, check=False)
        except (OSError, subprocess.TimeoutExpired) as error:
            return f"HATA: {error}"
        return re.sub(r"\x1b\[[0-9;]*m", "", done.stdout + done.stderr)

    def param(self, name: str) -> float | None:
        """The value of a parameter (px4-param show), None if PX4 does not tell it."""
        return parse_param(self.run("param", "show", name), name)

    def logs(self) -> set[Path]:
        """The ULog files in PX4's log folder now."""
        return set((self.folder / "log").glob("**/*.ulg"))

    def restart_logger(self, now: bool, between: Callable[[], object] | None = None) -> tuple[bool, str]:
        """Stops PX4's logger and starts it again with the options of its own start (SDLOG_MODE, SDLOG_BACKEND);
        now: and makes it write a ULog at once (logger on), armed or not. between: called once the logger has
        stopped (its ULog is closed) and before it starts again (and opens a new one if PX4 is armed).
        (done, what PX4 said)."""
        mode, backend = self.param("SDLOG_MODE"), self.param("SDLOG_BACKEND")
        options = logger_options(mode, backend)
        if options is None:
            return False, f"SDLOG_BACKEND {backend}: PX4'ün kaydedicisi kapalı, ULog yazılamaz"
        said = ""
        try:
            said = self.run("logger", "stop")
            if between is not None:
                between()
        finally:  # stopped and not started again, PX4 would log nothing more until it is restarted
            said += self.run("logger", "start", *options)
        if now:
            said += self.run("logger", "on")
        # `logger start` prints on PX4's own console, not to its client: whether it runs is asked with `status`
        status = self.run("logger", "status")
        # told to log now, PX4 opens the ULog a moment later when it is not armed: asked once, a recording begun on the
        # ground said "PX4 ULog yazmıyor" to its end
        deadline = time.monotonic() + (ULOG_OPENS if now and "mavlink" not in options else 0.0)
        while "Running in mode" in status and "Log file:" not in status and time.monotonic() < deadline:
            time.sleep(0.1)
            status = self.run("logger", "status")
        return "Running in mode" in status, (said + status).strip()

    def has_topic(self, name: str) -> bool:
        """Whether some module of PX4 has published the uORB topic (px4-listener says "never published" if not)."""
        said = self.run("listener", name, "-n", "1")
        return not said.startswith("HATA") and "never published" not in said

    def log_file(self) -> Path | None:
        """The ULog PX4's logger writes now (logger status), None if it writes none."""
        return parse_log_file(self.run("logger", "status"), self.folder)


def parse_param(text: str, name: str) -> float | None:
    """The value in what `param show <name>` prints ("x   SDLOG_MODE [608,1052] : 0"), None if it is not there."""
    match = re.search(rf"\b{re.escape(name)} \[[^\]]*\] : (\S+)", text)
    if not match:
        return None
    try:
        return float(match.group(1))
    except ValueError:
        return None


def logger_options(mode: float | None, backend: float | None) -> list[str] | None:
    """The options of `logger start` for SDLOG_MODE and SDLOG_BACKEND, as rc.logging gives them (None: logging
    is off, SDLOG_BACKEND 0). Unknown values: as PX4's defaults (mode 0, backend file)."""
    if backend is not None and int(backend) == 0:
        return None
    options = ["-b", LOGGER_BUFFER, "-t"]
    options += LOGGER_MODE.get(int(mode) if mode is not None else 0, [])
    options += LOGGER_BACKEND.get(int(backend) if backend is not None else 1, [])
    return options


def parse_log_file(text: str, folder: Path) -> Path | None:
    """The ULog that `logger status` names ("Log file: ./log/2026-11-24/03_01_02.ulg"), relative to PX4's folder."""
    match = re.search(r"Log file: (\S+\.ulg)", text)
    if not match:
        return None
    path = Path(match.group(1))
    return path if path.is_absolute() else (folder / path).resolve()


# --- Gazebo ---------------------------------------------------------------------------------------------------------


def graphics_card(
    card: dict[str, Any], look: Callable[[str | None], ekran_karti.Card] = ekran_karti.look
) -> str | None:
    """Writes into the card which graphics card draws the sim; returns the warning to say if it is not the one meant
    (a measurement made on the weak card is not to be compared with the others)."""
    drawn_with = look(os.environ.get("GZ_PARTITION"))
    card["sim"]["ekran_karti"] = asdict(drawn_with)
    return f"UYARI: Ekran kartı: {drawn_with.kart}: {drawn_with.neden}" if drawn_with.warning else None


def stream_senders(proc: Path = Path("/proc")) -> int:
    """How many Gazebos send their camera's stream now (STREAM_PLUGIN loaded). All send to one UDP port, the only one
    QGroundControl listens on: from two, the frames of both arrive there, one after the other."""
    count = 0
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            arguments = command_line((entry / "cmdline").read_bytes())
            if "sim" in arguments and any(Path(a).name == "gz" for a in arguments[:2]):
                count += STREAM_PLUGIN in (entry / "maps").read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
    return count


def unmixed_video(video: str, senders: int, port: int) -> tuple[str, str | None]:
    """The --video to record with, and what to say if it is not the one asked for: with two sims the stream has the
    pictures of both, so the video comes from the recorded sim's own camera topic."""
    if video != STREAM or senders < 2:
        return video, None
    return "tam", (
        f"NOT: Başka bir sim de görüntüsünü UDP {port}'e yolluyor; iki görüntü karışmasın diye video bu simin "
        "kendi kamerasından alınıyor (--video tam)."
    )


def gazebo_log(partition: str | None, proc: Path = Path("/proc")) -> Path | None:
    """The Gazebo log (state.tlog) that the running Gazebo of this partition writes (duz_alan.sdf records every
    session with the LogRecord system); None if none is open. Found as the file a "gz sim" process has open."""
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            arguments = command_line((entry / "cmdline").read_bytes())
            if "sim" not in arguments or not any(Path(a).name == "gz" for a in arguments[:2]):
                continue
            environment = dict(
                line.split("=", 1) for line in (entry / "environ").read_bytes().decode(errors="replace").split("\0")
                if "=" in line
            )  # fmt: skip
            if environment.get("GZ_PARTITION") != partition:
                continue
            for fd in (entry / "fd").iterdir():
                target = os.readlink(fd)
                if target.endswith("/state.tlog"):
                    return Path(target)
        except OSError:
            continue
    return None


def route_event(told: str) -> tuple[str, str] | None:
    """What the plugin of the person tells once a second on /model/insan/bolum, as (route, section) to note when it
    changes: "takip_testi duz %35" -> ("takip_testi", "duz"); while the person goes to where it begins, the section
    is "başına gidiyor"; "rota yok" -> ("", ""). None for a text it does not know."""
    words = told.split()
    if told.strip() == "rota yok":
        return "", ""
    if len(words) == 3:
        return words[0], "" if words[1] == "-" else words[1]
    if len(words) == 4 and " ".join(words[2:]) == APPROACH:
        return words[0], APPROACH
    return None


def block_programs(partition: str | None, proc: Path = Path("/proc")) -> dict[str, list[dict[str, Any]]]:
    """The block programs (BLOCK_PROGRAMS) that run with this Gazebo partition: {block: [{ad, program, argumanlar}]}."""
    blocks: dict[str, list[dict[str, Any]]] = {}
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        try:
            arguments = (entry / "cmdline").read_bytes().decode(errors="replace").split("\0")[:-1]
            script = next((a for a in arguments[1:3] if Path(a).name in BLOCK_PROGRAMS), None)
            if script is None:
                continue
            environment = (entry / "environ").read_bytes().decode(errors="replace").split("\0")
        except OSError:
            continue
        if partition is not None and f"GZ_PARTITION={partition}" not in environment:
            continue
        block, name = BLOCK_PROGRAMS[Path(script).name]
        rest = arguments[arguments.index(script) + 1 :]
        entry_card = {"ad": name, "program": str(script), "argumanlar": rest}
        if entry_card not in blocks.get(block, []):
            blocks.setdefault(block, []).append(entry_card)
    return blocks


class BlockWatch:
    """The block programs (BLOCK_PROGRAMS) seen running with this Gazebo partition while the trial is recorded
    (looked for every LATE_EVERY seconds and at its end), each with the sim times it was first and last seen
    (calisti_sim_s): one stopped before the end, or started in the middle, is on the card as it ran."""

    def __init__(self, partition: str | None, proc: Path = Path("/proc")) -> None:
        self.partition, self.proc = partition, proc
        self.seen: dict[str, list[dict[str, Any]]] = {}

    def look(self, t_sim: float | None) -> None:
        t = rounded(t_sim, 1)
        for block, programs in block_programs(self.partition, self.proc).items():
            known = self.seen.setdefault(block, [])
            for program in programs:
                entry = next((e for e in known if {k: e[k] for k in program} == program), None)
                if entry is None:
                    known.append(program | {"calisti_sim_s": [t, t]})
                else:
                    entry["calisti_sim_s"][1] = t

    def blocks(self) -> dict[str, list[dict[str, Any]]]:
        return self.seen


# --- The card -------------------------------------------------------------------------------------------------------


def git(*arguments: str) -> str | None:
    """What git says in the repository of this script (one line), None if it cannot."""
    try:
        done = subprocess.run(["git", "-C", str(REPO), *arguments], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def software() -> dict[str, Any]:
    """The code the trial ran with: this repository's branch and commit (and whether files were changed)."""
    status = git("status", "--porcelain", "--untracked-files=no", "--ignore-submodules=dirty")
    tags = [t for t in (git("tag", "--points-at", "HEAD") or "").split() if t.startswith("tez-")]
    return {
        "autopilot": {
            "dal": git("rev-parse", "--abbrev-ref", "HEAD"),
            "commit": git("rev-parse", "--short=10", "HEAD"),
            "kirli": bool(status) if status is not None else None,
        },
        "px4": "v1.17.0",
        "px4_ikili_ulogda": None,
        "vision": None,
        "tez_etiketi": tags[0] if tags else None,
    }


def first_card(folder: Path, arguments: argparse.Namespace, px4: Px4, started: datetime.datetime) -> dict[str, Any]:
    """The card as it is known when the recording starts; finish_card() fills in the rest."""
    return {
        "deneme": {
            "ad": dk.trial_name(folder),
            "klasor": str(folder),
            "tarih": f"{started:%Y-%m-%d}",
            "baslangic_yerel": f"{started:%H:%M:%S}",
            "bitis_yerel": None,
            "yer": "sim",
            "kim": git("config", "user.name"),
            "amac": arguments.amac,
            "notlar": "",
            "isaretli": False,
            "durum": "kayıt sürüyor",
        },
        "bloklar": {
            "yon_kaynagi": None,
            "konum_kaynagi": None,
            # The Vision chain (m12) writes tarif.yaml into the folder when it records into it; its model and sha256
            # come from there (finish_card). Without it these stay empty.
            "vision_zinciri": {"tarif": None, "model": {"dosya": None, "sha256": None}, "guven_esigi": None},
            # px4_parametreleri and varsayilandan_farkli: at the start of the route; parametre_degisimleri: every
            # change of the recording, [{t_sim, ad, eski, yeni}] (None: no ULog could be read)
            "takipci": {"ad": None, "px4_parametreleri": {}, "varsayilandan_farkli": {}, "parametre_degisimleri": None},
        },
        "yazilim": software(),
        "sim": {
            "dunya": arguments.dunya,
            "dron": arguments.dron,
            "px4_ornegi": px4.instance,
            "px4_klasoru": str(px4.folder),
            "rota": None,
            "insan_boyu_m": None,
            "insan_boyu_kaynagi": None,
            "insan_hizi": None,
            "kamera": None,
            "gazebo_bolumu": os.environ.get("GZ_PARTITION"),
            "ekran_karti": None,  # {kart, durum, neden}: which card drew the sim (ekran_karti.py)
            "sim_hizi_ortalama": None,
        },
        "saat": {
            "kayit_basi_sim_s": None,
            "kayit_sonu_sim_s": None,
            "rota_basi_sim_s": None,
            "rota_sonu_sim_s": None,
            "yayin_gecikmesi_ms": dk.stream_delay(arguments.video)[0],
            "yayin_gecikmesi_kaynagi": dk.stream_delay(arguments.video)[1],
            "saat_notu": "simde PX4'ün saati Gazebo'nun sim saatidir (GZBridge.cpp:335-346): ULog, CSV'ler, video aynı "
            "eksende",
        },
        "kayitlar": {"ulog": [], "video": None, "gazebo_kaydi": None},
        "dosyalar": {},
    }


def route_span(truth: Path) -> tuple[str | None, float | None, float | None]:
    """The route of the ground truth and the sim times it began and ended: of the run ozet measures (dk.route_runs)."""
    if not truth.is_file():
        return None, None, None
    commands = dk.route_commands(dk.read_events(truth.parent / dk.EVENTS))
    lines = (
        (float(row["t"]), row.get("route"), float(row["progress"]) if row.get("progress") else None)
        for row in csv.DictReader(dk.whole_lines(truth))
    )
    runs = dk.route_runs(lines, commands)
    return runs[dk.measured_run(runs)][:3] if runs else (None, None, None)


def merge_recipe(card: dict[str, Any], recipe: dict[str, Any]) -> None:
    """Puts what the Vision chain's tarif.yaml tells into the card: the name of the preset, the model and its sha256,
    the confidence threshold, the Vision commit. The chain writes the settings that ran under "tarif" and each block's
    file with its full sha256 under "bloklar" (Vision src/vision/zincir/ana.py, tarif_kaydi); a flat recipe (the
    settings at the top) is read too. Unknown names stay."""
    chain = card["bloklar"]["vision_zinciri"]
    settings = recipe["tarif"] if isinstance(recipe.get("tarif"), dict) else recipe
    chain["tarif"] = settings.get("ad") or (recipe["tarif"] if isinstance(recipe.get("tarif"), str) else None)
    blocks = recipe.get("bloklar") or {}
    used = settings.get("algilayici") if isinstance(settings.get("algilayici"), dict) else {}  # as the preset says
    ran = blocks.get("algilayici") if isinstance(blocks.get("algilayici"), dict) else {}  # the file the chain opened
    if used or ran:
        chain["model"] = {
            "dosya": ran.get("dosya") or used.get("model") or used.get("dosya"),
            "sha256": ran.get("sha256") or used.get("sha256"),
        }
        chain["guven_esigi"] = next((used[k] for k in ("guven", "guven_esigi") if used.get(k) is not None), None)
    chain["tarif_dosyasi"] = dk.RECIPE
    vision = recipe.get("vision_commit") or recipe.get("commit")
    if vision:
        card["yazilim"]["vision"] = {"commit": vision}


# --- The recording --------------------------------------------------------------------------------------------------


def no_orphans() -> None:
    """Run in a child before it starts: the child gets SIGTERM if this recording dies (its parent), so no recorder
    goes on writing alone after a kill -9 or a closed terminal."""
    with contextlib.suppress(OSError, AttributeError):
        ctypes.CDLL("libc.so.6", use_errno=True).prctl(1, signal.SIGTERM)  # PR_SET_PDEATHSIG


class Recording:
    """One trial being recorded: the folder, the recorders it started, what Gazebo tells meanwhile."""

    def __init__(self, folder: Path, arguments: argparse.Namespace, px4: Px4, say: Callable[[str], None]) -> None:
        self.folder, self.arguments, self.px4, self.say = folder, arguments, px4, say
        self.lock = threading.Lock()
        self.t_sim: float | None = None  # [s] the latest sim time
        self.clock: list[tuple[float, float]] = []  # (sim, wall) pairs of the clock, two a second
        self.restarted = False
        self.height: float | None = None
        self.camera: dict[str, Any] | None = None
        self.where = ("", "")  # route and section told last
        self.told = "rota yok"
        self.person_command = 0.0  # [s] of real time: the last cmd_vel
        self.person_direction: float | None = None  # ... the last cmd_yon with a speed; None: the person was stopped
        self.pending: list[dk.Event] = []  # events of Gazebo's thread, written by the main loop
        self.children: dict[str, subprocess.Popen[bytes]] = {}
        self.pictures: list[float] = []  # [s] the stamps of Gazebo's frames (camera_info: one a frame), in order
        # the frames of kamera_kareler.csv when last counted: how many, first and last t_sim, how many copies
        self.frames_state: tuple[int, float | None, float | None, int] = (0, None, None, 0)
        self.frames_read = 0  # [bytes] of kamera_kareler.csv counted
        # the live state of the other boxes of the SİM row; a change of the person's chosen speed goes to olaylar.txt
        self.sim_states = SimStates(lambda: self.t_sim, self.on_person_speed)
        self.mixed: str | None = None  # the warning that a second sim sent its pictures into this video

    # Gazebo calls these from its own thread
    def on_clock(self, message: Clock) -> None:
        t = seconds(message.sim)
        with self.lock:
            if self.t_sim is not None and t < self.t_sim - 1.0:
                self.restarted = True
            if self.restarted:  # the record ends: its last time, its speed and its last events are of the time before
                return
            self.t_sim = t
            wall = time.monotonic()
            if not self.clock or wall - self.clock[-1][1] >= 0.5:
                self.clock.append((t, wall))

    def note(self, kaynak: str, olay: str, not_: str = "") -> None:
        """An event at the latest sim time."""
        with self.lock:
            if self.t_sim is not None:
                self.pending.append(dk.Event(self.t_sim, kaynak, olay, not_))

    def look_for_another_stream(self, senders: int) -> None:
        """Notes, once, that a second sim was opened and sends to the port the video is taken from."""
        if self.arguments.video != STREAM or senders < 2 or self.mixed is not None:
            return
        self.mixed = (
            f"başka bir sim de görüntüsünü UDP {self.arguments.video_portu}'e yolluyor: videoda iki görüntü karışık"
        )
        self.note("kayit", "video karıştı", self.mixed)
        self.say(f"UYARI: {self.mixed}. Öbür simi kapatıp kaydı yeniden başlat.")

    def on_route_command(self, message: StringMsg) -> None:
        self.note("gazebo", f"{dk.ROUTE_COMMAND}{message.data}", "sim_rota (/model/insan/rota)")

    def on_route_state(self, message: StringMsg) -> None:
        where = route_event(message.data)
        self.told = message.data
        if where is None or where == self.where:
            return
        self.where = where
        route, section = where
        if not route:
            self.note("gazebo", "rota: bitti ya da yok", message.data)
        elif section == APPROACH:
            self.note("gazebo", f"rota: {route}, insan başlangıca gidiyor", message.data)
        else:
            self.note("gazebo", f"rota: {route}, bölüm {section or '-'}", message.data)

    def on_person_command(self, message: Twist) -> None:
        wall = time.monotonic()
        if message.linear.x == 0 and message.angular.z == 0:
            self.note("gazebo", "komut: insan dur (cmd_vel 0)", "sim_dur ya da Teleop")
        elif wall - self.person_command > 1.0:
            self.note("gazebo", "komut: insan elle yönetiliyor (cmd_vel)", "Teleop")
        self.person_command = wall

    def on_person_direction(self, message: CmdVel2D) -> None:
        """A key of the interface, sent again and again while it is down: a speed and a direction, speed 0 once it is
        let go (InsanHareket::OnDirection). Noted when the person begins to go by it and when it is let go."""
        if not math.isfinite(message.velocity) or not math.isfinite(message.theta):
            return  # the plugin refuses it
        wall, before = time.monotonic(), self.person_direction
        self.person_direction = wall if message.velocity > 0 else None
        if message.velocity > 0 and (before is None or wall - before > 1.0):
            self.note("gazebo", "komut: insan elle yönetiliyor (cmd_yon)", "arayüzün klavyesi")
        elif message.velocity <= 0 and before is not None:
            self.note("gazebo", "komut: insan dur (cmd_yon 0)", "arayüzün klavyesi")

    def on_person_speed(self, speed: float | None) -> None:
        """The speed of the "git" lines in force changed (or was first heard): the plugin's message of the box Rota."""
        why = " (rotanın git hızları yerine)" if speed else ""
        self.note("gazebo", f"insan hızı: {speed_text(speed)}{why}", "Rota kutusu (ayarlar.secilen_hiz_m_s)")

    def on_height(self, message: Double) -> None:
        if math.isfinite(message.data) and message.data > 0:
            self.height = message.data

    def on_camera(self, message: CameraInfo) -> None:
        with self.lock:
            stamp = seconds(message.header.stamp)
            if not self.pictures or stamp >= self.pictures[-1]:  # not those of a simulation started again: in order
                self.pictures.append(stamp)
        if self.camera is None:
            width, height, fx, fy, cx, cy = camera_of(message)
            self.camera = {"genislik": width, "yukseklik": height, "fx": fx, "fy": fy, "cx": cx, "cy": cy}

    # the main thread
    def count_frames(self) -> int:
        """Counts the frames of the video so far (kamera_kareler.csv: kare_no, t_sim, t_duvar, kopya), keeps them in
        frames_state; how many. Reads only the lines written since the last count (every 2 s of an hour-long trial)."""
        path = self.folder / dk.FRAMES
        try:
            with path.open("rb") as file:
                file.seek(self.frames_read)
                data = file.read()
        except OSError:
            return self.frames_state[0]
        end = data.rfind(b"\n") + 1  # a line still being written is read next time
        self.frames_read += end
        count, first, last, copies = self.frames_state
        for line in data[:end].decode(errors="replace").splitlines():
            cells = line.split(",")
            try:
                t = float(cells[1])
            except (IndexError, ValueError):
                continue  # the header
            count += 1
            first = t if first is None else first
            last = t
            copies += cells[-1].strip() == "1"
        self.frames_state = (count, first, last, copies)
        return count

    def gazebo_frames(self, first: float, last: float, delay_s: float) -> int:
        """How many frames Gazebo made whose pictures fall in the span of the video's (its sim times less the stream
        delay; half a frame of slack at both ends: the delay is 48-68 ms for 90 % of the frames)."""
        slack = 0.5 / FPS
        with self.lock:
            pictures = list(self.pictures)
        return bisect.bisect_right(pictures, last - delay_s + slack) - bisect.bisect_left(
            pictures, first - delay_s - slack
        )

    def flush(self) -> None:
        """Writes the events Gazebo's thread noted into olaylar.txt."""
        with self.lock:
            events, self.pending = self.pending, []
        if events:
            dk.add_events(self.folder, events)

    def speed(self, window: float | None = None) -> float | None:
        """The real-time factor: sim seconds per wall second, over the last `window` wall seconds (or all)."""
        with self.lock:
            pairs = list(self.clock)
        if window is not None:
            pairs = [p for p in pairs if p[1] >= pairs[-1][1] - window] if pairs else []
        if len(pairs) < 2 or pairs[-1][1] - pairs[0][1] <= 0:
            return None
        return (pairs[-1][0] - pairs[0][0]) / (pairs[-1][1] - pairs[0][1])

    def start_child(self, name: str, command: list[str]) -> None:
        """Starts a recorder of its own process group (Ctrl+C reaches only this program, which then stops the
        recorders in order); its screen goes into terminal/<name>.txt."""
        output = open(self.folder / dk.TERMINAL / f"{name}.txt", "wb")  # noqa: SIM115 - the child writes into it
        self.children[name] = subprocess.Popen(
            command, stdout=output, stderr=subprocess.STDOUT, start_new_session=True, preexec_fn=no_orphans
        )
        output.close()

    def stop_children(self) -> None:
        """Ctrl+C to every recorder, and the time to finish; then kill -9."""
        for child in self.children.values():
            if child.poll() is None:
                child.send_signal(signal.SIGINT)
        end = time.monotonic() + CHILD_STOP
        for name, child in self.children.items():
            try:
                child.wait(max(0.1, end - time.monotonic()))
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
                self.say(f"UYARI: {name} {CHILD_STOP:g} saniyede bitmedi, durduruldu.")


# --- The live state of the box Kayıt, and what the card learns of the other boxes -----------------------------------


class SimStates:
    """The last message of every other box of the SİM row on /auto_follow/sim_durum (Gazebo's thread calls
    on_message): which scripts ran, with which settings; and when (the sim time of the recording, now()) each was
    first heard and when it said "off"."""

    def __init__(
        self, now: Callable[[], float | None] = lambda: None, on_speed: Callable[[float | None], None] | None = None
    ) -> None:
        self.lock = threading.Lock()
        self.now = now
        self.on_speed = on_speed  # called (outside the lock) when the person's chosen speed changes
        # (sim time, m/s or None for the route's own): the chosen speed in force as the plugin tells it in the
        # message of the box Rota (ayarlar.secilen_hiz_m_s), the first heard and every change; none from a plugin
        # built before the speed could be chosen
        self.speeds: list[tuple[float | None, float | None]] = []
        self.last: dict[str, dict[str, Any]] = {}
        self.first: dict[str, float | None] = {}
        self.off: dict[str, float | None] = {}

    def on_message(self, message: StringMsg) -> None:
        try:
            entry = json.loads(message.data)
        except ValueError:
            return
        if isinstance(entry, dict) and isinstance(entry.get("slot"), str) and entry["slot"] != "kayit":
            t = self.now()
            with self.lock:
                slot = entry["slot"]
                self.last[slot] = entry
                self.first.setdefault(slot, t)
                if entry.get("status") == "off":
                    self.off.setdefault(slot, t)
                else:
                    self.off.pop(slot, None)
                settings = entry.get("ayarlar") if slot == "rota" else None
                changed = isinstance(settings, dict) and "secilen_hiz_m_s" in settings
                speed = settings["secilen_hiz_m_s"] if changed else None
                if changed and not isinstance(speed, int | float):
                    speed = None
                changed = changed and (not self.speeds or self.speeds[-1][1] != speed)
                if changed:
                    self.speeds.append((t, speed))
            if changed and self.on_speed is not None:
                self.on_speed(speed)

    def of(self, slot: str) -> dict[str, Any] | None:
        with self.lock:
            return self.last.get(slot)

    def note(self, slot: str, start: float | None) -> str | None:
        """Whether the box stopped during the trial, or started in it (later than START_LATE after its start)."""
        with self.lock:
            first, off = self.first.get(slot), self.off.get(slot)
        said = []
        if first is not None and start is not None and first > start + START_LATE:
            said.append(f"deneme sırasında başladı (sim {first:.1f} sn)".replace(".", ","))
        if off is not None:
            said.append(f"deneme sırasında kapandı (sim {off:.1f} sn)".replace(".", ","))
        return "; ".join(said) or None


class VisionStatus:
    """The status of the Vision chain (UDP JSON, version 2 has its slots, yuvalar), heard on a port of its own: the
    chain's profile lists the addresses it sends to (the interface listens on 5610, and a second listener there would
    take the packets from it). port 0: not listened to. poll() reads what has come, without waiting."""

    def __init__(self, port: int) -> None:
        self.port = port
        self.packets = 0
        self.slots: dict[str, dict[str, Any]] = {}  # slot -> the last entry of yuvalar
        self.seen: dict[str, list[str]] = {}  # slot -> the options seen, in order
        self.reason: str | None = None  # why it is not listened to
        self.socket: socket.socket | None = None
        if port == 0:
            self.reason = "dinlenmedi: --vision-durum 0"
            return
        listener = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            listener.bind(("127.0.0.1", port))
        except OSError as error:
            listener.close()
            self.reason = f"UDP {port} kullanımda ({error.strerror}): Vision durumu dinlenmiyor"
            return
        listener.setblocking(False)
        self.socket = listener

    def poll(self) -> None:
        while self.socket is not None:
            try:
                data = self.socket.recv(65536)
            except (BlockingIOError, OSError):
                return
            self.packets += 1
            self.feed(data)

    def feed(self, data: bytes) -> None:
        """One packet of the chain: the options of its slots (a packet of version 1, or not JSON, has none)."""
        try:
            status = json.loads(data)
        except ValueError:
            return
        slots = status.get("yuvalar") if isinstance(status, dict) else None
        for entry in slots if isinstance(slots, list) else ():
            if isinstance(entry, dict) and isinstance(entry.get("slot"), str):
                self.slots[entry["slot"]] = entry
                seen = self.seen.setdefault(entry["slot"], [])
                if not seen or seen[-1] != entry.get("option"):
                    seen.append(entry.get("option"))

    def close(self) -> None:
        if self.socket is not None:
            self.socket.close()
            self.socket = None


def recorded_files(folder: Path, ulog: Path | None, earlier: list[Path] | None = None) -> dict[str, float | None]:
    """[MB] the files of the trial so far (None: not there): the ULogs PX4 writes for it (the one now and the earlier
    ones of the trial, together; put into the folder when the recording stops), the video, the ground truth, the
    events, and the files of the Vision chain if it records."""
    paths = {
        dk.ULOG: ulog,
        dk.VIDEO: folder / dk.VIDEO,
        dk.TRUTH: folder / dk.TRUTH,
        dk.EVENTS: folder / dk.EVENTS,
        dk.DETECTIONS: folder / dk.DETECTIONS,
        dk.LOS: folder / dk.LOS,
    }
    sizes: dict[str, float | None] = {}
    for name, path in paths.items():
        try:
            sizes[name] = round(path.stat().st_size / 1e6, 4) if path is not None else None
        except OSError:
            sizes[name] = None
    if sizes[dk.ULOG] is not None:
        sizes[dk.ULOG] = round(sizes[dk.ULOG] + sum(size_of(p) for p in earlier or []) / 1e6, 4)
    return sizes


def size_of(path: Path) -> int:
    """[bytes] of a file, 0 if it is not there."""
    try:
        return path.stat().st_size
    except OSError:
        return 0


class RecordState:
    """The live state of the box Kayıt: what entry() gives twice a second. It notes when each file that should grow
    last grew, to warn of one that does not (STALL seconds). started: the real time the recording started; t_start:
    its sim time."""

    def __init__(self, recording: Recording, started: float, t_start: float | None, storage: str | None = None) -> None:
        self.recording, self.started, self.t_start, self.storage = recording, started, t_start, storage
        # file -> (path, size, real time it was first that size): another path (the logger started again, a new
        # ULog) counts as grown
        self.grown: dict[str, tuple[Path | None, int, float]] = {}

    def stalled(self, name: str, path: Path | None, now: float) -> float | None:
        """[s] for how long the file has not grown (from the start of the recording if it is not there), None if it
        grows."""
        try:
            size = path.stat().st_size if path is not None else -1
        except OSError:
            size = -1
        before = self.grown.get(name)
        if before is None or before[:2] != (path, size):
            self.grown[name] = (path, size, now if before is not None or size >= 0 else self.started)
            return None
        quiet = now - before[2]
        return quiet if quiet >= STALL else None

    def warnings(self, now: float) -> list[str]:
        recording = self.recording
        video = recording.arguments.video
        said = []
        ulog = recording.px4.log_file_seen
        if ulog is None:
            said.append("PX4 ULog yazmıyor (px4_logger.txt'ye bak)")
        elif (quiet := self.stalled(dk.ULOG, ulog, now)) is not None:
            said.append(f"PX4 ULog'u {quiet:.0f} sn'dir büyümüyor")
        if (quiet := self.stalled(dk.TRUTH, recording.folder / dk.TRUTH, now)) is not None:
            said.append(f"ground truth (gercek_degerler.csv) {quiet:.0f} sn'dir yazılmıyor")
        if video != "yok" and (quiet := self.stalled(dk.FRAMES, recording.folder / dk.FRAMES, now)) is not None:
            where = f"GstCameraSystem UDP {recording.arguments.video_portu}'e yolluyor mu?" if video == "yayin" else (
                "Gazebo'nun kamera topic'i geliyor mu?"
            )  # fmt: skip
            said.append(f"video yayını gelmiyor: {quiet:.0f} sn'dir yeni kare yok ({where})")
        if recording.mixed:
            said.append(recording.mixed)
        for name, child in recording.children.items():
            if child.poll() is not None:
                said.append(f"{name} kaydedicisi kapandı (terminal/{name}.txt)")
        speed = recording.speed(10.0)
        if speed is not None and speed < SLOW:
            said.append(f"sim yavaş: RTF {speed:.2f} (son 10 sn)")
        if self.storage:
            said.append(self.storage)
        return said

    def stream(self) -> tuple[dict[str, Any] | None, int | None]:
        """What the box tells of the video (design §6 "Kamera yayını"): the delay of its sim times (the card's, not
        measured again), its frames, the frames Gazebo made in the same span, its copies (yayin: none, GstCameraSystem
        repeats no frame, so null, not 0); and the frames missing (Gazebo's less the video's own, copies left out)."""
        video = self.recording.arguments.video
        if video == "yok":
            return None, None
        delay = dk.stream_delay(video)[0] or 0.0
        count, first, last, copies = self.recording.frames_state
        gazebo = self.recording.gazebo_frames(first, last, delay / 1000) if first is not None else None
        made = {
            "delay_ms": delay,
            "frames": count,
            "gazebo_frames": gazebo,
            "copies": None if video == STREAM else copies,
        }
        return made, (gazebo - (count - copies) if gazebo is not None else None)

    def entry(self, now: float, status: str | None = None, reason: str | None = None) -> dict[str, Any]:
        """The message of the live state at the real time now; status "off" once the recording has stopped."""
        recording = self.recording
        folder, video = recording.folder, recording.arguments.video
        files = recorded_files(folder, recording.px4.log_file_seen, recording.px4.earlier_logs)
        warnings = self.warnings(now) if status is None else []
        if status is None:
            status, reason = ("warning", warnings[0]) if warnings else ("running", None)
        t_sim = recording.t_sim
        duration = rounded(t_sim - self.t_start, 1) if t_sim is not None and self.t_start is not None else None
        needed = [dk.ULOG, dk.TRUTH, dk.EVENTS] + ([dk.VIDEO] if video != "yok" else [])
        present = sum(files[name] is not None for name in needed) + (folder / dk.CARD).is_file()
        known = [size for size in files.values() if size is not None]
        stream, missing = self.stream()
        return status_entry(
            "sim_kayit", rounded(t_sim, 3), "kayit", video, folder.name, status, reason=reason,
            input={"px4": recording.px4.instance, "gazebo_bolumu": os.environ.get("GZ_PARTITION")},
            output={
                "recording": status != "off", "folder": folder.name, "video": video, "duration_s": duration,
                "wall_s": rounded(now - self.started, 1), "files": files,
                "rtf": rounded(recording.speed(10.0), 3),
                "stream": stream,
            },
            metrikler={
                "size_mb": rounded(sum(known), 3), "duration_s": duration, "files_ok": present,
                "missing_frames": missing,
            },
            warnings=warnings,
        )  # fmt: skip


def speed_card(speeds: list[tuple[float | None, float | None]]) -> dict[str, Any]:
    """sim.insan_hizi of the card: the chosen speed of the person over the recording (SimStates.speeds). secim: one
    speed ("3,5 m/s", or "rotadaki gibi") or "değişti"; degisimler: the first heard and every change, with its sim
    time (ozet tells the speed of the route from them, karsilastir gives no verdict on trials at different speeds)."""
    if not speeds:
        return {
            "secim": speed_text(None),
            "degisimler": [],
            "kaynak": "Rota kutusundan hız gelmedi (hız seçimini bilmeyen eklenti ya da rotasız dünya): rotadaki gibi",
        }
    values = {speed for _, speed in speeds}
    return {
        "secim": speed_text(speeds[0][1]) if len(values) == 1 else "değişti",
        "degisimler": [{"t_sim": rounded(t, 3), "hiz_m_s": speed} for t, speed in speeds],
        "kaynak": "/auto_follow/sim_durum, Rota kutusu (InsanHareket, ayarlar.secilen_hiz_m_s)",
    }


def slot_option(entry: dict[str, Any] | None, option: str, kaynak: str) -> dict[str, Any]:
    """A slot of the card: its option, the name of its block, where it was learnt, its settings if they are told."""
    out: dict[str, Any] = {"option": option, "name": (entry or {}).get("name"), "kaynak": kaynak}
    if entry and entry.get("ayarlar"):
        out["ayarlar"] = entry["ayarlar"]
    return out


def slot_list(
    card: dict[str, Any],
    arguments: argparse.Namespace,
    vision: VisionStatus,
    sim: SimStates,
    blocks: dict[str, list[dict[str, Any]]],
) -> dict[str, dict[str, Any]]:
    """Which option ran in which slot, by the names of the catalogues (bloklar.yuvalar of the card), in the order of
    SLOTS: the Vision chain's from its status ("yok" if none came), the others from what the record knows."""
    slots: dict[str, dict[str, Any]] = {}
    heard = f"Vision durumu (UDP {vision.port})"
    missing = f"Vision durumu gelmedi ({vision.reason or f'UDP {vision.port}'})"
    for slot in SLOTS[:6]:
        entry = vision.slots.get(slot)
        slots[slot] = (
            slot_option(entry, str(entry.get("option")), heard) if entry else slot_option(None, "yok", missing)
        )
        if len(vision.seen.get(slot, [])) > 1:
            slots[slot]["degisti"] = vision.seen[slot]
    sim_card = card.get("sim") or {}
    follower = ((card.get("bloklar") or {}).get("takipci") or {}).get("ad") or ""
    used = [option for mode, option in FOLLOWERS.items() if mode in follower]
    slots["takip_modu"] = slot_option(None, "+".join(used) or "yok", "olaylar.txt (ULog'un modları)")
    slots["dron"] = slot_option(None, "px4", "sabit: PX4 v1.17.0")
    slots["dunya_insan"] = slot_option(None, sim_card.get("dunya") or arguments.dunya, "kayıt")
    if sim_card.get("insan_boyu_m"):
        slots["dunya_insan"]["ayarlar"] = {"insan_boyu": sim_card["insan_boyu_m"]}
    slots["rota"] = slot_option(None, sim_card.get("rota") or "yok", "gercek_degerler.csv")
    for slot, running, absent in (("ground_truth", "acik", "kapali"), ("konum_kaynagi", "sim_konum_paylas", "yok")):
        entry = sim.of(slot)
        if entry is not None:
            slots[slot] = slot_option(entry, str(entry.get("option") or running), "/auto_follow/sim_durum")
            note = sim.note(slot, (card.get("saat") or {}).get("kayit_basi_sim_s"))
            if note:
                slots[slot]["not"] = note
        elif slot in blocks:
            slots[slot] = slot_option(None, running, "çalışan süreçler")
        else:
            slots[slot] = slot_option(None, absent, "çalışmıyordu")
    slots["kayit"] = slot_option(None, arguments.video, "sim_kayit --video")
    return {slot: slots[slot] for slot in SLOTS}


def restart_if_appeared(px4: Px4, late: list[str], now: bool) -> tuple[list[str], tuple[bool, str] | None]:
    """The one way PX4's logger is made to take a topic of `late` (of LATE_TOPICS) that appeared after it started:
    PX4 lists the topics it logs once, when the logger starts (logged_topics.cpp:70-72, 463; logger.cpp:598), so a
    LOGGING_START of the live stream does not add them, only `logger stop` + `logger start` does. If any of them is
    published now, the logger is started again (Px4.restart_logger; now: and told to log at once, armed or not).
    sim_kayit (restart_for_late_topics) and the PX4 bridge (px4_kopru.LateTopics, when no trial is recorded) use it.
    (the topics that appeared, (done, what PX4 said) if the logger was started again, else None)."""
    appeared = [t for t in late if px4.has_topic(t)]
    return appeared, (px4.restart_logger(now=now) if appeared else None)


def restart_for_late_topics(px4: Px4, late: list[str], recording: Recording) -> list[str]:
    """Starts PX4's logger again if a topic of LATE_TOPICS it started without has appeared (restart_if_appeared), so
    that the topic goes into the ULog: the trial then has a second ULog from that moment on (px4_2.ulg), which ozet
    joins to the first. The topics still missing."""
    appeared, restarted = restart_if_appeared(px4, late, now=True)
    if restarted is None:
        return late
    done, said = restarted
    with (recording.folder / dk.TERMINAL / "px4_logger.txt").open("a", encoding="utf-8") as file:
        file.write(said + "\n")
    new = px4.log_file()
    if new is not None and new != px4.log_file_seen:  # the live state follows the new ULog, not the closed one
        if px4.log_file_seen is not None:
            px4.earlier_logs.append(px4.log_file_seen)
        px4.log_file_seen = new
    recording.note(
        "kayit",
        "PX4 kaydedicisi yeniden başlatıldı: yeni topic'ler ULog'a girsin" if done else "PX4 kaydedicisi başlatılamadı",
        f"{', '.join(appeared)}; {new.name if new else said[-200:]}",
    )
    return [t for t in late if t not in appeared]


def person_height(told: float | None) -> tuple[float, str]:
    """The height of the person for the card and where it comes from: what the plugin of the person told on
    /model/insan/boy, or PERSON_HEIGHT if it told nothing (a plugin built before it could tell it)."""
    if told is not None:
        return round(told, 3), "/model/insan/boy (Gazebo'daki insan eklentisi)"
    return PERSON_HEIGHT, f"varsayılan: {person_topic('boy')} topic'inden bir şey gelmedi"


def link_or_copy(source: Path, target: Path) -> str:
    """target as a hard link to source (no second copy on the disk), or a copy on another disk; how it was done."""
    try:
        os.link(source, target)
        return "bağlantı"
    except OSError:
        shutil.copy2(source, target)
        return "kopya"


def video_codec(path: Path) -> str | None:
    """How the video is encoded, as ffprobe tells it ("h264 High 4:4:4 Predictive, yuv444p, 1920×1080": the stream
    of GstCameraSystem, which is decoded in software, ~1 core at RTF 1); None if it cannot be read."""
    try:
        done = subprocess.run(
            ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
             "stream=codec_name,profile,pix_fmt,width,height", "-of", "json", str(path)],
            capture_output=True, text=True, timeout=20, check=False,
        )  # fmt: skip
        stream = json.loads(done.stdout)["streams"][0]
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, IndexError):
        return None
    name = f"{stream['codec_name']} {stream.get('profile', '')}".strip()
    return f"{name}, {stream.get('pix_fmt')}, {stream['width']}×{stream['height']}"


def size_text(path: Path) -> str:
    return f"{path.stat().st_size / 1e6:.1f} MB" if path.exists() else "-"


def status_line(recording: Recording, started: float) -> str:
    """The line printed every SHOW_EVERY seconds."""
    wall = time.monotonic() - started
    speed = recording.speed(10.0)
    frames = recording.count_frames()
    px4 = recording.px4
    log = px4.log_file_seen
    ulog = sum(size_of(p) for p in [log, *px4.earlier_logs] if p is not None) / 1e6
    parts = [
        f"kayıt {int(wall // 60):02d}:{int(wall % 60):02d}",
        f"sim {recording.t_sim or 0.0:.1f} sn",
        f"RTF {speed:.2f}" if speed is not None else "RTF ?",
        f"video {frames} kare",
        f"ULog {ulog:.1f} MB" if log else "ULog -",
        f"ground truth {size_text(recording.folder / dk.TRUTH)}",
        recording.told,
    ]
    return "  ".join(parts)


def finish_card(
    card: dict[str, Any],
    recording: Recording,
    ulogs: list[Path],
    gz_log: Path | None,
    vision: VisionStatus,
    proc: Path = Path("/proc"),
    blocks: dict[str, list[dict[str, Any]]] | None = None,
) -> None:
    """Fills in what is known once the recording ended; blocks: the block programs seen during it (BlockWatch),
    else those running now."""
    folder = recording.folder
    card["deneme"]["bitis_yerel"] = f"{datetime.datetime.now():%H:%M:%S}"
    card["deneme"]["durum"] = "bitti"
    route, first, last = route_span(folder / dk.TRUTH)
    card["sim"]["rota"] = route
    card["sim"]["insan_hizi"] = speed_card(recording.sim_states.speeds)
    card["saat"]["rota_basi_sim_s"], card["saat"]["rota_sonu_sim_s"] = first, last
    card["sim"]["sim_hizi_ortalama"] = round(recording.speed() or 0.0, 3) or None
    if blocks is None:
        blocks = block_programs(os.environ.get("GZ_PARTITION"), proc)
    for block, programs in blocks.items():
        if card["bloklar"].get(block) is None:
            card["bloklar"][block] = programs[0] if len(programs) == 1 else {"ad": "birden çok", "programlar": programs}
    if ulogs:
        try:
            chosen, changed = dk.ulog_parameters(dk.ulog_at(ulogs, first), first)
            card["bloklar"]["takipci"]["px4_parametreleri"] = chosen
            card["bloklar"]["takipci"]["varsayilandan_farkli"] = changed or None
            card["bloklar"]["takipci"]["parametre_degisimleri"] = dk.ulog_parameter_changes(ulogs)
            card["yazilim"]["px4_ikili_ulogda"] = dk.ulog_version(ulogs[0])
        except Exception as error:  # noqa: BLE001 - a broken ULog must not lose the rest of the card
            recording.say(f"UYARI: ULog okunamadı ({error}); parametreler karta yazılmadı.")
    modes = [e.olay.removeprefix("mod: ") for e in dk.read_events(folder / dk.EVENTS) if e.olay.startswith("mod: ")]
    used = [m for m in dk.FOLLOW_MODES if m in modes]
    card["bloklar"]["takipci"]["ad"] = " + ".join(used) if used else None
    recipe = dk.read_recipe(folder)
    if recipe is not None:
        merge_recipe(card, recipe)
    card["kayitlar"]["ulog"] = [u.name for u in ulogs]
    card["kayitlar"]["gazebo_kaydi"] = dk.GAZEBO_LOG if gz_log else None
    if (folder / dk.FRAMES).exists():
        count, first, last, copies = recording.frames_state if recording.count_frames() else (0, None, None, 0)
        option = recording.arguments.video
        delay = (dk.stream_delay(option)[0] or 0.0) / 1000
        gazebo = recording.gazebo_frames(first, last, delay) if first is not None and recording.pictures else None
        card["kayitlar"]["video"] = {
            "dosya": dk.VIDEO,
            "boyut": option,
            "kodlama": video_codec(folder / dk.VIDEO),
            "kare": count,
            "kopya_kare": None if option == STREAM else copies,
            "kopya_notu": dk.STREAM_COPIES
            if option == STREAM
            else "geç gelen Gazebo karesinin yerine bir öncekinin kopyası",
            "gazebo_karesi": gazebo,
            "eksik_kare": gazebo - (count - copies) if gazebo is not None else None,
            "kare_hizi": FPS,
        }
    card["bloklar"]["yuvalar"] = slot_list(card, recording.arguments, vision, recording.sim_states, blocks)
    card["bloklar"]["vision_durumu"] = (
        {"port": vision.port, "paket": vision.packets}
        if vision.packets
        else f"yok ({vision.reason or f'UDP {vision.port}'})"
    )
    card["dosyalar"] = dk.file_list(folder, skip=("gazebo",))  # the session's Gazebo log: not read for its sha256


def write_gazebo_reference(folder: Path, gz_log: Path, span: tuple[float | None, float | None]) -> str:
    """gazebo_kaydi.yaml: the Gazebo log of the session, this trial's span in it, how to play it; and the log itself
    as gazebo/state.tlog (a hard link: the whole session, no second copy). How the log was put there."""
    (folder / "gazebo").mkdir(exist_ok=True)
    how = link_or_copy(gz_log, folder / "gazebo" / "state.tlog")
    reference = {
        "oturum_kaydi": str(gz_log),
        "klasordeki_kopyasi": "gazebo/state.tlog ("
        + ("aynı dosya, sabit bağlantı" if how == "bağlantı" else "kopya")
        + ")",
        "kapsam": "Gazebo oturumunun tamamı (dünya açılınca başlar, kapanınca biter: LogRecord, duz_alan.sdf)",
        "deneme_sim_araligi_s": [span[0], span[1]],
        "oynatma": f"gz sim --playback {gz_log.parent}",
        "not": "Oynatmada dünyanın adı 'default' olur; bir ana atladıktan sonraki ilk ~1 sn'nin kareleri insansız "
        "gelebilir (tasarım 7.3).",
    }
    (folder / dk.GAZEBO_LOG).write_text(yaml.safe_dump(reference, allow_unicode=True, sort_keys=False), "utf-8")
    return how


SCREEN_FILE = "sim_kayit.txt"  # in terminal/ of the trial: everything sim_kayit printed


class Screen:
    """What sim_kayit prints: on its terminal, and once the trial's folder exists also into terminal/sim_kayit.txt
    (keep). When the terminal window is closed, printing fails (OSError 5) and SIGHUP comes: the terminal is
    then left alone (gone), the file goes on, and the ending of the recording is never cut short by a print."""

    def __init__(self, out: Callable[[str], object] = lambda text: print(text, flush=True)) -> None:
        self.out = out
        self.file: Any = None
        self.gone = False

    def keep(self, path: Path) -> None:
        self.file = path.open("a", encoding="utf-8")

    def __call__(self, text: str) -> None:
        if not self.gone:
            try:
                self.out(text)
            except (OSError, RuntimeError):  # RuntimeError: a print from a signal handler inside another print
                self.gone = True
        if self.file is not None:
            with contextlib.suppress(OSError, ValueError):
                self.file.write(text + "\n")
                self.file.flush()

    def close(self) -> None:
        if self.file is not None:
            with contextlib.suppress(OSError):
                self.file.close()
            self.file = None


def summarize(folder: Path, say: Callable[[str], None]) -> None:
    """Runs ozet.py on the folder (its table goes to the screen)."""
    done = subprocess.run([sys.executable, str(SIM / "ozet.py"), str(folder)], capture_output=True, text=True)
    say(done.stdout.rstrip())
    if done.returncode != 0:
        say(f"UYARI: özet yazılamadı:\n{done.stderr.strip()[-2000:]}")
        say(f"Kayıtlar yerinde; özeti sonra yeniden yazmak için: sim_ozet {folder.name}")


def close_recording(
    recording: Recording,
    card: dict[str, Any],
    state: RecordState,
    vision: VisionStatus,
    tell: Callable[[dict[str, Any]], object],
    before: set[Path],
    why: str,
    active: Path,
    proc: Path = Path("/proc"),
    summarize_with: Callable[[Path, Callable[[str], None]], None] = summarize,
    watch: BlockWatch | None = None,
) -> None:
    """The ending of a recording, whatever stopped it (Ctrl+C, kill -TERM, a closed terminal, the simulation, an
    error): PX4's logger started again (the ULog of the trial closed, PX4 logging as before), the recorders stopped,
    the ULogs and their events put into the folder, the Gazebo log referred to, the card finished, the summary
    written. Every step runs even if one before it failed (told as a warning): a print to a closed terminal raises
    OSError 5, and PX4's logger must not be left "on" by it. before: the ULogs there before the recording started."""
    folder, px4, say = recording.folder, recording.px4, recording.say

    def step(what: str, action: Callable[[], object]) -> None:
        try:
            action()
        except Exception as error:  # noqa: BLE001 - the steps after it must still run
            say(f"UYARI: {what} yapılamadı: {error!r}")

    say(f"\nKayıt duruyor ({why})...")
    step(
        "durum mesajı",
        lambda: tell(
            state.entry(time.monotonic(), "off", f"kayıt duruyor ({why}): dosyalar kapanıyor, özet yazılıyor")
        ),
    )
    step("Vision durumunun okunması", lambda: (vision.poll(), vision.close()))
    t_end = recording.t_sim
    recording.note("kayit", "kayıt durdu", why)
    step("olayların yazılması", recording.flush)

    closed: set[Path] = set()  # the ULogs there once the logger stopped: a ULog it opens after is not this trial's

    def logger() -> None:
        if px4.alive():
            _, said = px4.restart_logger(now=False, between=lambda: closed.update(px4.logs()))
            with (folder / dk.TERMINAL / "px4_logger.txt").open("a", encoding="utf-8") as file:
                file.write(said + "\n")
        else:
            closed.update(px4.logs())

    step("PX4 kaydedicisinin yeniden başlatılması", logger)
    step("kaydedicilerin durdurulması", recording.stop_children)

    def unlink_active() -> None:
        if active.is_symlink() and os.readlink(active) == folder.name:
            active.unlink()

    step("aktif bağlantısının kaldırılması", unlink_active)
    ulogs: list[Path] = []

    def take_ulogs() -> None:
        for i, source in enumerate(sorted(closed - before, key=lambda p: p.stat().st_mtime)):
            target = folder / (dk.ULOG if i == 0 else f"px4_{i + 1}.ulg")
            link_or_copy(source, target)
            ulogs.append(target)
            try:
                dk.add_events(folder, dk.ulog_events(target, continued=i > 0))
            except Exception as error:  # noqa: BLE001 - the other records must still be kept
                say(f"UYARI: {target.name}'den olaylar okunamadı: {error}")
        if not ulogs:
            say("UYARI: bu denemede PX4 ULog yazılmadı (px4.ulg yok): PX4'ün ölçümleri özete girmez.")

    step("ULog'un klasöre konması", take_ulogs)
    step("olayların sıralanması", lambda: dk.sort_events(folder))
    found: list[Path] = []

    def gazebo() -> None:
        gz_log = gazebo_log(os.environ.get("GZ_PARTITION"), proc)
        if gz_log is not None:
            write_gazebo_reference(folder, gz_log, (card["saat"]["kayit_basi_sim_s"], t_end))
            found.append(gz_log)
        else:
            say(
                "NOT: Gazebo kaydı (state.tlog) bulunamadı: dünya LogRecord'suz mu açıldı? gazebo_kaydi.yaml yazılmadı."
            )

    step("Gazebo kaydına başvuru", gazebo)

    def fill_card() -> None:
        card["sim"]["insan_boyu_m"], card["sim"]["insan_boyu_kaynagi"] = person_height(recording.height)
        card["sim"]["kamera"] = recording.camera
        card["saat"]["kayit_sonu_sim_s"] = t_end
        seen = watch or BlockWatch(os.environ.get("GZ_PARTITION"), proc)
        seen.look(t_end)
        finish_card(card, recording, ulogs, found[0] if found else None, vision, proc, seen.blocks())

    step("deneme kartının doldurulması", fill_card)
    card["deneme"]["durum"] = "bitti"
    step("deneme kartının yazılması", lambda: dk.write_card(folder, card))
    say(f"\nKayıt bitti: {folder}")
    step("özet", lambda: summarize_with(folder, say))
    step("son durum mesajı", lambda: tell(state.entry(time.monotonic(), "off", f"kayıt bitti: {folder.name}")))


def main() -> int:
    """Records until Ctrl+C; 0 when the trial is in its folder, 1 if it could not start."""
    parser = argparse.ArgumentParser(
        description="Açık simin bir denemesini kendi klasörüne kaydeder: PX4 ULog, ground truth, kamera videosu, "
        "olaylar, Gazebo kaydına başvuru, deneme kartı; durunca özet. Ctrl+C ile durur."
    )
    parser.add_argument("ad", nargs="?", default="deneme", help="denemenin adı (klasör adının sonu), ör. ft_hizli")
    parser.add_argument("--amac", default=None, help="denemenin amacı, karta yazılır")
    parser.add_argument("--kok", type=Path, default=dk.ROOT, help=f"deneme klasörlerinin yeri (varsayılan {dk.ROOT})")
    parser.add_argument("--px4", type=int, default=None, help="PX4'ün örnek numarası (birden çok PX4 açıksa)")
    parser.add_argument(
        "--video", default="yayin", choices=VIDEO_CHOICES,
        help="kamera videosu: yayin (varsayılan: QGroundControl'ün aldığı yayın, yeniden kodlanmadan; sim yavaşlamaz), "
        "720p, 1080p, tam (Gazebo'nun her karesi yeniden kodlanır; sim yavaşlar), yok",
    )  # fmt: skip
    parser.add_argument(
        "--video-portu", type=int, default=5600, help="yayin: GstCameraSystem'in UDP portu (varsayılan 5600)"
    )
    parser.add_argument(
        "--vision-durum", type=int, default=VISION_STATUS_PORT,
        help=f"Vision zincirinin durumunu dinleyen UDP portu (varsayılan {VISION_STATUS_PORT}; arayüzün 5610'u "
        "değil); karta hangi slotta hangi seçenek çalıştığı yazılır. 0 = dinleme",
    )  # fmt: skip
    add_sim_arguments(parser)
    arguments = parser.parse_args()
    screen = Screen()
    say: Callable[[str], None] = screen
    # Listened for from the start: a Ctrl+C while PX4 is looked for, the clock waited for or the logger restarted
    # is heard, not raised (KeyboardInterrupt could leave the logger stopped or the folder half made)
    stop: list[int] = []

    def hung_up() -> None:
        screen.gone = True  # the terminal window was closed: no more printing there (terminal/sim_kayit.txt goes on)

    def on_signal(number: int, _: object) -> None:
        if number == signal.SIGHUP:
            hung_up()
        stop.append(number)

    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, on_signal)

    running = Px4.running()
    chosen = [p for p in running if arguments.px4 is None or p.instance == arguments.px4]
    if len(chosen) != 1:
        if not running:
            say("HATA: açık bir PX4 yok. Önce simi aç (deponun kökünde): make px4_sitl gz_x500_kamera_35_duz_alan")
        else:
            numbers = ", ".join(str(p.instance) for p in running)
            say(f"HATA: açık PX4'ler: {numbers}. Hangisi kaydedilecek? sim_kayit --px4 <numara>")
        return 1
    px4 = chosen[0]
    if arguments.dron == "x500_kamera_35_0" and px4.instance != 0:
        arguments.dron = f"x500_kamera_35_{px4.instance}"  # PX4 names its drone <model>_<instance>
    arguments.video, other_video = unmixed_video(arguments.video, stream_senders(), arguments.video_portu)

    recording_node = Node()
    started_at = datetime.datetime.now()
    moved = dk.move_note() if arguments.kok == dk.ROOT else None  # before the new folder is made
    folder = dk.new_folder(arguments.kok, arguments.ad, started_at)
    screen.keep(folder / dk.TERMINAL / SCREEN_FILE)
    recording = Recording(folder, arguments, px4, say)
    recording_node.subscribe(Clock, clock_topic(arguments.dunya), recording.on_clock)
    wait_until = time.monotonic() + WAIT_CLOCK
    while recording.t_sim is None and time.monotonic() < wait_until and not stop:
        time.sleep(0.1)
    if stop:
        say("Kayıt başlamadan durduruldu; klasör silindi.")
        screen.close()
        shutil.rmtree(folder)
        return 1
    if recording.t_sim is None:
        say(f"HATA: sim saati gelmiyor ({clock_topic(arguments.dunya)}): sim açık mı, dünya {arguments.dunya} mı?")
        screen.close()
        shutil.rmtree(folder)
        return 1
    for topic, kind, callback in (
        (STATUS_TOPIC, StringMsg, recording.sim_states.on_message),
        (person_topic("rota"), StringMsg, recording.on_route_command),
        (person_topic("bolum"), StringMsg, recording.on_route_state),
        (person_topic("cmd_vel"), Twist, recording.on_person_command),
        (person_topic("cmd_yon"), CmdVel2D, recording.on_person_direction),
        (person_topic("boy"), Double, recording.on_height),
        (camera_topic(arguments.dunya, arguments.dron, "camera_info"), CameraInfo, recording.on_camera),
    ):
        recording_node.subscribe(kind, topic, callback)

    card = first_card(folder, arguments, px4, started_at)
    card["saat"]["kayit_basi_sim_s"] = recording.t_sim
    weak_card = graphics_card(card)
    dk.write_card(folder, card)
    active = arguments.kok / dk.ACTIVE
    with contextlib.suppress(OSError):
        if active.is_symlink():
            active.unlink()
        active.symlink_to(folder.name)
    before = px4.logs()
    late = [t for t in LATE_TOPICS if not px4.has_topic(t)]  # the logger now starting will not take them
    done, said = px4.restart_logger(now=True)
    (folder / dk.TERMINAL / "px4_logger.txt").write_text(said + "\n", encoding="utf-8")
    px4.log_file_seen = px4.log_file()
    recording.note("kayit", "kayıt başladı", f"{folder.name}; PX4 örneği {px4.instance}")
    recording.note(
        "kayit",
        "PX4 kaydedicisi yeniden başlatıldı (logger stop, start, on)" if done else "PX4 kaydedicisi başlatılamadı",
        px4.log_file_seen.name if px4.log_file_seen else said[-200:],
    )
    if not done or px4.log_file_seen is None:
        say(f"UYARI: PX4 ULog yazmıyor: {said[-300:]}")

    sim_options = ["--dunya", arguments.dunya, "--dron", arguments.dron]
    recording.start_child(
        "gercek_degerler",
        [sys.executable, str(SIM / "gercek_degerler.py"), "--cikti-dosyasi", str(folder / dk.TRUTH), *sim_options,
         "--insan", arguments.insan],
    )  # fmt: skip
    if arguments.video != "yok":
        video = [sys.executable, str(SIM / "kamera_kaydi.py"), "--klasor", str(folder), "--boyut", arguments.video,
                 "--port", str(arguments.video_portu)]  # fmt: skip
        recording.start_child("kamera", [*video, *sim_options])
    say(f"Kayıt: {folder}\nDurdurmak için Ctrl+C.")
    for told in (weak_card, other_video):
        if told:
            say(told)
    if moved:
        say(moved)
    warning = dk.storage_warning(arguments.kok)
    if warning:
        say(warning)
    status_publisher = recording_node.advertise(STATUS_TOPIC, StringMsg)

    def tell(entry: dict[str, Any]) -> None:
        message = StringMsg()
        try:
            message.data = status_text(entry)
        except ValueError:  # longer than STATUS_LIMIT (a very long name and every warning): the first warning only
            entry["warnings"] = entry["warnings"][:1]
            message.data = status_text(entry)
        status_publisher.publish(message)

    vision = VisionStatus(arguments.vision_durum)
    if vision.reason:
        say(f"NOT: Vision durumu {vision.reason}; karttaki Vision slotları 'yok' olur.")
    state = RecordState(recording, time.monotonic(), card["saat"]["kayit_basi_sim_s"], warning)

    watch = BlockWatch(os.environ.get("GZ_PARTITION"))
    watch.look(recording.t_sim)
    started = time.monotonic()
    shown = looked = 0.0
    planned = time.monotonic()  # the next message of the live state: on a plan, so that the 0.2 s steps of this
    # loop make two a second, not one every 0.6 s
    failure: Exception | None = None
    try:
        while not stop and not recording.restarted and px4.alive():
            time.sleep(0.2)
            recording.flush()
            vision.poll()
            now = time.monotonic()
            if now >= planned - 0.1:
                planned = planned + STATUS_PERIOD if now - planned < STATUS_PERIOD else now + STATUS_PERIOD
                tell(state.entry(now))
            if time.monotonic() - shown >= SHOW_EVERY:
                shown = time.monotonic()
                say(status_line(recording, started))
            if time.monotonic() - looked >= LATE_EVERY:
                looked = time.monotonic()
                watch.look(recording.t_sim)
                recording.look_for_another_stream(stream_senders())
                if late:
                    late = restart_for_late_topics(px4, late, recording)
    except Exception as error:  # noqa: BLE001 - the ending must still run: PX4's logger is left "on" otherwise
        failure = error
        say(f"HATA: kayıt durdu: {error!r}")
    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):  # a second Ctrl+C must not cut the ending short
        signal.signal(number, lambda n, _: hung_up() if n == signal.SIGHUP else say("Kayıt kapanıyor, bekle..."))
    if failure is not None:
        why = "hata"
    elif stop:
        why = {signal.SIGINT: "Ctrl+C", signal.SIGTERM: "kill -TERM", signal.SIGHUP: "terminal kapandı"}[stop[0]]
    else:
        why = "sim yeniden başladı" if recording.restarted else "PX4 kapandı"
    close_recording(recording, card, state, vision, tell, before, why, active, watch=watch)
    time.sleep(0.3)  # gz-transport sends from its own thread: the last message must go out before os._exit
    warning = dk.storage_warning(arguments.kok)
    if warning:
        say(warning)
    say(f"\nKlasör: {folder}\nİki denemeyi karşılaştırmak için: sim_karsilastir {dk.trial_name(folder)} <öbür deneme>")
    screen.close()
    return 0 if failure is None else 1


if __name__ == "__main__":
    code = main()
    # As gercek_degerler.py: leave without shutting Python down, the thread of gz-transport may be in a callback.
    with contextlib.suppress(OSError):  # the terminal may be gone
        sys.stdout.flush()
        sys.stderr.flush()
    os._exit(code)
