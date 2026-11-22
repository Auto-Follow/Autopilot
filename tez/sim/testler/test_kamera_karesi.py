"""kamera_karesi.py: the frame it saves, and a frame of the same time that is saved next to an earlier one."""

import sys
from pathlib import Path

import cv2  # the script runs with the Python of .venv-tez, which has OpenCV
import pytest

import kamera_karesi
import sahte
import sim_ortak
from sahte import FakeNode

TOPIC = sim_ortak.camera_topic(sim_ortak.WORLD, sim_ortak.DRONE, "image")


def take(monkeypatch: pytest.MonkeyPatch, folder: Path, pixel_format: int = 3) -> int:
    """Runs the script once: Gazebo answers its subscription at once with a frame of the time 12.345 s."""

    def answer(message_type: type, topic: str, callback: object) -> None:
        assert topic == TOPIC
        callback(sahte.image(12.345, pixel_format=pixel_format))

    monkeypatch.setattr(kamera_karesi, "Node", lambda: FakeNode(answer))
    monkeypatch.setattr(sys, "argv", ["kamera_karesi.py", "--klasor", str(folder)])
    return kamera_karesi.main()


def test_the_frame_is_saved_as_it_came(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    assert take(monkeypatch, tmp_path) == 0
    saved = cv2.cvtColor(cv2.imread(str(tmp_path / "kare_12.345.png")), cv2.COLOR_BGR2RGB)
    assert saved.shape == (4, 8, 3)  # rows, pixels in a row, red-green-blue
    assert saved.tobytes() == sahte.image(12.345).data


def test_a_frame_of_the_same_time_gets_a_number(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """f1 0025: an earlier frame of the same time (an earlier run of the simulation) is not overwritten."""
    for _ in range(3):
        assert take(monkeypatch, tmp_path) == 0
    names = sorted(path.name for path in tmp_path.iterdir())
    assert names == ["kare_12.345.png", "kare_12.345_2.png", "kare_12.345_3.png"]
    out = capsys.readouterr().out
    assert f"Kaydedildi: {tmp_path / 'kare_12.345_3.png'}" in out


def test_a_frame_of_another_pixel_format_is_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    assert take(monkeypatch, tmp_path, pixel_format=0) == 1
    assert "Beklenmeyen piksel biçimi: 0" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())
