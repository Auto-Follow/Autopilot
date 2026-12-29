#!/usr/bin/env python3
"""The summary of a real flight: from the ULog of the Pixhawk and, if given, the detection record (JSON Lines) of the
program insan_tespiti on the Raspberry Pi. The counterpart of ozet.py, which needs Gazebo's true positions.

    ucus_ozeti log_12.ulg                        # the Pixhawk's log alone
    ucus_ozeti log_12.ulg oturum_0007_....jsonl  # with the Pi's record of the same flight

Prints the summary and writes it beside the ULog: <log>_ozet.txt and <log>_ozet.json. The records are only read.

Where the person really was is not known in a real flight. A number that ozet.json has too and that needs only the ULog
has the same name and is worked out by the same function here; one that the simulation measures from the true positions
is here the follow mode's own estimate, and its name ends with _kestirim. Times are the Pixhawk's (seconds since it was
switched on), as in tez/analiz/af_log_analiz.py and PlotJuggler. Values are measurements, not pass/fail (m01's job).

The Pi has another clock. The direction it sends is in both records, so the vectors that are the same tell the
difference (clock_offset); without them the Pi's numbers are only of its whole record.
"""

import argparse
import datetime
import json
import math
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import deneme_klasoru as dk
import ozet
from ozet import fmt, pct, q, stretches

TOPICS = ["auto_follow_status", "vehicle_status", "vehicle_local_position", "vehicle_land_detected", "battery_status",
          "vehicle_gps_position", "action_request", "failsafe_flags"]  # fmt: skip
FOLLOW = "AUTO FOLLOW"  # the project's follow mode (dk.NAV_STATES)
TRACKING, WAITING = 1, 2  # auto_follow_status.state: STATE_TAKIP, STATE_KAYIP_BEKLE
SWITCH_MODE = 5  # action_request.action: ACTION_SWITCH_MODE (from the remote control)
STICKS_TEXT = "Pilot took over using sticks"  # Commander.cpp's message
SET_NAV_STATE = "100001"  # vehicle_command::VEHICLE_CMD_SET_NAV_STATE, PX4's own: a mode asks for another one
MODE_COMMANDS = ("DO_SET_MODE", "DO_REPOSITION", "DO_ORBIT", "NAV_TAKEOFF", "NAV_LAND", "NAV_RETURN_TO_LAUNCH",
                 "MISSION_START", SET_NAV_STATE)  # fmt: skip
HEALTH_TEXT = "[health_and_arming_checks]"
# failsafe_flags' field -> what happened
FAILSAFES = {
    "geofence_breached": "Geofence aşıldı",
    "manual_control_signal_lost": "kumanda sinyali kesildi",
    "gcs_connection_lost": "yer istasyonu bağlantısı kesildi",
    "battery_warning": "Battery uyarısı",
    "battery_low_remaining_time": "Battery, kalan uçuş süresi az",
    "local_position_invalid": "konum geçersiz (GPS)",
}
REASON_S = 1.0  # [s] what changed the mode is in the log at most this long before the change
# auto_follow_status.check_result (CHECK_*) -> why the sample was no use. 0: the last sample was good and none followed
CHECKS = {
    0: "Pi'den mesaj gelmedi",
    1: "mesajın adı AF_LOS değil",
    2: "mesajda bozuk sayı (NaN)",
    3: "yön vektörünün boyu 1 değil",
    4: "sıra numarası ilerlemedi",
    5: "mesaj bayat (AF_DATA_TOUT)",
    6: "Pi insanı bulamadı ('hedef yok')",
    7: "PX4'ün konumu geçersiz",
    8: "insan ufka çok yakın (AF_MIN_DEP)",
    9: "hesaplanan uzaklık sınırın dışında (AF_MAX_RNG)",
}
REJECT_COUNTERS = {1: "name", 2: "nonfinite", 3: "norm", 4: "seq", 5: "age", 7: "position", 8: "depression", 9: "range"}
REQUESTS = {1: "Hold (insan AF_LOST_T boyunca bulunamadı)", 2: "Return (Battery kritik)", 3: "Land (Battery ya da GPS)"}
# What ozet.ulog_metrics works out from the ground truth: left out here
NEEDS_TRUTH = ("uzaklik_kestirimi_hatasi_ortanca_m", "uzaklik_kestirimi_hatasi_mutlak_p95_m",
               "hedef_konum_kestirimi_hatasi_ortanca_m", "hedef_konum_kestirimi_hatasi_p95_m")  # fmt: skip
COUNTS = ("kayip_bekle_girisi", "kabul_edilen_mesaj", "hedef_yok_mesaji", "hold_istegi")  # summed over the follows
PI_FORMATS = (1, 2)  # bicim_surumu of insan_tespiti's record that this script knows
PI_SIZE = (1920, 1080)  # [px] of its boxes, when the header does not tell (format 1)
EDGE_PX = 2.0  # [px] a box this near the border of the picture is cut by it
SAME_VECTOR = 2e-6  # two unit vectors whose parts differ less are the same one (the Pi writes 6 decimals)
MATCHES_MIN = 20  # fewer equal vectors do not tell the clocks' difference
MATCH_SPREAD_S = 0.05  # [s] nearly all matches must agree on the difference this well (the sending itself takes ~20 ms)
NOT_MEASURABLE = (
    "Gerçek uçuşta ölçülemeyenler: insanın gerçek yeri bilinmediği için IoU, yanlış alarm, görünen kısım ve kestirimin "
    "hatası yok. 'Kestirim' yazan satırlar takip modunun kendi hesabıdır."
)


@dataclass
class Flight:
    """One ULog, read. events and param as ozet.Trial has them: ozet's functions for the ULog take either."""

    path: Path
    topics: dict[str, pd.DataFrame]  # topic -> DataFrame, time column "t" [s since the Pixhawk was switched on]
    events: list[dk.Event]
    messages: list[tuple[float, str]]  # PX4's own messages
    parameters: dict[str, float]
    start: float
    end: float
    gaps: list[tuple[float, float]]  # (start, length) [s] the logger could not write (a slow SD card)
    hardware: str
    warnings: list[str] = field(default_factory=list)

    def param(self, key: str, default: float) -> float:
        return float(self.parameters.get(key, default))

    @property
    def follows(self) -> list[tuple[float, float]]:
        """(start, end) [s] of every stretch in AUTO FOLLOW."""
        modes = [e for e in self.events if e.olay.startswith("mod: ")]
        ends = [e.t_sim for e in modes[1:]] + [self.end]
        return [(e.t_sim, end) for e, end in zip(modes, ends, strict=True) if e.olay == f"mod: {FOLLOW}"]


@dataclass
class PiRecord:
    """One detection record of insan_tespiti, read."""

    path: Path
    header: dict[str, Any]
    frames: pd.DataFrame  # one row per frame; t [s] on the Pi's clock
    warnings: list[str] = field(default_factory=list)


# --- reading --------------------------------------------------------------------------------------------------------


def read_flight(path: Path) -> Flight:
    """Reads the ULog. FileNotFoundError or ValueError with what is wrong with it."""
    from pyulog import ULog

    if not path.is_file():
        raise FileNotFoundError(f"{path} yok")
    try:
        log = ULog(str(path), TOPICS)
        events = dk.ulog_events(path)
        parameters = {**log.initial_parameters, **dk.ulog_parameters(path)[0]}
    except Exception as error:  # noqa: BLE001 - pyulog raises whatever the broken bytes lead it to
        raise ValueError(
            f"{path.name} okunamadı: boş, bozuk ya da ULog değil ({type(error).__name__}: {error})"
        ) from None
    topics = {}
    for data in log.data_list:
        if data.multi_id == 0:
            frame = pd.DataFrame(dict(data.data.items()))
            frame["t"] = frame["timestamp"] * 1e-6
            topics[data.name] = frame
    if "vehicle_local_position" not in topics or "vehicle_status" not in topics:
        raise ValueError(f"{path.name}: dronun konumu ya da uçuş modu günlükte yok (kayıt hemen kesilmiş)")
    return Flight(
        path, topics, events,
        messages=[(m.timestamp * 1e-6, m.message.strip()) for m in log.logged_messages],
        parameters=parameters,
        start=log.start_timestamp * 1e-6,
        end=log.last_timestamp * 1e-6,
        gaps=[(d.timestamp * 1e-6, d.duration * 1e-3) for d in log.dropouts],
        hardware=str(log.msg_info_dict.get("ver_hw", "?")),
    )  # fmt: skip


def read_pi(path: Path) -> PiRecord:
    """Reads insan_tespiti's JSON Lines record. A last line cut short (the power went) is left out without a word, any
    other unreadable line is counted. FileNotFoundError or ValueError with what is wrong with it."""
    if not path.is_file():
        raise FileNotFoundError(f"{path} yok")
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    rows, broken = [], 0
    for i, line in enumerate(lines):
        try:
            row = json.loads(line)
        except ValueError:
            row = None
        if isinstance(row, dict):
            rows.append(row)
        elif i < len(lines) - 1:
            broken += 1
    header = rows[0] if rows and rows[0].get("tur") == "baslik" else None
    if header is None:
        raise ValueError(f"{path.name}: ilk satırda 'baslik' yok; insan_tespiti'nin tespit kaydı (.jsonl) değil")
    if header.get("bicim_surumu") not in PI_FORMATS:
        raise ValueError(
            f"{path.name}: biçim sürümü {header.get('bicim_surumu')}, bu araç {PI_FORMATS[0]} ve {PI_FORMATS[-1]} "
            "sürümlerini okuyor: Pi programı değişmiş, araç güncellenmeli"
        )
    frames = pd.DataFrame([frame_row(row) for row in rows if row.get("tur") == "kare"], columns=FRAME_COLUMNS)
    if len(frames) < 2:
        raise ValueError(f"{path.name}: işlenmiş kare yok")
    warnings = [f"Pi kaydında {broken} satır okunamadı"] if broken else []
    if rows[-1].get("tur") != "bitis":
        warnings.append("Pi kaydı yarıda kesilmiş (bitiş satırı yok): güç kesilmiş ya da program kapanmış olabilir")
    return PiRecord(path, header, frames.sort_values("t", kind="stable").reset_index(drop=True), warnings)


FRAME_COLUMNS = ["t", "people", "confidence", "x1", "y1", "x2", "y2", "x", "y", "z", "model_ms", "delay_ms"]


def frame_row(row: dict[str, Any]) -> dict[str, Any]:
    """A "kare" line as one row: the chosen person's box (format 1 has no choice: the surest one, the rule of format 2)
    and direction."""
    people, chosen = row.get("insanlar") or [], row.get("secilen")
    out: dict[str, Any] = {"t": row["sensor_ts_ns"] * 1e-9, "people": len(people)}
    out["model_ms"] = (row.get("sureler_ms") or {}).get("cikarim")
    out["delay_ms"] = row.get("sensorden_frd_ms")
    if people:
        person = people[chosen["sira"]] if chosen else max(people, key=lambda p: p["conf"])
        out["confidence"] = person["conf"]
        out |= {k: person[k] for k in ("x1", "y1", "x2", "y2")}
    if chosen:
        out["x"], out["y"], out["z"] = chosen["govde"]
    return out


# --- the flight -----------------------------------------------------------------------------------------------------


def flight_metrics(flight: Flight) -> dict[str, Any]:
    """The flight as a whole: how long in the air, how high, how far, how fast, battery, GPS, holes of the log."""
    lp = flight.topics["vehicle_local_position"]
    t = lp.t.to_numpy()
    air = np.zeros(len(t), dtype=bool)
    land = flight.topics.get("vehicle_land_detected")
    if land is not None:
        flying = ~land.landed.astype(bool).to_numpy()
        i = np.searchsorted(land.t.to_numpy(), t, side="right") - 1
        air = (i >= 0) & flying[np.maximum(i, 0)]
    stays = stretches(air, t)
    up = lp[air]
    # the last sample on the ground; a log that begins in the air: PX4's own origin, about where it was switched on
    first = int(np.argmax(air))
    ground = lp.iloc[first - 1] if first > 0 else {"x": 0.0, "y": 0.0, "z": 0.0}
    speed = np.hypot(up.vx, up.vy)
    out: dict[str, Any] = {
        "baslangic": start_time(flight),
        "gunluk_s": flight.end - flight.start,
        "havada_s": float(sum(s for _, s in stays)),
        "ucus_sayisi": len(stays),
        "en_yuksek_m": float(ground["z"] - up.z.min()) if len(up) else None,
        "en_uzak_m": float(np.hypot(up.x - ground["x"], up.y - ground["y"]).max()) if len(up) else None,
        "dron_hizi_ortanca_m_s": q(speed, 50),
        "dron_hizi_en_cok_m_s": float(speed.max()) if len(up) else None,
        "gunluk_boslugu": len(flight.gaps),
        "gunluk_boslugu_s": float(sum(s for _, s in flight.gaps)),
    }
    battery = flight.topics.get("battery_status")
    if battery is not None and len(battery):
        volts = battery["voltage_v"] if "voltage_v" in battery else battery["voltage_filtered_v"]
        out["batarya_ilk_yuzde"] = float(100 * battery.remaining.iloc[0])
        out["batarya_son_yuzde"] = float(100 * battery.remaining.iloc[-1])
        out["batarya_en_dusuk_v"] = float(volts[volts > 1.0].min()) if (volts > 1.0).any() else None
    gps = flight.topics.get("vehicle_gps_position")
    if gps is not None and len(gps):
        out["uydu_en_az"] = int(gps.satellites_used.min())
        out["gps_3d_yuzde"] = pct((gps.fix_type >= 3).to_numpy())
    return out


def start_time(flight: Flight) -> str | None:
    """The time of day the log began, from the GPS (local time of this computer), None without a GPS time."""
    gps = flight.topics.get("vehicle_gps_position")
    if gps is None or "time_utc_usec" not in gps or not (gps.time_utc_usec > 0).any():
        return None
    row = gps[gps.time_utc_usec > 0].iloc[0]
    utc = float(row.time_utc_usec) * 1e-6 - (float(row.t) - flight.start)
    return datetime.datetime.fromtimestamp(utc).astimezone().isoformat(timespec="seconds")


def change_reason(flight: Flight, t: float, before: str) -> str:
    """Who changed the flight mode at t [s] (the mode before it: before): PX4's failsafe, the pilot (sticks, the mode
    switch), a ground station, the follow mode itself. Of several requests just before the change the nearest counts."""
    status = flight.topics["vehicle_status"]
    now = status.iloc[max(int(np.searchsorted(status.t.to_numpy(), t + 1e-4, side="right")) - 1, 0)]
    last = status.iloc[max(int(np.searchsorted(status.t.to_numpy(), t - 1e-4)) - 1, 0)]
    if now.get("failsafe", 0) and now.nav_state != now.get("nav_state_user_intention", -1):
        return failsafe_cause(flight, t)

    requests = [(at, "kumanda: pilot stickleri oynattı") for at, text in flight.messages if STICKS_TEXT in text]
    asked = flight.topics.get("action_request")
    if asked is not None:
        requests += [(at, "kumanda: mod anahtarı") for at in asked.t[asked.action == SWITCH_MODE]]
    own = f"sistem {int(flight.param('MAV_SYS_ID', 1))},"
    for e in flight.events:
        command = e.olay.removeprefix("komut: ").split(" ")[0]
        if e.olay.startswith("komut: ") and command in MODE_COMMANDS:
            if not e.not_.startswith(own):
                requests.append((e.t_sim, f"yer istasyonu ({e.not_.split(',')[0]})"))
            elif command == SET_NAV_STATE and before == FOLLOW:
                requests.append((e.t_sim, follow_request(flight, t)))
            elif command == "DO_SET_MODE":
                requests.append((e.t_sim, "PX4'ün komut satırı"))
    near = [(abs(t - at), why) for at, why in requests if t - REASON_S <= at <= t + 0.2]
    if near:
        return min(near)[1]
    if last.get("failsafe", 0) and now.nav_state == now.get("nav_state_user_intention", -1):
        if (
            now.nav_state_user_intention != last.nav_state_user_intention
        ):  # no message: Commander tells it only outside one
            return "kumanda: pilot stickleri oynattı"
        return "PX4 failsafe bitti, seçili moda döndü"
    return "PX4 kendisi (dışarıdan istek yok)"


def failsafe_cause(flight: Flight, t: float) -> str:
    """Which of PX4's failsafe flags rose last before the failsafe changed the mode at t [s]: up to COM_FAIL_ACT_T
    earlier, for PX4 may wait in Hold first. Without such a flag: what its health check said."""
    flags = flight.topics.get("failsafe_flags")
    risen = []
    for name, text in FAILSAFES.items():
        if flags is not None and name in flags:
            up = np.flatnonzero(np.diff(flags[name].astype(int)) > 0) + 1
            risen += [(at, text) for at in flags.t.to_numpy()[up]]
    risen = [x for x in risen if t - flight.param("COM_FAIL_ACT_T", 5.0) - REASON_S <= x[0] <= t + 0.2]
    if risen:
        return f"PX4 failsafe: {max(risen)[1]}"
    said = [text for at, text in flight.messages if t - REASON_S <= at <= t + 0.2 and HEALTH_TEXT in text]
    return "PX4 failsafe" + (f": {said[-1].split(chr(9))[0].split('] ')[-1]}" if said else "")


def follow_request(flight: Flight, t: float) -> str:
    """What the follow mode asked for when it ended at t [s] (its mode_request; older logs do not have it)."""
    af = flight.topics.get("auto_follow_status")
    if af is not None and "mode_request" in af:
        wanted = af[(af.t >= t - REASON_S) & (af.t <= t + 0.2) & (af.mode_request > 0)]
        if len(wanted):
            return f"takip modu istedi: {REQUESTS.get(int(wanted.mode_request.iloc[-1]), '?')}"
    return "takip modu istedi"


def mode_changes(flight: Flight) -> list[dict[str, Any]]:
    """Every flight mode of the log with its start, length and who chose it."""
    modes = [(e.t_sim, e.olay.removeprefix("mod: ")) for e in flight.events if e.olay.startswith("mod: ")]
    ends = [t for t, _ in modes[1:]] + [flight.end]
    return [
        {
            "t_s": round(t, 2),
            "mod": name,
            "sure_s": round(end - t, 2),
            "neden": "günlüğün başında" if i == 0 else change_reason(flight, t, modes[i - 1][1]),
        }
        for i, ((t, name), end) in enumerate(zip(modes, ends, strict=True))
    ]


# --- the follow mode ------------------------------------------------------------------------------------------------


def follow_metrics(flight: Flight, af: pd.DataFrame, a: float, b: float) -> dict[str, Any]:
    """AUTO FOLLOW in [a, b]: what ozet.py measures from the ULog alone (by its own function), the estimates that stand
    for its ground truth, and why samples were refused and the person was lost."""
    s = af[(af.t >= a) & (af.t <= b)]
    if len(s) < 2:
        return {}
    blind = s.assign(uzaklik_kestirim_hatasi_m=math.nan, kestirim_hatasi_m=math.nan)
    out = {k: v for k, v in ozet.ulog_metrics(flight, blind, a, b).items() if k not in NEEDS_TRUTH}
    out = {"sure_s": float(s.t.iloc[-1] - s.t.iloc[0])} | out | estimates(flight, s)
    first, last = s.iloc[0], s.iloc[-1]
    refused = {
        CHECKS[n]: int(last[f"reject_{k}_count"] - first[f"reject_{k}_count"]) for n, k in REJECT_COUNTERS.items()
    }
    out["reddedilen_mesaj"] = {k: v for k, v in refused.items() if v}
    states, t = s.state.to_numpy(), s.t.to_numpy()
    losses: dict[str, int] = {}
    for start, _ in stretches(states == WAITING, t):
        why = CHECKS.get(int(s.check_result.to_numpy()[np.searchsorted(t, start)]), "?")
        losses[why] = losses.get(why, 0) + 1
    out["kayip_nedenleri"] = losses
    return out


def estimates(flight: Flight, s: pd.DataFrame) -> dict[str, Any]:
    """What the follow mode itself worked out while it tracked (rows s of follow_speeds): the distance and the direction
    of the person from the nose. Not the person's speed (target_vel_ned): in sim trials that lost the person often its
    median was 5-8 m/s while they walked at 1.4 (spec m17, sonuc.md)."""
    track = s[s.mode_active.astype(bool) & (s.state == TRACKING)]
    error = track.range_est - track.range_desired
    new = track.drop_duplicates("los_timestamp")
    lp = flight.topics["vehicle_local_position"]
    heading = np.interp(new.t, lp.t, np.unwrap(lp.heading))
    bearing = np.degrees(np.arctan2(new["los_ned[1]"], new["los_ned[0]"]) - heading)
    bearing = np.abs((bearing + 180.0) % 360.0 - 180.0)
    return {
        "uzaklik_ortanca_m_kestirim": q(track.range_est, 50),
        "uzaklik_p5_m_kestirim": q(track.range_est, 5),
        "uzaklik_p95_m_kestirim": q(track.range_est, 95),
        "istenen_uzaklik_ortanca_m_kestirim": q(track.range_desired, 50),
        "uzaklik_hatasi_ortanca_m_kestirim": q(error, 50),
        "uzaklik_hatasi_mutlak_p95_m_kestirim": q(np.abs(error), 95),
        "yon_hatasi_mutlak_ortalama_derece_kestirim": float(np.nanmean(bearing)) if len(new) else math.nan,
        "yon_hatasi_mutlak_p95_derece_kestirim": q(bearing, 95),
    }


def all_follows(flight: Flight, af: pd.DataFrame, parts: list[dict[str, Any]]) -> dict[str, Any]:
    """The follows together: percentiles over all their rows, counts and lengths added up (between two follows the
    counters run on, so they are not taken from the first and the last row)."""
    t = af.t.to_numpy()
    inside = af[np.any([(t >= a) & (t <= b) for a, b in flight.follows], axis=0)]
    out = follow_metrics(flight, inside, -math.inf, math.inf)
    out["sure_s"] = float(sum(p["sure_s"] for p in parts))
    out["en_uzun_kayip_bekle_s"] = max(p["en_uzun_kayip_bekle_s"] for p in parts)
    for key in COUNTS:
        out[key] = sum(p[key] for p in parts)
    for key in ("reddedilen_mesaj", "kayip_nedenleri"):
        total: dict[str, int] = {}
        for p in parts:
            for why, n in p[key].items():
                total[why] = total.get(why, 0) + n
        out[key] = dict(sorted(total.items(), key=lambda kv: -kv[1]))
    return out


# --- the Pi ---------------------------------------------------------------------------------------------------------


def clock_offset(frames: pd.DataFrame, af: pd.DataFrame | None) -> dict[str, Any] | None:
    """The Pixhawk's clock minus the Pi's [s], from the directions that are in both records: a sample reached the
    Pixhawk at los_timestamp, los_age after its frame. Only vectors that fit one frame count (a person who stands still
    gives the same one again and again). None if too few fit or they do not agree."""
    if af is None:
        return None
    sent = af[(af.los_timestamp > 0) & af.los_target.astype(bool)].drop_duplicates("los_timestamp")
    vectors = sent[["los_frd[0]", "los_frd[1]", "los_frd[2]"]].to_numpy(dtype=float)
    at = sent.los_timestamp.to_numpy(dtype=float) * 1e-6 - sent.los_age.to_numpy(dtype=float) * 1e-3
    seen = frames.dropna(subset=["x"]).sort_values("x")
    pi, t = seen[["x", "y", "z"]].to_numpy(dtype=float), seen.t.to_numpy()
    low = np.searchsorted(pi[:, 0], vectors[:, 0] - SAME_VECTOR)
    high = np.searchsorted(pi[:, 0], vectors[:, 0] + SAME_VECTOR)
    differences = []
    for i, vector in enumerate(vectors):
        same = (
            np.flatnonzero(np.abs(pi[low[i] : high[i]] - vector).max(axis=1) < SAME_VECTOR) if high[i] > low[i] else []
        )
        if len(same) == 1:
            differences.append(at[i] - t[low[i] + same[0]])
    if len(differences) < MATCHES_MIN:
        return None
    middle = float(np.median(differences))
    agree = float(np.mean(np.abs(np.array(differences) - middle) < MATCH_SPREAD_S))
    if agree < 0.9:
        return None
    return {"fark_s": middle, "eslesen": len(differences), "mesaj": len(vectors), "uyusan_yuzde": 100.0 * agree}


def pi_metrics(frames: pd.DataFrame, size: tuple[int, int]) -> dict[str, Any]:
    """The Pi's detection over these frames. "Found" is a frame with a person in it: nobody knows here whether the
    person was in the picture, so it is not ozet.json's yakalama_yuzde."""
    if len(frames) < 2:
        return {}
    t = frames.t.to_numpy()
    steps = np.diff(t)
    period = float(np.median(steps))
    found = frames.people.to_numpy() > 0
    seen = frames[found]
    height = seen.y2 - seen.y1
    edge = np.minimum.reduce([seen.x1, seen.y1, size[0] - seen.x2, size[1] - seen.y2])
    missing = [length for _, length in stretches(~found, t) if length >= ozet.LOSS_MIN_S]
    return {
        "sure_s": float(t[-1] - t[0]),
        "kare": len(frames),
        "kare_hizi_hz": (len(frames) - 1) / float(t[-1] - t[0]),
        "atlanan_kare": int(np.sum(np.round(steps[steps > 1.5 * period] / period) - 1)),
        "en_uzun_kare_araligi_s": float(steps.max()),
        "kisi_bulunan_kare_yuzde": pct(found),
        "birden_cok_kisi_yuzde": pct(frames.people.to_numpy() > 1),
        "bulunamama_sayisi": len(missing),
        "en_uzun_bulunamama_s": max(missing, default=0.0),
        "guven_ortanca": q(seen.confidence, 50),
        "guven_p5": q(seen.confidence, 5),
        "kutu_yuksekligi_ortanca_px": q(height, 50),
        "kutu_yuksekligi_p5_px": q(height, 5),
        "kutu_kenarda_yuzde": pct(edge <= EDGE_PX),
        "model_ms_ortanca": q(frames.model_ms, 50),
        "model_ms_p95": q(frames.model_ms, 95),
        "gecikme_ortanca_ms": q(frames.delay_ms, 50),
        "gecikme_p95_ms": q(frames.delay_ms, 95),
    }


def pi_summary(flight: Flight, record: PiRecord) -> dict[str, Any]:
    """The Pi's side: its program and model, the whole record, and every follow if the clocks can be matched."""
    h = record.header
    size = tuple((h.get("donusum") or {}).get("ana_boyut") or PI_SIZE)
    clock = clock_offset(record.frames, flight.topics.get("auto_follow_status"))
    out: dict[str, Any] = {
        "dosya": record.path.name,
        "baslangic": h.get("baslangic_duvar_saati"),
        "model": (h.get("model") or {}).get("ad"),
        "vision_commit": h.get("vision_commit"),
        "saat": clock,
        "kayit": pi_metrics(record.frames, size),
        "takipler": [],
    }
    if clock:
        t = record.frames.t + clock["fark_s"]
        out["takipler"] = [pi_metrics(record.frames[(t >= a) & (t <= b)], size) for a, b in flight.follows]
    return out


# --- the summary ----------------------------------------------------------------------------------------------------


def summarize(flight: Flight, record: PiRecord | None = None) -> dict[str, Any]:
    """Every number of the flight (what <log>_ozet.json holds)."""
    af = ozet.follow_speeds(flight.topics)
    changes = mode_changes(flight)
    parts = [follow_metrics(flight, af, a, b) for a, b in flight.follows] if af is not None else []
    out: dict[str, Any] = {
        "gunluk": flight.path.name,
        "donanim": flight.hardware,
        "ucus": flight_metrics(flight),
        "modlar": changes,
        "parametreler": {k: v for k, v in sorted(flight.parameters.items()) if k.startswith("AF_")},
        "takipler": [
            {"basi_s": round(a, 2), "sonu_s": round(b, 2), "cikis": exit_reason(changes, b), "olcum": part}
            for (a, b), part in zip(flight.follows, parts or [{}] * len(flight.follows), strict=True)
        ],
        "takip": all_follows(flight, af, parts) if parts and all(parts) else None,
        "pi": pi_summary(flight, record) if record else None,
        "uyarilar": flight.warnings + (record.warnings if record else []),
    }
    if flight.gaps:
        out["uyarilar"].append(
            f"Pixhawk günlüğünde {len(flight.gaps)} boşluk var ({fmt(out['ucus']['gunluk_boslugu_s'])} sn): SD kart "
            "yetişememiş, o anlar ölçülmedi"
        )
    if flight.follows and af is None:
        out["uyarilar"].append("Takip modu uçmuş ama auto_follow_status günlükte yok: takip ölçülemedi")
    if out["pi"] and flight.follows and not out["pi"]["saat"]:
        out["uyarilar"].append(
            "Pi'nin saati Pixhawk'ınkiyle eşlenemedi (iki kayıtta yeterince ortak yön yok): Pi'nin sayıları bütün "
            "kaydın, yerdeki dakikalar da içinde. İki dosya aynı uçuşun mu, denetle"
        )
    return ozet.clean(out)


def exit_reason(changes: list[dict[str, Any]], end: float) -> str:
    """How a follow that ended at end [s] ended: the next mode and who chose it."""
    after = next((c for c in changes if abs(c["t_s"] - end) < 0.02), None)
    return f"{after['mod']} · {after['neden']}" if after else "günlük bitti"


def clock_text(iso: str | None) -> str | None:
    """2026-12-29T14:00:00.000+03:00 -> 29.12.2026 14:00:00"""
    try:
        return datetime.datetime.fromisoformat(iso).strftime("%d.%m.%Y %H:%M:%S") if iso else None
    except ValueError:
        return iso


FLIGHT_ROWS = [  # (key, label, unit, decimals)
    ("havada_s", "Havada", " sn", 0),
    ("en_yuksek_m", "En yüksek (Takeoff yerinden)", " m", 1),
    ("en_uzak_m", "En uzak (Takeoff yerinden, yatay)", " m", 1),
    ("dron_hizi_ortanca_m_s", "Dron hızı, medyan", " m/s", 2),
    ("dron_hizi_en_cok_m_s", "Dron hızı, en çok", " m/s", 2),
    ("batarya_ilk_yuzde", "Battery, başta", " %", 0),
    ("batarya_son_yuzde", "Battery, sonda", " %", 0),
    ("batarya_en_dusuk_v", "Battery, en düşük gerilim", " V", 1),
    ("uydu_en_az", "GPS uydusu, en az", "", 0),
]
ESTIMATE_ROWS = [
    ("sure_s", "Süre", " sn", 1),
    ("uzaklik_ortanca_m_kestirim", "Dron–insan uzaklığı (kestirim), medyan", " m", 1),
    ("uzaklik_p5_m_kestirim", "  %5", " m", 1),
    ("uzaklik_p95_m_kestirim", "  %95 sınırı", " m", 1),
    ("istenen_uzaklik_ortanca_m_kestirim", "İstenen uzaklık, medyan", " m", 1),
    ("uzaklik_hatasi_mutlak_p95_m_kestirim", "Mutlak uzaklık hatası (kestirim), %95 sınırı", " m", 1),
    ("yon_hatasi_mutlak_ortalama_derece_kestirim", "Burna göre yön hatası (kestirim), |ortalama|", "°", 1),
    ("yon_hatasi_mutlak_p95_derece_kestirim", "Burna göre mutlak yön hatası (kestirim), %95 sınırı", "°", 1),
]
FOLLOW_ROWS = ESTIMATE_ROWS + [
    (key, label.replace(" (rota içinde)", ""), unit, nd)
    for key, label, unit, nd in ozet.PX4_ROWS
    if key not in NEEDS_TRUTH
]
PI_ROWS = [
    ("sure_s", "Süre", " sn", 1),
    ("kisi_bulunan_kare_yuzde", "İnsan bulunan kareler", " %", 1),
    ("bulunamama_sayisi", f"İnsanın bulunamadığı aralık (≥ {ozet.LOSS_MIN_S:g} sn)".replace(".", ","), "", 0),
    ("en_uzun_bulunamama_s", "  en uzunu", " sn", 1),
    ("birden_cok_kisi_yuzde", "Birden çok insan bulunan kareler", " %", 1),
    ("guven_ortanca", "Confidence, medyan", "", 2),
    ("guven_p5", "  %5", "", 2),
    ("kutu_yuksekligi_ortanca_px", "Kutu yüksekliği, medyan", " px", 0),
    ("kutu_yuksekligi_p5_px", "  %5", " px", 0),
    ("kutu_kenarda_yuzde", "Kutu görüntünün kenarına değiyor", " %", 1),
    ("kare_hizi_hz", "Kare hızı", " kare/sn", 1),
    ("atlanan_kare", "Atlanan kare", "", 0),
    ("model_ms_ortanca", "Modelin süresi, medyan", " ms", 1),
    ("gecikme_ortanca_ms", "Kareden yöne gecikme, medyan", " ms", 0),
    ("gecikme_p95_ms", "  %95 sınırı", " ms", 0),
]


def table(rows: list[tuple[str, str, str, int]], heads: list[str], parts: list[dict[str, Any]]) -> list[str]:
    """Lines of a table: one row per measurement, one column per part."""
    lines = [" " * 54 + "".join(f"{h:>13}" for h in heads)] if any(heads) else []
    return lines + [
        f"{label:<54}" + "".join(f"{fmt(p.get(key), unit, nd):>13}" for p in parts) for key, label, unit, nd in rows
    ]


def counted(what: dict[str, int]) -> str:
    return ", ".join(f"{why}: {n}" for why, n in what.items()) or "yok"


def text_report(s: dict[str, Any]) -> str:
    """The summary for a person (<log>_ozet.txt)."""
    flight = s["ucus"]
    lines = [
        f"Uçuş özeti: {s['gunluk']}  ({s['donanim']})",
        f"Başlangıç: {clock_text(flight['baslangic']) or 'bilinmiyor (GPS saati yok)'}",
        f"Günlüğün süresi: {fmt(flight['gunluk_s'], ' sn', 0)}",
        "",
        *table(FLIGHT_ROWS, [""], [flight]),
        "",
        "Uçuş modları (Pixhawk'ın açılışından beri sn):",
        *(f"  {fmt(c['t_s']):>8}  {c['mod']:<14}{fmt(c['sure_s'], ' sn'):>10}   {c['neden']}" for c in s["modlar"]),
        "",
    ]
    follows = s["takipler"]
    heads = ["Bütün takip"] + [f"{i}. takip" for i in range(1, len(follows) + 1)] if len(follows) > 1 else ["Takip"]
    if not follows:
        lines.append("Takip: bu günlükte AUTO FOLLOW hiç açılmamış.")
    else:
        lines.append("Takip:")
        lines += [
            f"  {i}. takip  {fmt(f['basi_s'])}–{fmt(f['sonu_s'])} sn, çıkış: {f['cikis']}"
            for i, f in enumerate(follows, 1)
        ]
    if s["takip"]:
        parts = [s["takip"]] + ([f["olcum"] for f in follows] if len(follows) > 1 else [])
        lines += ["", *table(FOLLOW_ROWS, heads, parts), ""]
        lines.append(f"İnsan neden kaybedildi (KAYIP_BEKLE): {counted(s['takip']['kayip_nedenleri'])}")
        lines.append(f"Reddedilen mesajlar: {counted(s['takip']['reddedilen_mesaj'])}")
    pi = s["pi"]
    if pi:
        began = clock_text(pi["baslangic"]) or "?"
        lines += ["", f"Pi'nin tespit kaydı: {pi['dosya']}  (model {pi['model'] or '?'})"]
        lines.append(f"  Başlangıç: {began} (Pi'nin saati; pili yok, yanlış olabilir)")
        if pi["saat"]:
            clock = pi["saat"]
            shift = fmt(clock["fark_s"], " sn", 3)
            lines.append(f"  İki saat eşlendi: {clock['eslesen']} ortak yön, Pixhawk − Pi = {shift}")
        columns = pi["takipler"] if pi["saat"] else []
        names = ["Bütün kayıt"] + [f"{i}. takip" for i in range(1, len(columns) + 1)]
        lines += ["", *table(PI_ROWS, names, [pi["kayit"], *columns])]
    lines += ["", NOT_MEASURABLE]
    lines += [f"Uyarı: {w}" for w in s["uyarilar"]]
    return "\n".join(lines) + "\n"


def write_summary(s: dict[str, Any], log: Path) -> list[Path]:
    """Writes <log>_ozet.txt and <log>_ozet.json beside the ULog."""
    text, data = log.with_name(f"{log.stem}_ozet.txt"), log.with_name(f"{log.stem}_ozet.json")
    text.write_text(text_report(s), encoding="utf-8")
    data.write_text(json.dumps(s, ensure_ascii=False, indent=1), encoding="utf-8")
    return [text, data]


def main(say: Callable[..., None] = print) -> int:
    """ucus_ozeti <log.ulg> [<oturum>.jsonl]: 0 when the summary is shown, 1 if a file cannot be read."""
    parser = argparse.ArgumentParser(
        prog="ucus_ozeti", description="Gerçek uçuşun özeti: <günlük>_ozet.txt ve <günlük>_ozet.json, günlüğün yanına"
    )
    parser.add_argument("gunluk", type=Path, help="Pixhawk'ın SD kartındaki günlük (.ulg)")
    parser.add_argument("pi", type=Path, nargs="?", help="Pi'deki insan_tespiti'nin tespit kaydı (oturum_....jsonl)")
    arguments = parser.parse_args()
    try:
        s = summarize(read_flight(arguments.gunluk), read_pi(arguments.pi) if arguments.pi else None)
    except (FileNotFoundError, ValueError) as error:
        say(f"HATA: {error}")
        return 1
    say(text_report(s), end="")
    try:
        written = write_summary(s, arguments.gunluk.resolve())
    except OSError as error:
        say(f"\nUYARI: özet dosyaya yazılamadı ({error}); günlüğü yazılabilir bir klasöre kopyala")
        return 0
    say(f"\nYazıldı: {written[0]}, {written[1].name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
