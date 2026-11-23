"""The route files of the person (tez/sim/models/insan/rotalar/*.txt) follow the rules of the plugin that reads them
(InsanHareket::OnRoute in tez/sim/plugins/insan_hareket/InsanHareket.cpp):

    git <x> <y> <speed>      speed > 0 [m/s]
    don <degrees> [<rate>]   rate > 0 [deg/s], 90 if not given
    bekle <seconds>          seconds >= 0
    bolum <name>             one word
    anything after a # is a note; empty lines are skipped; one job per line, nothing more on it

The plugin does not start a file in which one line cannot be read, so one wrong line would leave a route unusable
in the simulation, with only a message in the terminal of Gazebo.
"""

import re
from pathlib import Path

import pytest

import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent
ROUTES = sorted((SIM / "models" / "insan" / "rotalar").glob("*.txt"))
PLUGIN = (SIM / "plugins" / "insan_hareket" / "InsanHareket.cpp").read_text()
# A number as the C++ stream reads one (">>" into a double): no "nan" or "inf", no "_". A little stricter than the
# plugin: here the number has to be the whole word.
NUMBER = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)([eE][+-]?\d+)?")


def constant(name: str) -> float:
    """A constant of the plugin, read from its source: const double <name> = <value>;"""
    return float(re.search(rf"const double {name} = ([\d.]+);", PLUGIN).group(1))


MAX_SPEED = constant("kMaxSpeed")  # [m/s] a faster "git" would be cut to this without a word
DEFAULT_TURN = constant("kRouteDefaultTurn")  # [deg/s] "don" without a rate
RUN_ABOVE = constant("kRunSpeed") + constant("kRunBand")  # [m/s] the person runs above this ...
WALK_BELOW = constant("kRunSpeed") - constant("kRunBand")  # ... and walks below this


def number(word: str) -> float:
    if not NUMBER.fullmatch(word):
        raise ValueError(word)
    return float(word)


def read_route(lines: list[str]) -> list[tuple[str, list[float | str]]]:
    """The jobs and section marks of a route file, as the plugin reads them; ValueError for a line it refuses."""
    out = []
    for line in lines:
        words = line.split("#", 1)[0].split()
        if not words:
            continue
        word, rest = words[0], words[1:]
        if word == "git" and len(rest) == 3:
            values = [number(w) for w in rest]
            ok = values[2] > 0
        elif word == "don" and len(rest) in (1, 2):
            values = [number(w) for w in rest] + ([DEFAULT_TURN] if len(rest) == 1 else [])
            ok = values[1] > 0
        elif word == "bekle" and len(rest) == 1:
            values = [number(rest[0])]
            ok = values[0] >= 0
        elif word == "bolum" and len(rest) == 1:
            values, ok = rest, True
        else:
            ok = False
        if not ok:
            raise ValueError(line)
        out.append((word, values))
    return out


@pytest.mark.parametrize(
    "line",
    [
        "git 1 2",
        "git 1 2 0",
        "git 1 2 -1.6",
        "git 1 2 3 4",
        "git a 2 3",
        "git 1 2 nan",
        "don",
        "don 90 0",
        "don 90 abc",
        "don 90 120 5",
        "bekle -1",
        "bekle",
        "bolum",
        "bolum a b",
        "zipla 3",
        "GIT 1 2 3",
    ],
)
def test_the_rules_refuse_what_the_plugin_refuses(line: str) -> None:
    with pytest.raises(ValueError):
        read_route([line])


def test_the_rules_take_what_the_plugin_takes() -> None:
    lines = [
        "# a note",
        "",
        "bolum giris",
        "git 13 0 1.6   # walk",
        "git -4 17 3.5",
        "don 360 120",
        "don -90",
        "bekle 0",
        "bekle 1.5",
        "git .5 +2 6",
    ]
    assert read_route(lines) == [
        ("bolum", ["giris"]),
        ("git", [13.0, 0.0, 1.6]),
        ("git", [-4.0, 17.0, 3.5]),
        ("don", [360.0, 120.0]),
        ("don", [-90.0, 90.0]),
        ("bekle", [0.0]),
        ("bekle", [1.5]),
        ("git", [0.5, 2.0, 6.0]),
    ]


def test_there_are_route_files() -> None:
    assert [route.stem for route in ROUTES] == ["model_testi", "takip_testi"]


@pytest.mark.parametrize("route", ROUTES, ids=[route.stem for route in ROUTES])
def test_every_line_of_a_route_file_can_be_read(route: Path) -> None:
    jobs = read_route(route.read_text(encoding="utf-8").splitlines())
    assert any(word != "bolum" for word, _ in jobs)
    for word, values in jobs:
        if word == "git":
            assert values[2] <= MAX_SPEED, values


def test_the_approach_runs_and_walks_as_the_route_files_do() -> None:
    """K10: the person runs to where a route or a section begins at the run of the route files, and walks the last
    part at their walk (InsanHareket.cpp, kApproachSpeed and kApproachWalkSpeed)."""
    speeds = {
        values[2] for route in ROUTES for word, values in read_route(route.read_text().splitlines()) if word == "git"
    }
    run, walk = constant("kApproachSpeed"), constant("kApproachWalkSpeed")
    assert (run, walk) == (3.5, 1.6)
    assert run in speeds and run > RUN_ABOVE  # a run, the one of the files
    assert walk in speeds and walk < WALK_BELOW  # a walk, the one of the files


@pytest.mark.parametrize("route", ROUTES, ids=[route.stem for route in ROUTES])
def test_every_section_has_its_own_name_and_begins_by_going_to_a_point(route: Path) -> None:
    # A route can be started from any section ("takip_testi donus"). The plugin starts from the last section of a
    # name, so two sections must not share one. The route begins at the point of its first line (the person first
    # runs there from wherever they are: the header of the files says so), which needs a "git" there. The files
    # begin every other section with a "git" too (takip_testi: to where the section before it ended).
    jobs = read_route(route.read_text(encoding="utf-8").splitlines())
    names = [values[0] for word, values in jobs if word == "bolum"]
    assert names and len(names) == len(set(names))
    assert jobs[0][0] == "bolum"
    for k, (word, _) in enumerate(jobs):
        if word == "bolum":
            assert jobs[k + 1][0] == "git", jobs[k]
