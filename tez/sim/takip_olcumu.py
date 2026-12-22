"""The follow measurement (m06, agent-os/specs/2026-12-22-m06-takip-olcumu): how fast a person AUTO FOLLOW (m15) can
follow, and with how late a direction. Every run is a simulation of its own without windows: PX4 and Gazebo, the
perfect box (kutu_paylas.py), the Vision chain with a preset, the recording (kayit.py), take-off, AUTO FOLLOW, the
route takip_testi at one speed; its summary is ozet.py's. m15's code and the Vision repository are only run.

    P=~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python       # the analysis environment (tez/env/VERSIONS.md)
    $P tez/sim/takip_olcumu.py kos 1.4_pi_varsayilan_1 --kok <folder> --vision <Vision repository>    # one run
    $P tez/sim/takip_olcumu.py hepsi --kok <folder> --vision <Vision repository> --yan-yana 2         # what is left
    $P tez/sim/takip_olcumu.py tablo --kok <folder>                                                   # the table

Runs beside each other have their own Gazebo partition and PX4 instance (from 1; 0 is the simulation the team opens
by hand). A simulation or a QGroundControl of somebody else stops the measurement; it goes on where it was.
"""

import argparse
import contextlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import yaml

import ozet
from sim_ortak import speed_text

SIM = Path(__file__).resolve().parent
REPO = SIM.parents[1]
ROUTE = "takip_testi"
SECTIONS = ("yerinde", "duz", "dur_kalk", "donus", "slalom", "daire", "geri")

# The runs of parts A and A2 of the spec
SPEEDS = (0.8, 1.4, 2.5, 3.5)  # [m/s] of the person on the whole route
REPEATS = 3
SETTINGS = {  # parameters of m15 that are changed
    "varsayilan": {},
    "hizli": {"AF_VEL_MAX": 5, "AF_K_FF": 1},
    "hizsiniri": {"AF_VEL_MAX": 5},  # A2: which of the two makes the following worse
}


@dataclass(frozen=True)
class Timing:
    """When the directions arrive: a preset of the Vision chain and the directions a second it makes."""

    preset: str
    rate: float


TIMINGS = {"pi": Timing("kusursuz_pi_zamanlamasi", 30), "dizustu": Timing("kusursuz_gecikmeli", 10)}

# The measure of success and the rules of a run that counts: the spec's, written before the runs
IN_VIEW = 95.0  # [%] of a section with at least half of the person in the picture
SPEED_MIN = 0.95  # sim seconds a real second
RATE_MIN = 0.9  # of the directions a second the timing has
HOLES_MAX_S = 0.5  # [s] of the ULog, together
ROUTE_DONE = 97.0  # [%] of the route a finished run has told last (the plugin ends at 99)
ATTEMPTS = 3  # runs that do not count before a setting is only reported
FOLLOWED, STRUGGLED, LOST, NOT_MEASURED = "izliyor", "zorlanıyor", "kaybetti", "ölçülemedi"
MOTION = "hareket.json"  # next to ozet.json: how hard the drone moved (motion)

# The simulations
WORLD = "duz_alan"
STREAM = re.compile(r"[ \t]*<plugin [^>]*GstCameraSystem.*?</plugin>\n", re.S)  # QGroundControl's video
PARTITION = "takip_olcumu_"  # + PX4 instance: the Gazebo partition of a run
DRONE = "x500_kamera_35"
HEIGHT = 9.0  # [m] MIS_TAKEOFF_ALT of the airframe 22001
AUTO_FOLLOW = 23  # vehicle_status.nav_state of the external mode 1
ARMED = 2  # vehicle_status.arming_state
FOLLOWING = 1  # auto_follow_status.state: a target is followed
MODES = {23: "AUTO FOLLOW", 4: "Hold", 5: "Return", 17: "Takeoff", 18: "Land"}
LONGEST_S = 900.0  # [s] of a route: the slowest one takes ~500
STOPPED = 4  # exit code: a simulation of somebody else is open


# --- the runs --------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Case:
    """One run."""

    speed: float
    timing: str
    setting: str
    repeat: int

    @property
    def name(self) -> str:
        return f"{self.speed}_{self.timing}_{self.setting}_{self.repeat}"

    @classmethod
    def read(cls, name: str) -> "Case":
        speed, timing, setting, repeat = name.split("_")
        if timing not in TIMINGS or setting not in SETTINGS:
            raise ValueError(name)
        return cls(float(speed), timing, setting, int(repeat))


def plan() -> list[Case]:
    """Every setting once, then again: the map covers all of them even if the measurement is cut."""
    return [
        Case(speed, timing, setting, repeat)
        for repeat in range(1, REPEATS + 1)
        for setting in SETTINGS
        for timing in TIMINGS
        for speed in SPEEDS
    ]


# --- what a run says -------------------------------------------------------------------------------------------------


def loss(summary: dict[str, Any]) -> dict[str, Any] | None:
    """Where the mode gave the person up by itself on the route, None if it did not."""
    drops = summary["modlar"]["takipten_dusus"]
    return next((d for d in drops if d["not"].startswith("kayip")), None)


def section_results(summary: dict[str, Any]) -> dict[str, str]:
    """Followed, struggled, lost or not measured, for every section of the route."""
    lost = loss(summary)
    out: dict[str, str] = {}
    for section in SECTIONS:
        measured = summary["bolumler"].get(section)
        if LOST in out.values() or not measured:
            out[section] = NOT_MEASURED
        elif lost and lost["bolum"] == section:
            out[section] = LOST
        else:
            out[section] = FOLLOWED if measured["en_az_yarisi_goruntude_yuzde"] >= IN_VIEW else STRUGGLED
    return out


def followed_seconds(summary: dict[str, Any]) -> tuple[float, bool]:
    """How long the mode was on during the route, and whether it was on when the route began."""
    start = summary["rota"]["basi_sim_s"]
    on = any(a <= start and (b is None or b > start) for a, b in summary["modlar"]["araliklar"])
    return sum(b - a for a, b in spans(summary)), on


def invalid_reasons(summary: dict[str, Any], case: Case) -> list[str]:
    """Why the run does not count (the spec's "Geçerli koşu"); empty if it does."""
    reasons = []
    speed = summary["kart"]["sim"].get("sim_hizi_ortalama")
    if speed is None or speed < SPEED_MIN:
        reasons.append(f"sim hızı {speed} (en az {SPEED_MIN})")
    walked = summary["rota"]["insan_hizi"]
    if walked["degisti"] or walked["hiz_m_s"] != case.speed:
        reasons.append(f"insan {speed_text(walked['hiz_m_s'])} yürüdü (istenen {speed_text(case.speed)})")
    seconds, on = followed_seconds(summary)
    if not on:
        reasons.append("AUTO FOLLOW rota başlarken açık değildi")
    if any(d["not"].startswith("elle") for d in summary["modlar"]["takipten_dusus"]):
        reasons.append("mod elle değiştirildi")
    if loss(summary) is None and summary["rota"]["son_yuzde"] < ROUTE_DONE:
        reasons.append(f"rota yarım kaldı (%{summary['rota']['son_yuzde']})")
    px4 = summary["px4"]
    if not px4 or not px4["genel"]:
        return [*reasons, "ULog yok"]
    rate = TIMINGS[case.timing].rate
    got = (px4["genel"]["kabul_edilen_mesaj"] + px4["genel"]["hedef_yok_mesaji"]) / max(seconds, 1e-3)
    if on and got < RATE_MIN * rate:
        reasons.append(f"saniyede {got:.1f} yön geldi (beklenen {rate:g})")
    holes = sum(h["sure_s"] for h in px4["ulog_delikleri"])
    if holes >= HOLES_MAX_S:
        reasons.append(f"ULog'da {holes:.2f} sn delik")
    return reasons


def spans(summary: dict[str, Any]) -> list[tuple[float, float]]:
    """When the mode was on during the route, in sim time."""
    start = summary["rota"]["basi_sim_s"]
    end = start + summary["rota"]["sure_s"]
    ends = [(max(a, start), end if b is None else min(b, end)) for a, b in summary["modlar"]["araliklar"]]
    return [(a, b) for a, b in ends if b > a]


def motion(attitude: dict[str, Any], rates: dict[str, Any], during: list[tuple[float, float]]) -> dict[str, float]:
    """The largest tilt and turn of the drone while the mode was on, from PX4's own estimates (vehicle_attitude,
    vehicle_angular_velocity)."""

    def inside(timestamp: Any) -> np.ndarray:
        t = np.asarray(timestamp) / 1e6
        return np.any([(t >= a) & (t <= b) for a, b in during], axis=0)

    upright = 1 - 2 * (np.asarray(attitude["q[1]"]) ** 2 + np.asarray(attitude["q[2]"]) ** 2)
    tilt = np.degrees(np.arccos(np.clip(upright, -1, 1)))[inside(attitude["timestamp"])]
    turn = np.degrees(np.abs(rates["xyz[2]"]))[inside(rates["timestamp"])]
    return {"egim_en_cok_derece": round(float(tilt.max()), 1), "donus_en_cok_derece_s": round(float(turn.max()), 1)}


def followed_metrics(trial: ozet.Trial, during: list[tuple[float, float]]) -> dict[str, float]:
    """The distance to the person and the longest loss while the mode was on: ozet's, without the seconds after Hold
    (the person walks on, the drone stays)."""
    t = trial.truth.t
    inside = np.any([(t >= a) & (t <= b) for a, b in during], axis=0)
    found = ozet.truth_metrics(trial, trial.truth[inside])
    return {k: found[k] for k in ("uzaklik_hatasi_mutlak_p95_m", "en_uzun_kayip_s")} | {"takip_s": found["sure_s"]}


def write_motion(trial: Path, summary: dict[str, Any]) -> None:
    """hareket.json of a trial, from its ULog and its ground truth."""
    from pyulog import ULog

    topics = ["vehicle_attitude", "vehicle_angular_velocity"]
    data = {d.name: d.data for d in ULog(str(trial / "px4.ulg"), topics).data_list}
    found = motion(data[topics[0]], data[topics[1]], spans(summary))
    found |= followed_metrics(ozet.read_trial(trial, with_ulog=False), spans(summary))
    (trial / MOTION).write_text(json.dumps(found), encoding="utf-8")


# --- the table -------------------------------------------------------------------------------------------------------


def cell(results: Iterable[str]) -> str:
    """The repeats of one section as one word, the worst result first."""
    results = list(results)
    if not results:
        return "–"
    for word in (LOST, STRUGGLED):
        if word in results:
            return f"{word} {results.count(word)}/{REPEATS}"
    count = results.count(FOLLOWED)
    if not count:
        return NOT_MEASURED
    return FOLLOWED if count == REPEATS else f"{FOLLOWED} {count}/{REPEATS}"


def followed(repeats: list[dict[str, str]]) -> bool:
    """The spec's "izliyor" of a setting at a speed: every section of every repeat."""
    return len(repeats) == REPEATS and all(r == FOLLOWED for repeat in repeats for r in repeat.values())


def highest_followed(runs: dict[Case, dict[str, str]], timing: str, setting: str) -> float | None:
    """The highest measured speed that is followed, with every slower one."""
    best = None
    for speed in SPEEDS:
        if not followed([r for c, r in runs.items() if (c.speed, c.timing, c.setting) == (speed, timing, setting)]):
            break
        best = speed
    return best


def summaries(root: Path, case: Case) -> list[dict[str, Any]]:
    """The summaries of the attempts of a run, in their order."""
    out = []
    for path in sorted((root / case.name).glob("*/20*/ozet.json"), key=lambda p: int(p.parts[-3])):
        moved = path.with_name(MOTION)
        extra = json.loads(moved.read_text(encoding="utf-8")) if moved.exists() else {}
        out.append(json.loads(path.read_text(encoding="utf-8")) | {"hareket": extra})
    return out


def valid_runs(root: Path) -> dict[Case, dict[str, Any]]:
    """The summary of every run that counts."""
    out = {}
    for case in plan():
        good = [s for s in summaries(root, case) if not invalid_reasons(s, case)]
        if good:
            out[case] = good[0]
    return out


def remaining(root: Path, cases: list[Case]) -> list[Case]:
    """The runs that have no attempt that counts and fewer than ATTEMPTS that do not."""
    done = valid_runs(root)
    return [c for c in cases if c not in done and len(summaries(root, c)) < ATTEMPTS]


def next_folder(root: Path, case: Case) -> Path:
    """The folder of the next attempt."""
    earlier = [int(p.name) for p in (root / case.name).glob("*") if p.name.isdigit()]
    return root / case.name / str(max(earlier, default=0) + 1)


def setting_text(setting: str) -> str:
    """A setting as the table names it: its parameters."""
    return ", ".join(f"{name} {value}" for name, value in SETTINGS[setting].items()) or "varsayılan"


def worst(repeats: list[dict[str, Any]], *keys: str) -> float | None:
    """The largest value of a number of the summaries, None if none has it."""
    values = []
    for summary in repeats:
        value: Any = summary
        for key in keys:
            value = (value or {}).get(key)
        if value is not None:
            values.append(float(value))
    return max(values, default=None)


def motion_table(summary_of: dict[Case, dict[str, Any]]) -> list[str]:
    """How the drone moved while it followed: no limits, the worst of the repeats."""
    columns = [
        ("Uzaklık hatası, %95 sınırı (m)", 1, ("hareket", "uzaklik_hatasi_mutlak_p95_m")),
        ("En uzun kayıp (sn)", 1, ("hareket", "en_uzun_kayip_s")),
        ("Hedefsiz bekleyiş sayısı", 0, ("px4", "genel", "kayip_bekle_girisi")),
        ("En büyük eğim (°)", 0, ("hareket", "egim_en_cok_derece")),
        ("En büyük dönüş hızı (°/s)", 0, ("hareket", "donus_en_cok_derece_s")),
        ("Gecikme, medyan (ms)", 0, ("px4", "genel", "gecikme_ortanca_ms")),
    ]
    lines = [
        "Hareket (eşiksiz, bilgi; tekrarların en kötüsü, mod insanı bıraktıysa o ana kadar):",
        "",
        "| Zamanlama | Ayar | İnsan (m/s) | " + " | ".join(name for name, _, _ in columns) + " |",
        "|" + "---|" * (len(columns) + 3),
    ]
    for timing in TIMINGS:
        for setting in SETTINGS:
            for speed in SPEEDS:
                own = [s for c, s in summary_of.items() if (c.speed, c.timing, c.setting) == (speed, timing, setting)]
                values = [(worst(own, *keys), digits) for _, digits, keys in columns]
                cells = ["–" if v is None else f"{v:.{digits}f}" for v, digits in values]
                lines.append("| " + " | ".join([timing, setting_text(setting), f"{speed:g}", *cells]) + " |")
    return lines


def table(root: Path) -> str:
    """The results as Markdown: a row for every setting and speed, a column for every section."""
    summary_of = valid_runs(root)
    runs = {case: section_results(s) for case, s in summary_of.items()}
    lines = [
        f"Geçerli koşu: {len(runs)}/{len(plan())}. Hücre: {REPEATS} tekrarın en kötü sonucu.",
        "",
        "| Zamanlama | Ayar | İnsan (m/s) | " + " | ".join(SECTIONS) + " | Bıraktığı an (rota sn) |",
        "|" + "---|" * (len(SECTIONS) + 4),
    ]
    for timing in TIMINGS:
        for setting in SETTINGS:
            for speed in SPEEDS:
                own = [c for c in runs if (c.speed, c.timing, c.setting) == (speed, timing, setting)]
                cells = [cell(runs[c][s] for c in own) for s in SECTIONS]
                losses = [f"{at['t_rota_s']:.0f}" for c in own if (at := loss(summary_of[c]))]
                row = [timing, setting_text(setting), f"{speed:g}", *cells, ", ".join(losses) or "–"]
                lines.append("| " + " | ".join(row) + " |")
    lines += ["", *motion_table(summary_of), "", "Bütün bölümleri üç tekrarda da izlenen en yüksek hız:", ""]
    for timing in TIMINGS:
        for setting in SETTINGS:
            best = highest_followed(runs, timing, setting)
            lines.append(f"- {timing}, {setting_text(setting)}: " + (f"{best:g} m/s" if best else "yok"))
    bad = [
        f"- {c.name}, {i}. deneme: {'; '.join(why)}"
        for c in plan()
        for i, s in enumerate(summaries(root, c), start=1)
        if (why := invalid_reasons(s, c))
    ]
    return "\n".join([*lines, *(["", "Sayılmayan koşular:", "", *bad] if bad else [])])


# --- one run ---------------------------------------------------------------------------------------------------------


class RunError(RuntimeError):
    """The run cannot go on; the message is shown."""


class OtherSimulationError(RunError):
    """Somebody else opened a simulation."""


def environment(pid: int) -> dict[str, str]:
    """The environment a process was started with (empty if it is gone or not ours)."""
    try:
        raw = Path(f"/proc/{pid}/environ").read_bytes().decode(errors="replace")
    except OSError:
        return {}
    return dict(line.split("=", 1) for line in raw.split("\0") if "=" in line)


def command_line(pid: int) -> str:
    try:
        return Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").replace("\0", " ").strip()
    except OSError:
        return ""


def processes() -> list[int]:
    return [int(p.name) for p in Path("/proc").iterdir() if p.name.isdigit()]


def other_simulation() -> str | None:
    """A PX4, Gazebo, QGroundControl or interface that is not of this measurement: their load and their MAVLink
    links would change the results."""
    for pid in processes():
        line = command_line(pid)
        program = os.path.basename(line.split(" ")[0])
        if program in ("px4", "af_arayuz") or program.startswith("QGroundControl") or line.startswith("gz sim"):
            if not environment(pid).get("GZ_PARTITION", "").startswith(PARTITION):
                return f"{program} (süreç {pid})"
    return None


def status_port(instance: int) -> int:
    """Where the chain of a run sends its status and its record listens (the team's: 5610 and 5614)."""
    return 5614 + 100 * instance


def chain_preset(vision: Path, preset: str, instance: int, folder: Path) -> Path:
    """The preset with the drone, the ports and the record folder of this run, written into the run's folder."""
    told = yaml.safe_load((vision / f"config/tarifler/{preset}.yaml").read_text(encoding="utf-8"))
    profile = yaml.safe_load((vision / "config/profil/sim.yaml").read_text(encoding="utf-8"))
    told["kare_kaynagi"] = profile["kare_kaynagi"] | {"dron": f"{DRONE}_{instance}"}
    told["mavlink"] = {"baglanti": f"udpin:127.0.0.1:{14540 + instance}"}  # px4-rc.mavlink: 14540 + instance
    told["durum"] = {"adresler": [f"127.0.0.1:{status_port(instance)}"]}
    told["komut"] = {"adres": f"127.0.0.1:{status_port(instance) + 1}"}
    told["kayit"] = {"kok": str(folder / "vision")}
    path = folder / f"{preset}_{instance}.yaml"
    path.write_text(yaml.safe_dump(told, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def world_without_stream(folder: Path) -> Path:
    """The team's world, without the video stream to QGroundControl, in the run's folder: no run has a
    QGroundControl, the chain takes its frames from Gazebo itself, and the stream (x264) takes ~2 cores a simulation
    and goes to every program that listens on 5600, also to the team's."""
    text = (SIM / f"worlds/{WORLD}.sdf").read_text(encoding="utf-8")
    text, taken = STREAM.subn("", text)
    if taken != 1:
        raise RunError(f"{WORLD}.sdf'de görüntü yayını eklentisi bulunamadı")
    path = folder / "worlds" / f"{WORLD}.sdf"
    path.parent.mkdir()
    path.write_text(text, encoding="utf-8")
    return path


class Run:
    """The processes of one run, all in its own Gazebo partition, and its folder."""

    def __init__(self, folder: Path, instance: int, build: Path) -> None:
        self.folder, self.instance, self.build = folder, instance, build
        self.partition = f"{PARTITION}{instance}"
        self.children: dict[str, subprocess.Popen[bytes]] = {}
        self.ended = threading.Event()
        home = folder / "home"  # Gazebo and the chain write into the home folder: not into the user's
        home.mkdir(parents=True)
        kept = {k: v for k, v in os.environ.items() if not k.startswith(("GZ_", "PX4_"))}
        self.display = kept.pop("DISPLAY", "")  # only Gazebo's camera needs it, no window is opened
        kept.pop("WAYLAND_DISPLAY", None)
        self.environment = kept | {
            "HOME": str(home),
            "PYTHONUSERBASE": os.environ.get("PYTHONUSERBASE", str(Path.home() / ".local")),
            "PYTHONDONTWRITEBYTECODE": "1",
            "GZ_PARTITION": self.partition,
            "GZ_IP": "127.0.0.1",
        }

    def say(self, text: str) -> None:
        line = f"[{time.strftime('%T')}] [{self.instance}] {text}"
        print(line, flush=True)
        with (self.folder / "kosu.log").open("a", encoding="utf-8") as log:
            log.write(line + "\n")

    def start(self, name: str, command: list[Any], cwd: Path | None = None, **more: str) -> subprocess.Popen[bytes]:
        with (self.folder / f"{name}.txt").open("ab") as screen:
            child = subprocess.Popen(
                [str(word) for word in command],
                cwd=cwd or self.folder,
                env=self.environment | more,
                stdin=subprocess.DEVNULL,
                stdout=screen,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        self.children[name] = child
        return child

    def screen(self, name: str) -> str:
        return (self.folder / f"{name}.txt").read_text(encoding="utf-8", errors="replace")

    def px4(self, module: str, *arguments: str) -> str:
        """What a command of the pxh> line prints."""
        done = subprocess.run(
            [str(self.build / f"bin/px4-{module}"), "--instance", str(self.instance), *arguments],
            env=self.environment,
            capture_output=True,
            text=True,
            timeout=15,
        )
        return done.stdout + done.stderr

    def field(self, topic: str, name: str) -> float:
        """The latest value of a uORB field; NaN if there is none."""
        found = re.search(rf"^\s+{re.escape(name)}: (-?[\d.]+)", self.px4("listener", topic, "-n", "1"), re.M)
        return float(found[1]) if found else float("nan")

    def wait(self, what: str, true: Callable[[], bool], seconds: float) -> None:
        end = time.monotonic() + seconds
        while not true():
            if time.monotonic() > end:
                raise RunError(f"{what}: {seconds:g} sn'de olmadı")
            time.sleep(0.5)

    def heartbeats(self) -> None:
        """PX4 arms only with a ground station: its heartbeats, to PX4's own port (18570 + instance), so that no
        run listens on QGroundControl's 14550."""
        os.environ["MAVLINK20"] = "1"
        from pymavlink import mavutil

        address = f"udpout:127.0.0.1:{18570 + self.instance}"
        link = mavutil.mavlink_connection(address, source_system=255, source_component=190)
        while not self.ended.wait(1.0):
            with contextlib.suppress(OSError):  # PX4 is not there yet, or already gone
                link.mav.heartbeat_send(mavutil.mavlink.MAV_TYPE_GCS, mavutil.mavlink.MAV_AUTOPILOT_INVALID, 0, 0, 0)

    def left(self) -> list[int]:
        """The processes of the run that still live."""
        return [p for p in processes() if environment(p).get("GZ_PARTITION") == self.partition and command_line(p)]

    def interrupt(self, name: str, seconds: float) -> None:
        """Ctrl+C to one of the programs, and the time to finish."""
        child = self.children.get(name)
        if child is None or child.poll() is not None:
            return
        os.killpg(child.pid, signal.SIGINT)
        with contextlib.suppress(subprocess.TimeoutExpired):
            child.wait(seconds)

    def close(self) -> None:
        """Ends every process of the run: the record first (it closes the ULog), PX4 last."""
        self.ended.set()
        for name, seconds in (("kayit", 60), ("zincir", 20), ("kutu", 5), ("px4", 15)):
            self.interrupt(name, seconds)
        for number in (signal.SIGINT, signal.SIGTERM, signal.SIGKILL):
            for pid in self.left():
                with contextlib.suppress(ProcessLookupError):
                    os.kill(pid, number)
            for _ in range(16):
                if not self.left():
                    break
                time.sleep(0.5)
        left = [command_line(p)[:80] for p in self.left()]
        self.say(f"kapandı; açık kalan süreç: {', '.join(left) or 'yok'}")


def fly(run: Run, vision: Path, preset: str, parameters: dict[str, Any], speed: float, about: str) -> None:
    """The whole run, until the route or the following ends. RunError if it cannot be one that counts."""
    n, work = run.instance, run.folder / "px4"
    work.mkdir()
    shutil.copytree(run.build / "etc", run.folder / "etc")
    gazebo = (run.build / "rootfs/gz_env.sh").read_text(encoding="utf-8")
    gazebo += f"\nexport PX4_GZ_WORLDS='{world_without_stream(run.folder).parent}'\n"
    (work / "gz_env.sh").write_text(gazebo, encoding="utf-8")
    run.start(
        "px4",
        [run.build / "bin/px4", "-i", n, "-d", "-w", work, run.folder / "etc"],
        cwd=work,
        DISPLAY=run.display,
        HEADLESS="1",
        PX4_SYS_AUTOSTART="22001",
        PX4_SIM_MODEL=f"gz_{DRONE}",
        PX4_GZ_WORLD=WORLD,
        GZ_TRANSPORT_SNDHWM="50",
        GZ_TRANSPORT_RCVHWM="50",
    )
    run.say("sim açılıyor")
    run.wait("PX4'ün açılışı", lambda: "Startup script returned successfully" in run.screen("px4"), 180)
    for name, value in parameters.items():
        run.px4("param", "set", name, str(value))
    threading.Thread(target=run.heartbeats, daemon=True).start()
    run.start("kutu", [sys.executable, SIM / "kutu_paylas.py", "--dron", f"{DRONE}_{n}"])

    def armed() -> bool:
        run.px4("commander", "takeoff")
        time.sleep(2)
        return run.field("vehicle_status", "arming_state") == ARMED

    run.wait("Arm ve Takeoff", armed, 90)
    run.wait(f"{HEIGHT:g} m'ye çıkış", lambda: run.field("vehicle_local_position", "z") < 0.3 - HEIGHT, 60)
    run.start("zincir", [vision / ".venv/bin/vision_zinciri", chain_preset(vision, preset, n, run.folder), "--etkin"])
    run.wait("ilk yönler", lambda: run.field("auto_follow_status", "accept_count") > 20, 40)
    options = ["--kok", run.folder, "--px4", n, "--video", "yok", "--vision-durum", status_port(n), "--amac", about]
    record = run.start("kayit", [sys.executable, SIM / "kayit.py", "takip_olcumu", *options])
    run.wait("kaydın başlaması", lambda: "Durdurmak için" in run.screen("kayit"), 60)
    time.sleep(2)
    run.px4("commander", "mode", "ext1")
    run.wait("AUTO FOLLOW", lambda: run.field("auto_follow_status", "state") == FOLLOWING, 10)
    time.sleep(5)  # the drone comes to its own distance before the person walks
    route = run.start("rota", [sys.executable, "-B", SIM / "rota.py", ROUTE, "--hiz", speed])
    if route.wait(30) != 0:
        raise RunError(f"rota başlamadı: {run.screen('rota')[-300:]}")
    run.say(f"rota başladı: {ROUTE}, {speed:g} m/s")
    begun = time.monotonic()
    events = next(run.folder.glob("20*/")) / "olaylar.txt"
    while time.monotonic() - begun < LONGEST_S:
        time.sleep(1)
        if other := other_simulation():
            raise OtherSimulationError(f"başka bir sim açıldı: {other}")
        if record.poll() is not None:
            raise RunError("kayıt koşu bitmeden durdu")
        told = events.read_text(encoding="utf-8") if events.exists() else ""
        if "rota: bitti ya da yok" in told.partition(", bölüm ")[2]:
            run.say("rota bitti")
            break
        state = run.field("vehicle_status", "nav_state")
        if state == state and state != AUTO_FOLLOW:
            run.say(
                f"mod bırakıldı: {MODES.get(int(state), int(state))}, rotanın {time.monotonic() - begun:.0f}. sn'si"
            )
            break
    else:
        raise RunError(f"rota {LONGEST_S:g} sn'de bitmedi")
    time.sleep(3)


def run_case(case: Case, root: Path, vision: Path, build: Path, instance: int) -> int:
    """One run, its summary and what came out of it; the exit code."""
    if other := other_simulation():
        print(f"Açık bir sim var: {other}. Koşu başlatılmadı.")
        return STOPPED
    run = Run(next_folder(root, case), instance, build)
    code = 0
    try:
        about = f"takip ölçümü: {case.name}"
        fly(run, vision, TIMINGS[case.timing].preset, SETTINGS[case.setting], case.speed, about)
    except (RunError, subprocess.TimeoutExpired) as error:
        run.say(f"HATA: {error}")
        code = STOPPED if isinstance(error, OtherSimulationError) else 1
    finally:
        run.close()
    shutil.rmtree(run.folder / "etc", ignore_errors=True)
    if code:  # the record stays, without a summary: it is not counted
        return code
    trial = next(run.folder.glob("20*/"))
    with (run.folder / "ozet.txt").open("w", encoding="utf-8") as screen:
        subprocess.run([sys.executable, str(SIM / "ozet.py"), str(trial)], stdout=screen, stderr=subprocess.STDOUT)
    if not (trial / "ozet.json").exists():
        run.say("HATA: özet çıkmadı (ozet.txt)")
        return 1
    summary = json.loads((trial / "ozet.json").read_text(encoding="utf-8"))
    if summary["px4"] and spans(summary):
        write_motion(trial, summary)
    results = ", ".join(f"{s} {r}" for s, r in section_results(summary).items())
    reasons = invalid_reasons(summary, case)
    run.say(f"{case.name}: {results}" + (f"  SAYILMAZ: {'; '.join(reasons)}" if reasons else ""))
    return 0


# --- all runs --------------------------------------------------------------------------------------------------------


def run_all(root: Path, vision: Path, build: Path, beside: int) -> int:
    """The runs that are left, `beside` of them at a time; stops for somebody else's simulation or three failures
    in a row."""
    lock, stop, busy, failures = threading.Lock(), threading.Event(), set(), [0]
    children: dict[int, subprocess.Popen[bytes]] = {}

    def halt(*_: object) -> None:
        stop.set()
        for child in list(children.values()):
            with contextlib.suppress(ProcessLookupError):
                child.send_signal(signal.SIGTERM)

    signal.signal(signal.SIGINT, halt)
    signal.signal(signal.SIGTERM, halt)

    def work(instance: int) -> None:
        while not stop.is_set():
            with lock:
                left = [c for c in remaining(root, plan()) if c not in busy]
                if not left:
                    return
                busy.add(left[0])
                print(f"Kalan koşu: {len(left) + len(busy) - 1}", flush=True)
            case = left[0]
            command = [sys.executable, __file__, "kos", case.name, "--kok", root, "--vision", vision]
            command += ["--derleme", build, "--ornek", instance]
            children[instance] = subprocess.Popen([str(w) for w in command], start_new_session=True)
            code = children[instance].wait()
            with lock:
                busy.discard(case)
                failures[0] = failures[0] + 1 if code else 0
                if code == STOPPED or failures[0] >= 3:
                    print("Ölçüm durdu; aynı komut kaldığı yerden sürdürür.", flush=True)
                    stop.set()

    workers = [threading.Thread(target=work, args=(i,)) for i in range(1, beside + 1)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()
    return 1 if stop.is_set() else 0


# --- the command -----------------------------------------------------------------------------------------------------


def instance_number(word: str) -> int:
    number = int(word)
    if not 1 <= number <= 9:
        raise argparse.ArgumentTypeError("1–9 arası olmalı (0 elle açılan simindir)")
    return number


def arguments(words: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="AUTO FOLLOW'un insanı izleme ölçümü: penceresiz sim koşuları")
    commands = parser.add_subparsers(dest="komut", required=True)
    one = commands.add_parser("kos", help="tek koşu")
    one.add_argument("kosu", type=Case.read, help="<hız>_<zamanlama>_<ayar>_<tekrar>, ör. 1.4_pi_varsayilan_1")
    one.add_argument("--ornek", type=instance_number, default=1, help="PX4'ün örnek numarası (1–9)")
    every = commands.add_parser("hepsi", help="kalan bütün koşular")
    every.add_argument("--yan-yana", type=instance_number, default=1, help="aynı anda kaç sim (varsayılan 1)")
    for command in (one, every):
        command.add_argument("--vision", type=Path, required=True, help="Vision deposunun klasörü")
        command.add_argument("--derleme", type=Path, default=REPO / "build/px4_sitl_default", help="PX4'ün derlemesi")
    for command in (one, every, commands.add_parser("tablo", help="sonuç tablosu (Markdown)")):
        command.add_argument("--kok", type=Path, required=True, help="koşuların klasörü (deponun dışında)")
    return parser.parse_args(words)


def main() -> int:
    a = arguments()
    root = a.kok.expanduser().resolve()
    if a.komut == "tablo":
        print(table(root))
        return 0
    vision, build = a.vision.expanduser().resolve(), a.derleme.expanduser().resolve()
    if a.komut == "hepsi":
        return run_all(root, vision, build, a.yan_yana)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # so that close() runs
    return run_case(a.kosu, root, vision, build, a.ornek)


if __name__ == "__main__":
    sys.exit(main())
