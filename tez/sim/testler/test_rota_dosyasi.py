"""The route files as the plugin of the person reads them (plugins/insan_hareket/RotaDosyasi.hpp, built here with g++
and tried through a small driver): the jobs with their line numbers and texts, the errors, finding the file of a
route request (the repository, ~/auto-follow-rotalar, a full path) and the message of the box Rota on
/auto_follow/sim_durum (m06 spec requirement 15)."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import rota
import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent
PLUGIN = SIM / "plugins" / "insan_hareket"
ROUTES = sorted((SIM / "models" / "insan" / "rotalar").glob("*.txt"))

# The driver: tries one function of RotaDosyasi.hpp, chosen by its first argument.
#   read <file>                              one line per job: line, kind, numbers, section, text; then sections,
#                                            then "error <line> <text>"
#   find <asked> <repo file or -> <folder>   path, name, own, error (one per line)
#   status <key=value>...                    the JSON of the box Rota
#   clean <max> <text>                       CleanUtf8 (the text given as hex bytes)
#   percent <word>                           StartPercent
#   point <share> <seconds>...               PointOf: the job and the share of it
#   refusal <status> <open 0|1> <age [s]>    ShowRefusal: the status and reason after a refused request
DRIVER = r"""
#include <fstream>
#include <iomanip>
#include <iostream>
#include "RotaDosyasi.hpp"

static std::string unhex(const std::string &_hex)
{
	std::string out;
	for (std::size_t i = 0; i + 1 < _hex.size(); i += 2) {
		out += static_cast<char>(std::stoi(_hex.substr(i, 2), nullptr, 16));
	}
	return out;
}

int main(int argc, char **argv)
{
	const std::string what = argv[1];

	if (what == "read") {
		std::ifstream in(argv[2], std::ios::binary);
		const auto_follow::RouteFile file = auto_follow::ReadRoute(in, 90.0);
		std::cout << std::setprecision(10);
		for (const auto_follow::RouteLine &job : file.jobs) {
			const bool go = job.kind == auto_follow::RouteLine::Kind::Go;
			const char *kind = go ? "git" : job.kind == auto_follow::RouteLine::Kind::Turn ? "don" : "bekle";
			std::cout << "job\t" << job.line << "\t" << kind << "\t" << job.x << "\t" << job.y << "\t";
			std::cout << job.speed << "\t" << job.angle * 180.0 / M_PI << "\t" << job.rate * 180.0 / M_PI << "\t";
			std::cout << job.duration << "\t" << job.section << "\t" << job.text << "\n";
		}
		for (const auto &[name, index] : file.sections) {
			std::cout << "section\t" << name << "\t" << index << "\n";
		}
		std::cout << "error\t" << file.error_line << "\t" << file.error << "\n";

	} else if (what == "find") {
		const std::string repo = argv[3];
		const std::vector<std::string> own(argv + 4, argv + argc);
		const auto_follow::RouteLocation where = auto_follow::FindRoute(argv[2], repo == "-" ? "" : repo, own);
		std::cout << where.path << "\n" << where.name << "\n" << where.own << "\n" << where.error << "\n";

	} else if (what == "status") {
		auto_follow::RouteStatus s;
		for (int i = 2; i < argc; ++i) {
			const std::string pair = argv[i];
			const std::string key = pair.substr(0, pair.find('='));
			const std::string value = unhex(pair.substr(pair.find('=') + 1));
			if (key == "t_sim") s.t_sim = std::stod(value);
			else if (key == "option") s.option = value;
			else if (key == "path") s.path = value;
			else if (key == "status") s.status = value;
			else if (key == "reason") s.reason = value;
			else if (key == "command") s.command = value;
			else if (key == "route") s.route = value;
			else if (key == "section") s.section = value;
			else if (key == "percent") s.percent = std::stoi(value);
			else if (key == "section_percent") s.section_percent = std::stoi(value);
			else if (key == "remaining_s") s.remaining_s = std::stoi(value);
			else if (key == "approach") s.approach = value == "1";
			else if (key == "line") s.line = std::stoi(value);
			else if (key == "text") s.text = value;
			else if (key == "job") s.job = value;
			else if (key == "request") s.request = value;
			else if (key == "request_result") s.request_result = value;
			else if (key == "request_reason") s.request_reason = value;
		}
		std::cout << auto_follow::StatusJson(s);

	} else if (what == "percent") {
		std::cout << auto_follow::StartPercent(argv[2]);

	} else if (what == "point") {
		std::vector<double> expected;
		for (int i = 3; i < argc; ++i) { expected.push_back(std::stod(argv[i])); }
		const auto_follow::JobPoint point = auto_follow::PointOf(expected, std::stod(argv[2]));
		std::cout << point.job << " " << point.share;

	} else if (what == "refusal") {
		auto_follow::RouteStatus s;
		s.status = argv[2];
		s.request_result = "error";
		s.request_reason = "rota dosyası [x] yok";
		auto_follow::ShowRefusal(s, std::string(argv[3]) == "1", std::stod(argv[4]));
		std::cout << s.status << "\t" << s.reason;

	} else if (what == "clean") {
		const std::string out = auto_follow::CleanUtf8(unhex(argv[3]), std::stoul(argv[2]));
		for (const unsigned char c : out) {
			std::cout << std::hex << std::setw(2) << std::setfill('0') << static_cast<int>(c);
		}
	}

	return 0;
}
"""


@pytest.fixture(scope="module")
def driver(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The driver, built once for these tests (as strictly as the compiler allows: a warning fails the build)."""
    compiler = shutil.which("g++")
    if compiler is None:
        pytest.skip("g++ yok: RotaDosyasi.hpp denenemedi (PX4'ü derleyen bilgisayarda vardır)")
    folder = tmp_path_factory.mktemp("rota_dosyasi")
    (folder / "dene.cpp").write_text(DRIVER)
    program = folder / "dene"
    build = [compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", str(PLUGIN), str(folder / "dene.cpp")]
    subprocess.run([*build, "-o", str(program)], check=True, capture_output=True, text=True)
    return program


def read(driver: Path, file: Path) -> tuple[list[list[str]], list[tuple[str, int]], tuple[int, str]]:
    """(jobs, sections, (error line, error)) of a file as the plugin reads it."""
    out = subprocess.run([str(driver), "read", str(file)], capture_output=True, text=True, check=True).stdout
    jobs, sections, error = [], [], (0, "")
    for line in out.splitlines():
        kind, *rest = line.split("\t")
        if kind == "job":
            jobs.append(rest)
        elif kind == "section":
            sections.append((rest[0], int(rest[1])))
        else:
            error = (int(rest[0]), rest[1])
    return jobs, sections, error


def read_text(driver: Path, tmp_path: Path, text: str | bytes) -> tuple[list[list[str]], list, tuple[int, str]]:
    file = tmp_path / "rota.txt"
    file.write_bytes(text if isinstance(text, bytes) else text.encode())
    return read(driver, file)


def find(driver: Path, asked: str, repo: Path | None, *folders: Path) -> tuple[str, str, bool, str]:
    out = subprocess.run(
        [str(driver), "find", asked, str(repo) if repo else "-", *map(str, folders)], capture_output=True, text=True
    ).stdout.split("\n")
    return out[0], out[1], out[2] == "1", out[3]


def status(driver: Path, **fields: str | int | float) -> str:
    pairs = [f"{key}={str(value).encode().hex()}" for key, value in fields.items()]
    return subprocess.run([str(driver), "status", *pairs], capture_output=True, text=True, check=True).stdout


# --- Reading ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("route", ROUTES, ids=[route.stem for route in ROUTES])
def test_the_route_files_are_read_with_their_lines(driver, route):
    jobs, sections, error = read(driver, route)
    assert error == (0, "")
    lines = route.read_text(encoding="utf-8").splitlines()
    for job in jobs:
        number, kind, text = int(job[0]), job[1], job[-1]
        assert text == lines[number - 1].rstrip()  # the line as written, with its note
        assert text.split()[0] == kind
    assert [name for name, _ in sections] == [line.split()[1] for line in lines if line.startswith("bolum")]
    # every job belongs to the last section above it
    for name, index in sections:
        assert jobs[index][8] == name


def test_a_job_keeps_its_numbers_and_the_default_rate(driver, tmp_path):
    jobs, sections, error = read_text(driver, tmp_path, "bolum a\ngit 1 -2 1.6  # not\n\ndon -90\nbekle 0.5\n")
    assert error == (0, "")
    assert [job[:9] for job in jobs] == [
        ["2", "git", "1", "-2", "1.6", "0", "0", "0", "a"],
        ["4", "don", "0", "0", "0", "-90", "90", "0", "a"],
        ["5", "bekle", "0", "0", "0", "0", "0", "0.5", "a"],
    ]
    assert jobs[0][9] == "git 1 -2 1.6  # not" and sections == [("a", 0)]


def test_a_byte_order_mark_and_windows_line_ends_are_read(driver, tmp_path):
    jobs, _, error = read_text(driver, tmp_path, b"\xef\xbb\xbfbolum a\r\ngit 1 2 1.6\r\n")
    assert error == (0, "") and jobs[0][0] == "2" and jobs[0][9] == "git 1 2 1.6"


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("git 1 2", "git <x> <y> <hız>"),
        ("git 1 2 0", "git <x> <y> <hız>"),
        ("git 1 2 3 4", "git <x> <y> <hız>"),
        ("git 1 2 nan", "git <x> <y> <hız>"),
        ("don 90 0", "don <derece> [<derece/sn>]"),
        ("don 90 abc", "don <derece> [<derece/sn>]"),
        ("bekle -1", "bekle <saniye>"),
        ("bolum", "bolum <ad>"),
        ("bolum a b", "bolum <ad>"),
        ("zipla 3", 'bilinmeyen komut "zipla"'),
    ],
)
def test_a_line_that_cannot_be_read_is_told_with_its_number_and_form(driver, tmp_path, line, expected):
    jobs, sections, error = read_text(driver, tmp_path, f"bolum a\ngit 1 1 1\n# not\n{line}   \ngit 2 2 2\n")
    assert jobs == [] and sections == []  # nothing of the file is used
    assert error[0] == 4
    assert error[1].startswith(f"satır 4 okunamadı: {line} (beklenen: {expected}")


def test_a_file_without_jobs_is_an_error(driver, tmp_path):
    assert read_text(driver, tmp_path, "# only notes\nbolum a\n")[2] == (
        0,
        "rotada hiç iş yok (git, don ya da bekle satırı)",
    )


# --- Finding the file -------------------------------------------------------------------------------------------------


@pytest.fixture
def places(tmp_path: Path) -> tuple[Path, Path]:
    repo = tmp_path / "repo" / "rotalar"
    own = tmp_path / "home" / "auto-follow-rotalar"
    repo.mkdir(parents=True)
    own.mkdir(parents=True)
    for name in ("takip_testi", "model_testi"):
        (repo / f"{name}.txt").write_text("git 1 1 1\n")
    (own / "benim.txt").write_text("git 1 1 1\n")
    (own / "takip_testi.txt").write_text("git 9 9 9\n")  # the name of a route of the repository
    return repo, own


def test_a_name_is_the_repository_first_then_the_own_folder(driver, places):
    repo, own = places
    assert find(driver, "takip_testi", repo / "takip_testi.txt", own) == (
        str(repo / "takip_testi.txt"),
        "takip_testi",
        False,
        "",
    )
    assert find(driver, "benim", None, own) == (str(own / "benim.txt"), "benim", True, "")
    assert find(driver, "benim.txt", None, own)[:3] == (str(own / "benim.txt"), "benim", True)
    path, _, _, error = find(driver, "yok", None, own)
    assert path == "" and error == f"[yok] adında bir rota yok (depoda ve {own} içinde)"


def test_the_folder_of_before_comes_after_the_own_folder(driver, places, tmp_path):
    _, own = places
    before = tmp_path / "home" / "auto_follow_rotalar"
    before.mkdir()
    (before / "eski.txt").write_text("git 1 1 1\n")
    (before / "benim.txt").write_text("git 2 2 2\n")
    assert find(driver, "eski", None, own, before) == (str(before / "eski.txt"), "eski", True, "")
    assert find(driver, "benim", None, own, before)[0] == str(own / "benim.txt")
    assert find(driver, "yok", None, own, before)[3] == f"[yok] adında bir rota yok (depoda ve {own} içinde)"


def test_a_full_path_is_that_file_unless_it_has_the_name_of_a_route_of_the_repository(driver, places, tmp_path):
    repo, own = places
    other = tmp_path / "x" / "kosu.txt"
    other.parent.mkdir()
    other.write_text("git 1 1 1\n")
    assert find(driver, str(other), None, own) == (str(other), "kosu", True, "")
    # the repository's own file by its full path is the repository's route
    assert find(driver, str(repo / "takip_testi.txt"), repo / "takip_testi.txt", own)[2:] == (False, "")
    # another file of that name: refused, with the reason
    path, name, _, error = find(driver, str(own / "takip_testi.txt"), repo / "takip_testi.txt", own)
    assert path == "" and name == "takip_testi"
    assert error.startswith("depoda [takip_testi] adlı bir rota var; kendi dosyanın adını değiştir")
    assert find(driver, str(tmp_path / "yok.txt"), None, own)[3] == f"rota dosyası [{tmp_path / 'yok.txt'}] yok"
    assert "tam yoluyla" in find(driver, "x/kosu.txt", None, own)[3]


# --- The message of the box Rota --------------------------------------------------------------------------------------


def keys_of_the_sim_row() -> list[str]:
    return list(sim_ortak.status_entry("p", 1.0, "rota", "yok", None, "no_data"))


def test_the_message_has_the_keys_of_the_sim_row_in_their_order(driver):
    message = json.loads(status(driver))
    assert list(message) == keys_of_the_sim_row()
    assert message == {
        "surum": sim_ortak.STATUS_VERSION,
        "program": "InsanHareket",
        "t_sim": 0.0,
        "slot": "rota",
        "option": "yok",
        "name": None,
        "status": "no_data",
        "reason": None,
        "hz": None,
        "ms": None,
        "input": {"command": None},
        "output": {
            "route": None,
            "section": None,
            "percent": None,
            "section_percent": None,
            "remaining_s": None,
            "approach": False,
            "line": None,
            "text": None,
            "job": None,
            "request": None,
        },
        "ayarlar": {"secilen_hiz_m_s": None},  # the route's own speeds (test_insan_hizi.py)
        "metrikler": {"window_s": round(sim_ortak.STATUS_WINDOW)},
        "gercek": False,
    }


def test_the_message_of_a_line_being_walked(driver):
    text = 'git   44  30  1.6   # "köşe" \\ dön\tşimdi'
    message = json.loads(
        status(
            driver,
            t_sim=52.3164,
            option="takip_testi",
            path="/a/takip_testi.txt",
            status="running",
            command="rota",
            route="takip_testi",
            section="donus",
            percent=41,
            section_percent=7,
            remaining_s=172,
            line=57,
            text=text,
            job="git",
            request="takip_testi donus",
            request_result="started",
        )
    )
    assert message["t_sim"] == 52.316 and message["status"] == "running" and message["input"] == {"command": "rota"}
    assert message["output"] == {
        "route": "takip_testi",
        "section": "donus",
        "percent": 41,
        "section_percent": 7,
        "remaining_s": 172,
        "approach": False,
        "line": 57,
        "text": text,
        "job": "git",
        "request": {"data": "takip_testi donus", "result": "started", "reason": None},
    }


def test_how_far_into_the_section_a_request_starts(driver):
    """The third word of a request; sim_rota takes the same (with a % sign too)."""
    for word, percent in {
        "": 0,
        "0": 0,
        "7": 7,
        "50": 50,
        "99": 99,
        "100": -1,
        "-5": -1,
        "5.5": -1,
        "x": -1,
        "%5": -1,
    }.items():
        out = subprocess.run([str(driver), "percent", word], capture_output=True, text=True, check=True).stdout
        assert int(out) == percent, word
        if word and "%" not in word:
            if percent < 0:
                with pytest.raises(rota.RouteError, match="0 ile 99 arasında"):
                    rota.percent_of(word)
            else:
                assert rota.percent_of(word) == rota.percent_of(f"%{word}") == percent


@pytest.mark.parametrize(
    ("share", "seconds", "job", "part"),
    [
        (0.0, [10, 5], 0, 0.0),
        (0.5, [10, 10], 1, 0.0),
        (0.25, [10, 10], 0, 0.5),
        (0.9, [0, 4, 6], 2, 5 / 6),
        (0.0, [0, 4], 1, 0.0),  # a section that begins with "git" to where it begins: the job after it
        (0.5, [0, 0], 0, 0.0),
        (0.5, [], 0, 0.0),
    ],
)
def test_the_job_that_is_done_at_a_share_of_the_section(driver, share, seconds, job, part):
    out = subprocess.run(
        [str(driver), "point", str(share), *map(str, seconds)], capture_output=True, text=True, check=True
    )
    found = out.stdout.split()
    assert int(found[0]) == job and float(found[1]) == pytest.approx(part, abs=1e-5)


def test_a_long_or_broken_line_still_makes_a_valid_short_message(driver):
    long = "git 1 1 1 # " + "ş" * 400
    raw = status(driver, line=3, text=long, reason="r" * 300, request="x", request_result="error", request_reason="y")
    message = json.loads(raw)
    assert len(message["output"]["text"].encode()) <= 200 and long.startswith(message["output"]["text"])
    assert len(raw.encode()) <= sim_ortak.STATUS_LIMIT
    # bytes that are not UTF-8 (a file of an editor that writes Latin-1) become "?"
    out = subprocess.run([str(driver), "clean", "100", b"a\xfeb\xc3\xbc\xe2\x82".hex()], capture_output=True, text=True)
    assert bytes.fromhex(out.stdout) == "a?bü??".encode()
    out = subprocess.run([str(driver), "clean", "4", "ğğğ".encode().hex()], capture_output=True, text=True)
    assert bytes.fromhex(out.stdout) == "ğğ".encode()  # not cut inside a character


def refusal(driver: Path, status: str, open_: bool, age: float) -> tuple[str, str]:
    out = subprocess.run([str(driver), "refusal", status, "1" if open_ else "0", str(age)], capture_output=True,
                         text=True, check=True).stdout  # fmt: skip
    return tuple(out.split("\t"))


def test_a_refused_request_warns_while_nothing_moves_the_person_or_for_ten_seconds(driver):
    """One refused request kept the box warning until the next started route, also while the route before it
    walked on and after the keyboard took over. While a route or the keyboard moves the person, ten seconds; while
    nothing does, until something happens (the plugin then clears it: a started route, a keyboard command, the route's
    end); the refusal stays in output.request."""
    reason = "rota dosyası [x] yok"
    assert refusal(driver, "running", True, 3.0) == ("warning", reason)
    assert refusal(driver, "running", True, 10.5) == ("running", "")
    assert refusal(driver, "no_data", True, 600.0) == ("warning", reason)
    assert refusal(driver, "no_data", False, 1.0) == ("no_data", "")
    source = (PLUGIN / "InsanHareket.cpp").read_text()
    names = ("OnCommand", "OnDirection", "OnRoute", "RefuseRoute", "TellStatus", "RouteCommand")
    body = {name: source[source.index(f"void InsanHareket::{name}(") :].split("\n}\n", 1)[0] for name in names}
    for name in ("OnCommand", "OnDirection", "OnRoute", "RouteCommand"):
        assert "_refusal_open = false;" in body[name], name
    assert "_refusal_open = true;" in body["RefuseRoute"] and "ShowRefusal(status, _refusal_open," in body["TellStatus"]


def test_the_plugin_tells_the_box_on_the_topic_of_the_sim_row():
    source = (PLUGIN / "InsanHareket.cpp").read_text()
    assert re.search(r'kStatusTopic = "([^"]+)"', source).group(1) == sim_ortak.STATUS_TOPIC
    assert float(re.search(r"kStatusPeriod = ([\d.]+);", source).group(1)) == sim_ortak.STATUS_PERIOD
    assert "TellStatus(std::chrono::duration<double>(_info.simTime).count());" in source
    # also while the simulation is paused: before PreUpdate returns for a pause
    pre_update = source[source.index("void InsanHareket::PreUpdate") :]
    assert pre_update.index("TellStatus(") < pre_update.index("if (_info.paused)")


# --- The plugin and sim_rota read alike -------------------------------------------------------------------------------

SHARED = json.loads((Path(__file__).parent / "rota_satirlari.json").read_text(encoding="utf-8"))["cases"]


def bytes_of(case: dict) -> bytes:
    return bytes.fromhex(case["hex"]) if "hex" in case else case["text"].encode("utf-8")


def read_raw(driver: Path, file: Path) -> tuple[list[int], int, bytes]:
    """(lines of the jobs, error line, error text as bytes) of a file as the plugin reads it, its text not decoded
    (a Latin-1 file's error has its bytes)."""
    out = subprocess.run([str(driver), "read", str(file)], capture_output=True, check=True).stdout
    lines, error = [], (0, b"")
    for line in out.split(b"\n"):
        kind, *rest = line.split(b"\t")
        if kind == b"job":
            lines.append(int(rest[0]))
        elif kind == b"error":
            error = (int(rest[0]), rest[1])
    return lines, *error


@pytest.mark.parametrize("case", SHARED, ids=[case["name"] for case in SHARED])
def test_both_readers_take_the_files_of_the_shared_cases_as_expected(driver, tmp_path, case):
    """tez/sim/testler/rota_satirlari.json (its 16 edge lines first): every file given to both
    readers as the same bytes. Both take it or refuse it as expected, at the same line, with the same text."""
    data, expected = bytes_of(case), case["expected"]
    file = tmp_path / "rota.txt"
    file.write_bytes(data)
    cpp_lines, cpp_line, cpp_error = read_raw(driver, file)
    text, utf8 = rota.decode(data)
    py_jobs, _, py_errors = rota.read(text)
    if expected["ok"]:
        assert (cpp_line, cpp_error) == (0, b"") and py_errors == []
        assert cpp_lines == [job.line for job in py_jobs] == expected["lines"]
        return
    assert cpp_line == py_errors[0].line == expected["line"]
    assert expected["reason"] in py_errors[0].text
    assert expected["reason"] in cpp_error.decode("utf-8", errors="replace")
    if utf8:  # the same text (in a Latin-1 file's, what comes of the file is its bytes in the plugin's)
        assert cpp_error.decode() == f"satır {cpp_line} {py_errors[0].text}"


SAME = [
    "git 1 2 1.6", "git .5 +2 6", "git 1e3 -4 1.", "git 1 2", "git 1 2 0", "git 1 2 -1.6", "git 1 2 3 4", "git a 2 3",
    "git 1 2 nan", "git 1 2 inf", "git 1 2 1e400", "git 1,5 2 3", "git 1 2 3x", "git 1 2 0x10", "git 1 2 1.5e",
    "don 90", "don -90 45", "don", "don 90 0", "don 90 abc", "don 90 120 5", "don 90 +", "bekle 0", "bekle 1.5",
    "bekle -1", "bekle", "bolum a", "bolum", "bolum a b", "zipla 3", "GIT 1 2 3", "git 1 2 3#not", "  \tgit 1 2 3 ",
    "bolum a#not", "# git 1 2", "",
]  # fmt: skip


@pytest.mark.parametrize("line", SAME)
def test_the_plugin_and_sim_rota_take_and_refuse_the_same_lines(driver, tmp_path, line):
    text = f"bolum s\ngit 13 0 1.6\n{line}\nbekle 1\n"
    jobs, sections, error = read_text(driver, tmp_path, text)
    py_jobs, py_sections, py_errors = rota.read(text)
    assert (error[0] == 0) == (py_errors == []), (line, error, py_errors)
    if py_errors:
        assert error[0] == py_errors[0].line == 3
        assert error[1].split(" (beklenen: ")[1] == py_errors[0].text.split(" (beklenen: ")[1]
        return
    assert [int(job[0]) for job in jobs] == [job.line for job in py_jobs]
    assert [job[1] for job in jobs] == [job.job for job in py_jobs]
    assert [job[8] for job in jobs] == [job.section or "" for job in py_jobs]
    for job, py in zip(jobs, py_jobs, strict=True):
        numbers = {"git": [py.x, py.y, py.speed], "don": [py.degrees, py.rate], "bekle": [py.seconds]}[py.job]
        given = {"git": job[2:5], "don": job[5:7], "bekle": job[7:8]}[py.job]
        assert [float(v) for v in given] == pytest.approx(numbers)
    assert [(name, index) for name, index in sections] == [(s["name"], s["job"]) for s in py_sections]
