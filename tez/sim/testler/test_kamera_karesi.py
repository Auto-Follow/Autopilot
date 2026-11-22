"""kamera_karesi.py: the frame it saves, a frame of the same time that is saved next to an earlier one (also when
several are saved at the same moment), and a frame that cannot be saved."""

import errno
import os
import sys
import threading
from pathlib import Path

import cv2  # the script runs with the Python of .venv-tez, which has OpenCV
import numpy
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


def full_frame(t: float) -> tuple[object, numpy.ndarray]:
    """A frame of the size of the camera of the drone (2304 x 1296), and its picture as red-green-blue rows."""
    u, v = numpy.meshgrid(numpy.arange(sahte.WIDTH), numpy.arange(sahte.HEIGHT))
    picture = numpy.stack([(7 * u + 13 * v + 50 * c) % 256 for c in range(3)], axis=-1).astype(numpy.uint8)
    message = sahte.image(t)
    message.width, message.height, message.data = sahte.WIDTH, sahte.HEIGHT, picture.tobytes()
    return message, picture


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


def test_frames_saved_at_the_same_moment_do_not_overwrite_each_other(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """v1 (f1 0025): three kamera_karesi.py started together got the same first frame at the same moment, and all
    three wrote kare_6.436.png over each other. Here three runs (threads; the folder sees the same as with three
    processes) get a frame of the real size at the same moment."""
    message, picture = full_frame(6.436)
    together = threading.Barrier(3)

    def answer(message_type: type, topic: str, callback: object) -> None:
        together.wait(10)  # Gazebo hands the frame to all three at once
        callback(message)

    monkeypatch.setattr(kamera_karesi, "Node", lambda: FakeNode(answer))
    monkeypatch.setattr(sys, "argv", ["kamera_karesi.py", "--klasor", str(tmp_path)])
    codes: list[int] = []
    runs = [threading.Thread(target=lambda: codes.append(kamera_karesi.main())) for _ in range(3)]
    for run in runs:
        run.start()
    for run in runs:
        run.join(30)
    assert codes == [0, 0, 0]
    names = sorted(path.name for path in tmp_path.iterdir())
    assert names == ["kare_6.436.png", "kare_6.436_2.png", "kare_6.436_3.png"]
    for name in names:  # each one whole: none was cut short by another one writing into it
        saved = cv2.cvtColor(cv2.imread(str(tmp_path / name)), cv2.COLOR_BGR2RGB)
        assert numpy.array_equal(saved, picture)
    out = capsys.readouterr().out
    assert sorted(line for line in out.splitlines() if line.startswith("Kaydedildi: ")) == [
        f"Kaydedildi: {tmp_path / name}" for name in names
    ]


@pytest.mark.skipif(os.geteuid() == 0, reason="root can write into any folder")
def test_a_folder_that_cannot_be_written_is_reported(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    folder = tmp_path / "salt_okunur"
    folder.mkdir()
    folder.chmod(0o555)
    try:
        assert take(monkeypatch, folder) == 1
        assert list(folder.iterdir()) == []
    finally:
        folder.chmod(0o755)
    out = capsys.readouterr().out
    assert f"Kare kaydedilemedi: {folder / 'kare_12.345.png'}\nKlasör yazılabilir mi, diskte yer var mı?" in out


def test_a_full_disk_leaves_no_half_frame(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """The file is made, but the disk fills up while it is written: it is removed again, not left half written."""

    class FullDisk:
        def __init__(self, file: object) -> None:
            self.file = file

        def __enter__(self) -> "FullDisk":
            return self

        def __exit__(self, *_: object) -> None:
            self.file.close()

        def write(self, data: bytes) -> int:
            self.file.write(bytes(data)[:100])
            raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))

    monkeypatch.setattr(kamera_karesi, "open", lambda path, mode: FullDisk(open(path, mode)), raising=False)
    assert take(monkeypatch, tmp_path) == 1
    assert list(tmp_path.iterdir()) == []
    assert f"Kare kaydedilemedi: {tmp_path / 'kare_12.345.png'}" in capsys.readouterr().out


def test_a_frame_of_another_pixel_format_is_refused(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    assert take(monkeypatch, tmp_path, pixel_format=0) == 1
    assert "Beklenmeyen piksel biçimi: 0" in capsys.readouterr().out
    assert not list(tmp_path.iterdir())
