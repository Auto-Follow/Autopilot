"""From where AUTO FOLLOW (m15) takes the person over when the pilot opens it (m06,
agent-os/specs/2026-12-24-m06-mod-acma): the drone hovers at 9 m, the person stands or walks near, far or at the side,
the mode is opened and 30 s are measured. Every run is a simulation of its own without windows, opened as in
takip_olcumu.py.

    P=~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python       # the analysis environment (tez/env/VERSIONS.md)
    $P tez/sim/mod_acma.py liste                                                          # the names of the runs
    $P tez/sim/mod_acma.py kos duran_12_1 --kok <folder> --vision <Vision repository>     # motion_distance_repeat
    $P tez/sim/mod_acma.py tablo --kok <folder>                                           # the table

`_model` at the end of a name: the real model finds the person, not the ground truth. Three runs can go beside each
other, with --ornek 1, 2 and 3 (two of the real model: it reaches the laptop's limit with two).
"""

import argparse
import json
import math
import os
import signal
import subprocess
import sys
import time
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

import ozet
import sim_ortak
import takip_olcumu as to
from yeniden_bulma import number

DISTANCES = {  # [m] from the drone to the person when the mode is opened, by what the person does
    "duran": (7, 9, 12, 16, 20, 25),  # stands in front of the drone
    "kenar": (9, 12, 20),  # stands EDGE_DEG right of its nose
    "uzaklasan": (9, 12, 16, 20),  # walks away from it
    "yaklasan": (12, 16, 20),  # walks towards it
    "yana": (12, 20),  # walks from right to left in front of it
}
WORDS = {"uzaklasan": "uzaklaşan", "yaklasan": "yaklaşan"}  # as the table writes them
EDGE_DEG = 30.0
WALK = 1.4  # [m/s]
RUN_UP_M = 4.0  # walked before the mode is opened, so that the person already walks evenly
REPEATS = 3
WINDOW_S = 30.0  # [s] measured, from the moment the mode is AUTO FOLLOW
TREND_S = 5.0  # [s] at the end of the window: does the distance still grow?
TIMING = to.TIMINGS["pi"]
MEASURED = "mod_acma.json"  # next to ozet.json: what measure() finds

ARRIVED_M, STAND_S, PAUSE_S = 0.5, 2.0, 2.0  # the person is at the beginning; stands before opening, before walking
BAND_STANDING, BAND_WALKING = 1.0, 3.5  # [m] beside the wanted distance; 1.4 m/s behind AF_K_DIST 0.5 is 2.8 m
DISTANCE_OFF, BEARING_OFF, HOVER = 1.0, 5.0, 0.3  # [m], [degrees], [m/s]: how far from the asked place still counts
SPEED_OFF = 0.1  # [m/s] of the person

TOOK, STRUGGLED, GAVE_UP = "tuttu", "zorlandı", "bıraktı"

Place = tuple[float, float]


# --- the runs --------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Case:
    """One run."""

    motion: str
    distance: int
    repeat: int
    model: bool = False
    hold: bool = False  # with the model: the chain waits before it says "no target" (takip_olcumu.py, part F)

    @property
    def name(self) -> str:
        found_by = ("_modelbekle" if self.hold else "_model") if self.model else ""
        return f"{self.motion}_{self.distance}_{self.repeat}{found_by}"

    @classmethod
    def read(cls, name: str) -> "Case":
        motion, distance, repeat, *model = name.split("_")
        case = cls(motion, int(distance), int(repeat), bool(model), model == ["modelbekle"])
        if case.name != name or case not in plan(case.model, case.hold):
            raise ValueError(name)
        return case

    @property
    def walks(self) -> bool:
        return self.motion not in ("duran", "kenar")

    @property
    def band(self) -> float:
        """[m] beside the wanted distance that is still the wanted distance."""
        return BAND_WALKING if self.walks else BAND_STANDING

    @property
    def bearing(self) -> float:
        """[degrees] left of the drone's nose when the mode is opened."""
        return -EDGE_DEG if self.motion == "kenar" else 0.0

    @property
    def condition(self) -> to.Condition:
        return to.ALL_CONDITIONS[("modelbekle" if self.hold else "model") if self.model else ""]

    @property
    def sim_speed(self) -> float:
        """Sim seconds a real second."""
        return to.MODEL_SPEED if self.model else 1.0


def plan(model: bool = False, hold: bool = False) -> list[Case]:
    """Every place once, then again. With the real model only some of them are run (the spec)."""
    return [
        Case(motion, distance, repeat, model, hold)
        for repeat in range(1, REPEATS + 1)
        for motion, distances in DISTANCES.items()
        for distance in distances
    ]


def way(case: Case) -> tuple[Place, Place | None]:
    """Where the person begins and where they walk to (None: they stand). The drone is at (0, 0) and looks along x."""
    d, far = float(case.distance), RUN_UP_M + WALK * (WINDOW_S + 5)
    if case.motion == "uzaklasan":
        return (d - RUN_UP_M, 0.0), (d - RUN_UP_M + far, 0.0)
    if case.motion == "yaklasan":
        return (d + RUN_UP_M, 0.0), (d + RUN_UP_M - far, 0.0)
    if case.motion == "yana":
        return (d, -RUN_UP_M), (d, far - RUN_UP_M)
    angle = math.radians(case.bearing)
    return (d * math.cos(angle), d * math.sin(angle)), None


def route_text(case: Case) -> str:
    """The route file of a run."""
    (x, y), to_place = way(case)
    last = f"git {to_place[0]:.3f} {to_place[1]:.3f} {WALK}" if to_place else f"bekle {WINDOW_S + 15:g}"
    lines = ["bolum yer", f"git {x:.3f} {y:.3f} {WALK}", f"bekle {PAUSE_S:g}", f"bolum {case.motion}"]
    if to_place:  # a section begins where the person stands
        lines.append(f"git {x:.3f} {y:.3f} {WALK}")
    return "\n".join([*lines, last, ""])


class Opening:
    """Tells when the mode is to be opened: a standing person has stood at their place for STAND_S, a walking one was
    at the beginning and has now come to the distance (in front of the drone, for one who crosses)."""

    def __init__(self, case: Case) -> None:
        self.case = case
        self.begin = way(case)[0]
        self.since: float | None = None  # [s] at the beginning without a break
        self.was_there = False

    def now(self, t: float, drone: Place, person: Place) -> bool:
        if math.dist(person, self.begin) > ARRIVED_M:
            self.since = None
        elif self.since is None:
            self.since = t
        if not self.case.walks:
            return self.since is not None and t - self.since >= STAND_S
        if self.since is not None:  # the person waits there for PAUSE_S; on the way through they are gone at once
            self.was_there = self.was_there or t - self.since >= PAUSE_S / 2
        distance = math.dist(person, drone)
        reached = {
            "uzaklasan": distance >= self.case.distance,
            "yaklasan": distance <= self.case.distance,
            "yana": person[1] >= drone[1],
        }
        return self.was_there and reached[self.case.motion]


# --- the measure -----------------------------------------------------------------------------------------------------


def settled(t: np.ndarray, error: np.ndarray, band: float) -> float | None:
    """[s] from the first time to the one from which on the error stays inside the band; None if it does not."""
    beyond = np.flatnonzero(np.abs(error) > band)
    if not len(beyond):
        return 0.0
    return None if beyond[-1] == len(t) - 1 else float(t[beyond[-1] + 1] - t[0])


def result(given_up: bool, in_view: float) -> str:
    """Taken over, struggled or given up; in_view: [%] of the time with at least half of the person in the picture."""
    if given_up:
        return GAVE_UP
    return TOOK if in_view >= to.IN_VIEW else STRUGGLED


def tilt(roll: np.ndarray, pitch: np.ndarray) -> np.ndarray:
    """[degrees] between the drone's upright and the world's."""
    return np.degrees(np.arccos(np.clip(np.cos(roll) * np.cos(pitch), -1, 1)))


def measure(trial: Path, band: float) -> dict[str, Any]:
    """What happened in the WINDOW_S after the mode was opened (until it gave up), from the ground truth, the events
    and PX4's log."""
    read = ozet.read_trial(trial)
    intervals = ozet.follow_intervals(read)
    if not intervals or not read.ulog:
        raise to.RunError("AUTO FOLLOW hiç açılmadı ya da ULog yok")
    begin, left = intervals[0]
    end = min(begin + WINDOW_S, left)
    rows = read.truth[(read.truth.t >= begin) & (read.truth.t <= end)]
    t = rows.t.to_numpy()
    first = rows.iloc[0]
    ahead = math.atan2(first.person_y - first.drone_y, first.person_x - first.drone_x) - first.drone_yaw
    in_view = ozet.pct(rows.visible.to_numpy() >= ozet.HALF)
    given_up = any(
        d["not"].startswith("kayip") and d["t_sim_s"] <= round(end, 2)
        for d in ozet.mode_summary(read)["takipten_dusus"][:1]
    )
    status = read.ulog["auto_follow_status"]
    status = status[(status.t >= begin) & (status.t <= end)]
    told = (status.accept_count + status.no_target_count).to_numpy()
    distance = rows.ground_distance
    last = rows[rows.t >= t[-1] - TREND_S]
    frames = read.detections
    return {
        "sonuc": result(given_up, in_view),
        "sure_s": round(float(t[-1] - t[0]), 2),
        "goruntude_yuzde": round(in_view, 1),
        "oturma_s": settled(t, (distance - ozet.desired_distance(read, rows)).to_numpy(), band),
        "hedefsiz_bekleyis": len(ozet.stretches(status.state.to_numpy() == 2, status.t.to_numpy())),
        "egim_en_cok_derece": round(float(tilt(rows.drone_roll.to_numpy(), rows.drone_pitch.to_numpy()).max()), 1),
        "en_yakin_m": round(float(distance.min()), 2),
        "en_uzak_m": round(float(distance.max()), 2),
        "uzaklik_egilimi_m_s": round(float(np.polyfit(last.t, last.ground_distance, 1)[0]), 2),
        "yon_hizi": round(float((told[-1] - told[0]) / max(status.t.iloc[-1] - status.t.iloc[0], 1e-3)), 1),
        "kare_hizi": None
        if frames is None
        else round(float(((frames.t_kare >= begin) & (frames.t_kare <= end)).sum() / (t[-1] - t[0])), 1),
        "acilis_uzaklik_m": round(float(first.ground_distance), 2),
        "acilis_yon_derece": round(math.degrees(math.remainder(ahead, math.tau)), 1),
        "acilis_gorunen_yuzde": round(100 * float(first.visible), 1),
        "acilis_dron_hizi_m_s": round(float(first.drone_speed), 2),
        "insan_hizi_m_s": round(float(rows.person_speed.median()), 2),
    }


def invalid_reasons(summary: dict[str, Any], measured: dict[str, Any], case: Case) -> list[str]:
    """Why the run does not count (the spec's "Geçerli koşu"); empty if it does."""
    reasons = []
    speed, least = summary["kart"]["sim"].get("sim_hizi_ortalama"), to.SPEED_MIN * case.sim_speed
    if speed is None or speed < least:
        reasons.append(f"sim hızı {speed} (en az {least:.3g})")
    # with the chain's wait the frames without a message are not a slow chain: its own frames count
    rate = measured["kare_hizi"] if case.hold else measured["yon_hizi"]
    if rate < to.RATE_MIN * TIMING.rate:
        reasons.append(f"saniyede {rate} yön geldi (beklenen {TIMING.rate:g})")
    if measured["sonuc"] != GAVE_UP and measured["sure_s"] < WINDOW_S - 0.5:
        reasons.append(f"yalnız {measured['sure_s']} sn ölçüldü (istenen {WINDOW_S:g})")
    if abs(measured["acilis_uzaklik_m"] - case.distance) > DISTANCE_OFF:
        reasons.append(f"açılışta uzaklık {measured['acilis_uzaklik_m']} m (istenen {case.distance})")
    if abs(measured["acilis_yon_derece"] - case.bearing) > BEARING_OFF:
        reasons.append(f"açılışta insan {measured['acilis_yon_derece']} derecede (istenen {case.bearing:g})")
    if measured["acilis_dron_hizi_m_s"] > HOVER:
        reasons.append(f"dron asılı değildi ({measured['acilis_dron_hizi_m_s']} m/s)")
    if abs(measured["insan_hizi_m_s"] - (WALK if case.walks else 0)) > SPEED_OFF:
        reasons.append(f"insan {measured['insan_hizi_m_s']} m/s yürüdü (istenen {WALK if case.walks else 0:g})")
    if any(d["not"].startswith("elle") for d in summary["modlar"]["takipten_dusus"]):
        reasons.append("mod elle değiştirildi")
    holes = sum(h["sure_s"] for h in (summary["px4"] or {}).get("ulog_delikleri", []))
    if holes >= to.HOLES_MAX_S:
        reasons.append(f"ULog'da {holes:.2f} sn delik")
    return reasons


# --- one run ---------------------------------------------------------------------------------------------------------


class Places:
    """Where the drone and the person are now, from Gazebo's messages of this run."""

    def __init__(self, run: to.Run) -> None:
        os.environ.update({k: run.environment[k] for k in ("GZ_PARTITION", "GZ_IP")})  # of this process, for Node
        from gz.msgs10.pose_v_pb2 import Pose_V
        from gz.transport13 import Node

        self.names = (f"{to.DRONE}_{run.instance}", sim_ortak.PERSON)
        self.latest: tuple[float, Place, Place] | None = None
        self.node = Node()  # lives as long as it listens
        self.node.subscribe(Pose_V, sim_ortak.pose_topic(to.WORLD), self.on_poses)

    def on_poses(self, message: Any) -> None:
        found = {p.name: (p.position.x, p.position.y) for p in message.pose if p.name in self.names}
        if len(found) == 2:
            self.latest = (sim_ortak.seconds(message.header.stamp), found[self.names[0]], found[self.names[1]])


def fly(run: to.Run, vision: Path, case: Case) -> None:
    """The whole run, until WINDOW_S after the mode was opened or it gave up; RunError if it cannot be one that
    counts."""
    record = to.prepare(run, vision, case.condition, TIMING, {}, f"modu açma: {case.name}")
    file = run.folder / "rota" / "modu_acma.txt"
    file.parent.mkdir()
    file.write_text(route_text(case), encoding="utf-8")
    places, opening = Places(run), Opening(case)
    route = run.start("rota", [sys.executable, "-B", to.SIM / "rota.py", file])
    if route.wait(30) != 0:
        raise to.RunError(f"rota başlamadı: {run.screen('rota')[-300:]}")
    end = time.monotonic() + 60 / run.sim_speed
    while not (places.latest and opening.now(*places.latest)):
        if time.monotonic() > end:
            raise to.RunError(f"insan yerine gelmedi: {places.latest}")
        time.sleep(0.02)
    run.px4("commander", "mode", "ext1")
    run.say(f"mod açılıyor, insan {math.dist(*places.latest[1:]):.1f} m'de")
    begun, on = time.monotonic(), False
    while (time.monotonic() - begun) * run.sim_speed < WINDOW_S + 3:
        time.sleep(0.5)
        if other := to.other_simulation():
            raise to.OtherSimulationError(f"başka bir sim açıldı: {other}")
        if record.poll() is not None:
            raise to.RunError("kayıt koşu bitmeden durdu")
        state = run.field("vehicle_status", "nav_state")
        if on and state == state and state != to.AUTO_FOLLOW:
            run.say(f"mod bırakıldı: {to.MODES.get(int(state), int(state))}")
            run.rest(3)
            break
        on = on or state == to.AUTO_FOLLOW


def run_case(case: Case, root: Path, vision: Path, build: Path, instance: int) -> int:
    """One run, its summary and its measure; the exit code."""
    if other := to.other_simulation():
        print(f"Açık bir sim var: {other}. Koşu başlatılmadı.")
        return to.STOPPED
    run = to.Run(to.next_folder(root, case.name), instance, build, case.sim_speed)
    code = 0
    try:
        fly(run, vision, case)
    except (to.RunError, subprocess.TimeoutExpired) as error:
        run.say(f"HATA: {error}")
        code = to.STOPPED if isinstance(error, to.OtherSimulationError) else 1
    finally:
        run.close()
    if code:  # the record stays, without a summary: it is not counted
        return code
    trial = next(run.folder.glob("20*/"))
    summary = to.summarize(run, trial, case.model)
    if summary is None:
        return 1
    measured = measure(trial, case.band)
    (trial / MEASURED).write_text(json.dumps(measured, ensure_ascii=False, indent=1), encoding="utf-8")
    reasons = invalid_reasons(summary, measured, case)
    settled_text = f"{number(measured['oturma_s'], 1)} sn'de oturdu"
    run.say(
        f"{case.name}: {measured['sonuc']}, %{measured['goruntude_yuzde']:g} görüntüde, {settled_text}"
        + (f"  SAYILMAZ: {'; '.join(reasons)}" if reasons else "")
    )
    return 0


# --- the table -------------------------------------------------------------------------------------------------------


COLUMNS = (
    "İnsan",
    "Açılışta uzaklık (m)",
    "Sonuç",
    "Görüntüde (%)",
    "Yerine oturma (sn)",
    "Hedefsiz bekleyiş",
    "En büyük eğim (°)",
    "En yakın (m)",
    "En uzak (m)",
    "Son 5 sn'de uzaklık (m/s)",
)


def table(runs: dict[Case, dict[str, Any]]) -> str:
    """The runs as Markdown: a row for every place, the worst of its repeats."""
    lines = ["| " + " | ".join(COLUMNS) + " |", "|" + "---|" * len(COLUMNS)]
    for motion, distances in DISTANCES.items():
        for distance in distances:
            own = [m for c, m in runs.items() if (c.motion, c.distance) == (motion, distance)]
            if not own:
                continue
            said = [m["sonuc"] for m in own]
            times = [m["oturma_s"] for m in own]
            row = [
                WORDS.get(motion, motion),
                str(distance),
                ", ".join(f"{s} {said.count(s)}/{len(said)}" for s in (TOOK, STRUGGLED, GAVE_UP) if s in said),
                number(min(m["goruntude_yuzde"] for m in own), 1),
                number(None if None in times else max(times), 1),
                str(max(m["hedefsiz_bekleyis"] for m in own)),
                number(max(m["egim_en_cok_derece"] for m in own), 0),
                number(min(m["en_yakin_m"] for m in own), 1),
                number(max(m["en_uzak_m"] for m in own), 1),
                number(max((m["uzaklik_egilimi_m_s"] for m in own if "uzaklik_egilimi_m_s" in m), default=None), 1),
            ]
            lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def attempts(root: Path, case: Case) -> Iterable[tuple[str, dict[str, Any], dict[str, Any]]]:
    """(number, ozet.json, mod_acma.json) of the finished attempts of a run, in their order."""
    for file in sorted((root / case.name).glob(f"*/20*/{MEASURED}"), key=lambda p: int(p.parts[-3])):
        summary = json.loads((file.parent / "ozet.json").read_text(encoding="utf-8"))
        yield file.parts[-3], summary, json.loads(file.read_text(encoding="utf-8"))


def report(root: Path) -> str:
    """The tables of the runs that count, the runs that are left and those that do not count."""
    lines, bad = [], []
    names = {(True, False): "Gerçek model", (True, True): 'Gerçek model, "hedef yok" 0,3 sn bekletiliyor'}
    for model, hold in ((False, False), *names):
        good: dict[Case, dict[str, Any]] = {}
        for case in plan(model, hold):
            for attempt, summary, measured in attempts(root, case):
                if reasons := invalid_reasons(summary, measured, case):
                    bad.append(f"- {case.name}, {attempt}. deneme: {'; '.join(reasons)}")
                else:
                    good.setdefault(case, measured)
        if model and not good:
            continue
        found_by, of = (names[model, hold], "") if model else ("Ground truth", f"/{len(plan())}")
        lines += [f"{found_by}, geçerli koşu: {len(good)}{of}", "", table(good), ""]
        missing = [c.name for c in plan() if c not in good] if not model else []
        if missing and good:
            lines += [f"Eksik: {' '.join(missing)}", ""]
    return "\n".join([*lines, *(["Sayılmayan koşular:", "", *bad] if bad else [])]).rstrip()


# --- the command -----------------------------------------------------------------------------------------------------


def arguments(words: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="AUTO FOLLOW nerede açılınca insanı tutuyor: penceresiz koşular")
    commands = parser.add_subparsers(dest="komut", required=True)
    commands.add_parser("liste", help="koşuların adları")
    one = commands.add_parser("kos", help="tek koşu")
    one.add_argument("kosu", type=Case.read, help="<hareket>_<uzaklık>_<tekrar>[_model|_modelbekle], ör. duran_12_1")
    one.add_argument("--ornek", type=to.instance_number, default=1, help="PX4'ün örnek numarası (1–9)")
    one.add_argument("--vision", type=Path, required=True, help="Vision deposunun klasörü")
    one.add_argument("--derleme", type=Path, default=to.REPO / "build/px4_sitl_default", help="PX4'ün derlemesi")
    for command in (one, commands.add_parser("tablo", help="sonuç tablosu (Markdown)")):
        command.add_argument("--kok", type=Path, required=True, help="koşuların klasörü (deponun dışında)")
    return parser.parse_args(words)


def main() -> int:
    a = arguments()
    if a.komut == "liste":
        print("\n".join(c.name for c in plan()))
        return 0
    root = a.kok.expanduser().resolve()
    if a.komut == "tablo":
        print(report(root))
        return 0
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # so that close() runs
    return run_case(a.kosu, root, a.vision.expanduser().resolve(), a.derleme.expanduser().resolve(), a.ornek)


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)  # as takip_olcumu.py
