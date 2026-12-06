"""gz-transport's queues (ram_0612, 06.12): ZeroMQ keeps up to 1000 messages a connection by default, at the sender
(GZ_TRANSPORT_SNDHWM) and at the receiver (GZ_TRANSPORT_RCVHWM). A 1920x1080 frame of the camera is 6.2 MB, so one
subscriber that fell behind filled 13 GiB in about a minute. Every script of tez/sim and the gz server started by PX4
get sim_ortak.GZ_QUEUE_LIMIT messages unless the user has set the variables."""

import os
import re
import subprocess
import sys
from pathlib import Path

import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent
AIRFRAME = SIM / "airframes" / "22001_gz_x500_kamera_35"
VARIABLES = ("GZ_TRANSPORT_SNDHWM", "GZ_TRANSPORT_RCVHWM")


def without_variables(**extra: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in VARIABLES}
    env.update(extra)
    return env


def test_the_limit_and_the_names() -> None:
    # 50 messages: 1.7 s of the 30 Hz camera, at most ~310 MB a connection at 1920x1080
    assert sim_ortak.GZ_QUEUE_LIMIT == 50
    assert sim_ortak.GZ_QUEUE_VARIABLES == VARIABLES


def test_only_what_the_user_has_not_set() -> None:
    env = {"GZ_TRANSPORT_SNDHWM": "200"}
    sim_ortak.limit_gz_queues(env)
    assert env == {"GZ_TRANSPORT_SNDHWM": "200", "GZ_TRANSPORT_RCVHWM": "50"}
    env = {"GZ_TRANSPORT_RCVHWM": ""}  # empty: gz-transport would take its own 1000
    sim_ortak.limit_gz_queues(env)
    assert env == {"GZ_TRANSPORT_SNDHWM": "50", "GZ_TRANSPORT_RCVHWM": "50"}


def run_importing_sim_ortak(env: dict[str, str]) -> str:
    """What a script started from a terminal has once it has imported sim_ortak (before its first Node())."""
    code = "import os, sim_ortak; print(os.environ.get('GZ_TRANSPORT_SNDHWM'), os.environ.get('GZ_TRANSPORT_RCVHWM'))"
    return subprocess.run(
        [sys.executable, "-c", code], cwd=SIM, env=env, capture_output=True, text=True, check=True
    ).stdout.strip()


def test_importing_sim_ortak_sets_them() -> None:
    assert run_importing_sim_ortak(without_variables()) == "50 50"
    assert run_importing_sim_ortak(without_variables(GZ_TRANSPORT_SNDHWM="7")) == "7 50"


def test_every_script_with_a_gz_node_imports_sim_ortak_at_the_top() -> None:
    # gz-transport reads the variables when the first Node() of the process is made (measured 06.12 with a getenv
    # trace), not when it is imported: an import of sim_ortak at the top of the script comes before every Node()
    scripts = [p for p in sorted(SIM.glob("*.py")) if "gz.transport13" in p.read_text()]
    assert len(scripts) >= 8
    for script in scripts:
        text = script.read_text()
        assert re.search(r"^(from sim_ortak import|import sim_ortak)", text, re.MULTILINE), script.name


def airframe_lines() -> str:
    return "\n".join(line for line in AIRFRAME.read_text().splitlines() if "GZ_TRANSPORT_" in line)


def run_airframe_lines(env: dict[str, str]) -> str:
    """PX4's rcS reads the airframe in its sh before px4-rc.gzsim starts gz sim (and gz sim -g): the lines with the
    variables, then a program started after them as gz sim is."""
    script = airframe_lines() + "\nexec env"
    out = subprocess.run(["sh", "-c", script], env=env, capture_output=True, text=True, check=True).stdout
    found = dict(line.split("=", 1) for line in out.splitlines() if line.startswith("GZ_TRANSPORT_"))
    return f"{found.get('GZ_TRANSPORT_SNDHWM')} {found.get('GZ_TRANSPORT_RCVHWM')}"


def test_the_airframe_gives_them_to_the_gz_server_started_by_px4() -> None:
    limit = sim_ortak.GZ_QUEUE_LIMIT
    for name in VARIABLES:
        assert f'export {name}="${{{name}:-{limit}}}"' in airframe_lines()
    assert run_airframe_lines(without_variables()) == "50 50"
    assert run_airframe_lines(without_variables(GZ_TRANSPORT_RCVHWM="300")) == "50 300"
