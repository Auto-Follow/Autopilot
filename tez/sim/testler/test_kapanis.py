"""How the scripts that listen to Gazebo until they are stopped end: with os._exit, after the last things were done.
Python itself must not be shut down: the thread of gz-transport may be in a callback, and Python would end that thread
in a way that aborts the whole process ("terminate called without an active exception"). Whether it aborts is a race,
so here it is tested how the script ends, not whether it aborted."""

import ast
import io
import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

import gz.transport13
import pytest
from pymavlink import mavutil

import sahte
import sim_ortak
from sahte import SahteSim

FOLDER = Path(sim_ortak.__file__).resolve().parent


class Left(BaseException):
    """The script left with os._exit."""

    def __init__(self, code: int) -> None:
        self.code = code


class Screen(io.StringIO):
    """A screen that shows only what was flushed (as a file or a pipe)."""

    def __init__(self) -> None:
        super().__init__()
        self.shown = ""

    def flush(self) -> None:
        self.shown = self.getvalue()


def leave(code: int) -> None:
    raise Left(code)


def run(monkeypatch: pytest.MonkeyPatch, script: str, events: list[sahte.Event]) -> tuple[SahteSim, Screen, int]:
    """Runs the script as `python3 <script>` does, until it leaves: the simulation, the screen and the exit code at
    that moment."""
    sim = SahteSim(monkeypatch, gz.transport13, events)
    monkeypatch.setattr(mavutil, "mavlink_connection", sim.connect)
    monkeypatch.setattr(sys, "argv", [script])
    monkeypatch.setattr(os, "_exit", leave)
    screen = Screen()
    monkeypatch.setattr(sys, "stdout", screen)
    with pytest.raises(Left) as left:
        runpy.run_path(str(FOLDER / script), run_name="__main__")
    return sim, screen, left.value.code


# Ctrl+C while the script shares, and (the scripts that talk to PX4, found after 1 s) while it still waits for PX4
@pytest.mark.parametrize(
    ("script", "line", "duration"),
    [
        ("kutu_paylas.py", "Kutu yayını durdu: 61 mesaj yayınlandı.", 2.0),
        ("konum_paylas.py", "Konum paylaşımı durdu.", 2.0),
        ("konum_paylas.py", "Konum paylaşımı durdu.", 0.5),
        ("yon_paylas.py", "Yön paylaşımı durdu: ", 2.0),
        ("yon_paylas.py", "Yön paylaşımı durdu: 0 mesaj gönderildi.", 0.5),
    ],
)
def test_ctrl_c_ends_with_os_exit_after_the_last_things(
    monkeypatch: pytest.MonkeyPatch, script: str, line: str, duration: float
) -> None:
    sim, screen, code = run(monkeypatch, script, sahte.scenario(duration, lambda t: (13.0, 0.0, 1.0)))
    assert code == 0
    assert f"\n{line}" in screen.shown  # the last line is on the screen, not only in the buffer
    if script != "yon_paylas.py":  # sim_yon_paylas publishes nothing in Gazebo
        last = json.loads(sim.node.publishers[sim_ortak.STATUS_TOPIC].messages[-1].data)
        assert (last["status"], last["reason"]) == ("off", "durduruldu")
        assert sim.now - sim.end >= sim_ortak.SEND_WAIT - 1e-9  # ... and has had the time to go out


def test_an_error_ends_with_os_exit_too(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """The port of PX4's link is taken by another program: the error comes while Gazebo is listened to already."""

    def taken(*_: object, **__: object) -> None:
        raise OSError("Address already in use")

    monkeypatch.setattr(SahteSim, "connect", taken)
    sim, _, code = run(monkeypatch, "yon_paylas.py", sahte.scenario(1.0, lambda t: (13.0, 0.0, 1.0)))
    assert code == 1
    assert sim.node.callbacks  # listened to
    assert capsys.readouterr().err.endswith("OSError: Address already in use\n")


@pytest.mark.parametrize(
    ("body", "code", "out", "error"),
    [
        ("print('bitti')", 0, "bitti\n", ""),
        ("print('yarım'); raise ValueError('hata')", 1, "yarım\n", "ValueError: hata\n"),
        ("print('yarım'); raise KeyboardInterrupt", 130, "yarım\n", "KeyboardInterrupt\n"),
        # a second Ctrl+C in the wait after the end
        ("print('bitti'); threading.Timer(0.1, os.kill, (os.getpid(), signal.SIGINT)).start()", 0, "bitti\n", ""),
        ("sys.exit(2)", 2, "Python kapandı\n", ""),  # a wrong option: nothing is listened to yet, Python ends it
    ],
)
def test_run_script_leaves_without_shutting_python_down(body: str, code: int, out: str, error: str) -> None:
    """A process of its own: what it printed is written out, the exit code is Python's, and Python was not shut down
    (else the atexit function would have printed)."""
    program = (
        "import atexit, os, signal, sys, threading\nimport sim_ortak\natexit.register(print, 'Python kapandı')\n"
        "signal.signal(signal.SIGINT, signal.default_int_handler)\n"  # as the scripts do
        f"def main():\n    {body}\nsim_ortak.run_script(main)\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", program], capture_output=True, text=True, env={**os.environ, "PYTHONPATH": str(FOLDER)}
    )
    assert (result.returncode, result.stdout) == (code, out)
    assert result.stderr.endswith(error) and bool(result.stderr) == bool(error)


def test_every_script_that_listens_to_gazebo_leaves_with_os_exit() -> None:
    """A new script with a Node of Gazebo must not end as Python does either: the last statement of its
    `if __name__ == "__main__"` is run_script(main) or os._exit(code)."""
    found = {}
    for path in FOLDER.glob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "from gz.transport13 import" in text:
            block = ast.parse(text).body[-1]
            assert isinstance(block, ast.If) and ast.unparse(block.test) == "__name__ == '__main__'", path.name
            found[path.name] = ast.unparse(block.body[-1])
    assert {"kutu_paylas.py", "konum_paylas.py", "yon_paylas.py", "px4_kopru.py", "kayit.py"} <= found.keys()
    assert {name for name, last in found.items() if last not in ("run_script(main)", "os._exit(code)")} == set()
