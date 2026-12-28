#!/usr/bin/env python3
"""Puts two (or three) trials side by side: one table with Turkish headings, the sections one by one, plots on one
time axis (seconds since the route started), a one-page report (HTML, and PDF if Chrome is there), the two camera
videos side by side at the same moment of the route, and a layout that opens the same curves in PlotJuggler.
Made from the first version of sim_kayit (24.11.2026).

    karsilastir                      # the two newest trials in ~/auto-follow-kayitlar/denemeler
    karsilastir ft_yavas ft_hizli    # by name (the newest of that name), folder name or path

The first trial is the reference: Δ = other − first. ozet.py is run on every trial first. Output (default
~/auto-follow-kayitlar/karsilastirmalar/<folder1>__<folder2>/, the trial folders' names; what an earlier run wrote
there is written again or deleted): karsilastirma.txt, zaman.png, bolumler.png, rapor.html,
rapor.pdf, karsilastirma.csv (every measurement side by side), plotjuggler_karsilastir.xml (opens both trials' tables
in PlotJuggler: PlotJuggler-3.17.2-x86_64.AppImage -n -l plotjuggler_karsilastir.xml), yan_yana.mp4 and
yan_yana_kare.png (one frame of it).
"""

import argparse
import base64
import contextlib
import hashlib
import html
import os
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import deneme_klasoru as dk
import ozet
from sim_ortak import add_renamed_option

# Categorical slots 1-3 of the dataviz reference palette (validated all-pairs for three series)
COLORS = ["#2a78d6", "#eb6834", "#1baf7a"]
INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#8a8984", "#e4e3df"
CHROME_PROFILE = Path(tempfile.gettempdir()) / "karsilastir-chrome"  # a throwaway profile, never the user's
PDF_WAIT = 120.0  # [s] for Chrome to write the PDF
FONT = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")  # for the names written on the side-by-side video
BEFORE_ROUTE_S = 5.0  # [s] the side-by-side video begins this long before the routes begin
VIDEO_HEIGHT = 360  # [px] of each video in the side-by-side one (16:9 -> 640 x 360)
VIDEO_FPS = ozet.VIDEO_FPS  # frames a second of kamera.mkv (of its video time) and of yan_yana.mp4 (of sim time)
TOLERANCE = 1e-6  # [s] a picture of this little after a moment is of the moment (times written to the millisecond)
PLOTJUGGLER = "~/Applications/PlotJuggler-3.17.2-x86_64.AppImage"  # tez/env/VERSIONS.md
OUTPUTS = (  # the files a comparison writes into its folder
    "karsilastirma.txt", "zaman.png", "bolumler.png", "rapor.html", "rapor.pdf", "karsilastirma.csv",
    "plotjuggler_karsilastir.xml", "yan_yana.mp4", "yan_yana_kare.png",
)  # fmt: skip

# (where, key, label, unit, decimals, better) — where: "genel" (ground truth), "px4", "algilama" or "af_los" (the
# Vision chain); better: "az" | "cok" | None
ROWS = [
    ("genel", "sure_s", "Kaydedilen rota", " sn", 1, None),
    ("genel", "en_az_yarisi_goruntude_yuzde", "İnsanın en az yarısı görüntüde", " %", 1, "cok"),
    ("genel", "tamami_goruntude_yuzde", "İnsanın tamamı görüntüde", " %", 1, "cok"),
    ("genel", "takip_modunda_yuzde", "Takip modunda", " %", 1, "cok"),
    ("genel", "en_uzun_kayip_s", "En uzun kayıp", " sn", 1, "az"),
    ("genel", "uzaklik_ortanca_m", "Dron–insan uzaklığı, medyan", " m", 1, None),
    ("genel", "uzaklik_p5_m", "Uzaklık %5 – %95", " m", 1, None),
    ("genel", "uzaklik_hatasi_mutlak_p95_m", "Uzaklık hatası, %95 sınırı", " m", 1, "az"),
    ("genel", "yon_hatasi_mutlak_ortalama_derece", "Yön hatası, ortalama", "°", 1, "az"),
    ("genel", "yon_hatasi_mutlak_p95_derece", "Yön hatası, %95 sınırı", "°", 1, "az"),
    ("genel", "dron_hizi_ortanca_m_s", "Dron hızı, medyan", " m/s", 2, None),
    ("px4", "kayip_bekle_girisi", "KAYIP_BEKLE sayısı (kısa kayıp)", "", 0, "az"),
    ("px4", "istenen_hiz_en_cok_m_s", "İstenen hız, en çok", " m/s", 2, None),
    ("px4", "hiz_kirpma_yuzde", "Hız isteği sınırda (kırpılmış)", " %", 1, None),
    ("px4", "gecikme_ortanca_ms", "Gecikme, medyan", " ms", 0, "az"),
    ("px4", "uzaklik_kestirimi_hatasi_ortanca_m", "Uzaklık kestirimi hatası", " m", 2, None),
    ("px4", "hedef_konum_kestirimi_hatasi_p95_m", "İnsanın konum kestirimi hatası, %95 sınırı", " m", 2, "az"),
    ("px4", "konum_mesaji_hizi_hz", "ULog'daki konum mesajı (Follow Target, en çok 2 Hz)", " Hz", 1, None),
    ("px4", "gercek_hiz_en_cok_m_s", "PX4'ün ölçtüğü hız, en çok", " m/s", 2, None),
    ("algilama", "yakalama_yuzde", "Algılama: yakalama", " %", 1, "cok"),
    ("algilama", "model_ms_ortanca", "Algılama: model süresi, medyan", " ms", 0, "az"),
    ("af_los", "yon_farki_p95_derece", "AF_LOS yön farkı, %95 sınırı", "°", 2, "az"),
    ("af_los", "yas_ortanca_ms", "AF_LOS gecikmesi (yas_ms), medyan", " ms", 0, "az"),
]
PJ_PLOTS = [  # (title, column) — the PlotJuggler layout and zaman.png show the same four
    ("Dron–insan uzaklığı [m]", "uzaklik_m"),
    ("İnsanın görüntüdeki payı [%]", "gorunen_yuzde"),
    ("İnsanın burna göre yönü [°]", "yon_derece"),
    ("Dron hızı [m/s]", "dron_hizi_m_s"),
]


def value(s: dict[str, Any], where: str, key: str) -> Any:
    """A number of a summary: from its ground truth part, its PX4 part or a record of the Vision chain."""
    if where == "px4":
        return ((s.get("px4") or {}).get("genel") or {}).get(key)
    if where in ("algilama", "af_los"):
        return (s.get(where) or {}).get(key)
    return (s.get("genel") or {}).get(key)


def shown_rows(summaries: list[dict[str, Any]]) -> list[tuple]:
    """The rows of ROWS that at least one trial has a value for (a Follow Target trial has no KAYIP_BEKLE)."""
    out = []
    for row in ROWS:
        where, key = row[0], row[1]
        if where == "genel" or any(value(s, where, key) is not None for s in summaries):
            out.append(row)
    return out


def cell(s: dict[str, Any], where: str, key: str, unit: str, nd: int) -> str:
    """One cell of the tables."""
    if key == "uzaklik_p5_m":
        g = s["genel"]
        return f"{ozet.fmt(g.get('uzaklik_p5_m'))} – {ozet.fmt(g.get('uzaklik_p95_m'), unit)}"
    return ozet.fmt(value(s, where, key), unit, nd)


def delta(a: Any, b: Any, unit: str, nd: int) -> str:
    """b − a with its sign, "" if either is missing."""
    if a is None or b is None:
        return ""
    d = b - a
    sign = "+" if d > 0 else ("−" if d < 0 else "±")
    return f"{sign}{ozet.fmt(abs(d), unit, nd)}"


def best_index(
    summaries: list[dict[str, Any]], where: str, key: str, better: str | None, among: list[int], nd: int
) -> int | None:
    """Which trial of `among` is better in a row (to show it in bold), None if no one is. nd: the decimals the row
    shows; two that look the same there are the same."""
    if better is None:
        return None
    vals = [value(s, where, key) for s in summaries]
    ok = [(round(v, nd), i) for i, v in enumerate(vals) if v is not None and i in among]
    if len(ok) < 2:
        return None
    best = (max if better == "cok" else min)(v for v, _ in ok)
    of_best = [i for v, i in ok if v == best]
    return of_best[0] if len(of_best) == 1 else None


def flatten(d: Any, prefix: str = "") -> dict[str, str]:
    """A nested card as "a.b.c" -> text."""
    out: dict[str, str] = {}
    for k, v in (d or {}).items():
        name = f"{prefix}{k}"
        if isinstance(v, dict):
            out |= flatten(v, name + ".")
        else:
            out[name] = "–" if v is None else (f"{v:g}" if isinstance(v, float) else str(v))
    return out


# What differs between two trials but is not a setting: who, when, which folder, which run of PX4
SKIP_SETTINGS = (
    "deneme.", "yazilim.px4_ikili", "bloklar.takipci.varsayilandan_farkli", "sim.px4_klasoru", "sim.sim_hizi",
    "sim.kamera", "yazilim.autopilot.kirli", "bloklar.vision_durumu",
    "sim.ekran_karti.neden", "sim.ekran_karti.durum",  # the card's name (sim.ekran_karti.kart) says it
    "sim.insan_hizi",  # of the whole recording: the row "insanın hızı (rotada)" tells the route's (person_speed)
    "bloklar.takipci.parametre_degisimleri",  # of the whole recording: the row "PX4 ayarı (rotada)" tells the route's
)  # fmt: skip
SKIP_ENDS = (".kaynak", ".not", ".calisti_sim_s")  # where a slot's option was learnt (bloklar.yuvalar.<slot>.kaynak),
# whether it stopped or started during the trial, when a block program ran: not settings


def differing_settings(summaries: list[dict[str, Any]]) -> list[tuple[str, list[str]]]:
    """The settings of the cards that are not the same in every trial: (name, values)."""
    flat = [flatten(s["kart"]) for s in summaries]
    keys = [
        k
        for k in dict.fromkeys(k for f in flat for k in f)
        if not k.startswith(SKIP_SETTINGS) and not k.endswith(SKIP_ENDS)
    ]
    return [
        (k.split(".")[-1] if "px4_parametreleri" in k else k, [f.get(k, "–") for f in flat])
        for k in keys
        if len({f.get(k, "–") for f in flat}) > 1
    ]


def short_setting(key: str) -> str:
    """The name of a setting of the card as the tables show it: without "bloklar." and "yazilim."."""
    key = key.removeprefix("bloklar.").removeprefix("yazilim.")
    return "yuva " + key.removeprefix("yuvalar.") if key.startswith("yuvalar.") else key


def settings_rows(summaries: list[dict[str, Any]]) -> tuple[list[tuple[str, list[str]]], list[tuple[str, list[str]]]]:
    """The settings that differ as the tables show them: (rows, paths). A program's path and its command line go to
    paths, whole (a row has the program's file name if that differs); the PX4 parameters only some trials' cards
    have (the other follower's) are one row; the rest a row each, with a short name."""
    rows, paths, some = [], [], []
    speeds = speed_labels(summaries)
    if len(set(speeds)) > 1:
        rows.append(("insanın hızı (rotada)", speeds))
    settings = setting_labels(summaries)
    if any(setting_changed(s) for s in summaries):
        rows.append(("PX4 ayarı (rotada)", settings))
    for k, vals in differing_settings(summaries):
        if "." not in k and k.isupper():  # a PX4 parameter of the follower
            (some if "–" in vals else rows).append((k, vals))
        elif k.endswith((".program", ".argumanlar")):
            paths.append((short_setting(k), vals))
            files = [v if v == "–" else Path(v).name for v in vals]
            if k.endswith(".program") and len(set(files)) > 1:
                rows.append((short_setting(k), files))
        else:
            rows.append((short_setting(k), vals))
    if some:
        rows.append((
            "PX4 parametreleri (yalnız bazılarının kartında)",
            [", ".join(f"{k} {v[i]}" for k, v in some if v[i] != "–") or "–" for i in range(len(summaries))],
        ))  # fmt: skip
    return rows, paths


def speed_labels(summaries: list[dict[str, Any]]) -> list[str]:
    """The person's chosen speed on the route of every trial, in words (ozet.person_speed)."""
    return [(s["rota"].get("insan_hizi") or {}).get("etiket", ozet.ROUTE_OWN) for s in summaries]


def setting_changed(s: dict[str, Any]) -> bool:
    """A PX4 parameter of the trial changed while the route was walked (ozet.parameter_changes)."""
    return bool((s["rota"].get("px4_ayari") or {}).get("degisti"))


def setting_labels(summaries: list[dict[str, Any]]) -> list[str]:
    """Whether the PX4 parameters changed on the route of every trial, in words (ozet.parameter_changes)."""
    return [(s["rota"].get("px4_ayari") or {}).get("etiket", "–") for s in summaries]


def same_or_each(values: list[str]) -> str:
    """One value if every trial has it, else every trial's, in the order of the columns."""
    return values[0] if len(set(values)) == 1 else " / ".join(values)


# --- the verdict ----------------------------------------------------------------------------------------------------
# The trials are compared on the part of the route every one of them recorded (a route cut short, or a trial taken
# out of the follow mode by hand, ends its part early), by these, one after the other: in a follow mode in that part
# at all; did not drop out of it by itself there (a loss; one before the route is not); if all of them dropped, the
# later; the share of the time the person was at least half in the picture. The table rows are of each trial's whole
# record: no bold if those are of different parts. A section (or a part) of one line is not measured: ozet gives none of
# its numbers, the tables show "–" and it decides nothing.

SHARE = "en_az_yarisi_goruntude_yuzde"
ROW_S = 0.02  # [s] one line of the ground truth (50 a second): ozet's sure_s counts the last line's
START_APART = 1  # [%] the measured runs of the trials may begin this far apart on the route: the percent is told in
# whole numbers, once a second


@dataclass
class Standing:
    """How one trial did on the compared part."""

    end_s: float  # [s] route time its comparable record ends: its route's end, or where it was taken out by hand
    by_hand_s: float | None  # [s] route time of a drop out of the follow mode by hand during the route
    entered: bool  # in a follow mode at some time of the compared part
    loss_s: float | None  # [s] route time of its first loss of the follow mode in the compared part
    numbers: dict[str, Any]  # ozet.truth_metrics of the compared part


@dataclass
class Decision:
    """Which trial is better and on what."""

    part_s: float  # [s] the compared part: the first part_s seconds of the route
    same_place: bool  # ... which are the same part of one route in every trial
    same_part: bool  # every trial's comparable record is part_s long (at most one line of the ground truth apart)
    standings: list[Standing]
    order: list[int]  # the trials, the best first
    winner: int | None
    no_verdict: str | None  # why there is no winner
    bold: list[int]  # the trials a row's bold may mark: those the verdict told apart only by the share in the picture


def by_hand(s: dict[str, Any]) -> float | None:
    """[s] route time a ground station took the trial out of the follow mode during the route, None if it did not."""
    for h in s["modlar"]["takipten_dusus"]:
        if h["not"].startswith("elle") and 0.0 < h["t_rota_s"] < s["rota"]["sure_s"]:
            return h["t_rota_s"]
    return None


def followed(s: dict[str, Any], a: float, b: float) -> bool:
    """In a follow mode at some time of route time [a, b]: ozet's entries and drops, which take turns (the i-th drop
    ends the stay the i-th entry began; no drop after the last entry: it did not leave)."""
    m = s["modlar"]
    drops = m["takipten_dusus"]
    return any(
        e["t_rota_s"] <= b and (i >= len(drops) or drops[i]["t_rota_s"] > a) for i, e in enumerate(m["takip_girisi"])
    )


def part_numbers(trial: ozet.Trial, part_s: float) -> dict[str, Any]:
    """ozet's ground-truth measurements of the first part_s seconds of the route of a trial."""
    tr = trial.truth
    return ozet.truth_metrics(trial, tr[(tr.t_rota >= 0.0) & (tr.t_rota <= part_s - ROW_S + 1e-3)])


def rank(st: Standing) -> tuple[bool, bool, float, float]:
    """What the trials are put in order by (the larger the better). The numbers as they are shown (ozet.fmt, one
    decimal): two that look the same do not make a trial better ("%72,8 ve %72,8"), the next thing decides."""
    return (
        st.entered,
        st.loss_s is None,
        round(st.loss_s or 0.0, 1),
        round(float(st.numbers.get(SHARE) or 0.0), 1),
    )


def decide(summaries: list[dict[str, Any]], trials: list[ozet.Trial]) -> Decision:
    """The verdict: the compared part, the order of the trials on it, the winner."""
    hands = [by_hand(s) for s in summaries]
    ends = [h if h is not None else s["rota"]["sure_s"] for s, h in zip(summaries, hands, strict=True)]
    part = min(ends)
    same = round(max(ends) - part, 2) <= ROW_S  # one line is the record's own step (9,94 s and 9,96 s: one record)
    standings = []
    for s, tr, h, e in zip(summaries, trials, hands, ends, strict=True):
        standings.append(Standing(
            end_s=e, by_hand_s=h,
            entered=followed(s, 0.0, part),
            loss_s=next((x["t_rota_s"] for x in losses(s) if 0.0 < x["t_rota_s"] <= part), None),
            numbers=s["genel"] if same else part_numbers(tr, part),
        ))  # fmt: skip
    order = sorted(range(len(summaries)), key=lambda i: rank(standings[i]), reverse=True)
    top = rank(standings[order[0]])
    routes = list(dict.fromkeys(s["rota"]["ad"] for s in summaries))
    speeds = speed_labels(summaries)
    changed = [s["deneme"] for s in summaries if (s["rota"].get("insan_hizi") or {}).get("degisti")]
    settings = "; ".join(
        f"{s['deneme']}: " + ", ".join(
            f"{c['ad']} {ozet.setting_text(c['eski'])} → {ozet.setting_text(c['yeni'])}"
            for c in s["rota"]["px4_ayari"]["degisimler"])
        for s in summaries if setting_changed(s)
    )  # fmt: skip
    again = [f"{s['deneme']}: {s['rota']['kosu_sayisi']} kez" for s in summaries if s["rota"]["kosu_sayisi"] > 1]
    unwalked = [s["deneme"] for s in summaries if s["rota"]["ilk_yuzde"] is None and s["rota"]["not"]]
    begins = [s["rota"]["ilk_yuzde"] for s in summaries]
    known = [p for p in begins if p is not None]  # none of a record of before the percents
    apart = bool(known) and max(known) - min(known) > START_APART
    no_verdict = None
    if len(routes) > 1:
        no_verdict = f"denemeler farklı rotalarda ({', '.join(routes)})"
    elif unwalked:
        no_verdict = f"rota kayıtta hiç başlamamış ({', '.join(unwalked)})"
    elif again:  # which of its runs is the trial, the one that was lost or the one after it: only a person knows
        no_verdict = f"rota aynı kayıtta birden çok kez başlatılmış ({', '.join(again)})"
    elif apart:  # the same second is another place of the route
        each = ", ".join(
            f"{s['deneme']}: " + ("bilinmiyor" if p is None else f"%{p:.0f}")
            for s, p in zip(summaries, begins, strict=True)
        )
        no_verdict = f"kayıtlar rotanın aynı yerinden başlamıyor ({each})"
    elif changed and settings:  # both (in one trial or each in its own): both are told
        no_verdict = f"rota sırasında insanın hızı değişti ({', '.join(changed)}) ve PX4 ayarı değişti ({settings})"
    elif changed:  # the same place of the route was walked at another speed: not one trial of the route
        no_verdict = f"insanın hızı rota sırasında değişti ({', '.join(changed)})"
    elif settings:  # the same: the follower ran with two settings on one route
        no_verdict = f"PX4 ayarı rota sırasında değişti ({settings})"
    elif len(set(speeds)) > 1:  # one route at two speeds is two tests: the faster person is harder to follow
        each = ", ".join(f"{s['deneme']}: {v}" for s, v in zip(summaries, speeds, strict=True))
        no_verdict = f"insan denemelerde farklı hızda yürüdü ({each})"
    elif not top[0]:
        no_verdict = "hiçbir deneme takip moduna girmedi"
    elif len(tied := [i for i in order if rank(standings[i])[:3] == top[:3]]) > 1 and any(
        standings[i].numbers.get(SHARE) is None for i in tied
    ):  # one of those only the share could tell apart has none: whatever the order the trials were given in
        no_verdict = "insanın görüntüdeki payı bu kısımda ölçülemedi"
    elif rank(standings[order[1]]) == top:
        no_verdict = "en iyi denemeler bu kısımda aynı"
    bold = [i for i in order if rank(standings[i])[:3] == top[:3]] if same and not no_verdict else []
    same_place = len(routes) == 1 and not unwalked and not apart
    return Decision(part, same_place, same, standings, order, None if no_verdict else order[0], no_verdict, bold)


def part_text(summaries: list[dict[str, Any]], d: Decision) -> str:
    """The compared part in words: its length and its sections."""
    if not d.same_place:
        return f"her kaydın rotadaki ilk {ozet.fmt(d.part_s, ' sn')}'si, rotanın aynı kısmı değil"
    if d.same_part:  # the tables may show the lengths a tenth apart (9,9 and 10,0): say why they are the same
        apart = len({ozet.fmt(st.end_s) for st in d.standings}) > 1
        line = f"; kayıtlar en çok bir satır, {ozet.fmt(ROW_S, ' sn', 2)} farklı" if apart else ""
        return f"rotanın kaydedilen {ozet.fmt(d.part_s)} saniyesi (hepsinde aynı{line})"
    keys = [k for k in ozet.SECTIONS if any(s["bolumler"].get(k, {}).get("basi_t_rota_s", 1e9) < d.part_s
                                            for s in summaries)]  # fmt: skip
    if not keys:  # a route with a section ozet does not know (model_testi; ozet.measured_sections): no bolumler
        return f"rotanın ilk {ozet.fmt(d.part_s)} saniyesi, hepsinin kaydettiği kısım"
    last = [s["bolumler"][keys[-1]] for s in summaries if keys[-1] in s["bolumler"]]
    ends = [v["basi_t_rota_s"] + v.get("sure_s", ROW_S) for v in last]
    half = any(e > d.part_s and ozet.fmt(e) != ozet.fmt(d.part_s) for e in ends)
    first, end = ozet.SECTION_NAMES[keys[0]], ozet.SECTION_NAMES[keys[-1]]
    if keys[0] == keys[-1]:  # in one section: "Düz", or "Düz yarım" (it was "Düz, Düz yarım")
        sections = f"{end} yarım" if half else end
    else:
        sections = f"{first} → {end}" + (f", {end} yarım" if half else "")
    return f"rotanın ilk {ozet.fmt(d.part_s)} saniyesi ({sections}), hepsinin kaydettiği kısım"


def reason(names: list[str], d: Decision) -> str:
    """Why the winner is before the second: the first thing of key() in which they differ."""
    w, r = d.order[0], d.order[1]
    a, b = d.standings[w], d.standings[r]
    if a.entered != b.entered:
        return ", ".join(names[i] for i in d.order if not d.standings[i].entered) + " takip moduna hiç girmedi"
    if (a.loss_s is None) != (b.loss_s is None):
        return f"{names[r]} {ozet.fmt(b.loss_s)} sn'de koptu, {names[w]} kopmadı"
    if rank(a)[2] != rank(b)[2]:
        return f"{names[r]} {ozet.fmt(b.loss_s)} sn'de, {names[w]} daha geç, {ozet.fmt(a.loss_s)} sn'de koptu"
    both = "kopmadı" if a.loss_s is None else f"aynı anda ({ozet.fmt(a.loss_s)} sn) koptu"
    return (
        f"{names[w]} ve {names[r]} {both}; insanın en az yarısı görüntüde {names[w]}: %{ozet.fmt(a.numbers[SHARE])}, "
        f"{names[r]}: %{ozet.fmt(b.numbers[SHARE])}"
    )


def status(st: Standing) -> str:
    """A trial on the compared part, in a few words."""
    if not st.entered:
        return "takip moduna girmedi"
    held = "takip modunda kaldı" if st.loss_s is None else f"{ozet.fmt(st.loss_s)} sn'de koptu"
    g = st.numbers
    return (
        f"{held}, insanın en az yarısı görüntüde %{ozet.fmt(g.get('en_az_yarisi_goruntude_yuzde'))}, takip modunda "
        f"%{ozet.fmt(g.get('takip_modunda_yuzde'))}"
    )


def distances(names: list[str], d: Decision) -> list[str]:
    """The distance each trial kept on the compared part, in a few words."""
    return [
        f"{n} medyan {ozet.fmt(st.numbers.get('uzaklik_ortanca_m'), ' m')}, hata %95 sınırı "
        f"{ozet.fmt(st.numbers.get('uzaklik_hatasi_mutlak_p95_m'), ' m')}"
        for n, st in zip(names, d.standings, strict=True)
    ]


def verdict(summaries: list[dict[str, Any]], tables: list[pd.DataFrame], d: Decision) -> list[str]:
    """Plain sentences: which is better and on what part, how each did on it, where each breaks, what differs."""
    names = [s["deneme"] for s in summaries]
    part = part_text(summaries, d)
    if d.winner is None:
        alike = d.no_verdict.startswith("en iyi")
        label = "İnsanı görüntüde tutmada fark yok" if alike else "Karar yok"
        out = [f"<b>{label}: {d.no_verdict}.</b> Dayanak: {part}."]
        if alike:  # the order looks only at the view: the distance may well differ, no trial is called better for it
            out.append("<b>Uzaklık:</b> " + "; ".join(distances(names, d)) + ".")
    else:
        order = f" Sıra: {', '.join(names[i] for i in d.order)}." if len(names) > 2 else ""
        out = [f"<b>Daha iyi: {names[d.winner]}.</b> Dayanak: {part}. Bu kısımda {reason(names, d)}.{order}"]
    out += [f"<b>{n}:</b> {s['rota']['not']}." for n, s in zip(names, summaries, strict=True) if s["rota"]["not"]]
    for n, s in zip(names, summaries, strict=True):
        if s["rota"]["yuruyus_s"]:
            out.append(
                f"<b>{n}:</b> insan önce {ozet.fmt(s['rota']['yuruyus_s'], ' sn')} rotanın başına yürüdü. Bu yürüyüş "
                "sayılarda yok, ama dron rotaya hareket hâlinde girmiş olabilir."
            )
    out.append("Bu kısımda (ground truth) " + "; ".join(
        f"{n}: {status(st)}" for n, st in zip(names, d.standings, strict=True)) + ".")  # fmt: skip
    if not d.same_part:
        items = [
            f"{n} {ozet.fmt(s['rota']['sure_s'], ' sn')}"
            + (f", {ozet.fmt(st.by_hand_s, ' sn')}'de elle takipten çıkarıldı" if st.by_hand_s is not None else "")
            for n, s, st in zip(names, summaries, d.standings, strict=True)
        ]
        out.append(
            f"Denemeler rotanın farklı uzunluklarını kapsıyor ({'; '.join(items)}): tablolardaki rota boyu "
            "sayılar bu yüzden doğrudan karşılaştırılamaz, kalın işaret yok."
        )
        longer = [n for n, st in zip(names, d.standings, strict=True) if ozet.fmt(st.end_s) != ozet.fmt(d.part_s)]
        if len(longer) > 1:  # three trials: the shortest shortens the part the other two are compared on
            out.append(
                f"{' ve '.join(longer)} kendi aralarında daha uzun bir kısımda karşılaştırılabilir: "
                f"karsilastir {' '.join(longer)}"
            )
    for s, tab, st in zip(summaries, tables, d.standings, strict=True):
        m = s["modlar"]
        loss = next((h for h in losses(s) if h["t_rota_s"] > 0.0), None)  # one before the route is not of it
        if st.by_hand_s is not None:
            hand = next(h for h in m["takipten_dusus"] if h["t_rota_s"] == st.by_hand_s)
            out.append(
                f"<b>{s['deneme']} rota başladıktan {ozet.fmt(st.by_hand_s, ' sn')} sonra elle takip modundan "
                f"çıkarıldı</b> ({section_words(hand['bolum'])}); sonrası "
                "karşılaştırılmadı." + losses_elsewhere(s)
            )
        elif loss is not None:
            t = loss["t_rota_s"]
            sec = section_words(loss["bolum"])
            after = "; karşılaştırılan kısımdan sonra" if t > d.part_s else ""
            w = tab[(tab.t_rota > t - 6) & (tab.t_rota <= t)]
            out.append(
                f"<b>{s['deneme']} rota başladıktan {ozet.fmt(t, ' sn')} sonra koptu</b> ({sec}{after}): insan "
                f"{ozet.fmt(w.insan_hizi_m_s.max(), ' m/s', 1)} koşarken dron en çok "
                f"{ozet.fmt(w.dron_hizi_m_s.max(), ' m/s', 1)} gidebildi, uzaklık "
                f"{ozet.fmt(w.uzaklik_m.max(), ' m')}'ye açıldı ve PX4 takip modundan çıktı." + losses_elsewhere(s)
            )
        elif followed(s, 0.0, s["rota"]["sure_s"]):
            held = "ölçülen koşuda kopmadı" if losses_elsewhere(s) else "hiç kopmadı"
            line = f"<b>{s['deneme']} {held}</b> (kaydedilen {ozet.fmt(s['rota']['sure_s'], ' sn')} boyunca)."
            line += losses_elsewhere(s)
            secs = {k: v for k, v in s["bolumler"].items() if v.get(SHARE) is not None}
            if secs:  # none on a route of sections ozet.SECTIONS does not know (model_testi)
                k = min(secs, key=lambda x: secs[x][SHARE])
                px = ((s.get("px4") or {}).get("bolumler") or {}).get(k, {})
                extra = (
                    f", {px['kayip_bekle_girisi']} kısa KAYIP_BEKLE (en uzunu "
                    f"{ozet.fmt(px['en_uzun_kayip_bekle_s'], ' sn', 2)})"
                    if px and "kayip_bekle_girisi" in px
                    else ""
                )
                line += (
                    f" En zayıf bölüm {ozet.SECTION_NAMES[k]}: en az yarısı "
                    f"%{ozet.fmt(secs[k][SHARE])}, yön hatası %95 sınırı "
                    f"{ozet.fmt(secs[k]['yon_hatasi_mutlak_p95_derece'], '°')}{extra}."
                )
            out.append(line)
        elif any(e["t_rota_s"] > 0.0 for e in m["takip_girisi"]):  # after the route, or in another run of it
            where = "ölçülen koşuda" if s["rota"]["kosu_sayisi"] > 1 else "rota boyunca"
            out.append(f"<b>{s['deneme']} {where} takip modunda değildi.</b>" + losses_elsewhere(s))
        elif m["takip_girisi"]:  # only before the route
            last = m["takipten_dusus"][-1]
            how = "elle takip modundan çıkarıldı" if last["not"].startswith("elle") else "takip modundan çıktı"
            out.append(
                f"<b>{s['deneme']} rota boyunca takip modunda değildi</b>: rota başlamadan "
                f"{ozet.fmt(abs(last['t_rota_s']), ' sn')} önce {how}." + losses_elsewhere(s)
            )
        else:
            out.append(f"<b>{s['deneme']} takip moduna hiç girmedi.</b>")
    out.extend(settings_sentence(summaries))
    return out


def section_words(key: str | None) -> str:
    """Where on the route a drop was: "<section> bölümü", or "bölüm dışında" (on the route, in none of its sections:
    the person was going to where the route begins)."""
    return f"{ozet.SECTION_NAMES.get(key, key)} bölümü" if key else "bölüm dışında"


def settings_sentence(summaries: list[dict[str, Any]]) -> list[str]:
    """The blocks and the PX4 parameters that differ, in one sentence (the rest: the table of the settings)."""
    parts = []
    for block, label in (("takipci", "takipçi"), ("yon_kaynagi", "yön kaynağı"), ("konum_kaynagi", "konum kaynağı")):
        names = [block_name(s["kart"], block) for s in summaries]
        if len(set(names)) > 1:
            parts.append(f"{label} {' → '.join(names)}")
    params = [(k, v) for k, v in differing_settings(summaries) if "." not in k and k.isupper()]
    # a parameter some cards do not have is named if those that have it differ (AF_K_FF 0 → 1 of two AUTO FOLLOW
    # trials next to a Follow Target one)
    parts += [f"{k} {' → '.join(v)}" for k, v in params if len(set(v) - {"–"}) > 1 or "–" not in v]
    some = sum("–" in v and len(set(v) - {"–"}) == 1 for _, v in params)
    if some:
        parts.append(f"{some} PX4 parametresi yalnız bazı denemelerin kartında (ayarlar tablosunda)")
    return ["Ayar farkı: " + ", ".join(parts) + "."] if parts else []


# --- plots ----------------------------------------------------------------------------------------------------------


def style() -> None:
    """The look of the plots."""
    fonts = matplotlib.font_manager.fontManager.ttflist
    family = "Ubuntu" if any("Ubuntu" in f.name for f in fonts) else "DejaVu Sans"
    plt.rcParams.update({
        "font.family": family, "font.size": 8.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK2,
        "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.titlesize": 9, "axes.titlecolor": INK,
        "axes.titleweight": "normal", "axes.titlelocation": "left", "legend.frameon": False,
    })  # fmt: skip


def section_starts(s: dict[str, Any]) -> list[tuple[str, float]]:
    """(name, t_rota) where every section of the route begins, in the order they begin (a route of one's own may have
    the sections of takip_testi in another order)."""
    starts = [(ozet.SECTION_NAMES[k], v["basi_t_rota_s"]) for k, v in s["bolumler"].items()]
    return sorted(starts, key=lambda start: start[1])


def losses(s: dict[str, Any]) -> list[dict[str, Any]]:
    """The drops out of the follow mode that were losses (not by hand, not after the route; also before the route),
    without those in a run of the route that is not measured (losses_elsewhere): t_rota is the measured run's."""
    return [h for h in s["modlar"]["takipten_dusus"] if h["not"].startswith("kayip") and not elsewhere(s, h)]


def elsewhere(s: dict[str, Any], change: dict[str, Any]) -> bool:
    """A change of the mode was in a run of the route that is not measured."""
    return change["kosu"] not in (None, s["rota"]["kosu"])


def losses_elsewhere(s: dict[str, Any]) -> str:
    """The sentence of the losses in the runs of the route that are not measured, "" if there are none."""
    lost = [h for h in s["modlar"]["takipten_dusus"] if h["not"].startswith("kayip") and elsewhere(s, h)]
    if not lost:
        return ""
    where = ", ".join(f"{h['kosu']}. koşu: {section_words(h['bolum'])}" for h in lost)
    return f" <b>Ölçülmeyen koşularda {len(lost)} kez koptu</b> ({where})."


def plot_time(summaries: list[dict[str, Any]], tables: list[pd.DataFrame], path: Path) -> None:
    """zaman.png: the four curves of every trial on the route clock."""
    fig, axes = plt.subplots(4, 1, figsize=(7.6, 3.3), sharex=True, gridspec_kw={"hspace": 0.5})
    end = max(s["rota"]["sure_s"] for s in summaries)
    for ax, (title, col) in zip(axes, PJ_PLOTS, strict=True):
        ax.set_title(title, pad=3)
        for _, t0 in section_starts(summaries[0]):
            ax.axvline(t0, color=MUTED, lw=0.6, ls=(0, (2, 2)))
        for i, (s, tab) in enumerate(zip(summaries, tables, strict=True)):
            ax.plot(tab.t_rota, tab[col], color=COLORS[i], lw=1.3, label=s["deneme"], zorder=3)
            for h in losses(s):
                if -15 < h["t_rota_s"] < end + 5:
                    ax.axvline(h["t_rota_s"], color=COLORS[i], lw=1.4, zorder=4)
                    if col == "uzaklik_m":
                        ax.annotate(
                            f" {h['mod']}: {s['deneme']} takibi bıraktı", (h["t_rota_s"], 0.5),
                            xycoords=("data", "axes fraction"), color=INK, fontsize=7, va="center", ha="left",
                        )  # fmt: skip
        if col == "uzaklik_m":
            t0 = tables[0]
            ax.plot(t0.t_rota, t0.istenen_uzaklik_m, color=INK2, lw=0.9, ls="--", label="istenen", zorder=2)
            starts = section_starts(summaries[0])
            ends = [b for _, b in starts[1:]] + [summaries[0]["rota"]["sure_s"]] if starts else []
            for (name, a), b in zip(starts, ends, strict=True):
                ax.annotate(
                    name, ((a + b) / 2, 1.02), xycoords=("data", "axes fraction"), fontsize=6.8, color=INK2,
                    va="bottom", ha="center",
                )  # fmt: skip
            ax.set_title(title, pad=13)
            ax.legend(loc="upper right", ncol=3, fontsize=7.2, bbox_to_anchor=(1.0, 1.72))
        if col == "yon_derece":
            ax.set_ylim(-185, 185)
            ax.set_yticks([-180, -90, 0, 90, 180])
        if col == "gorunen_yuzde":
            ax.set_ylim(-3, 105)
            ax.axhline(50, color=INK2, lw=0.7, ls=":")
        if col == "dron_hizi_m_s":
            ax.plot(tables[0].t_rota, tables[0].insan_hizi_m_s, color=MUTED, lw=0.8, label="insanın hızı", zorder=2)
            ax.legend(loc="upper right", fontsize=7.5, handles=[ax.lines[-1]])
    axes[-1].set_xlim(-12, end + 3)
    axes[-1].set_xlabel("rotanın başından beri süre [sn]  (kesikli dikeyler: bölüm başları)")
    fig.savefig(path, dpi=170, bbox_inches="tight")
    plt.close(fig)


def plot_sections(summaries: list[dict[str, Any]], trials: list[ozet.Trial], path: Path) -> None:
    """bolumler.png: two measurements section by section, and the top view."""
    keys = [k for k in ozet.SECTIONS if all(k in s["bolumler"] for s in summaries)]
    n = len(summaries)
    fig, axes = plt.subplots(1, 3, figsize=(7.6, 1.55), gridspec_kw={"wspace": 0.2, "width_ratios": [1, 1, 1.5]})
    x = np.arange(len(keys))
    w = 0.8 / n
    for ax, key, title in (
        (axes[0], SHARE, "En az yarısı görüntüde [%]"),
        (axes[1], "yon_hatasi_mutlak_p95_derece", "Yön hatası, %95 sınırı [°]"),
    ):
        for i, s in enumerate(summaries):
            v = [s["bolumler"][k].get(key) for k in keys]  # None: not measured, a "–" in the place of its bar
            heights = [val or 0.0 for val in v]
            bars = ax.bar(x + (i - (n - 1) / 2) * w, heights, w * 0.92, color=COLORS[i], label=s["deneme"], zorder=3)
            for b, val in zip(bars, v, strict=True):
                ax.annotate(
                    "–" if val is None else f"{val:.0f}", (b.get_x() + b.get_width() / 2, b.get_height()), ha="center",
                    va="bottom", fontsize=5.6, color=INK2, xytext=(0, 1.5), textcoords="offset points",
                    rotation=0 if val is None else 90,
                )  # fmt: skip
        ax.set_xticks(
            x, [ozet.SECTION_NAMES[k] for k in keys], fontsize=6.5, rotation=35, ha="right", rotation_mode="anchor"
        )
        ax.tick_params(axis="y", labelsize=6.5)
        ax.set_title(title, pad=4, fontsize=7.8)
        ax.grid(axis="x", visible=False)
        ax.margins(y=0.15)
        if not keys:  # an empty plot would look like a lost measurement
            why = "ortak bölüm yok" if any(s["bolumler"] for s in summaries) else "bu rotada\nölçülen bölüm yok"
            ax.text(0.5, 0.5, why, transform=ax.transAxes, ha="center", va="center", fontsize=6.5, color=INK2)
            ax.set_yticks([])
    axes[0].set_ylim(0, 125)
    plot_top(axes[2], trials, summaries)
    fig.savefig(path, dpi=170, bbox_inches="tight")
    plt.close(fig)


def plot_top(ax: plt.Axes, trials: list[ozet.Trial], summaries: list[dict[str, Any]]) -> None:
    """Top view: the person's path once (the same route in every trial), every drone's path over it."""
    tr0 = trials[0]
    d0 = tr0.truth[(tr0.truth.t >= tr0.route_start) & (tr0.truth.t <= tr0.route_end)]
    ax.plot(d0.person_x, d0.person_y, color=MUTED, lw=1.0, label="insan")
    for i, (tr, s) in enumerate(zip(trials, summaries, strict=True)):
        d = tr.truth[(tr.truth.t >= tr.route_start - 12) & (tr.truth.t <= tr.route_end)]
        ax.plot(d.drone_x, d.drone_y, color=COLORS[i], lw=1.2, label=f"dron: {s['deneme']}")
        for h in losses(s):
            r = tr.truth.iloc[min(int(np.searchsorted(tr.truth.t.to_numpy(), h["t_sim_s"])), len(tr.truth) - 1)]
            ax.plot(r.drone_x, r.drone_y, "x", color=INK, ms=6, mew=1.5)
            ax.annotate(
                h["mod"], (r.drone_x, r.drone_y), fontsize=6.5, color=INK, xytext=(4, 3), textcoords="offset points"
            )
    ax.set_aspect("equal")
    ax.set_title("Üstten görünüş (doğu–kuzey, m)", fontsize=7.8, pad=4)
    ax.tick_params(labelsize=6.5)
    ax.legend(fontsize=6, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3, handlelength=1.2, columnspacing=1.6)


# --- PlotJuggler and the table of every number ----------------------------------------------------------------------


def prefixes_for(summaries: list[dict[str, Any]]) -> list[str]:
    """PlotJuggler prefix of every trial: its name, or its folder name if two trials share a name."""
    names = [s["deneme"] for s in summaries]
    if len(set(names)) == len(names):
        return names
    return [Path(s["klasor"]).name for s in summaries]


def metrics_csv(summaries: list[dict[str, Any]], path: Path) -> None:
    """Every number of every ozet.json side by side (one row per measurement, one column per trial), plain decimal
    points, for a spreadsheet or for collecting many trials."""
    cols = {}
    for s in summaries:
        d: dict[str, float | int | None] = {}
        parts = [("rota", s["genel"]), ("px4.rota", ((s.get("px4") or {}).get("genel") or {}))]
        parts += [(f"bolum.{k}", v) for k, v in s["bolumler"].items()]
        parts += [(f"px4.bolum.{k}", v) for k, v in ((s.get("px4") or {}).get("bolumler") or {}).items()]
        parts += [(k, s.get(k) or {}) for k in ("kamera", "algilama", "af_los")]
        for where, block in parts:
            for k, v in block.items():
                if v is None or (isinstance(v, int | float) and not isinstance(v, bool)):
                    d[f"{where}.{k}"] = v
        cols[s["deneme"] if s["deneme"] not in cols else Path(s["klasor"]).name] = d
    df = pd.DataFrame(cols).astype(float).round(4)
    df.index.name = "olcum"
    df.to_csv(path, na_rep="")


def plotjuggler_layout(
    summaries: list[dict[str, Any]], prefixes: list[str], tables: list[pd.DataFrame], path: Path, x_end: float
) -> None:
    """A PlotJuggler 3.17 layout that loads the trial tables itself (<previouslyLoaded_Datafiles>, paths relative to
    the layout, the CSV loader's settings given, so no column dialog) and shows the four curves of every trial."""
    n = len(PJ_PLOTS)
    areas = []
    for title, col in PJ_PLOTS:
        lo = min(float(t[col].min()) for t in tables)
        hi = max(float(t[col].max()) for t in tables)
        pad = 0.05 * (hi - lo or 1.0)
        curves = "\n".join(
            f'       <curve name="{html.escape(p)}/{col}" color="{COLORS[i % len(COLORS)]}"/>'
            for i, p in enumerate(prefixes)
        )
        areas.append(f"""     <DockArea name="{html.escape(title)}">
      <plot mode="TimeSeries" flip_x="false" flip_y="false" style="Lines">
       <range left="-12" right="{x_end:.0f}" top="{hi + pad:.2f}" bottom="{lo - pad:.2f}"/>
       <limitY/>
{curves}
      </plot>
     </DockArea>""")
    files = []
    for s, p in zip(summaries, prefixes, strict=True):
        rel = os.path.relpath(Path(s["klasor"]) / ozet.table_name(s["deneme"]), path.parent)
        files.append(f"""  <fileInfo filename="{html.escape(rel)}" prefix="{html.escape(p)}">
   <plugin ID="DataLoad CSV">
    <parameters time_axis="t_rota" delimiter="0" skip_rows="0"/>
   </plugin>
  </fileInfo>""")
    sizes = ";".join([f"{1 / n:.4f}"] * n)
    xml = f"""<?xml version='1.0' encoding='UTF-8'?>
<root>
 <tabbed_widget name="Main Window" parent="main_window">
  <Tab tab_name="Karşılaştırma" containers="1">
   <Container>
    <DockSplitter orientation="-" count="{n}" sizes="{sizes}">
{chr(10).join(areas)}
    </DockSplitter>
   </Container>
  </Tab>
  <currentTabIndex index="0"/>
 </tabbed_widget>
 <use_relative_time_offset enabled="0"/>
 <Plugins>
  <plugin ID="DataLoad CSV">
   <parameters time_axis="t_rota" delimiter="0" skip_rows="0"/>
  </plugin>
 </Plugins>
 <previouslyLoaded_Datafiles>
{chr(10).join(files)}
 </previouslyLoaded_Datafiles>
 <customMathEquations/>
 <snippets/>
</root>
"""
    path.write_text(xml, encoding="utf-8")


# --- the videos side by side ----------------------------------------------------------------------------------------


def picture_times(trial: ozet.Trial) -> np.ndarray | None:
    """[s] sim time of the picture of every frame of kamera.mkv (row n of kamera_kareler.csv is frame n): its t_sim
    less the stream delay of the card (yayin: the sim time is that of the clock when the frame arrived, ~60 ms after
    the picture; the other sizes: Gazebo's stamp, delay 0). None without the video or its frame times."""
    frames = trial.frames
    if frames is None or not (trial.folder / dk.VIDEO).is_file():
        return None
    delay_ms = dk.card_stream_delay(trial.card)[0] or 0.0
    order = np.argsort(frames.kare_no.to_numpy(), kind="stable")
    return frames.t_sim.to_numpy(dtype=float)[order] - delay_ms / 1000.0


def side_by_side_plan(trials: list[ozet.Trial]) -> tuple[float, list[np.ndarray]] | None:
    """Which frame of every trial's kamera.mkv each frame of the side-by-side video shows. Frame k of it stands for
    the route time begin + k / FPS (t_rota, on the sim clock): of every trial the frame whose picture is the newest
    not later than that moment (of frames with one sim time the last; frame n of kamera.mkv is at n / FPS seconds of
    the video, but a video second is not a sim second: the stream has Gazebo's 30.3 frames a sim second, Adım 53).
    begin: BEFORE_ROUTE_S before the routes, or where the later video begins. (begin, [frame numbers of each trial]),
    None if a trial has no video or they share less than a second."""
    pictures = [picture_times(t) for t in trials]
    if any(p is None or len(p) < 2 for p in pictures):
        return None
    on_route = [p - t.route_start for p, t in zip(pictures, trials, strict=True)]
    begin = max(-BEFORE_ROUTE_S, *(float(r[0]) for r in on_route))
    end = min(float(r[-1]) for r in on_route)
    count = int(np.floor((end - begin) * VIDEO_FPS + 1e-6)) + 1
    if count < VIDEO_FPS:
        return None
    moments = begin + np.arange(count) / VIDEO_FPS
    return begin, [np.searchsorted(r, moments + TOLERANCE, side="right") - 1 for r in on_route]


def video_width(path: Path) -> int | None:
    """[px] the width of a video scaled to VIDEO_HEIGHT (even), None if ffprobe cannot read it."""
    done = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0",
         str(path)],
        capture_output=True, text=True, check=False,
    )  # fmt: skip
    try:
        width, height = (int(x) for x in done.stdout.strip().split(",")[:2])
    except ValueError:
        return None
    return 2 * round(VIDEO_HEIGHT * width / height / 2)


def side_by_side_reader(path: Path, first: int, width: int) -> list[str]:
    """ffmpeg giving the frames of a kamera.mkv from frame `first` on, scaled, as raw RGB, one by one (every frame
    once: frame n is at n / FPS of the video, the seek half a frame before it)."""
    seek = ["-ss", f"{(first - 0.5) / VIDEO_FPS:.4f}"] if first > 0 else []
    return [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", *seek, "-i", str(path), "-an",
        "-vf", f"scale={width}:{VIDEO_HEIGHT},setsar=1", "-pix_fmt", "rgb24", "-fps_mode", "passthrough",
        "-f", "rawvideo", "pipe:1",
    ]  # fmt: skip


def side_by_side_writer(labels: list[str], widths: list[int], begin: float, path: Path) -> list[str]:
    """ffmpeg writing yan_yana.mp4 from raw RGB frames side by side, FPS a second on the sim clock; every half gets
    its trial's name and the route time written on it (begin + the time of the frame in the video); H.264."""
    texts = []
    if FONT.is_file():
        x = 0
        for label, width in zip(labels, widths, strict=True):
            texts.append(
                f"drawtext=fontfile={FONT}:fontsize=20:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=6"
                f":x={x + 10}:y=10:text='{dk.clean_name(label)}   t_rota %{{eif\\:floor(t{begin:+.3f}+0.001)\\:d}} s'"
            )
            x += width
    return [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{sum(widths)}x{VIDEO_HEIGHT}", "-framerate", f"{VIDEO_FPS:g}", "-i", "pipe:0",
        *(["-vf", ",".join(texts)] if texts else []),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "26", "-pix_fmt", "yuv420p", str(path),
    ]  # fmt: skip


def write_side_by_side(trials: list[ozet.Trial], plan: tuple[float, list[np.ndarray]], path: Path) -> str | None:
    """Writes yan_yana.mp4 by the plan (side_by_side_plan): every trial's video read once from its first frame on,
    a frame kept until the plan asks for a later one; None when done, else what went wrong."""
    begin, numbers = plan
    videos = [t.folder / dk.VIDEO for t in trials]
    widths = [video_width(v) for v in videos]
    if any(w is None for w in widths):
        return "ffprobe videonun boyunu okuyamadı"
    sizes = [w * VIDEO_HEIGHT * 3 for w in widths]
    with tempfile.TemporaryFile() as errors:
        readers = [
            subprocess.Popen(side_by_side_reader(v, int(n[0]), w), stdout=subprocess.PIPE, stderr=errors)
            for v, n, w in zip(videos, numbers, widths, strict=True)
        ]
        names = [t.name for t in trials]
        writer = subprocess.Popen(side_by_side_writer(names, widths, begin, path), stdin=subprocess.PIPE, stderr=errors)
        shown = [int(n[0]) - 1 for n in numbers]
        current: list[np.ndarray | None] = [None] * len(trials)
        failed = None
        try:
            for k in range(len(numbers[0])):
                for i, reader in enumerate(readers):
                    while shown[i] < numbers[i][k]:
                        data = reader.stdout.read(sizes[i])
                        if len(data) < sizes[i]:
                            raise EOFError(f"{videos[i].parent.name}: video {shown[i] + 1}. karede bitti")
                        current[i] = np.frombuffer(data, dtype=np.uint8).reshape(VIDEO_HEIGHT, widths[i], 3)
                        shown[i] += 1
                writer.stdin.write(np.hstack(current).tobytes())
        except (EOFError, BrokenPipeError, OSError) as error:
            failed = str(error)
        finally:
            for reader in readers:
                reader.kill()
                reader.wait()
            with contextlib.suppress(OSError):
                writer.stdin.close()
            code = writer.wait()
        errors.seek(0)
        said = errors.read().decode(errors="replace").strip()
    if failed or code != 0:
        return f"{failed or f'ffmpeg hata kodu {code}'} {said[-400:]}".strip()
    return None


def side_by_side(trials: list[ozet.Trial], tables: list[pd.DataFrame], out: Path) -> str | None:
    """yan_yana.mp4 (the videos at the same moments of their routes, on the sim clock) and yan_yana_kare.png (its
    frame where the share of the person in the picture differs most between the trials); what was made, or None."""
    plan = None if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None else side_by_side_plan(trials)
    if plan is None:
        return None
    video = out / "yan_yana.mp4"
    failed = write_side_by_side(trials, plan, video)
    if failed:
        print(f"UYARI: yan yana video yazılamadı: {failed}", file=sys.stderr)
        video.unlink(missing_ok=True)
        return None
    begin, numbers = plan
    count = len(numbers[0])
    grid = np.arange(0.0, min(t.route_end - t.route_start for t in trials), 0.5)
    shares = [np.interp(grid, t.t_rota, t.gorunen_yuzde) for t in tables]
    at = float(grid[int(np.argmax(np.ptp(np.vstack(shares), axis=0)))]) if len(grid) else 0.0
    frame = int(np.clip(round((at - begin) * VIDEO_FPS), 0, count - 1))
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
         *(["-ss", f"{(frame - 0.5) / VIDEO_FPS:.4f}"] if frame > 0 else []), "-i", str(video), "-frames:v", "1",
         str(out / "yan_yana_kare.png")],
        capture_output=True, check=False,
    )  # fmt: skip
    return (
        f"yan_yana.mp4 ({count / VIDEO_FPS:.0f} sn, sim saatiyle), yan_yana_kare.png "
        f"(t_rota {begin + frame / VIDEO_FPS:.1f} sn)"
    )


# --- the report -----------------------------------------------------------------------------------------------------


def plain(line: str) -> str:
    """A sentence of the verdict without its HTML."""
    return line.replace("<b>", "").replace("</b>", "")


def text_table(summaries: list[dict[str, Any]], verdict_lines: list[str]) -> str:
    """karsilastirma.txt (and what the terminal shows): the table and the verdict."""
    names = [s["deneme"] for s in summaries]
    shown = shown_rows(summaries)
    w = max(46, *(len(row[2]) + 2 for row in shown))  # the labels' column
    c = max(18, *(len(n) + 2 for n in names))  # a trial's column: two long names never run into each other
    lines = ["Ölçüm".ljust(w) + "".join(n.rjust(c) for n in names) + f"Δ ({len(names)}. − 1.)".rjust(14)]
    for where, key, label, unit, nd, _ in shown:
        a = value(summaries[0], where, key)
        d = delta(a, value(summaries[-1], where, key), unit, nd) if key != "uzaklik_p5_m" else ""
        lines.append(label.ljust(w) + "".join(cell(s, where, key, unit, nd).rjust(c) for s in summaries) + d.rjust(14))
    lines.append("")
    sections = any(s["bolumler"] for s in summaries)
    lines.append("Bölüm bölüm: insanın en az yarısı görüntüde [%]" if sections else ozet.NO_SECTIONS)
    for k in ozet.SECTIONS if sections else ():
        lines.append(
            "  "
            + ozet.SECTION_NAMES[k].ljust(w - 2)
            + "".join(
                ozet.fmt(s["bolumler"].get(k, {}).get("en_az_yarisi_goruntude_yuzde"), " %").rjust(c) for s in summaries
            )
        )
    rows, paths = settings_rows(summaries)
    for title, part in (("Farklı ayarlar:", rows), ("Yol ve komut satırı farkları:", paths)):
        lines += ["", title] if part else []
        for k, vals in part:
            if part is rows and len(k) < w - 2 and all(len(v) < c for v in vals):
                lines.append("  " + k.ljust(w - 2) + "".join(v.rjust(c) for v in vals))
            else:  # too long for the columns: a line for every trial
                lines += ["  " + k] + [f"      {n}: {v}" for n, v in zip(names, vals, strict=True)]
    lines += ["", "Sonuç:"] + ["  - " + plain(v) for v in verdict_lines]
    return "\n".join(lines) + "\n"


def img(path: Path) -> str:
    """A PNG as a data URL (the report is one file)."""
    return "data:image/png;base64," + base64.b64encode(path.read_bytes()).decode()


def mode_text(s: dict[str, Any]) -> str:
    """The mode changes of a trial in a few words."""
    m = s["modlar"]
    parts = [f"{e['mod']} {ozet.fmt(e['t_rota_s'])} sn" for e in m["takip_girisi"]]
    for h in m["takipten_dusus"]:
        why = h["not"].split(":")[0].replace("_", " ")
        why += f", ölçülmeyen {h['kosu']}. koşu" if elsewhere(s, h) else ""
        parts.append(f"{h['mod']} {ozet.fmt(h['t_rota_s'])} sn ({why})")
    src = {e["kaynak"] for e in m["takip_girisi"] + m["takipten_dusus"]}
    return "; ".join(parts) + (" <span class=m>(±1 sn)</span>" if "pilot" in src else "")


def block_name(card: dict[str, Any], block: str) -> str:
    """The name of a block of a card ("–" if the card does not tell it)."""
    entry = ((card or {}).get("bloklar") or {}).get(block)
    name = entry.get("ad") if isinstance(entry, dict) else entry  # "ad: null": e.g. no follow mode was ever entered
    return str(name) if name else "–"


def html_report(
    summaries: list[dict[str, Any]], decision: Decision, verdict_lines: list[str], out: Path, still: Path | None
) -> str:
    """rapor.html: one A4 page; still: the frame of the side-by-side video made by this run, or None."""
    names = [s["deneme"] for s in summaries]
    head = "".join(  # a long name breaks after "_" (it ran into the next column's)
        f'<th><span class=dot style="background:{COLORS[i]}"></span>{html.escape(n).replace("_", "_<wbr>")}</th>'
        for i, n in enumerate(names)
    )
    rows: dict[str, list[str]] = {"genel": [], "px4": []}
    for where, key, label, unit, nd, better in shown_rows(summaries):
        bi = best_index(summaries, where, key, better, decision.bold, nd)
        cells = "".join(
            f'<td class="{"b" if i == bi else ""}">{cell(s, where, key, unit, nd)}</td>'
            for i, s in enumerate(summaries)
        )
        d = delta(value(summaries[0], where, key), value(summaries[-1], where, key), unit, nd)
        side = "genel" if where == "genel" else "px4"
        rows[side].append(f"<tr><th>{label}</th>{cells}<td class=d>{d if key != 'uzaklik_p5_m' else ''}</td></tr>")
    rows["px4"].append(
        "<tr><th>Mod geçişleri (rota başından)</th>"
        + "".join(f"<td class=s>{mode_text(s)}</td>" for s in summaries)
        + "<td></td></tr>"
    )
    warn = " ".join(f"{html.escape(s['deneme'])}: {html.escape(u)}." for s in summaries for u in s["uyarilar"])
    set_rows, paths = settings_rows(summaries)
    settings = "".join(
        f"<tr><th>{html.escape(k)}</th>" + "".join(f"<td class=s>{html.escape(v)}</td>" for v in vals) + "</tr>"
        for k, vals in set_rows
    )
    settings = (
        f"<table class=set><thead><tr><th>Farklı ayarlar</th>{head}</tr></thead><tbody>{settings}</tbody></table>"
        if set_rows else ""
    )  # fmt: skip
    if paths:
        settings += "<p class=yollar>Yol ve komut satırı farkları: " + " · ".join(
            f"<b>{html.escape(k)}</b> " + "; ".join(html.escape(f"{n}: {v}") for n, v in zip(names, vals, strict=True))
            for k, vals in paths
        ) + "</p>"  # fmt: skip

    def each(block: str) -> str:
        return html.escape(same_or_each([block_name(s["kart"], block) for s in summaries]))

    route = html.escape(same_or_each([s["rota"]["ad"] for s in summaries]))
    height = same_or_each(
        [ozet.fmt(((s["kart"] or {}).get("sim") or {}).get("insan_boyu_m"), " m", 2) for s in summaries]
    )
    shown = still is not None and still.is_file()
    picture = f'<img src="{img(still)}" alt="Yan yana video karesi" style="margin-top:1mm">' if shown else ""
    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<title>Deneme karşılaştırması</title>
<style>
@page {{ size: A4; margin: 9mm 10mm; }}
:root {{ --ink:{INK}; --ink2:{INK2}; --muted:{MUTED}; --line:{GRID}; --bg:#fcfcfb; --hi:#eef4fc; }}
* {{ box-sizing: border-box; }}
body {{ font-family: Ubuntu, "DejaVu Sans", sans-serif; color: var(--ink); background: var(--bg); margin: 0;
       font-size: 8.2pt; line-height: 1.28; }}
h1 {{ font-size: 14pt; margin: 0 0 1mm; }}
.sub {{ color: var(--ink2); margin-bottom: 2.5mm; }}
.verdict {{ background: var(--hi); border-left: 3px solid {COLORS[0]}; padding: 2mm 3mm; margin-bottom: 2.5mm; }}
.verdict ol {{ margin: 0; padding-left: 5mm; }} .verdict li {{ margin: 0.6mm 0; }}
table {{ border-collapse: collapse; width: 100%; table-layout: fixed; font-size: 7.8pt; }}
.two th:first-child {{ width: 41%; }} .two th:last-child {{ width: 15%; }}
table.set {{ margin-top: 2mm; }} table.set th:first-child {{ width: 30%; }} table.set thead th {{ text-align: left; }}
th, td {{ padding: 0.3mm 1.2mm; border-bottom: 1px solid var(--line); text-align: right; vertical-align: top; }}
th {{ text-align: left; font-weight: normal; color: var(--ink2); }}
thead th {{ font-weight: bold; color: var(--ink); text-align: right; border-bottom: 1.5px solid var(--muted); }}
thead th:first-child {{ text-align: left; }} thead th {{ overflow-wrap: anywhere; }}
td.b {{ font-weight: bold; }} td.d {{ color: var(--ink2); }}
td.s {{ font-size: 7pt; text-align: left; overflow-wrap: anywhere; }}
.m {{ color: var(--muted); }}
.dot {{ display: inline-block; width: 7px; height: 7px; border-radius: 50%; margin-right: 4px; }}
img {{ width: 100%; display: block; }}
.two {{ display: grid; grid-template-columns: 1.08fr 1fr; gap: 4mm; align-items: start; }}
.foot {{ color: var(--muted); font-size: 7pt; margin-top: 1.5mm; }}
.yollar {{ color: var(--muted); font-size: 6.5pt; margin: 1mm 0 0; overflow-wrap: anywhere; }}
</style></head><body>
<h1>Deneme karşılaştırması: {" ve ".join(html.escape(n) for n in names)}</h1>
<div class=sub>Rota <b>{route}</b> · yön kaynağı {each("yon_kaynagi")} · konum kaynağı {each("konum_kaynagi")}
· takipçi {each("takipci")} · insan boyu {height} · zaman ekseni: rotanın başından beri saniye (farklı olanlar
sütun sırasıyla, / ile)</div>
<div class=verdict><ol>{"".join(f"<li>{v}</li>" for v in verdict_lines)}</ol></div>
<div class=two>
<table><thead><tr><th>Rota boyunca (ground truth)</th>{head}<th>Δ</th></tr></thead>
<tbody>{"".join(rows["genel"])}</tbody></table>
<table><thead><tr><th>PX4 kaydından ve Vision'dan (– = yok)</th>{head}<th></th></tr></thead>
<tbody>{"".join(rows["px4"])}</tbody></table>
</div>
{settings}
<p class=foot>Kalın: o satırda daha iyi olan, yalnız sonucun ayıramadığı denemeler arasında (aynı uzunlukta kayıt;
hepsi takip modunda kalmış ya da aynı anda kopmuş). Δ = {len(summaries)}. − 1. deneme. "En az yarısı" =
sim_yon_paylas'ın "hedef var" eşiği.
Kayıp = görünen &lt; %50 en az 0,3 sn. Yön hatası: insanın dron burnuna göre açısı. İstenen uzaklık: AUTO FOLLOW'da
(yükseklik − AF_TGT_HGT) / tan(AF_TRK_ANG), Follow Target'ta FLW_TGT_DST. Ölçümdür; geçti/kaldı eşiği m01'in
işi.{(" " + warn) if warn else ""}</p>
<img src="{img(out / "zaman.png")}" alt="Zaman grafikleri" style="margin-top:1.5mm">
<img src="{img(out / "bolumler.png")}" alt="Bölüm grafikleri ve üstten görünüş" style="margin-top:1mm">
{picture}
<div class=foot>Deneme klasörleri: {"; ".join(html.escape(Path(s["klasor"]).name) for s in summaries)} · üreten:
tez/sim/karsilastir.py · eğriler: PlotJuggler-3.17.2 -n -l plotjuggler_karsilastir.xml · videolar yan yana:
yan_yana.mp4 · bütün ölçümler yan yana: karsilastirma.csv</div>
</body></html>"""


def to_pdf(html_path: Path, pdf_path: Path) -> bool:
    """rapor.pdf from rapor.html with headless Chrome (no window, a throwaway profile); False without Chrome, or if it
    fails or is not done after PDF_WAIT."""
    chrome = shutil.which("google-chrome") or shutil.which("chromium")
    if not chrome:
        return False
    try:
        CHROME_PROFILE.mkdir(parents=True, exist_ok=True)
        done = subprocess.run(
            [chrome, "--headless=new", "--disable-gpu", "--no-first-run", "--no-pdf-header-footer",
             f"--user-data-dir={CHROME_PROFILE}", f"--print-to-pdf={pdf_path}", html_path.as_uri()],
            capture_output=True, text=True, timeout=PDF_WAIT, check=False,
        )  # fmt: skip
    except (OSError, subprocess.TimeoutExpired):
        return False
    return done.returncode == 0 and pdf_path.is_file()


def output_name(folders: list[Path]) -> str:
    """The name of the output folder: the trial folders' names (with their dates and times, so that two pairs of
    trials of one name, as sim_kayit's default "deneme", never share a folder); shortened with a hash of the whole
    if it would be too long for a folder name."""
    name = "__".join(f.name for f in folders)
    if len(name.encode()) <= 200:
        return name
    digest = hashlib.sha1(name.encode()).hexdigest()[:10]
    return "__".join(f.name[:19] for f in folders) + "_" + digest


def find_folders(names: list[str], root: Path) -> list[Path]:
    """The trial folders the command was given (by name, folder name or path), or the two newest."""
    if not names:
        latest = dk.latest_trials(root, 2)
        if len(latest) < 2:
            raise FileNotFoundError(f"{root} içinde iki deneme yok: karşılaştırılacak denemeleri adlarıyla ver")
        return latest
    return [dk.find_trial(name, root) for name in names]


def main() -> int:
    """sim_karsilastir [deneme ...]: 0 when the comparison is written, 1 if a trial cannot be found or read."""
    parser = argparse.ArgumentParser(
        prog="sim_karsilastir", description="İki ya da üç denemeyi karşılaştırır (rapor, grafikler, yan yana video)"
    )
    parser.add_argument(
        "denemeler", nargs="*", help="deneme adları, klasör adları ya da yolları (verilmezse en yeni iki)"
    )
    parser.add_argument("--kok", type=Path, default=dk.ROOT, help=f"deneme klasörlerinin yeri (varsayılan {dk.ROOT})")
    parser.add_argument("--cikti-klasoru", type=Path, help=f"varsayılan {dk.COMPARISONS}/<klasör1>__<klasör2>")
    add_renamed_option(parser, "--cikti", "--cikti-klasoru")
    parser.add_argument("--pdf-yok", action="store_true", help="PDF üretme (yalnız HTML)")
    parser.add_argument("--video-yok", action="store_true", help="yan yana video üretme")
    arguments = parser.parse_args()
    plt.switch_backend("Agg")  # files only, never a window
    try:
        folders = find_folders(arguments.denemeler, arguments.kok)
    except FileNotFoundError as error:
        print(f"HATA: {error}")
        return 1
    if not 2 <= len(folders) <= len(COLORS):
        print(f"HATA: iki ya da üç deneme ver (verilen: {len(folders)}).")
        return 1
    try:
        summaries = [ozet.write_summary(f) for f in folders]
    except (FileNotFoundError, ValueError) as error:
        print(f"HATA: {error}")
        return 1
    trials = [ozet.read_trial(f, with_ulog=True) for f in folders]
    tables = [ozet.merged_table(t) for t in trials]
    out = arguments.cikti_klasoru or dk.COMPARISONS / output_name(folders)
    out.mkdir(parents=True, exist_ok=True)
    for name in OUTPUTS:  # what an earlier comparison into this folder made: never shown as this one's
        (out / name).unlink(missing_ok=True)
    style()
    plot_time(summaries, tables, out / "zaman.png")
    plot_sections(summaries, trials, out / "bolumler.png")
    decision = decide(summaries, trials)
    lines = verdict(summaries, tables, decision)
    text = text_table(summaries, lines)
    (out / "karsilastirma.txt").write_text(text, encoding="utf-8")
    print(text, flush=True)  # before the video and the PDF: whatever becomes of them, the result is on the screen
    metrics_csv(summaries, out / "karsilastirma.csv")
    plotjuggler_layout(
        summaries, prefixes_for(summaries), tables, out / "plotjuggler_karsilastir.xml",
        max(s["rota"]["sure_s"] for s in summaries) + 3,
    )  # fmt: skip
    video = None if arguments.video_yok else side_by_side(trials, tables, out)
    still = out / "yan_yana_kare.png" if video else None
    (out / "rapor.html").write_text(html_report(summaries, decision, lines, out, still), encoding="utf-8")
    pdf = False if arguments.pdf_yok else to_pdf(out / "rapor.html", out / "rapor.pdf")
    made = ["karsilastirma.txt", "zaman.png", "bolumler.png", "rapor.html"] + (["rapor.pdf"] if pdf else [])
    made += ["karsilastirma.csv", "plotjuggler_karsilastir.xml"] + ([video] if video else [])
    print(f"\nYazıldı: {out}/\n  " + ", ".join(made))
    if not pdf and not arguments.pdf_yok:
        print("PDF üretilemedi (Chrome yok, hata verdi ya da çok uzun sürdü); rapor.html tarayıcıda açılabilir.")
    print(f"Eğriler PlotJuggler'da: o klasörde {PLOTJUGGLER} -n -l plotjuggler_karsilastir.xml")
    return 0


if __name__ == "__main__":
    sys.exit(main())
