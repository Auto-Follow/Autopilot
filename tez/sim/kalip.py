#!/usr/bin/env python3
"""sim_kalip: writes the route file of a simple shape (a square, a circle, a zigzag ...) and starts it.

    sim_kalip                          the shapes, with their sizes
    sim_kalip <kalıp> [boyut] [--hiz <hız>]   writes ~/auto-follow-rotalar/kalip_<kalıp>_<boyut>.txt, checks it
                                       and starts it as sim_rota does (--hiz is sim_rota's)
    sim_kalip <kalıp> [boyut] --yalniz-yaz    only writes and checks it; no simulation needed
    --json                             for the interface: the shapes, or the check of the written file

A shape becomes a route file and nothing else: the plugin of the person, the check, the record and the comparison
know those files already. One shape and size is always the same file, so two trials of it can be compared. Each side
or turn is a section: sim_rota kalip_kare_15 kenar_3 begins there. Only the standard library (rota.py).
"""

import argparse
import json
import math
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

import rota
import sim_ortak

START = (13, 0)  # [m] where every shape begins, as takip_testi does: ahead of the drone, which takes off at (0, 0)
WALK = sim_ortak.SPEED_PRESETS["yuruyus"]  # [m/s] of the "git" lines; --hiz changes it live
CURVE_STEP = 1.0  # [m] at most between two points of a curve: the person rounds the corners in between
CURVE_POINTS = 16  # ... and at least this many points a turn
Part = tuple[str, list[str]]  # a section: its name and its lines


@dataclass(frozen=True)
class Shape:
    words: str  # in Turkish: what the person does
    size: str  # in Turkish: what the size is
    default: int
    least: int
    most: int  # the whole shape stays on the detailed ground (rota.DETAILED)
    parts: Callable[[int], Iterator[Part]]
    unit: str = "m"


def go(x: float, y: float, speed: float = WALK) -> str:
    """A "git" line to a point given from START."""
    # + 0.0: no "-0"
    return f"git {round(START[0] + x, 2) + 0.0:g} {round(START[1] + y, 2) + 0.0:g} {speed:g}"


def line_there(*points: tuple[float, float]) -> list[str]:
    return [go(x, y) for x, y in points]


def curve(at: Callable[[float], tuple[float, float]], length: float) -> list[str]:
    """The points of a curve; at(0) is where it begins (the person is there already), at(1) its end."""
    n = max(CURVE_POINTS, math.ceil(length / CURVE_STEP))
    return line_there(*(at(i / n) for i in range(1, n + 1)))


def sides(*corners: tuple[float, float]) -> Iterator[Part]:
    for i, corner in enumerate(corners, start=1):
        yield f"kenar_{i}", line_there(corner)


def back_and_forth(size: int) -> Iterator[Part]:
    for i in (1, 2):
        yield f"gidis_{i}", [*line_there((size, 0)), "bekle 2"]
        yield f"donus_{i}", [*line_there((0, 0)), "bekle 2"]


def triangle(size: int) -> Iterator[Part]:
    return sides((size, 0), (size / 2, size * math.sqrt(3) / 2), (0, 0))


def ellipse(length: float, width: float) -> Iterator[Part]:
    """One turn to the left, one to the right, from the end that is nearest to the drone."""
    around = math.pi * (3 * (length + width) / 2 - math.sqrt((3 * length + width) * (length + 3 * width)) / 2)
    for name, side in (("sola_tur", -1), ("saga_tur", 1)):

        def at(s: float, side: int = side) -> tuple[float, float]:
            return length / 2 * (1 - math.cos(2 * math.pi * s)), side * width / 2 * math.sin(2 * math.pi * s)

        yield name, [*curve(at, around), "bekle 2"]


def eight(size: int) -> Iterator[Part]:
    """Two round loops one after the other: the first to the right, the second to the left."""
    r = size / 4

    def first(s: float) -> tuple[float, float]:  # one half of the near loop; its other half is walked last
        return r * (1 - math.cos(math.pi * s)), r * math.sin(math.pi * s)

    def second(s: float) -> tuple[float, float]:
        return 2 * r + r * (1 - math.cos(2 * math.pi * s)), -r * math.sin(2 * math.pi * s)

    def last(s: float) -> tuple[float, float]:
        return r * (1 + math.cos(math.pi * s)), -r * math.sin(math.pi * s)

    yield "ilk_yarim", curve(first, math.pi * r)
    yield "ikinci_halka", curve(second, 2 * math.pi * r)
    yield "son_yarim", curve(last, math.pi * r)


def there_and_back(points: list[tuple[float, float]]) -> Iterator[Part]:
    yield "gidis", [*line_there(*points), "bekle 2"]
    yield "donus", [*line_there(*points[-2::-1], (0, 0)), "bekle 2"]


def zigzag(size: int) -> Iterator[Part]:
    n = max(2, round(size / 5))
    middle = [(size * i / n, 3.0 if i % 2 else -3.0) for i in range(1, n)]
    return there_and_back([*middle, (size, 0)])


def winding(size: int) -> Iterator[Part]:
    n, waves = max(CURVE_POINTS, size), max(1, round(size / 15))
    return there_and_back(
        [(size * i / n, 3 * math.sin(2 * math.pi * waves * i / n)) for i in range(1, n)] + [(size, 0)]
    )


def spiral(size: int) -> Iterator[Part]:
    """Three turns, each wider: from the middle out to the size."""

    def at(s: float) -> tuple[float, float]:
        return size / 2 * s * math.cos(6 * math.pi * s), size / 2 * s * math.sin(6 * math.pi * s)

    lines = curve(at, 3 * math.pi * size / 2)
    third = len(lines) // 3
    for i in range(3):
        yield f"tur_{i + 1}", lines[i * third : (i + 1) * third if i < 2 else None]


def stop_and_go(size: int) -> Iterator[Part]:
    for i in range(1, 5):
        yield f"parca_{i}", [*line_there((size * i / 4, 0)), "bekle 3"]


def approach(size: int) -> Iterator[Part]:
    yield "yaklasma", [*line_there((-size, 0)), "bekle 2"]


def crossing(size: int) -> Iterator[Part]:
    yield "kenara", [*line_there((0, size / 2)), "bekle 2"]
    yield "saga", [*line_there((0, -size / 2)), "bekle 2"]
    yield "sola", [*line_there((0, size / 2)), "bekle 2"]


def u_turn(size: int) -> Iterator[Part]:
    yield "gidis", line_there((size, 0))
    yield (
        "u_donusu",
        curve(lambda s: (size + 2 * math.sin(math.pi * s), 2 * (1 - math.cos(math.pi * s))), 2 * math.pi),
    )
    yield "gelis", [*line_there((0, 4)), "bekle 2"]


def speeding_up(size: int) -> Iterator[Part]:
    for i, speed in enumerate((0.8, 1.4, 2.0, 2.5, 3.5), start=1):
        yield f"hiz_{i}", [go(size * i / 5, 0, speed)]
    yield "yavaslama", [go(size + 3, 0), "bekle 2"]


def turning(turns: int) -> Iterator[Part]:
    yield "sola", [f"don {360 * turns} 90", "bekle 2"]
    yield "saga", [f"don {-360 * turns} 90", "bekle 2"]


SIDE, WHOLE = "kenar", "boy"
SHAPES = {
    "ileri_geri": Shape("düz gider, döner, geri gelir; iki kez", "gidilen yol", 15, 5, 60, back_and_forth),
    "kare": Shape(
        "karenin çevresinde yürür", SIDE, 15, 5, 60, lambda s: sides((s, 0), (s, s), (0, s), (0, 0))
    ),
    "dikdortgen": Shape(
        "eni boyunun yarısı olan dikdörtgenin çevresinde yürür", "uzun kenar", 20, 6, 60,
        lambda s: sides((s, 0), (s, s / 2), (0, s / 2), (0, 0)),
    ),
    "ucgen": Shape("eşkenar üçgenin çevresinde yürür", SIDE, 20, 5, 60, triangle),
    "daire": Shape("bir tur sola, bir tur sağa", "çap", 16, 5, 60, lambda s: ellipse(s, s)),
    "elips": Shape("eni boyunun yarısı; bir tur sola, bir tur sağa", WHOLE, 24, 10, 60, lambda s: ellipse(s, s / 2)),
    "sekiz": Shape("sekiz çizer: yönü ortada değişir", WHOLE, 24, 12, 60, eight),
    "zikzak": Shape("5 m'de bir sağa sola kırarak gider, geri döner", "gidilen yol", 30, 10, 60, zigzag),
    "kivrimli": Shape("yumuşak kıvrımlarla gider, geri döner", "gidilen yol", 30, 15, 60, winding),
    "sarmal": Shape("ortadan dışa üç tur açılır", "dış çap", 24, 12, 60, spiral),
    "dur_kalk": Shape("dört kez yürür, her birinde 3 sn durur", "bütün yol", 24, 8, 60, stop_and_go),
    "yaklasma": Shape("drona doğru yürür, altından geçer, uzaklaşır", "gidilen yol", 25, 5, 40, approach),
    "yandan_gecis": Shape("dronun önünden sağa, sonra sola geçer", "geçilen yol", 20, 4, 60, crossing),
    "u_donusu": Shape("düz gider, 4 m'lik yarım daireyle döner, geri gelir", "gidilen yol", 20, 5, 60, u_turn),
    "hizlanma": Shape("0,8'den 3,5 m/s'ye beş basamakta hızlanır", "bütün yol", 50, 25, 70, speeding_up),
    "yerinde_don": Shape("yürümez: olduğu yerde sola, sonra sağa döner", "tur sayısı", 1, 1, 5, turning, "tur"),
}  # fmt: skip


class ShapeError(Exception):
    """The shape cannot be written: the reason in Turkish."""


def size_of(name: str, word: str | None) -> int:
    """The size asked for, the shape's own without one. ShapeError if it is no whole number inside its limits."""
    shape = SHAPES[name]
    if word is None:
        return shape.default
    if not word.isascii() or not word.isdigit() or not shape.least <= int(word) <= shape.most:
        raise ShapeError(
            f'boyut "{word}" olmaz: {name} için {shape.least} ile {shape.most} {shape.unit} arası tam sayı'
        )
    return int(word)


def route_text(name: str, size: int) -> str:
    """The route file of the shape."""
    shape = SHAPES[name]
    out = [
        f"# {name}, {shape.size} {size} {shape.unit}: {shape.words}.",
        f"# sim_kalip {name} {size} yazdı ve her çalışmasında yeniden yazar: değiştireceksen başka adla kaydet.",
        "",
        "bolum baslangic",
        go(0, 0),
        "bekle 2",
    ]
    for section, lines in shape.parts(size):
        out += ["", f"bolum {section}", *lines]
    return "\n".join(out) + "\n"


def write(name: str, size: int, home: Path | None = None) -> Path:
    folder = (home or Path.home()) / rota.OWN_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    file = folder / f"kalip_{name}_{size}.txt"
    file.write_text(route_text(name, size), encoding="utf-8")
    return file


def shapes_json() -> dict[str, object]:
    return {
        "surum": 1,
        "kaliplar": [
            {"ad": name, "aciklama": s.words, "boyut": s.size, "birim": s.unit, "varsayilan": s.default,
             "en_az": s.least, "en_cok": s.most}
            for name, s in SHAPES.items()
        ],
    }  # fmt: skip


def listing() -> list[str]:
    return ["Kalıplar (boyut verilmezse parantezdeki):"] + [
        f"  {name:<13} {s.words} ({s.size} {s.default} {s.unit}; {s.least}–{s.most})" for name, s in SHAPES.items()
    ]


USAGE = "Kullanım: sim_kalip <kalıp> [boyut] [--hiz <hız>] [--yalniz-yaz] [--json]"


def help_text() -> str:
    return "\n".join([
        f"{USAGE}   (ör. sim_kalip kare 15)",
        "Basit bir kalıbı rota dosyası olarak yazar ve açık simde başlatır; insan önce başladığı noktaya gider.",
        f"Dosya: ~/{rota.OWN_FOLDER}/kalip_<kalıp>_<boyut>.txt. Her kenar ya da tur ayrı bölümdür:",
        "  sim_rota kalip_kare_15 kenar_3",
        "--hiz <hız>: insanın hızı (m/s, 0,3–6; yuruyus, kosu ya da rota); kalıplar yürüyüşle yazılır.",
        "--yalniz-yaz: dosyayı yazar ve denetler, simi aramaz. --json: arayüz için (kalıpsız: kalıpların listesi).",
        *listing(),
    ])  # fmt: skip


class Parser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise ShapeError(message)


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if arguments[:1] in (["-h"], ["--help"]):
        print(help_text())
        return 0
    parser = Parser(prog="sim_kalip", add_help=False)
    parser.add_argument("kalip", nargs="?")
    parser.add_argument("boyut", nargs="?")
    parser.add_argument("--hiz")
    parser.add_argument("--yalniz-yaz", action="store_true")
    parser.add_argument("--json", action="store_true")
    try:
        options = parser.parse_args(arguments)
    except ShapeError as error:
        print(f"HATA: anlaşılmadı ({error}).\n{USAGE}")
        return 1
    if options.kalip is None:
        print(json.dumps(shapes_json(), ensure_ascii=False) if options.json else "\n".join(listing()))
        return 0
    try:
        if options.kalip not in SHAPES:
            raise ShapeError(f'"{options.kalip}" adında bir kalıp yok. Kalıplar: {" ".join(SHAPES)}')
        size = size_of(options.kalip, options.boyut)
        speed = rota.speed_of(options.hiz) if options.hiz is not None else None
        file = write(options.kalip, size)
    except (ShapeError, rota.RouteError, OSError) as error:
        text = str(error) if not isinstance(error, OSError) else f"rota dosyası yazılamadı: {error}"
        if options.json:
            print(json.dumps({"surum": 1, "ok": False, "file": None, "errors": [{"line": None, "text": text}]},
                             ensure_ascii=False))  # fmt: skip
        else:
            print(f"HATA: {text}")
        return 1
    if options.json or options.yalniz_yaz:
        checked = rota.check(file, file.stem, True, speed)
        if options.json:
            print(json.dumps(rota.as_json(checked), ensure_ascii=False))
        else:
            print(f"Yazıldı: {rota.tilde(file)}")
            rota.show(checked, print)
            print(f"  {rota.summary(checked)}")
        return 0 if checked.ok else 1
    print(f"Yazıldı: {rota.tilde(file)}")
    return rota.send([str(file), *(["--hiz", options.hiz] if options.hiz is not None else [])], print)


if __name__ == "__main__":
    sys.exit(main())
