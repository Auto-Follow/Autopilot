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
from gz.msgs10.image_pb2 import Image, RGB_INT8
from gz.transport13 import Node


def main():
    parser = argparse.ArgumentParser(description="Dronun kamerasından bir kare alır ve PNG olarak kaydeder.")
    parser.add_argument("--klasor", default=str(pathlib.Path.home() / "auto_follow_kayitlar"),
                        help="karenin kaydedileceği klasör")
    parser.add_argument("--dunya", default="duz_alan", help="Gazebo dünyasının adı")
    parser.add_argument("--dron", default="x500_kamera_35_0", help="dron modelinin Gazebo'daki adı")
    arguments = parser.parse_args()
    topic = f"/world/{arguments.dunya}/model/{arguments.dron}/link/camera_link/sensor/imager/image"

    # Gazebo calls on_image from its own thread for every frame (30 per second); the first one is kept.
    frames = []
    arrived = threading.Event()

    def on_image(message):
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
    t = message.header.stamp.sec + message.header.stamp.nsec * 1e-9  # [s] time of the simulation

    folder = pathlib.Path(arguments.klasor)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"kare_{t:.3f}.png"
    number = 1
    while path.exists():  # a frame of the same time is there already (from an earlier run of the simulation)
        number += 1
        path = folder / f"kare_{t:.3f}_{number}.png"
    # OpenCV keeps the colours as blue, green, red. imwrite does not raise when it cannot write: it returns False.
    if not cv2.imwrite(str(path), cv2.cvtColor(picture, cv2.COLOR_RGB2BGR)):
        print(f"Kare kaydedilemedi: {path}\nKlasör yazılabilir mi, diskte yer var mı? "
              "Başka bir klasör için --klasor seçeneğini kullanın.")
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
