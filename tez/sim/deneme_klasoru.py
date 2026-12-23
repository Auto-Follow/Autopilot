"""The trial folder (deneme klasörü): one folder per trial, in the simulation and later in a real flight, with the same
file names in every folder, so that the tools that read it (ozet.py, karsilastir.py, the panel) can put any two
trials side by side without being told what is where.

    ~/auto-follow-kayitlar/denemeler/<YYYY-MM-DD>_<HH-MM-SS>_<ad>/
        deneme.yaml          the card: what was tried, with which code, blocks, parameters, route, person
        px4.ulg              PX4's own log of the trial (px4_2.ulg ... if PX4 was armed again)
        gercek_degerler.csv  the ground truth of the simulation, 50 lines a second (gercek_degerler.py)
        kamera.mkv           the camera of the drone, H.264; kamera_kareler.csv: the sim time of every frame
        olaylar.txt          what happened, on the sim clock, with where it was seen (EVENT_COLUMNS)
        gazebo_kaydi.yaml    where the Gazebo log of the session is, and the sim time span of this trial in it
        algilama.csv         (Vision) the boxes of every frame          } written by the Vision chain when it is
        af_los.csv           (Vision) every AF_LOS it decided on         } started with --kayit <this folder>
        tarif.yaml           (Vision) the recipe of the chain            } (m12); read if they are there
        ozet.json, ozet.txt, <ad>.csv   made by ozet.py
        terminal/            what the programs of the recording printed

Only the standard library and PyYAML are used here, so that kayit.py can run with the Python of the system.
The ULog helpers import pyulog when they are called.
"""

import contextlib
import datetime
import fcntl
import hashlib
import io
import math
import os
import re
import unicodedata
from collections.abc import Iterable, Iterator
from pathlib import Path
from typing import Any, NamedTuple

import yaml

# --- Names ----------------------------------------------------------------------------------------------------------
ROOT = Path.home() / "auto-follow-kayitlar" / "denemeler"  # where the trial folders are (outside every repository)
COMPARISONS = Path.home() / "auto-follow-kayitlar" / "karsilastirmalar"  # where karsilastir.py writes
# Where the trials were until 23.12.2026: still read together with ROOT, never written into, never moved by a program
OLD_ROOT = Path.home() / "auto_follow_kayitlar" / "denemeler"
ACTIVE = "aktif"  # ROOT/aktif: a link to the folder being recorded, while a recording runs (for the Vision chain)
CARD = "deneme.yaml"
# The names of two blocks in the cards of the trials recorded before the short commands were renamed (Adım 47):
# read_card gives them their new names, so that ozet and karsilastir see one name for one program
OLD_BLOCK_NAMES = {"sim-yon": "sim_yon_paylas", "sim-konum": "sim_konum_paylas"}
ULOG = "px4.ulg"
TRUTH = "gercek_degerler.csv"
VIDEO = "kamera.mkv"
FRAMES = "kamera_kareler.csv"
EVENTS = "olaylar.txt"
GAZEBO_LOG = "gazebo_kaydi.yaml"
DETECTIONS = "algilama.csv"
LOS = "af_los.csv"
RECIPE = "tarif.yaml"
SUMMARY_JSON = "ozet.json"
SUMMARY_TEXT = "ozet.txt"
TERMINAL = "terminal"
# where duz_alan.sdf's LogRecord writes the log of every Gazebo session (gz-sim's default: no record_path)
GAZEBO_LOGS = Path.home() / ".gz" / "sim" / "log"
STORAGE_WARNING = 20e9  # [bytes] the trials together above this: the recording warns (and deletes nothing)

# The columns of kamera_kareler.csv: the number of the frame in kamera.mkv (its time in the video is kare_no / FPS),
# its sim time, the wall time it arrived, and 1 if it repeats the frame before it. The sim time: --video yayin, the
# clock when the frame arrived (the picture is older by the card's saat.yayin_gecikmesi_ms; the stream has Gazebo's
# 30.3 frames a sim second and no copies, so a video second is not a sim second); 720p, 1080p, tam: Gazebo's stamp of
# the picture, one frame every 1/FPS sim seconds, a frame that came late or was dropped filled by a copy (kopya 1).
# A reader puts a frame on the sim clock by its t_sim, never by kare_no / FPS (karsilastir.picture_times).
FRAME_COLUMNS = ["kare_no", "t_sim", "t_duvar", "kopya"]
# The columns of algilama.csv and af_los.csv: the Vision chain writes them (m12 spec, "Varsayımlar"; the shared
# spec m05 settles them). Sim times in t_kare / t_bitti / t_gonderim, wall times in t_duvar_*.
# kare_no of af_los.csv is last and not in the records made before 30.11.2026: read the columns by name.
DETECTION_COLUMNS = [
    "kare_no", "t_kare", "t_bitti", "t_duvar_gelis", "t_duvar_bitti", "model_ms", "atlanan", "kutu_sayisi",
    "secilen", "guven", "u_min", "v_min", "u_max", "v_max", "kutular", "hata",
]  # fmt: skip
LOS_COLUMNS = [
    "seq", "t_kare", "t_gonderim", "t_duvar_gonderim", "los_x", "los_y", "los_z", "yas_ms", "hedef", "karar",
    "gonderildi", "duvar_gecikme_ms", "sec_ms", "yon_ms", "kare_no",
]  # fmt: skip

# olaylar.txt: one event per line, columns separated by a tab, in this order. t_sim [s] sim time (in the simulation
# also PX4's clock: the ULog and every CSV are on it); kaynak: who saw it (ulog = PX4's own log, exact; kayit = the
# recording; gazebo = a message in the simulation; vision = the Vision chain; kopru = the PX4 bridge, px4_kopru.py);
# olay: what (ARM, mod: <name>, komut: ..., parametre: NAME = value, rota: ..., kayıt başladı ...); not: why or more,
# may be empty.
EVENT_COLUMNS = ["t_sim", "kaynak", "olay", "not"]
EVENTS_HEADER = (
    "# olaylar.txt: denemede olanlar, sim saatiyle. Sütunlar sekmeyle ayrılır; satır ekleyen her program dosyayı\n"
    "# sonuna ekler: kilitler (flock) ve tek satır yazar.\n"
    "#   t_sim   [sn] sim saati (simde PX4'ün saati de budur: ULog, gercek_degerler.csv, kamera aynı eksende)\n"
    "#   kaynak  ulog = PX4'ün kaydı (kesin); kayit = kayıt komutu; gazebo = simdeki mesaj; vision = Vision zinciri;\n"
    "#           kopru = PX4 köprüsü (sim_px4_kopru)\n"
    "#   olay    ARM, DISARM, mod: <ad>, komut: <ad>, parametre: AD = değer, rota: ..., kayıt başladı / durdu\n"
    "#   not     ayrıntı; boş olabilir\n"
)
# PX4's nav_state numbers (msg/versioned/VehicleStatus.msg of v1.17.0) as QGroundControl names the modes. 23 is the
# first external mode: m15's AUTO FOLLOW registers itself first ("mode 'AUTO FOLLOW' registered: nav_state 23").
NAV_STATES = {
    0: "Manual", 1: "Altitude", 2: "Position", 3: "Mission", 4: "Hold", 5: "Return", 6: "Position Slow",
    8: "Altitude Cruise", 10: "Acro", 12: "Descend", 13: "Termination", 14: "Offboard", 15: "Stabilized",
    17: "Takeoff", 18: "Land", 19: "Follow Target", 20: "Precision Land", 21: "Orbit", 22: "VTOL Takeoff",
    23: "AUTO FOLLOW",
}  # fmt: skip
FOLLOW_MODES = ("AUTO FOLLOW", "Follow Target")  # the modes that follow the person
# The PX4 bridge (px4_kopru.py) writes these: the start of its stream leaves a hole of ~1.7 s in PX4's ULog file (the
# logger waits for the acknowledgements of the header), its stop one of ~0.2 s (measured 28.11); ozet names them
BRIDGE = "kopru"
BRIDGE_STARTED = "ULog akışı başladı"
BRIDGE_STOPPED = "ULog akışı durduruldu"
LOGGER_RESTARTED = "PX4 kaydedicisi yeniden başlatıldı"  # the beginning of the events of kayit.py that say so
# The parameters the card lists for the follower (all of them are in the ULog anyway)
CARD_PARAMETERS = re.compile(r"^(AF_|FLW_)|^(MIS_TAKEOFF_ALT|MPC_XY_VEL_MAX|SDLOG_MODE|SDLOG_PROFILE)$")
# Parameters SITL sets by itself at every start (sensor ids, the system number of the instance ...): never a choice of
# the trial, left out of the parameter events and of "unlike the default"
SET_BY_SITL = re.compile(r"^(CAL_|SENS_BOARD_)|^(MAV_SYS_ID|SYS_AUTOSTART|UXRCE_DDS_KEY)$")
TURKISH = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


class Event(NamedTuple):
    """One line of olaylar.txt."""

    t_sim: float
    kaynak: str
    olay: str
    not_: str = ""


# --- The folder -----------------------------------------------------------------------------------------------------


def clean_name(name: str) -> str:
    """The name of a trial as it goes into file names: Turkish letters as their plain Latin ones, anything but
    letters, digits, "-" and "_" as "_" (PlotJuggler takes the part of a file name before its first dot as the
    prefix of its columns, so a name must not have a dot). "deneme" for an empty name."""
    text = unicodedata.normalize("NFC", name.strip()).translate(TURKISH)
    text = re.sub(r"[^A-Za-z0-9_-]+", "_", text).strip("_")
    return text or "deneme"


def new_folder(root: Path, name: str, now: datetime.datetime) -> Path:
    """Makes the folder of a new trial in root, <date>_<time>_<name>; a second one of the same second gets _2, _3 ...
    A folder that is there already is never written into."""
    stem = f"{now:%Y-%m-%d_%H-%M-%S}_{clean_name(name)}"
    root.mkdir(parents=True, exist_ok=True)
    number = 1
    while True:
        folder = root / (stem if number == 1 else f"{stem}_{number}")
        try:
            folder.mkdir()
        except FileExistsError:
            number += 1
            continue
        (folder / TERMINAL).mkdir()
        return folder


def trial_name(folder: Path) -> str:
    """The name of a trial from its folder name (<date>_<time>_<name>), or the folder name itself."""
    match = re.match(r"^\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}_(.+)$", folder.name)
    return match.group(1) if match else folder.name


def roots(root: Path) -> list[Path]:
    """The folders to look for trials in: root and, if root is the default, the one of before (OLD_ROOT) when it is
    there and not the same folder by a link."""
    if root != ROOT or not OLD_ROOT.is_dir() or (root.is_dir() and OLD_ROOT.samefile(root)):
        return [root]
    return [root, OLD_ROOT]


def move_note() -> str | None:
    """Where the trials of before are and how to move them, for the recording that makes the new folder (so it is
    said once); None if there are none or the new folder is there already."""
    if ROOT.is_dir() or not trial_folders(OLD_ROOT):
        return None
    return (
        f"Yeni denemeler artık {ROOT} içinde. {OLD_ROOT} içindekiler listede görünmeye ve açılmaya devam eder. "
        f"Taşımak istersen, kayıt bitince:\n  mv -n {OLD_ROOT}/* {ROOT}/"
    )


def find_trial(text: str, root: Path = ROOT) -> Path:
    """The trial folder meant by text: a path to a folder, or the name of a folder in root, or the name of a trial as
    sim_kayit was given it ("koşu 1", the folder ends in kosu_1) or as its folder has it ("ft_1"); the newest if
    several have it. Raises FileNotFoundError."""
    path = Path(text).expanduser()
    if path.is_dir():
        return path.resolve()
    for place in roots(root):
        if (place / text).is_dir():
            return (place / text).resolve()
    matches = [f for f in trial_folders(root) if trial_name(f) in (text, clean_name(text))]
    if not matches:
        raise FileNotFoundError(f"Deneme bulunamadı: {text} (ne bir klasör ne de {root} içinde böyle adlı bir deneme)")
    return matches[-1].resolve()


def trial_folders(root: Path) -> list[Path]:
    """The trial folders of root (and of the folder of before: roots) by their names, which begin with the date and
    time: the oldest first."""
    found = [f for place in roots(root) for f in place.glob("????-??-??_??-??-??_*") if f.is_dir()]
    return sorted(found, key=lambda f: f.name)


def latest_trials(root: Path = ROOT, count: int = 1) -> list[Path]:
    """The newest `count` trial folders of root, oldest first."""
    return trial_folders(root)[-count:]


def folder_size(path: Path) -> int:
    """[bytes] of all files under path, each file once (hard links: a ULog or Gazebo log linked in twice)."""
    seen: set[tuple[int, int]] = set()
    total = 0
    for folder, _, files in os.walk(path):
        for name in files:
            try:
                stat = os.lstat(os.path.join(folder, name))
            except OSError:
                continue
            if (stat.st_dev, stat.st_ino) not in seen:
                seen.add((stat.st_dev, stat.st_ino))
                total += stat.st_size
    return total


def storage_warning(root: Path = ROOT, limit: float = STORAGE_WARNING, gazebo: Path = GAZEBO_LOGS) -> str | None:
    """A Turkish warning if the trials in root and the Gazebo logs of the sessions take more than limit bytes
    together, else None. Nothing is deleted: deleting a trial is a person's choice."""
    places = [place for place in roots(root) if place.is_dir()]
    trials = sum(folder_size(place) for place in places)
    sessions = folder_size(gazebo) if gazebo.is_dir() else 0
    if trials + sessions <= limit:
        return None
    where = ", ".join(map(str, places or [root]))
    return (
        f"UYARI: kayıtlar {(trials + sessions) / 1e9:.1f} GB yer kaplıyor (sınır {limit / 1e9:.0f} GB): denemeler "
        f"{trials / 1e9:.1f} GB ({where}), Gazebo oturum kayıtları {sessions / 1e9:.1f} GB ({gazebo}). Hiçbir şey "
        "silinmedi: gereksizleri dosya gezgininden silebilirsin (bir denemenin gazebo/state.tlog'u oturum kaydının "
        "kendisidir; oturum klasörü silinse de denemede kalır)."
    )


def sha256(path: Path) -> str:
    """The sha256 of a file, read in blocks."""
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for block in iter(lambda: file.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def file_list(folder: Path, skip: Iterable[str] = ()) -> dict[str, dict[str, Any]]:
    """Size and sha256 of every file of a trial (not the card itself, not the files ozet.py makes again, not those
    in the folders of `skip`, which are not read: gazebo/ holds the Gazebo log of the whole session)."""
    made_later = {CARD, SUMMARY_JSON, SUMMARY_TEXT}
    left = set(skip)
    out: dict[str, dict[str, Any]] = {}
    for path in sorted(folder.rglob("*")):
        if path.relative_to(folder).parts[0] in left:
            continue
        if path.is_file() and not path.is_symlink() and path.name not in made_later:
            out[str(path.relative_to(folder))] = {"boyut_bayt": path.stat().st_size, "sha256": sha256(path)}
    return out


# --- The card -------------------------------------------------------------------------------------------------------


def write_card(folder: Path, card: dict[str, Any]) -> None:
    """Writes deneme.yaml: a comment line, then the card in the order of its keys (written to a new file that then
    takes the place of the old one, so that a reader never sees half a card)."""
    text = "# Deneme kartı: insan okur, betikler okur; notlar elle eklenebilir (deneme.notlar).\n" + yaml.safe_dump(
        card, allow_unicode=True, sort_keys=False, width=110
    )
    part = folder / (CARD + ".yeni")
    part.write_text(text, encoding="utf-8")
    part.replace(folder / CARD)


def read_card(folder: Path) -> dict[str, Any]:
    """deneme.yaml as a dict; {} if there is none. A block with an old name (OLD_BLOCK_NAMES) is given its new one;
    the file itself stays as it was written."""
    path = folder / CARD
    if not path.is_file():
        return {}
    card = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    blocks = card.get("bloklar") if isinstance(card, dict) else None
    for entry in blocks.values() if isinstance(blocks, dict) else ():
        programs = entry.get("programlar") if isinstance(entry, dict) else None
        for program in [entry, *(programs if isinstance(programs, list) else ())]:
            if isinstance(program, dict) and program.get("ad") in OLD_BLOCK_NAMES:
                program["ad"] = OLD_BLOCK_NAMES[program["ad"]]
    return card


# How late the sim time written for a frame of the video is, against the moment of the picture (the card's
# saat.yayin_gecikmesi_ms; playback takes it off, open blocks design §5.5). yayin: GstCameraSystem stamps its stream
# with the wall clock after encoding, and the recording writes the sim time at arrival; the other sizes write Gazebo's
# stamp.
STREAM_DELAY_MS = 60.0
STREAM_DELAY_SOURCE = (
    "27.11.2026 ölçümü (aynı yayın yolu): 412 yayın karesi en benzer Gazebo karesiyle eşlendi, medyan 60 ms, "
    "ölçümlerin %90'ı 48-68 ms arasında; her denemede ölçülmez"
)


# What the card and ozet say of the copies of a yayin video: none, and not counted (not "0"), design §6 "Kamera yayını"
STREAM_COPIES = (
    "yayında kopya kare yok: GstCameraSystem kare tekrarlamaz (videorate drop-only, GstCameraSystem.cpp:260-264); "
    "deneme başına ölçülmez (28.11'in 3662 karelik yayın videosu çözüldü: aynı iki kare yok)"
)


def stream_delay(video: str | None) -> tuple[float | None, str]:
    """[ms] how late the sim time of a frame of the video is, for the --video option of the record, and where the
    number comes from; (None, ...) without a video."""
    if video == "yayin":
        return STREAM_DELAY_MS, STREAM_DELAY_SOURCE
    if video in (None, "yok"):
        return None, "video yok"
    return 0.0, "Gazebo'nun damgası: her kare görüntünün sim zamanıyla yazılır"


def card_stream_delay(card: dict[str, Any]) -> tuple[float | None, str]:
    """The stream delay of a card; a card of before Adım 51 has none written, so it comes from its video's option
    (the same stream, the same measurement), said to be so."""
    clock = card.get("saat") or {}
    if "yayin_gecikmesi_ms" in clock:
        return clock["yayin_gecikmesi_ms"], clock.get("yayin_gecikmesi_kaynagi") or ""
    video = (card.get("kayitlar") or {}).get("video")
    ms, source = stream_delay(video.get("boyut") if isinstance(video, dict) else None)
    return ms, f"eski kart: {source}"


def card_slots(card: dict[str, Any]) -> dict[str, Any]:
    """Which option ran in which slot (bloklar.yuvalar, by the names of the catalogues); {} for a card of before
    Adım 51."""
    slots = (card.get("bloklar") or {}).get("yuvalar")
    return slots if isinstance(slots, dict) else {}


def read_recipe(folder: Path) -> dict[str, Any] | None:
    """tarif.yaml of the Vision chain (m12), if it wrote one into the folder; None if not or if it cannot be read."""
    path = folder / RECIPE
    if not path.is_file():
        return None
    try:
        recipe = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        return None
    return recipe if isinstance(recipe, dict) else None


# --- Events ---------------------------------------------------------------------------------------------------------


def event_line(event: Event) -> str:
    """One event as its line of olaylar.txt (tabs and line ends inside a text become spaces)."""

    def flat(text: str) -> str:
        return re.sub(r"[\t\r\n]+", " ", text).strip()

    return f"{event.t_sim:.3f}\t{flat(event.kaynak)}\t{flat(event.olay)}\t{flat(event.not_)}\n"


@contextlib.contextmanager
def locked(path: Path, mode: str) -> Iterator[Any]:
    """The file opened and locked (flock) for as long as the block runs: every program that adds to olaylar.txt does
    so, so that two of them never write into each other's line."""
    with path.open(mode, encoding="utf-8") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        try:
            yield file
        finally:
            file.flush()
            fcntl.flock(file, fcntl.LOCK_UN)


def add_events(folder: Path, events: Iterable[Event]) -> None:
    """Adds events to olaylar.txt (made with its header if it is not there)."""
    path = folder / EVENTS
    with locked(path, "a") as file:
        if file.tell() == 0:
            file.write(EVENTS_HEADER + "\t".join(EVENT_COLUMNS) + "\n")
        for event in events:
            file.write(event_line(event))


def read_events(path: Path) -> list[Event]:
    """olaylar.txt -> events in the order of their sim time; [] without the file. Lines that are not events (a note
    by hand, a broken line) are left out. The columns are found by the header line, so the file of the first version of
    sim_kayit (t_sim, t_pilot, kaynak, olay, not) is read as well."""
    if not path.is_file():
        return []
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line and not line.startswith("#")]
    if not lines:
        return []
    header = lines[0].split("\t")
    if "t_sim" not in header:
        header, rows = EVENT_COLUMNS, lines
    else:
        rows = lines[1:]
    events = []
    for line in rows:
        cells = dict(zip(header, line.split("\t"), strict=False))
        try:
            t = float(cells.get("t_sim", ""))
        except ValueError:
            continue
        if math.isfinite(t):
            events.append(Event(t, cells.get("kaynak", ""), cells.get("olay", ""), cells.get("not", "")))
    return sorted(events, key=lambda e: e.t_sim)


def sort_events(folder: Path) -> None:
    """Puts olaylar.txt in the order of sim time, with the file locked, so that a line another program adds at the
    same time is not lost."""
    path = folder / EVENTS
    if not path.is_file():
        return
    with locked(path, "r+") as file:
        events = read_events(path)
        file.seek(0)
        file.write(EVENTS_HEADER + "\t".join(EVENT_COLUMNS) + "\n")
        file.writelines(event_line(e) for e in events)
        file.truncate()


def whole_lines(path: Path) -> io.StringIO:
    """The text of a record without its last line if that has no line end: the computer stopped as it was written, and
    its last number may be cut short ("9" of "99")."""
    text = path.read_text(encoding="utf-8", errors="replace")  # the cut may be in the middle of a letter
    return io.StringIO(text[: text.rfind("\n") + 1] or text)


# --- The route of the ground truth ----------------------------------------------------------------------------------

RESTART_BACK = 1  # [%] the percent of the route going back by more than this is the route begun again (it goes back by
# 1 by itself: 96 -> 95 in 18 real records; never by more in 168)
TELL_S = 1.0  # [s] the person's plugin tells the route and the percent once a second (InsanHareket, /model/insan/bolum)
ROUTE_COMMAND = "komut: rota "  # the event of a route started (kayit.py); after it the route and, if told, the section
SAME_SHARE = 2  # [%] two runs whose shares of the route are no further apart than this cover the same of it


class RouteRun(NamedTuple):
    """One walk of a route in a record: from where it, or a section of it, begins to where it ends or is left."""

    route: str
    start: float  # [s] sim time of its first line
    end: float  # ... of its last one
    first: float | None  # [%] of the route done at its first line; None: no line of the record has a percent
    last: float | None  # ... at its last line


def route_commands(events: Iterable[Event]) -> list[tuple[float, str]]:
    """When which route was started during the record (sim_rota, the interface): (t, route)."""
    asked = ((e.t_sim, e.olay.removeprefix(ROUTE_COMMAND).split()) for e in events if e.olay.startswith(ROUTE_COMMAND))
    return [(t, Path(words[0]).stem) for t, words in asked if words]


def route_runs(
    lines: Iterable[tuple[float, str | None, float | None]], commands: Iterable[tuple[float, str]] = ()
) -> list[RouteRun]:
    """The runs of a route in the ground truth; lines: (t, route, progress) of each of its lines, None for an empty
    cell. Where the route begins and ends is decided here for the card (kayit.py) and the summary (ozet.py) alike.

    The lines of a route are those with a percent: while the person goes to where the route or a section begins, the
    route is named without one (gercek_degerler.py), and that walk is not part of the route. A run ends where the
    person leaves the route, goes to a beginning again or follows another route, and where the percent goes back by
    more than RESTART_BACK. In the first RESTART_BACK percent the percent cannot tell that the route was started
    again, and the person who stands there already does not walk to it: there a command does (commands:
    route_commands), if it came later than TELL_S after the run began (the one that began it may be noted a moment
    after its first line, and a route started twice within a second is one run). If no line has a percent (a record
    of before that column, or the person never got to the beginning), all from the first line with a route to the
    last one are one run, as they were always read."""
    runs: list[RouteRun] = []
    named: RouteRun | None = None  # from the first line with a route to the last one
    going_on = False  # the line before is of the last run
    commands = list(commands)

    def told_again(run: RouteRun, t: float, percent: float) -> bool:
        return percent <= RESTART_BACK and any(
            name == run.route and max(run.end, run.start + TELL_S) < at <= t for at, name in commands
        )

    for t, route, percent in lines:
        if route:
            named = named._replace(end=t) if named else RouteRun(route, t, t, None, None)
        if not route or percent is None:
            going_on = False
        elif (
            going_on
            and route == runs[-1].route
            and percent >= runs[-1].last - RESTART_BACK
            and not told_again(runs[-1], t, percent)
        ):
            runs[-1] = runs[-1]._replace(end=t, last=percent)
        else:
            runs.append(RouteRun(route, t, t, percent, percent))
            going_on = True
    return runs or ([named] if named else [])


def measured_run(runs: list[RouteRun]) -> int:
    """Which of the runs of a record (at least one) is measured: the one that covers the most of its route, the
    first of those that cover the same. Never several as one: the waits and walks between them are not the route."""
    shares = [(run.last or 0.0) - (run.first or 0.0) for run in runs]
    return next(i for i, share in enumerate(shares) if share >= max(shares) - SAME_SHARE)


# --- What the ULog tells ---------------------------------------------------------------------------------------------


def command_name(number: int) -> str:
    """The name of a MAVLink command (MAV_CMD_DO_SET_MODE -> DO_SET_MODE), or its number."""
    try:
        from pymavlink.dialects.v20 import common
    except ImportError:
        return str(number)
    entry = common.enums.get("MAV_CMD", {}).get(number)
    return entry.name.removeprefix("MAV_CMD_") if entry is not None else str(number)


def ulog_files(folder: Path) -> list[Path]:
    """The ULogs of a trial in their order: px4.ulg, then px4_2.ulg, px4_3.ulg ... (the recording starts PX4's logger
    again when a topic of the follow mode appears late, kayit.py)."""
    rest = [p for p in folder.glob("px4_*.ulg") if p.stem.removeprefix("px4_").isdigit()]
    rest.sort(key=lambda p: int(p.stem.removeprefix("px4_")))
    return ([folder / ULOG] if (folder / ULOG).is_file() else []) + rest


def ulog_at(paths: list[Path], at: float | None) -> Path:
    """Of a trial's ULogs (in their order) the one that was being written at sim time `at` (the last one without
    it, or if `at` is after all their starts). Needs pyulog."""
    from pyulog import ULog

    if at is None:
        return paths[-1]
    chosen = paths[0]
    for path in paths[1:]:
        if ULog(str(path), [], parse_header_only=True).start_timestamp * 1e-6 <= at:
            chosen = path
    return chosen


def ulog_events(path: Path, continued: bool = False) -> list[Event]:
    """What a PX4 ULog tells about the trial, as events on the sim clock (in the simulation PX4's clock is the sim
    clock): arming, every change of the flight mode, the commands PX4 got, parameters changed while it ran, and
    its messages of warning and worse. continued: the ULog goes on from an earlier one of the trial, so the state
    at its start (armed, the mode) is no event. Needs pyulog."""
    from pyulog import ULog

    ulog = ULog(str(path), ["vehicle_status", "vehicle_command"], parse_header_only=False)
    events: list[Event] = []
    for data in ulog.data_list:
        if data.name == "vehicle_status" and data.multi_id == 0:
            t = data.data["timestamp"] * 1e-6
            arming, nav = data.data["arming_state"], data.data["nav_state"]
            for i in range(len(t)):
                if i > 0 and arming[i] != arming[i - 1]:
                    events.append(Event(float(t[i]), "ulog", "ARM" if arming[i] == 2 else "DISARM"))
                elif i == 0 and arming[i] == 2 and not continued:
                    events.append(Event(float(t[i]), "ulog", "ARM", "kaydın başında"))
                if (i == 0 and not continued) or (i > 0 and nav[i] != nav[i - 1]):
                    name = NAV_STATES.get(int(nav[i]), f"nav_state {int(nav[i])}")
                    events.append(Event(float(t[i]), "ulog", f"mod: {name}", "kaydın başında" if i == 0 else ""))
        elif data.name == "vehicle_command" and data.multi_id == 0:
            d = data.data
            for i in range(len(d["timestamp"])):
                t = d["timestamp"][i] * 1e-6
                if d["timestamp"][i] < ulog.start_timestamp:
                    # the topic's last values from before the log began, which a new logger writes with their own
                    # stamps (7 real ULogs, 29.11: 0.3-40 s before the start): not commands of this trial
                    continue
                number = int(d["command"][i])
                params = [d[f"param{k}"][i] for k in range(1, 4)]
                shown = " ".join(f"{p:g}" for p in params if math.isfinite(p))
                source = f"sistem {int(d['source_system'][i])}, bileşen {int(d['source_component'][i])}"
                events.append(Event(t, "ulog", f"komut: {command_name(number)} {shown}".strip(), source))
    seen: dict[str, float] = {}
    for timestamp, name, value in ulog.changed_parameters:
        if timestamp > ulog.start_timestamp and not SET_BY_SITL.search(name) and seen.get(name) != value:
            events.append(Event(timestamp * 1e-6, "ulog", f"parametre: {name} = {value:g}"))
        seen[name] = value
    for message in ulog.logged_messages:
        level = int(message.log_level) - ord("0")  # the ULog writes the level as an ASCII digit: "4" = WARNING
        if level <= 4 or "Takeoff detected" in message.message or "Landing detected" in message.message:
            text = message.message.strip()
            events.append(Event(message.timestamp * 1e-6, "ulog", f"PX4: {text}", message.log_level_str()))
    return sorted(events, key=lambda e: e.t_sim)


def tidy(value: float) -> float:
    """A parameter's value as the card writes it: int for an INT32 parameter, else rounded to 6 decimals."""
    return int(value) if isinstance(value, int) else round(float(value), 6)


def ulog_parameters(path: Path, at: float | None = None) -> tuple[dict[str, float], dict[str, float]]:
    """The parameters PX4 had at sim time `at` (the end of the log without it) for CARD_PARAMETERS, and every
    parameter whose value then differed from its default of this setup (the airframe's, written into the ULog by
    PX4). Values as int when they are whole numbers of an INT32 parameter."""
    from pyulog import ULog

    # The whole file, not only its header: the parameters changed while PX4 ran are in its data part. A parameter
    # message has no time of its own; pyulog gives it the time of the last data message read before it, so a topic
    # PX4 writes often is read with it (with no topic every change would be at the start of the log).
    ulog = ULog(str(path), ["vehicle_status"])
    values = dict(ulog.initial_parameters)
    for timestamp, name, value in ulog.changed_parameters:
        if at is None or timestamp * 1e-6 <= at:
            values[name] = value
    defaults = ulog.get_default_parameters(1) if ulog.has_default_parameters else {}
    chosen = {k: tidy(v) for k, v in sorted(values.items()) if CARD_PARAMETERS.search(k)}
    # PX4 writes a default only where it differs from the value at the start of the log: without one, the value
    # at the start is the default
    baseline = {k: defaults.get(k, v) for k, v in ulog.initial_parameters.items()}
    changed = {
        k: tidy(v)
        for k, v in sorted(values.items())
        if k in baseline
        and not SET_BY_SITL.search(k)
        and not math.isclose(float(v), float(baseline[k]), rel_tol=1e-6, abs_tol=1e-9)
    }
    return chosen, changed


def ulog_parameter_changes(paths: list[Path]) -> list[dict[str, Any]]:
    """Every parameter changed while a trial's ULogs (in their order) were written, as the card lists them
    (bloklar.takipci.parametre_degisimleri): [{t_sim, ad, eski, yeni}], in time order. A change between two ULogs (the
    logger started again) is told at the start of the later one. Not those PX4's SITL sets by itself (SET_BY_SITL),
    nor the values a ULog begins with. Needs pyulog."""
    from pyulog import ULog

    values: dict[str, float] = {}
    changes: list[dict[str, Any]] = []

    def change(timestamp: int, name: str, value: float) -> None:
        old = values.get(name)
        values[name] = value
        if (
            old is not None
            and not SET_BY_SITL.search(name)
            and not math.isclose(float(old), float(value), rel_tol=1e-6, abs_tol=1e-9)
        ):
            changes.append({"t_sim": round(timestamp * 1e-6, 3), "ad": name, "eski": tidy(old), "yeni": tidy(value)})

    for i, path in enumerate(paths):
        # as ulog_parameters: the whole file, with a topic PX4 writes often, gives the changes their times
        ulog = ULog(str(path), ["vehicle_status"])
        for name, value in ulog.initial_parameters.items():
            if i == 0 or name not in values:
                values[name] = value
            else:
                change(ulog.start_timestamp, name, value)
        for timestamp, name, value in ulog.changed_parameters:
            if timestamp > ulog.start_timestamp:
                change(timestamp, name, value)
            else:  # the values PX4 had when the logger began
                values[name] = value
    return changes


def ulog_version(path: Path) -> str | None:
    """The git commit of the PX4 that wrote the ULog (its first ten characters), or None."""
    from pyulog import ULog

    version = ULog(str(path), [], parse_header_only=True).msg_info_dict.get("ver_sw")
    return str(version)[:10] if version else None
