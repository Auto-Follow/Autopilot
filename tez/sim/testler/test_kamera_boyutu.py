"""The size of the camera of the drone: 1920 x 1080 by default (the real camera: Raspberry Pi Camera Module 3 at
1920 x 1080, 30 FPS, the whole field of view), 2304 x 1296 when the simulation is started with
KAMERA_BOYUTU=2304x1296. The model file, the stand-in camera of the tests, and what the plugin makes of KAMERA_BOYUTU
(plugins/kamera_boyutu/KameraBoyutu.hpp, built here with g++ and tried through a small driver)."""

import math
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import sahte
import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent
MODEL = SIM / "models" / "x500_kamera_35" / "model.sdf"
PLUGIN = SIM / "plugins" / "kamera_boyutu"
HFOV = 1.151917  # [rad] 66 deg, the same at every size: only the number of pixels changes


def model() -> ET.Element:
    """The model file as XML (its experimental:params of the include declare no namespace: read without it)."""
    return ET.fromstring(MODEL.read_text().replace("experimental:", "experimental_"))


def camera() -> ET.Element:
    return model().find("model/link[@name='camera_link']/sensor[@name='imager']")


def test_the_camera_of_the_model_is_1920_x_1080_by_default() -> None:
    sensor = camera()
    assert sensor.findtext("camera/image/width") == "1920"
    assert sensor.findtext("camera/image/height") == "1080"
    assert float(sensor.findtext("camera/horizontal_fov")) == HFOV
    assert sensor.findtext("update_rate") == "30"


def test_the_model_asks_the_plugin_that_reads_kamera_boyutu() -> None:
    plugins = model().findall("model/plugin")
    assert [(p.get("filename"), p.get("name")) for p in plugins] == [("KameraBoyutu", "auto_follow::KameraBoyutu")]
    # kur.sh builds every folder of plugins/ and links its lib<project>.so where Gazebo looks for "KameraBoyutu"
    assert re.search(r"^project\(KameraBoyutu\)$", (PLUGIN / "CMakeLists.txt").read_text(), re.MULTILINE)


def test_the_stand_in_camera_of_the_tests_is_that_of_the_model() -> None:
    width, height = int(camera().findtext("camera/image/width")), int(camera().findtext("camera/image/height"))
    assert (sahte.WIDTH, sahte.HEIGHT) == (width, height)
    # Gazebo's camera_info: a square pixel, fx = fy = (width / 2) / tan(HFOV / 2), the middle at (width / 2, height / 2)
    assert sahte.F == pytest.approx(width / 2 / math.tan(HFOV / 2), abs=1e-3)
    assert (sahte.CX, sahte.CY) == (width / 2, height / 2)
    assert sahte.CAMERA == (width, height, sahte.F, sahte.F, width / 2, height / 2)


# --- What KAMERA_BOYUTU gives (the plugin) -------------------------------------------------------------------------

# The driver: prints the width, the height and the warning of KameraBoyutu.hpp's ChooseSize for its argument (without
# one: KAMERA_BOYUTU not set).
DRIVER = r"""
#include <iostream>
#include "KameraBoyutu.hpp"

int main(int argc, char **argv)
{
	const auto_follow::SizeChoice choice = auto_follow::ChooseSize(argc > 1 ? argv[1] : nullptr);
	std::cout << choice.width << "\n" << choice.height << "\n" << choice.warning << "\n";
	return 0;
}
"""


@pytest.fixture(scope="module")
def driver(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The driver, built once for these tests (as strictly as the compiler allows: a warning fails the build)."""
    compiler = shutil.which("g++")
    if compiler is None:
        pytest.skip("g++ yok: KameraBoyutu.hpp denenemedi (PX4'ü derleyen bilgisayarda vardır)")
    folder = tmp_path_factory.mktemp("kamera_boyutu")
    (folder / "dene.cpp").write_text(DRIVER)
    program = folder / "dene"
    build = [compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", str(PLUGIN), str(folder / "dene.cpp")]
    subprocess.run([*build, "-o", str(program)], check=True, capture_output=True, text=True)
    return program


def choose(driver: Path, *text: str) -> tuple[int, int, str]:
    """(width, height, warning) for KAMERA_BOYUTU = text (no text: not set)."""
    width, height, warning = subprocess.run([str(driver), *text], capture_output=True, text=True).stdout.split("\n")[:3]
    return int(width), int(height), warning


def test_without_kamera_boyutu_the_camera_stays_as_the_model_has_it(driver: Path) -> None:
    assert choose(driver) == (0, 0, "")  # 0: the plugin changes nothing (the model's 1920 x 1080)
    assert choose(driver, "") == (0, 0, "")
    assert choose(driver, "  ") == (0, 0, "")


@pytest.mark.parametrize(
    "text, size",
    [
        ("2304x1296", (2304, 1296)),
        ("2304×1296", (2304, 1296)),  # as the interface writes it
        (" 2304X1296 ", (2304, 1296)),
        ("1920x1080", (1920, 1080)),  # the default, asked for by name
    ],
)
def test_the_two_sizes_of_the_camera(driver: Path, text: str, size: tuple[int, int]) -> None:
    assert choose(driver, text) == (*size, "")


@pytest.mark.parametrize("text", ["1280x720", "2304", "2304x", "x1296", "büyük", "2304x1296x3", "-1920x1080"])
def test_any_other_size_opens_the_default_camera_with_a_warning(driver: Path, text: str) -> None:
    width, height, warning = choose(driver, text)
    assert (width, height) == (0, 0)
    assert warning == (
        f'KAMERA_BOYUTU="{text.strip()}" kullanılamaz: 1920x1080 (varsayılan, gerçek kamera) ya da 2304x1296 yaz. '
        "Kamera varsayılan boyla (1920x1080) açıldı."
    )
