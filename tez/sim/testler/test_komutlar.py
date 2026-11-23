"""The short commands of tez/sim/komutlar (sim-ac, sim-kalk, sim-rota ...) and the part of kur.sh that links them
into ~/.local/bin.

The commands run as programs, against stand-ins: a copy of a command (or of kur.sh) in a small made-up repository
(its own worlds, route files and PX4 build), and small programs in place of make, gz, px4-commander, python3 and
cmake that write down how they were called. Nothing of the simulation, of PX4 or of the real repository is started
or changed. HOME is a temporary folder in every run, so the real ~/.local/bin is never written into.

The Gazebo sim-ac and sim-kapat close is played by fake_make and fake_gz: they behave as PX4's make and gz sim do
with signals, and carry the marks of the test's own sim-ac or window, which no process of the user has.

sim-baslat and sim-kapat run against a stand-in of GNOME Terminal 3.52 (sahte_terminal.py), which opens no window:
it takes the calls as GNOME Terminal's client and server do, also where they fail, and runs each tab in a pseudo
terminal of its own. The real terminals are left out of the PATH of these tests, and the run folder
(XDG_RUNTIME_DIR) is a temporary one: no window is opened, no process of the user is touched.
"""

import json
import os
import pwd
import re
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import suppress
from pathlib import Path

import pytest

import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent
COMMANDS = SIM / "komutlar"
NAMES = sorted(path.name for path in COMMANDS.iterdir())
# The commands with a help of their own; the others pass --help on to their Python script
OWN_HELP = ["sim-ac", "sim-baslat", "sim-dur", "sim-in", "sim-kalk", "sim-kapat", "sim-kur", "sim-rota", "sim-test"]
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
    shutil.copy2(SIM / "surecler.sh", repo / "tez" / "sim" / "surecler.sh")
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
    result = run(sim_ac, home=tmp_path / "home", stubs=tmp_path / "bin")
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")  # no Gazebo was left to close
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


# --- Gazebo, as PX4 starts it ---------------------------------------------------------------------------------------


def fake_gz(path: Path, log: Path, ends_on_ctrl_c: bool = True) -> Path:
    """Gazebo's gz as PX4 runs it (gz sim ... -s <world>, gz sim -g) and as it behaves: it writes "<pid> start <its
    words>" into log and runs until SIGINT or SIGTERM ("<pid> INT", "<pid> TERM"). SIGHUP does not end it: gz sim's
    Ruby acts on it only when the server has ended. ends_on_ctrl_c=False: SIGINT and SIGTERM do not end it either,
    only SIGKILL does."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"#!{sys.executable} -I\n"
        "import os, signal, sys, time\n"
        "def write(text):\n"
        f"    with open({str(log)!r}, 'a') as log:\n"
        "        log.write(f'{os.getpid()} {text}\\n')\n"
        "def end(number, frame):\n"
        "    write(signal.Signals(number).name.removeprefix('SIG'))\n"
        "    sys.exit(0)\n"
        "signal.signal(signal.SIGHUP, signal.SIG_IGN)\n"
        "for number in (signal.SIGINT, signal.SIGTERM):\n"
        f"    signal.signal(number, {'end' if ends_on_ctrl_c else 'signal.SIG_IGN'})\n"
        "write('start ' + ' '.join(sys.argv[1:]))\n"
        "while True:\n"
        "    time.sleep(0.05)\n"
    )
    path.chmod(0o755)
    return path


def fake_make(path: Path, log: Path) -> Path:
    """make px4_sitl gz_x500_kamera_35_<world> as PX4 runs it: it writes "<pid> <SIM_AC_KIMLIGI>" into log, starts
    Gazebo in the background as px4-rc.gzsim does (gz from the PATH: the world, given last, and the window), and runs
    as PX4 until a signal ends it; or, once <log>.bitir is there, ends with 2 (an error)."""
    return stub(
        path,
        f"echo \"$$ $SIM_AC_KIMLIGI\" > '{log}'\n"
        'gz sim --verbose=1 -r -s "$PWD/Tools/simulation/gz/worlds/${2##*_35_}.sdf" &\n'
        "gz sim -g > /dev/null 2>&1 &\n"
        f"while [ ! -e '{log}.bitir' ]; do sleep 0.05; done\n"
        "exit 2",
    )


def gazebo_events(log: Path) -> dict[int, list[str]]:
    """What each fake gz wrote, by its pid: "start <its words>", then the signal that ended it."""
    events: dict[int, list[str]] = {}
    for line in calls(log):
        pid, _, text = line.partition(" ")
        events.setdefault(int(pid), []).append(text)
    return events


def start_gazebo(
    gz: Path, log: Path, args: Sequence[str], env: Mapping[str, str] | None = None, cwd: Path | None = None
) -> subprocess.Popen:
    """A fake gz no sim-ac started, in a session of its own (another terminal); returned once it runs."""
    process = subprocess.Popen(
        [str(gz), *args],
        env={"PATH": "/usr/bin:/bin", **(env or {})},
        cwd=cwd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    wait_for(lambda: process.pid in gazebo_events(log))
    return process


def said_pids(text: str, message: str) -> set[int]:
    """The pids close_gazebo (surecler.sh) named after <message>: "<message> (pid 12 34); kapatılıyor." """
    match = re.search(re.escape(message) + r" \(pid ([\d ]+)\); kapatılıyor\.\n", text)
    assert match, text
    return {int(pid) for pid in match.group(1).split()}


class SimAc:
    """sim-ac of a made-up repository (repo_with_worlds), started as a terminal starts a program (a session of its
    own), with fake_make in place of make and fake_gz in place of gz."""

    def __init__(self, repo: Path, tmp_path: Path) -> None:
        self.repo = repo
        self.tmp = tmp_path
        self.make_log = tmp_path / "make.log"
        self.gz_log = tmp_path / "gz.log"
        self.gz = fake_gz(tmp_path / "bin" / "gz", self.gz_log)
        fake_make(tmp_path / "bin" / "make", self.make_log)
        self.world = repo / "Tools" / "simulation" / "gz" / "worlds" / "duz_alan.sdf"  # as PX4 gives it
        self.out = tmp_path / "sim-ac.out"
        self.process: subprocess.Popen | None = None
        self.others: list[subprocess.Popen] = []

    def start(self) -> list[int]:
        """Starts sim-ac; returns the pids of its Gazebo (the world and the window) once both run."""
        with self.out.open("w") as out:
            self.process = subprocess.Popen(
                [str(command_of(self.repo, "sim-ac"))],
                env={"HOME": str(self.tmp / "home"), "PATH": f"{self.tmp / 'bin'}:/usr/bin:/bin"},
                stdout=out,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        wait_for(lambda: len(gazebo_events(self.gz_log)) == 2)
        return sorted(gazebo_events(self.gz_log))

    def make(self) -> tuple[int, str]:
        """The pid of make and the mark it got (SIM_AC_KIMLIGI)."""
        pid, mark = self.make_log.read_text().split()
        return int(pid), mark

    def other(self, *args: str, env: Mapping[str, str] | None = None) -> int:
        """A Gazebo of another sim (start_gazebo); its pid."""
        process = start_gazebo(self.gz, self.gz_log, args, env)
        self.others.append(process)
        return process.pid

    def end(self) -> int:
        """How sim-ac ended: its exit code, or minus the signal that ended it."""
        assert self.process is not None
        return self.process.wait(timeout=30)

    def output(self) -> str:
        return self.out.read_text()

    def stop(self) -> None:
        """Ends whatever the test left: what runs in sim-ac's session, and the other Gazebos."""
        if self.process is not None:
            for entry in Path("/proc").iterdir():
                if entry.name.isdigit() and session_of(int(entry.name)) == self.process.pid:
                    with suppress(ProcessLookupError):
                        os.kill(int(entry.name), signal.SIGKILL)
            with suppress(subprocess.TimeoutExpired):
                self.process.wait(timeout=5)
        for process in self.others:
            process.kill()
            process.wait()


@pytest.fixture
def sim_ac(repo_with_worlds: Path, tmp_path: Path) -> Iterator[SimAc]:
    made = SimAc(repo_with_worlds, tmp_path)
    yield made
    made.stop()


@pytest.mark.parametrize(
    ("how", "ended"),
    [
        ("HUP", -signal.SIGHUP),  # the terminal was closed or broke down: Gazebo goes on unless sim-ac closes it
        ("INT", -signal.SIGINT),  # Ctrl+C: Gazebo gets it too
        ("TERM", -signal.SIGTERM),
        ("make TERM", 128 + signal.SIGTERM),  # only make ended: Gazebo got nothing
        ("make KILL", 128 + signal.SIGKILL),
        ("make exits", 2),  # an error
    ],
)
def test_sim_ac_closes_its_gazebo_however_make_ends(sim_ac, how, ended):
    gazebo = sim_ac.start()
    if how in ("HUP", "INT", "TERM"):
        os.killpg(sim_ac.process.pid, signal.Signals[f"SIG{how}"])  # to the program and all it started
    elif how == "make exits":
        (sim_ac.tmp / "make.log.bitir").touch()
    else:
        os.kill(sim_ac.make()[0], signal.Signals[f"SIG{how.split()[1]}"])
    assert sim_ac.end() == ended
    assert not any(runs(pid) for pid in gazebo)
    events = gazebo_events(sim_ac.gz_log)
    if how in ("INT", "TERM"):
        assert all(events[pid][1:] == [how] for pid in gazebo)  # it ended by itself, or by sim-ac's Ctrl+C
    else:
        assert all(events[pid][1:] == ["INT"] for pid in gazebo)  # sim-ac's Ctrl+C
        assert said_pids(sim_ac.output(), "Gazebo hâlâ açık") == set(gazebo)
        assert sim_ac.output().endswith("; kapatılıyor.\nGazebo kapandı.\n")


def test_sim_ac_leaves_the_gazebo_of_others_alone(sim_ac):
    gazebo = sim_ac.start()
    _, mark = sim_ac.make()
    others = [
        sim_ac.other("sim", "--verbose=1", "-r", "-s", str(sim_ac.world)),  # another sim of the same world
        sim_ac.other("sim", "-g", env={"SIM_AC_KIMLIGI": "baska-bir-sim-ac"}),  # the window of another sim-ac
        # this sim-ac's mark, another world
        sim_ac.other(
            "sim", "-r", "-s", str(sim_ac.repo / "tez" / "sim" / "worlds" / "orman.sdf"), env={"SIM_AC_KIMLIGI": mark}
        ),
        sim_ac.other("topic", "-e", "-t", "/world/duz_alan/clock", env={"SIM_AC_KIMLIGI": mark}),  # gz, not Gazebo
        sim_ac.other("service", "-s", str(sim_ac.world), env={"SIM_AC_KIMLIGI": mark}),  # as PX4's gz service -s ...
        sim_ac.other("sim", "--versions", env={"SIM_AC_KIMLIGI": mark}),  # gz sim, but neither world nor window
    ]
    os.killpg(sim_ac.process.pid, signal.SIGHUP)
    assert sim_ac.end() == -signal.SIGHUP
    assert not any(runs(pid) for pid in gazebo)
    assert said_pids(sim_ac.output(), "Gazebo hâlâ açık") == set(gazebo)
    events = gazebo_events(sim_ac.gz_log)
    assert all(runs(pid) and len(events[pid]) == 1 for pid in others)


def test_sim_ac_kills_a_gazebo_that_does_not_end_on_ctrl_c(sim_ac):
    surecler = sim_ac.repo / "tez" / "sim" / "surecler.sh"
    text = surecler.read_text()
    assert "\nGZ_WAIT=5  # [s]" in text
    surecler.write_text(text.replace("\nGZ_WAIT=5  # [s]", "\nGZ_WAIT=1  # [s]"))  # the test waits 1 s, not 5
    fake_gz(sim_ac.gz, sim_ac.gz_log, ends_on_ctrl_c=False)
    gazebo = sim_ac.start()
    started = time.monotonic()
    os.killpg(sim_ac.process.pid, signal.SIGHUP)
    assert sim_ac.end() == -signal.SIGHUP
    assert 1 <= time.monotonic() - started < 5
    wait_for(lambda: not any(runs(pid) for pid in gazebo))
    killed = re.search(
        r"\nNOT: Gazebo 1 saniyede kapanmadı; zorla kapatıldı \(SIGKILL\): pid ([\d ]+)\n$", sim_ac.output()
    )
    assert killed and {int(pid) for pid in killed.group(1).split()} == set(gazebo)


def test_the_gazebo_of_px4_is_found_as_px4_starts_it_and_closed_as_gz_closes_its_own():
    """What surecler.sh takes from PX4 and Gazebo: PX4 gives the world last and the window -g (px4-rc.gzsim, in the
    background); gz writes its words as one title (one word of /proc/<pid>/cmdline) over the longer words it replaces,
    so its environment stays; gz sim waits 5 s after Ctrl+C before it kills its own server and window."""
    gzsim = (SIM.parent.parent / "ROMFS" / "px4fmu_common" / "init.d-posix" / "px4-rc.gzsim").read_text()
    assert '-r -s "${PX4_GZ_WORLDS}/${PX4_GZ_WORLD}.sdf" &\n' in gzsim
    assert "${gz_command} ${gz_sub_command} -g > /dev/null 2>&1 &\n" in gzsim
    assert re.search(r"^GZ_WAIT=5  # \[s\]", (SIM / "surecler.sh").read_text(), re.MULTILINE)
    gz, cmdsim = Path("/usr/bin/gz"), Path("/usr/lib/ruby/gz/cmdsim8.rb")
    if not (gz.exists() and cmdsim.exists()):
        pytest.skip("Gazebo Harmonic kurulu değil")
    assert gz.read_text().startswith("#!/usr/bin/env ruby\n")
    assert "Process.setproctitle(\"gz #{ARGV.join(' ')}\")" in gz.read_text()
    assert 'self.killProcess(serverPid, "Gazebo Sim Server", 5.0)' in cmdsim.read_text()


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


# --- sim-in ---------------------------------------------------------------------------------------------------------


@pytest.fixture
def repo_for_landing(tmp_path: Path) -> Path:
    return made_up_repo(tmp_path / "repo", "sim-in")


def test_sim_in_says_what_to_do_when_px4_is_not_built(repo_for_landing, tmp_path):
    result = run(command_of(repo_for_landing, "sim-in"), home=tmp_path / "home")
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: PX4 derlenmemiş")
    assert "sim-ac" in result.stdout


def test_sim_in_sends_land(repo_for_landing, tmp_path):
    log = tmp_path / "commander.log"
    commander(repo_for_landing, log)
    result = run(command_of(repo_for_landing, "sim-in"), home=tmp_path / "home")
    assert (result.returncode, result.stderr) == (0, "")
    assert calls(log)[2:] == ["land"]
    assert result.stdout == (
        "İniş komutu gönderildi: dron bulunduğu yere iner. İnmezse nedeni sim terminalinde ve QGroundControl'de "
        "yazar.\n"
    )
    # PX4's client reads --instance N only before the command
    assert run(command_of(repo_for_landing, "sim-in"), "--instance", "1", home=tmp_path / "home").returncode == 0
    assert calls(log)[2:] == ["--instance", "1", "land"]


def test_sim_in_shows_what_px4_said_when_it_was_not_reached(repo_for_landing, tmp_path):
    commander(repo_for_landing, tmp_path / "commander.log", 255, "ERROR [px4] PX4 server not running")
    result = run(command_of(repo_for_landing, "sim-in"), home=tmp_path / "home")
    assert result.returncode == 1
    assert "ERROR [px4] PX4 server not running\n" in result.stdout
    assert "HATA: komut PX4'e ulaşmadı" in result.stdout
    assert "sim-ac" in result.stdout


def test_sim_in_lands_where_the_drone_is():
    """PX4's commander land: VEHICLE_CMD_NAV_LAND with no place in it, which lands where the drone is."""
    commander_cpp = (SIM.parent.parent / "src" / "modules" / "commander" / "Commander.cpp").read_text()
    land = commander_cpp[commander_cpp.index('if (!strcmp(argv[0], "land")) {') :]
    assert land.split("}")[0].split("\n")[1].strip() == "send_vehicle_command(vehicle_command_s::VEHICLE_CMD_NAV_LAND);"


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


# --- sim-dur --------------------------------------------------------------------------------------------------------

STOP = ["topic", "-t", "/model/insan/cmd_vel", "-m", "gz.msgs.Twist", "-p", "linear: {x: 0} angular: {z: 0}"]


def test_sim_dur_stops_when_no_simulation_runs(tmp_path):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/clock", "/model/insan/rota"])
    result = run(COMMANDS / "sim-dur", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: sim açık değil (/model/insan/cmd_vel topic'i yok).")
    assert calls(tmp_path / "gz.log") == []


def test_sim_dur_takes_nothing(tmp_path):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/model/insan/cmd_vel"])
    result = run(COMMANDS / "sim-dur", "takip_testi", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert result.stdout == "HATA: sim-dur bir şey almaz (verilen: takip_testi).\nKullanım: sim-dur\n"
    assert calls(tmp_path / "gz.log") == []


def test_sim_dur_sends_speed_0_to_the_plugin(tmp_path):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/clock", "/model/insan/cmd_vel", "/model/insan/rota"])
    result = run(COMMANDS / "sim-dur", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert (result.returncode, result.stderr) == (0, "")
    assert calls(tmp_path / "gz.log") == STOP
    assert result.stdout == "Gönderildi: insan durur, rota kesildi. Yeniden yürütmek için: sim-rota <rota> [bölüm]\n"


def test_sim_dur_uses_the_command_that_drops_the_route():
    """InsanHareket drops the route on any command on cmd_vel and takes its speed (0: the person stops); speed 0 on
    cmd_yon (a key let go) leaves a route as it is."""
    assert re.search(r"^TOPIC=(\S+)", (COMMANDS / "sim-dur").read_text(), re.MULTILINE).group(1) == (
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


# --- sim-baslat, sim-kapat ------------------------------------------------------------------------------------------

FAKE_TERMINAL = Path(__file__).resolve().parent / "sahte_terminal.py"
# Programs that open a terminal window; left out of the PATH of these tests, so that none is ever reached
TERMINALS = {"terminator", "gnome-terminal", "gnome-terminal.real", "gnome-terminal.wrapper", "x-terminal-emulator"}
TITLES = ["SIM", "YÖN", "KONUM", "KOMUT"]
TAB_PROGRAMS = ["sim-ac", "sim-yon", "sim-konum"]  # the programs of SIM, YÖN and KONUM
OPENED = (
    "Sim penceresi açıldı (GNOME Terminal): SIM, YÖN, KONUM ve KOMUT. Komutları KOMUT'a yazın; kapatmak için: "
    "sim-kapat\n"
)
CLOSING = "Programlara Ctrl+C gönderildi; kapanmaları bekleniyor (en çok 10 saniye)...\nSim penceresi kapatılıyor.\n"
NO_SIM = "Açık bir sim yok (sim-baslat açar).\n"
SEPARATELY = (
    "Her komutu ayrı bir terminalde çalıştırın: sim-ac [dünya], sim-yon ve sim-konum (ikisi PX4'ü kendisi\n"
    "bekler); sim-kalk, sim-in, sim-rota takip_testi, sim-dur, sim-kare, sim-kayit bir başka terminalde.\n"
)
SUMMARY = ["Ctrl+C", "özet"]  # what a program writes when it gets Ctrl+C and ends (fake_program)
LEFT_BEHIND = "Sim penceresi kapanmış ama Gazebo arkada açık kalmış"  # what sim-kapat says, then the pids


@pytest.fixture(scope="session")
def system_without_terminals(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Every program of /usr/bin but the terminals (TERMINALS): whatever sim-baslat looks for, a test never reaches
    the real GNOME Terminal, which would open a window."""
    folder = tmp_path_factory.mktemp("sistem")
    for program in Path("/usr/bin").iterdir():
        if program.name not in TERMINALS:
            (folder / program.name).symlink_to(program)
    return folder


def wait_for(condition: Callable[[], bool], seconds: float = 10) -> None:
    """Waits until condition is true: the tabs start, and their programs end, a moment after a command returns."""
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "beklenen olmadı"
        time.sleep(0.05)


def fake_program(path: Path, log: Path, ends_on_ctrl_c: bool = True) -> Path:
    """In place of sim-ac, sim-yon or sim-konum: writes its arguments (one line) into log and its pid into <log>.pid,
    a line on the screen, and runs until Ctrl+C. Then it writes "Ctrl+C" into log, takes 0.3 s for its summary
    ("özet" into log), and ends by the signal, as make does: the hardest case for the tab, whose shell has to stay.
    ends_on_ctrl_c=False: it writes "Ctrl+C" and goes on. On SIGHUP (its terminal closed) it writes "HUP" once (a
    closing terminal may send it twice) and ends."""
    end = f"; sleep 0.3; echo özet >> '{log}'; trap - INT; kill -INT $$" if ends_on_ctrl_c else ""
    return stub(
        path,
        f"trap \"echo Ctrl+C >> '{log}'{end}\" INT\n"
        f"trap \"trap '' HUP; echo HUP >> '{log}'; exit 129\" HUP\n"
        f"echo $$ > '{log}.pid'\n"
        f"echo \"$*\" >> '{log}'\n"
        f"echo 'sahte {path.name} çalışıyor'\n"
        "while :; do sleep 0.1; done",
    )


def session_of(pid: int) -> int | None:
    """The session of a process (field 6 of /proc/<pid>/stat), or None if there is no such process."""
    try:
        return int((Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[3])
    except (OSError, IndexError, ValueError):
        return None


def runs(pid: int) -> bool:
    """Whether the process runs (a zombie has ended)."""
    try:
        return (Path("/proc") / str(pid) / "stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
    except OSError:
        return False


class Sim:
    """A made-up repository with sim-baslat, sim-kapat, pencere.sh, surecler.sh and the world duz_alan (linked into
    PX4's folder, as kur.sh does), and fake programs (fake_program) in place of sim-ac, sim-yon and sim-konum, each
    writing into <name>.log in the test's folder; a temporary HOME and run folder (XDG_RUNTIME_DIR); a PATH with the
    stand-ins (gz: fake_gz) and the system without its terminals."""

    def __init__(self, tmp_path: Path, system: Path) -> None:
        self.tmp = tmp_path
        self.system = system
        self.repo = made_up_repo(tmp_path / "repo", "sim-baslat", "sim-kapat")
        for name in ("pencere.sh", "pencere.bashrc", "surecler.sh"):
            shutil.copy2(SIM / name, self.repo / "tez" / "sim" / name)
        for name in TAB_PROGRAMS:
            fake_program(command_of(self.repo, name), tmp_path / f"{name}.log")
        (self.repo / "tez" / "sim" / "worlds").mkdir()
        (self.repo / "tez" / "sim" / "worlds" / "duz_alan.sdf").write_text("<sdf/>")
        self.world = self.repo / "Tools" / "simulation" / "gz" / "worlds" / "duz_alan.sdf"  # as PX4 gives it
        self.world.parent.mkdir(parents=True)
        self.world.symlink_to(self.repo / "tez" / "sim" / "worlds" / "duz_alan.sdf")
        self.home = tmp_path / "home"
        self.home.mkdir()
        self.bin = tmp_path / "bin"
        self.gz_log = tmp_path / "gz.log"
        self.gz = fake_gz(self.bin / "gz", self.gz_log)
        self.terminal = tmp_path / "terminal"  # what the stand-in terminal writes (sahte_terminal.py)
        self.terminal.mkdir()
        runtime = tmp_path / "run"
        runtime.mkdir(mode=0o700)
        self.folder = runtime / f"sim-baslat-{pwd.getpwuid(os.getuid()).pw_name}"
        # DISPLAY: a display no program could open a window on; the D-Bus address: one no program can reach
        self.env = {
            "XDG_RUNTIME_DIR": str(runtime),
            "SAHTE_TERMINAL": str(self.terminal),
            "DISPLAY": ":99",
            "DBUS_SESSION_BUS_ADDRESS": "unix:path=/nonexistent/sim-baslat-testi",
            "SHELL": "/bin/bash",
            "LANG": "C.UTF-8",
        }
        self.others: list[subprocess.Popen] = []

    def gnome_terminal(self, before: str = "") -> Path:
        """GNOME Terminal (gnome-terminal), as stand-in (sahte_terminal.py); before: shell lines it runs first."""
        return stub(
            self.bin / "gnome-terminal", f"{before}exec '{sys.executable}' -I '{FAKE_TERMINAL}' gnome-terminal \"$@\""
        )

    def real_sim_ac(self) -> None:
        """The real sim-ac in SIM, with a make that starts Gazebo as PX4 does (fake_make)."""
        shutil.copy2(COMMANDS / "sim-ac", command_of(self.repo, "sim-ac"))
        fake_make(self.bin / "make", self.tmp / "make.log")

    def run(self, name: str, *args: str, env: Mapping[str, str] | None = None) -> Result:
        return run(
            command_of(self.repo, name),
            *args,
            home=self.home,
            stubs=self.bin,
            path=[self.system],
            env={**self.env, **(env or {})},
            system_programs=False,
        )

    def call_terminal(self, *args: str, env: Mapping[str, str] | None = None) -> Result:
        """gnome-terminal (gnome_terminal: the stand-in) called as the commands call it."""
        return run(
            self.bin / "gnome-terminal",
            *args,
            home=self.home,
            stubs=self.bin,
            path=[self.system],
            env={**self.env, **(env or {})},
            system_programs=False,
        )

    def start(self, *args: str) -> Result:
        """sim-baslat, which has to have opened the window when it returns."""
        result = self.run("sim-baslat", *args)
        assert result.returncode == 0, result.stdout + result.stderr
        assert set(json.loads((self.terminal / "sekmeler.json").read_text())) == set(TITLES)
        return result

    def log(self, name: str) -> list[str]:
        return calls(self.tmp / f"{name}.log")

    def logs(self) -> list[list[str]]:
        return [self.log(name) for name in TAB_PROGRAMS]

    def screen(self, title: str) -> str:
        """What the terminal of the tab has shown."""
        path = self.terminal / f"{title}.ekran"
        return path.read_bytes().decode(errors="replace") if path.exists() else ""

    def type(self, title: str, text: str) -> None:
        """Types text into the tab ("\\x03": Ctrl+C)."""
        with (self.terminal / "yaz").open("w") as typed:
            typed.write(json.dumps([title, text]) + "\n")

    def terminal_calls(self) -> list[dict]:
        path = self.terminal / "cagrilar.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def leaders(self) -> set[int]:
        """The stand-in terminal's server and the first processes of its tabs, each the leader of a session."""
        path = self.terminal / "oturumlar"
        return {int(line) for line in path.read_text().split()} if path.exists() else set()

    def terminal_runs(self) -> bool:
        """Whether the stand-in terminal or a tab of it still runs: a window is open."""
        return any(runs(pid) for pid in self.leaders())

    def break_down(self) -> None:
        """The window breaks down, as Terminator did (Adım 34): its server dies, the terminals of the tabs with it."""
        os.kill(int((self.terminal / "sunucu").read_text()), signal.SIGKILL)
        wait_for(lambda: not self.terminal_runs())

    def other_program(self, path: Path, log: Path) -> subprocess.Popen:
        """A program sim-baslat did not start, in a session of its own; stopped at the end of the test."""
        process = subprocess.Popen([str(fake_program(path, log))], stdout=subprocess.DEVNULL, start_new_session=True)
        self.others.append(process)
        wait_for(lambda: calls(log) == [""])
        return process

    def gazebo(self, *args: str, env: Mapping[str, str] | None = None, cwd: Path | None = None) -> int:
        """A Gazebo sim-baslat's window did not start (start_gazebo), stopped at the end of the test; its pid."""
        process = start_gazebo(self.gz, self.gz_log, args, env, cwd)
        self.others.append(process)
        return process.pid

    def stop(self) -> None:
        """Ends whatever the test left: the stand-in terminal, every process of its tabs (also those that outlived
        them: they keep the session), the other programs."""
        leaders = self.leaders()
        for entry in Path("/proc").iterdir():
            if entry.name.isdigit() and session_of(int(entry.name)) in leaders:
                with suppress(ProcessLookupError):
                    os.kill(int(entry.name), signal.SIGKILL)
        for process in self.others:
            process.kill()
            process.wait()


@pytest.fixture
def sim(tmp_path: Path, system_without_terminals: Path) -> Iterator[Sim]:
    made = Sim(tmp_path, system_without_terminals)
    yield made
    made.stop()


def test_sim_baslat_opens_one_gnome_terminal_window_with_the_four_tabs(sim):
    sim.gnome_terminal()
    # called in a tab of GNOME Terminal (the user's terminal, a tab of the same server): the new tabs go into a window
    # of their own all the same
    user = sim.call_terminal("--window", "--title=kullanici", "--print-environment", "--", "sleep", "60")
    assert (user.returncode, user.stderr) == (0, "")
    in_tab = dict(line.split("=", 1) for line in user.stdout.splitlines())
    assert set(in_tab) == {"GNOME_TERMINAL_SERVICE", "GNOME_TERMINAL_SCREEN"}
    started = time.monotonic()
    result = sim.run("sim-baslat", "orman", env=in_tab)
    assert (result.returncode, result.stdout, result.stderr) == (0, OPENED, "")
    assert time.monotonic() - started < 5  # it returned: the tabs run on in GNOME Terminal's server
    assert (sim.folder / "pencere.log").read_text() == ""
    # a call a tab: a new window with SIM (without the user's tab: not its profile), then the others into the window of
    # SIM, named by the server and SIM's tab (--print-environment); no --load-config, nor two tabs in a call: GNOME
    # Terminal 3.52 leaves their --wait unset and stops ("Can only use --wait once", Adım 35)
    tabs = [
        tab for tab in json.loads((sim.terminal / "gnome-terminal.json").read_text()) if tab["title"] != "kullanici"
    ]
    pencere_sh = str(sim.repo / "tez" / "sim" / "pencere.sh")
    names = ["SIM", "YON", "KONUM", "KOMUT"]
    # the server: the caller's, the same the first call named
    seen = {
        "SIM_PENCERE_KLASOR": str(sim.folder),
        "SHELL": "/bin/bash",
        "GNOME_TERMINAL_SERVICE": in_tab["GNOME_TERMINAL_SERVICE"],
    }
    assert [(call["arguments"], call["environment"]) for call in sim.terminal_calls()[1:]] == [
        (["--window", "--title=SIM", "--print-environment", "--", pencere_sh, "sekme", "SIM"], seen),
        *(
            (
                ["--tab", f"--title={title}", "--print-environment", "--", pencere_sh, "sekme", name],
                seen | {"GNOME_TERMINAL_SCREEN": tabs[0]["screen"]},
            )
            for title, name in zip(TITLES[1:], names[1:], strict=True)
        ),
    ]
    assert not (sim.home / ".config").exists()
    # one window of its own, a tab each, KOMUT open (the last one opened); nothing of the looks: the tabs have the
    # user's own profile
    assert [(tab["window"], tab["title"], tab["active"]) for tab in tabs] == [
        (2, title, title == "KOMUT") for title in TITLES
    ]
    assert [tab["argv"] for tab in tabs] == [[pencere_sh, "sekme", name] for name in names]
    # each tab calls itself by its title
    for title in TITLES:
        wait_for(lambda title=title: f"\x1b]0;{title}\x07" in sim.screen(title))
    # the three programs start at once (sim-yon and sim-konum wait for PX4 themselves), with the world named
    wait_for(lambda: sim.logs() == [["orman"], ["--dunya orman"], ["--dunya orman"]])
    for title, program in zip(TITLES, TAB_PROGRAMS, strict=False):
        assert f"sahte {program} çalışıyor" in sim.screen(title)
    # the hints in KOMUT
    hint = sim.screen("KOMUT")
    for words in ("sim-kalk", "sim-in", "sim-rota takip_testi", "sim-dur", "sim-kare", "sim-kayit", "sim-kapat"):
        assert words in hint
    assert "Sekmeler: bir sekmeyi pencereden dışarı sürükleyin, ayrı pencere olur" in hint
    assert "Super + ← ya da → pencereyi ekranın sol ya da sağ yarısına oturtur." in hint
    assert "Kopyala: Ctrl+Shift+C · Yapıştır: Ctrl+Shift+V (ya da sağ tık" in hint


def config_of_tabs(path: Path, commands: Sequence[str | None]) -> Path:
    """A --load-config file of one window, a tab for each command (None: a tab without Command), the last one open:
    as sim-baslat wrote it in Adım 34."""
    names = [f"S{number}" for number in range(len(commands))]
    lines = ["[GNOME Terminal Configuration]", "Version=1", "CompatVersion=1", "Windows=pencere;", ""]
    lines += ["[pencere]", f"Terminals={''.join(f'{name};' for name in names)}", f"ActiveTerminal={names[-1]}"]
    for name, command in zip(names, commands, strict=True):
        lines += ["", f"[{name}]", f"Title={name}", *([f"Command={command}"] if command else [])]
    path.write_text("\n".join(lines) + "\n")
    return path


GNOME_TERMINAL_3_52 = "# Failed to parse arguments: Can only use --wait once\n"


@pytest.mark.parametrize(
    ("arguments", "said"),
    [
        # sim-baslat's call of Adım 34, which GNOME Terminal 3.52 refused on the user's computer; also with tabs of no
        # Command: what counts is the number of tabs
        (["--load-config={four}"], GNOME_TERMINAL_3_52),
        (["--load-config={two}"], GNOME_TERMINAL_3_52),
        (["--tab", "--tab", "--tab", "--", "true"], GNOME_TERMINAL_3_52),
        # one tab of an unset --wait: the real client may wait for it or not; the stand-in stops
        (["--load-config={one}"], "# sahte gnome-terminal: bu çağrıda --wait'i ilklenmemiş bir sekme var"),
        (["--window", "--tab", "--", "true"], "# sahte gnome-terminal: bu çağrıda --wait'i ilklenmemiş bir sekme var"),
        (["--window", "--wait", "--", "true"], "# sahte gnome-terminal: --wait taklit edilmiyor\n"),
    ],
)
def test_the_stand_in_stops_where_gnome_terminal_3_52_does(sim, arguments, said):
    """GNOME Terminal 3.52 leaves unset the --wait of the tabs of a --load-config file and of each --tab after the
    first tab of a call (src/terminal-options.cc: initial_tab_new); with more than one it stops, before it opens
    anything. The stand-in does the same, so that a test fails where the real terminal would."""
    pytest.importorskip("gi.repository.GLib")
    sim.gnome_terminal()
    tab = "bash -c 'exec \"$SIM_PENCERE_SH\" sekme SIM'"
    files = {
        "four": config_of_tabs(sim.tmp / "dort.config", [tab] * 4),
        "two": config_of_tabs(sim.tmp / "iki.config", [None, None]),
        "one": config_of_tabs(sim.tmp / "bir.config", [tab]),
    }
    words = [word.format(**files) for word in arguments]
    result = sim.call_terminal(*words)
    assert (result.returncode, result.stdout) == (1, "")
    assert result.stderr.startswith(said) and result.stderr.count("\n") == 1
    assert not (sim.terminal / "sunucu").exists() and not (sim.terminal / "sekmeler.json").exists()


@pytest.mark.parametrize(
    ("exit_code", "said"),
    [
        (1, GNOME_TERMINAL_3_52.strip()),  # what sim-baslat met in Adım 34
        # GNOME Terminal ends with 0 when its server could not make the tab (src/terminal.cc, handle_options)
        (0, "# Error creating terminal: Failed to get screen from object path /org/gnome/Terminal/screen/1"),
    ],
)
def test_sim_baslat_says_what_gnome_terminal_wrote_when_the_window_does_not_open(sim, exit_code, said):
    sim.gnome_terminal(before=f"echo '{said}' >&2\nexit {exit_code}\n")
    result = sim.run("sim-baslat")
    assert (result.returncode, result.stderr) == (1, "")
    assert result.stdout == (
        f"HATA: GNOME Terminal penceresi açılamadı. Yazdıkları ({sim.folder}/pencere.log):\n{said}\n" + SEPARATELY
    )
    assert sim.logs() == [[], [], []]


def test_sim_baslat_stops_at_a_tab_that_does_not_open(sim):
    """KONUM does not open (GNOME Terminal says so and ends with 0): KOMUT is not asked for; SIM and YÖN, which run,
    are named, and sim-kapat closes them."""
    said = "# Error creating terminal: Failed to get screen from object path /org/gnome/Terminal/screen/1"
    sim.gnome_terminal(before=f'case "$*" in *" sekme KONUM") echo \'{said}\' >&2; exit 0 ;; esac\n')
    result = sim.run("sim-baslat", "orman")
    assert (result.returncode, result.stderr) == (1, "")
    assert result.stdout == (
        f"HATA: GNOME Terminal penceresinin KONUM sekmesi açılamadı. Yazdıkları ({sim.folder}/pencere.log):\n{said}\n"
        "Açılan sekmeler (SIM, YÖN) ve programları açık kaldı; kapatmak için: sim-kapat\n" + SEPARATELY
    )
    assert [call["arguments"][-1] for call in sim.terminal_calls()] == ["SIM", "YON"]
    tabs = json.loads((sim.terminal / "gnome-terminal.json").read_text())
    assert [(tab["window"], tab["title"]) for tab in tabs] == [(1, "SIM"), (1, "YÖN")]
    wait_for(lambda: sim.logs() == [["orman"], ["--dunya orman"], []])
    result = sim.run("sim-kapat")
    assert (result.returncode, result.stdout, result.stderr) == (0, CLOSING, "")
    wait_for(lambda: not sim.terminal_runs())
    assert sim.logs() == [["orman", *SUMMARY], ["--dunya orman", *SUMMARY], []]


def test_the_tabs_record_their_shells_and_their_programs(sim):
    sim.gnome_terminal()
    sim.start()
    wait_for(lambda: all(log == [""] for log in sim.logs()))
    leaders = json.loads((sim.terminal / "sekmeler.json").read_text())
    for tab, title in zip(["SIM", "YON", "KONUM", "KOMUT"], TITLES, strict=True):
        pid, start = (sim.folder / f"{tab}.kabuk").read_text().split()
        assert int(pid) == leaders[title]  # the process the terminal started for the tab
        assert start == (Path("/proc") / pid / "stat").read_text().rsplit(")", 1)[1].split()[19]
    # the program: its own pid (the subshell that became it), in the process group of the tab's session
    for tab, title, program in zip(["SIM", "YON", "KONUM"], TITLES, TAB_PROGRAMS, strict=False):
        pid, _, group = (sim.folder / f"{tab}.program").read_text().split()
        assert pid == (sim.tmp / f"{program}.log.pid").read_text().strip()
        assert int(group) == leaders[title]
    assert not (sim.folder / "KOMUT.program").exists()


def test_a_tab_keeps_the_output_of_its_program_when_it_ends(sim):
    # a ~/.bashrc as Ubuntu's: it writes its own title into the prompt, and one more before it
    (sim.home / ".bashrc").write_text(
        "PS1='\\[\\e]0;kullanici@bilgisayar: \\w\\a\\]\\u@\\h:\\w\\$ '\n"
        "PROMPT_COMMAND='printf \"\\033]0;%s\\007\" baska-baslik'\n"
    )
    sim.gnome_terminal()
    sim.start("orman")
    wait_for(lambda: all(sim.logs()))
    sim.type("SIM", "\x03")
    again = "sim-ac orman kapandı. Yeniden başlatmak için burada: sim-ac orman"
    wait_for(lambda: again in sim.screen("SIM"))
    assert sim.logs() == [["orman", *SUMMARY], ["--dunya orman"], ["--dunya orman"]]  # only SIM got it
    assert "sim-yon" not in sim.screen("SIM")  # sim-yon may go on: it does not keep PX4 from opening Gazebo
    assert not (sim.folder / "SIM.program").exists()
    # a shell under it, with the user's ~/.bashrc; the title of the tab stays SIM
    sim.type("SIM", "echo yazildi-$((40 + 2))\n")
    wait_for(lambda: "yazildi-42" in sim.screen("SIM") and sim.screen("SIM").endswith("\x1b]0;SIM\x07"))
    titles = re.findall("\x1b\\]0;([^\x07]*)\x07", sim.screen("SIM"))
    assert "baska-baslik" in titles and any(title.startswith("kullanici@bilgisayar: ") for title in titles)
    assert titles[-1] == "SIM"
    # sim-kapat typed there: the other programs get Ctrl+C; its own tab (the first one) is closed last
    sim.type("SIM", f"{command_of(sim.repo, 'sim-kapat')}\n")
    wait_for(lambda: not sim.terminal_runs())
    assert sim.logs() == [["orman", *SUMMARY], ["--dunya orman", *SUMMARY], ["--dunya orman", *SUMMARY]]


def test_sim_baslat_run_again_opens_no_second_window(sim):
    sim.gnome_terminal()
    sim.start()
    wait_for(lambda: all(log == [""] for log in sim.logs()))
    result = sim.run("sim-baslat", "orman")
    assert (result.returncode, result.stderr) == (0, "")
    assert result.stdout == (
        "Sim zaten açık (GNOME Terminal penceresinde); kapatmak için: sim-kapat\n"
        'Not: "orman" kullanılmadı, açık sim değişmedi. Onunla açmak için: sim-kapat, sonra sim-baslat orman\n'
    )
    assert len(sim.terminal_calls()) == 4  # those of the window
    assert sim.logs() == [[""], [""], [""]]


def test_sim_kapat_sends_ctrl_c_to_its_programs_only_then_closes_the_window(sim):
    sim.gnome_terminal()
    sim.start()
    wait_for(lambda: all(log == [""] for log in sim.logs()))
    # a program typed into KOMUT, and a program of the same name as one of the sim's that sim-baslat did not start
    typed = fake_program(sim.tmp / "uzun", sim.tmp / "uzun.log")
    sim.type("KOMUT", f"{typed}\n")
    wait_for(lambda: calls(sim.tmp / "uzun.log") == [""])
    other = sim.other_program(sim.tmp / "baska" / "sim-yon", sim.tmp / "baska.log")
    result = sim.run("sim-kapat")
    assert (result.returncode, result.stdout, result.stderr) == (0, CLOSING, "")
    # each got Ctrl+C and the time for its summary before the window closed
    assert sim.logs() == [["", *SUMMARY]] * 3
    assert calls(sim.tmp / "uzun.log") == ["", *SUMMARY]
    wait_for(lambda: not sim.terminal_runs())
    assert other.poll() is None and calls(sim.tmp / "baska.log") == [""]
    assert sorted(path.name for path in sim.folder.iterdir()) == ["ayar", "pencere.log"]
    # nothing to close any more; a new window opens again
    result = sim.run("sim-kapat")
    assert (result.returncode, result.stdout) == (0, NO_SIM)
    assert sim.run("sim-baslat").stdout == OPENED


def test_sim_kapat_closes_the_window_also_when_a_program_goes_on(sim):
    fake_program(command_of(sim.repo, "sim-yon"), sim.tmp / "sim-yon.log", ends_on_ctrl_c=False)
    sim_kapat = command_of(sim.repo, "sim-kapat")
    text = sim_kapat.read_text()
    assert "\nWAIT=10  # [s]" in text
    sim_kapat.write_text(text.replace("\nWAIT=10  # [s]", "\nWAIT=1  # [s]"))  # the test waits 1 s, not 10
    sim.gnome_terminal()
    sim.start()
    wait_for(lambda: all(log == [""] for log in sim.logs()))
    result = sim.run("sim-kapat")
    assert result.returncode == 0
    assert "\nNOT: 1 saniye içinde kapanmayan program(lar) pencereyle birlikte kapatılıyor: YÖN\n" in result.stdout
    wait_for(lambda: not sim.terminal_runs())
    assert sim.log("sim-yon") == ["", "Ctrl+C", "HUP"]  # closed with its terminal, as by the window's X
    assert sim.logs()[0::2] == [["", *SUMMARY]] * 2


def test_sim_kapat_typed_into_komut_closes_the_window_soon(sim):
    sim.gnome_terminal()
    sim.start()
    wait_for(lambda: all(log == [""] for log in sim.logs()))
    started = time.monotonic()
    sim.type("KOMUT", f"{command_of(sim.repo, 'sim-kapat')}\n")
    # soon: it sends no Ctrl+C into its own tab, nor waits for itself (that would be 10 s)
    wait_for(lambda: not sim.terminal_runs(), seconds=5)
    assert time.monotonic() - started < 5
    assert "Programlara Ctrl+C gönderildi" in sim.screen("KOMUT")
    assert sim.logs() == [["", *SUMMARY]] * 3


def test_sim_kapat_is_not_fooled_by_old_or_wrong_records(sim):
    """Records of a window that is gone: a pid that another process has now (another start time), a pid no process
    has, a broken line. sim-kapat signals none of them, says there is no sim and removes them."""
    sleeper = subprocess.Popen(["sleep", "60"], start_new_session=True)
    sim.others.append(sleeper)
    start = int((Path("/proc") / str(sleeper.pid) / "stat").read_text().rsplit(")", 1)[1].split()[19])
    sim.folder.mkdir(mode=0o700)
    records = {
        "SIM.kabuk": f"{sleeper.pid} {start + 1}",
        "YON.program": f"{sleeper.pid} {start - 1} {sleeper.pid}",
        "KONUM.program": "4194999 12 4194999",  # above the highest pid of Linux (4194304)
        "KOMUT.kabuk": "bozuk satır",
    }
    for name, line in records.items():
        (sim.folder / name).write_text(line + "\n")
    result = sim.run("sim-kapat")
    assert (result.returncode, result.stdout, result.stderr) == (0, NO_SIM, "")
    time.sleep(0.2)
    assert sleeper.poll() is None
    assert list(sim.folder.iterdir()) == []
    # neither do they keep sim-baslat from opening
    for name, line in records.items():
        (sim.folder / name).write_text(line + "\n")
    sim.gnome_terminal()
    assert sim.start().stdout == OPENED
    assert sleeper.poll() is None


def test_sim_kapat_without_a_sim(sim):
    result = sim.run("sim-kapat")
    assert (result.returncode, result.stdout, result.stderr) == (0, NO_SIM, "")
    assert not sim.folder.exists()


def test_without_gnome_terminal_sim_baslat_says_to_use_separate_terminals(sim):
    result = sim.run("sim-baslat")
    assert (result.returncode, result.stderr) == (1, "")
    assert (
        result.stdout == "HATA: GNOME Terminal (gnome-terminal) kurulu değil: sim-baslat pencere açamaz.\n" + SEPARATELY
    )
    assert not sim.folder.exists()


def test_without_a_graphical_session_sim_baslat_opens_nothing(sim):
    sim.gnome_terminal()
    result = sim.run("sim-baslat", env={"DISPLAY": "", "WAYLAND_DISPLAY": ""})
    assert result.returncode == 1
    assert result.stdout == "HATA: grafik oturum yok (DISPLAY ve WAYLAND_DISPLAY boş): sim-baslat pencere açamaz.\n" + (
        SEPARATELY
    )
    assert sim.terminal_calls() == []


def test_sim_baslat_does_not_use_a_run_folder_that_is_not_its_own(sim):
    elsewhere = sim.tmp / "baskasinin"
    elsewhere.mkdir()
    sim.folder.symlink_to(elsewhere)
    sim.gnome_terminal()
    result = sim.run("sim-baslat")
    assert result.returncode == 1
    assert result.stdout.startswith(f"HATA: {sim.folder} sizin klasörünüz değil ya da bir kısayol")
    assert sim.terminal_calls() == [] and list(elsewhere.iterdir()) == []


def test_pencere_sh_is_run_by_the_window_only(sim):
    result = run(sim.repo / "tez" / "sim" / "pencere.sh", home=sim.home)
    assert result.returncode == 1
    assert result.stdout.startswith("Kullanım: pencere.sh sekme <SIM|YON|KONUM|KOMUT>\n")


# --- The Gazebo of sim-baslat's window --------------------------------------------------------------------------------


def test_sim_kapat_closes_the_gazebo_of_sim_ac_with_the_window(sim):
    sim.real_sim_ac()
    sim.gnome_terminal()
    sim.start()
    wait_for(lambda: len(gazebo_events(sim.gz_log)) == 2)
    gazebo = list(gazebo_events(sim.gz_log))
    result = sim.run("sim-kapat")
    assert (result.returncode, result.stdout, result.stderr) == (0, CLOSING, "")
    assert not any(runs(pid) for pid in gazebo)
    events = gazebo_events(sim.gz_log)
    assert all(events[pid][1] == "INT" for pid in gazebo)  # Ctrl+C, as in its own terminal
    wait_for(lambda: not sim.terminal_runs())


def test_gazebo_closes_when_the_window_breaks_down(sim):
    """The window broke down (Terminator, Adım 34): the tabs got SIGHUP from the system, PX4 ended, Gazebo did not;
    the drone, without its autopilot, went on with the last motor commands. Now sim-ac closes Gazebo."""
    sim.real_sim_ac()
    sim.gnome_terminal()
    sim.start()
    wait_for(lambda: len(gazebo_events(sim.gz_log)) == 2)
    gazebo = list(gazebo_events(sim.gz_log))
    other = sim.gazebo("sim", "--verbose=1", "-r", "-s", str(sim.world))  # the same world, another sim's
    sim_ac = int((sim.folder / "SIM.program").read_text().split()[0])
    sim.break_down()
    wait_for(lambda: not any(runs(pid) for pid in gazebo) and not runs(sim_ac))
    events = gazebo_events(sim.gz_log)
    assert all(events[pid][1:] == ["INT"] for pid in gazebo)  # by sim-ac: SIGHUP does not end it
    wait_for(lambda: sim.log("sim-yon")[-1:] == sim.log("sim-konum")[-1:] == ["HUP"])  # their terminals went
    assert runs(other) and len(events[other]) == 1
    assert sim.run("sim-kapat").stdout == NO_SIM


def test_sim_kapat_closes_a_gazebo_the_window_left_behind(sim):
    """sim-ac could not close its Gazebo (killed), then the window broke down: the records are half written (no
    SIM.program, the tabs' shells gone). sim-kapat finds the Gazebo by the mark of the window and its world."""
    sim.real_sim_ac()
    sim.gnome_terminal()
    sim.start()
    wait_for(lambda: len(gazebo_events(sim.gz_log)) == 2)
    gazebo = list(gazebo_events(sim.gz_log))
    os.kill(int((sim.folder / "SIM.program").read_text().split()[0]), signal.SIGKILL)
    wait_for(lambda: not (sim.folder / "SIM.program").exists())
    sim.break_down()
    time.sleep(0.5)
    assert all(runs(pid) for pid in gazebo)
    result = sim.run("sim-kapat")
    assert (result.returncode, result.stderr) == (0, "")
    assert said_pids(result.stdout, LEFT_BEHIND) == set(gazebo)
    assert result.stdout.endswith("; kapatılıyor.\nGazebo kapandı.\n")
    assert not any(runs(pid) for pid in gazebo)
    assert sim.run("sim-kapat").stdout == NO_SIM


def test_sim_kapat_closes_only_the_gazebo_of_the_window(sim):
    """What is left of a window that is gone (an old record, no SIM.program), and Gazebos that are not its own."""
    sim.folder.mkdir(mode=0o700)
    (sim.folder / "SIM.kabuk").write_text("4194999 12\n")
    mark = {"SIM_PENCERE_KLASOR": str(sim.folder)}
    left = [
        sim.gazebo("sim", "--verbose=1", "-r", "-s", str(sim.world), env=mark),
        sim.gazebo("sim", "-g", env=mark),
        sim.gazebo("sim", "-r", "-s", "duz_alan.sdf", env=mark, cwd=sim.world.parent),  # the world from its folder
    ]
    elsewhere = sim.tmp / "baska" / "duz_alan.sdf"
    elsewhere.parent.mkdir()
    elsewhere.write_text("<sdf/>")
    px4_world = sim.world.parent / "default.sdf"
    px4_world.write_text("<sdf/>")
    others = [
        sim.gazebo("sim", "--verbose=1", "-r", "-s", str(sim.world)),  # another sim's: not from the window
        sim.gazebo("sim", "-g", env={"SIM_PENCERE_KLASOR": str(sim.tmp / "baska")}),  # another window's
        sim.gazebo("sim", "-r", "-s", str(elsewhere), env=mark),  # not a world of the repository
        sim.gazebo("topic", "-e", "-t", "/world/duz_alan/clock", env=mark),  # gz, but not Gazebo
        sim.gazebo("service", "-s", str(sim.world), env=mark),  # gz, not Gazebo, with -s (as PX4's gz service -s ...)
        sim.gazebo("sim", "--versions", env=mark),  # gz sim, but neither a world nor the window
        sim.gazebo("sim", "-r", "-s", str(px4_world), env=mark),  # a world of PX4's own, not of tez/sim
    ]
    result = sim.run("sim-kapat")
    assert (result.returncode, result.stderr) == (0, "")
    assert said_pids(result.stdout, LEFT_BEHIND) == set(left)
    assert result.stdout.endswith("; kapatılıyor.\nGazebo kapandı.\n")
    events = gazebo_events(sim.gz_log)
    assert not any(runs(pid) for pid in left) and all(events[pid][1:] == ["INT"] for pid in left)
    assert all(runs(pid) and len(events[pid]) == 1 for pid in others)
    assert list(sim.folder.iterdir()) == []
    assert sim.run("sim-kapat").stdout == NO_SIM
