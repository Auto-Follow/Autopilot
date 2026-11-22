#!/usr/bin/env python3
"""Shows that the picture of the drone camera reaches Python code: takes one frame from the running simulation,
turns it into a NumPy array (the form that OpenCV works with), saves it as a PNG file and prints its size and time.
Nothing is detected here; this only shows how to connect to the camera.

Run it while the simulation is running, with the Python of .venv-tez (OpenCV and NumPy are there):

    ~/Desktop/Projects/Auto-Follow/.venv-tez/bin/python kamera_karesi.py   # writes ~/auto_follow_kayitlar/kare_<t>.png
"""

import argparse
import os
import pathlib
import sys
import threading

import cv2
import numpy
from gz.msgs10.image_pb2 import RGB_INT8, Image
from gz.transport13 import Node

from sim_ortak import add_sim_arguments, camera_topic, seconds


def save_new(folder: pathlib.Path, stem: str, data: bytes) -> pathlib.Path:
    """Writes data into a new file <stem>.png in folder, or <stem>_2.png, <stem>_3.png ... if that name is taken,
    and returns its path. A file that is there already is never written into. Raises OSError (with the path of the
    file as its filename) if the file cannot be made or written; a file left half written is removed."""
    number = 1
    while True:
        path = folder / (f"{stem}.png" if number == 1 else f"{stem}_{number}.png")
        # "x" makes the file only if the name is free, in one step. A look first (path.exists()) and a write after
        # it let two copies of this script that got the same frame at the same moment both find the name free, and
        # the second one wrote over the first.
        try:
            file = open(path, "xb")
        except FileExistsError:  # a frame of the same time: from an earlier run of the simulation, or just now
            number += 1
            continue
        try:
            with file:
                file.write(data)
        except OSError as error:
            path.unlink(missing_ok=True)
            error.filename = str(path)
            raise
        return path


def main() -> int:
    """Takes one frame and saves it; 0 if it was saved, 1 if not."""
    parser = argparse.ArgumentParser(description="Dronun kamerasından bir kare alır ve PNG olarak kaydeder.")
    parser.add_argument(
        "--klasor", default=str(pathlib.Path.home() / "auto_follow_kayitlar"), help="karenin kaydedileceği klasör"
    )
    add_sim_arguments(parser, person=False)
    arguments = parser.parse_args()
    topic = camera_topic(arguments.dunya, arguments.dron, "image")

    # Gazebo calls on_image from its own thread for every frame (30 per second); the first one is kept.
    frames: list[Image] = []
    arrived = threading.Event()

    def on_image(message: Image) -> None:
        if not arrived.is_set():
            frames.append(message)
            arrived.set()

    node = Node()
    node.subscribe(Image, topic, on_image)
    print(f"Kare bekleniyor: {topic}", flush=True)
    if not arrived.wait(10):
        print("10 saniyede kare gelmedi: sim çalışıyor mu, dünya ve dron adları doğru mu?")
        return 1
    message = frames[0]
    if message.pixel_format_type != RGB_INT8:
        print(f"Beklenmeyen piksel biçimi: {message.pixel_format_type} (RGB_INT8 bekleniyordu)")
        return 1

    # The frame: rows from the top edge down, in each row the pixels from the left edge, three bytes each
    # (red, green, blue). As an array: picture[v, u] is the pixel u from the left and v from the top.
    picture = numpy.frombuffer(message.data, dtype=numpy.uint8).reshape(message.height, message.width, 3)
    t = seconds(message.header.stamp)  # [s] time of the simulation

    folder = pathlib.Path(arguments.klasor)
    folder.mkdir(parents=True, exist_ok=True)
    # OpenCV keeps the colours as blue, green, red. The PNG is made in memory, then written into a file of its own.
    encoded, png = cv2.imencode(".png", cv2.cvtColor(picture, cv2.COLOR_RGB2BGR))
    if not encoded:
        print("Kare PNG biçimine çevrilemedi.")
        return 1
    try:
        path = save_new(folder, f"kare_{t:.3f}", png.tobytes())
    except OSError as error:
        print(
            f"Kare kaydedilemedi: {error.filename}\nKlasör yazılabilir mi, diskte yer var mı? "
            "Başka bir klasör için --klasor seçeneğini kullanın."
        )
        return 1
    print(f"Kare alındı: {message.width} × {message.height} piksel, sim saati {t:.3f} s")
    print(f"Kaydedildi: {path}")
    return 0


if __name__ == "__main__":
    code = main()
    # Leave without shutting Python down: the thread of gz-transport may be inside on_image with a later frame, and
    # Python ends such a thread in a way that makes C++ call std::terminate ("terminate called without an active
    # exception", exit code 134). The frame is on the disk already; only what was printed has to be written out.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
