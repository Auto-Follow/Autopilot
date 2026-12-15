"""A made-up trial folder whose measurements are known by hand, for the tests of ozet.py and karsilastir.py.

20 s of ground truth at 50 lines a second (t = 0.00 ... 19.98). The route runs from t = 5.00 to 14.98 (500 lines):
section duz until 10, donus after. The person is wholly in the picture except from 8.00 to 8.98 (50 lines: 10 % of
the route, one loss of 1.00 s), always 11 m from the drone, 0.1 rad right of its nose. The drone follows in
Follow Target from t = 4 until it drops to Hold at t = 12 (70 % of the route). FLW_TGT_DST is 11.4 m.
"""

import datetime
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

import deneme_klasoru as dk

RATE = 50
BOX = (1000.0, 500.0, 1100.0, 800.0)  # the true box while the person is in the picture
LOS = (1.0, 0.0, 0.5)  # the true direction (not of length 1: the tests compare angles)
SECTIONS_OF = {  # (until 10, after 10)
    "takip_testi": ("duz", "donus"),
    "model_testi": ("capraz", "gecisler"),
    "kisa_rota": ("ileri", "geri"),  # a route file of one's own: a section ozet does not know, one of takip_testi's
}


def truth(
    lost: tuple[float, float] = (8.0, 9.0),
    distance: float = 11.0,
    speed: float = 2.0,
    route: str = "takip_testi",
    sections: bool = True,
) -> pd.DataFrame:
    """The ground truth of the made-up trial."""
    first, second = SECTIONS_OF[route]
    t = np.round(np.arange(0, 20 * RATE) / RATE, 3)
    on_route = (t >= 5.0) & (t < 15.0)
    visible = np.where((t >= lost[0]) & (t < lost[1]), 0.0, 1.0)
    n = len(t)
    norm = math.hypot(*LOS)
    return pd.DataFrame({
        "t": t, "person_x": 13.0 + 0.1 * t, "person_y": 0.0, "person_z": 0.0, "person_yaw": 0.0,
        "person_speed": speed, "drone_x": 2.0 + 0.1 * t, "drone_y": 0.0, "drone_z": 9.0, "drone_speed": speed,
        "ground_distance": distance, "range": 13.0, "bearing": 0.1, "elevation": -0.6,
        "los_x": LOS[0] / norm, "los_y": LOS[1] / norm, "los_z": LOS[2] / norm,
        "box_u_min": BOX[0], "box_v_min": BOX[1], "box_u_max": BOX[2], "box_v_max": BOX[3], "visible": visible,
        "route": np.where(on_route, route, None),
        "section": np.where(on_route & sections, np.where(t < 10.0, first, second), None),
        # [%] of the route done, as the plugin of the person tells it (floored; none while the person only goes to
        # where the route begins, as with sections=False)
        "progress": np.where(on_route & sections, np.floor((t - 5.0) * 10 + 1e-6).astype(int).astype(str), None),
    }, index=range(n))  # fmt: skip


def make(
    root: Path,
    name: str,
    *,
    minute: int = 0,
    lost: tuple[float, float] = (8.0, 9.0),
    command_before_drop: bool = False,
    max_speed: float = 2.0,
    vision: bool = False,
    old_names: bool = False,
    drop: float | None = 12.0,
    end: float = 20.0,
    begin: float = 0.0,
    follows: bool = True,
    route: str = "takip_testi",
    events: tuple[dk.Event, ...] = (),
    sections: bool = True,
) -> Path:
    """Writes a made-up trial folder into root and returns it. command_before_drop: a ground station asked for the
    mode just before the drop (so the drop was by hand); vision: also algilama.csv, af_los.csv and a video's frames;
    old_names: the card names the blocks as the cards recorded before the renaming of Adım 47 did; drop: when it
    drops to Hold (None: it follows to the end); end: the record stops before this time (a route cut short if < 15);
    begin: the record begins at this time (the route already running if > 5); follows: False if it never enters the
    follow mode; route: "model_testi" has sections ozet.SECTIONS does not know,
    "kisa_rota" one it does not know and one it does (geri, as kayit_ayar_0612's short route);
    events: more events (e.g. mode changes before the route); sections: False if the person only goes to where the
    route begins (the route started again during the record: the route is named, no section is)."""
    name_of = {new: old for old, new in dk.OLD_BLOCK_NAMES.items()} if old_names else {}
    folder = dk.new_folder(root, name, datetime.datetime(2026, 11, 24, 3, minute, 0))
    rows = truth(lost, route=route, sections=sections)
    rows[(rows.t >= begin) & (rows.t < end)].to_csv(folder / dk.TRUTH, index=False)
    card = {
        "deneme": {"ad": name, "amac": "test"},
        "bloklar": {
            "yon_kaynagi": {"ad": name_of.get("sim_yon_paylas", "sim_yon_paylas")},
            "konum_kaynagi": {"ad": name_of.get("sim_konum_paylas", "sim_konum_paylas")},
            "takipci": {
                "ad": "Follow Target",
                "px4_parametreleri": {"FLW_TGT_DST": 11.4, "FLW_TGT_MAX_VEL": max_speed},
                "varsayilandan_farkli": {"FLW_TGT_MAX_VEL": max_speed} if max_speed != 2.0 else None,
            },
        },
        "yazilim": {"autopilot": {"commit": "abc"}},
        "sim": {"rota": route, "insan_boyu_m": 1.72, "kamera": {"genislik": 2304, "yukseklik": 1296}},
    }
    dk.write_card(folder, card)
    more = [dk.Event(4.0, "ulog", "mod: Follow Target")] if follows else []
    if follows and drop is not None:
        more.append(dk.Event(drop, "ulog", "mod: Hold"))
    if command_before_drop:
        more.append(dk.Event(drop - 0.5, "ulog", "komut: DO_SET_MODE 1 4 3", "sistem 255, bileşen 190"))
    dk.add_events(folder, [*events, *more])
    if vision:
        write_vision(folder, lost)
    return folder


def write_vision(folder: Path, lost: tuple[float, float]) -> None:
    """algilama.csv and af_los.csv of a perfect chain, 30 frames a second over the route, with one false alarm while
    the person is out of the picture; kamera_kareler.csv from t = 4 with three copies."""
    t = np.round(5.0 + np.arange(0, 10 * 30) / 30, 4)
    seen = ~((t >= lost[0]) & (t < lost[1]))
    false_alarm = np.zeros(len(t), dtype=bool)
    false_alarm[np.flatnonzero(~seen)[0]] = True
    box = np.where(seen[:, None], np.array(BOX), np.nan)
    rows = pd.DataFrame({column: np.nan for column in dk.DETECTION_COLUMNS}, index=range(len(t)))
    rows["kare_no"], rows["t_kare"], rows["model_ms"], rows["atlanan"] = range(len(t)), t, 55.0, 0
    rows["kutu_sayisi"] = (seen | false_alarm).astype(int)
    rows[["u_min", "v_min", "u_max", "v_max"]] = box
    rows["hata"] = None
    rows.to_csv(folder / dk.DETECTIONS, index=False)
    norm = math.hypot(*LOS)
    los = pd.DataFrame({column: np.nan for column in dk.LOS_COLUMNS}, index=range(len(t)))
    los["seq"], los["t_kare"], los["t_gonderim"] = range(len(t)), t, t + 0.04
    los["los_x"], los["los_y"], los["los_z"] = LOS[0] / norm, LOS[1] / norm, LOS[2] / norm
    los["yas_ms"], los["hedef"], los["gonderildi"] = 40.0, seen.astype(int), 1
    los["karar"] = np.where(seen, "gonder", "yok")
    los["kare_no"] = range(len(t))
    los.to_csv(folder / dk.LOS, index=False)
    frames = np.round(4.0 + np.arange(0, 12 * 30) / 30, 4)
    copies = np.zeros(len(frames), dtype=int)
    copies[[100, 101, 200]] = 1
    pd.DataFrame({"kare_no": range(len(frames)), "t_sim": frames, "t_duvar": frames + 1e9, "kopya": copies}).to_csv(
        folder / dk.FRAMES, index=False
    )


WALK_S = 14.0  # [s] of the walk of `flight`: the real record ft_hizli (27.11.2026) has 14.7 s of it


def read_rows(folder: Path) -> pd.DataFrame:
    """The ground truth of a made-up trial, to be changed and written again."""
    return pd.read_csv(folder / dk.TRUTH, dtype={"route": object, "section": object, "progress": object})


def flight(root: Path, name: str, *, minute: int = 0, walk: float = 0.0, lost: float = 6.0) -> Path:
    """A trial of a 20 s route (duz, donus, 10 s each) followed all along, the person out of the picture for `lost`
    seconds from 12 s after the beginning of the route on. walk: the person first goes to where the route begins for
    this long (the route named, no section, no percent: gercek_degerler.py), the flight on the route is the same."""
    folder = make(root, name, minute=minute, drop=None)
    t = np.round(np.arange(0, int((30 + walk) * RATE)) / RATE, 3)
    rows = pd.concat([read_rows(folder).head(1)] * len(t), ignore_index=True)
    start = 5.0 + walk
    on = (t >= start) & (t < start + 20)
    rows["t"] = t
    rows["route"] = np.where((t >= 5.0) & (t < start + 20), "takip_testi", None)
    rows["section"] = np.where(on, np.where(t < start + 10, "duz", "donus"), None)
    rows["progress"] = np.where(on, np.floor((t - start) * 5 + 1e-6).astype(int).astype(str), None)
    rows["visible"] = np.where((t >= start + 12) & (t < start + 12 + lost), 0.0, 1.0)
    rows.to_csv(folder / dk.TRUTH, index=False)
    return folder


def restart_route(folder: Path, at: float, walk: float, percent: int) -> None:
    """Starts the route of a made-up trial (make) again during its record: at `at` a section or the route is started;
    for `walk` seconds the person goes to where it begins (InsanHareket::BeginRoute's approach: the route named, no
    section, no percent; 0: the person is there already, and the plugin tells no approach); then the route runs on
    from `percent`, 10 % a second as before."""
    rows = read_rows(folder)
    on, t = rows.route.notna(), rows.t
    rows.loc[on & (t >= at) & (t < at + walk), ["section", "progress"]] = None
    again = on & (t >= at + walk)
    if again.any():
        done = percent + np.floor((t[again] - float(t[again].min())) * 10 + 1e-6)
        rows.loc[again, "progress"] = np.minimum(done, 99).astype(int).astype(str)
    rows.to_csv(folder / dk.TRUTH, index=False)


def two_runs(root: Path, name: str, drop: float | None, measured: int, **options: Any) -> Path:
    """A made-up trial whose route (5 to 15 s) was started twice: the whole run is measured, the loss is at `drop`.
    measured 2: 2 s of the first run, then the whole one; 1: the whole one, then 2 s more of it."""
    folder = make(root, name, drop=drop, **options)
    if measured == 2:
        restart_route(folder, at=7.0, walk=0.0, percent=0)
    else:
        rows = read_rows(folder)
        again = rows.t.between(16.0, 17.999)
        rows.loc[again, ["route", "section", "progress"]] = ["takip_testi", "duz", "0"]
        rows.to_csv(folder / dk.TRUTH, index=False)
    return folder


def own_route(folder: Path, first_section: float | None = None) -> None:
    """Makes the route of a made-up trial a route file of one's own, written as the plugin tells it: named
    "benim_rotam"; its lines before its first "bolum" line in no section (the plugin says "-", gercek_degerler writes
    it empty) but with their percent. first_section: when the first "bolum" line (duz) begins (None: the file has no
    "bolum" line)."""
    rows = read_rows(folder)
    on = rows.route.notna()
    rows.loc[on, "route"] = "benim_rotam"
    rows.loc[on if first_section is None else on & (rows.t < first_section), "section"] = None
    rows.to_csv(folder / dk.TRUTH, index=False)
