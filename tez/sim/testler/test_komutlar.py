"""The short commands of tez/sim/komutlar (sim_rota, sim_dur, sim_kayit ...) and the part of kur.sh that links them
into ~/.local/bin.

The commands run as programs, against stand-ins: a copy of a command (or of kur.sh) in a small made-up repository
(its own worlds, route files and PX4 build), and small programs in place of make, gz, px4-commander, python3 and
cmake that write down how they were called. Nothing of the simulation, of PX4 or of the real repository is started
or changed. HOME is a temporary folder in every run, so the real ~/.local/bin is never written into.
"""

import os
import re
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent
COMMANDS = SIM / "komutlar"
NAMES = sorted(path.name for path in COMMANDS.iterdir())
# The commands with a help of their own; the others pass --help on to their Python script
OWN_HELP = ["sim_dur", "sim_kalip", "sim_kur", "sim_rota", "sim_test"]
Result = subprocess.CompletedProcess[str]
PYTHON_SCRIPTS = {
    "sim_konum_paylas": "konum_paylas.py",
    "sim_kutu_paylas": "kutu_paylas.py",
    "sim_px4_kopru": "px4_kopru.py",
    "sim_yon_paylas": "yon_paylas.py",
}
# The commands that need the analysis packages (tez/sim/analiz_python.sh chooses their Python)
ANALYSIS_SCRIPTS = {
    "sim_karsilastir": "karsilastir.py",
    "sim_ozet": "ozet.py",
    "sim_kayit": "kayit.py",
    "sim_regresyon": "regresyon.py",
    "ucus_ozeti": "ucus_ozeti.py",
}
OLD_NAMES = ["karsilastir", "ozet"]  # of sim_karsilastir and sim_ozet: linked, not told (test_eski_adlar.py)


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


@pytest.mark.parametrize("name", [name for name in NAMES if name not in OLD_NAMES])
def test_every_command_is_a_small_bash_script_that_says_what_it_does(name):
    path = COMMANDS / name
    lines = path.read_text().splitlines()
    assert os.access(path, os.X_OK)
    assert lines[0] == "#!/usr/bin/env bash"
    assert "set -e" in lines
    assert re.match(rf"# {name}[ :]", lines[1])  # one Turkish line: how it is called and what it does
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
    (bin_folder / "sim_rota").symlink_to(COMMANDS / "sim_rota")
    assert "  takip_testi: yerinde duz " in run(bin_folder / "sim_rota", "--help", home=tmp_path / "home").stdout


# --- sim_rota -------------------------------------------------------------------------------------------------------


@pytest.fixture
def repo_with_routes(tmp_path: Path) -> Path:
    """Two route files; the plugin reads only the word after "bolum" at the start of a line, before any "#"."""
    repo = made_up_repo(tmp_path / "repo", "sim_rota")
    for script in ("rota.py", "sim_ortak.py"):  # sim_rota's script (Adım 54) and what it imports
        shutil.copy2(SIM / script, repo / "tez" / "sim" / script)
    routes = repo / "tez" / "sim" / "models" / "insan" / "rotalar"
    routes.mkdir(parents=True)
    (routes / "kare.txt").write_text(
        "# bolum not_bir_not\n"
        "bolum ilk\n"
        "git 1 2 1.6   # bolum degil\n"
        "   bolum\tikinci   # girintili, notlu\n"
        "bekle 3   # bolumler degil\n"
        "#bolum gizli\n"
        "bolum ucuncu#bitisik not\n"
        "bekle 1\n"
    )
    (routes / "tek.txt").write_text("git 1 1 1\nbolum son\nbekle 1\n")
    return repo


def gz(stubs: Path, log: Path, topics: list[str]) -> None:
    """Gazebo's gz: "gz topic -l" lists these topics, anything else is written down."""
    listing = "\\n".join(topics)
    stub(stubs / "gz", f"if [ \"$2\" = -l ]; then printf '{listing}\\n'; exit 0; fi\nprintf '%s\\n' \"$@\" > '{log}'")


def test_sim_rota_reads_the_sections_as_the_plugin_reads_them(repo_with_routes, tmp_path):
    result = run(command_of(repo_with_routes, "sim_rota"), "--help", home=tmp_path / "home")
    assert result.stdout.endswith("Rotalar ve bölümleri:\n  kare: ilk ikinci ucuncu\n  tek: son\n")


def test_sim_rota_lists_the_sections_of_the_real_route_files(tmp_path):
    expected = []
    for route in sorted((SIM / "models" / "insan" / "rotalar").glob("*.txt")):
        words = [line.split("#", 1)[0].split() for line in route.read_text().splitlines()]
        sections = [w[1] for w in words if len(w) == 2 and w[0] == "bolum"]
        assert sections, route.name
        expected.append(f"  {route.stem}: {' '.join(sections)}")
    result = run(COMMANDS / "sim_rota", "--help", home=tmp_path / "home")
    assert result.stdout.endswith("Rotalar ve bölümleri:\n" + "\n".join(expected) + "\n")


@pytest.mark.parametrize(
    ("args", "error"),
    [
        ([], "HATA: rota adı verilmedi."),
        (["yok"], 'HATA: "yok" adında bir rota yok.'),
        (["kare", "ilk", "5", "fazla"], "HATA: en çok üç şey verilir: rota, bölüm ve bölümün yüzdesi."),
        (
            ["kare", "ilk", "yarı"],
            'HATA: bölümün yüzdesi "yarı" anlaşılmadı: 0 ile 99 arasında tam sayı (ör. sim_rota takip_testi donus 50)',
        ),
    ],
)
def test_sim_rota_lists_the_routes_when_the_route_is_wrong(repo_with_routes, tmp_path, args, error):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/model/insan/rota"])
    result = run(command_of(repo_with_routes, "sim_rota"), *args, home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout.startswith(error + "\n")
    assert result.stdout.endswith("Rotalar ve bölümleri:\n  kare: ilk ikinci ucuncu\n  tek: son\n")
    assert calls(tmp_path / "gz.log") == []


@pytest.mark.parametrize("section", ["yok", "il", "gizli", "not_bir_not"])
def test_sim_rota_names_the_sections_when_the_section_is_wrong(repo_with_routes, tmp_path, section):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/model/insan/rota"])
    sim_rota = command_of(repo_with_routes, "sim_rota")
    result = run(sim_rota, "kare", section, home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout == f'HATA: kare rotasında "{section}" adında bir bölüm yok.\nBölümleri: ilk ikinci ucuncu\n'
    assert calls(tmp_path / "gz.log") == []


def test_sim_rota_stops_when_no_simulation_runs(repo_with_routes, tmp_path):
    """gz topic -p ends with 0 also when nobody listens: the plugin's topic has to be there first."""
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/clock", "/model/insan/bolum"])
    result = run(command_of(repo_with_routes, "sim_rota"), "kare", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: sim açık değil (/model/insan/rota topic'i yok).")
    assert calls(tmp_path / "gz.log") == []


@pytest.mark.parametrize(
    ("args", "data"),
    [
        (["kare"], "kare"),
        (["kare", "ikinci"], "kare ikinci"),
        (["tek.txt", "son"], "tek son"),
        (["kare", "ikinci", "50"], "kare ikinci 50"),
        (["kare", "ikinci", "%7"], "kare ikinci 7"),
        (["kare", "ikinci", "0"], "kare ikinci"),
    ],
)
def test_sim_rota_sends_the_route_to_the_plugin(repo_with_routes, tmp_path, args, data):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/clock", "/model/insan/rota", "/model/insan/rota_2"])
    result = run(command_of(repo_with_routes, "sim_rota"), *args, home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 0
    sent = ["topic", "-t", "/model/insan/rota", "-m", "gz.msgs.StringMsg", "-p", f'data: "{data}"']
    assert calls(tmp_path / "gz.log") == sent
    assert result.stdout.startswith(f"Gönderildi: {args[0].removesuffix('.txt')}")


def test_sim_rota_uses_the_topic_of_the_plugin():
    import rota  # sim_rota's script

    assert rota.TOPIC == sim_ortak.person_topic("rota") == "/model/insan/rota"
    assert 'exec python3 -B "$REPO/tez/sim/rota.py" "$@"' in (COMMANDS / "sim_rota").read_text()


# --- sim_dur --------------------------------------------------------------------------------------------------------

STOP = ["topic", "-t", "/model/insan/cmd_vel", "-m", "gz.msgs.Twist", "-p", "linear: {x: 0} angular: {z: 0}"]


def test_sim_dur_stops_when_no_simulation_runs(tmp_path):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/clock", "/model/insan/rota"])
    result = run(COMMANDS / "sim_dur", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: sim açık değil (/model/insan/cmd_vel topic'i yok).")
    assert calls(tmp_path / "gz.log") == []


def test_sim_dur_takes_nothing(tmp_path):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/model/insan/cmd_vel"])
    result = run(COMMANDS / "sim_dur", "takip_testi", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout == "HATA: sim_dur bir şey almaz (verilen: takip_testi).\nKullanım: sim_dur\n"
    assert calls(tmp_path / "gz.log") == []


def test_sim_dur_sends_speed_0_to_the_plugin(tmp_path):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/clock", "/model/insan/cmd_vel", "/model/insan/rota"])
    result = run(COMMANDS / "sim_dur", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert (result.returncode, result.stderr) == (0, "")
    assert calls(tmp_path / "gz.log") == STOP
    assert result.stdout == "Gönderildi: insan durur, rota kesildi. Yeniden yürütmek için: sim_rota <rota> [bölüm]\n"


def test_sim_dur_uses_the_command_that_drops_the_route():
    """InsanHareket drops the route on any command on cmd_vel and takes its speed (0: the person stops); speed 0 on
    cmd_yon (a key let go) leaves a route as it is."""
    assert re.search(r"^TOPIC=(\S+)", (COMMANDS / "sim_dur").read_text(), re.MULTILINE).group(1) == (
        sim_ortak.person_topic("cmd_vel")
    )
    plugin = (SIM / "plugins" / "insan_hareket" / "InsanHareket.cpp").read_text()
    on_command = plugin[plugin.index("void InsanHareket::OnCommand") : plugin.index("void InsanHareket::OnDirection")]
    assert "_command_speed = std::max(0.0, _msg.linear().x());" in on_command
    assert "_route.clear();" in on_command
    on_direction = plugin[plugin.index("void InsanHareket::OnDirection") : plugin.index("void InsanHareket::Reject")]
    let_go = on_direction[
        on_direction.index("if (_msg.velocity() <= 0.0) {") : on_direction.index("_direction = true;")
    ]
    assert "_route" not in let_go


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
    result = run(COMMANDS / "sim_kare", "--klasor", "x", home=home, stubs=tmp_path / "bin")
    assert result.returncode == 0
    assert calls(tmp_path / "python.log") == [str(python), str(SIM / "kamera_karesi.py"), "--klasor", "x"]
    assert calls(tmp_path / "python3.log") == []


def test_sim_kare_uses_python3_if_venv_tez_has_no_opencv(tmp_path):
    home = tmp_path / "home"
    python_with_opencv(venv_python(home), tmp_path / "python.log", False)
    python3 = python_with_opencv(tmp_path / "bin" / "python3", tmp_path / "python3.log", True)
    assert run(COMMANDS / "sim_kare", home=home, stubs=tmp_path / "bin").returncode == 0
    assert calls(tmp_path / "python3.log") == [str(python3), str(SIM / "kamera_karesi.py")]


def test_sim_kare_says_how_to_make_venv_tez_when_there_is_no_opencv(tmp_path):
    python_with_opencv(tmp_path / "bin" / "python3", tmp_path / "python3.log", False)
    result = run(COMMANDS / "sim_kare", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: OpenCV bulunamadı")
    assert f"python3 -m venv --system-site-packages {venv_python(tmp_path / 'home').parent.parent}\n" in result.stdout
    assert calls(tmp_path / "python3.log") == []


def test_sim_kare_and_the_test_script_look_for_the_same_python_environment():
    venv = re.compile(r'^VENV="(.+)"$', re.MULTILINE)
    calistir = (SIM / "testler" / "calistir.sh").read_text()
    assert venv.findall((COMMANDS / "sim_kare").read_text()) == venv.findall(calistir) != []


def python_with_packages(path: Path, log: Path, has_them: bool) -> Path:
    """A Python that answers "import numpy, pandas ..." (python -c ...) and writes down any other call."""
    return python_with_opencv(path, log, has_them)


@pytest.mark.parametrize(("name", "script"), sorted(ANALYSIS_SCRIPTS.items()))
def test_the_analysis_commands_use_the_python_of_venv_tez(name, script, tmp_path):
    home = tmp_path / "home"
    python = python_with_packages(venv_python(home), tmp_path / "python.log", True)
    python_with_packages(tmp_path / "bin" / "python3", tmp_path / "python3.log", True)
    result = run(COMMANDS / name, "--help", "a b", home=home, stubs=tmp_path / "bin")
    assert result.returncode == 0
    assert calls(tmp_path / "python.log") == [str(python), str(SIM / script), "--help", "a b"]
    assert calls(tmp_path / "python3.log") == []


@pytest.mark.parametrize("name", sorted(ANALYSIS_SCRIPTS))
def test_the_analysis_commands_use_python3_if_venv_tez_lacks_the_packages(name, tmp_path):
    home = tmp_path / "home"
    python_with_packages(venv_python(home), tmp_path / "python.log", False)
    python3 = python_with_packages(tmp_path / "bin" / "python3", tmp_path / "python3.log", True)
    assert run(COMMANDS / name, home=home, stubs=tmp_path / "bin").returncode == 0
    assert calls(tmp_path / "python3.log") == [str(python3), str(SIM / ANALYSIS_SCRIPTS[name])]


@pytest.mark.parametrize("name", sorted(ANALYSIS_SCRIPTS))
def test_the_analysis_commands_say_how_to_make_venv_tez_without_the_packages(name, tmp_path):
    python_with_packages(tmp_path / "bin" / "python3", tmp_path / "python3.log", False)
    result = run(COMMANDS / name, home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: analiz paketleri")
    assert result.stdout.rstrip().endswith(f"Sonra yeniden {name}.")
    assert calls(tmp_path / "python3.log") == []


def test_the_analysis_commands_look_for_the_same_python_environment_as_the_tests():
    venv = re.compile(r'^VENV="(.+)"$', re.MULTILINE)
    calistir = (SIM / "testler" / "calistir.sh").read_text()
    assert venv.findall((SIM / "analiz_python.sh").read_text()) == venv.findall(calistir) != []


# --- sim_test -------------------------------------------------------------------------------------------------------


def test_sim_test_passes_its_arguments_to_the_test_script(tmp_path):
    repo = made_up_repo(tmp_path / "repo", "sim_test")
    recorder(repo / "tez" / "sim" / "testler" / "calistir.sh", tmp_path / "calistir.log")
    assert run(command_of(repo, "sim_test"), "-k", "rota", home=tmp_path / "home").returncode == 0
    assert calls(tmp_path / "calistir.log")[2:] == ["-k", "rota"]
    assert run(command_of(repo, "sim_test"), "--help", home=tmp_path / "home").returncode == 0
    assert calls(tmp_path / "calistir.log")[2:] == ["-k", "rota"]  # the help is its own, the tests do not run


# --- sim_kur --------------------------------------------------------------------------------------------------------


def test_sim_kur_runs_kur_sh_of_its_repository(tmp_path):
    repo = made_up_repo(tmp_path / "repo", "sim_kur")
    kur_sh = recorder(repo / "tez" / "sim" / "kur.sh", tmp_path / "kur.log")
    bin_folder = tmp_path / "home" / ".local" / "bin"
    bin_folder.mkdir(parents=True)
    (bin_folder / "sim_kur").symlink_to(command_of(repo, "sim_kur"))
    assert run(bin_folder / "sim_kur", "a b", home=tmp_path / "home").returncode == 0
    assert calls(tmp_path / "kur.log")[1:] == [str(kur_sh.resolve()), "a b"]
    # its help tells how the first set-up goes, when sim_kur is not there yet; kur.sh does not run
    (tmp_path / "kur.log").unlink()
    result = run(bin_folder / "sim_kur", "--help", home=tmp_path / "home")
    assert f"\n  bash {repo.resolve()}/tez/sim/kur.sh\n" in result.stdout
    assert calls(tmp_path / "kur.log") == []


# --- kur.sh ---------------------------------------------------------------------------------------------------------


def made_up_repo_to_set_up(tmp_path: Path) -> Path:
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


@pytest.fixture
def repo_to_set_up(tmp_path: Path) -> Path:
    return made_up_repo_to_set_up(tmp_path)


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
    assert (
        "kısa komutlar (her klasörden; ne yaptığı: <komut> --help): "
        + " ".join(name for name in NAMES if name not in OLD_NAMES)
        + "\n"
    ) in result.stdout
    assert f"NOT: {bin_folder} PATH'te değil: kısa komutlar için oturumu kapatıp aç" in result.stdout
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
    other = tmp_path / "other_clone" / "tez" / "sim" / "komutlar" / "sim_kare"
    stub(other, "echo other")
    (bin_folder / "sim_kare").symlink_to(other)  # another clone of the repository
    (bin_folder / "sim_test").write_text("a program of the user\n")
    (bin_folder / "sim_dur").symlink_to("/nowhere/a/tool/of/the/user")  # broken, but not a short command
    before = links(bin_folder)
    result = set_up(repo_to_set_up, tmp_path)
    assert result.returncode == 0
    after = links(bin_folder)
    assert {name: after[name] for name in before} == before
    assert f"ATLANDI sim_kare: {bin_folder}/sim_kare başka bir yeri gösteriyor ({other}); dokunulmadı." in result.stdout
    assert f"(rm {bin_folder}/sim_kare)" in result.stdout
    assert f"ATLANDI sim_test: {bin_folder}'de bu adla bir dosya var; dokunulmadı" in result.stdout
    assert "ATLANDI sim_dur: " in result.stdout
    installed = [name for name in NAMES if name not in before]
    told = [name for name in installed if name not in OLD_NAMES]
    assert f"--help): {' '.join(told)}\n" in result.stdout
    assert all(after[name] == str(command_of(repo_to_set_up, name)) for name in installed)


def test_kur_sh_removes_broken_links_of_short_commands_only(repo_to_set_up, tmp_path):
    bin_folder = tmp_path / "home" / ".local" / "bin"
    bin_folder.mkdir(parents=True)
    removed = ["sim-ac", "sim-baslat", "sim-in", "sim-kalk", "sim-kapat"]  # commands that were removed (Adım 36, 40)
    assert not any(command_of(repo_to_set_up, name).exists() for name in removed)
    for name in removed:
        (bin_folder / name).symlink_to(command_of(repo_to_set_up, name))
    moved = "/old/place/Autopilot/tez/sim/komutlar/sim_yon_paylas"  # a clone that was moved
    (bin_folder / "sim_yon_paylas").symlink_to(moved)
    (bin_folder / "my-tool").symlink_to("/nowhere/my-tool")  # broken, but the user's
    (bin_folder / "my-other-tool").symlink_to(stub(tmp_path / "my-other-tool", "exit 0"))
    result = set_up(repo_to_set_up, tmp_path)
    assert result.returncode == 0
    after = links(bin_folder)
    assert not any(name in after for name in removed)
    assert after["sim_yon_paylas"] == str(command_of(repo_to_set_up, "sim_yon_paylas"))
    assert after["my-tool"] == "/nowhere/my-tool"
    assert after["my-other-tool"] == str(tmp_path / "my-other-tool")
    for name in removed:
        assert f"kısa komut silindi: {name} (gösterdiği dosya artık yok)\n" in result.stdout
    assert "kısa komut silindi: sim_yon_paylas (gösterdiği dosya artık yok)\n" in result.stdout
    assert "my-tool" not in result.stdout


def test_kur_sh_without_a_px4_build_does_nothing(repo_to_set_up, tmp_path):
    (repo_to_set_up / "build" / "px4_sitl_default" / "CMakeCache.txt").unlink()
    result = set_up(repo_to_set_up, tmp_path)
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: PX4 henüz derlenmemiş")
    assert list((tmp_path / "home").iterdir()) == []


def test_kur_sh_links_a_post_file_only_into_the_build(repo_to_set_up, tmp_path):
    """<airframe>.post (what PX4 runs after its MAVLink links: the PX4 bridge's link, m06 spec requirement 14) goes
    only where PX4 looks for it when it starts. In PX4's ROMFS folder the CMake of the gz bridge would make make
    targets of it, as of every *_gz_* file there (gz_x500_kamera_35.post_duz_alan)."""
    ours = repo_to_set_up / "tez" / "sim" / "airframes"
    ours.mkdir(parents=True)
    (ours / "22001_gz_x500_kamera_35").write_text("airframe\n")
    (ours / "22001_gz_x500_kamera_35.post").write_text("mavlink start\n")
    romfs = repo_to_set_up / "ROMFS" / "px4fmu_common" / "init.d-posix" / "airframes"
    build = repo_to_set_up / "build" / "px4_sitl_default" / "etc" / "init.d-posix" / "airframes"
    both = {name: str(ours / name) for name in ("22001_gz_x500_kamera_35", "22001_gz_x500_kamera_35.post")}
    first = set_up(repo_to_set_up, tmp_path)
    assert first.returncode == 0, first.stdout + first.stderr
    assert links(romfs) == {"22001_gz_x500_kamera_35": str(ours / "22001_gz_x500_kamera_35")}
    assert links(build) == both
    exclude = (repo_to_set_up / ".git" / "info" / "exclude").read_text().splitlines()
    assert "ROMFS/px4fmu_common/init.d-posix/airframes/22001_gz_x500_kamera_35" in exclude
    assert not any(line.endswith(".post") for line in exclude)
    assert "PX4'e tanıtıldı: 22001_gz_x500_kamera_35.post" in first.stdout
    second = set_up(repo_to_set_up, tmp_path)
    assert second.stdout == first.stdout
    assert links(build) == both


def test_the_post_file_starts_one_extra_link_for_the_px4_bridge():
    """The one extra MAVLink link, only the bridge talks on it; nothing forwarded (-f), no FTP (-x),
    at least 5000 B/s (LOGGING_START asks for it), mode minimal; the ports of px4_kopru.py."""
    lines = [
        line
        for line in (SIM / "airframes" / "22001_gz_x500_kamera_35.post").read_text().splitlines()
        if line.strip() and not line.startswith("#")
    ]
    import px4_kopru

    assert lines == [
        f"mavlink start -u $(({px4_kopru.PX4_PORT}+px4_instance)) -r 4000000 -m minimal "
        f"-o $(({px4_kopru.BRIDGE_PORT}+px4_instance))"
    ]


def test_the_ports_of_the_post_file_are_none_of_px4s_own_for_100_instances():
    """14560 + instance was the offboard port of instance - 20 (px4-rc.mavlink: 14580 + instance), so a PX4
    of instance 20 or more could not open its link while one of instance - 20 ran. Every port PX4 binds or sends to
    in px4-rc.mavlink (its formulas read from the file), for instances 0-99, and QGC's 14550 are not the bridge's."""
    import px4_kopru

    text = (SIM.parents[1] / "ROMFS" / "px4fmu_common" / "init.d-posix" / "px4-rc.mavlink").read_text()
    bases = [int(n) for n in re.findall(r"^\s*udp_\w+=\$\(\((\d+)\+px4_instance\)\)", text, re.MULTILINE)]
    fixed = [int(n) for n in re.findall(r"udp_\w+=(\d+)\b", text)]
    assert len(bases) >= 8 and fixed == [14549]  # GCS, offboard (2), payload (2), gimbal (2), SIH (2)
    theirs = {base + j for base in bases for j in range(100)} | set(fixed) | {14550}
    ours = [(px4_kopru.PX4_PORT + i, px4_kopru.BRIDGE_PORT + i) for i in range(100)]
    assert not {port for pair in ours for port in pair} & theirs
    assert len({port for pair in ours for port in pair}) == 200
