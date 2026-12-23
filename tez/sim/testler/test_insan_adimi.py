"""How fast the legs of the person step (plugins/insan_hareket/InsanAdim.hpp, built here with g++ and tried through a
small driver). The plugin plays the walk and run animations at this speed over their hip speed: when it is the speed
the person moves at, the foot on the ground stays where it is; faster, it slides back over the ground. The foot
slide was measured in a side camera (Follow: Deneme/ayak_0712): at 0.3 m/s the foot on the ground slid back at
0.3 m/s when the legs stepped at least as at 0.6 m/s."""

import shutil
import subprocess
from pathlib import Path

import pytest

import sim_ortak

PLUGIN = Path(sim_ortak.__file__).resolve().parent / "plugins" / "insan_hareket"

# The driver: LegSpeed of InsanAdim.hpp for each line "<speed> <turn rate> <turning on the spot 0|1> <stopping 0|1>"
# on its input, one number per line; "min" prints kMinLegSpeed.
DRIVER = r"""
#include <iomanip>
#include <iostream>
#include "InsanAdim.hpp"

int main(int argc, char **)
{
	std::cout << std::setprecision(12);
	if (argc > 1) {
		std::cout << auto_follow::kMinLegSpeed << "\n";
		return 0;
	}
	double speed, turn_rate;
	int on_spot, stopping;
	while (std::cin >> speed >> turn_rate >> on_spot >> stopping) {
		std::cout << auto_follow::LegSpeed(speed, turn_rate, on_spot != 0, stopping != 0) << "\n";
	}
	return 0;
}
"""


@pytest.fixture(scope="module")
def driver(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """The driver, built once for these tests (as strictly as the compiler allows: a warning fails the build)."""
    compiler = shutil.which("g++")
    if compiler is None:
        pytest.skip("g++ yok: InsanAdim.hpp denenemedi (PX4'ü derleyen bilgisayarda vardır)")
    folder = tmp_path_factory.mktemp("insan_adimi")
    (folder / "dene.cpp").write_text(DRIVER)
    program = folder / "dene"
    build = [compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", str(PLUGIN), str(folder / "dene.cpp")]
    subprocess.run([*build, "-o", str(program)], check=True, capture_output=True, text=True)
    return program


def legs(driver: Path, speed: float, turn_rate: float = 0.0, on_spot: bool = False, stopping: bool = False) -> float:
    line = f"{speed} {turn_rate} {int(on_spot)} {int(stopping)}\n"
    return float(subprocess.run([str(driver)], input=line, capture_output=True, text=True, check=True).stdout)


@pytest.fixture(scope="module")
def least(driver: Path) -> float:
    return float(subprocess.run([str(driver), "min"], capture_output=True, text=True, check=True).stdout)


@pytest.mark.parametrize("speed", [0.3, 0.45, 0.6, 1.4, 1.9, 2.5, 6.0])
def test_walking_or_running_straight_the_legs_go_with_the_way_covered(driver: Path, speed: float) -> None:
    """The speeds of the interface (0.3 to 6 m/s): the foot on the ground does not slide, the slow ones included."""
    assert legs(driver, speed) == pytest.approx(speed)


def test_a_walk_slows_down_and_speeds_up_without_the_foot_sliding(driver: Path) -> None:
    """Not stopping: the legs keep to the way covered all the way, also while the person sets off from standing."""
    for speed in (0.02, 0.1, 0.25, 0.5):
        assert legs(driver, speed) == pytest.approx(speed)


def test_gentle_steering_on_a_slow_walk_does_not_speed_the_legs_up(driver: Path) -> None:
    """Keeping to a route or a direction turns a little all the time: the steps stay those of the walk."""
    for turn_rate in (0.05, -0.1):
        assert legs(driver, 0.3, turn_rate) == pytest.approx(0.3, abs=0.07)


def test_turning_on_the_spot_the_legs_step(driver: Path, least: float) -> None:
    assert least == pytest.approx(0.6)
    for speed in (0.0, 0.2):
        for turn_rate in (0.5, -2.1, 4.2):
            assert legs(driver, speed, turn_rate, on_spot=True) == pytest.approx(least)


def test_a_slow_person_turning_sharply_steps_as_on_the_spot(driver: Path, least: float) -> None:
    """Slowed down by a sharp turn (a direction far off): the person steps round, they do not swivel on a foot."""
    assert legs(driver, 0.1, 2.1) == pytest.approx(least)
    assert legs(driver, 0.1, -1.0) == pytest.approx(least)


def test_the_last_step_of_a_stop_is_finished(driver: Path, least: float) -> None:
    """Braking to stand where the feet pass each other: the legs finish the step at the least pace, so that the person
    does not take long to stand."""
    for speed in (0.0, 0.05, 0.4):
        assert legs(driver, speed, stopping=True) == pytest.approx(least)
    assert legs(driver, 1.2, stopping=True) == pytest.approx(1.2)
