"""How fast the real model finds a person who comes back into the picture (m06,
agent-os/specs/2026-12-24-m06-yeniden-bulma): the drone hovers at 9 m, AUTO FOLLOW is off, the person walks the
section sinirlar of the route model_testi, which leaves the picture over each of its four edges and comes back. Every
run is a simulation of its own without windows, opened as in takip_olcumu.py.

    P=~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python       # the analysis environment (tez/env/VERSIONS.md)
    $P tez/sim/yeniden_bulma.py kos 1.4_1 --kok <folder> --vision <Vision repository>    # one run: speed_repeat
    $P tez/sim/yeniden_bulma.py tablo --kok <folder>                                     # the table

Two runs can go beside each other, with --ornek 1 and 2 (the model reaches the laptop's limit with two).
"""

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

import ozet
import takip_olcumu as to
from sim_ortak import speed_text

ROUTE, SECTION = "model_testi", "sinirlar"
EDGES = ("sağ", "sol", "yakın", "uzak")  # the order in which the person comes back over them on the route
SPEEDS = (1.4, 3.5)  # [m/s] of the person: walking, running
REPEATS = 3
CONDITION, TIMING = to.CONDITIONS["model"], to.TIMINGS["pi"]
STEADY_S = 1.0  # [s] without a missed frame: a single one stops the drone (takip_olcumu, part C)
FRAME_S = 1 / TIMING.rate  # [s] between two frames of the camera
RETURNS = "yeniden_bulma.json"  # next to ozet.json: what measure() finds


# --- the measure -----------------------------------------------------------------------------------------------------


@dataclass
class Return:
    """One time the person comes back into the picture. The times are None if the person was not found (so)."""

    edge: str
    t: float  # [s] of the first frame with a part of the person in it
    first: float | None  # [s] from there to the first frame the person is found in
    after_half: float | None  # [s] to that frame from the first one with at least half of the person in it
    steady: float | None  # [s] from t to the first frame from which on they are found for STEADY_S in every frame
    share: float | None  # [%] of the person in the picture when they are first found
    steady_share: float | None  # [%] and when the steady time begins


def edge_of(box: np.ndarray, size: tuple[int, int]) -> str:
    """The edge of the picture that the true box (u_min, v_min, u_max, v_max) goes beyond most."""
    beyond = {"sağ": box[2] - size[0], "sol": -box[0], "yakın": box[3] - size[1], "uzak": -box[1]}
    return max(beyond, key=lambda edge: beyond[edge])


def returns(
    t: np.ndarray, visible: np.ndarray, found: np.ndarray, box: np.ndarray, size: tuple[int, int]
) -> list[Return]:
    """The returns in these frames: their time, the share of the person in the picture, whether the model found
    them, the true box. A return begins after the person was wholly out for at least ozet.LOSS_MIN_S and lasts
    until they are again."""
    gone = [(a, a + length) for a, length in ozet.stretches(visible <= 0, t) if length >= ozet.LOSS_MIN_S]
    out = []
    for i, (_, back) in enumerate(gone):
        until = gone[i + 1][0] if i + 1 < len(gone) else np.inf
        own = np.flatnonzero((t >= back) & (t < until))
        if not len(own):  # the record ends with an empty picture
            continue
        start, hits = t[own[0]], own[found[own]]
        half = own[visible[own] >= ozet.HALF]
        steady = [k for k in hits if t[own[-1]] >= t[k] + STEADY_S - FRAME_S and _unbroken(t, found, own, k)]
        out.append(
            Return(
                edge=edge_of(box[own[0]], size),
                t=float(start),
                first=float(t[hits[0]] - start) if len(hits) else None,
                after_half=float(t[hits[0]] - t[half[0]]) if len(hits) and len(half) else None,
                steady=float(t[steady[0]] - start) if steady else None,
                share=float(100 * visible[hits[0]]) if len(hits) else None,
                steady_share=float(100 * visible[steady[0]]) if steady else None,
            )
        )
    return out


def _unbroken(t: np.ndarray, found: np.ndarray, own: np.ndarray, first: int) -> bool:
    """Whether the person is found in every frame of the STEADY_S that begin with this one."""
    during = own[(t[own] >= t[first]) & (t[own] < t[first] + STEADY_S - FRAME_S / 2)]
    return bool(found[during].all())


def measure(trial: Path) -> dict[str, Any]:
    """The returns of a recorded trial, the frames a second, and the false alarms while the picture was empty."""
    read = ozet.read_trial(trial, with_ulog=False)
    if read.detections is None:
        raise FileNotFoundError(f"{trial}: {ozet.dk.DETECTIONS} yok")
    d = read.detections
    d = d[(d.t_kare >= read.route_start) & (d.t_kare <= read.route_end)].reset_index(drop=True)
    truth, near, _, found = ozet.match_boxes(read, d)
    t, visible = d.t_kare.to_numpy(dtype=float)[near], truth.visible.to_numpy(dtype=float)[near]
    box = truth[["box_u_min", "box_v_min", "box_u_max", "box_v_max"]].to_numpy(dtype=float)[near]
    alarms = (d.kutu_sayisi.to_numpy() > 0)[near] & (visible <= 0)
    back = returns(t, visible, found[near], box, ozet.camera_size(read))
    return {
        "kare_hizi": round((len(t) - 1) / float(t[-1] - t[0]), 2),
        "bos_kare": int((visible <= 0).sum()),
        "yanlis_alarm": int(alarms.sum()),
        "kenarlar": [r.edge for r in back],
        "donusler": [
            {
                "kenar": r.edge,
                "t_rota_s": round(r.t - read.route_start, 2),
                "ilk_s": r.first,
                "yarisindan_s": r.after_half,
                "kesintisiz_s": r.steady,
                "gorunen_yuzde": r.share,
                "kesintisiz_gorunen_yuzde": r.steady_share,
            }
            for r in back
        ],
    }


# --- the runs --------------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Case:
    """One run."""

    speed: float
    repeat: int

    @property
    def name(self) -> str:
        return f"{self.speed}_{self.repeat}"

    @classmethod
    def read(cls, name: str) -> "Case":
        speed, repeat = name.split("_")
        case = cls(float(speed), int(repeat))
        if case not in plan():
            raise ValueError(name)
        return case


def plan() -> list[Case]:
    return [Case(speed, repeat) for repeat in range(1, REPEATS + 1) for speed in SPEEDS]


def invalid_reasons(summary: dict[str, Any], measured: dict[str, Any], case: Case) -> list[str]:
    """Why the run does not count (the spec's "Geçerli koşu"); empty if it does."""
    reasons = []
    speed, least = summary["kart"]["sim"].get("sim_hizi_ortalama"), to.SPEED_MIN * to.MODEL_SPEED
    if speed is None or speed < least:
        reasons.append(f"sim hızı {speed} (en az {least:.3g})")
    if measured["kare_hizi"] < to.RATE_MIN * TIMING.rate:
        reasons.append(f"saniyede {measured['kare_hizi']} kare işlendi (beklenen {TIMING.rate:g})")
    walked = summary["rota"]["insan_hizi"]
    if walked["degisti"] or walked["hiz_m_s"] != case.speed:
        reasons.append(f"insan {speed_text(walked['hiz_m_s'])} yürüdü (istenen {speed_text(case.speed)})")
    if summary["rota"]["son_yuzde"] < to.ROUTE_DONE:
        reasons.append(f"rota yarım kaldı (%{summary['rota']['son_yuzde']})")
    if tuple(measured["kenarlar"]) != EDGES:
        reasons.append(f"dört dönüş yok: {', '.join(measured['kenarlar']) or 'hiç'}")
    return reasons


def fly(run: to.Run, vision: Path, case: Case) -> None:
    """The whole run, until the route ends; RunError if it cannot be one that counts."""
    record = to.prepare(run, vision, CONDITION, TIMING, {}, f"yeniden bulma: {case.name}")
    route = run.start("rota", [sys.executable, "-B", to.SIM / "rota.py", ROUTE, SECTION, "--hiz", case.speed])
    if route.wait(30) != 0:
        raise to.RunError(f"rota başlamadı: {run.screen('rota')[-300:]}")
    run.say(f"rota başladı: {ROUTE} {SECTION}, {case.speed:g} m/s")
    begun = time.monotonic()
    while not to.route_ended(run):
        time.sleep(1)
        if other := to.other_simulation():
            raise to.OtherSimulationError(f"başka bir sim açıldı: {other}")
        if record.poll() is not None:
            raise to.RunError("kayıt koşu bitmeden durdu")
        if time.monotonic() - begun > to.LONGEST_S / run.sim_speed:
            raise to.RunError(f"rota {to.LONGEST_S:g} sn'de bitmedi")
    run.say("rota bitti")
    run.rest(3)


def run_case(case: Case, root: Path, vision: Path, build: Path, instance: int) -> int:
    """One run, its summary and its returns; the exit code."""
    if other := to.other_simulation():
        print(f"Açık bir sim var: {other}. Koşu başlatılmadı.")
        return to.STOPPED
    run = to.Run(to.next_folder(root, case.name), instance, build, to.MODEL_SPEED)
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
    summary = to.summarize(run, trial, with_chain=True)
    if summary is None:
        return 1
    measured = measure(trial)
    (trial / RETURNS).write_text(json.dumps(measured, ensure_ascii=False, indent=1), encoding="utf-8")
    reasons = invalid_reasons(summary, measured, case)
    found = ", ".join(f"{r['kenar']} {number(r['ilk_s'])}" for r in measured["donusler"])
    run.say(f"{case.name}: {found} sn" + (f"  SAYILMAZ: {'; '.join(reasons)}" if reasons else ""))
    return 0


# --- the table -------------------------------------------------------------------------------------------------------


def attempts(root: Path, case: Case) -> list[tuple[Path, dict[str, Any], dict[str, Any]]]:
    """(folder, ozet.json, the returns) of the finished attempts of a run, in their order; the returns measured
    again from the tables of the record."""
    done = sorted((root / case.name).glob("*/20*/ozet.json"), key=lambda p: int(p.parts[-3]))
    return [(p.parent, json.loads(p.read_text(encoding="utf-8")), measure(p.parent)) for p in done]


def number(value: float | None, digits: int = 2) -> str:
    return "–" if value is None else f"{value:.{digits}f}".replace(".", ",").replace("-", "−")


def cell(values: list[float | None], digits: int = 2, worst: Callable[[Iterable[float]], float] = max) -> str:
    """The middle and the worst of the repeats, and how many have no value."""
    known = [v for v in values if v is not None]
    missing = f"{len(values) - len(known)}/{len(values)} yok" if len(known) < len(values) else ""
    text = f"{number(float(np.median(known)), digits)} ({number(worst(known), digits)})" if known else ""
    return "; ".join(filter(None, [text, missing]))


COLUMNS = (
    "İnsan (m/s)",
    "Kenar",
    "Bulundu",
    "İlk bulma (sn)",
    "Yarısı görününce (sn)",
    "Görünen pay (%)",
    "Kesintisiz (sn)",
    "O anda görünen pay (%)",
)


def table(runs: dict[Case, list[dict[str, Any]]]) -> str:
    """The returns of the runs as Markdown: a row for every speed and edge."""
    lines = [
        "| " + " | ".join(COLUMNS) + " |",
        "|" + "---|" * len(COLUMNS),
    ]
    for speed in SPEEDS:
        for edge in EDGES:
            own = [r for case, back in runs.items() if case.speed == speed for r in back if r["kenar"] == edge]
            if not own:
                continue
            row = [
                number(speed, 1),
                edge,
                f"{sum(r['ilk_s'] is not None for r in own)}/{len(own)}",
                cell([r["ilk_s"] for r in own]),
                cell([r["yarisindan_s"] for r in own]),
                cell([r["gorunen_yuzde"] for r in own], 0, min),
                cell([r["kesintisiz_s"] for r in own]),
                cell([r["kesintisiz_gorunen_yuzde"] for r in own], 0, min),
            ]
            lines.append("| " + " | ".join(row) + " |")
    return "\n".join(lines)


def report(root: Path) -> str:
    """The table of the runs that count, the false alarms, and the runs that do not count."""
    good: dict[Case, dict[str, Any]] = {}
    bad = []
    for case in plan():
        for folder, summary, measured in attempts(root, case):
            if reasons := invalid_reasons(summary, measured, case):
                bad.append(f"- {case.name}, {folder.parent.name}. deneme: {'; '.join(reasons)}")
            else:
                good.setdefault(case, measured)
    empty, alarms = (sum(m[key] for m in good.values()) for key in ("bos_kare", "yanlis_alarm"))
    lines = [f"Geçerli koşu: {len(good)}/{len(plan())}. Hücre: tekrarların ortancası (en kötüsü).", ""]
    lines += [table({case: m["donusler"] for case, m in good.items()}), ""]
    lines.append(f"Kadraj boşken {empty} karenin {alarms}'inde model kutu verdi.")
    return "\n".join([*lines, *(["", "Sayılmayan koşular:", "", *bad] if bad else [])])


# --- the command -----------------------------------------------------------------------------------------------------


def arguments(words: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Görüntüye dönen insanın yeniden bulunma süresi: penceresiz koşular")
    commands = parser.add_subparsers(dest="komut", required=True)
    one = commands.add_parser("kos", help="tek koşu")
    one.add_argument("kosu", type=Case.read, help=f"<hız>_<tekrar>: {', '.join(c.name for c in plan())}")
    one.add_argument("--ornek", type=to.instance_number, default=1, help="PX4'ün örnek numarası (1–9)")
    one.add_argument("--vision", type=Path, required=True, help="Vision deposunun klasörü")
    one.add_argument("--derleme", type=Path, default=to.REPO / "build/px4_sitl_default", help="PX4'ün derlemesi")
    for command in (one, commands.add_parser("tablo", help="sonuç tablosu (Markdown)")):
        command.add_argument("--kok", type=Path, required=True, help="koşuların klasörü (deponun dışında)")
    return parser.parse_args(words)


def main() -> int:
    a = arguments()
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
