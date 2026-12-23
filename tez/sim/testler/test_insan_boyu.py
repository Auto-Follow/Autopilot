"""The height of the person: what the plugin makes of INSAN_BOYU and how it scales the files of the actor
(plugins/insan_hareket/InsanBoyu.hpp, built here with g++ and tried through a small driver), and how the scripts
learn the height from the plugin (sim_ortak.HeightListener, person_of, seen_by_camera)."""

import math
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

import sim_ortak
from sahte import BODY_AT, CAMERA, CAMERA_AT, TILT, quaternion

PLUGIN = Path(sim_ortak.__file__).resolve().parent / "plugins" / "insan_hareket"
MESHES = Path(sim_ortak.__file__).resolve().parent / "models" / "insan" / "meshes"

# The driver: tries one function of InsanBoyu.hpp, chosen by its first argument, and prints what it gives.
#   choose [<INSAN_BOYU>]          height and warning (without a second argument: INSAN_BOYU not set)
#   scale <scale> <in> <out>       writes the scaled copy of the file <in> to <out>; exit code 1 if it cannot
#   folder <height> <source>...    the name of the folder of the copies
#   metres <height>                the height as it is written for the user
DRIVER = r"""
#include <fstream>
#include <iostream>
#include <iterator>
#include "InsanBoyu.hpp"

int main(int argc, char **argv)
{
	const std::string what = argv[1];

	if (what == "choose") {
		const auto_follow::HeightChoice choice = auto_follow::ChooseHeight(argc > 2 ? argv[2] : nullptr);
		std::cout << choice.height << "\n" << choice.warning << "\n";

	} else if (what == "scale") {
		std::ifstream in(argv[3], std::ios::binary);
		std::string text((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
		if (!auto_follow::ScaleUnit(text, std::stod(argv[2]))) {
			return 1;
		}
		std::ofstream(argv[4], std::ios::binary) << text;

	} else if (what == "folder") {
		const std::vector<std::string> files(argv + 3, argv + argc);
		std::cout << auto_follow::CopyFolderName(std::stod(argv[2]), files) << "\n";

	} else if (what == "metres") {
		std::cout << auto_follow::Metres(std::stod(argv[2])) << "\n";
	}

	return 0;
}
"""


@pytest.fixture(scope="module")
def driver(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The driver, built once for these tests (as strictly as the compiler allows: a warning fails the build)."""
    compiler = shutil.which("g++")
    if compiler is None:
        pytest.skip("g++ yok: InsanBoyu.hpp denenemedi (PX4'ü derleyen bilgisayarda vardır)")
    folder = tmp_path_factory.mktemp("insan_boyu")
    (folder / "dene.cpp").write_text(DRIVER)
    program = folder / "dene"
    build = [compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", str(PLUGIN), str(folder / "dene.cpp")]
    subprocess.run([*build, "-o", str(program)], check=True, capture_output=True, text=True)
    return program


def run(driver: Path, *arguments: str) -> subprocess.CompletedProcess:
    return subprocess.run([str(driver), *arguments], capture_output=True, text=True)


def choose(driver: Path, *text: str) -> tuple[float, str]:
    """(height, warning) for INSAN_BOYU = text (no text: not set)."""
    height, warning = run(driver, "choose", *text).stdout.split("\n")[:2]
    return float(height), warning


# --- What INSAN_BOYU gives (the plugin) ---------------------------------------------------------------------------


def test_without_insan_boyu_the_person_has_the_height_everyone_has(driver: Path) -> None:
    assert choose(driver) == (sim_ortak.PERSON_HEIGHT, "")  # not set
    assert choose(driver, "") == (sim_ortak.PERSON_HEIGHT, "")  # INSAN_BOYU= (set, but to nothing)
    assert choose(driver, "  ") == (sim_ortak.PERSON_HEIGHT, "")


@pytest.mark.parametrize(
    ("text", "height"),
    [
        ("1.85", 1.85),
        ("1,85", 1.85),  # with the decimal comma of Turkish
        (" 1.85 ", 1.85),
        ("1.5", 1.5),  # the two ends of the range are in it
        ("2.00", 2.0),
        ("1.72", 1.72),
        ("1.8546", 1.855),  # rounded to the millimetre
    ],
)
def test_a_height_in_the_range_is_used(driver: Path, text: str, height: float) -> None:
    assert choose(driver, text) == (pytest.approx(height, abs=1e-9), "")


@pytest.mark.parametrize("text", ["1.49", "2.01", "0", "-1.85", "1.499"])
def test_a_height_outside_the_range_gives_the_default_and_says_so(driver: Path, text: str) -> None:
    height, warning = choose(driver, text)
    assert height == sim_ortak.PERSON_HEIGHT
    told = f"INSAN_BOYU={text} geçerli aralığın (1,50 – 2,00 m) dışında. İnsan varsayılan boyla (1,72 m) açıldı."
    assert warning == told


def test_centimetres_are_told_to_be_metres(driver: Path) -> None:
    height, warning = choose(driver, "185")
    assert height == sim_ortak.PERSON_HEIGHT
    assert "dışında: santimetre değil metre yaz (185 değil 1.85)." in warning


@pytest.mark.parametrize("text", ["abc", "1.8x", "1.8.5", "1,8,5", "1.8,5", "nan", "inf", "1e400", "boy"])
def test_what_is_not_a_number_gives_the_default_and_says_so(driver: Path, text: str) -> None:
    height, warning = choose(driver, text)
    assert height == sim_ortak.PERSON_HEIGHT
    assert warning == (
        f'INSAN_BOYU="{text}" bir sayı değil: boyu metre olarak yaz, ör. INSAN_BOYU=1.85. '
        "İnsan varsayılan boyla (1,72 m) açıldı."
    )


@pytest.mark.parametrize(("height", "text"), [(1.85, "1,85"), (1.716, "1,716"), (2.0, "2,00"), (1.5, "1,50")])
def test_heights_are_written_with_a_decimal_comma(driver: Path, height: float, text: str) -> None:
    assert run(driver, "metres", str(height)).stdout == text + "\n"


# --- The scaled copies (the plugin) --------------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["walk.dae", "stand_adjusted.dae", "walk_adjusted.dae", "run_adjusted.dae"])
def test_a_copy_differs_from_its_file_only_in_the_unit(driver: Path, tmp_path: Path, name: str) -> None:
    """The four files of the actor: the scale is the height over that of the files, and nothing else changes."""
    scale = 1.85 / sim_ortak.MESH_HEIGHT
    assert run(driver, "scale", repr(scale), str(MESHES / name), str(tmp_path / name)).returncode == 0
    original, copy = (MESHES / name).read_text(), (tmp_path / name).read_text()
    assert original.count('<unit name="meter" meter="1"/>') == 1
    assert copy == original.replace('<unit name="meter" meter="1"/>', f'<unit name="meter" meter="{scale:.9g}"/>')


def test_a_unit_that_is_not_one_is_multiplied(driver: Path, tmp_path: Path) -> None:
    (tmp_path / "cm.dae").write_text('<asset><unit meter="0.01" name="centimeter"/></asset><x meter="5"/>')
    assert run(driver, "scale", "2", str(tmp_path / "cm.dae"), str(tmp_path / "out.dae")).returncode == 0
    assert (tmp_path / "out.dae").read_text() == '<asset><unit meter="0.02" name="centimeter"/></asset><x meter="5"/>'


@pytest.mark.parametrize(
    "text", ["<asset></asset>", '<unit name="meter"/><x meter="1"/>', '<unit name="meter" meter="abc"/>', ""]
)
def test_a_file_without_a_unit_is_not_copied(driver: Path, tmp_path: Path, text: str) -> None:
    (tmp_path / "in.dae").write_text(text)
    assert run(driver, "scale", "1.1", str(tmp_path / "in.dae"), str(tmp_path / "out.dae")).returncode == 1
    assert not (tmp_path / "out.dae").exists()


def test_each_height_and_each_clone_has_a_folder_of_its_own(driver: Path, tmp_path: Path) -> None:
    def folder(height: str, *sources: str) -> str:
        return run(driver, "folder", height, *sources).stdout.strip()

    names = ("walk.dae", "stand_adjusted.dae", "walk_adjusted.dae", "run_adjusted.dae")
    here = [str(MESHES / name) for name in names]
    # another clone: its files at another path, whatever this clone's folder is called (rv's D6: a path without
    # "/Autopilot" in it made the two the same)
    other_clone = [
        str(tmp_path / "baska_klon" / "tez" / "sim" / "models" / "insan" / "meshes" / name) for name in names
    ]
    name = folder("1.85", *here)
    assert name.startswith("1850_") and len(name) == 5 + 16
    assert folder("1.85", *here) == name  # the same every time
    assert folder("1.86", *here) != name
    assert folder("1.85", *other_clone) != name
    assert folder("1.72", *here).startswith("1720_")


# --- What the scripts learn (sim_ortak) ---------------------------------------------------------------------------


def test_a_person_of_another_height_is_larger_in_every_way() -> None:
    assert sim_ortak.person_of(sim_ortak.MESH_HEIGHT) == (sim_ortak.MESH_HEIGHT, 1.0, 0.25)
    tall = sim_ortak.person_of(2 * sim_ortak.MESH_HEIGHT)
    assert tall == pytest.approx((2 * sim_ortak.MESH_HEIGHT, 2.0, 0.5))
    assert sim_ortak.DEFAULT_PERSON == sim_ortak.person_of(sim_ortak.PERSON_HEIGHT)


def test_the_camera_sees_a_taller_person_taller() -> None:
    """The same feet, three heights: the box reaches higher, the middle is higher, the soles stay where they are."""
    identity = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    w, x, y, z = quaternion(0.0, TILT, 0.0)  # the camera of the drone looks 35 degrees down
    tilt = sim_ortak.rotation_of(SimpleNamespace(w=w, x=x, y=y, z=z))
    links = {
        sim_ortak.BODY: sim_ortak.Link(BODY_AT, identity, (1.0, 0.0, 0.0, 0.0)),
        sim_ortak.CAMERA: sim_ortak.Link(CAMERA_AT, tilt, (w, x, y, z)),
    }
    feet = (13.0, 0.0, 0.0)  # the drone hovers 9 m above the origin
    pictures = {}
    for height in (1.5, 1.72, 2.0):
        person = sim_ortak.person_of(height)
        hip = (feet[0], feet[1], person.hip)
        seen = sim_ortak.seen_by_camera(CAMERA, links, (0.0, 0.0, 9.0), identity, hip, person)
        assert seen["feet"] == pytest.approx(feet)
        assert seen["visible"] == 1.0
        pictures[height] = seen["picture"]
    _, v_short, _, top_short, _, bottom_short = pictures[1.5]
    _, v_tall, _, top_tall, _, bottom_tall = pictures[2.0]
    assert bottom_short == pytest.approx(bottom_tall)  # the soles
    assert top_tall < top_short and v_tall < v_short  # higher in the picture: smaller v
    assert pictures[1.72][3] < top_short


def test_the_height_the_plugin_tells_is_used_and_said() -> None:
    said = []
    height = sim_ortak.HeightListener(said.append)
    height.on_height(SimpleNamespace(data=1.85))
    assert height.person(0.0) == sim_ortak.person_of(1.85)
    assert height.person(10.0) == sim_ortak.person_of(1.85)
    assert said == ["İnsanın boyu 1.85 m (Gazebo'daki insan eklentisinin söylediği)."]  # once


def test_without_a_height_the_scripts_wait_then_take_the_default_and_say_so() -> None:
    said = []
    height = sim_ortak.HeightListener(said.append)
    assert height.person(100.0) is None  # the first question: the waiting begins
    assert height.person(100.0 + sim_ortak.HEIGHT_WAIT - 0.01) is None
    assert said == []
    assert height.person(100.0 + sim_ortak.HEIGHT_WAIT) == sim_ortak.DEFAULT_PERSON
    assert said == [
        "UYARI: Gazebo insanın boyunu söylemedi (/model/insan/boy topic'inden 3 saniyede bir şey gelmedi): insan "
        "eklentisi eski olabilir, tez/sim/kur.sh'ı yeniden çalıştır. Varsayılan boy 1.72 m kullanılıyor."
    ]
    # told later (a plugin that tells it, after a new start of the simulation): it takes over
    height.on_height(SimpleNamespace(data=1.6))
    assert height.person(200.0) == sim_ortak.person_of(1.6)
    assert said[-1] == "İnsanın boyu 1.60 m (Gazebo'daki insan eklentisinin söylediği)."


def test_a_new_height_takes_over() -> None:
    said = []
    height = sim_ortak.HeightListener(said.append)
    height.on_height(SimpleNamespace(data=1.85))
    assert height.person(0.0).height == 1.85
    height.on_height(SimpleNamespace(data=1.716))
    assert height.person(1.0).height == 1.716
    assert said[-1] == "İnsanın boyu 1.716 m (Gazebo'daki insan eklentisinin söylediği)."


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf, 0.0, -1.85])
def test_a_value_that_is_not_a_height_is_left(value: float) -> None:
    height = sim_ortak.HeightListener(lambda text: None)
    height.on_height(SimpleNamespace(data=value))
    assert height.person(0.0) is None
