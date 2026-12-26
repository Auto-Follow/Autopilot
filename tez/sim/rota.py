#!/usr/bin/env python3
"""sim_rota: starts a route file in the running simulation, or checks one without it (m06 spec requirements 6 and
15).

    sim_rota <rota> [bölüm [yüzde]]  the person walks the route, from its start, from the section, or from inside it
    sim_rota [<rota> [bölüm]] --hiz <hız>   the speed of every "git" line, chosen live: m/s (0,3-6), yuruyus,
                                     kosu or rota (the route's own speeds); alone it changes only the speed
    sim_rota --denetle <rota>        checks the file line by line; no simulation needed (--json for the interface)
    sim_rota --help                  the routes and their sections

<rota> is the name of a route of the repository (tez/sim/models/insan/rotalar/<name>.txt), the name of an own route
file in ~/auto-follow-rotalar/<name>.txt (outside the repository), or the path of a file. By name the repository
comes first, and an own file may not have the name of a route of the repository: trials are kept by the name of
their route (/model/insan/bolum, the route column of the record), two routes of one name would be compared as one.
The plugin of the person (InsanHareket, RotaDosyasi.hpp) finds the files in the same order.

The lines are read by the rules of the plugin (read: a line it would refuse is an error, with its number); the
check adds what the plugin takes but what is most likely a mistake (check). Before a route is sent it is checked:
an error, and nothing is sent; warnings are written and it is sent. Only the standard library (and sim_ortak):
it runs with the system's python3; gz (Gazebo's command) sends the route, as before.
"""

import argparse
import contextlib
import json
import math
import os
import re
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import sim_ortak

SIM = Path(__file__).resolve().parent
REPO = SIM.parents[1]
ROUTES = SIM / "models" / "insan" / "rotalar"  # the routes of the repository (<route_folder> of the world)
OWN_FOLDER = "auto-follow-rotalar"  # in the home folder: the user's own (kOwnRouteFolder of RotaDosyasi.hpp)
OLD_FOLDER = "auto_follow_rotalar"  # its name until 23.12.2026: still read, after the new one (kOldRouteFolder)
TOPIC = sim_ortak.person_topic("rota")  # read by the plugin: "<route>", "<route> <section>" or "... <percent of it>"
SPEED_TOPIC = sim_ortak.person_topic("hiz")  # read by the plugin: the speed of the "git" lines [m/s], 0 = their own
SEND_TRIES = 4  # a message of gz topic -p can get lost (22.12: 4 of 152): it is sent again
SEND_WAIT_S = 1.5  # [s] for the plugin to tell that it has it; it tells the box Rota twice a second
# --hiz in words (Turkish letters or not): the presets of the interface, and the route's own speeds
SPEED_WORDS = {
    **sim_ortak.SPEED_PRESETS, "yürüyüş": sim_ortak.SPEED_PRESETS["yuruyus"],
    "koşu": sim_ortak.SPEED_PRESETS["kosu"], "rota": 0.0, "rotadaki": 0.0,
}  # fmt: skip
# The plugin's numbers (InsanHareket.cpp; test_rota.py checks that they are the same)
MAX_SPEED = 6.0  # [m/s] kMaxSpeed: a faster "git" is cut to this
DEFAULT_TURN = 90.0  # [deg/s] kRouteDefaultTurn: "don" without a rate
# The ground of the world duz_alan (tez/sim/zemin_uret.py; the same test checks them): [m] west, south, east, north
GROUND = (-250.0, -250.0, 250.0, 250.0)  # WHOLE x WHOLE around the origin: the whole ground; outside it, nothing
DETAILED = (-30.0, -42.0, 90.0, 78.0)  # CENTRE (30, 18) +- SIZE / 2: the detailed ground with the path
# A number as the plugin reads one (ParseNumber: the whole word, std::from_chars): ASCII digits only, no "nan" or
# "inf", no "_", finite, and not a number that is not zero but becomes 0 (1e-400: from_chars says out of range).
NUMBER = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?", re.ASCII)
BLANKS = " \t"  # what splits the words of a line
# What may not be in the command part of a line (before its #), the same in RotaDosyasi.hpp (kInvisible): the control
# characters but the tab, and the spaces and marks one does not see (a no-break space comes with text copied from a
# PDF or a web page, and with AltGr+Space). Words are split at spaces and tabs only.
INVISIBLE = (
    (0x00, 0x08), (0x0A, 0x1F), (0x7F, 0x9F), (0xA0, 0xA0), (0xAD, 0xAD), (0x1680, 0x1680), (0x2000, 0x200F),
    (0x2028, 0x202F), (0x205F, 0x2064), (0x2066, 0x206F), (0x3000, 0x3000), (0xFEFF, 0xFEFF),
)  # fmt: skip
INVISIBLE_NAMES = {
    0x0B: "dikey sekme", 0x0C: "sayfa sonu", 0x0D: "satır başı CR", 0x85: "sonraki satır NEL",
    0xA0: "bölünmez boşluk", 0x200B: "sıfır genişlikli boşluk", 0x2028: "satır ayırıcı", 0x2029: "paragraf ayırıcı",
    0x202F: "dar bölünmez boşluk", 0x3000: "geniş boşluk", 0xFEFF: "BOM",
}  # fmt: skip
FORMS = {
    "git": "git <x> <y> <hız>: üç sayı, hız 0'dan büyük [m/s]",
    "don": "don <derece> [<derece/sn>]: bir ya da iki sayı, hız 0'dan büyük",
    "bekle": "bekle <saniye>: bir sayı, 0 ya da büyük",
    "bolum": "bolum <ad>: tek kelime",
}
# What may not be in the name or the path of a route: the message to the plugin is split at white space, and it is
# sent in quotes ("data: \"...\"")
BAD_CHARACTERS = re.compile(r'[\s"\\]')


class RouteError(Exception):
    """A route that cannot be used; the text is Turkish."""


@dataclass
class Job:
    """One job of a route file: its line, the text of the line, the job and its numbers, its section."""

    line: int
    text: str
    job: str  # git | don | bekle
    section: str | None
    x: float | None = None
    y: float | None = None
    speed: float | None = None  # [m/s] git
    degrees: float | None = None  # don, + is left
    rate: float | None = None  # [deg/s] don
    seconds: float | None = None  # bekle


@dataclass
class Problem:
    line: int | None  # the line of the file (None: the whole file)
    text: str


@dataclass
class Checked:
    """What the check finds in a route file."""

    route: str
    file: str
    own: bool
    errors: list[Problem] = field(default_factory=list)
    warnings: list[Problem] = field(default_factory=list)
    sections: list[dict[str, object]] = field(default_factory=list)  # {name, line}
    jobs: list[Job] = field(default_factory=list)
    length_m: float = 0.0
    duration_s: float = 0.0
    speed: float | None = None  # [m/s] the chosen speed the expected time is of (None: the lines' own)

    @property
    def ok(self) -> bool:
        return not self.errors


def number(word: str) -> float | None:
    """The number the plugin reads from a word, or None if it reads none."""
    if not NUMBER.fullmatch(word):
        return None
    value = float(word)
    if value == 0.0 and any(digit in "123456789" for digit in re.split("[eE]", word)[0]):
        return None  # not zero, but too small for a double: from_chars says out of range
    return value if math.isfinite(value) else None


def decode(data: bytes) -> tuple[str, bool]:
    """The text of a route file and whether it is UTF-8: UTF-8 if it is (strictly, as Python's codec), else Latin-1
    (one letter a byte), as the plugin takes it (RotaDosyasi.hpp, IsUtf8)."""
    try:
        return data.decode("utf-8"), True
    except UnicodeDecodeError:
        return data.decode("latin-1"), False


def is_invisible(code: int) -> bool:
    return any(low <= code <= high for low, high in INVISIBLE)


def marked(text: str) -> str:
    """A line for the error: every INVISIBLE character as <U+XXXX> (a carriage return or a form feed would move the
    terminal's cursor, a no-break space looks like a space)."""
    return "".join(f"<U+{ord(c):04X}>" if is_invisible(ord(c)) else c for c in text)


def invisible(command: str) -> str | None:
    """Why the command part of a line cannot be read, if a character in it is one of INVISIBLE: its code and name."""
    for character in command:
        code = ord(character)
        if is_invisible(code):
            name = INVISIBLE_NAMES.get(code, "kontrol karakteri" if code < 0x20 or 0x7F <= code <= 0x9F else
                                       "görünmez karakter")  # fmt: skip
            return f"görünmez karakter U+{code:04X}, {name}: yerine boşluk ya da sekme yaz"
    return None


def read(text: str) -> tuple[list[Job], list[dict[str, object]], list[Problem]]:
    """The jobs, the sections ({name, line, job: the job it begins at}) and the lines the plugin would refuse
    (RotaDosyasi.hpp, ReadRoute; it refuses the whole file for one of them, here every one is told). The rules of both
    (m06 spec requirement 15; testler/rota_satirlari.json gives both the same files): a line ends at a line feed only
    (a carriage return right before it is part of the end); after a # is a note; in the command part words are split
    at spaces and tabs, and any other control character or invisible space (INVISIBLE) is an error."""
    jobs: list[Job] = []
    sections: list[dict[str, object]] = []
    errors: list[Problem] = []
    section: str | None = None
    text = text.removeprefix("\ufeff")  # a byte order mark, as some editors write
    for number_of_line, line in enumerate(text.split("\n"), start=1):
        line = line.removesuffix("\r")
        command = line.split("#", 1)[0]
        shown = line.strip(BLANKS)
        why = invisible(command)
        if why is not None:
            errors.append(Problem(number_of_line, f"okunamadı: {marked(shown)} ({why})"))
            continue
        words = [word for word in re.split(f"[{BLANKS}]+", command) if word]
        if not words:
            continue
        word, rest = words[0], words[1:]
        values = [number(w) for w in rest]
        job = Job(number_of_line, line.rstrip(BLANKS), word, section)
        ok = False
        if word == "git" and len(rest) == 3 and None not in values:
            job.x, job.y, job.speed = values  # type: ignore[assignment]
            ok = job.speed > 0
        elif word == "don" and len(rest) in (1, 2) and None not in values:
            job.degrees = values[0]
            job.rate = values[1] if len(rest) == 2 else DEFAULT_TURN
            ok = job.rate > 0
        elif word == "bekle" and len(rest) == 1 and values[0] is not None:
            job.seconds = values[0]
            ok = job.seconds >= 0
        elif word == "bolum" and len(rest) == 1:
            section = rest[0]
            sections.append({"name": section, "line": number_of_line, "job": len(jobs)})
            continue
        if not ok:
            form = FORMS.get(word, f'bilinmeyen komut "{word}": git, don, bekle ya da bolum')
            errors.append(Problem(number_of_line, f"okunamadı: {shown} (beklenen: {form})"))
            continue
        jobs.append(job)
    return jobs, sections, errors


def inside(x: float, y: float, area: tuple[float, float, float, float]) -> bool:
    return area[0] <= x <= area[2] and area[1] <= y <= area[3]


def check(file: Path, route: str, own: bool, speed: float | None = None) -> Checked:
    """The check of a route file: the lines the plugin refuses (errors) and what it takes but is most likely a
    mistake (warnings), and what the route is (jobs, sections, length, expected time; at the chosen speed if one is
    given: it replaces the speed of every "git" line, as the plugin does)."""
    out = Checked(route, str(file), own, speed=speed or None)
    text, utf8 = decode(file.read_bytes())
    if not utf8:
        out.warnings.append(Problem(None, "dosya UTF-8 değil (Türkçe harfler bozuk görünür): UTF-8 olarak kaydet"))
    jobs, sections, errors = read(text)
    out.errors += errors
    out.jobs = jobs
    out.sections = [{"name": entry["name"], "line": entry["line"]} for entry in sections]
    if not jobs and not errors:
        out.errors.append(Problem(None, "rotada hiç iş yok (git, don ya da bekle satırı)"))
    x = y = None
    for job in jobs:
        if job.job == "git":
            if x is not None:
                out.length_m += math.hypot(job.x - x, job.y - y)
                out.duration_s += math.hypot(job.x - x, job.y - y) / (speed or min(job.speed, MAX_SPEED))
            x, y = job.x, job.y
            if job.speed > MAX_SPEED:
                out.warnings.append(Problem(job.line, f"hız {job.speed:g} m/s: eklenti {MAX_SPEED:g} m/s'ye kısar"))
            if not inside(job.x, job.y, GROUND):
                out.errors.append(Problem(job.line, f"nokta ({job.x:g}, {job.y:g}) zeminin dışında (x ve y "
                                          f"{GROUND[0]:g}…{GROUND[2]:g} m): insan boşlukta yürür"))  # fmt: skip
            elif not inside(job.x, job.y, DETAILED):
                area = f"x {DETAILED[0]:g}…{DETAILED[2]:g}, y {DETAILED[1]:g}…{DETAILED[3]:g} m"
                out.warnings.append(Problem(job.line, f"nokta ({job.x:g}, {job.y:g}) ayrıntılı zeminin dışında "
                                            f"({area}): orada yol yok, zemin kaba"))  # fmt: skip
        elif job.job == "don":
            out.duration_s += abs(job.degrees) / job.rate
        else:
            out.duration_s += job.seconds
    names = [entry["name"] for entry in sections]
    for entry in sections:
        if names.count(entry["name"]) > 1 and entry is sections[-1 - names[::-1].index(entry["name"])]:
            out.warnings.append(Problem(entry["line"], f"\"{entry['name']}\" adlı {names.count(entry['name'])} bölüm "
                                        "var: rota bu bölümden başlatılınca sonuncusundan başlar"))  # fmt: skip
        following = [job for job in jobs if job.line > entry["line"]]
        if not following or following[0].section != entry["name"]:
            out.warnings.append(Problem(entry["line"], f"\"{entry['name']}\" bölümünde iş yok: oradan başlatılınca "
                                        "insan hiçbir şey yapmaz"))  # fmt: skip
    if jobs and jobs[0].job != "git":
        out.warnings.append(Problem(jobs[0].line, "rota bir git satırıyla başlamıyor: insan nerede duruyorsa oradan "
                                    "yürür, her denemede aynı yol olmaz"))  # fmt: skip
    out.errors.sort(key=lambda p: p.line or 0)
    out.warnings.sort(key=lambda p: p.line or 0)
    return out


# --- Finding the file -----------------------------------------------------------------------------------------------


def own_files(home: Path | None = None) -> dict[str, Path]:
    """name -> file of the user's own routes: those of the folder of before, then the new folder's over them."""
    base = home or Path.home()
    return {file.stem: file for folder in (OLD_FOLDER, OWN_FOLDER) for file in sorted((base / folder).glob("*.txt"))}


def route_name(asked: str) -> str:
    return Path(asked).name.removesuffix(".txt")


def locate(asked: str, home: Path | None = None) -> tuple[Path, str, bool]:
    """(file, name, own) of a route asked for by name or path, found as the plugin finds it (FindRoute). An own file
    goes to the plugin by its full path, so that path may not have what BAD_CHARACTERS names either (a
    relative path from a folder with a space passed and the plugin looked for another file)."""
    name = route_name(asked)
    if BAD_CHARACTERS.search(asked):
        raise RouteError(f'"{asked}": rotanın adında ya da yolunda boşluk, tırnak ya da ters bölü olmasın '
                         f"(dosyayı ~/{OWN_FOLDER}/ altına boşluksuz bir adla koy)")  # fmt: skip
    ours = ROUTES / f"{name}.txt"
    if "/" in asked:
        path = Path(asked).expanduser().resolve()
        if not path.is_file():
            raise RouteError(f"rota dosyası [{path}] yok")
        if ours.is_file() and path != ours.resolve():
            raise RouteError(f"depoda [{name}] adlı bir rota var; kendi dosyanın adını değiştir ([{path}]): denemeler "
                             "rotayı adıyla kaydeder, iki ayrı rota karışırdı")  # fmt: skip
        if not ours.is_file():
            sendable(path)
        return path, name, not ours.is_file()
    if ours.is_file():
        return ours, name, False
    own = own_files(home).get(name)
    if own is not None and own.is_file():
        return sendable(own), name, True
    raise RouteError(f'"{name}" adında bir rota yok.')


def sendable(path: Path) -> Path:
    """The full path of an own file, which the plugin gets in a message it splits at white space."""
    if BAD_CHARACTERS.search(str(path)):
        raise RouteError(
            f"rota dosyasının tam yolunda [{path}] boşluk, tırnak ya da ters bölü var (eklenti mesajı boşlukta "
            f"böler): dosyayı ~/{OWN_FOLDER}/ altına boşluksuz bir adla koyup adıyla ver"
        )
    return path


def listing(home: Path | None = None) -> list[str]:
    """The routes and their sections, as --help and an error list them."""

    def line(file: Path) -> str:
        jobs, sections, errors = read(decode(file.read_bytes())[0])  # as the check and the plugin read it
        if errors:
            return f"  {file.stem}: (okunamıyor: satır {errors[0].line}; sim_rota --denetle {file.stem})"
        return f"  {file.stem}: {' '.join(str(entry['name']) for entry in sections)}"

    out = ["Rotalar ve bölümleri:", *(line(file) for file in sorted(ROUTES.glob("*.txt")))]
    own = [file for _, file in sorted(own_files(home).items())]
    if own:
        out.append(f"Kendi rotaların (~/{OWN_FOLDER}):")
        for file in own:
            taken = (ROUTES / file.name).is_file()
            out.append(
                f"  {file.stem}: (depodaki bir rotanın adı: kullanılmaz, adını değiştir)" if taken else line(file)
            )
    return out


# --- The command ----------------------------------------------------------------------------------------------------

USAGE = "Kullanım: sim_rota <rota> [bölüm [yüzde]] [--hiz <hız>]"


def speed_of(word: str) -> float:
    """The speed --hiz asks for [m/s]: a number (0,3 to 6; a Turkish comma too), yuruyus, kosu, or rota / 0 for the
    route's own speeds (0.0). RouteError for anything else, as the plugin would refuse it (ChooseSpeed)."""
    text = word.strip().lower()
    if text in SPEED_WORDS:
        return SPEED_WORDS[text]
    value = number(text.replace(",", "."))
    if value is not None and (value == 0.0 or sim_ortak.CHOSEN_SPEED_MIN <= value <= sim_ortak.CHOSEN_SPEED_MAX):
        return value
    raise RouteError(f'hız "{word}" anlaşılmadı: 0,3 ile 6 m/s arası bir sayı, yuruyus (1,4), kosu (3,5) ya da rota')


def percent_of(word: str) -> int:
    """How far into its section a route starts [%]: "50" or "%50", as the plugin takes it (StartPercent)."""
    text = word.strip().removeprefix("%").removesuffix("%")
    if text.isascii() and text.isdigit() and len(text) <= 2:
        return int(text)
    raise RouteError(
        f'bölümün yüzdesi "{word}" anlaşılmadı: 0 ile 99 arasında tam sayı (ör. sim_rota takip_testi donus 50)'
    )


def take_speed(arguments: list[str]) -> tuple[list[str], str | None]:
    """--hiz <hız> taken out of the arguments: (the rest, the word; None without --hiz). RouteError if no word
    follows it or it is given twice."""
    if arguments.count("--hiz") > 1:
        raise RouteError("--hiz bir kez verilir")
    if "--hiz" not in arguments:
        return arguments, None
    at = arguments.index("--hiz")
    if at + 1 >= len(arguments) or arguments[at + 1].startswith("--"):
        raise RouteError("--hiz'den sonra hız gelmeli (ör. --hiz 3,5 ya da --hiz kosu)")
    return arguments[:at] + arguments[at + 2 :], arguments[at + 1]


def show(checked: Checked, say: Callable[[str], None]) -> None:
    for problem in checked.errors:
        say(f"  HATA {f'satır {problem.line}: ' if problem.line else ''}{problem.text}")
    for problem in checked.warnings:
        say(f"  uyarı {f'satır {problem.line}: ' if problem.line else ''}{problem.text}")


def summary(checked: Checked) -> str:
    minutes, seconds = divmod(round(checked.duration_s), 60)
    names = " ".join(str(entry["name"]) for entry in checked.sections) or "yok"
    at = f", insanın hızı {sim_ortak.speed_text(checked.speed)}" if checked.speed else ""
    return (
        f"{len(checked.jobs)} iş, {len(checked.sections)} bölüm ({names}); noktalar arası {checked.length_m:.0f} m; "
        f"beklenen süre {minutes} dk {seconds} sn{at} (eklentinin yüzde hesabı: hızlanıp yavaşlamadan, köşeler "
        "dönülmeden)"
    )


def as_json(checked: Checked) -> dict[str, object]:
    out = asdict(checked)
    out["jobs"] = [{key: value for key, value in asdict(job).items() if value is not None} for job in checked.jobs]
    out["length_m"] = round(checked.length_m, 1)
    out["duration_s"] = round(checked.duration_s, 1)
    return {"surum": 1, "ok": checked.ok, **out}


def tilde(path: Path | str) -> str:
    home = str(Path.home())
    text = str(path)
    return "~" + text[len(home) :] if text.startswith(home + "/") else text


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    say = print
    if arguments[:1] in (["-h"], ["--help"]):
        say(f"{USAGE}   (ör. sim_rota takip_testi donus)")
        say("          sim_rota --denetle <rota> [--json]   (sim gerekmez: dosyayı satır satır denetler)")
        say("İnsanı rotanın başından ya da verilen bölümünden yürütür; rota yürürken verilirse o bölüme geçer.")
        say("Yüzde, bölümün içinden başlatır (süresine göre): sim_rota takip_testi donus 50 dönüşün ortasından.")
        say(
            "İnsan başladığı noktada değilse önce oraya koşar (3,5 m/s), durur, sonra başlar; bu geçiş rotaya sayılmaz."
        )
        say(f"<rota>: depodaki bir rotanın adı, ~/{OWN_FOLDER}/<ad>.txt'deki kendi dosyanın adı ya da bir dosyanın")
        say("yolu. Önce depodakine bakılır; kendi dosyanın adı depodaki bir rotanınki olamaz (denemeler rotayı adıyla")
        say("kaydeder). Göndermeden önce denetler: HATA'da göndermez, uyarıları yazar. Satır biçimi rota dosyalarının")
        say("başında yazar (git <x> <y> <hız>, don <derece> [<derece/sn>], bekle <saniye>, bolum <ad>).")
        say("--hiz <hız>: rotaların bütün git satırlarının hızı yerine bu hız (m/s, 0,3–6; yuruyus = 1,4, kosu = 3,5;")
        say("rota = rotadaki gibi). Hemen geçerli, yürünen rotada da; don ve bekle değişmez. Başka hız gelene dek")
        say("sürer, sim yeniden açılınca rotadaki gibi. Yalnız: sim_rota --hiz kosu; rotayla: sim_rota takip_testi")
        say("--hiz 1,4. Kayıt hızın ne zaman değiştiğini yazar; sim_karsilastir farklı hızlı denemelere karar vermez.")
        say("\n".join(listing()))
        return 0
    if arguments[:1] == ["--denetle"]:
        parser = argparse.ArgumentParser(prog="sim_rota --denetle", description="Rota dosyasını denetler.")
        parser.add_argument("rota")
        parser.add_argument("--json", action="store_true", help="arayüz için tek JSON nesnesi")
        parser.add_argument("--hiz", help="beklenen süre bu hızla (m/s, yuruyus, kosu ya da rota)")
        options = parser.parse_args(arguments[1:])
        try:
            speed = speed_of(options.hiz) if options.hiz is not None else None
        except RouteError as error:
            say(f"HATA: {error}")
            return 1
        try:
            file, name, own = locate(options.rota)
        except RouteError as error:
            if options.json:
                say(json.dumps({"surum": 1, "ok": False, "route": route_name(options.rota), "file": None,
                                "errors": [{"line": None, "text": str(error)}]}, ensure_ascii=False))  # fmt: skip
            else:
                say(f"HATA: {error}")
            return 1
        checked = check(file, name, own, speed)
        if options.json:
            say(json.dumps(as_json(checked), ensure_ascii=False))
            return 0 if checked.ok else 1
        say(f"Rota denetimi: {name} ({tilde(file)}; {'kendi dosyan' if own else 'depodaki rota'})")
        show(checked, say)
        if checked.ok:
            say(f"  ✓ {summary(checked)}")
        say(f"Özet: {len(checked.errors)} HATA, {len(checked.warnings)} uyarı")
        return 0 if checked.ok else 1
    return send(arguments, say)


def fail(text: str, say: Callable[[str], None]) -> int:
    say(f"HATA: {text}")
    say(USAGE)
    say(f"Kendi rota dosyan: ~/{OWN_FOLDER}/<ad>.txt (sim_rota <ad>) ya da dosyanın yolu (sim_rota ~/.../<ad>.txt).")
    say("\n".join(listing()))
    return 1


def topics_of_gazebo() -> list[str]:
    """The topics of the running simulation (gz topic -l)."""
    return subprocess.run(["gz", "topic", "-l"], capture_output=True, text=True).stdout.split()


def not_open(topic: str, say: Callable[[str], None]) -> int:
    say(f"HATA: sim açık değil ({topic} topic'i yok). Önce başka bir terminalde simi aç:")
    say(f"  cd {REPO}")
    say("  make px4_sitl gz_x500_kamera_35_duz_alan")
    say("Gazebo penceresinde insan görününce yeniden sim_rota.")
    return 1


Box = dict[str, Any]  # a message of the box Rota (RotaDosyasi.hpp, StatusJson)


@contextlib.contextmanager
def box_rota() -> Iterator[Callable[[], Box | None]]:
    """What the plugin tells of the box Rota from now on: a function that gives the latest message (None: none yet)."""
    latest: list[Box] = []
    echo = subprocess.Popen(
        ["gz", "topic", "-e", "--json-output", "-t", sim_ortak.STATUS_TOPIC],
        stdout=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )

    def read() -> None:
        for line in echo.stdout or ():
            with contextlib.suppress(ValueError, KeyError, TypeError):  # not a message of the boxes
                box = json.loads(json.loads(line)["data"])
                if box["slot"] == "rota":
                    latest.append(box)

    threading.Thread(target=read, daemon=True).start()
    try:
        yield lambda: latest[-1] if latest else None
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(echo.pid, signal.SIGTERM)
        echo.wait()


def waited(told: Callable[[], Box | None], true: Callable[[Box], bool]) -> bool:
    """Whether the plugin tells a message of which this is true within SEND_WAIT_S."""
    end = time.monotonic() + SEND_WAIT_S
    while time.monotonic() < end:
        box = told()
        if box is not None and true(box):
            return True
        time.sleep(0.02)
    return False


def publish(message: list[str], arrived: Callable[[Box], bool], topics: list[str], *, once: bool = False) -> bool:
    """Sends a message to the plugin until the plugin tells that it has it; False if it never does. Sent once when
    that cannot be known: nobody tells the box Rota; or, with once (a message that must not be heard twice), the
    plugin tells nothing before it is sent, or what it would tell is true already."""
    command = ["gz", "topic", *message]
    if sim_ortak.STATUS_TOPIC not in topics:
        subprocess.run(command, check=True)
        return True
    with box_rota() as told:
        if once and (not waited(told, lambda _: True) or arrived(told() or {})):
            subprocess.run(command, check=True)
            return True
        for _ in range(SEND_TRIES):
            subprocess.run(command, check=True)
            if waited(told, arrived):
                return True
    return False


def send_speed(speed: float, topics: list[str], say: Callable[[str], None]) -> bool:
    """Sends the chosen speed to the plugin; False (and why) if the plugin cannot take one or never has it."""
    if SPEED_TOPIC not in topics:
        say(f"HATA: eklenti hız seçimini bilmiyor ({SPEED_TOPIC} topic'i yok): sim, hız seçimi eklenmeden önce")
        say("derlenmiş bir eklentiyle açık. PX4'ü derleyip (make px4_sitl) kur.sh'ı çalıştır, simi yeniden aç.")
        say("Hiçbir şey gönderilmedi.")
        return False

    def in_force(box: Box) -> bool:
        return math.isclose((box.get("ayarlar") or {}).get("secilen_hiz_m_s") or 0.0, speed, abs_tol=0.005)

    if publish(["-t", SPEED_TOPIC, "-m", "gz.msgs.Double", "-p", f"data: {speed:g}"], in_force, topics):
        return True
    say(f"HATA: insanın hızı sime ulaşmadı ({SEND_TRIES} kez gönderildi, eklenti yeni hızı söylemedi).")
    say("Rota başlatılmadı. Aynı komutu yeniden dene; sürerse simi yeniden aç.")
    return False


def send_route(data: str, topics: list[str], say: Callable[[str], None]) -> bool:
    """Sends the request for a route to the plugin; False (and why) if the plugin never has it."""

    def asked(box: Box) -> bool:
        return ((box.get("output") or {}).get("request") or {}).get("data") == data

    if publish(["-t", TOPIC, "-m", "gz.msgs.StringMsg", "-p", f'data: "{data}"'], asked, topics, once=True):
        return True
    say(f"HATA: rota sime ulaşmadı ({SEND_TRIES} kez gönderildi, eklenti isteği söylemedi).")
    say("Aynı komutu yeniden dene; sürerse simi yeniden aç.")
    return False


def send(arguments: list[str], say: Callable[[str], None]) -> int:
    """Checks the route and sends it to the plugin (and the chosen speed first, with --hiz)."""
    try:
        arguments, speed_word = take_speed(arguments)
        speed = speed_of(speed_word) if speed_word is not None else None
    except RouteError as error:
        return fail(str(error), say)
    if speed is not None and not arguments:  # only the speed
        topics = topics_of_gazebo()
        if TOPIC not in topics:
            return not_open(TOPIC, say)
        if not send_speed(speed, topics, say):
            return 1
        say(f"Gönderildi: insanın hızı {sim_ortak.speed_text(speed)} (rotanın git satırları yerine; hemen geçerli). "
            f"Eklentinin söylediği: gz topic -e -t {sim_ortak.STATUS_TOPIC} (ayarlar.secilen_hiz_m_s).")  # fmt: skip
        return 0
    if not arguments or not arguments[0]:
        return fail("rota adı verilmedi.", say)
    if len(arguments) > 3:
        return fail("en çok üç şey verilir: rota, bölüm ve bölümün yüzdesi.", say)
    section = arguments[1] if len(arguments) > 1 else ""
    try:
        percent = percent_of(arguments[2]) if len(arguments) > 2 else 0
        file, name, own = locate(arguments[0])
    except RouteError as error:
        return fail(str(error), say)
    checked = check(file, name, own, speed)
    if not checked.ok:
        say(f"HATA: {name} rotası yürütülemez ({tilde(file)}):")
        show(checked, say)
        say(f"Düzeltip yeniden dene; bütün denetim: sim_rota --denetle {name}")
        return 1
    names = [str(entry["name"]) for entry in checked.sections]
    if section and section not in names:
        say(f'HATA: {name} rotasında "{section}" adında bir bölüm yok.')
        say(f"Bölümleri: {' '.join(names)}")
        return 1
    # gz topic -p sends into the void, and ends with 0, when no simulation runs: look for the plugin's topic first
    topics = topics_of_gazebo()
    if TOPIC not in topics:
        return not_open(TOPIC, say)
    if speed is not None and not send_speed(speed, topics, say):
        return 1  # the route is not sent either: it would be walked at another speed than asked
    # The plugin finds a route of the repository by its name; an own file goes by its full path (the plugin looks in
    # its own ~/auto-follow-rotalar too, but Gazebo may run with another HOME)
    data = (str(file) if own else name) + (f" {section}" if section else "") + (f" {percent}" if percent else "")
    if not send_route(data, topics, say):
        return 1
    at = f", insanın hızı {sim_ortak.speed_text(speed)}" if speed is not None else ""
    start = (
        f" ({section} bölümünün %{percent} noktasından)" if percent else f" ({section} bölümünden)" if section else ""
    )
    say(f"Gönderildi: {name}{start}{at}. Rota başlamazsa nedeni sim "
        f"terminalinde yazar (ve Rota kutusunda: gz topic -e -t {sim_ortak.STATUS_TOPIC}).")  # fmt: skip
    if checked.warnings:
        say(f"{len(checked.warnings)} uyarı (rota yine de gönderildi):")
        show(checked, say)
    return 0


if __name__ == "__main__":
    sys.exit(main())
