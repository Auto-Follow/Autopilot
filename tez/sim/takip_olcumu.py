"""The follow measurement (m06, agent-os/specs/2026-12-22-m06-takip-olcumu): how fast a person AUTO FOLLOW (m15) can
follow, and with how late a direction. Every run is a simulation of its own without windows: PX4 and Gazebo, the
perfect box (kutu_paylas.py), the Vision chain with a preset, the recording (kayit.py), take-off, AUTO FOLLOW, the
route takip_testi at one speed; its summary is ozet.py's. m15's code and the Vision repository are only run. Part D
looks for two limits: how late a direction may be, and how long the person may be hidden; part E (spec
2026-12-24-m06-mod-acma) stops the directions themselves for a moment; part F (spec
2026-12-25-m06-hedef-yok-bekletme) lets the chain wait before it says "no target".

    P=~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python       # the analysis environment (tez/env/VERSIONS.md)
    $P tez/sim/takip_olcumu.py kos 1.4_pi_varsayilan_1 --kok <folder> --vision <Vision repository>    # one run
    $P tez/sim/takip_olcumu.py hepsi --kok <folder> --vision <Vision repository> --yan-yana 2         # what is left
    $P tez/sim/takip_olcumu.py tablo --kok <folder>                                                   # the table
    $P tez/sim/takip_olcumu.py hepsi --bolum c --kosul model model15m --kok <folder> --vision <...>   # part C
    $P tez/sim/takip_olcumu.py hepsi --bolum d --yan-yana 3 --kok <folder> --vision <...>             # part D

Runs beside each other have their own Gazebo partition and PX4 instance (from 1; 0 is the simulation the team opens
by hand). A simulation or a QGroundControl of somebody else stops the measurement; it goes on where it was.
"""

import argparse
import contextlib
import copy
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
from dataclasses import dataclass, replace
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


HEIGHT = 9.0  # [m] MIS_TAKEOFF_ALT of the airframe 22001
AUTO_FOLLOW, FOLLOW_TARGET = 23, 19  # vehicle_status.nav_state: the external mode 1, and PX4's own follow mode
MODES = {23: "AUTO FOLLOW", 19: "Follow Target", 4: "Hold", 5: "Return", 17: "Takeoff", 18: "Land"}


@dataclass(frozen=True)
class Condition:
    """What a run of part C changes against part A, to be nearer to the real flight."""

    text: str
    model: bool = False  # the real model finds the person, not the ground truth
    height: float = HEIGHT  # [m] of the drone
    wind: bool = False
    hidden_s: float = 0  # part D: the person is not seen for so many sim seconds, every HIDE_EVERY
    silent_s: float = 0  # part E: no direction is sent for so many
    hold_s: float = 0  # part F: the chain says "no target" only after so many without the person, and nothing before
    position_error: float | None = None  # part G: [m] of the position Follow Target gets; None flies AUTO FOLLOW

    @property
    def mode(self) -> int:
        """The nav_state of the mode that follows."""
        return AUTO_FOLLOW if self.position_error is None else FOLLOW_TARGET


# Part C: only the speeds that are followed in A, with the setting that follows them; the slower one first
C_RUNS = ((1.4, "varsayilan"), (2.5, "hizsiniri"))
CONDITIONS = {
    "": Condition("ground truth, 9 m"),  # part A
    "model": Condition("gerçek model, 9 m", model=True),
    "model6m": Condition("gerçek model, 6 m", model=True, height=6),
    "model15m": Condition("gerçek model, 15 m", model=True, height=15),
    "modelruzgar": Condition("gerçek model, 9 m, rüzgâr", model=True, wind=True),
    # only to tell the cause apart where the real model did not follow
    "6m": Condition("ground truth, 6 m", height=6),
    "15m": Condition("ground truth, 15 m", height=15),
    "ruzgar": Condition("ground truth, 9 m, rüzgâr", wind=True),
}
MODEL_PRESET = "coco_onnx_pi_esigi"  # the model and the confidence threshold of the program on the Pi
MODEL_AGE_MS = 45  # [ms] of a direction when it is sent: the Pi's, as ground_truth_pi_zamanlamasi
MODEL_SPEED = 0.3  # sim seconds a real second: the laptop needs ~90 ms for a frame that comes every 33 ms
WIND_SPEED = 5.0  # [m/s] mean
GUST, GUST_S = 0.4, 10  # the wind goes up and down by this part of its mean, once in so many seconds


@dataclass(frozen=True)
class Timing:
    """When the directions arrive: a preset of the Vision chain and the directions a second it makes."""

    preset: str
    rate: float
    age_ms: float | None = None  # part D: of a direction when it is sent, instead of the preset's
    every: int = 1  # with age_ms: one of so many frames gives a direction

    @property
    def text(self) -> str:
        return f"{self.age_ms or PRESET_AGE_MS[self.preset]:g} ms, {self.rate:g} yön/sn"


PRESET_AGE_MS = {"ground_truth_pi_zamanlamasi": 45, "ground_truth_gecikmeli": 130}
TIMINGS = {"pi": Timing("ground_truth_pi_zamanlamasi", 30), "dizustu": Timing("ground_truth_gecikmeli", 10)}

# Part D: the delay and the rate, one at a time (the laptop's timing changes both), and a person who is hidden for a
# moment, at the two speeds that are followed in A with the settings that follow them
DELAYS = {1.4: (130, 200, 300, 400), 2.5: (90, 130)}  # [ms]
HIDDEN = {1.4: (0.2, 0.5, 0.8, 1.5), 2.5: (0.2, 0.5, 0.8)}  # [s]
SPARSE = "seyrek"  # the Pi's delay with the laptop's rate
TIMINGS_D = {
    f"g{ms}": Timing("ground_truth_pi_zamanlamasi", 30, ms) for ms in sorted({v for d in DELAYS.values() for v in d})
} | {SPARSE: Timing("ground_truth_pi_zamanlamasi", 10, 45, 3)}
CONDITIONS_D = {
    f"sakla{s:g}": Condition(
        f"insan 15 sn'de bir {s:g} sn kayboluyor".replace("0.", "0,").replace("1.", "1,"), hidden_s=s
    )
    for s in sorted({v for d in HIDDEN.values() for v in d})
}
# D3: does a softer acceleration keep the person in the picture after they were hidden? Only the speed that lost them
SETTINGS_D3 = {
    "ivme1.5": {"AF_VEL_MAX": 5, "AF_ACC_MAX": 1.5},
    "ivme1": {"AF_VEL_MAX": 5, "AF_ACC_MAX": 1},
}
CONDITIONS_D3 = ("", "sakla0.2", "sakla0.5")
# Part E: no message at all instead of "no target" (the chain hangs), at the same times of the route as in part D
SILENT = {1.4: (0.4, 0.8), 2.5: (0.2, 0.4, 0.8)}  # [s]
CONDITIONS_E = {
    f"sus{s:g}": Condition(f"mesaj 15 sn'de bir {s:g} sn kesiliyor".replace("0.", "0,"), silent_s=s)
    for s in sorted({v for d in SILENT.values() for v in d})
}
SILENCE_SEEN = 0.8  # of the asked silence: so long a gap in PX4's log is one
# Part F: the chain bridges the short gaps with silence (gonderici.yok_bekletme_s of its preset)
HOLD_S = 0.3
CONDITIONS_F = {
    f"{name}bekle": replace(condition, text=f'{condition.text}; "hedef yok" 0,3 sn bekletiliyor', hold_s=HOLD_S)
    for name, condition in {"model": CONDITIONS["model"], **CONDITIONS_D}.items()
    if name in ("model", "sakla0.2", "sakla0.5")
}
# Part G: PX4's own Follow Target on the same route, with the parameters of the airframe; it gets the position of the
# person (konum_paylas.py), exact or as a phone's GPS, and not the direction. AUTO FOLLOW with the setting that
# follows the speed best in part A
CONDITIONS_G = {
    "ft0": Condition("Follow Target, hatasız konum", position_error=0),
    "ft": Condition("Follow Target, telefon GPS'i (~3 m hata)", position_error=3),
}
G_RUNS = ((1.4, "varsayilan"), (2.5, "hizsiniri"), (3.5, "hizsiniri"))
G_BESIDE = {  # the runs of AUTO FOLLOW beside them: parts A, C and F
    "": "AUTO FOLLOW, ground truth yönü",
    "model": "AUTO FOLLOW, gerçek model",
    "modelbekle": 'AUTO FOLLOW, gerçek model, "hedef yok" 0,3 sn bekletiliyor',
}
POSITIONS_LOGGED = 2  # [1/s] follow_target in the ULog at most (it comes 4 times a second)
ALL_TIMINGS = TIMINGS | TIMINGS_D
ALL_CONDITIONS = CONDITIONS | CONDITIONS_D | CONDITIONS_E | CONDITIONS_F | CONDITIONS_G
ALL_SETTINGS = SETTINGS | SETTINGS_D3
HIDE_EVERY = 15  # [s] of the route between two times the person is hidden (or the directions stop)
HIDE_FIRST = (10, 15, 20)  # [s] of the route: the first time, by the repeat, so that every repeat tries other places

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
PLAYBACK = re.compile(r'[ \t]*<plugin [^>]*"gz::sim::systems::LogRecord"/>\n')  # half of the disk space of a run
PARTITION = "takip_olcumu_"  # + PX4 instance: the Gazebo partition of a run
DRONE = "x500_kamera_35"
ARMED = 2  # vehicle_status.arming_state
FOLLOWING = 1  # auto_follow_status.state: a target is followed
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
    condition: str = ""  # of part C

    @property
    def name(self) -> str:
        return "_".join([str(self.speed), self.timing, self.setting, str(self.repeat), *filter(None, [self.condition])])

    @classmethod
    def read(cls, name: str) -> "Case":
        speed, timing, setting, repeat, *condition = name.split("_")
        case = cls(float(speed), timing, setting, int(repeat), *condition)
        if timing not in ALL_TIMINGS or setting not in ALL_SETTINGS or case.condition not in ALL_CONDITIONS:
            raise ValueError(name)
        return case

    @property
    def sim_speed(self) -> float:
        """Sim seconds a real second."""
        return MODEL_SPEED if ALL_CONDITIONS[self.condition].model else 1.0


def plan() -> list[Case]:
    """Every setting once, then again: the map covers all of them even if the measurement is cut."""
    return [
        Case(speed, timing, setting, repeat)
        for repeat in range(1, REPEATS + 1)
        for setting in SETTINGS
        for timing in TIMINGS
        for speed in SPEEDS
    ]


def plan_c(conditions: Iterable[str]) -> list[Case]:
    """The runs of part C in these conditions, the slower speed first."""
    conditions = list(conditions)
    return [
        Case(speed, "pi", setting, repeat, condition)
        for speed, setting in C_RUNS
        for repeat in range(1, REPEATS + 1)
        for condition in conditions
    ]


def rows_d() -> list[Case]:
    """The first repeat of every value of part D: the slower speed first, the delays before the hiding."""
    out = []
    for speed, setting in C_RUNS:
        timings = [f"g{ms}" for ms in DELAYS[speed]] + ([SPARSE] if speed == 2.5 else [])
        out += [Case(speed, timing, setting, 1) for timing in timings]
        out += [Case(speed, "pi", setting, 1, f"sakla{s:g}") for s in HIDDEN[speed]]
    return out


def plan_d() -> list[Case]:
    """The runs of part D: every value once, then again."""
    return [replace(case, repeat=repeat) for repeat in range(1, REPEATS + 1) for case in rows_d()]


def rows_d3() -> list[Case]:
    """The first repeat of every value of part D3."""
    return [Case(2.5, "pi", setting, 1, condition) for setting in SETTINGS_D3 for condition in CONDITIONS_D3]


def plan_d3() -> list[Case]:
    """The runs of part D3: every value once, then again."""
    return [replace(case, repeat=repeat) for repeat in range(1, REPEATS + 1) for case in rows_d3()]


def rows_e() -> list[Case]:
    """The first repeat of every value of part E."""
    return [Case(speed, "pi", setting, 1, f"sus{s:g}") for speed, setting in C_RUNS for s in SILENT[speed]]


def plan_e() -> list[Case]:
    """The runs of part E: every value once, then again."""
    return [replace(case, repeat=repeat) for repeat in range(1, REPEATS + 1) for case in rows_e()]


def rows_f() -> list[Case]:
    """The first repeat of every value of part F; the faster speed also with the real model and without the wait,
    which part C never ran."""
    names = {1.4: ("modelbekle",), 2.5: ("model", *CONDITIONS_F)}
    return [Case(speed, "pi", setting, 1, name) for speed, setting in C_RUNS for name in names[speed]]


def plan_f() -> list[Case]:
    """The runs of part F: every value once, then again."""
    return [replace(case, repeat=repeat) for repeat in range(1, REPEATS + 1) for case in rows_f()]


def rows_g() -> list[Case]:
    """The first repeat of every value of part G."""
    return [Case(speed, "pi", "varsayilan", 1, name) for speed, _ in G_RUNS for name in CONDITIONS_G]


def plan_g() -> list[Case]:
    """The runs of part G: every value once, then again."""
    return [replace(case, repeat=repeat) for repeat in range(1, REPEATS + 1) for case in rows_g()]


def hide_times(case: Case, seconds: float) -> list[float]:
    """[s] of the route: when the person is hidden or the directions stop, up to `seconds`."""
    condition = ALL_CONDITIONS[case.condition]
    if not condition.hidden_s and not condition.silent_s:
        return []
    return list(np.arange(HIDE_FIRST[case.repeat - 1], seconds + 1e-6, HIDE_EVERY))


def parameters(case: Case) -> dict[str, Any]:
    """The parameters of PX4 the run sets."""
    height = ALL_CONDITIONS[case.condition].height
    return ALL_SETTINGS[case.setting] | ({"MIS_TAKEOFF_ALT": height} if height != HEIGHT else {})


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
    least = SPEED_MIN * case.sim_speed
    if speed is None or speed < least:
        reasons.append(f"sim hızı {speed} (en az {least:.3g})")
    walked = summary["rota"]["insan_hizi"]
    if walked["degisti"] or walked["hiz_m_s"] != case.speed:
        reasons.append(f"insan {speed_text(walked['hiz_m_s'])} yürüdü (istenen {speed_text(case.speed)})")
    seconds, on = followed_seconds(summary)
    condition, moved = ALL_CONDITIONS[case.condition], summary.get("hareket", {})
    mode = MODES[condition.mode]
    if not on or summary["modlar"]["takip_girisi"][0]["mod"] != mode:
        reasons.append(f"{mode} rota başlarken açık değildi")
    if any(d["not"].startswith("elle") for d in summary["modlar"]["takipten_dusus"]):
        reasons.append("mod elle değiştirildi")
    if loss(summary) is None and summary["rota"]["son_yuzde"] < ROUTE_DONE:
        reasons.append(f"rota yarım kaldı (%{summary['rota']['son_yuzde']})")
    px4 = summary["px4"]
    if not px4 or not px4["genel"]:
        return [*reasons, "ULog yok"]
    if condition.hidden_s:
        # with the chain's wait the mode may never see that the person was gone: the chain's own frames tell it
        waits = moved.get("bulunamama", 0) if condition.hold_s else px4["genel"]["kayip_bekle_girisi"]
        sent, what = moved.get("saklama", 0), "zincir {} kez bulamadı" if condition.hold_s else "mod {} kez bekledi"
        if not sent or waits < sent - 1:
            reasons.append(f"insan {sent} kez kayboldu, {what.format(waits)}")
    if condition.silent_s:
        sent, gaps = (moved.get(key, 0) for key in ("kesinti", "sessizlik"))
        if not sent or gaps < sent - 1:
            reasons.append(f"mesaj {sent} kez kesildi, PX4'ün kaydında {gaps} sessizlik var")
    rate, what = ALL_TIMINGS[case.timing].rate, "yön"
    if condition.mode == FOLLOW_TARGET:
        rate, what, got = POSITIONS_LOGGED, "konum", px4["genel"].get("konum_mesaji_hizi_hz") or 0
    elif condition.hold_s:  # the frames without a message are the wait, not a slow chain
        got = moved.get("kare", 0) / max(seconds, 1e-3)
    else:
        got = (px4["genel"]["kabul_edilen_mesaj"] + px4["genel"]["hedef_yok_mesaji"]) / max(seconds, 1e-3)
    if on and got < RATE_MIN * rate:
        reasons.append(f"saniyede {got:.1f} {what} geldi (beklenen {rate:g})")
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


def silences(arrived: Any, during: list[tuple[float, float]], asked: float) -> list[float]:
    """[s] of every gap between two directions PX4 got, of at least SILENCE_SEEN of the asked silence; arrived: the
    arrival [us] of the last direction, as PX4 logs it again and again."""
    t = np.unique(np.asarray(arrived, dtype=float)) / 1e6
    out = []
    for a, b in during:
        gaps = np.diff(t[(t >= a) & (t <= b)])
        out += [float(gap) for gap in gaps if gap >= SILENCE_SEEN * asked]
    return out


def followed_truth(trial: ozet.Trial, during: list[tuple[float, float]]) -> dict[str, Any]:
    """ozet's measures of the drone and the person while the mode was on, without the seconds after Hold (the person
    walks on, the drone stays)."""
    t = trial.truth.t
    inside = np.any([(t >= a) & (t <= b) for a, b in during], axis=0)
    return ozet.truth_metrics(trial, trial.truth[inside])


def followed_metrics(trial: ozet.Trial, during: list[tuple[float, float]]) -> dict[str, float]:
    """The distance to the person and the longest loss while the mode was on."""
    found = followed_truth(trial, during)
    return {k: found[k] for k in ("uzaklik_hatasi_mutlak_p95_m", "en_uzun_kayip_s")} | {"takip_s": found["sure_s"]}


def longest_gap(t: np.ndarray, found: np.ndarray) -> float:
    """The longest time between two frames with the person in them (or to the first and from the last frame)."""
    return float(np.diff(np.concatenate([t[:1], t[found], t[-1:]])).max())


def model_metrics(trial: ozet.Trial, during: list[tuple[float, float]]) -> dict[str, float]:
    """How the detector and the direction of the Vision chain did while the mode was on (ozet's measures)."""
    own = copy.copy(trial)
    for name in ("detections", "los"):
        rows = getattr(trial, name)
        setattr(own, name, rows[np.any([(rows.t_kare >= a) & (rows.t_kare <= b) for a, b in during], axis=0)])
    found, los = ozet.detection_metrics(own), ozet.los_metrics(own)
    seen = own.detections.kutu_sayisi.to_numpy() > 0
    return {
        "kare": found["kare"],
        "yakalama_yuzde": found["yakalama_yuzde"],
        "en_uzun_bulunamama_s": round(longest_gap(own.detections.t_kare.to_numpy(), seen), 2),
        "yon_farki_ortanca_derece": los["yon_farki_ortanca_derece"],
        "yon_farki_p95_derece": los["yon_farki_p95_derece"],
    }


def logged(trial: Path, topics: list[str]) -> dict[str, dict[str, np.ndarray]]:
    """The topics of a trial's ULogs as one: the record starts PX4's logger again when a topic appears late (those of
    Follow Target come with the mode)."""
    from pyulog import ULog

    parts: dict[str, list[dict[str, np.ndarray]]] = {}
    for path in ozet.dk.ulog_files(trial):
        for told in ULog(str(path), topics).data_list:
            parts.setdefault(told.name, []).append(told.data)
    return {name: {key: np.concatenate([p[key] for p in own]) for key in own[0]} for name, own in parts.items()}


def write_motion(
    trial: Path, summary: dict[str, Any], condition: Condition = CONDITIONS[""], disturbed: int = 0
) -> dict[str, float]:
    """hareket.json of a trial, from its ULog, its ground truth and the tables of the Vision chain; disturbed: how many
    times the person was hidden or the directions were stopped."""
    topics = ["vehicle_attitude", "vehicle_angular_velocity", "auto_follow_status"]
    data = logged(trial, topics)
    found = motion(data[topics[0]], data[topics[1]], spans(summary))
    read = ozet.read_trial(trial, with_ulog=False)
    found |= followed_metrics(read, spans(summary))
    if read.detections is not None and read.los is not None:
        found |= model_metrics(read, spans(summary))
    if condition.silent_s:
        gaps = silences(data[topics[2]]["los_timestamp"], spans(summary), condition.silent_s)
        found |= {"kesinti": disturbed, "sessizlik": len(gaps), "en_uzun_sessizlik_s": round(max(gaps, default=0), 2)}
    elif disturbed:
        found["saklama"] = disturbed
        if condition.hold_s:
            seen = read.detections.t_kare[read.detections.kutu_sayisi > 0].to_numpy() * 1e6
            found["bulunamama"] = len(silences(seen, spans(summary), condition.hidden_s))
    (trial / MOTION).write_text(json.dumps(found), encoding="utf-8")
    return found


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
        out.append(json.loads(path.read_text(encoding="utf-8")) | {"hareket": extra, "klasor": path.parent})
    return out


def valid_runs(root: Path, cases: Iterable[Case] | None = None) -> dict[Case, dict[str, Any]]:
    """The summary of every run that counts (of part A if no others are asked for)."""
    out = {}
    for case in plan() if cases is None else cases:
        good = [s for s in summaries(root, case) if not invalid_reasons(s, case)]
        if good:
            out[case] = good[0]
    return out


def remaining(root: Path, cases: list[Case]) -> list[Case]:
    """The runs that have no attempt that counts and fewer than ATTEMPTS that do not. In part C a faster speed only
    where every slower one is followed: the answer of the condition is known without it (part F asks for it)."""
    done = valid_runs(root, cases)

    def open_(case: Case) -> bool:
        slower = [
            speed
            for speed, _ in C_RUNS
            if case.condition in CONDITIONS
            and case.condition
            and speed < case.speed
            and any((c.speed, c.condition) == (speed, case.condition) for c in cases)
        ]
        return all(
            followed([section_results(s) for c, s in done.items() if (c.speed, c.condition) == (v, case.condition)])
            for v in slower
        )

    return [c for c in cases if c not in done and len(summaries(root, c)) < ATTEMPTS and open_(c)]


def next_folder(root: Path, name: str) -> Path:
    """The folder of the next attempt of the run with this name."""
    earlier = [int(p.name) for p in (root / name).glob("*") if p.name.isdigit()]
    return root / name / str(max(earlier, default=0) + 1)


def setting_text(setting: str) -> str:
    """A setting as the table names it: its parameters."""
    return ", ".join(f"{name} {value}" for name, value in ALL_SETTINGS[setting].items()) or "varsayılan"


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


MOTION_COLUMNS = [
    ("Uzaklık hatası, %95 sınırı (m)", 1, ("hareket", "uzaklik_hatasi_mutlak_p95_m")),
    ("En uzun kayıp (sn)", 1, ("hareket", "en_uzun_kayip_s")),
    ("Hedefsiz bekleyiş sayısı", 0, ("px4", "genel", "kayip_bekle_girisi")),
    ("En büyük eğim (°)", 0, ("hareket", "egim_en_cok_derece")),
    ("En büyük dönüş hızı (°/s)", 0, ("hareket", "donus_en_cok_derece_s")),
    ("Gecikme, medyan (ms)", 0, ("px4", "genel", "gecikme_ortanca_ms")),
]


def motion_cells(repeats: list[dict[str, Any]]) -> list[str]:
    """The worst of the repeats, a cell for every column."""
    values = [(worst(repeats, *keys), digits) for _, digits, keys in MOTION_COLUMNS]
    return ["–" if v is None else f"{v:.{digits}f}" for v, digits in values]


def motion_table(summary_of: dict[Case, dict[str, Any]]) -> list[str]:
    """How the drone moved while it followed: no limits, the worst of the repeats."""
    lines = [
        "Hareket (eşiksiz, bilgi; tekrarların en kötüsü, mod insanı bıraktıysa o ana kadar):",
        "",
        "| Zamanlama | Ayar | İnsan (m/s) | " + " | ".join(name for name, _, _ in MOTION_COLUMNS) + " |",
        "|" + "---|" * (len(MOTION_COLUMNS) + 3),
    ]
    for timing in TIMINGS:
        for setting in SETTINGS:
            for speed in SPEEDS:
                own = [s for c, s in summary_of.items() if (c.speed, c.timing, c.setting) == (speed, timing, setting)]
                lines.append(
                    "| " + " | ".join([timing, setting_text(setting), f"{speed:g}", *motion_cells(own)]) + " |"
                )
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
    return "\n".join([*lines, *not_counted(root, plan())])


def not_counted(root: Path, cases: Iterable[Case]) -> list[str]:
    """The attempts that do not count, with the reason."""
    bad = [
        f"- {c.name}, {i}. deneme: {'; '.join(why)}"
        for c in cases
        for i, s in enumerate(summaries(root, c), start=1)
        if (why := invalid_reasons(s, c))
    ]
    return ["", "Sayılmayan koşular:", "", *bad] if bad else []


def table_c(root: Path) -> str:
    """Part C as Markdown: a row for every condition and speed; the first ones are part A's, to compare with."""
    rows = [
        (condition.text, Case(speed, "pi", setting, 1, name))
        for name, condition in CONDITIONS.items()
        for speed, setting in C_RUNS
    ]
    return comparison(root, rows)


def table_d(root: Path) -> str:
    """Part D as Markdown: a row for every value; the first one of a speed is part A's, to compare with."""
    rows = [Case(speed, "pi", setting, 1) for speed, setting in C_RUNS] + rows_d()
    return comparison(root, [(value_text(case), case) for case in sorted(rows, key=lambda c: c.speed)])


def table_d3(root: Path) -> str:
    """Part D3 as Markdown: a row for every value; the first ones have m15's own acceleration, to compare with."""
    rows = [Case(2.5, "pi", "hizsiniri", 1, condition) for condition in CONDITIONS_D3] + rows_d3()
    return comparison(root, [(value_text(case), case) for case in rows])


def table_e(root: Path) -> str:
    """Part E as Markdown: a row for every silence, after part A's and part D's hidden person of the same speed."""
    rows = []
    for speed, setting in C_RUNS:
        names = ["", *(f"sakla{s:g}" for s in HIDDEN[speed])]
        rows += [Case(speed, "pi", setting, 1, name) for name in names] + [c for c in rows_e() if c.speed == speed]
    return comparison(root, [(value_text(case), case) for case in rows])


def table_f(root: Path) -> str:
    """Part F as Markdown: every value after the same one without the wait (parts C and D)."""
    rows = []
    for speed, setting in C_RUNS:
        rows.append(Case(speed, "pi", setting, 1))
        for case in (c for c in rows_f() if c.speed == speed and ALL_CONDITIONS[c.condition].hold_s):
            rows += [replace(case, condition=case.condition.removesuffix("bekle")), case]
    return comparison(root, [(value_text(case), case) for case in rows])


def way_metrics(summary: dict[str, Any]) -> dict[str, float]:
    """The person in the picture and the distance to them while the mode was on during the route, from the table of
    the trial (takip_olcumu.csv)."""
    import pandas as pd

    way = pd.read_csv(summary["klasor"] / "takip_olcumu.csv", usecols=["t_sim", "uzaklik_m", "gorunen_yuzde"])
    way = way[np.any([(way.t_sim >= a) & (way.t_sim <= b) for a, b in spans(summary)], axis=0)]
    return {
        "goruntude_yuzde": round(float(100 * np.mean(way.gorunen_yuzde >= 50)), 1),
        "uzaklik_ortanca_m": round(float(way.uzaklik_m.median()), 1),
        "en_yakin_m": round(float(way.uzaklik_m.min()), 1),
    }


def table_g(root: Path) -> str:
    """Part G as Markdown: at every speed AUTO FOLLOW (parts A, C and F) and then Follow Target; the sections, and how
    the person was kept (the worst of the repeats, the middle one of the distances)."""
    rows = []
    for speed, setting in G_RUNS:
        rows += [(text, Case(speed, "pi", setting, 1, name)) for name, text in G_BESIDE.items()]
        rows += [(c.text, Case(speed, "pi", "varsayilan", 1, name)) for name, c in CONDITIONS_G.items()]
    cases = [replace(case, repeat=repeat) for _, case in rows for repeat in range(1, REPEATS + 1)]
    summary_of = valid_runs(root, cases)
    columns = [
        ("En uzun kayıp (sn)", 1, ("hareket", "en_uzun_kayip_s")),
        ("Uzaklık hatası, %95 sınırı (m)", 1, ("hareket", "uzaklik_hatasi_mutlak_p95_m")),
        ("En büyük eğim (°)", 0, ("hareket", "egim_en_cok_derece")),
        ("En büyük dönüş hızı (°/s)", 0, ("hareket", "donus_en_cok_derece_s")),
    ]
    head = "| İnsan (m/s) | Mod | "
    results = [head + " | ".join([*SECTIONS, "Bıraktığı an (rota sn)"]) + " |", "|" + "---|" * (len(SECTIONS) + 3)]
    kept = [
        head + " | ".join(["Görüntüde (%)", "Uzaklık, medyan (m)", "En yakın (m)", *(c[0] for c in columns)]) + " |"
    ]
    kept.append("|" + "---|" * (len(columns) + 5))
    for name, case in rows:
        own = [s for c, s in summary_of.items() if replace(c, repeat=1) == case]
        if not own:
            continue
        start = f"| {case.speed:g}".replace(".", ",") + f" | {name} | "
        cells = [cell(section_results(s)[section] for s in own) for section in SECTIONS]
        losses = [f"{at['t_rota_s']:.0f}" for s in own if (at := loss(s))]
        results.append(start + " | ".join([*cells, ", ".join(losses) or "–"]) + " |")
        way = [way_metrics(s) for s in own]
        numbers = [
            f"{min(w['goruntude_yuzde'] for w in way):.1f}",
            f"{np.median([w['uzaklik_ortanca_m'] for w in way]):.1f}",
            f"{min(w['en_yakin_m'] for w in way):.1f}",
        ]
        for _, digits, keys in columns:
            value = worst(own, *keys)
            numbers.append("–" if value is None else f"{value:.{digits}f}")
        kept.append(start + " | ".join(n.replace(".", ",") for n in numbers) + " |")
    lines = [f"Geçerli koşu: {len(summary_of)}. Hücre: {REPEATS} tekrarın en kötü sonucu.", "", *results, ""]
    lines += ["Mod açıkken, rota boyunca (tekrarların en kötüsü; mod insanı bıraktıysa o ana kadar):", "", *kept]
    return "\n".join([*lines, *not_counted(root, [c for c in cases if c.condition in CONDITIONS_G])])


def value_text(case: Case) -> str:
    """What a run of part D changes against part A."""
    return ALL_CONDITIONS[case.condition].text if case.condition else ALL_TIMINGS[case.timing].text


def comparison(root: Path, rows: list[tuple[str, Case]]) -> str:
    """Two tables with a row for every name and case (its first repeat): the sections, and how the drone moved."""
    cases = [replace(case, repeat=repeat) for _, case in rows for repeat in range(1, REPEATS + 1)]
    summary_of = valid_runs(root, cases)
    head = ["Koşul", "Ayar", "İnsan (m/s)"]
    results = ["| " + " | ".join([*head, *SECTIONS, "Bıraktığı an (rota sn)"]) + " |", "|" + "---|" * 11]
    extra = ["Yakalama, en düşük (%)", "En uzun bulunamama (sn)", "Yön farkı, %95 sınırı (°)"]
    moved = ["| " + " | ".join([*head, *extra, *(name for name, _, _ in MOTION_COLUMNS)]) + " |"]
    moved.append("|" + "---|" * (len(head) + len(extra) + len(MOTION_COLUMNS)))
    for name, case in rows:
        own = [s for c, s in summary_of.items() if replace(c, repeat=1) == case]
        if not own:
            continue
        row = [name, setting_text(case.setting), f"{case.speed:g}"]
        cells = [cell(section_results(s)[section] for s in own) for section in SECTIONS]
        losses = [f"{at['t_rota_s']:.0f}" for s in own if (at := loss(s))]
        results.append("| " + " | ".join([*row, *cells, ", ".join(losses) or "–"]) + " |")
        caught = [s["hareket"]["yakalama_yuzde"] for s in own if s["hareket"].get("yakalama_yuzde") is not None]
        numbers = [f"{min(caught):.1f}" if caught else "–"]
        for key in ("en_uzun_bulunamama_s", "yon_farki_p95_derece"):
            value = worst(own, "hareket", key)
            numbers.append("–" if value is None else f"{value:.1f}")
        moved.append("| " + " | ".join([*row, *numbers, *motion_cells(own)]) + " |")
    lines = [f"Geçerli koşu: {len(summary_of)}. Hücre: {REPEATS} tekrarın en kötü sonucu.", "", *results]
    lines += ["", "Hareket (eşiksiz, bilgi; tekrarların en kötüsü, mod insanı bıraktıysa o ana kadar):", "", *moved]
    return "\n".join(
        [
            *lines,
            *not_counted(root, [c for c in cases if c.condition or c.timing in TIMINGS_D or c.setting in SETTINGS_D3]),
        ]
    )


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


def process_state(pid: int) -> str:
    """The letter of its state in /proc: T is stopped."""
    return Path(f"/proc/{pid}/stat").read_text(encoding="utf-8").rpartition(") ")[2][0]


def processes() -> list[int]:
    return [int(p.name) for p in Path("/proc").iterdir() if p.name.isdigit()]


def other_simulation() -> str | None:
    """A PX4, Gazebo, QGroundControl or interface that is not of this measurement: their load and their MAVLink
    links would change the results."""
    for pid in processes():
        line = command_line(pid)
        program = os.path.basename(line.split(" ")[0])
        if (
            program in ("px4", "auto-follow-arayuz", "af_arayuz")
            or program.startswith("QGroundControl")
            or line.startswith("gz sim")
        ):
            if not environment(pid).get("GZ_PARTITION", "").startswith(PARTITION):
                return f"{program} (süreç {pid})"
    return None


def status_port(instance: int) -> int:
    """Where the chain of a run sends its status and its record listens (the team's: 5610 and 5614)."""
    return 5614 + 100 * instance


def without_tilde(told: Any) -> Any:
    """The preset with every ~ written out: the home folder of a run is empty."""
    if isinstance(told, dict):
        return {key: without_tilde(value) for key, value in told.items()}
    if isinstance(told, list):
        return [without_tilde(value) for value in told]
    return str(Path(told).expanduser()) if isinstance(told, str) and told.startswith("~/") else told


def chain_preset(
    vision: Path,
    preset: str | Path,
    instance: int,
    folder: Path,
    age_ms: float | None = None,
    every: int = 1,
    hold_s: float = 0,
) -> Path:
    """The preset with the drone, the ports and the record folder of this run, written into the run's folder; with
    age_ms the direction of one of `every` frames is sent when it is that old; with hold_s "no target" waits.
    preset: a name in the repository, or a file."""
    source = preset if isinstance(preset, Path) else vision / f"config/tarifler/{preset}.yaml"
    told = without_tilde(yaml.safe_load(source.read_text(encoding="utf-8")))
    if age_ms is not None:
        told["bozucu"] = {"gecikme_ms": age_ms, "her": every}
    if hold_s:
        told["gonderici"] = told.get("gonderici", {}) | {"yok_bekletme_s": hold_s}
    profile = yaml.safe_load((vision / "config/profil/sim.yaml").read_text(encoding="utf-8"))
    told["kare_kaynagi"] = profile["kare_kaynagi"] | {"dron": f"{DRONE}_{instance}"}
    told["mavlink"] = {"baglanti": f"udpin:127.0.0.1:{14540 + instance}"}  # px4-rc.mavlink: 14540 + instance
    told["durum"] = {"adresler": [f"127.0.0.1:{status_port(instance)}"]}
    told["komut"] = {"adres": f"127.0.0.1:{status_port(instance) + 1}"}
    told["kayit"] = {"kok": str(folder / "vision")}
    path = folder / f"{source.stem}_{instance}.yaml"
    path.write_text(yaml.safe_dump(told, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return path


def world_without_stream(folder: Path) -> Path:
    """The team's world, without the video stream to QGroundControl, in the run's folder: no run has a
    QGroundControl, the chain takes its frames from Gazebo itself, and the stream (x264) takes ~2 cores a simulation
    and goes to every program that listens on 5600, also to the team's. Without Gazebo's record for playback too: no
    result needs it."""
    text = (SIM / f"worlds/{WORLD}.sdf").read_text(encoding="utf-8")
    text, taken = STREAM.subn("", text)
    if taken != 1:
        raise RunError(f"{WORLD}.sdf'de görüntü yayını eklentisi bulunamadı")
    text, taken = PLAYBACK.subn("", text)
    if taken != 1:
        raise RunError(f"{WORLD}.sdf'de oynatma kaydı eklentisi bulunamadı")
    path = folder / "worlds" / f"{WORLD}.sdf"
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    return path


def own_world(folder: Path, condition: Condition) -> Path:
    """The world of a run; with wind it gets PX4's way of wind (its world windy.sdf: <wind>, which pushes the rotors)
    and Gazebo's system that makes the wind go up and down. The drag of the drone's body is not simulated."""
    path = world_without_stream(folder)
    if condition.wind:
        text = path.read_text(encoding="utf-8")
        wind = f"""    <wind>
      <linear_velocity>{WIND_SPEED:g} 0 0</linear_velocity>
    </wind>
    <plugin filename="gz-sim-wind-effects-system" name="gz::sim::systems::WindEffects">
      <horizontal>
        <magnitude>
          <time_for_rise>1</time_for_rise>
          <sin>
            <amplitude_percent>{GUST:g}</amplitude_percent>
            <period>{GUST_S:g}</period>
          </sin>
        </magnitude>
      </horizontal>
    </plugin>
"""
        before = "    <gravity>"
        if text.count(before) != 1:
            raise RunError(f"{WORLD}.sdf'de rüzgârın yazılacağı yer bulunamadı")
        path.write_text(text.replace(before, wind + before), encoding="utf-8")
    return path


class Run:
    """The processes of one run, all in its own Gazebo partition, and its folder."""

    def __init__(self, folder: Path, instance: int, build: Path, sim_speed: float = 1.0) -> None:
        self.folder, self.instance, self.build = folder, instance, build
        self.sim_speed = sim_speed  # sim seconds a real second: what the drone does takes longer in a slower one
        self.partition = f"{PARTITION}{instance}"
        self.children: dict[str, subprocess.Popen[bytes]] = {}
        self.ended = threading.Event()
        self.disturbed = 0  # times the person was hidden or the directions were stopped
        self.station: Any = None  # the MAVLink link of the ground station (heartbeats)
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

    def rest(self, seconds: float) -> None:
        """Waits so many sim seconds."""
        time.sleep(seconds / self.sim_speed)

    def wait(self, what: str, true: Callable[[], bool], seconds: float) -> None:
        end = time.monotonic() + seconds / self.sim_speed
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
        link = self.station = mavutil.mavlink_connection(address, source_system=255, source_component=190)
        while not self.ended.wait(1.0):
            with contextlib.suppress(OSError):  # PX4 is not there yet, or already gone
                link.mav.heartbeat_send(mavutil.mavlink.MAV_TYPE_GCS, mavutil.mavlink.MAV_AUTOPILOT_INVALID, 0, 0, 0)

    def share_position(self, error: float, seed: int) -> None:
        """Sends the position of the person to PX4, this far off [m] (konum_paylas.py), and waits for it there."""
        link = f"udpin:127.0.0.1:{14030 + self.instance}"
        command = [sys.executable, SIM / "konum_paylas.py", "--dunya", WORLD, "--baglanti", link]
        self.start("konum", [*command, "--hata", f"{error:g}", "--seed", seed])
        self.wait("insanın konumu", lambda: abs(self.field("follow_target", "lat")) > 0, 30)

    def in_follow_target(self) -> bool:
        """Asks PX4 for its Follow Target mode, as QGroundControl does (the pxh> line has no word for it): whether it
        flies it."""
        from pymavlink import mavutil

        if self.field("vehicle_status", "nav_state") == FOLLOW_TARGET:
            return True
        # custom mode (1), main mode AUTO (4), sub mode FOLLOW_TARGET (8): px4_custom_mode.h
        vehicle = self.instance + 1  # MAV_SYS_ID, by the instance (rcS)
        self.station.mav.command_long_send(vehicle, 1, mavutil.mavlink.MAV_CMD_DO_SET_MODE, 0, 1, 4, 8, 0, 0, 0, 0)
        return False

    def hider(self) -> Callable[[float], None]:
        """Hides the person for so many sim seconds (kutu_paylas.py). Made long before its first message: Gazebo
        loses the message of a publisher that has just come."""
        os.environ.update({k: self.environment[k] for k in ("GZ_PARTITION", "GZ_IP")})  # of this process, for Node
        from gz.msgs10.double_pb2 import Double
        from gz.transport13 import Node

        import kutu_paylas

        node = Node()
        publisher = node.advertise(kutu_paylas.HIDE_TOPIC, Double)

        def hide(seconds: float, _node: Any = node) -> None:  # the node lives as long as its publisher
            message = Double()
            message.data = seconds
            publisher.publish(message)
            self.disturbed += 1

        return hide

    def freeze(self, seconds: float) -> None:
        """The Vision chain hangs for so many sim seconds: nothing is sent. What piled up comes when it goes on."""
        group = self.children["zincir"].pid
        os.killpg(group, signal.SIGSTOP)
        try:
            self.rest(seconds)
        finally:
            os.killpg(group, signal.SIGCONT)
        self.disturbed += 1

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


def prepare(
    run: Run,
    vision: Path,
    condition: Condition,
    timing: Timing,
    values: dict[str, Any],
    purpose: str,
    model_preset: str | Path = MODEL_PRESET,
) -> "subprocess.Popen[bytes]":
    """Opens the simulation with these parameters of PX4, takes off, starts the Vision chain and the record: the
    drone hovers and directions arrive. The process of the record. RunError if something does not come up.
    model_preset: of a condition with the real model."""
    n, work = run.instance, run.folder / "px4"
    work.mkdir()
    shutil.copytree(run.build / "etc", run.folder / "etc")
    gazebo = (run.build / "rootfs/gz_env.sh").read_text(encoding="utf-8")
    gazebo += f"\nexport PX4_GZ_WORLDS='{own_world(run.folder, condition).parent}'\n"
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
        **({} if run.sim_speed == 1 else {"PX4_SIM_SPEED_FACTOR": f"{run.sim_speed:g}"}),
    )
    run.say("sim açılıyor")
    run.wait("PX4'ün açılışı", lambda: "Startup script returned successfully" in run.screen("px4"), 180)
    for name, value in values.items():
        run.px4("param", "set", name, str(value))
    threading.Thread(target=run.heartbeats, daemon=True).start()
    run.start("kutu", [sys.executable, SIM / "kutu_paylas.py", "--dron", f"{DRONE}_{n}"])

    def armed() -> bool:
        run.px4("commander", "takeoff")
        time.sleep(2)
        return run.field("vehicle_status", "arming_state") == ARMED

    run.wait("Arm ve Takeoff", armed, 90)
    height = condition.height
    run.wait(f"{height:g} m'ye çıkış", lambda: run.field("vehicle_local_position", "z") < 0.3 - height, 60)
    chosen = (model_preset, MODEL_AGE_MS, 1) if condition.model else (timing.preset, timing.age_ms, timing.every)
    preset = chain_preset(vision, chosen[0], n, run.folder, *chosen[1:], hold_s=condition.hold_s)
    run.start("zincir", [vision / ".venv/bin/vision_zinciri", preset, "--etkin"])
    run.wait("ilk yönler", lambda: run.field("auto_follow_status", "accept_count") > 20, 40)
    options = ["--kok", run.folder, "--px4", n, "--video", "yok", "--vision-durum", status_port(n)]
    options += ["--amac", purpose]
    record = run.start("kayit", [sys.executable, SIM / "kayit.py", "takip_olcumu", *options])
    run.wait("kaydın başlaması", lambda: "Durdurmak için" in run.screen("kayit"), 60)
    time.sleep(2)
    return record


def route_ended(run: Run) -> bool:
    """Whether the record says that the route began and is over."""
    events = next(run.folder.glob("20*/")) / "olaylar.txt"
    told = events.read_text(encoding="utf-8") if events.exists() else ""
    return "rota: bitti ya da yok" in told.partition(", bölüm ")[2]


def fly(
    run: Run,
    vision: Path,
    case: Case,
    route_file: str | Path = ROUTE,
    more: dict[str, Any] | None = None,
    model_preset: str | Path = MODEL_PRESET,
) -> None:
    """The whole run, until the route or the following ends. RunError if it cannot be one that counts. more:
    parameters of PX4 on top of the case's."""
    condition, speed, timing = ALL_CONDITIONS[case.condition], case.speed, ALL_TIMINGS[case.timing]
    values = parameters(case) | (more or {})
    record = prepare(run, vision, condition, timing, values, f"takip ölçümü: {case.name}", model_preset)
    hides = hide_times(case, LONGEST_S)
    hide = run.hider() if condition.hidden_s else run.freeze
    wait, what = (condition.hidden_s, "insan saklandı") if condition.hidden_s else (condition.silent_s, "mesaj kesildi")
    if condition.position_error is None:
        run.px4("commander", "mode", "ext1")
        run.wait("AUTO FOLLOW", lambda: run.field("auto_follow_status", "state") == FOLLOWING, 10)
    else:
        run.share_position(condition.position_error, case.repeat)
        run.wait("Follow Target", run.in_follow_target, 15)
    # the drone comes to its own distance before the person walks: from 13 m to ~12 at 9 m height, to 7 or 20 at others
    run.rest(5 if condition.height == HEIGHT and condition.mode == AUTO_FOLLOW else 12)
    route = run.start("rota", [sys.executable, "-B", SIM / "rota.py", route_file, "--hiz", speed])
    if route.wait(30) != 0:
        raise RunError(f"rota başlamadı: {run.screen('rota')[-300:]}")
    run.say(f"rota başladı: {Path(route_file).stem}, {speed:g} m/s")
    begun = time.monotonic()
    while time.monotonic() - begun < LONGEST_S / run.sim_speed:
        time.sleep(1)
        if other := other_simulation():
            raise OtherSimulationError(f"başka bir sim açıldı: {other}")
        if record.poll() is not None:
            raise RunError("kayıt koşu bitmeden durdu")
        if hides and (time.monotonic() - begun) * run.sim_speed >= hides[0]:
            hide(wait)
            run.say(f"{what}: {wait:g} sn, rotanın {hides.pop(0):g}. sn'si")
        if route_ended(run):
            run.say("rota bitti")
            break
        state = run.field("vehicle_status", "nav_state")
        if state == state and state != condition.mode:
            run.say(
                f"mod bırakıldı: {MODES.get(int(state), int(state))}, "
                f"rotanın {(time.monotonic() - begun) * run.sim_speed:.0f}. sn'si"
            )
            break
    else:
        raise RunError(f"rota {LONGEST_S:g} sn'de bitmedi")
    run.rest(3)


def summarize(run: Run, trial: Path, with_chain: bool) -> dict[str, Any] | None:
    """ozet.json of the trial of a run, None if there is none; with_chain: with the tables of the Vision chain."""
    if with_chain:  # what the chain found and sent
        for name in (ozet.dk.DETECTIONS, ozet.dk.LOS):
            shutil.copy2(next(run.folder.glob(f"vision/20*/{name}")), trial / name)
    with (run.folder / "ozet.txt").open("w", encoding="utf-8") as screen:
        subprocess.run([sys.executable, str(SIM / "ozet.py"), str(trial)], stdout=screen, stderr=subprocess.STDOUT)
    if not (trial / "ozet.json").exists():
        run.say("HATA: özet çıkmadı (ozet.txt)")
        return None
    return json.loads((trial / "ozet.json").read_text(encoding="utf-8"))


def end_on_sigterm() -> None:
    """SIGTERM ends the run so that close() runs. Only the first one: a second one (Ctrl+C pressed again) would cut
    close() short and leave the simulation open."""

    def end(*_: object) -> None:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        sys.exit(1)

    signal.signal(signal.SIGTERM, end)


def run_case(case: Case, root: Path, vision: Path, build: Path, instance: int) -> int:
    """One run, its summary and what came out of it; the exit code."""
    if other := other_simulation():
        print(f"Açık bir sim var: {other}. Koşu başlatılmadı.")
        return STOPPED
    run = Run(next_folder(root, case.name), instance, build, case.sim_speed)
    code = 0
    try:
        fly(run, vision, case)
    except (RunError, subprocess.TimeoutExpired) as error:
        run.say(f"HATA: {error}")
        code = STOPPED if isinstance(error, OtherSimulationError) else 1
    finally:
        run.close()
    shutil.rmtree(run.folder / "etc", ignore_errors=True)
    if code:  # the record stays, without a summary: it is not counted
        return code
    trial = next(run.folder.glob("20*/"))
    condition = ALL_CONDITIONS[case.condition]
    summary = summarize(run, trial, condition.model or condition.hold_s > 0)
    if summary is None:
        return 1
    if summary["px4"] and spans(summary):
        summary["hareket"] = write_motion(trial, summary, condition, run.disturbed)
    results = ", ".join(f"{s} {r}" for s, r in section_results(summary).items())
    reasons = invalid_reasons(summary, case)
    run.say(f"{case.name}: {results}" + (f"  SAYILMAZ: {'; '.join(reasons)}" if reasons else ""))
    return 0


# --- all runs --------------------------------------------------------------------------------------------------------


def run_all(root: Path, vision: Path, build: Path, beside: int, cases: list[Case]) -> int:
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
                left = [c for c in remaining(root, cases) if c not in busy]
                if not left and not busy:
                    return
                if left:
                    busy.add(left[0])
                    print(f"Kalan koşu: {len(left) + len(busy) - 1}", flush=True)
            if not left:  # a run that is going on can open others (part C's faster speed)
                stop.wait(5)
                continue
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
    for command in (every, commands.choices["tablo"]):
        command.add_argument(
            "--bolum", choices=("a", "c", "d", "d3", "e", "f", "g"), default="a", help="spec'in bölümü (varsayılan a)"
        )
    names = [name for name in CONDITIONS if name]
    every.add_argument("--kosul", nargs="+", choices=names, default=names, help="C'nin koşulları (varsayılan hepsi)")
    return parser.parse_args(words)


def main() -> int:
    a = arguments()
    root = a.kok.expanduser().resolve()
    if a.komut == "tablo":
        tables = {"a": table, "c": table_c, "d": table_d, "d3": table_d3, "e": table_e, "f": table_f, "g": table_g}
        print(tables[a.bolum](root))
        return 0
    vision, build = a.vision.expanduser().resolve(), a.derleme.expanduser().resolve()
    if a.komut == "hepsi":
        plans = {"a": plan, "c": lambda: plan_c(a.kosul), "d": plan_d, "d3": plan_d3, "e": plan_e, "f": plan_f}
        plans["g"] = plan_g
        cases = plans[a.bolum]()
        return run_all(root, vision, build, a.yan_yana, cases)
    end_on_sigterm()
    return run_case(a.kosu, root, vision, build, a.ornek)


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)  # as every script with a Node of Gazebo (hider): sim_ortak.run_script says why
