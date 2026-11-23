"""The short commands of tez/sim/komutlar (sim-ac, sim-kalk, sim-rota ...) and the part of kur.sh that links them
into ~/.local/bin.

The commands run as programs, against stand-ins: a copy of a command (or of kur.sh) in a small made-up repository
(its own worlds, route files and PX4 build), and small programs in place of make, gz, px4-commander, python3 and
cmake that write down how they were called. Nothing of the simulation, of PX4 or of the real repository is started
or changed. HOME is a temporary folder in every run, so the real ~/.local/bin is never written into.

sim-baslat and sim-kapat run against a tmux server of each test's own, whose socket is in a new folder
(TMUX_TMPDIR): the user's tmux sessions are never seen or touched. Without tmux those tests are skipped.
"""

import os
import re
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from pathlib import Path

import pytest

import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent
COMMANDS = SIM / "komutlar"
NAMES = sorted(path.name for path in COMMANDS.iterdir())
# The commands with a help of their own; the others pass --help on to their Python script
OWN_HELP = ["sim-ac", "sim-baslat", "sim-kalk", "sim-kapat", "sim-kur", "sim-rota", "sim-test"]
WITHOUT_REPO = ["sim-kapat"]  # works on the tmux session only, with no file of the repository
Result = subprocess.CompletedProcess[str]
PYTHON_SCRIPTS = {"sim-kayit": "gercek_degerler.py", "sim-konum": "konum_paylas.py", "sim-yon": "yon_paylas.py"}


def run(
    command: Path,
    *args: str,
    home: Path,
    stubs: Path | None = None,
    path: Sequence[Path] = (),
    env: Mapping[str, str] | None = None,
    system_programs: bool = True,
) -> Result:
    """Runs a command with HOME in a temporary folder and on the PATH only the stand-ins and the system's programs.
    stubs: the folder of the stand-ins, found before the system's programs; path: more folders after it; env: more
    environment variables; system_programs: False leaves /usr/bin and /bin out of the PATH."""
    assert home.resolve() != Path.home().resolve() and Path.home().resolve() not in home.resolve().parents
    home.mkdir(parents=True, exist_ok=True)
    system = [Path("/usr/bin"), Path("/bin")] if system_programs else []
    folders = [*([stubs] if stubs else []), *path, *system]
    return subprocess.run(
        [str(command), *args],
        env={"HOME": str(home), "PATH": ":".join(str(folder) for folder in folders), **(env or {})},
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )


def stub(path: Path, body: str) -> Path:
    """A small program at path: a shell script with this body."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"#!/bin/sh\n{body}\n")
    path.chmod(0o755)
    return path


def recorder(path: Path, log: Path, exit_code: int = 0, says: str = "") -> Path:
    """A program that writes its folder, its own path and its arguments into log, one per line, prints the line
    says (if given) and ends with exit_code."""
    say = f"echo '{says}'\n" if says else ""
    return stub(path, f'{say}printf \'%s\\n\' "$PWD" "$0" "$@" > \'{log}\'\nexit {exit_code}')


def calls(log: Path) -> list[str]:
    """How a recorder was called: folder, path, arguments ([] if it was not called)."""
    return log.read_text().splitlines() if log.exists() else []


def made_up_repo(root: Path, *commands: str) -> Path:
    """A repository with copies of these commands in tez/sim/komutlar and nothing else."""
    (root / "tez" / "sim" / "komutlar").mkdir(parents=True)
    for name in commands:
        shutil.copy2(COMMANDS / name, root / "tez" / "sim" / "komutlar" / name)
    return root


def command_of(repo: Path, name: str) -> Path:
    return repo / "tez" / "sim" / "komutlar" / name


# --- All commands ---------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("name", NAMES)
def test_every_command_is_a_small_bash_script_that_says_what_it_does(name):
    path = COMMANDS / name
    lines = path.read_text().splitlines()
    assert os.access(path, os.X_OK)
    assert lines[0] == "#!/usr/bin/env bash"
    assert "set -e" in lines
    assert re.match(rf"# {name}[ :]", lines[1])  # one Turkish line: how it is called and what it does
    if name not in WITHOUT_REPO:
        assert 'REPO="$(readlink -f "$(dirname "$(readlink -f "$0")")/../../..")"' in lines


@pytest.mark.parametrize("name", OWN_HELP)
@pytest.mark.parametrize("option", ["-h", "--help"])
def test_the_commands_with_their_own_help_answer_in_turkish(name, option, tmp_path):
    result = run(COMMANDS / name, option, home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 0
    assert result.stdout.startswith(f"Kullanım: {name}")
    assert result.stderr == ""


def test_the_commands_find_the_repository_through_their_links(tmp_path):
    """kur.sh links them into ~/.local/bin; run from there they still use the files of the repository."""
    bin_folder = tmp_path / "home" / ".local" / "bin"
    bin_folder.mkdir(parents=True)
    for name in ("sim-ac", "sim-rota"):
        (bin_folder / name).symlink_to(COMMANDS / name)
    worlds = " ".join(sorted(path.stem for path in (SIM / "worlds").glob("*.sdf")))
    assert f"Var olan dünyalar: {worlds}\n" in run(bin_folder / "sim-ac", "--help", home=tmp_path / "home").stdout
    assert "  takip_testi: yerinde duz " in run(bin_folder / "sim-rota", "--help", home=tmp_path / "home").stdout


# --- sim-ac ---------------------------------------------------------------------------------------------------------


def test_sim_ac_stops_on_a_world_that_does_not_exist(tmp_path):
    recorder(tmp_path / "bin" / "make", tmp_path / "make.log")
    result = run(COMMANDS / "sim-ac", "yok_boyle_dunya", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    worlds = " ".join(sorted(path.stem for path in (SIM / "worlds").glob("*.sdf")))
    assert result.stdout.startswith('HATA: "yok_boyle_dunya" adında bir dünya yok')
    assert f"Var olan dünyalar: {worlds}\n" in result.stdout
    assert calls(tmp_path / "make.log") == []


@pytest.fixture
def repo_with_worlds(tmp_path: Path) -> Path:
    """Two worlds; only duz_alan is linked into PX4's folder (as kur.sh does)."""
    repo = made_up_repo(tmp_path / "repo", "sim-ac")
    (repo / "tez" / "sim" / "worlds").mkdir()
    (repo / "Tools" / "simulation" / "gz" / "worlds").mkdir(parents=True)
    for world in ("duz_alan", "orman"):
        (repo / "tez" / "sim" / "worlds" / f"{world}.sdf").write_text("<sdf/>")
    (repo / "Tools" / "simulation" / "gz" / "worlds" / "duz_alan.sdf").symlink_to(
        repo / "tez" / "sim" / "worlds" / "duz_alan.sdf"
    )
    recorder(tmp_path / "bin" / "make", tmp_path / "make.log")
    return repo


def test_sim_ac_lists_the_worlds_of_tez_sim(repo_with_worlds, tmp_path):
    result = run(command_of(repo_with_worlds, "sim-ac"), "dag", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert "Var olan dünyalar: duz_alan orman\n" in result.stdout


def test_sim_ac_asks_for_kur_sh_when_a_world_is_not_linked_yet(repo_with_worlds, tmp_path):
    result = run(command_of(repo_with_worlds, "sim-ac"), "orman", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert "orman dünyası PX4'e henüz tanıtılmamış" in result.stdout
    assert f"  bash {repo_with_worlds}/tez/sim/kur.sh\n" in result.stdout
    assert calls(tmp_path / "make.log") == []


def test_sim_ac_runs_the_make_target_of_px4_in_the_root_of_the_repository(repo_with_worlds, tmp_path):
    sim_ac = command_of(repo_with_worlds, "sim-ac")
    assert run(sim_ac, home=tmp_path / "home", stubs=tmp_path / "bin").returncode == 0
    folder, _, *args = calls(tmp_path / "make.log")
    assert folder == str(repo_with_worlds)
    assert args == ["px4_sitl", "gz_x500_kamera_35_duz_alan"]
    # the drone of the make target is the model of the airframe, and the default world the one of sim_ortak.py
    airframe = (SIM / "airframes" / "22001_gz_x500_kamera_35").read_text()
    assert "PX4_SIM_MODEL=${PX4_SIM_MODEL:=x500_kamera_35}" in airframe
    assert 'WORLD="${1:-' + sim_ortak.WORLD + '}"' in (COMMANDS / "sim-ac").read_text()
    # more words go to make as they are
    assert run(sim_ac, "duz_alan", "HEADLESS=1", home=tmp_path / "home", stubs=tmp_path / "bin").returncode == 0
    assert calls(tmp_path / "make.log")[2:] == ["px4_sitl", "gz_x500_kamera_35_duz_alan", "HEADLESS=1"]


# --- sim-kalk -------------------------------------------------------------------------------------------------------


@pytest.fixture
def repo_for_takeoff(tmp_path: Path) -> Path:
    return made_up_repo(tmp_path / "repo", "sim-kalk")


def commander(repo: Path, log: Path, exit_code: int = 0, says: str = "") -> Path:
    """PX4's client program (build/px4_sitl_default/bin/px4-commander), as a recorder."""
    return recorder(repo / "build" / "px4_sitl_default" / "bin" / "px4-commander", log, exit_code, says)


def test_sim_kalk_says_what_to_do_when_px4_is_not_built(repo_for_takeoff, tmp_path):
    result = run(command_of(repo_for_takeoff, "sim-kalk"), home=tmp_path / "home")
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: PX4 derlenmemiş")
    assert "sim-ac" in result.stdout


def test_sim_kalk_sends_takeoff_and_reminds_of_qgroundcontrol(repo_for_takeoff, tmp_path):
    log = tmp_path / "commander.log"
    commander(repo_for_takeoff, log)
    result = run(command_of(repo_for_takeoff, "sim-kalk"), home=tmp_path / "home")
    assert result.returncode == 0
    assert calls(log)[2:] == ["takeoff"]
    assert "Preflight Fail: No connection to the GCS" in result.stdout
    # PX4's client reads --instance N only before the command
    assert run(command_of(repo_for_takeoff, "sim-kalk"), "--instance", "1", home=tmp_path / "home").returncode == 0
    assert calls(log)[2:] == ["--instance", "1", "takeoff"]


def test_sim_kalk_shows_what_px4_said_when_it_was_not_reached(repo_for_takeoff, tmp_path):
    # PX4's client, when no PX4 runs: this line and the exit code of PX4_ERROR (-1)
    commander(repo_for_takeoff, tmp_path / "commander.log", 255, "ERROR [px4] PX4 server not running")
    result = run(command_of(repo_for_takeoff, "sim-kalk"), home=tmp_path / "home")
    assert result.returncode == 1
    assert "ERROR [px4] PX4 server not running\n" in result.stdout
    assert "HATA: komut PX4'e ulaşmadı" in result.stdout


def test_sim_kalk_names_the_take_off_height_of_the_airframe():
    airframe = (SIM / "airframes" / "22001_gz_x500_kamera_35").read_text()
    height = re.search(r"^param set-default MIS_TAKEOFF_ALT (\S+)", airframe, re.MULTILINE).group(1)
    text = (COMMANDS / "sim-kalk").read_text()
    assert f"MIS_TAKEOFF_ALT {height} m" in text
    assert set(re.findall(r"(?<!~)\b(\d+) m'ye", text)) == {height}  # all but QGroundControl's "~3 m"


# --- sim-rota -------------------------------------------------------------------------------------------------------


@pytest.fixture
def repo_with_routes(tmp_path: Path) -> Path:
    """Two route files; the plugin reads only the word after "bolum" at the start of a line, before any "#"."""
    repo = made_up_repo(tmp_path / "repo", "sim-rota")
    routes = repo / "tez" / "sim" / "models" / "insan" / "rotalar"
    routes.mkdir(parents=True)
    (routes / "kare.txt").write_text(
        "# bolum not_bir_not\n"
        "bolum ilk\n"
        "git 1 2 1.6   # bolum degil\n"
        "   bolum\tikinci   # girintili, notlu\n"
        "bolumler 3\n"
        "#bolum gizli\n"
        "bolum ucuncu#bitisik not\n"
        "bekle 1\n"
    )
    (routes / "tek.txt").write_text("git 1 1 1\nbolum son\n")
    return repo


def gz(stubs: Path, log: Path, topics: list[str]) -> None:
    """Gazebo's gz: "gz topic -l" lists these topics, anything else is written down."""
    listing = "\\n".join(topics)
    stub(stubs / "gz", f"if [ \"$2\" = -l ]; then printf '{listing}\\n'; exit 0; fi\nprintf '%s\\n' \"$@\" > '{log}'")


def test_sim_rota_reads_the_sections_as_the_plugin_reads_them(repo_with_routes, tmp_path):
    result = run(command_of(repo_with_routes, "sim-rota"), "--help", home=tmp_path / "home")
    assert result.stdout.endswith("Rotalar ve bölümleri:\n  kare: ilk ikinci ucuncu\n  tek: son\n")


def test_sim_rota_lists_the_sections_of_the_real_route_files(tmp_path):
    expected = []
    for route in sorted((SIM / "models" / "insan" / "rotalar").glob("*.txt")):
        words = [line.split("#", 1)[0].split() for line in route.read_text().splitlines()]
        sections = [w[1] for w in words if len(w) == 2 and w[0] == "bolum"]
        assert sections, route.name
        expected.append(f"  {route.stem}: {' '.join(sections)}")
    result = run(COMMANDS / "sim-rota", "--help", home=tmp_path / "home")
    assert result.stdout.endswith("Rotalar ve bölümleri:\n" + "\n".join(expected) + "\n")


@pytest.mark.parametrize(
    ("args", "error"),
    [
        ([], "HATA: rota adı verilmedi."),
        (["yok"], 'HATA: "yok" adında bir rota yok.'),
        (["kare", "ilk", "fazla"], "HATA: en çok iki şey verilir: rota ve bölüm."),
    ],
)
def test_sim_rota_lists_the_routes_when_the_route_is_wrong(repo_with_routes, tmp_path, args, error):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/model/insan/rota"])
    result = run(command_of(repo_with_routes, "sim-rota"), *args, home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout.startswith(error + "\n")
    assert result.stdout.endswith("Rotalar ve bölümleri:\n  kare: ilk ikinci ucuncu\n  tek: son\n")
    assert calls(tmp_path / "gz.log") == []


@pytest.mark.parametrize("section", ["yok", "il", "gizli", "not_bir_not"])
def test_sim_rota_names_the_sections_when_the_section_is_wrong(repo_with_routes, tmp_path, section):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/model/insan/rota"])
    sim_rota = command_of(repo_with_routes, "sim-rota")
    result = run(sim_rota, "kare", section, home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout == f'HATA: kare rotasında "{section}" adında bir bölüm yok.\nBölümleri: ilk ikinci ucuncu\n'
    assert calls(tmp_path / "gz.log") == []


def test_sim_rota_stops_when_no_simulation_runs(repo_with_routes, tmp_path):
    """gz topic -p ends with 0 also when nobody listens: the plugin's topic has to be there first."""
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/clock", "/model/insan/bolum"])
    result = run(command_of(repo_with_routes, "sim-rota"), "kare", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: sim açık değil (/model/insan/rota topic'i yok).")
    assert calls(tmp_path / "gz.log") == []


@pytest.mark.parametrize(
    ("args", "data"), [(["kare"], "kare"), (["kare", "ikinci"], "kare ikinci"), (["tek.txt", "son"], "tek son")]
)
def test_sim_rota_sends_the_route_to_the_plugin(repo_with_routes, tmp_path, args, data):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/clock", "/model/insan/rota", "/model/insan/rota_2"])
    result = run(command_of(repo_with_routes, "sim-rota"), *args, home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 0
    sent = ["topic", "-t", "/model/insan/rota", "-m", "gz.msgs.StringMsg", "-p", f'data: "{data}"']
    assert calls(tmp_path / "gz.log") == sent
    assert result.stdout.startswith(f"Gönderildi: {args[0].removesuffix('.txt')}")


def test_sim_rota_uses_the_topic_of_the_plugin():
    topic = re.search(r"^TOPIC=(\S+)", (COMMANDS / "sim-rota").read_text(), re.MULTILINE).group(1)
    assert topic == sim_ortak.person_topic("rota")


# --- The Python scripts ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("name", "script"), sorted(PYTHON_SCRIPTS.items()))
def test_the_python_commands_pass_everything_to_their_script(name, script, tmp_path):
    bin_folder = tmp_path / "home" / ".local" / "bin"
    bin_folder.mkdir(parents=True)
    (bin_folder / name).symlink_to(COMMANDS / name)
    python3 = recorder(tmp_path / "bin" / "python3", tmp_path / "python.log")
    result = run(bin_folder / name, "--help", "a b", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 0
    assert calls(tmp_path / "python.log")[1:] == [str(python3), str(SIM / script), "--help", "a b"]


def python_with_opencv(path: Path, log: Path, has_opencv: bool) -> Path:
    """A Python that answers "import cv2" (python -c ...) and writes down any other call."""
    return stub(
        path, f'if [ "$1" = -c ]; then exit {0 if has_opencv else 1}; fi\nprintf \'%s\\n\' "$0" "$@" > \'{log}\''
    )


def venv_python(home: Path) -> Path:
    return home / "Desktop" / "Projects" / "Auto-Follow" / ".venv-tez" / "bin" / "python"


def test_sim_kare_uses_the_python_of_venv_tez(tmp_path):
    home = tmp_path / "home"
    python = python_with_opencv(venv_python(home), tmp_path / "python.log", True)
    python_with_opencv(tmp_path / "bin" / "python3", tmp_path / "python3.log", True)
    result = run(COMMANDS / "sim-kare", "--klasor", "x", home=home, stubs=tmp_path / "bin")
    assert result.returncode == 0
    assert calls(tmp_path / "python.log") == [str(python), str(SIM / "kamera_karesi.py"), "--klasor", "x"]
    assert calls(tmp_path / "python3.log") == []


def test_sim_kare_uses_python3_if_venv_tez_has_no_opencv(tmp_path):
    home = tmp_path / "home"
    python_with_opencv(venv_python(home), tmp_path / "python.log", False)
    python3 = python_with_opencv(tmp_path / "bin" / "python3", tmp_path / "python3.log", True)
    assert run(COMMANDS / "sim-kare", home=home, stubs=tmp_path / "bin").returncode == 0
    assert calls(tmp_path / "python3.log") == [str(python3), str(SIM / "kamera_karesi.py")]


def test_sim_kare_says_how_to_make_venv_tez_when_there_is_no_opencv(tmp_path):
    python_with_opencv(tmp_path / "bin" / "python3", tmp_path / "python3.log", False)
    result = run(COMMANDS / "sim-kare", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: OpenCV bulunamadı")
    assert f"python3 -m venv --system-site-packages {venv_python(tmp_path / 'home').parent.parent}\n" in result.stdout
    assert calls(tmp_path / "python3.log") == []


def test_sim_kare_and_the_test_script_look_for_the_same_python_environment():
    venv = re.compile(r'^VENV="(.+)"$', re.MULTILINE)
    calistir = (SIM / "testler" / "calistir.sh").read_text()
    assert venv.findall((COMMANDS / "sim-kare").read_text()) == venv.findall(calistir) != []


# --- sim-test -------------------------------------------------------------------------------------------------------


def test_sim_test_passes_its_arguments_to_the_test_script(tmp_path):
    repo = made_up_repo(tmp_path / "repo", "sim-test")
    recorder(repo / "tez" / "sim" / "testler" / "calistir.sh", tmp_path / "calistir.log")
    assert run(command_of(repo, "sim-test"), "-k", "rota", home=tmp_path / "home").returncode == 0
    assert calls(tmp_path / "calistir.log")[2:] == ["-k", "rota"]
    assert run(command_of(repo, "sim-test"), "--help", home=tmp_path / "home").returncode == 0
    assert calls(tmp_path / "calistir.log")[2:] == ["-k", "rota"]  # the help is its own, the tests do not run


# --- sim-kur --------------------------------------------------------------------------------------------------------


def test_sim_kur_runs_kur_sh_of_its_repository(tmp_path):
    repo = made_up_repo(tmp_path / "repo", "sim-kur")
    kur_sh = recorder(repo / "tez" / "sim" / "kur.sh", tmp_path / "kur.log")
    bin_folder = tmp_path / "home" / ".local" / "bin"
    bin_folder.mkdir(parents=True)
    (bin_folder / "sim-kur").symlink_to(command_of(repo, "sim-kur"))
    assert run(bin_folder / "sim-kur", "a b", home=tmp_path / "home").returncode == 0
    assert calls(tmp_path / "kur.log")[1:] == [str(kur_sh.resolve()), "a b"]
    # its help tells how the first set-up goes, when sim-kur is not there yet; kur.sh does not run
    (tmp_path / "kur.log").unlink()
    result = run(bin_folder / "sim-kur", "--help", home=tmp_path / "home")
    assert f"\n  bash {repo.resolve()}/tez/sim/kur.sh\n" in result.stdout
    assert calls(tmp_path / "kur.log") == []


# --- kur.sh ---------------------------------------------------------------------------------------------------------


@pytest.fixture
def repo_to_set_up(tmp_path: Path) -> Path:
    """A git repository with kur.sh, the short commands and the folders kur.sh links into, but no world, model,
    airframe or plugin of its own, and a PX4 build that is only its CMakeCache.txt. cmake is a stand-in."""
    repo = made_up_repo(tmp_path / "repo", *NAMES)
    shutil.copy2(SIM / "kur.sh", repo / "tez" / "sim" / "kur.sh")
    subprocess.run(["git", "init", "-q", str(repo)], check=True, env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"})
    for folder in (
        "Tools/simulation/gz/worlds",
        "Tools/simulation/gz/models",
        "ROMFS/px4fmu_common/init.d-posix/airframes",
        "build/px4_sitl_default/etc/init.d-posix/airframes",
    ):
        (repo / folder).mkdir(parents=True)
    (repo / "build" / "px4_sitl_default" / "CMakeCache.txt").write_text("")
    stub(tmp_path / "bin" / "cmake", "exit 0")
    return repo


def set_up(repo: Path, tmp_path: Path, on_path: bool = True) -> Result:
    """Runs kur.sh of the repository; on_path: ~/.local/bin of the temporary HOME is on the PATH, as Ubuntu's
    ~/.profile puts it there."""
    local_bin = [tmp_path / "home" / ".local" / "bin"] if on_path else []
    return run(repo / "tez" / "sim" / "kur.sh", home=tmp_path / "home", stubs=tmp_path / "bin", path=local_bin)


def links(folder: Path) -> dict[str, str]:
    """What each entry of folder shows: the target of a link, or "file: <its text>"."""
    return {
        path.name: os.readlink(path) if path.is_symlink() else f"file: {path.read_text()}"
        for path in sorted(folder.iterdir())
    }


def test_kur_sh_links_the_short_commands_into_local_bin(repo_to_set_up, tmp_path):
    result = set_up(repo_to_set_up, tmp_path, on_path=False)
    assert result.returncode == 0, result.stdout + result.stderr
    bin_folder = tmp_path / "home" / ".local" / "bin"
    assert links(bin_folder) == {name: str(command_of(repo_to_set_up, name)) for name in NAMES}
    assert f"kısa komutlar (her klasörden; ne yaptığı: <komut> --help): {' '.join(NAMES)}\n" in result.stdout
    assert f"NOT: {bin_folder} PATH'te değil: kısa komutlar için oturumu kapatıp açın" in result.stdout
    assert result.stdout.endswith("bitti\n")


def test_kur_sh_run_again_changes_nothing(repo_to_set_up, tmp_path):
    first = set_up(repo_to_set_up, tmp_path)
    before = links(tmp_path / "home" / ".local" / "bin")
    second = set_up(repo_to_set_up, tmp_path)
    assert second.returncode == 0
    assert links(tmp_path / "home" / ".local" / "bin") == before
    assert second.stdout == first.stdout
    assert "ATLANDI" not in second.stdout and "silindi" not in second.stdout and "NOT:" not in second.stdout


def test_kur_sh_leaves_a_file_or_a_link_of_the_same_name_alone(repo_to_set_up, tmp_path):
    bin_folder = tmp_path / "home" / ".local" / "bin"
    bin_folder.mkdir(parents=True)
    other = tmp_path / "other_clone" / "tez" / "sim" / "komutlar" / "sim-kalk"
    stub(other, "echo other")
    (bin_folder / "sim-kalk").symlink_to(other)  # another clone of the repository
    (bin_folder / "sim-test").write_text("a program of the user\n")
    (bin_folder / "sim-ac").symlink_to("/nowhere/a/tool/of/the/user")  # broken, but not a short command
    before = links(bin_folder)
    result = set_up(repo_to_set_up, tmp_path)
    assert result.returncode == 0
    after = links(bin_folder)
    assert {name: after[name] for name in before} == before
    assert f"ATLANDI sim-kalk: {bin_folder}/sim-kalk başka bir yeri gösteriyor ({other}); dokunulmadı." in result.stdout
    assert f"(rm {bin_folder}/sim-kalk)" in result.stdout
    assert f"ATLANDI sim-test: {bin_folder}'de bu adla bir dosya var; dokunulmadı" in result.stdout
    assert "ATLANDI sim-ac: " in result.stdout
    installed = [name for name in NAMES if name not in before]
    assert f"--help): {' '.join(installed)}\n" in result.stdout
    assert all(after[name] == str(command_of(repo_to_set_up, name)) for name in installed)


def test_kur_sh_removes_broken_links_of_short_commands_only(repo_to_set_up, tmp_path):
    bin_folder = tmp_path / "home" / ".local" / "bin"
    bin_folder.mkdir(parents=True)
    (bin_folder / "sim-eski").symlink_to(command_of(repo_to_set_up, "sim-eski"))  # a command that was removed
    (bin_folder / "sim-yon").symlink_to("/old/place/Autopilot/tez/sim/komutlar/sim-yon")  # a clone that was moved
    (bin_folder / "my-tool").symlink_to("/nowhere/my-tool")  # broken, but the user's
    (bin_folder / "my-other-tool").symlink_to(stub(tmp_path / "my-other-tool", "exit 0"))
    result = set_up(repo_to_set_up, tmp_path)
    assert result.returncode == 0
    after = links(bin_folder)
    assert "sim-eski" not in after
    assert after["sim-yon"] == str(command_of(repo_to_set_up, "sim-yon"))
    assert after["my-tool"] == "/nowhere/my-tool"
    assert after["my-other-tool"] == str(tmp_path / "my-other-tool")
    assert "kısa komut silindi: sim-eski (gösterdiği dosya artık yok)\n" in result.stdout
    assert "kısa komut silindi: sim-yon (gösterdiği dosya artık yok)\n" in result.stdout
    assert "my-tool" not in result.stdout


def test_kur_sh_without_a_px4_build_does_nothing(repo_to_set_up, tmp_path):
    (repo_to_set_up / "build" / "px4_sitl_default" / "CMakeCache.txt").unlink()
    result = set_up(repo_to_set_up, tmp_path)
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: PX4 henüz derlenmemiş")
    assert list((tmp_path / "home").iterdir()) == []


# --- sim-baslat, sim-kapat (tmux) -----------------------------------------------------------------------------------

TMUX = shutil.which("tmux")
needs_tmux = pytest.mark.skipif(TMUX is None, reason="tmux kurulu değil (sudo apt install tmux)")
PANE_PROGRAMS = ["sim-ac", "sim-yon", "sim-konum"]  # the programs sim-baslat starts, each in a pane of its own
NOT_A_TERMINAL = "Burası bir terminal değil: sim arka planda açık. Görmek için bir terminalde: sim-baslat\n"
NO_SIM = "Açık bir sim penceresi yok (sim-baslat açar).\n"


@pytest.fixture
def tmux_env() -> Iterator[dict[str, str]]:
    """The environment of a tmux server of the test's own: its socket in a new folder (TMUX_TMPDIR), never in the
    folder of the user's tmux sessions. The folder is right in /tmp: the path of a socket has to be short (at most
    107 bytes), and pytest's folders are too deep. LANG: tmux keeps the titles (YÖN) only from a UTF-8 client, as
    the user's terminal is. The server is stopped and its folder removed at the end."""
    folder = tempfile.mkdtemp(prefix="sim-tmux-", dir="/tmp")
    env = {"TMUX_TMPDIR": folder, "LANG": "C.UTF-8"}
    yield env
    tmux(env, "kill-server", check=False)
    shutil.rmtree(folder)


def tmux(env: Mapping[str, str], *args: str, check: bool = True) -> str:
    """Runs tmux against the server of env; -f /dev/null: a server started here reads no configuration file."""
    assert TMUX is not None
    result = subprocess.run(
        [TMUX, "-f", "/dev/null", *args],
        env={"PATH": "/usr/bin:/bin", **env},
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=10,
    )
    assert result.returncode == 0 or not check, result.stderr
    return result.stdout


def wait_for(condition: Callable[[], bool], seconds: float = 10) -> None:
    """Waits until condition is true: the programs in the panes start a moment after the command ends."""
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "beklenen olmadı"
        time.sleep(0.05)


def fake_program(path: Path, log: Path, ends_on_ctrl_c: bool = True) -> Path:
    """In place of sim-ac, sim-yon or sim-konum: writes its arguments (one line) into log and a line on the screen,
    then runs until Ctrl+C. Then it writes "Ctrl+C" into log, takes 0.3 s for its summary ("özet" into log), and ends
    by the signal, as make does: the hardest case for the pane, whose shell has to stay. ends_on_ctrl_c=False: it
    writes "Ctrl+C" and goes on."""
    end = f"; sleep 0.3; echo özet >> '{log}'; trap - INT; kill -INT $$" if ends_on_ctrl_c else ""
    return stub(
        path,
        f"trap \"echo Ctrl+C >> '{log}'{end}\" INT\n"
        f"echo \"$*\" >> '{log}'\n"
        f"echo 'sahte {path.name} çalışıyor'\n"
        "while :; do sleep 0.1; done",
    )


@pytest.fixture
def repo_to_start(tmp_path: Path) -> Path:
    """sim-baslat and sim-kapat, with fake programs (fake_program) in place of sim-ac, sim-yon and sim-konum; each
    writes into <name>.log in tmp_path."""
    repo = made_up_repo(tmp_path / "repo", "sim-baslat", "sim-kapat")
    for name in PANE_PROGRAMS:
        fake_program(command_of(repo, name), tmp_path / f"{name}.log")
    return repo


def start(repo: Path, env: Mapping[str, str], tmp_path: Path, *args: str) -> Result:
    """Runs sim-baslat of repo, not in a terminal (the session stays without one), and waits for its programs."""
    result = run(command_of(repo, "sim-baslat"), *args, home=tmp_path / "home", env=env)
    assert result.returncode == 0, result.stdout + result.stderr
    wait_for(lambda: all(calls(tmp_path / f"{name}.log") for name in PANE_PROGRAMS))
    return result


def panes(env: Mapping[str, str]) -> dict[str, dict[str, str]]:
    """The panes of the session sim by title, in tmux's order: their id, place and size (in characters), and which
    one is active."""
    fields = ["pane_title", "pane_id", "pane_left", "pane_top", "pane_width", "pane_height", "pane_active"]
    lines = tmux(env, "list-panes", "-s", "-t", "=sim:", "-F", "\t".join(f"#{{{field}}}" for field in fields))
    return {line.split("\t")[0]: dict(zip(fields, line.split("\t"), strict=True)) for line in lines.splitlines()}


def screen(env: Mapping[str, str], pane: str) -> list[str]:
    """The lines a pane has shown, also those that went up out of it (-S -), without the empty ones."""
    return [line for line in tmux(env, "capture-pane", "-p", "-S", "-", "-t", pane).splitlines() if line.strip()]


def sessions(env: Mapping[str, str]) -> list[str]:
    return tmux(env, "list-sessions", "-F", "#{session_name}", check=False).split()


@needs_tmux
def test_sim_baslat_opens_four_panes_with_their_titles_and_programs(repo_to_start, tmux_env, tmp_path):
    tmux(tmux_env, "new-session", "-d", "-s", "simulasyon", "sleep 60")  # not the sim, though its name starts so
    result = start(repo_to_start, tmux_env, tmp_path, "orman")
    assert (result.stdout, result.stderr) == (NOT_A_TERMINAL, "")
    assert sessions(tmux_env) == ["sim", "simulasyon"]
    found = panes(tmux_env)
    assert list(found) == ["SIM", "YÖN", "KONUM", "KOMUT"]
    sim, direction, location, command = found.values()
    # SIM wide on top; YÖN and KONUM side by side in the middle; KOMUT wide at the bottom, the cursor in it
    width = int(sim["pane_width"])
    assert sim["pane_left"] == direction["pane_left"] == command["pane_left"] == "0"
    assert int(command["pane_width"]) == width
    assert direction["pane_top"] == location["pane_top"]
    assert int(direction["pane_width"]) + 1 + int(location["pane_width"]) == width  # 1: the line between them
    assert int(sim["pane_top"]) < int(direction["pane_top"]) < int(command["pane_top"])
    assert int(sim["pane_height"]) > int(direction["pane_height"])
    assert [pane["pane_active"] for pane in found.values()] == ["0", "0", "0", "1"]
    # each program in its pane; what was given to sim-baslat goes to sim-ac
    for pane, name in zip((sim, direction, location), PANE_PROGRAMS, strict=True):
        wait_for(lambda pane=pane, name=name: f"sahte {name} çalışıyor" in screen(tmux_env, pane["pane_id"]))
    assert [calls(tmp_path / f"{name}.log") for name in PANE_PROGRAMS] == [["orman"], [""], [""]]
    wait_for(lambda: "sim-kapat" in " ".join(screen(tmux_env, command["pane_id"])))
    hint = " ".join(screen(tmux_env, command["pane_id"])[:2])
    for word in ("sim-kalk", "sim-rota takip_testi", "sim-kare", "sim-kayit", "sim-kapat"):
        assert word in hint
    # the titles on the top edge, and the mouse, for this session only
    assert tmux(tmux_env, "show-options", "-w", "-v", "-t", "=sim:", "pane-border-status") == "top\n"
    assert "#{pane_title}" in tmux(tmux_env, "show-options", "-w", "-v", "-t", "=sim:", "pane-border-format")
    assert tmux(tmux_env, "show-options", "-v", "-t", "=sim:", "mouse") == "on\n"
    assert tmux(tmux_env, "show-options", "-g", "-v", "mouse") == "off\n"
    assert tmux(tmux_env, "show-options", "-g", "-w", "-v", "pane-border-status") == "off\n"


@needs_tmux
def test_a_pane_keeps_the_output_of_its_program_when_it_ends(repo_to_start, tmux_env, tmp_path):
    start(repo_to_start, tmux_env, tmp_path, "orman")
    sim = panes(tmux_env)["SIM"]["pane_id"]
    tmux(tmux_env, "send-keys", "-t", sim, "C-c")
    again = "sim-ac orman kapandı. Yeniden başlatmak için bu bölmede: sim-ac orman"
    wait_for(lambda: again in screen(tmux_env, sim))
    assert screen(tmux_env, sim)[0] == "sahte sim-ac çalışıyor"
    assert calls(tmp_path / "sim-ac.log") == ["orman", "Ctrl+C", "özet"]
    assert list(panes(tmux_env)) == ["SIM", "YÖN", "KONUM", "KOMUT"]
    assert [calls(tmp_path / f"{name}.log") for name in PANE_PROGRAMS[1:]] == [[""], [""]]  # only SIM got it
    # a shell under it: a command typed there runs
    tmux(tmux_env, "send-keys", "-t", sim, "echo yazildi-$((40 + 2))", "Enter")
    wait_for(lambda: "yazildi-42" in screen(tmux_env, sim))


@needs_tmux
def test_sim_baslat_run_again_opens_no_second_sim(repo_to_start, tmux_env, tmp_path):
    start(repo_to_start, tmux_env, tmp_path)
    before = panes(tmux_env)
    result = start(repo_to_start, tmux_env, tmp_path, "orman")
    assert result.stdout == (
        "Sim zaten açık; ona bağlanılıyor (kapatmak için: sim-kapat).\n"
        'Not: "orman" kullanılmadı, açık sim değişmedi. Onunla açmak için: sim-kapat, sonra sim-baslat orman\n'
        + NOT_A_TERMINAL
    )
    assert sessions(tmux_env) == ["sim"]
    assert panes(tmux_env) == before
    assert [calls(tmp_path / f"{name}.log") for name in PANE_PROGRAMS] == [[""], [""], [""]]


@needs_tmux
def test_sim_kapat_sends_ctrl_c_to_the_programs_then_closes_the_window(repo_to_start, tmux_env, tmp_path):
    start(repo_to_start, tmux_env, tmp_path)
    # another session, whose name starts with "sim": it is not the sim's
    fake_program(tmp_path / "other", tmp_path / "other.log")
    tmux(tmux_env, "new-session", "-d", "-s", "simulasyon", str(tmp_path / "other"))
    wait_for(lambda: calls(tmp_path / "other.log") == [""])
    result = run(command_of(repo_to_start, "sim-kapat"), home=tmp_path / "home", env=tmux_env)
    assert (result.returncode, result.stderr) == (0, "")
    waits = "Bölmelere Ctrl+C gönderildi; programların kapanması bekleniyor (en çok 10 saniye)...\n"
    assert result.stdout == waits + "Sim penceresi kapatılıyor.\n"
    # each got Ctrl+C and the time for its summary before the window closed
    assert [calls(tmp_path / f"{name}.log") for name in PANE_PROGRAMS] == [["", "Ctrl+C", "özet"]] * 3
    assert sessions(tmux_env) == ["simulasyon"]
    assert calls(tmp_path / "other.log") == [""]
    # nothing to close any more
    result = run(command_of(repo_to_start, "sim-kapat"), home=tmp_path / "home", env=tmux_env)
    assert (result.returncode, result.stdout) == (0, NO_SIM)
    assert sessions(tmux_env) == ["simulasyon"]


@needs_tmux
def test_sim_kapat_closes_the_window_also_when_a_program_goes_on(repo_to_start, tmux_env, tmp_path):
    fake_program(command_of(repo_to_start, "sim-yon"), tmp_path / "sim-yon.log", ends_on_ctrl_c=False)
    sim_kapat = command_of(repo_to_start, "sim-kapat")
    text = sim_kapat.read_text()
    assert "\nWAIT=10  # [s]" in text
    sim_kapat.write_text(text.replace("\nWAIT=10  # [s]", "\nWAIT=1  # [s]"))  # the test waits 1 s, not 10
    start(repo_to_start, tmux_env, tmp_path)
    result = run(sim_kapat, home=tmp_path / "home", env=tmux_env)
    assert result.returncode == 0
    note = "NOT: 1 saniye içinde kapanmayan program(lar) pencereyle birlikte kapatılıyor; bölme: YÖN\n"
    assert f"\n{note}" in result.stdout
    assert calls(tmp_path / "sim-yon.log") == ["", "Ctrl+C"]
    assert sessions(tmux_env) == []


@needs_tmux
def test_sim_kapat_without_a_sim(tmux_env, tmp_path):
    result = run(COMMANDS / "sim-kapat", home=tmp_path / "home", env=tmux_env)  # no tmux server at all
    assert (result.returncode, result.stdout, result.stderr) == (0, NO_SIM, "")
    tmux(tmux_env, "new-session", "-d", "-s", "baska", "sleep 60")
    result = run(COMMANDS / "sim-kapat", home=tmp_path / "home", env=tmux_env)
    assert (result.returncode, result.stdout) == (0, NO_SIM)
    assert sessions(tmux_env) == ["baska"]


@needs_tmux
def test_a_session_named_sim_that_sim_baslat_did_not_open_is_left_alone(repo_to_start, tmux_env, tmp_path):
    fake_program(tmp_path / "own", tmp_path / "own.log")
    tmux(tmux_env, "new-session", "-d", "-s", "sim", str(tmp_path / "own"))
    wait_for(lambda: calls(tmp_path / "own.log") == [""])
    result = run(command_of(repo_to_start, "sim-baslat"), home=tmp_path / "home", env=tmux_env)
    assert result.returncode == 1
    assert result.stdout.startswith('HATA: "sim" adında bir tmux oturumu zaten var ama onu sim-baslat açmamış;')
    result = run(command_of(repo_to_start, "sim-kapat"), home=tmp_path / "home", env=tmux_env)
    assert result.returncode == 1
    assert result.stdout.startswith('HATA: "sim" adındaki tmux oturumunu sim-baslat açmamış; ona dokunulmadı.')
    assert sessions(tmux_env) == ["sim"]
    assert len(panes(tmux_env)) == 1
    assert calls(tmp_path / "own.log") == [""]
    assert [calls(tmp_path / f"{name}.log") for name in PANE_PROGRAMS] == [[], [], []]


@needs_tmux
@pytest.mark.skipif(shutil.which("script") is None, reason="script (util-linux) yok")
def test_sim_baslat_in_a_terminal_shows_the_window_and_says_when_it_closed(repo_to_start, tmux_env, tmp_path):
    """The way the user runs it: in a terminal (here one made by script, 120 x 40 characters). sim-baslat stays in
    the window; sim-baslat and sim-kapat typed into KOMUT find the sim; after sim-kapat the terminal is back."""
    env = {**tmux_env, "TERM": "xterm-256color"}
    sim_baslat = command_of(repo_to_start, "sim-baslat")
    output = tmp_path / "terminal.txt"
    with output.open("wb") as screen_file:
        # stdin stays open: at its end script would type Ctrl+D into the window
        terminal = subprocess.Popen(
            ["script", "-q", "-e", "-c", f"stty rows 40 cols 120; exec '{sim_baslat}'", "/dev/null"],
            stdin=subprocess.PIPE,
            stdout=screen_file,
            stderr=subprocess.STDOUT,
            env={"HOME": str(tmp_path / "home"), "PATH": "/usr/bin:/bin", **env},
            cwd=tmp_path,
        )
        try:
            wait_for(lambda: tmux(env, "list-clients", "-F", "#{client_session}", check=False) == "sim\n")
            size = tmux(env, "list-windows", "-t", "=sim:", "-F", "#{window_width} #{window_height}").split()
            assert size == ["120", "39"]  # the terminal's, but the line of tmux's status bar
            # SIM about half of the height (3 lines are titles): the panes were made at the terminal's size. Made at
            # tmux's 80 x 24 and stretched after, SIM gets 15 of the 39 lines.
            assert int(panes(env)["SIM"]["pane_height"]) >= (39 - 3) // 2 - 1
            command = panes(env)["KOMUT"]["pane_id"]
            wait_for(lambda: len(screen(env, command)) >= 3)  # the hint, and the prompt of the shell
            tmux(env, "send-keys", "-t", command, str(sim_baslat), "Enter")
            again = "Sim zaten açık; ona bağlanılıyor (kapatmak için: sim-kapat)."
            wait_for(lambda: again in screen(env, command) and screen(env, command)[-1].endswith("$"))
            # inside tmux it changes to the session, and does not start a tmux in the tmux (which tmux refuses:
            # "sessions should be nested with care")
            assert not any("nested" in line for line in screen(env, command))
            assert sessions(env) == ["sim"]
            tmux(env, "send-keys", "-t", command, str(command_of(repo_to_start, "sim-kapat")), "Enter")
            # soon: sim-kapat sends no Ctrl+C into its own pane, nor waits for itself (that would be 10 s)
            assert terminal.wait(timeout=5) == 0
        finally:
            terminal.kill()
            terminal.wait()
    assert output.read_text(errors="replace").endswith("[exited]\nSim penceresi kapandı.\n")
    assert sessions(env) == []
    assert [calls(tmp_path / f"{name}.log") for name in PANE_PROGRAMS] == [["", "Ctrl+C", "özet"]] * 3


def test_without_tmux_sim_baslat_says_how_to_install_it(tmp_path):
    """A PATH with every program of the system but tmux."""
    no_tmux = tmp_path / "no_tmux"
    no_tmux.mkdir()
    for program in Path("/usr/bin").iterdir():
        if program.name != "tmux":
            (no_tmux / program.name).symlink_to(program)
    result = run(COMMANDS / "sim-baslat", home=tmp_path / "home", path=[no_tmux], system_programs=False)
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: tmux kurulu değil")
    assert "\n  sudo apt install tmux\n" in result.stdout
    result = run(COMMANDS / "sim-kapat", home=tmp_path / "home", path=[no_tmux], system_programs=False)
    assert (result.returncode, result.stdout) == (0, NO_SIM)
