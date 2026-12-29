"""Did a change of the code break the following? (m17, agent-os/specs/2026-12-29-m17-regresyon-testi). A few short
flights in the simulation, without windows, compared with the reference in the repository (regresyon_referansi.json:
the same flights with the code before the change).

    sim_regresyon                        # the follow code: three flights beside each other, ~2.5 minutes
    sim_regresyon --preset <name>        # the detection: one flight with this preset of the Vision chain
    sim_regresyon --ayar AF_K_FF=0.5     # with another parameter of PX4, only in this test
    sim_regresyon --referans-yaz 6       # the reference from now on: so many repeats of the code as it is

The flights are takip_olcumu.py's runs, on a short route of their own (regresyon_rotasi.txt). What the drone does is
almost the same in every repeat (spec, "Eldekiler"), so one flight of each kind is enough.
"""

import argparse
import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

import ozet
import takip_olcumu as to

SIM = Path(__file__).resolve().parent
REPO = SIM.parents[1]
ROUTE = SIM / "regresyon_rotasi.txt"
REFERENCE = SIM / "regresyon_referansi.json"
OUTPUT = Path.home() / "auto-follow-kayitlar" / "regresyon"  # outside every repository
OWN_PRESETS = Path.home() / "auto-follow-kayitlar" / "tarifler"  # where the interface saves a preset
FOLLOW_CODE = "src/modules/auto_follow"
POSITION, HOLD = 2, 4  # vehicle_status.nav_state
WAITING = 2  # auto_follow_status.state: KAYIP_BEKLE
APART_S = 6  # [s] between the openings of two simulations: together they are too much for the computer
ATTEMPTS = 2  # the second one alone, with nothing beside it
RESULT = "sonuc.json"  # of one flight, in its folder

# --- the flights -----------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Flight:
    """One kind of flight; case: what takip_olcumu.py flies, None for the one with the safety behaviours."""

    text: str
    case: to.Case | None


FLIGHTS = {
    "yuruyus": Flight("yürüyen insan, 1,4 m/s", to.Case(1.4, "pi", "varsayilan", 1)),
    "kosu": Flight("koşan insan, 2,5 m/s, AF_VEL_MAX 5", to.Case(2.5, "pi", "hizsiniri", 1)),
    "guvenlik": Flight("kaybolma, susan zincir, stick", None),
    "algilama": Flight("yürüyen insan, 1,4 m/s, gerçek model", to.Case(1.4, "pi", "varsayilan", 1, "model")),
}
CONTROL = ("yuruyus", "kosu", "guvenlik")  # the longest first
DETECTION = ("algilama",)

LESS, MORE, NEITHER = -1, 1, 0  # which way a measure gets better; NEITHER: a change is only told


@dataclass(frozen=True)
class Measure:
    text: str
    better: int
    margin: float  # the smallest difference that means something
    digits: int = 1
    decides: bool = False  # worse here is worse, whatever else got better: the person leaves the picture


MEASURES = {
    "gorunme": Measure("insan görüntüde (%)", MORE, 1, decides=True),
    "uzaklik": Measure("uzaklık hatası (m)", LESS, 0.15, 2),
    "yon": Measure("yön hatası (derece)", LESS, 0.3, 2),
    "egim": Measure("en büyük eğim (derece)", LESS, 0.7),
    "donus": Measure("en hızlı dönüş (derece/sn)", LESS, 1),
    "bekleme": Measure("hedefsiz bekleme (kez)", LESS, 0.5, 0, decides=True),
    "kestirim": Measure("insanın yerini kestirme hatası (m)", LESS, 0.15, 2),
    "gecikme": Measure("yönün gecikmesi (ms)", LESS, 10, 0),
    "takip_s": Measure("takip süresi (sn)", MORE, 2, decides=True),
    "bulunan": Measure("insanın bulunduğu kare (%)", MORE, 1),
    "bulunamama": Measure("en uzun bulunamama (sn)", LESS, 0.2, 2),
    "model_yon": Measure("modelin yön hatası (derece)", LESS, 0.1, 2),
    "kayip_hold": Measure("insan kaybolunca Hold (sn)", NEITHER, 0.2, 2),
    "susma_hold": Measure("zincir susunca Hold (sn)", NEITHER, 0.2, 2),
    "stick_position": Measure("stickten sonra Position (sn)", LESS, 0.2, 2),
}
ONLY_MODEL = ("takip_s", "bulunan", "bulunamama", "model_yon")
BEHAVIOURS = {
    "kisa_kayip": "insan 0,5 sn görünmeyince takip sürüyor",
    "uzun_kayip": "insan 3 sn görünmeyince Hold",
    "kendiliginden": "insan dönünce takip kendiliğinden açılmıyor",
    "susma": "zincir susunca Hold",
    "stick": "stick oynayınca Position",
}
# a step of a flight that needs the follow code: if it never comes, the code is broken, not the computer
STEPS_OF_THE_CODE = {
    "ilk yönler": "takip modu gelen yönleri kabul etmiyor",
    "AUTO FOLLOW": "AUTO FOLLOW açılınca takip başlamıyor",
}


def route_measures(summary: dict[str, Any], followed: dict[str, Any], model: bool) -> dict[str, float]:
    """The measures of a flight on the route; followed: takip_olcumu's followed_truth."""
    px4, moved = summary["px4"]["genel"], summary["hareket"]
    found = {
        "gorunme": followed["en_az_yarisi_goruntude_yuzde"],
        "uzaklik": moved["uzaklik_hatasi_mutlak_p95_m"],
        "yon": followed["yon_hatasi_mutlak_p95_derece"],
        "egim": moved["egim_en_cok_derece"],
        "donus": moved["donus_en_cok_derece_s"],
        "bekleme": px4["kayip_bekle_girisi"],
        "kestirim": px4["hedef_konum_kestirimi_hatasi_p95_m"],
        "gecikme": px4["gecikme_ortanca_ms"],
    }
    if model:
        found |= {
            "takip_s": moved["takip_s"],
            "bulunan": moved["yakalama_yuzde"],
            "bulunamama": moved["en_uzun_bulunamama_s"],
            "model_yon": moved["yon_farki_p95_derece"],
        }
    return {name: round(float(value), 3) for name, value in found.items() if value is not None}


def unusable(summary: dict[str, Any], case: to.Case) -> list[str]:
    """Why a flight on the route tells nothing about the code: takip_olcumu's reasons, but the directions are counted
    where the chain sends them. Those that PX4 does not accept are the code's own fault, and a result."""
    reasons = [r for r in to.invalid_reasons(summary, case) if not r.startswith("saniyede")]
    seconds, _ = to.followed_seconds(summary)
    sent, asked = summary.get("hareket", {}).get("kare", 0) / max(seconds, 1e-3), to.ALL_TIMINGS[case.timing].rate
    return reasons + ([f"zincir saniyede {sent:.1f} yön yolladı (beklenen {asked:g})"] if sent < 0.9 * asked else [])


# --- the flight with the safety behaviours ---------------------------------------------------------------------------


class Pilot(to.Run):
    """A run with a radio control whose pitch stick can be moved."""

    stick = 0.0  # -1 ... 1

    def heartbeats(self) -> None:
        threading.Thread(target=super().heartbeats, daemon=True).start()
        while self.station is None and not self.ended.wait(0.05):
            pass
        while not self.ended.wait(0.05):
            with contextlib.suppress(OSError):
                self.station.mav.manual_control_send(self.instance + 1, round(1000 * self.stick), 0, 500, 0, 0)

    def px4_time(self) -> float:
        """[s] of PX4's clock, that of its log."""
        return self.field("auto_follow_status", "timestamp") / 1e6


def follow(run: to.Run) -> None:
    def following() -> bool:
        run.px4("commander", "mode", "ext1")
        return run.field("auto_follow_status", "state") == to.FOLLOWING

    run.wait("AUTO FOLLOW", following, 10)
    run.rest(2)


def fly_safety(run: Pilot, vision: Path, more: dict[str, Any]) -> dict[str, float]:
    """The person stands still; when each thing began, by PX4's clock."""
    record = to.prepare(run, vision, to.CONDITIONS[""], to.TIMINGS["pi"], more, "regresyon: güvenlik")
    hide, marks = run.hider(), {}

    def mark(name: str) -> None:
        marks[name] = run.px4_time()

    follow(run)
    mark("kisa_kayip")
    hide(0.5)
    run.rest(3)
    mark("uzun_kayip")
    hide(3)
    run.rest(5)  # the person is there again for 2 s
    mark("uzun_kayip_sonu")
    follow(run)
    mark("susma")
    run.freeze(3)
    run.rest(1)
    follow(run)
    mark("stick")
    run.stick = 0.5
    run.rest(0.6)
    run.stick = 0.0
    run.rest(1.5)
    mark("son")
    if record.poll() is not None:
        raise to.RunError("kayıt koşu bitmeden durdu")
    return marks


Series = tuple[np.ndarray, np.ndarray]  # [s] of PX4's clock, and the value from then on


def within(series: Series, begin: float, end: float) -> Series:
    t, value = series
    inside = (t >= begin) & (t < end)
    return t[inside], value[inside]


def first(series: Series, wanted: float) -> float | None:
    """When the value is first the wanted one."""
    t, value = series
    return float(t[value == wanted][0]) if np.any(value == wanted) else None


def safety(marks: dict[str, float], mode: Series, state: Series, arrival: Series, stick: Series) -> dict[str, Any]:
    """What the drone did when something happened. arrival: when the last direction came [s]."""
    behaviours, measures = {}, {}

    def part(name: str, end: str) -> tuple[Series, Series]:
        return within(mode, marks[name], marks[end]), within(state, marks[name], marks[end])

    modes, states = part("kisa_kayip", "uzun_kayip")
    behaviours["kisa_kayip"] = bool(np.all(modes[1] == to.AUTO_FOLLOW)) and states[1][-1] == to.FOLLOWING
    seen = bool(np.any(states[1] == WAITING))  # that the person was gone

    modes, states = part("uzun_kayip", "uzun_kayip_sonu")
    held = first(modes, HOLD)
    behaviours["uzun_kayip"] = held is not None
    behaviours["kendiliginden"] = held is not None and modes[1][-1] == HOLD
    if held is not None and len(followed := states[0][(states[1] == to.FOLLOWING) & (states[0] < held)]):
        measures["kayip_hold"] = held - float(followed[-1])

    modes, _ = part("susma", "stick")
    held = first(modes, HOLD)
    behaviours["susma"] = held is not None
    if held is not None and len(came := within(arrival, marks["susma"], held)[1]):
        measures["susma_hold"] = held - float(came[-1])

    modes, _ = part("stick", "son")
    taken = first(modes, POSITION)
    behaviours["stick"] = taken is not None
    moved = within(stick, marks["stick"], marks["son"])
    if taken is not None and np.any(abs(moved[1]) > 0.1):
        # the log has the stick five times a second: the mode can be there before it
        measures["stick_position"] = max(0.0, taken - float(moved[0][abs(moved[1]) > 0.1][0]))
    return {
        "davranis": {name: bool(done) for name, done in behaviours.items()},
        "olculer": {name: round(value, 3) for name, value in measures.items()},
        "sayilmaz": [] if seen else ["insan saklanmadı"],
    }


def read_safety(trial: Path, marks: dict[str, float]) -> dict[str, Any]:
    data = to.logged(trial, ["vehicle_status", "auto_follow_status", "manual_control_setpoint"])
    status, own, sticks = (data[n] for n in ("vehicle_status", "auto_follow_status", "manual_control_setpoint"))

    def series(topic: dict[str, np.ndarray], field: str, scale: float = 1) -> Series:
        return topic["timestamp"] / 1e6, topic[field] * scale

    return safety(
        marks,
        series(status, "nav_state"),
        series(own, "state"),
        series(own, "los_timestamp", 1e-6),
        series(sticks, "pitch"),
    )


# --- one flight ------------------------------------------------------------------------------------------------------


def fault(error: BaseException, run: to.Run) -> str | None:
    """What the code did wrong if the flight stopped for it, None if something else stopped it."""
    px4 = run.children.get("px4")
    if px4 is not None and px4.poll() not in (None, 0):
        return "PX4 uçarken çöktü"
    return next((text for step, text in STEPS_OF_THE_CODE.items() if str(error).startswith(f"{step}:")), None)


def fly_one(
    name: str, folder: Path, vision: Path, build: Path, instance: int, more: dict[str, Any], preset: Any
) -> int:
    """One flight, and what came out of it in RESULT; the exit code of takip_olcumu's runs."""
    flight, case = FLIGHTS[name], FLIGHTS[name].case
    run = (Pilot if case is None else to.Run)(folder, instance, build, case.sim_speed if case else 1.0)
    told: dict[str, Any] = {"davranis": {}, "olculer": {}, "sayilmaz": [], "bozuk": [], "birakildi": None}
    marks: dict[str, float] = {}
    code = 0
    try:
        if other := to.other_simulation():
            raise to.OtherSimulationError(f"başka bir sim açıldı: {other}")
        if isinstance(run, Pilot):
            marks = fly_safety(run, vision, more)
        else:
            to.fly(run, vision, case, ROUTE, more, preset)
    except (to.RunError, subprocess.TimeoutExpired) as error:
        run.say(f"HATA: {error}")
        code = to.STOPPED if isinstance(error, to.OtherSimulationError) else 1
        wrong = fault(error, run)
        told["bozuk" if wrong else "sayilmaz"].append(wrong or str(error))
    finally:
        run.close()
    shutil.rmtree(folder / "etc", ignore_errors=True)
    if not code:
        trial = next(folder.glob("20*/"))
        if case is None:
            told |= read_safety(trial, marks)
        else:
            told |= read_route(run, trial, case)
    (folder / RESULT).write_text(json.dumps(told, ensure_ascii=False, indent=1), encoding="utf-8")
    run.say(f"{flight.text}: bitti")
    return code


def read_route(run: to.Run, trial: Path, case: to.Case) -> dict[str, Any]:
    summary = to.summarize(run, trial, with_chain=True)
    if summary is None or not summary["px4"] or not to.spans(summary):
        return {"sayilmaz": ["özet çıkmadı"]}
    condition = to.ALL_CONDITIONS[case.condition]
    summary["hareket"] = to.write_motion(trial, summary, condition)
    lost = to.loss(summary)
    followed = to.followed_truth(ozet.read_trial(trial, with_ulog=False), to.spans(summary))
    return {
        "olculer": route_measures(summary, followed, condition.model),
        "sayilmaz": unusable(summary, case),
        "birakildi": f"{lost['bolum']} bölümünde" if lost else None,
    }


# --- the comparison --------------------------------------------------------------------------------------------------

SAME, BETTER, WORSE, CHANGED, BROKEN, UNKNOWN = "AYNI", "DAHA İYİ", "DAHA KÖTÜ", "DEĞİŞTİ", "BOZULDU", "ÖLÇÜLEMEDİ"


def judge(measure: Measure, now: float, before: list[float]) -> str:
    """How a value stands to those of the reference: outside of them by more than their own spread and the margin."""
    low, high = min(before), max(before)
    room = max(measure.margin, high - low)
    if low - room <= now <= high + room:
        return SAME
    if measure.better == NEITHER:
        return CHANGED
    return BETTER if (now > high) == (measure.better == MORE) else WORSE


@dataclass(frozen=True)
class Row:
    flight: str
    text: str
    now: str
    before: str
    verdict: str
    decides: bool = False


def number(value: float, digits: int) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def compare_flight(name: str, told: dict[str, Any], reference: dict[str, Any]) -> list[Row]:
    """The rows of one flight. A flight that is not usable has only the reason."""
    if told["bozuk"]:
        return [Row(name, text, "", "", BROKEN) for text in told["bozuk"]]
    if told["sayilmaz"]:
        return [Row(name, text, "", "", UNKNOWN) for text in told["sayilmaz"]]
    rows = []
    for key, done in told["davranis"].items():
        rows.append(Row(name, BEHAVIOURS[key], "evet" if done else "HAYIR", "evet", SAME if done else BROKEN))
    if told["birakildi"] and not any(reference["birakildi"]):
        rows.append(Row(name, f"insan bırakıldı ({told['birakildi']})", "EVET", "hayır", BROKEN))
    for key, value in told["olculer"].items():
        before, measure = reference["olculer"].get(key), MEASURES[key]
        if not before:
            continue
        low, high = number(min(before), measure.digits), number(max(before), measure.digits)
        shown = low if low == high else f"{low}–{high}"
        judged = judge(measure, value, before)
        rows.append(Row(name, measure.text, number(value, measure.digits), shown, judged, measure.decides))
    return rows


def verdict(rows: list[Row]) -> str:
    """One word for the whole test. What broke counts more than what could not be measured."""
    found = {row.verdict for row in rows}
    if BROKEN in found:
        return BROKEN
    if UNKNOWN in found or not rows:
        return UNKNOWN
    if any(row.verdict == WORSE and row.decides for row in rows):
        return WORSE
    if CHANGED in found or {BETTER, WORSE} <= found:
        return CHANGED
    return next((v for v in (WORSE, BETTER) if v in found), SAME)


def report(rows: list[Row], reference: dict[str, Any], commit: str) -> str:
    """The table and the verdict, as the terminal shows them."""
    lines = [f"Regresyon testi · {time.strftime('%d.%m.%Y %H:%M')} · kod {commit}"]
    preset = f", preset {reference['preset']}" if "preset" in reference else ""
    lines.append(f"Referans: {reference['tarih']}, kod {reference['commit']}{preset}")
    width = max([len(row.text) for row in rows], default=0)
    for name in dict.fromkeys(row.flight for row in rows):
        lines += ["", f"{FLIGHTS[name].text}", f"  {'':{width}}  {'şimdi':>10}  {'referans':>13}"]
        for row in (r for r in rows if r.flight == name):
            told = "" if row.verdict == SAME else f"  ← {row.verdict}"
            lines.append(f"  {row.text:{width}}  {row.now:>10}  {row.before:>13}{told}")
    counts = [(sum(r.verdict == v for r in rows), v) for v in (BROKEN, WORSE, BETTER, CHANGED, UNKNOWN)]
    told = ", ".join(f"{n} {v.lower().replace('i̇', 'i')}" for n, v in counts if n)
    lines += ["", f"SONUÇ: {verdict(rows)}" + (f" ({told})" if told else "")]
    return "\n".join(lines)


# --- the whole test --------------------------------------------------------------------------------------------------


def stale(repo: Path, build: Path) -> Path | None:
    """A file of the follow code that is newer than the build: the old code would be tested."""
    built = (build / "bin/px4").stat().st_mtime
    files = [f for f in (repo / FOLLOW_CODE).rglob("*") if f.is_file() and f.suffix != ".md"]
    return next((f for f in sorted(files) if f.stat().st_mtime > built), None)


def commit_of(repo: Path) -> str:
    """The short name of the commit, with "+" if the follow code has changes that are not committed."""

    def git(*words: str) -> str:
        return subprocess.run(["git", "-C", str(repo), *words], capture_output=True, text=True).stdout.strip()

    return git("rev-parse", "--short=10", "HEAD") + ("+" if git("status", "--porcelain", "--", FOLLOW_CODE) else "")


class Test:
    """The flights of a test beside each other, each a process of its own."""

    def __init__(self, root: Path, options: list[str]) -> None:
        self.root, self.options = root, options
        self.children: dict[str, subprocess.Popen[bytes]] = {}
        self.stop = threading.Event()

    def halt(self, *_: object) -> None:
        self.stop.set()
        for child in list(self.children.values()):
            with contextlib.suppress(ProcessLookupError):
                child.send_signal(signal.SIGTERM)

    def fly(self, name: str, folder: Path, instance: int) -> dict[str, Any]:
        """One flight; what it wrote. Its lines go to a file in the folder."""
        folder.parent.mkdir(parents=True, exist_ok=True)
        command = [sys.executable, "-B", __file__, "--ucus", name, "--kok", folder, "--ornek", instance, *self.options]
        with (folder.parent / f"{folder.name}.txt").open("wb") as screen:
            child = subprocess.Popen(
                [str(w) for w in command], stdout=screen, stderr=subprocess.STDOUT, start_new_session=True
            )
            self.children[folder.name] = child
            child.wait()
        if (folder / RESULT).exists():
            return json.loads((folder / RESULT).read_text(encoding="utf-8"))
        return {"davranis": {}, "olculer": {}, "sayilmaz": ["uçuş yarıda kaldı"], "bozuk": [], "birakildi": None}

    def beside(
        self, jobs: list[tuple[str, str]], at_once: int, say: Callable[[str], None]
    ) -> dict[str, dict[str, Any]]:
        """Every (folder name, flight), so many at a time; the results by the folder name."""
        results: dict[str, dict[str, Any]] = {}
        left, lock = list(jobs), threading.Lock()

        def work(instance: int) -> None:
            self.stop.wait(APART_S * (instance - 1))
            while not self.stop.is_set():
                with lock:
                    if not left:
                        return
                    key, name = left.pop(0)
                say(f"uçuş başladı: {FLIGHTS[name].text}")
                results[key] = self.fly(name, self.root / key, instance)
                say(f"uçuş bitti: {FLIGHTS[name].text}")

        workers = [threading.Thread(target=work, args=(i,)) for i in range(1, at_once + 1)]
        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()
        for key, name in jobs:  # what did not count goes once more, alone
            if key in results and not self.stop.is_set() and (results[key]["sayilmaz"] or results[key]["bozuk"]):
                why = "; ".join(results[key]["sayilmaz"] + results[key]["bozuk"])
                say(f"tek başına yineleniyor: {FLIGHTS[name].text} ({why})")
                results[key] = self.fly(name, self.root / f"{key}_yine", 1)
        return results


def say(text: str) -> None:
    print(f"[{time.strftime('%T')}] {text}", flush=True)


def new_reference(names: tuple[str, ...], results: dict[str, dict[str, Any]], repeats: int, commit: str) -> dict | None:
    """The reference with these flights new, None if one of them does not count or breaks something."""
    flights = {}
    for name in names:
        told = [results[f"{name}_{i}"] for i in range(1, repeats + 1)]
        bad = [t for t in told if t["sayilmaz"] or t["bozuk"] or not all(t["davranis"].values())]
        if bad:
            why = bad[0]["sayilmaz"] + bad[0]["bozuk"] or [
                BEHAVIOURS[k] for k, v in bad[0]["davranis"].items() if not v
            ]
            say(f"{name}: {len(bad)} uçuş referans olamaz: {'; '.join(why)}")
            return None
        keys = [key for key in told[0]["olculer"] if all(key in t["olculer"] for t in told)]
        flights[name] = {
            "tarih": time.strftime("%d.%m.%Y"),
            "commit": commit,
            "birakildi": [bool(t["birakildi"]) for t in told],
            "olculer": {key: [t["olculer"][key] for t in told] for key in keys},
        }
    return flights


def arguments(words: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="sim_regresyon",
        description="Kod değişince takip bozuldu mu? Simde birkaç kısa ekransız uçuş yapar, depodaki referansla "
        "karşılaştırır ve tek sözle söyler: AYNI, DAHA İYİ, DAHA KÖTÜ, DEĞİŞTİ ya da BOZULDU. Önce make px4_sitl. "
        "Açık sim, QGroundControl ve arayüz kapalı olmalı.",
    )
    parser.add_argument("--preset", help="algılamayı sınar: Vision zincirinin bu preset'iyle tek uçuş (ad ya da dosya)")
    parser.add_argument("--ayar", action="append", default=[], metavar="AD=DEĞER", help="yalnız bu testte PX4 ayarı")
    parser.add_argument("--referans-yaz", type=int, metavar="TEKRAR", help="referansı şimdiki kodla yeniler (en az 3)")
    parser.add_argument("--vision", type=Path, default=REPO.parent / "Vision", help="Vision deposunun klasörü")
    parser.add_argument("--derleme", type=Path, default=REPO / "build/px4_sitl_default", help="PX4'ün derlemesi")
    parser.add_argument("--kok", type=Path, default=OUTPUT, help=f"kayıtların klasörü (varsayılan {OUTPUT})")
    parser.add_argument("--yan-yana", type=to.instance_number, default=3, help="aynı anda kaç sim (varsayılan 3)")
    parser.add_argument("--ucus", choices=FLIGHTS, help=argparse.SUPPRESS)
    parser.add_argument("--ornek", type=to.instance_number, default=1, help=argparse.SUPPRESS)
    a = parser.parse_args(words)
    if any("=" not in word for word in a.ayar):
        parser.error("--ayar AD=DEĞER biçiminde olmalı, ör. --ayar AF_K_FF=0.5")
    if a.referans_yaz is not None and a.referans_yaz < 3:
        parser.error("--referans-yaz en az 3 tekrar ister")
    if a.referans_yaz and a.ayar:
        parser.error("referans başka bir ayarla yazılmaz")
    return a


def preset_file(name: str, vision: Path) -> Path | None:
    """The file of a preset: a path, a name in the Vision repository or one of the user's own."""
    places = [Path(name).expanduser(), vision / f"config/tarifler/{name}.yaml", OWN_PRESETS / f"{name}.yaml"]
    return next((p.resolve() for p in places if p.is_file()), None)


def another_test() -> bool:
    """Whether a flight of a test or a measurement is open: two tests would use the same PX4 instances."""
    return any(to.environment(pid).get("GZ_PARTITION", "").startswith(to.PARTITION) for pid in to.processes())


def not_ready(a: argparse.Namespace, vision: Path, build: Path) -> str | None:
    """Why the test cannot begin."""
    if other := to.other_simulation():
        return f"açık bir sim, QGroundControl ya da arayüz var: {other}. Kapatıp yeniden dene."
    if another_test():
        return "başka bir regresyon testi ya da ölçüm sürüyor. Bitince yeniden dene."
    if not (build / "bin/px4").exists():
        return "PX4 derlenmemiş. Önce make px4_sitl, sonra sim_kur."
    if a.derleme == REPO / "build/px4_sitl_default" and (newer := stale(REPO, build)):
        return f"{newer.relative_to(REPO)} derlemeden yeni. Önce make px4_sitl, sonra sim_kur."
    if not (vision / ".venv/bin/vision_zinciri").exists():
        return f"Vision zinciri kurulu değil: {vision}. Başka yerdeyse --vision <klasör>."
    if a.preset and preset_file(a.preset, vision) is None:
        return f"preset bulunamadı: {a.preset}"
    return None


def main() -> int:
    a = arguments()
    vision, build, root = (p.expanduser().resolve() for p in (a.vision, a.derleme, a.kok))
    more = dict(word.split("=", 1) for word in a.ayar)
    preset = preset_file(a.preset, vision) if a.preset else to.MODEL_PRESET
    if a.ucus:
        to.end_on_sigterm()
        return fly_one(a.ucus, root, vision, build, a.ornek, more, preset)
    if why := not_ready(a, vision, build):
        print(f"HATA: {why}")
        return 2
    options = ["--vision", str(vision), "--derleme", str(build), *(w for word in a.ayar for w in ("--ayar", word))]
    options += ["--preset", str(preset)] if a.preset else []
    names = DETECTION if a.preset else CONTROL
    commit, begun = commit_of(REPO), time.monotonic()
    reference = json.loads(REFERENCE.read_text(encoding="utf-8")) if REFERENCE.exists() else {}
    if a.referans_yaz:
        jobs = [(f"{name}_{i}", name) for i in range(1, a.referans_yaz + 1) for name in names]
    elif missing := [name for name in names if name not in reference]:
        print(f"HATA: referansta yok: {', '.join(missing)}. Değişmemiş kodla: sim_regresyon --referans-yaz 6")
        return 2
    else:
        jobs = [(name, name) for name in names]
    last = root / "son"
    shutil.rmtree(last, ignore_errors=True)  # the records of the test before: they are big
    test = Test(last, options)
    signal.signal(signal.SIGINT, test.halt)
    signal.signal(signal.SIGTERM, test.halt)
    at_once = min(a.yan_yana, len(jobs), 2 if a.preset else 9)  # the model takes the whole computer with two
    results = test.beside(jobs, at_once, say)
    if test.stop.is_set():
        print("Test yarıda kesildi; sonuç yok.")
        return 2
    if a.referans_yaz:
        flights = new_reference(names, results, a.referans_yaz, commit)
        if flights is None:
            print("Referans yazılmadı.")
            return 2
        for told in flights.values() if a.preset else ():
            told["preset"] = Path(preset).stem
        REFERENCE.write_text(json.dumps(reference | flights, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"Referans yazıldı: {REFERENCE} ({', '.join(names)}; {a.referans_yaz} tekrar). Commit et.")
        return 0
    rows = [row for name in names for row in compare_flight(name, results[name], reference[name])]
    text = report(rows, reference[names[0]], commit)
    print(f"\n{text}\n({time.monotonic() - begun:.0f} sn; kayıtlar: {last})")
    (last / "sonuc.txt").write_text(text + "\n", encoding="utf-8")
    changed = ", ".join(f"{r.flight}: {r.text} {r.now}" for r in rows if r.verdict != SAME)
    with (root / "sonuclar.txt").open("a", encoding="utf-8") as out:
        settings = " ".join([*a.ayar, *([f"preset {a.preset}"] if a.preset else [])])
        out.write(
            f"{time.strftime('%d.%m.%Y %H:%M')}  {commit}  {verdict(rows)}  {settings}  {changed}".rstrip() + "\n"
        )
    return {SAME: 0, BETTER: 0, UNKNOWN: 2}.get(verdict(rows), 1)


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    os._exit(code)  # the hider has a Node of Gazebo: sim_ortak.run_script says why
