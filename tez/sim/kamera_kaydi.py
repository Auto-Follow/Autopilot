#!/usr/bin/env python3
"""Records the camera of the drone into a video while the simulation runs (kamera.mkv), and the sim time of every
frame of the video into a CSV next to it (kamera_kareler.csv). Frame n of the video is at n / FPS seconds of it; the
CSV tells the sim time of each, so two videos of two trials can be put side by side at the same moment of their
routes (karsilastir.py), and a frame can be matched to the ground truth. Two ways:

    python3 kamera_kaydi.py --klasor <deneme klasörü>             # yayin: the video QGroundControl gets, as it is
    python3 kamera_kaydi.py --klasor <klasör> --boyut 720p         # every Gazebo frame encoded again, 1280x720
    python3 kamera_kaydi.py --klasor <klasör> --boyut tam          # the same, the full size of the camera (1920x1080)

yayin (the default): PX4's GstCameraSystem already encodes the camera into H.264 for QGroundControl (RTP over UDP
5600, every frame of the camera at its full size, x264 quantizer 20). The recorder keeps that stream as it is: no
second encoding, no second copy of the 9 MB frames out of Gazebo, so the simulation does not slow down (Adım 45m).
tez/sim/worlds/duz_alan.sdf sends the stream to the broadcast address of the loopback (127.255.255.255): every program
listening on the port gets it, QGroundControl and this one (sent to 127.0.0.1, only the program bound last would).
GstCameraSystem sends every frame of Gazebo once and repeats none (its videorate only drops, above 30 frames a wall
second: GstCameraSystem.cpp:260-264), so the stream has Gazebo's frame rate, 30.3 frames a sim second (measured, also
at RTF 0.92), not 30 a wall second; it stamps them with the wall clock. The sim time of a frame is that of the clock
of the world when it arrived (ArrivalClock): later than the picture by the encoding (27.11, against Gazebo's own
stamps: median 60 ms, 48-68 ms for 90 % of the frames; the card's saat.yayin_gecikmesi_ms). kopya stays 0: no frame
of the stream is a copy (the 3662 frames of a 2-minute trial decoded, no two the same, 29.11). Frame n is put at
n / FPS of the video: a second of the video is not a second of the simulation, a reader puts a frame on the sim clock
by its t_sim (karsilastir.py).

The other sizes: every frame Gazebo makes goes to ffmpeg (libx264); frame n of the video is FPS * (sim time - sim
time of the first frame); a frame that comes late or is lost is filled with the frame before it (kopya 1 in the CSV).

Stop it with Ctrl+C (or kill -TERM). sim_kayit (kayit.py) starts and stops it.
"""

import argparse
import collections
import csv
import os
import queue
import shutil
import signal
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import IO, Any, NamedTuple

from gz.msgs10.clock_pb2 import Clock
from gz.msgs10.image_pb2 import RGB_INT8, Image
from gz.transport13 import Node

import deneme_klasoru
from sim_ortak import add_sim_arguments, camera_topic, clock_topic, seconds

FPS = 30  # the update rate of the camera of x500_kamera_35 (tez/sim/models/x500_kamera_35/model.sdf)
SIZES = {"720p": (1280, 720), "1080p": (1920, 1080)}  # names of --boyut; "tam": as the camera gives it
# libx264 at "veryfast" and quality 23: a3 measured ~1.2 MB a minute at 1280x720 for a camera that does not move
ENCODER = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-g", str(2 * FPS)]
QUEUE_FRAMES = 2 * FPS  # frames waiting for ffmpeg; more than this and a frame is dropped (and filled in the video)
STREAM = "yayin"  # --boyut: the stream of GstCameraSystem as it is
STREAM_PORT = 5600  # [UDP] where GstCameraSystem sends it (its udpPort; QGroundControl's video port)
# what GstCameraSystem sends: rtph264pay of H.264 (GstCameraSystem.cpp:265-330)
STREAM_CAPS = "application/x-rtp,media=video,clock-rate=90000,encoding-name=H264"
STOP_WAIT = 10.0  # [s] for the Matroska file to be written out at the end
CLOCK_STALE = 0.02  # [s] of real time: the clock of the world comes every 4 ms of sim time; older than this it is late
CLOCK_AHEAD = 0.25  # [s] of real time a late clock is carried forward at most (the ~90 ms seen are well inside)
CLOCK_RATE_SPAN = 2.0  # [s] of real time of clock messages the RTF that carries it forward is measured over


class Frame(NamedTuple):
    """One picture of the camera as it arrived."""

    t_sim: float  # [s] the stamp of the picture: sim time
    t_wall: float  # [s] when it arrived (time.time())
    width: int
    height: int
    data: bytes  # RGB, 3 bytes a pixel, rows from the top


def ffmpeg_command(width: int, height: int, size: tuple[int, int] | None, path: Path) -> list[str]:
    """ffmpeg reading raw RGB frames of width x height from its input, writing H.264 at `size` (None: as it comes)
    into path. The input rate is FPS: the frames are given on the sim clock (VideoTimeline)."""
    scale = [] if size is None or size == (width, height) else ["-vf", f"scale={size[0]}:{size[1]}:flags=area"]
    return [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-framerate", str(FPS), "-i", "-",
        *scale, *ENCODER, "-y", str(path),
    ]  # fmt: skip


class VideoTimeline:
    """Puts the frames that arrive on the sim clock of the video: frame n stands for sim time t0 + n / FPS. A frame
    that comes after a gap is preceded by copies of the frame before it; a frame for a moment the video has passed
    already (a repeat of the same time) is left out. write: where the bytes of the frames go (ffmpeg's input);
    rows: where the lines of kamera_kareler.csv go (FRAME_COLUMNS)."""

    def __init__(self, write: Callable[[bytes], object], rows: Callable[[list[object]], object]) -> None:
        self.write, self.rows = write, rows
        self.t0: float | None = None
        self.count = 0  # frames written into the video
        self.copies = 0  # of them, copies of the frame before
        self.skipped = 0  # frames that came for a moment the video had passed already
        self.last: Frame | None = None

    def add(self, frame: Frame) -> None:
        """Writes the frame into the video at its place on the sim clock."""
        if self.t0 is None:
            self.t0 = frame.t_sim
        slot = round((frame.t_sim - self.t0) * FPS)
        if slot < self.count:
            self.skipped += 1
            return
        while self.last is not None and self.count < slot:  # the gap: the frame before, again
            self.write(self.last.data)
            self.rows([self.count, f"{self.last.t_sim:.3f}", f"{self.last.t_wall:.3f}", 1])
            self.count += 1
            self.copies += 1
        self.write(frame.data)
        self.rows([self.count, f"{frame.t_sim:.3f}", f"{frame.t_wall:.3f}", 0])
        self.count += 1
        self.last = frame


class Recorder:
    """Takes the frames from Gazebo's thread (on_image) into a queue and writes them, in a thread of its own, into
    ffmpeg; the queue is bounded, so a slow ffmpeg makes frames drop (they are filled by VideoTimeline), never the
    memory grow. folder: where kamera.mkv and kamera_kareler.csv go; size: (width, height) of the video or None."""

    def __init__(self, folder: Path, size: tuple[int, int] | None) -> None:
        self.video, self.size = folder / deneme_klasoru.VIDEO, size
        self.frames: queue.Queue[Frame | None] = queue.Queue(maxsize=QUEUE_FRAMES)
        self.csv_file = open(folder / deneme_klasoru.FRAMES, "x", newline="", encoding="utf-8")
        self.writer = csv.writer(self.csv_file, lineterminator="\n")
        self.writer.writerow(deneme_klasoru.FRAME_COLUMNS)
        self.ffmpeg: subprocess.Popen[bytes] | None = None
        self.ffmpeg_input: IO[bytes] | None = None
        self.timeline = VideoTimeline(self.feed, self.writer.writerow)
        self.arrived = self.dropped = 0
        self.restarted = False  # the sim time went back: the simulation was started again; the video ends
        self.failed: str | None = None  # why the video could not be written
        self.thread = threading.Thread(target=self.run, name="kamera_kaydi", daemon=True)
        self.thread.start()

    def on_image(self, message: Image) -> None:
        """Gazebo calls this for every frame (30 a second, in its own thread)."""
        if message.pixel_format_type != RGB_INT8 or self.restarted:
            return
        t = seconds(message.header.stamp)
        last = self.timeline.last
        if last is not None and t < last.t_sim - 1.0:
            self.restarted = True
            return
        self.arrived += 1
        try:
            self.frames.put_nowait(Frame(t, time.time(), message.width, message.height, message.data))
        except queue.Full:
            self.dropped += 1

    def feed(self, data: bytes) -> None:
        """Gives one frame to ffmpeg (started with the size of the first frame)."""
        if self.ffmpeg_input is not None:
            self.ffmpeg_input.write(data)

    def run(self) -> None:
        """The writing thread: frames from the queue into ffmpeg, until None comes."""
        while (frame := self.frames.get()) is not None:
            if self.failed:
                continue
            if self.ffmpeg is None:
                command = ffmpeg_command(frame.width, frame.height, self.size, self.video)
                self.ffmpeg = subprocess.Popen(command, stdin=subprocess.PIPE)
                self.ffmpeg_input = self.ffmpeg.stdin
            try:
                self.timeline.add(frame)
            except (BrokenPipeError, OSError) as error:
                self.failed = f"ffmpeg kareyi almadı: {error}"
            if self.timeline.count % FPS == 0:
                self.csv_file.flush()  # the frame times on the disk once a second (sim_kayit shows the count)

    def close(self) -> str:
        """Writes out the frames still waiting, closes ffmpeg and the CSV; a Turkish line about the video."""
        self.frames.put(None)
        self.thread.join()
        code = None
        if self.ffmpeg is not None and self.ffmpeg_input is not None:
            try:
                self.ffmpeg_input.close()
            except OSError:
                pass
            code = self.ffmpeg.wait()
        self.csv_file.close()
        t = self.timeline
        if t.count == 0:
            return "Kamera karesi gelmedi: video yazılmadı (sim çalışıyor mu, dron adı doğru mu?)."
        size = self.video.stat().st_size / 1e6 if self.video.exists() else 0.0
        state = self.failed or (f"ffmpeg hata kodu {code}" if code else "tamam")
        return (
            f"Video: {t.count} kare ({t.count / FPS:.1f} sim saniyesi), {size:.1f} MB, {state}. Gelen {self.arrived}, "
            f"kuyrukta düşen {self.dropped}, boşluğu dolduran kopya {t.copies}, zamanı geçmiş {t.skipped}."
        )


def stream_pipelines(port: int, video: Path) -> tuple[str, str]:
    """The two GStreamer pipelines of the stream: one takes the RTP of GstCameraSystem apart into access units (one
    frame each) for this program, the other writes the frames it is given into the Matroska file."""
    receive = (
        f'udpsrc port={port} reuse=true caps="{STREAM_CAPS}" ! rtph264depay ! h264parse config-interval=-1 '
        "! video/x-h264,stream-format=byte-stream,alignment=au ! appsink name=frames emit-signals=true sync=false"
    )
    write = f'appsrc name=frames format=time ! h264parse ! matroskamux ! filesink location="{video}"'
    return receive, write


class ArrivalClock:
    """The sim time when a frame of the stream arrives: the latest clock message of the world (one every 4 ms of sim
    time). At the start of a recording the clock was seen not to come for ~90 ms while the frames came (bi, 28.11:
    frames 10-12 written with one t_sim, three different pictures; once in every recording, at its first second, and
    once more under load): when the latest clock is older than CLOCK_STALE, the sim time is carried forward from it with
    the real time since, at the RTF of the last CLOCK_RATE_SPAN seconds, never more than CLOCK_AHEAD (a paused
    simulation makes no frames, but some may still be on their way) and never back. Without a measured RTF (the first
    fraction of a second) the latest clock as it is. Times: sim [s], real = time.monotonic() [s]."""

    def __init__(self) -> None:
        self.pairs: collections.deque[tuple[float, float]] = collections.deque()  # (sim, real), 0.1 s apart or more
        self.latest: tuple[float, float] | None = None
        self.given: float | None = None  # the last sim time given to a frame

    def on_clock(self, t: float, now: float) -> None:
        self.latest = (t, now)
        if not self.pairs or now - self.pairs[-1][1] >= 0.1:
            self.pairs.append((t, now))
        while self.pairs and now - self.pairs[0][1] > CLOCK_RATE_SPAN:
            self.pairs.popleft()

    def rate(self) -> float | None:
        """The RTF of the clock messages heard in the last CLOCK_RATE_SPAN seconds, None over less than 0.3 s."""
        if len(self.pairs) < 2 or self.pairs[-1][1] - self.pairs[0][1] < 0.3:
            return None
        (t0, r0), (t1, r1) = self.pairs[0], self.pairs[-1]
        return max(0.0, (t1 - t0) / (r1 - r0))

    def at(self, now: float) -> float | None:
        """The sim time of a frame that arrives at the real time now (None before the first clock message)."""
        if self.latest is None:
            return None
        t, seen = self.latest
        rate = self.rate()
        if now - seen > CLOCK_STALE and rate is not None:
            t += min(now - seen, CLOCK_AHEAD) * rate
        if self.given is not None:
            t = max(t, self.given)
        self.given = t
        return t


class StreamRecorder:
    """Records the H.264 stream of GstCameraSystem into kamera.mkv without encoding it again (see the top of this
    file). It begins at the first key frame; frame n is given the time n / FPS of the video, and its row in
    kamera_kareler.csv the sim time of the clock when it arrived (ArrivalClock)."""

    def __init__(self, folder: Path, port: int) -> None:
        import gi

        gi.require_version("Gst", "1.0")
        from gi.repository import Gst

        self.Gst = Gst
        Gst.init(None)
        self.video = folder / deneme_klasoru.VIDEO
        self.csv_file = open(folder / deneme_klasoru.FRAMES, "x", newline="", encoding="utf-8")
        self.writer = csv.writer(self.csv_file, lineterminator="\n")
        self.writer.writerow(deneme_klasoru.FRAME_COLUMNS)
        self.t_sim: float | None = None  # [s] the latest sim time
        self.clock = ArrivalClock()
        self.count = 0  # frames written into the video
        self.arrived = self.before_key = 0  # frames that came; of them, those before the first key frame (left out)
        self.restarted = False
        self.failed: str | None = None
        self.lock = threading.Lock()
        receive, write = stream_pipelines(port, self.video)
        self.receive, self.write = Gst.parse_launch(receive), Gst.parse_launch(write)
        self.source = self.write.get_by_name("frames")
        self.receive.get_by_name("frames").connect("new-sample", self.on_sample)

    def start(self) -> None:
        """Starts the two pipelines."""
        self.write.set_state(self.Gst.State.PLAYING)
        self.receive.set_state(self.Gst.State.PLAYING)

    def on_clock(self, message: Clock) -> None:
        """Gazebo calls this with the sim time (in its own thread)."""
        t = seconds(message.sim)
        with self.lock:
            if self.t_sim is not None and t < self.t_sim - 1.0:
                self.restarted = True
            self.t_sim = t
            self.clock.on_clock(t, time.monotonic())

    def on_sample(self, sink: Any) -> Any:
        """GStreamer calls this with every frame of the stream (in its own thread)."""
        gst = self.Gst
        sample = sink.emit("pull-sample")
        buffer = sample.get_buffer()
        with self.lock:
            self.arrived += 1
            key = not buffer.has_flags(gst.BufferFlags.DELTA_UNIT)
            if self.t_sim is None or self.restarted or (self.count == 0 and not key):
                self.before_key += 1
                return gst.FlowReturn.OK
            if self.count == 0:
                self.source.set_property("caps", sample.get_caps())
            out = gst.Buffer.new_wrapped(buffer.extract_dup(0, buffer.get_size()))
            out.pts = out.dts = self.count * gst.SECOND // FPS
            out.duration = gst.SECOND // FPS
            if not key:
                out.set_flags(gst.BufferFlags.DELTA_UNIT)
            if self.source.emit("push-buffer", out) != gst.FlowReturn.OK:
                self.failed = "Matroska yazıcısı kareyi almadı"
            t_sim = self.clock.at(time.monotonic())
            self.writer.writerow([self.count, f"{t_sim:.3f}", f"{time.time():.3f}", 0])
            self.count += 1
            if self.count % FPS == 0:
                self.csv_file.flush()  # the frame times on the disk once a second (sim_kayit shows the count)
        return gst.FlowReturn.OK

    def close(self) -> str:
        """Stops the stream, writes out the Matroska file, closes the CSV; a Turkish line about the video."""
        gst = self.Gst
        self.receive.set_state(gst.State.NULL)
        with self.lock:
            count = self.count
            self.source.emit("end-of-stream")
        if count:
            message = self.write.get_bus().timed_pop_filtered(
                int(STOP_WAIT * gst.SECOND), gst.MessageType.EOS | gst.MessageType.ERROR
            )
            if message is None:
                self.failed = self.failed or f"Matroska dosyası {STOP_WAIT:g} saniyede bitmedi"
            elif message.type == gst.MessageType.ERROR:
                self.failed = self.failed or f"GStreamer: {message.parse_error()[0].message}"
        self.write.set_state(gst.State.NULL)
        self.csv_file.close()
        if count == 0:
            return (
                f"Kamera yayını gelmedi: video yazılmadı (gelen {self.arrived} kare). GstCameraSystem bu kapıya mı "
                "yolluyor, sim açık mı?"
            )
        size = self.video.stat().st_size / 1e6 if self.video.exists() else 0.0
        return (
            f"Video: {count} kare ({count / FPS:.1f} s), {size:.1f} MB, {self.failed or 'tamam'}; GstCameraSystem'in "
            f"yayını, yeniden kodlanmadan. Gelen {self.arrived}, ilk anahtar kareden önce atlanan {self.before_key}."
        )


def parse_size(text: str) -> tuple[int, int] | str | None:
    """--boyut: "yayin" (the stream as it is), "720p", "1080p", "tam" (None: every frame as the camera gives it) or
    "<width>x<height>"."""
    if text == STREAM:
        return STREAM
    if text == "tam":
        return None
    if text in SIZES:
        return SIZES[text]
    width, _, height = text.partition("x")
    if not (width.isdigit() and height.isdigit()) or int(width) % 2 or int(height) % 2:
        raise argparse.ArgumentTypeError("boyut yayin, 720p, 1080p, tam ya da <en>x<boy> (çift sayılar) olmalı")
    return int(width), int(height)


def main() -> int:
    """Records until Ctrl+C / kill -TERM (or until the simulation starts again)."""
    parser = argparse.ArgumentParser(description="Dronun kamerasını sim saatli bir videoya kaydeder (kamera.mkv).")
    parser.add_argument("--klasor", required=True, type=Path, help="videonun yazılacağı deneme klasörü")
    parser.add_argument(
        "--boyut", default=STREAM, type=parse_size,
        help="yayin (varsayılan: QGroundControl'ün aldığı yayın, yeniden kodlanmadan), 720p, 1080p, tam, <en>x<boy>",
    )  # fmt: skip
    parser.add_argument("--kapi", default=STREAM_PORT, type=int, help=f"yayının UDP kapısı (varsayılan {STREAM_PORT})")
    add_sim_arguments(parser, person=False)
    arguments = parser.parse_args()
    stream = arguments.boyut == STREAM
    if not stream and shutil.which("ffmpeg") is None:
        print("HATA: ffmpeg bulunamadı (tez/env/VERSIONS.md: Ubuntu'nun ffmpeg paketi). Video kaydedilmedi.")
        return 1
    try:
        recorder = (
            StreamRecorder(arguments.klasor, arguments.kapi) if stream else Recorder(arguments.klasor, arguments.boyut)
        )
    except FileExistsError as error:
        print(f"HATA: bu klasörde zaten bir video kaydı var ({error.filename}).")
        return 1
    except (ImportError, ValueError) as error:  # GStreamer's Python bindings (python3-gi, gir1.2-gstreamer-1.0)
        print(f"HATA: GStreamer'ın Python bağları yok ({error}): --boyut 720p ile Gazebo'dan kaydedin.")
        return 1
    node = Node()
    if isinstance(recorder, StreamRecorder):
        topic = f"UDP {arguments.kapi}, GstCameraSystem"
        node.subscribe(Clock, clock_topic(arguments.dunya), recorder.on_clock)
        recorder.start()
    else:
        topic = camera_topic(arguments.dunya, arguments.dron, "image")
        node.subscribe(Image, topic, recorder.on_image)
    print(f"Video: {recorder.video} ({topic})", flush=True)
    stop: list[bool] = []
    for number in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
        signal.signal(number, lambda *_: stop.append(True))
    while not stop and not recorder.restarted:
        time.sleep(0.2)
    if recorder.restarted:
        print("Simülasyon yeniden başladı; video durdu.", flush=True)
    print(recorder.close(), flush=True)
    return 0


if __name__ == "__main__":
    code = main()
    # As gercek_degerler.py: leave without shutting Python down, the thread of gz-transport may be in on_image.
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
