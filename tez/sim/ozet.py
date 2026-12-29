#!/usr/bin/env python3
"""The summary of one trial folder (deneme_klasoru.py): the measurements of the route as a whole and section by
section, the mode changes, with a PX4 ULog the follow mode's side (AUTO FOLLOW of m15 or PX4's Follow Target) and the
check that the clocks agree, and, if they are in the folder, the camera video and the records of the Vision chain
(algilama.csv, af_los.csv). Made from the first version of sim_kayit (24.11.2026); its numbers are the same.

    ozet                       # the newest trial in ~/auto-follow-kayitlar/denemeler
    ozet ft_hizli              # the newest trial of that name (or a folder name, or a path)

Writes into the folder: ozet.json (every number, for karsilastir.py), ozet.txt (the same for a person; also printed)
and <ad>.csv (one 50 Hz table on the route clock t_rota, for PlotJuggler; named after the trial because PlotJuggler
puts the file's base name in front of every column, so two trials must not share a file name; table_name). With a
ULog of m15's mode and m15's tez/analiz/af_log_analiz.py in this repository: af_log_analiz.txt and .csv.

All times are on the sim clock (in SITL PX4's clock is the sim clock); t_rota = seconds since the route started.
Values are measurements, not pass/fail: the thresholds are m01's job.
"""

import argparse
import json
import math
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import deneme_klasoru as dk
from sim_ortak import FRAME_TOLERANCE, ROUTE_OWN, place_index, speed_text

SECTIONS = ["yerinde", "duz", "dur_kalk", "donus", "slalom", "daire", "geri"]  # of takip_testi (measured_sections)
SECTION_NAMES = {
    "yerinde": "Yerinde", "duz": "Düz", "dur_kalk": "Dur-kalk", "donus": "Dönüş", "slalom": "Slalom",
    "daire": "Daire", "geri": "Geri",
}  # fmt: skip
HALF = 0.5  # share of the person in the picture that counts as "at least half" (sim_yon_paylas's "target present")
FULL = 0.999  # ... as "all of them"
LOSS_MIN_S = 0.3  # [s] a stretch below HALF shorter than this is not counted as a loss (noise)
IOU_MIN = 0.3  # a box of the Vision chain that overlaps the true box at least this much has found the person
FRAME_MATCH_S = 0.02  # [s] a frame is paired with the newest line of the ground truth not later than it, if that is
# at most this much before it: one pose period (50 lines a second); a frame further from its line is not paired
CLOCK_BACK_S = 2.0  # [s] a sim clock that goes back by more than this was started again; the chain itself writes a row
# up to 1 s late (the delay of the block Bozucu) and a little more on a busy computer (kayit.py reads the clock: 1 s)
COMMAND_BEFORE_S = 2.0  # [s] a mode command of a ground station this long before a drop out of a follow mode: by hand
VIDEO_FPS = 30.0  # kamera_kaydi.FPS (not imported: that module needs Gazebo's Python modules)
FOLLOW_ANALYSIS_SCRIPT = Path(__file__).resolve().parents[1] / "analiz" / "af_log_analiz.py"  # m15's, once it is merged
ULOG_TOPICS = [
    "auto_follow_status", "vehicle_local_position", "vehicle_status", "follow_target_estimator", "follow_target",
]  # fmt: skip
CAMERA_SIZE = (2304, 1296)  # [px] a card that does not tell its camera is older than 05.12: then it was 2304 x 1296
MISSING_MAX = 2.0  # [%] of Gazebo's frames the video may lack; trials above it were 2.2 s behind their time list
HOLE_MIN_S = 0.3  # [s] a gap at least this long in vehicle_local_position (logged at 10-125 Hz) is a hole of the ULog
HOLE_EVENT_S = 0.5  # [s] an event this long before a hole begins (or inside it) is taken as its cause


@dataclass
class Trial:
    """One trial folder, read."""

    folder: Path
    card: dict[str, Any]
    truth: pd.DataFrame  # gercek_degerler.csv + t_rota
    events: list[dk.Event]
    route_start: float  # [s] sim time, of the run of the route that is measured (runs[run])
    route_end: float
    ulog: dict[str, pd.DataFrame] | None = None  # topic -> DataFrame (time column "t" in sim seconds)
    frames: pd.DataFrame | None = None  # kamera_kareler.csv
    detections: pd.DataFrame | None = None  # algilama.csv (Vision)
    los: pd.DataFrame | None = None  # af_los.csv (Vision)
    runs: list[dk.RouteRun] = field(default_factory=list)  # every run of a route in the record
    run: int = 0  # which of them is measured (dk.measured_run)
    warnings: list[str] = field(default_factory=list)

    @property
    def name(self) -> str:
        """The name of the trial: from its card, else from its folder."""
        return (self.card.get("deneme") or {}).get("ad") or dk.trial_name(self.folder)

    def param(self, key: str, default: float) -> float:
        """A PX4 parameter of the follower as the card has it, or default."""
        params = ((self.card.get("bloklar") or {}).get("takipci") or {}).get("px4_parametreleri") or {}
        return float(params.get(key, default))

    @property
    def follow_mode(self) -> str | None:
        """The first follow mode of the trial (FOLLOW_MODES), None if it never followed."""
        for event in self.events:
            name = event.olay.removeprefix("mod: ")
            if event.olay.startswith("mod: ") and name in dk.FOLLOW_MODES:
                return name
        return None


# --- reading --------------------------------------------------------------------------------------------------------


def read_ulog(path: Path) -> dict[str, pd.DataFrame]:
    """The topics of ULOG_TOPICS in a ULog, each a DataFrame with a column t [s] (sim time)."""
    from pyulog import ULog

    ulog = ULog(str(path), ULOG_TOPICS)
    out = {}
    for data in ulog.data_list:
        if data.multi_id == 0:
            frame = pd.DataFrame(dict(data.data.items()))
            frame["t"] = frame["timestamp"] * 1e-6
            out[data.name] = frame
    return out


def join_ulogs(parts: list[dict[str, pd.DataFrame]]) -> dict[str, pd.DataFrame]:
    """The topics of a trial's ULogs (read_ulog, in their order) as one: each topic's rows of every ULog, in time
    order, a row both have (the same timestamp) once."""
    out: dict[str, pd.DataFrame] = {}
    for name in dict.fromkeys(n for part in parts for n in part):
        frames = [part[name] for part in parts if name in part]
        frame = frames[0] if len(frames) == 1 else pd.concat(frames, ignore_index=True)
        out[name] = frame.drop_duplicates("timestamp").sort_values("timestamp", kind="stable").reset_index(drop=True)
    return out


def read_ulogs(folder: Path) -> tuple[dict[str, pd.DataFrame] | None, list[str]]:
    """The topics of the trial's ULogs as one (join_ulogs; None without a ULog that has the drone's position, which
    every PX4 measurement needs), and what could not be read: a ULog that is empty or cut short must not take the
    measurements of the ground truth with it."""
    parts, warnings = [], []
    for path in dk.ulog_files(folder):
        try:
            parts.append(read_ulog(path))
        except Exception as error:  # noqa: BLE001 - pyulog raises whatever the broken bytes lead it to
            warnings.append(f"{path.name} okunamadı, dosya boş ya da bozuk ({type(error).__name__}: {error})")
    ulog = join_ulogs(parts)
    if parts and "vehicle_local_position" not in ulog:
        warnings.append("PX4 ULog'unda dronun konumu yok (kayıt hemen kesilmiş): PX4 ölçümleri yapılmadı")
        return None, warnings
    return ulog or None, warnings


def read_csv(path: Path) -> pd.DataFrame | None:
    """A CSV of the folder, None if it is not there or has no lines."""
    if not path.is_file():
        return None
    frame = pd.read_csv(dk.whole_lines(path))
    return frame if len(frame) else None


def in_record(rows: pd.DataFrame | None, end: float) -> pd.DataFrame | None:
    """The rows of the Vision chain (in the order it wrote them) up to the end of the record (the last line of the
    ground truth); None if there are none. Nothing tells the chain that the record ended: it goes on writing into the
    folder. A row that can still be paired with the last line (truth_rows) is kept, so are the rows before the record;
    from the first later one on, or from where the clock jumps back (the simulation was opened again), none is."""
    if rows is None:
        return None
    t = rows.t_kare
    after = (t > end + FRAME_MATCH_S + FRAME_TOLERANCE) | (t < t.cummax() - CLOCK_BACK_S)
    rows = rows[~after.cummax()]
    return rows if len(rows) else None


def read_trial(folder: Path, with_ulog: bool = True) -> Trial:
    """Reads a trial folder. Raises FileNotFoundError without its ground truth, ValueError if that has no route.
    t_rota is 0 where the measured run of the route begins (dk.route_runs: the walk to there is before it)."""
    folder = folder.resolve()
    if not (folder / dk.TRUTH).is_file() or not (folder / dk.TRUTH).stat().st_size:
        raise FileNotFoundError(
            f"{folder}: {dk.TRUTH} yok ya da boş: bu klasör ölçülemez (bir sim_kayit denemesi değil ya da kaydı yarıda "
            "kalmış). Başka bir deneme ver ya da yeniden kaydet"
        )
    card = dk.read_card(folder)
    truth = pd.read_csv(dk.whole_lines(folder / dk.TRUTH))
    percents = truth["progress"] if "progress" in truth else [None] * len(truth)
    events = dk.read_events(folder / dk.EVENTS)
    lines = (
        (float(t), None if pd.isna(route) else str(route), None if pd.isna(percent) else float(percent))
        for t, route, percent in zip(truth["t"], truth["route"], percents, strict=True)
    )
    runs = dk.route_runs(lines, dk.route_commands(events))
    if not runs:
        raise ValueError(f"{folder}: gercek_degerler.csv'de rota yok (route sütunu boş): sim_rota ile rota yürüt")
    run = dk.measured_run(runs)
    start, end = runs[run].start, runs[run].end
    truth["t_rota"] = truth.t - start
    trial = Trial(folder, card, truth, events, start, end, runs=runs, run=run)
    if not card:
        trial.warnings.append("deneme.yaml yok: parametreler varsayılan sayıldı")
    if with_ulog:
        trial.ulog, unread = read_ulogs(folder)
        trial.warnings += unread
    trial.frames = read_csv(folder / dk.FRAMES)
    record_end = float(truth.t.max())
    trial.detections = in_record(read_csv(folder / dk.DETECTIONS), record_end)
    trial.los = in_record(read_csv(folder / dk.LOS), record_end)
    return trial


# --- measurements ---------------------------------------------------------------------------------------------------


def stretches(mask: np.ndarray, t: np.ndarray) -> list[tuple[float, float]]:
    """(start, length) [s] of every run of True in mask."""
    out = []
    i, n = 0, len(mask)
    while i < n:
        if mask[i]:
            j = i
            while j + 1 < n and mask[j + 1]:
                j += 1
            dt = (t[j + 1] - t[j]) if j + 1 < n else (t[j] - t[j - 1] if j > 0 else 0.0)
            out.append((float(t[i]), float(t[j] - t[i] + dt)))
            i = j + 1
        else:
            i += 1
    return out


def pct(x: np.ndarray) -> float:
    """[%] of True in x (NaN for an empty x)."""
    return float(100.0 * np.mean(x)) if len(x) else math.nan


def q(x: Any, p: float) -> float:
    """The p-th percentile of the finite values of x (NaN if there are none)."""
    x = np.asarray(x, dtype=float)
    x = x[np.isfinite(x)]
    return float(np.percentile(x, p)) if len(x) else math.nan


def desired_distance(trial: Trial, part: pd.DataFrame) -> np.ndarray:
    """The horizontal distance the follow mode wants. AUTO FOLLOW (its law): height difference / tan(AF_TRK_ANG),
    the height difference from the drone to the point looked at (AF_TGT_HGT above the person's soles). Follow
    Target: FLW_TGT_DST."""
    if trial.follow_mode == "Follow Target":
        return np.full(len(part), trial.param("FLW_TGT_DST", 8.0))
    h = part.drone_z - part.person_z - trial.param("AF_TGT_HGT", 1.0)
    return (h / math.tan(math.radians(trial.param("AF_TRK_ANG", 30.0)))).to_numpy()


def follow_intervals(trial: Trial) -> list[tuple[float, float]]:
    """[(start, end)] sim time in a follow mode (FOLLOW_MODES), from olaylar.txt."""
    modes = [(e.t_sim, e.olay.removeprefix("mod: ")) for e in trial.events if e.olay.startswith("mod:")]
    out, start = [], None
    for t, name in sorted(modes):
        if name in dk.FOLLOW_MODES and start is None:
            start = t
        elif name not in dk.FOLLOW_MODES and start is not None:
            out.append((start, t))
            start = None
    if start is not None:
        out.append((start, math.inf))
    return out


def in_follow(trial: Trial, t: np.ndarray) -> np.ndarray:
    """For every time of t: in a follow mode?"""
    m = np.zeros(len(t), dtype=bool)
    for a, b in follow_intervals(trial):
        m |= (t >= a) & (t < b)
    return m


def truth_metrics(trial: Trial, part: pd.DataFrame) -> dict[str, Any]:
    """Ground-truth measurements of one stretch of the record."""
    if len(part) < 2:
        return {}
    t = part.t.to_numpy()
    vis = part.visible.to_numpy()
    dist = part.ground_distance.to_numpy()
    want = desired_distance(trial, part)
    err = dist - want
    bear = np.degrees(part.bearing.to_numpy())
    below = stretches(vis < HALF, t)
    none = stretches(vis <= 0.0, t)
    losses = [s for s in below if s[1] >= LOSS_MIN_S]
    longest = max(below, key=lambda s: s[1], default=(math.nan, 0.0))
    return {
        "sure_s": float(t[-1] - t[0] + 0.02),
        "tamami_goruntude_yuzde": pct(vis >= FULL),
        "en_az_yarisi_goruntude_yuzde": pct(vis >= HALF),
        "hic_goruntude_degil_yuzde": pct(vis <= 0.0),
        "uzaklik_ortanca_m": q(dist, 50),
        "uzaklik_p5_m": q(dist, 5),
        "uzaklik_p95_m": q(dist, 95),
        "istenen_uzaklik_ortanca_m": q(want, 50),
        "uzaklik_hatasi_ortanca_m": q(err, 50),
        "uzaklik_hatasi_mutlak_p95_m": q(np.abs(err), 95),
        "yon_hatasi_mutlak_ortalama_derece": float(np.mean(np.abs(bear))),
        "yon_hatasi_mutlak_p95_derece": q(np.abs(bear), 95),
        "yon_hatasi_mutlak_en_cok_derece": float(np.max(np.abs(bear))),
        "en_uzun_kayip_s": float(longest[1]),
        "en_uzun_kayip_basi_t_rota_s": float(longest[0] - trial.route_start) if below else None,
        "en_uzun_hic_gorunmeme_s": float(max((s[1] for s in none), default=0.0)),
        "kayip_sayisi": len(losses),
        "takip_modunda_yuzde": pct(in_follow(trial, t)),
        "dron_hizi_ortanca_m_s": q(part.drone_speed, 50),
        "dron_hizi_en_cok_m_s": float(part.drone_speed.max()),
        "insan_hizi_ortanca_m_s": q(part.person_speed, 50),
        "insan_hizi_en_cok_m_s": float(part.person_speed.max()),
    }


def follow_speeds(ulog: dict[str, pd.DataFrame] | None) -> pd.DataFrame | None:
    """auto_follow_status (50 Hz) with the drone's own speed and the wanted ones at the same instants; None without
    that topic. No ground truth in it: ucus_ozeti.py takes it for a real flight."""
    if not ulog or "auto_follow_status" not in ulog:
        return None
    af = ulog["auto_follow_status"].copy()
    lp = ulog["vehicle_local_position"]
    af["hiz_px4"] = np.interp(af.t, lp.t, np.hypot(lp.vx, lp.vy))
    af["hiz_istek"] = np.hypot(af["vel_cmd[0]"], af["vel_cmd[1]"])
    af["hiz_yasa"] = np.hypot(af["vel_cmd_law[0]"], af["vel_cmd_law[1]"])
    return af


def ulog_frame(trial: Trial) -> pd.DataFrame | None:
    """follow_speeds with the ground truth at the same instants."""
    af = follow_speeds(trial.ulog)
    if af is None:
        return None
    tr = trial.truth
    for col in ("ground_distance", "person_x", "person_y", "drone_speed", "visible"):
        af["gercek_" + col] = np.interp(af.t, tr.t, tr[col], left=np.nan, right=np.nan)
    # NED x = north = Gazebo y; NED y = east = Gazebo x (both origins at the drone's start, see time_match)
    af["kestirim_hatasi_m"] = np.hypot(
        af["target_est_ned[0]"] - af.gercek_person_y, af["target_est_ned[1]"] - af.gercek_person_x
    )
    af["uzaklik_kestirim_hatasi_m"] = af.range_est - af.gercek_ground_distance
    af["t_rota"] = af.t - trial.route_start
    return af


def ulog_metrics(trial: Trial, af: pd.DataFrame, a: float, b: float) -> dict[str, Any]:
    """PX4 measurements of AUTO FOLLOW (m15) in [a, b] sim time."""
    s = af[(af.t >= a) & (af.t <= b)]
    if len(s) < 2:
        return {}
    active = s[s.mode_active.astype(bool)]
    vmax = trial.param("AF_VEL_MAX", 2.0)
    states = s.state.to_numpy()
    waits = stretches(states == 2, s.t.to_numpy())
    track = active[active.state == 1]
    first, last = s.iloc[0], s.iloc[-1]
    return {
        "durum_takip_yuzde": pct(states == 1),
        "durum_kayip_bekle_yuzde": pct(states == 2),
        "durum_hold_istendi_yuzde": pct(states == 3),
        "durum_pasif_yuzde": pct(states == 0),
        "kayip_bekle_girisi": len(waits),
        "en_uzun_kayip_bekle_s": float(max((w[1] for w in waits), default=0.0)),
        "istenen_hiz_ortanca_m_s": q(active.hiz_istek, 50),
        "istenen_hiz_en_cok_m_s": float(active.hiz_istek.max()) if len(active) else math.nan,
        "gercek_hiz_ortanca_m_s": q(active.hiz_px4, 50),
        "hiz_farki_mutlak_ortanca_m_s": q(np.abs(active.hiz_istek - active.hiz_px4), 50),
        "hiz_farki_mutlak_p95_m_s": q(np.abs(active.hiz_istek - active.hiz_px4), 95),
        "hiz_kirpma_yuzde": pct((active.hiz_yasa > vmax + 1e-3).to_numpy()) if len(active) else math.nan,
        "gecikme_ortanca_ms": q(track.latency, 50),
        "gecikme_p95_ms": q(track.latency, 95),
        "uzaklik_kestirimi_hatasi_ortanca_m": q(track.uzaklik_kestirim_hatasi_m, 50),
        "uzaklik_kestirimi_hatasi_mutlak_p95_m": q(np.abs(track.uzaklik_kestirim_hatasi_m), 95),
        "hedef_konum_kestirimi_hatasi_ortanca_m": q(track.kestirim_hatasi_m, 50),
        "hedef_konum_kestirimi_hatasi_p95_m": q(track.kestirim_hatasi_m, 95),
        "kabul_edilen_mesaj": int(last.accept_count - first.accept_count),
        "hedef_yok_mesaji": int(last.no_target_count - first.no_target_count),
        "hold_istegi": int(last.hold_request_count - first.hold_request_count),
    }


def follow_target_metrics(trial: Trial, a: float, b: float) -> dict[str, Any]:
    """PX4 measurements of Follow Target in [a, b] sim time: how well PX4's estimate of the person (from the positions
    sim_konum_paylas shares, follow_target_estimator) agrees with the truth while following, how often it was stale, how
    many positions arrived (follow_target), how fast the drone flew while following."""
    est = trial.ulog.get("follow_target_estimator") if trial.ulog else None
    if est is None:
        return {}
    s = est[(est.t >= a) & (est.t <= b)]
    if len(s) < 2:
        return {}
    follow = in_follow(trial, s.t.to_numpy())
    tr = trial.truth
    px = np.interp(s.t, tr.t, tr.person_x, left=np.nan, right=np.nan)
    py = np.interp(s.t, tr.t, tr.person_y, left=np.nan, right=np.nan)
    error = np.hypot(s["pos_est[0]"] - py, s["pos_est[1]"] - px).to_numpy()  # NED: north = Gazebo y
    valid = s.valid.astype(bool).to_numpy() & follow
    lp = trial.ulog["vehicle_local_position"]
    lp_s = lp[(lp.t >= a) & (lp.t <= b)]
    speed = np.hypot(lp_s.vx, lp_s.vy).to_numpy()[in_follow(trial, lp_s.t.to_numpy())]
    received = trial.ulog.get("follow_target")
    count = int(((received.t >= a) & (received.t <= b)).sum()) if received is not None else None
    return {
        "hedef_konum_kestirimi_hatasi_ortanca_m": q(error[valid], 50),
        "hedef_konum_kestirimi_hatasi_p95_m": q(error[valid], 95),
        "kestirim_bayat_yuzde": pct(s.stale.astype(bool).to_numpy()[follow]),
        "konum_mesaji": count,
        "konum_mesaji_hizi_hz": count / (b - a) if count is not None and b > a else None,
        "gercek_hiz_ortanca_m_s": q(speed, 50),
        "gercek_hiz_en_cok_m_s": float(speed.max()) if len(speed) else math.nan,
    }


def time_match(trial: Trial) -> dict[str, Any]:
    """How well the ULog and the ground truth share one clock: the drone's position in both, the shift that fits."""
    lp = trial.ulog["vehicle_local_position"]
    tr = trial.truth
    best = (math.nan, math.inf)
    for lag in np.arange(-1.0, 1.0001, 0.004):
        n = np.interp(tr.t + lag, lp.t, lp.x)
        e = np.interp(tr.t + lag, lp.t, lp.y)
        rms = float(np.sqrt(np.mean((n - tr.drone_y) ** 2 + (e - tr.drone_x) ** 2)))
        if rms < best[1]:
            best = (float(lag), rms)
    n0 = np.interp(tr.t, lp.t, lp.x)
    e0 = np.interp(tr.t, lp.t, lp.y)
    return {
        "yontem": "simde PX4 saati = Gazebo sim saati; ULog ve gercek_degerler.csv aynı eksende, kaydırma yok",
        "ulog_aralik_s": [float(lp.t.iloc[0]), float(lp.t.iloc[-1])],
        "konum_farki_rms_m_kaydirmasiz": float(np.sqrt(np.mean((n0 - tr.drone_y) ** 2 + (e0 - tr.drone_x) ** 2))),
        "en_iyi_kaydirma_s": round(best[0], 3),
        "en_iyi_kaydirmada_konum_farki_rms_m": best[1],
        "not": "en iyi kaydırma ~0,1 sn: PX4'ün konum kestirimi (EKF) ile Gazebo'nun gerçek konumu arasındaki fark; "
        "saatler aynı",
    }


def ulog_holes(trial: Trial) -> list[dict[str, Any]]:
    """The holes of the trial's PX4 ULog: gaps of at least HOLE_MIN_S between two samples of vehicle_local_position,
    each with its cause if an event tells it: the PX4 bridge started its stream (the logger waited for the header's
    acknowledgements, ~1.7 s) or stopped it (~0.2 s), or sim_kayit started the logger again (between two ULogs)."""
    lp = trial.ulog.get("vehicle_local_position") if trial.ulog else None
    if lp is None or len(lp) < 2:
        return []
    t = lp.t.to_numpy()
    causes = {
        dk.BRIDGE_STARTED: "delik (köprü akışı başladı)",
        dk.BRIDGE_STOPPED: "delik (köprü akışı durdu)",
    }
    out = []
    for i in np.flatnonzero(np.diff(t) >= HOLE_MIN_S):
        a, b = float(t[i]), float(t[i + 1])
        reason = "delik (nedeni bilinmiyor)"
        for e in trial.events:
            if not a - HOLE_EVENT_S <= e.t_sim <= b:
                continue
            if e.kaynak == dk.BRIDGE and e.olay in causes:
                reason = causes[e.olay]
                break
            if e.kaynak == "kayit" and e.olay.startswith(dk.LOGGER_RESTARTED):
                reason = "delik (kaydedici yeniden başladı)"
        start = {"basi_sim_s": round(a, 3), "basi_t_rota_s": round(a - trial.route_start, 2)}
        out.append(start | {"sure_s": round(b - a, 3), "neden": reason})
    return out


def run_at(trial: Trial, t: float) -> int | None:
    """Which run of a route in the record sim time t is in (from 1), None outside them."""
    return next((i for i, run in enumerate(trial.runs, start=1) if run.start <= t <= run.end), None)


def drop_reason(trial: Trial, event: dk.Event) -> str:
    """Why the drone left a follow mode at this event: the note of the event if it has one (the first version of
    sim_kayit wrote them); "elle" if a ground station asked for a mode just before; "rota_sonu" after the route (and in
    no other run of it); else "kayip" (the follow mode gave up by itself: m15's Hold request after losing the person).
    The first word is read by karsilastir and by the records page of the interface."""
    if event.not_:
        return event.not_
    if any(
        e.olay.startswith("komut: DO_SET_MODE") and event.t_sim - COMMAND_BEFORE_S <= e.t_sim <= event.t_sim
        for e in trial.events
    ):
        return "elle: yer istasyonu modu değiştirdi"
    if event.t_sim > trial.route_end and run_at(trial, event.t_sim) is None:
        return "rota_sonu: rota bittikten sonra"
    return "kayip: takip modu kendisi bıraktı"


def section_at(trial: Trial, t: float) -> str | None:
    """The section of the route at sim time t, also of a run that is not measured ("rota öncesi", "rota sonrası"
    outside them)."""
    tr = trial.truth
    if run_at(trial, t) is None and not trial.route_start <= t <= trial.route_end:
        return "rota öncesi" if t < trial.route_start else "rota sonrası"
    i = int(np.searchsorted(tr.t.to_numpy(), t))
    s = tr.section.iloc[min(i, len(tr) - 1)]
    return None if pd.isna(s) else str(s)


def measured_sections(trial: Trial) -> list[str]:
    """The sections measured one by one: those of SECTIONS (takip_testi's) the route's lines are in, in that order.
    Empty if a line of the route is in a section ozet does not know (model_testi, a route file of one's own): such a
    route is measured as a whole only, as its known sections alone would tell another route (kayit_ayar_0612's own
    route of the sections ileri and geri was measured in geri alone; karsilastir named its part "Geri, Geri yarım")."""
    tr = trial.truth
    names = set(tr.section[(tr.t >= trial.route_start) & (tr.t <= trial.route_end)].dropna())
    return [s for s in SECTIONS if s in names] if names <= set(SECTIONS) else []


# why there is nothing section by section (measured_sections; karsilastir.py says it too)
NO_SECTIONS = "Bölüm bölüm ölçüm yok: bölümler yalnız takip_testi'nde ölçülür, bu kayıt bütün olarak ölçüldü"


def person_speed(card: dict[str, Any], start: float, end: float) -> dict[str, Any]:
    """The chosen speed of the person on the route [start, end] (sim s), from sim.insan_hizi of the card (kayit.py,
    speed_card): etiket (words), hiz_m_s (at the start of the route, None: the route's own), degisti (it changed while
    the route was walked: then the trial is not one of a single speed). A card of before the speed could be chosen
    (05.12) has none: the route's own speeds, as the plugin could walk no other."""
    told = (card.get("sim") or {}).get("insan_hizi")
    changes = [c for c in (told or {}).get("degisimler") or [] if isinstance(c, dict)] if isinstance(told, dict) else []
    if not changes:
        return {"etiket": ROUTE_OWN, "hiz_m_s": None, "degisti": False}
    first = 0  # the first heard is the state the recording began in, not a change
    for i, c in enumerate(changes):
        if c.get("t_sim") is None or c["t_sim"] <= start:
            first = i
    during = [c for c in changes[first + 1 :] if c.get("t_sim") is not None and start < c["t_sim"] <= end]
    speed = changes[first].get("hiz_m_s") or None
    if not during:
        return {"etiket": speed_text(speed), "hiz_m_s": speed, "degisti": False}
    steps = " → ".join(speed_text(c.get("hiz_m_s")) for c in during)
    times = ", ".join(fmt(c["t_sim"] - start) for c in during)
    return {
        "etiket": f"değişti: {speed_text(speed)} → {steps} (rota başından {times} sn sonra)",
        "hiz_m_s": speed,
        "degisti": True,
    }


def walk_before(trial: Trial) -> float:
    """[s] how long the person went to where the measured run begins, just before it (0: they stood there)."""
    tr = trial.truth
    if "progress" not in tr or trial.runs[trial.run].first is None:
        return 0.0
    before = tr[tr.t < trial.route_start]
    walking = (before.route.notna() & before.progress.isna()).to_numpy()[::-1]
    count = int(np.argmin(walking)) if not walking.all() else len(walking)  # of the lines up to the run
    return round(trial.route_start - float(before.t.iloc[-count]), 2) if count else 0.0


def run_note(trial: Trial) -> str | None:
    """What a person has to know of the measured run before they use its numbers: the route walked more than once in
    the record, not walked at all, or not from its beginning; None if there is nothing to say."""
    tr, run = trial.truth, trial.runs[trial.run]
    if "progress" not in tr:
        return None
    if run.first is None:
        return (
            "rota kayıtta hiç başlamamış: insan yalnız rotanın başına yürümüş, sayılar bu yürüyüşün. Kaydı rota "
            "başladıktan sonra durdur"
        )
    if len(trial.runs) > 1:
        return (
            f"kayıtta rota {len(trial.runs)} kez başlatılmış: yalnız {trial.run + 1}. koşu ölçüldü ({run.route}, "
            f"%{run.first:.0f}–%{run.last:.0f}, sim {fmt(run.start)} → {fmt(run.end)} sn), öbürleri sayılarda yok. "
            "Her koşuyu ayrı kaydet"
        )
    if ((tr.t > run.end) & tr.route.notna()).any():
        return (
            "rota sonra yeniden başlatılmış, kayıt insan rotanın başına yürürken bitmiş: bu son yürüyüş sayılarda yok"
        )
    began = trial.truth.t.iloc[0]
    started = any(began <= e.t_sim <= run.start and e.olay.startswith(dk.ROUTE_COMMAND) for e in trial.events)
    # a record not made by sim_kayit has no commands: at 0 % its route may have begun with it
    known = run.first >= 1 or any(e.kaynak == "kayit" for e in trial.events)
    if run.start - began <= dk.TELL_S and known and not started:  # the plugin tells within TELL_S that the route runs
        return (
            f"kayıt rota yürürken başlamış (%{run.first:.0f}): rotanın bundan önceki kısmı kayıtta yok. Kaydı rotadan "
            "önce başlat"
        )
    if run.first > 1:
        return (
            f"ölçülen kısım rotanın %{run.first:.0f} noktasından başlıyor: rota kayıttan önce başlamış ya da bir "
            "bölümünden başlatılmış"
        )
    return None


# The PX4 parameters ozet computes with (Trial.param): the values at the start of the route, as the card has them. A
# change of one of them on the route is said in ozet.txt.
PARAMS_COMPUTED = ("AF_TGT_HGT", "AF_TRK_ANG", "AF_VEL_MAX", "FLW_TGT_DST")
SETTING_UNCHANGED = "değişmedi"
PARAMETER_EVENT = re.compile(r"^parametre: (\S+) = (\S+)$")  # deneme_klasoru.ulog_events


def setting_text(value: Any) -> str:
    """A parameter's value in words: "0,5", "1", "?" (not known)."""
    return "?" if value is None else f"{value:g}".replace(".", ",").replace("-", "−")


def parameter_changes(trial: Trial) -> dict[str, Any]:
    """The PX4 parameters changed while the route was walked (route_start, route_end]: etiket (words), degisti,
    degisimler [{t_rota_s, ad, eski, yeni}]. From the card's bloklar.takipci.parametre_degisimleri (kayit.py, 06.12);
    a card of before has none: then from the events "parametre: AD = değer" olaylar.txt got from the ULog, the old
    value the one at the start of the route (px4_parametreleri) or of the change before; with neither (no ULog was
    read) it is not known. A change before the route is in the values at its start, one after it is not of it."""
    follower = (trial.card.get("bloklar") or {}).get("takipci") or {}
    told = follower.get("parametre_degisimleri")
    changes: list[tuple[float, str, Any, Any]] = []
    if isinstance(told, list):
        changes = [
            (float(c["t_sim"]), str(c["ad"]), c.get("eski"), c.get("yeni"))
            for c in told
            if isinstance(c, dict) and c.get("t_sim") is not None and c.get("ad")
        ]
    elif any(e.kaynak == "ulog" for e in trial.events):
        last = dict(follower.get("px4_parametreleri") or {})
        for e in sorted(trial.events, key=lambda e: e.t_sim):
            found = PARAMETER_EVENT.match(e.olay) if e.kaynak == "ulog" else None
            try:
                value = float(found[2]) if found else None
            except ValueError:
                value = None
            if found and value is not None:
                changes.append((e.t_sim, found[1], last.get(found[1]), value))
                last[found[1]] = value
    else:
        return {"etiket": "bilinmiyor (PX4 kaydı okunamadı)", "degisti": False, "degisimler": []}
    start, end = trial.route_start, trial.route_end
    during = [
        {"t_rota_s": round(t - start, 2), "ad": name, "eski": old, "yeni": new}
        for t, name, old, new in changes
        if start < t <= end
    ]
    if not during:
        return {"etiket": SETTING_UNCHANGED, "degisti": False, "degisimler": []}
    words = [
        f"{c['ad']} {setting_text(c['eski'])} → {setting_text(c['yeni'])} "
        + (f"(rota başından {fmt(c['t_rota_s'])} sn sonra)" if i == 0 else f"({fmt(c['t_rota_s'])} sn)")
        for i, c in enumerate(during)
    ]
    return {"etiket": "değişti: " + "; ".join(words), "degisti": True, "degisimler": during}


def mode_summary(trial: Trial) -> dict[str, Any]:
    """The follow mode's entries and drops, with the route time (of the measured run), the section and the run of the
    route (kosu; None outside them) of each."""

    def item(e: dk.Event, why: str | None = None) -> dict[str, Any]:
        run = run_at(trial, e.t_sim)
        if why is not None and run not in (None, trial.run + 1):
            why += f" (ölçülmeyen {run}. koşuda)"
        return {
            "t_sim_s": round(e.t_sim, 2),
            "t_rota_s": round(e.t_sim - trial.route_start, 2),
            "kaynak": e.kaynak,
            "mod": e.olay.removeprefix("mod: "),
            "not": e.not_ if why is None else why,
            "bolum": section_at(trial, e.t_sim),
            "kosu": run,
        }

    entries, drops, following = [], [], False
    for e in (e for e in trial.events if e.olay.startswith("mod: ")):
        name = e.olay.removeprefix("mod: ")
        if name in dk.FOLLOW_MODES and not following:
            entries.append(item(e))
            following = True
        elif name not in dk.FOLLOW_MODES and following:
            drops.append(item(e, drop_reason(trial, e)))
            following = False
    losses = [h for h in drops if h["not"].startswith("kayip") and h["kosu"] in (None, trial.run + 1)]
    return {
        "takip_modu": trial.follow_mode,
        "takip_girisi": entries,
        "takipten_dusus": drops,
        "ilk_takip_kaybi_t_rota_s": losses[0]["t_rota_s"] if losses else None,
        "ilk_takip_kaybi_bolum": losses[0]["bolum"] if losses else None,
        "araliklar": [[round(a, 2), None if math.isinf(b) else round(b, 2)] for a, b in follow_intervals(trial)],
    }


def truth_rows(times: list[float], frames: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """For every frame (its sim time): the line of the ground truth (times: its column t) it is paired with, by the
    rule of sim_yon_paylas and sim_kutu_paylas (sim_ortak.place_index: the newest line not later than the frame; -1
    if none), and whether that line is at most FRAME_MATCH_S before the frame (else the frame is not paired: a line
    was lost, or the frame is outside the record)."""
    index = np.array([place_index(times, float(f)) for f in frames], dtype=int)
    t = np.asarray(times, dtype=float)
    before = frames - t[np.clip(index, 0, None)] if len(t) else np.full(len(frames), np.inf)
    return index, (index >= 0) & (before <= FRAME_MATCH_S + FRAME_TOLERANCE)


def paired_truth(trial: Trial, frames: np.ndarray) -> tuple[pd.DataFrame, np.ndarray]:
    """The lines of the ground truth the frames are paired with (truth_rows; the first line for a frame that is not
    paired, which `near` then leaves out), and whether each is paired."""
    index, near = truth_rows(trial.truth.t.tolist(), frames)
    return trial.truth.iloc[np.clip(index, 0, None)].reset_index(drop=True), near


def camera_metrics(trial: Trial) -> dict[str, Any] | None:
    """The camera video: how many frames, how many of them copies (a frame of the simulation came late or got lost),
    where in the video the route begins."""
    f = trial.frames
    if f is None:
        return None
    video = (trial.card.get("kayitlar") or {}).get("video")
    video = video if isinstance(video, dict) else {}
    stream = video.get("boyut") == "yayin"  # the stream has no copies: none counted (not 0), dk.STREAM_COPIES
    gazebo, missing = video.get("gazebo_karesi"), video.get("eksik_kare")
    copies = int(f.kopya.sum())
    span = float(f.t_sim.iloc[-1] - f.t_sim.iloc[0])
    return {
        "kare": len(f),
        "sure_s": round(len(f) / VIDEO_FPS, 2),
        "sim_suresi_s": round(span, 2),
        "kare_hizi_sim_hz": round((len(f) - 1) / span, 2) if span > 0 else None,
        "ilk_kare_sim_s": float(f.t_sim.iloc[0]),
        "kopya_kare": None if stream else copies,
        "kopya_yuzde": None if stream else 100.0 * copies / len(f),
        "kopya_notu": dk.STREAM_COPIES if stream else video.get("kopya_notu"),
        "gazebo_karesi": gazebo,
        "eksik_kare": missing,
        "eksik_yuzde": round(100.0 * missing / gazebo, 2) if gazebo and missing is not None else None,
        "kodlama": video.get("kodlama"),
        "rota_basi_video_s": round(float(np.searchsorted(f.t_sim.to_numpy(), trial.route_start)) / VIDEO_FPS, 2),
    }


def late_video(camera: dict[str, Any] | None) -> list[str]:
    """The warning of a video that lacks frames: the computer did not keep up, and the picture then lags its own time
    list. Only what is worked out from the video is wrong; the live algilama.csv is not."""
    share = (camera or {}).get("eksik_yuzde")
    if share is None or share <= MISSING_MAX:
        return []
    return [
        f"kamera videosunda karelerin %{fmt(share)}'i eksik ({camera['eksik_kare']} / {camera['gazebo_karesi']}): "
        "bilgisayar yetişememiş, görüntü kendi saatinden saniyelerce geri kalabilir. Oynatmada gerçek kutu insanın "
        "üstünde durmayabilir; bu videodan hesaplanan bulma oranına ve IoU'ya güvenme"
    ]


def iou(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Intersection over union of boxes (rows u_min, v_min, u_max, v_max)."""
    w = np.clip(np.minimum(a[:, 2], b[:, 2]) - np.maximum(a[:, 0], b[:, 0]), 0, None)
    h = np.clip(np.minimum(a[:, 3], b[:, 3]) - np.maximum(a[:, 1], b[:, 1]), 0, None)
    inter = w * h
    union = (a[:, 2] - a[:, 0]) * (a[:, 3] - a[:, 1]) + (b[:, 2] - b[:, 0]) * (b[:, 3] - b[:, 1]) - inter
    return np.divide(inter, union, out=np.zeros_like(inter), where=union > 0)


def camera_size(trial: Trial) -> tuple[int, int]:
    """Width and height [px] of the camera's picture."""
    camera = (trial.card.get("sim") or {}).get("kamera") or {}
    return camera.get("genislik", CAMERA_SIZE[0]), camera.get("yukseklik", CAMERA_SIZE[1])


def match_boxes(trial: Trial, d: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, np.ndarray]:
    """For every row of algilama.csv (d): the line of the ground truth of its frame and whether there is one
    (paired_truth), the IoU of the chosen box and the part of the true box in the picture, and whether the person
    was found (IOU_MIN)."""
    tr, near = paired_truth(trial, d.t_kare.to_numpy(dtype=float))
    width, height = camera_size(trial)
    true_box = np.column_stack([
        np.clip(tr.box_u_min, 0, width), np.clip(tr.box_v_min, 0, height),
        np.clip(tr.box_u_max, 0, width), np.clip(tr.box_v_max, 0, height),
    ])  # fmt: skip
    box = d[["u_min", "v_min", "u_max", "v_max"]].to_numpy(dtype=float)
    both = np.isfinite(box).all(axis=1) & np.isfinite(true_box).all(axis=1)
    overlap = np.where(both, iou(np.nan_to_num(box), np.nan_to_num(true_box)), 0.0)
    return tr, near, overlap, both & (overlap >= IOU_MIN)


def detection_metrics(trial: Trial) -> dict[str, Any] | None:
    """algilama.csv of the Vision chain against the ground truth: found (the chosen box overlaps the true box by
    IOU_MIN) while at least half of the person is in the picture, false alarms while none of them is, IoU, model
    time. The true box is the geometric one of gercek_degerler.py (a flat person facing the camera): the IoU of a
    model box is lower than its real one, so these numbers compare trials; they are not the model's accuracy."""
    d = trial.detections
    if d is None:
        return None
    tr, near, overlap, found = match_boxes(trial, d)
    visible = tr.visible.to_numpy()
    return {
        "kare": len(d),
        "kare_eslesen": int(near.sum()),
        "yakalama_yuzde": pct(found[(visible >= HALF) & near]),
        "iou_ortanca": q(overlap[found & near], 50),
        "yanlis_alarm_yuzde": pct((d.kutu_sayisi.to_numpy() > 0)[(visible <= 0.0) & near]),
        "model_ms_ortanca": q(d.model_ms, 50),
        "model_ms_p95": q(d.model_ms, 95),
        "atlanan_kare": int(d.atlanan.sum()) if "atlanan" in d else None,
        "hatali_kare": int(d.hata.notna().sum()) if "hata" in d else None,
    }


def los_metrics(trial: Trial) -> dict[str, Any] | None:
    """af_los.csv of the Vision chain against the ground truth: the angle between the direction it decided on and the
    true direction to the middle of the person (while all of them is in the picture), whether its "target present"
    agrees with "at least half in the picture", the age of the messages, how many it sent."""
    a = trial.los
    if a is None:
        return None
    tr, near = paired_truth(trial, a.t_kare.to_numpy(dtype=float))
    sent = a.gonderildi.astype(bool).to_numpy() if "gonderildi" in a else np.ones(len(a), dtype=bool)
    target = a.hedef.astype(bool).to_numpy()
    mine = a[["los_x", "los_y", "los_z"]].to_numpy(dtype=float)
    truth = tr[["los_x", "los_y", "los_z"]].to_numpy(dtype=float)
    cos = np.sum(mine * truth, axis=1) / (np.linalg.norm(mine, axis=1) * np.linalg.norm(truth, axis=1))
    angle = np.degrees(np.arccos(np.clip(cos, -1.0, 1.0)))
    whole = (tr.visible.to_numpy() >= FULL) & target & near & np.isfinite(angle)
    span = float(a.t_kare.iloc[-1] - a.t_kare.iloc[0]) if len(a) > 1 else 0.0
    return {
        "karar": len(a),
        "gonderilen": int(sent.sum()),
        "gonderim_hizi_hz": float(sent.sum()) / span if span > 0 else None,
        "yon_farki_ortanca_derece": q(angle[whole], 50),
        "yon_farki_p95_derece": q(angle[whole], 95),
        "yon_farki_en_cok_derece": float(angle[whole].max()) if whole.any() else None,
        "hedef_uyusmasi_yuzde": pct((target == (tr.visible.to_numpy() >= HALF))[near]),
        "yas_ortanca_ms": q(a.yas_ms, 50),
        "yas_p95_ms": q(a.yas_ms, 95),
        "kararlar": {str(k): int(v) for k, v in a.karar.value_counts().items()} if "karar" in a else None,
    }


def summarize(trial: Trial) -> dict[str, Any]:
    """Every number of the trial (what ozet.json holds)."""
    tr = trial.truth
    route = tr[(tr.t >= trial.route_start) & (tr.t <= trial.route_end)]
    run, note = trial.runs[trial.run], run_note(trial)
    out: dict[str, Any] = {
        "deneme": trial.name,
        "klasor": str(trial.folder),
        "kart": {k: trial.card.get(k) for k in ("deneme", "bloklar", "yazilim", "sim")},
        "rota": {
            "ad": str(route.route.iloc[0]),
            "basi_sim_s": trial.route_start,
            "sonu_sim_s": trial.route_end,
            "sure_s": round(trial.route_end - trial.route_start + 0.02, 2),
            "insan_hizi": person_speed(trial.card, trial.route_start, trial.route_end),
            "px4_ayari": parameter_changes(trial),
            "ilk_yuzde": run.first,  # [%] of the route done where the measured run begins and ends
            "son_yuzde": run.last,
            "kosu": trial.run + 1,  # the measured run, of so many in the record
            "kosu_sayisi": len(trial.runs),
            "yuruyus_s": walk_before(trial),
            "not": note,
        },
        "genel": truth_metrics(trial, route),
        "bolumler": {},
        "modlar": mode_summary(trial),
        "px4": None,
        "kamera": camera_metrics(trial),
        "algilama": detection_metrics(trial),
        "af_los": los_metrics(trial),
        "esikler": {"en_az_yarisi": HALF, "tamami": FULL, "kayip_en_kisa_s": LOSS_MIN_S, "iou_en_az": IOU_MIN},
        "uyarilar": ([note] if note else []) + trial.warnings,
    }
    out["uyarilar"] += late_video(out["kamera"])
    sections = measured_sections(trial)
    for s in sections:
        p = route[route.section == s]
        if len(p):
            out["bolumler"][s] = truth_metrics(trial, p) | {"basi_t_rota_s": round(float(p.t_rota.iloc[0]), 2)}
    if trial.ulog:
        # m15 publishes auto_follow_status in every mode: a flight of Follow Target has it too
        own = trial.follow_mode == "Follow Target" and "follow_target_estimator" in trial.ulog
        af = None if own else ulog_frame(trial)
        if af is not None:
            source, part = "auto_follow_status (AUTO FOLLOW, m15)", lambda a, b: ulog_metrics(trial, af, a, b)
        elif "follow_target_estimator" in trial.ulog:
            source, part = "follow_target_estimator (Follow Target)", lambda a, b: follow_target_metrics(trial, a, b)
        else:
            source, part = "ULog: takip modunun topic'i yok", lambda a, b: {}
        px4: dict[str, Any] = {
            "kaynak": source,
            "genel": part(trial.route_start, trial.route_end),
            "bolumler": {},
            "zaman_eslemesi": time_match(trial),
            "ulog_delikleri": ulog_holes(trial),
        }
        for s in sections:
            p = route[route.section == s]
            if len(p):
                px4["bolumler"][s] = part(float(p.t.iloc[0]), float(p.t.iloc[-1]))
        out["px4"] = px4
    else:
        guessed = any(e.kaynak == "pilot" for e in trial.events)
        out["uyarilar"].append(
            "PX4 ULog yok: istenen hız, AUTO FOLLOW durumu ve gecikme ölçülemedi; mod zamanları olaylar.txt'den"
            + (" (pilot.py saatinden tahmin, ±1 sn)" if guessed else "")
        )
    return out


# --- outputs --------------------------------------------------------------------------------------------------------


# The tables a trial folder has from others: a trial may have such a name, its own table never takes their place
OTHER_TABLES = (dk.TRUTH, dk.FRAMES, dk.DETECTIONS, dk.LOS, "af_log_analiz.csv")


def table_name(trial_name: str) -> str:
    """File name of the trial's table. PlotJuggler's prefix is QFileInfo::baseName(): everything before the first
    dot, so the name is cleaned as a folder name is (dk.clean_name: letters, digits, "_" and "-"). A trial named as
    one of OTHER_TABLES gets "_tablo" after its name: without it the summary of a trial "algilama" was written over
    the record of the Vision chain."""
    name = dk.clean_name(trial_name) + ".csv"
    return name if name not in OTHER_TABLES else name.replace(".csv", "_tablo.csv")


def merged_table(trial: Trial) -> pd.DataFrame:
    """One 50 Hz table on t_rota with the names a person reads (<deneme adı>.csv, see table_name)."""
    tr = trial.truth
    sec_no = {s: SECTIONS.index(s) + 1 for s in measured_sections(trial)}  # 0: in no section that is measured
    df = pd.DataFrame(
        {
            "t_rota": tr.t_rota.round(3),
            "t_sim": tr.t,
            "uzaklik_m": tr.ground_distance,
            "istenen_uzaklik_m": np.where(tr.drone_z > 1.0, desired_distance(trial, tr), np.nan).round(3),
            "gorunen_yuzde": (100 * tr.visible).round(1),
            "yon_derece": np.degrees(tr.bearing).round(2),
            "dron_hizi_m_s": tr.drone_speed,
            "insan_hizi_m_s": tr.person_speed,
            "dron_yuksekligi_m": tr.drone_z,
            "bolum_no": tr.section.map(sec_no).fillna(0).astype(int),
            "takip_modunda": in_follow(trial, tr.t.to_numpy()).astype(int),
        }
    )
    af = ulog_frame(trial)
    if af is not None:
        for name, col in (
            ("px4_istenen_hiz_m_s", "hiz_istek"),
            ("px4_hizi_m_s", "hiz_px4"),
            ("px4_uzaklik_kestirimi_m", "range_est"),
            ("px4_durum", "state"),
            ("px4_gecikme_ms", "latency"),
        ):
            df[name] = np.interp(tr.t, af.t, af[col].astype(float), left=np.nan, right=np.nan).round(3)
        df["px4_durum"] = df.px4_durum.round()
    elif trial.ulog and "vehicle_local_position" in trial.ulog:
        lp = trial.ulog["vehicle_local_position"]
        df["px4_hizi_m_s"] = np.interp(tr.t, lp.t, np.hypot(lp.vx, lp.vy), left=np.nan, right=np.nan).round(3)
    return df


def fmt(v: Any, unit: str = "", nd: int = 1) -> str:
    """A value as the tables show it: Turkish decimal comma, true minus sign, "–" for no value."""
    if v is None or (isinstance(v, float) and not math.isfinite(v)):
        return "–"
    if isinstance(v, int):
        return f"{v}{unit}"
    return f"{v:.{nd}f}".replace(".", ",").replace("-", "−") + unit


TEXT_ROWS = [  # (key, label, unit, decimals)
    ("sure_s", "Süre", " sn", 1),
    ("en_az_yarisi_goruntude_yuzde", "İnsanın en az yarısı görüntüde", " %", 1),
    ("tamami_goruntude_yuzde", "İnsanın tamamı görüntüde", " %", 1),
    ("hic_goruntude_degil_yuzde", "İnsan hiç görüntüde değil", " %", 1),
    ("takip_modunda_yuzde", "Takip modunda (AUTO FOLLOW ya da Follow Target)", " %", 1),
    ("uzaklik_ortanca_m", "Dron–insan uzaklığı, medyan", " m", 1),
    ("uzaklik_p5_m", "  %5", " m", 1),
    ("uzaklik_p95_m", "  %95 sınırı", " m", 1),
    ("istenen_uzaklik_ortanca_m", "İstenen uzaklık, medyan", " m", 1),
    ("uzaklik_hatasi_ortanca_m", "Uzaklık hatası (ground truth − istenen), medyan", " m", 1),
    ("uzaklik_hatasi_mutlak_p95_m", "Mutlak uzaklık hatası, %95 sınırı", " m", 1),
    ("yon_hatasi_mutlak_ortalama_derece", "Burna göre yön hatası, |ortalama|", "°", 1),
    ("yon_hatasi_mutlak_p95_derece", "Burna göre mutlak yön hatası, %95 sınırı", "°", 1),
    ("en_uzun_kayip_s", "En uzun kayıp (yarısından azı görüntüde)", " sn", 1),
    ("kayip_sayisi", f"Kayıp sayısı (≥ {LOSS_MIN_S:g} sn)".replace(".", ","), "", 0),
    ("dron_hizi_ortanca_m_s", "Dron hızı, medyan", " m/s", 2),
    ("insan_hizi_en_cok_m_s", "İnsan hızı, en çok", " m/s", 2),
]
PX4_ROWS = [  # AUTO FOLLOW (m15)
    ("durum_takip_yuzde", "AUTO FOLLOW durumu TAKIP", " %", 1),
    ("durum_kayip_bekle_yuzde", "KAYIP_BEKLE (hedef yok, havada bekler)", " %", 1),
    ("kayip_bekle_girisi", "KAYIP_BEKLE'ye giriş sayısı", "", 0),
    ("en_uzun_kayip_bekle_s", "En uzun KAYIP_BEKLE", " sn", 2),
    ("istenen_hiz_ortanca_m_s", "İstenen hız (vel_cmd), medyan", " m/s", 2),
    ("istenen_hiz_en_cok_m_s", "İstenen hız, en çok", " m/s", 2),
    ("gercek_hiz_ortanca_m_s", "PX4'ün ölçtüğü hız, medyan", " m/s", 2),
    ("hiz_farki_mutlak_p95_m_s", "|İstenen − ölçülen hız|, %95 sınırı", " m/s", 2),
    ("hiz_kirpma_yuzde", "Hız isteği AF_VEL_MAX'ta kırpılmış", " %", 1),
    ("gecikme_ortanca_ms", "Gecikme (latency), medyan", " ms", 0),
    ("uzaklik_kestirimi_hatasi_ortanca_m", "Uzaklık kestirimi hatası (range_est − ground truth), medyan", " m", 2),
    ("hedef_konum_kestirimi_hatasi_p95_m", "İnsanın konum kestirimi hatası, %95 sınırı", " m", 2),
    ("hedef_yok_mesaji", "'Hedef yok' mesajı", "", 0),
    ("hold_istegi", "Hold isteği (rota içinde)", "", 0),
]
FT_ROWS = [  # Follow Target
    ("hedef_konum_kestirimi_hatasi_ortanca_m", "İnsanın konum kestirimi hatası (takipte), medyan", " m", 2),
    ("hedef_konum_kestirimi_hatasi_p95_m", "İnsanın konum kestirimi hatası (takipte), %95 sınırı", " m", 2),
    ("kestirim_bayat_yuzde", "Kestirim bayat (konum gelmiyor)", " %", 1),
    ("konum_mesaji_hizi_hz", "ULog'daki konum mesajı (FOLLOW_TARGET, ULog en çok 2 Hz yazar)", " Hz", 1),
    ("gercek_hiz_ortanca_m_s", "PX4'ün ölçtüğü hız (takipte), medyan", " m/s", 2),
    ("gercek_hiz_en_cok_m_s", "PX4'ün ölçtüğü hız (takipte), en çok", " m/s", 2),
]


def text_report(s: dict[str, Any]) -> str:
    """ozet.txt: the summary for a person."""
    lines = [f"Deneme: {s['deneme']}", f"Klasör: {s['klasor']}"]
    card = s["kart"] or {}
    blocks = card.get("bloklar") or {}
    follower = blocks.get("takipci") or {}
    lines.append(f"Amaç: {(card.get('deneme') or {}).get('amac') or '–'}")
    diff = ", ".join(
        f"{k} {v:g}" if isinstance(v, int | float) else f"{k} {v}"
        for k, v in (follower.get("varsayilandan_farkli") or {}).items()
    )
    lines.append(f"Takipçi: {follower.get('ad') or '–'}   varsayılandan farklı: {diff or 'yok'}")
    source = blocks.get("yon_kaynagi") or {}
    route = s["rota"]
    lines.append(
        f"Yön kaynağı: {source.get('ad', '–') if isinstance(source, dict) else source}   rota: {route['ad']}   "
        f"rota süresi: {fmt(route['sure_s'], ' sn')}  (sim {fmt(route['basi_sim_s'])} → {fmt(route['sonu_sim_s'])} sn)"
    )
    if route.get("yuruyus_s"):
        lines.append(
            f"İnsan önce {fmt(route['yuruyus_s'], ' sn')} rotanın başına yürüdü: rotadan sayılmadı, t_rota 0 rotanın "
            "başladığı andır."
        )
    lines.append(f"İnsanın hızı (rotada): {(route.get('insan_hizi') or {}).get('etiket', ROUTE_OWN)}")
    setting = route.get("px4_ayari") or {}
    if setting:
        lines.append(f"PX4 ayarı (rotada): {setting.get('etiket')}")
    computed = sorted({c["ad"] for c in setting.get("degisimler") or []} & set(PARAMS_COMPUTED))
    if computed:
        lines.append(
            "  Not: özetin bu ayarla yaptığı hesaplar (istenen mesafe, hız kırpma) rota başındaki değeri kullanır: "
            f"{', '.join(computed)}."
        )
    chain = blocks.get("vision_zinciri") or {}
    preset = chain.get("tarif")
    if isinstance(preset, dict):  # a card of before m06 Adım 61: the whole mapping of the preset, its name inside
        preset = preset.get("ad")
    if preset:
        model = (chain.get("model") or {}).get("dosya")
        lines.append(
            f"Vision zinciri: {preset}   model: {Path(model).name if model else '–'}   "
            f"güven eşiği: {fmt(chain.get('guven_esigi'), '', 2)}"
        )
    sim = card.get("sim") or {}
    if sim.get("insan_boyu_m"):
        lines.append(
            f"İnsan boyu: {fmt(sim['insan_boyu_m'], ' m', 2)}   RTF (ortalama): "
            f"{fmt(sim.get('sim_hizi_ortalama'), '', 2)}"
        )
    lines.append("")
    lines.append("Mod geçişleri (t_rota: rotanın başından beri s; eksi = rota başlamadan önce):")
    m = s["modlar"]
    for e in m["takip_girisi"]:
        lines.append(
            f"  {e['mod']}'a giriş   t_rota {fmt(e['t_rota_s'])} sn  (sim {fmt(e['t_sim_s'])} sn, {e['kaynak']})"
        )
    for e in m["takipten_dusus"]:
        lines.append(
            f"  {e['mod']}'a düşüş   t_rota {fmt(e['t_rota_s'])} sn  (sim {fmt(e['t_sim_s'])} sn, {e['kaynak']}, "
            f"bölüm {e['bolum']})  {e['not']}"
        )
    if not m["takip_girisi"]:
        lines.append("  Takip moduna hiç girilmedi")
    elif not m["takipten_dusus"]:
        lines.append("  Takipten düşüş yok")
    lines.append("")
    names = [SECTION_NAMES[k] for k in s["bolumler"]]
    width = 58

    def table(title: str, rows: list[tuple[str, str, str, int]], whole: dict, parts: dict) -> None:
        lines.append(title.ljust(width) + "Rota".rjust(9) + "".join(n.rjust(10) for n in names))
        for key, label, unit, nd in rows:
            row = label.ljust(width) + fmt(whole.get(key), unit, nd).rjust(9)
            row += "".join(fmt((parts.get(k) or {}).get(key), unit, nd).rjust(10) for k in s["bolumler"])
            lines.append(row)

    table("Ölçümler (ground truth'tan)", TEXT_ROWS, s["genel"], s["bolumler"])
    if not names:
        lines.append(NO_SECTIONS)
    px4 = s["px4"]
    if px4:
        lines.append("")
        rows = PX4_ROWS if px4["kaynak"].startswith("auto_follow") else FT_ROWS
        if px4["genel"]:
            table(f"PX4 ULog ({px4['kaynak']})", rows, px4["genel"], px4["bolumler"])
        else:
            lines.append(f"PX4 ULog: {px4['kaynak']}")
        z = px4["zaman_eslemesi"]
        lines.append("")
        lines.append(
            f"Zaman eşlemesi: {z['yontem']}. Dronun konumu ULog ile CSV'de kaydırmasız "
            f"{fmt(z['konum_farki_rms_m_kaydirmasiz'], ' m', 2)} (rms) farklı; en iyi kaydırma "
            f"{fmt(z['en_iyi_kaydirma_s'], ' sn', 2)} → {fmt(z['en_iyi_kaydirmada_konum_farki_rms_m'], ' m', 2)}."
        )
        holes = px4.get("ulog_delikleri") or []
        if holes:
            lines.append(
                f"PX4 ULog'unda delik (≥ {fmt(HOLE_MIN_S, ' sn')}): "
                + "; ".join(
                    f"t_rota {fmt(h['basi_t_rota_s'])} sn'de {fmt(h['sure_s'], ' sn', 2)} {h['neden']}" for h in holes
                )
                + ". O aralıkta ULog'a bağlı ölçümlerde örnek yok."
            )
        else:
            lines.append(f"PX4 ULog'unda delik yok (≥ {fmt(HOLE_MIN_S, ' sn')}).")
    lines += extra_lines(s)
    if s["uyarilar"]:
        lines.append("")
        lines += [f"Uyarı: {u}" for u in s["uyarilar"]]
    lines.append("")
    lines.append(
        f"Eşikler: 'en az yarısı' = görünen ≥ {HALF:g}; 'tamamı' = ≥ {FULL:g}; kayıp = görünen < {HALF:g} "
        f"en az {LOSS_MIN_S:g} sn. Ölçümdür, geçti/kaldı eşiği m01'in işi."
    )
    return "\n".join(lines) + "\n"


def extra_lines(s: dict[str, Any]) -> list[str]:
    """The lines of ozet.txt about the video and the records of the Vision chain, if the trial has them."""
    lines = []
    k = s.get("kamera")
    if k:
        copies = (
            "kopya kare yok (yayın: GstCameraSystem kare tekrarlamaz; ölçülmez)"
            if k["kopya_kare"] is None
            else f"boşluğu dolduran kopya kare {k['kopya_kare']} (%{fmt(k['kopya_yuzde'], '', 2)})"
        )
        missing = f", Gazebo'nun karesine göre eksik {k['eksik_kare']}" if k.get("eksik_kare") is not None else ""
        lines += [
            "",
            f"Kamera videosu: {k['kare']} kare ({fmt(k['sure_s'], ' sn')} video, "
            f"{fmt(k.get('sim_suresi_s'), ' sim-sn')}; {fmt(k.get('kare_hizi_sim_hz'), ' kare/sim-sn')}), "
            f"{copies}{missing}; rota videonun "
            f"{fmt(k['rota_basi_video_s'], ' sn')}'sinde başlıyor (videonun saniyesi sim saniyesi değil: kare "
            "zamanı kamera_kareler.csv'nin t_sim'i).",
        ]
    a = s.get("algilama")
    if a:
        lines += [
            "",
            f"Algılama (algilama.csv, {a['kare']} kare): yakalama %{fmt(a['yakalama_yuzde'])} (insanın en az yarısı "
            f"görüntüdeyken, IoU ≥ {IOU_MIN:g}), IoU medyan {fmt(a['iou_ortanca'], '', 2)}, yanlış alarm "
            f"%{fmt(a['yanlis_alarm_yuzde'])}, model {fmt(a['model_ms_ortanca'], ' ms', 0)} "
            f"(%95 sınırı {fmt(a['model_ms_p95'], ' ms', 0)}).",
        ]
    los = s.get("af_los")
    if los:
        lines += [
            "",
            f"AF_LOS (af_los.csv, {los['karar']} karar, {los['gonderilen']} gönderildi, "
            f"{fmt(los['gonderim_hizi_hz'], ' Hz')}): yön farkı medyan "
            f"{fmt(los['yon_farki_ortanca_derece'], '°', 2)}, %95 sınırı {fmt(los['yon_farki_p95_derece'], '°', 2)}; "
            f"'hedef var' uyuşması %{fmt(los['hedef_uyusmasi_yuzde'])}; gecikme (yas_ms) medyan "
            f"{fmt(los['yas_ortanca_ms'], ' ms', 0)}, %95 sınırı {fmt(los['yas_p95_ms'], ' ms', 0)}.",
        ]
    return lines


def run_follow_analysis(folder: Path, script: Path) -> str | None:
    """m15's af_log_analiz.py on px4.ulg -> af_log_analiz.txt (+ .csv); None if it cannot run here."""
    if not (folder / dk.ULOG).is_file() or not script.is_file():
        return None
    done = subprocess.run(
        [sys.executable, str(script), str(folder / dk.ULOG), "--csv", str(folder / "af_log_analiz.csv")],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    (folder / "af_log_analiz.txt").write_text(done.stdout + done.stderr, encoding="utf-8")
    return "af_log_analiz.txt" if done.returncode == 0 else None


def clean(o: Any) -> Any:
    """NaN/inf -> None and NumPy numbers -> Python ones, so that ozet.json is plain JSON."""
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list | tuple):
        return [clean(v) for v in o]
    if isinstance(o, float) and not math.isfinite(o):
        return None
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return clean(float(o))
    return o


def write_summary(folder: Path, analysis_script: Path = FOLLOW_ANALYSIS_SCRIPT) -> dict[str, Any]:
    """Reads the trial, writes ozet.json, ozet.txt and <ad>.csv into its folder; the summary."""
    trial = read_trial(folder)
    s = summarize(trial)
    has_af = bool(trial.ulog and "auto_follow_status" in trial.ulog)
    s["takip_analizi"] = run_follow_analysis(trial.folder, analysis_script) if has_af else None
    s = clean(s)
    (trial.folder / dk.SUMMARY_JSON).write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    (trial.folder / dk.SUMMARY_TEXT).write_text(text_report(s), encoding="utf-8")
    merged_table(trial).to_csv(trial.folder / table_name(trial.name), index=False, na_rep="")
    return s


def main() -> int:
    """sim_ozet [deneme]: 0 when the summary is written, 1 if the trial cannot be found or read."""
    parser = argparse.ArgumentParser(
        prog="sim_ozet", description="Bir deneme klasörünün özeti: ozet.json, ozet.txt, <deneme adı>.csv"
    )
    parser.add_argument("deneme", nargs="?", help="deneme adı, klasör adı ya da yolu (verilmezse en yeni deneme)")
    parser.add_argument("--kok", type=Path, default=dk.ROOT, help=f"deneme klasörlerinin yeri (varsayılan {dk.ROOT})")
    parser.add_argument("--takip-analizi", type=Path, default=FOLLOW_ANALYSIS_SCRIPT, help="m15'in af_log_analiz.py'si")
    arguments = parser.parse_args()
    try:
        if arguments.deneme:
            folder = dk.find_trial(arguments.deneme, arguments.kok)
        else:
            latest = dk.latest_trials(arguments.kok, 1)
            if not latest:
                print(f"HATA: {arguments.kok} içinde deneme yok. Önce sim_kayit ile bir deneme kaydet.")
                return 1
            folder = latest[0]
        s = write_summary(folder, arguments.takip_analizi)
    except (FileNotFoundError, ValueError) as error:
        print(f"HATA: {error}")
        return 1
    print(text_report(s), end="")
    print(
        f"\nYazıldı: {folder}/{dk.SUMMARY_JSON}, {dk.SUMMARY_TEXT}, {table_name(s['deneme'])}"
        + (", af_log_analiz.txt" if s.get("takip_analizi") else "")
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
