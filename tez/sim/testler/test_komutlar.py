"""The short commands of tez/sim/komutlar (sim-ac, sim-kalk, sim-rota ...) and the part of kur.sh that links them
into ~/.local/bin.

The commands run as programs, against stand-ins: a copy of a command (or of kur.sh) in a small made-up repository
(its own worlds, route files and PX4 build), and small programs in place of make, gz, px4-commander, python3 and
cmake that write down how they were called. Nothing of the simulation, of PX4 or of the real repository is started
or changed. HOME is a temporary folder in every run, so the real ~/.local/bin is never written into.

The Gazebo sim-ac closes is played by fake_make and fake_gz: they behave as PX4's make and gz sim do with signals,
and carry the mark of the test's own sim-ac, which no process of the user has.
"""

import os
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
OWN_HELP = ["sim-ac", "sim-dur", "sim-in", "sim-kalk", "sim-kur", "sim-rota", "sim-test"]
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


def wait_for(condition: Callable[[], bool], seconds: float = 10) -> None:
    """Waits until condition is true: a process starts, or ends after a signal, a moment after it was asked to."""
    end = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < end, "beklenen olmadı"
        time.sleep(0.05)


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

    def other(self, *args: str, env: Mapping[str, str] | None = None, cwd: Path | None = None) -> int:
        """A Gazebo sim-ac did not start (start_gazebo), stopped at the end of the test; its pid."""
        process = start_gazebo(self.gz, self.gz_log, args, env, cwd)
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


def test_sim_ac_finds_its_world_also_when_gazebo_was_given_it_from_its_folder(sim_ac):
    """gz sim ... -s <world> with the world named from Gazebo's own folder (read through /proc/<pid>/cwd) is a Gazebo of
    that world all the same."""
    gazebo = sim_ac.start()
    _, mark = sim_ac.make()
    from_folder = sim_ac.other("sim", "-r", "-s", "duz_alan.sdf", env={"SIM_AC_KIMLIGI": mark}, cwd=sim_ac.world.parent)
    os.killpg(sim_ac.process.pid, signal.SIGHUP)
    assert sim_ac.end() == -signal.SIGHUP
    assert said_pids(sim_ac.output(), "Gazebo hâlâ açık") == {*gazebo, from_folder}
    assert not any(runs(pid) for pid in (*gazebo, from_folder))
    assert gazebo_events(sim_ac.gz_log)[from_folder][1:] == ["INT"]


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
    removed = ["sim-baslat", "sim-kapat"]  # commands that were removed (Adım 36)
    assert not any(command_of(repo_to_set_up, name).exists() for name in removed)
    for name in removed:
        (bin_folder / name).symlink_to(command_of(repo_to_set_up, name))
    (bin_folder / "sim-yon").symlink_to("/old/place/Autopilot/tez/sim/komutlar/sim-yon")  # a clone that was moved
    (bin_folder / "my-tool").symlink_to("/nowhere/my-tool")  # broken, but the user's
    (bin_folder / "my-other-tool").symlink_to(stub(tmp_path / "my-other-tool", "exit 0"))
    result = set_up(repo_to_set_up, tmp_path)
    assert result.returncode == 0
    after = links(bin_folder)
    assert not any(name in after for name in removed)
    assert after["sim-yon"] == str(command_of(repo_to_set_up, "sim-yon"))
    assert after["my-tool"] == "/nowhere/my-tool"
    assert after["my-other-tool"] == str(tmp_path / "my-other-tool")
    for name in removed:
        assert f"kısa komut silindi: {name} (gösterdiği dosya artık yok)\n" in result.stdout
    assert "kısa komut silindi: sim-yon (gösterdiği dosya artık yok)\n" in result.stdout
    assert "my-tool" not in result.stdout


def test_kur_sh_without_a_px4_build_does_nothing(repo_to_set_up, tmp_path):
    (repo_to_set_up / "build" / "px4_sitl_default" / "CMakeCache.txt").unlink()
    result = set_up(repo_to_set_up, tmp_path)
    assert result.returncode == 1
    assert result.stdout.startswith("HATA: PX4 henüz derlenmemiş")
    assert list((tmp_path / "home").iterdir()) == []
