"""The camera video (kamera_kaydi.py): frames on the sim clock, the gaps filled with the frame before, the size of the
video, and a real ffmpeg writing a small video whose frames are counted back with ffprobe."""

import csv
import shutil
import socket
import subprocess
import time

import pytest

import deneme_klasoru as dk
import kamera_kaydi
import sahte


def frame(t, data=b"x", width=2, height=2):
    return kamera_kaydi.Frame(t, 1000.0 + t, width, height, data)


def timeline():
    written, rows = [], []
    return kamera_kaydi.VideoTimeline(written.append, rows.append), written, rows


def test_every_frame_of_the_video_stands_for_its_moment_of_sim_time():
    line, written, rows = timeline()
    for n in range(3):
        line.add(frame(10.0 + n / kamera_kaydi.FPS, bytes([n])))
    assert written == [b"\x00", b"\x01", b"\x02"]
    assert [r[0] for r in rows] == [0, 1, 2] and [r[3] for r in rows] == [0, 0, 0]
    assert rows[2][1] == f"{10 + 2 / 30:.3f}"


def test_a_gap_is_filled_with_the_frame_before_and_marked_as_a_copy():
    line, written, rows = timeline()
    line.add(frame(0.0, b"a"))
    line.add(frame(3 / kamera_kaydi.FPS, b"d"))  # frames 1 and 2 of the simulation never came
    assert written == [b"a", b"a", b"a", b"d"]
    assert [r[3] for r in rows] == [0, 1, 1, 0]
    assert rows[1][1] == "0.000"  # a copy shows the picture of sim time 0
    assert (line.count, line.copies, line.skipped) == (4, 2, 0)


def test_a_frame_for_a_moment_the_video_has_passed_is_left_out():
    line, written, _ = timeline()
    line.add(frame(0.0, b"a"))
    line.add(frame(1 / kamera_kaydi.FPS, b"b"))
    line.add(frame(1 / kamera_kaydi.FPS + 0.004, b"c"))  # the same slot again
    assert written == [b"a", b"b"]
    assert line.skipped == 1


def test_ffmpeg_scales_only_when_the_size_differs_and_writes_h264():
    command = kamera_kaydi.ffmpeg_command(2304, 1296, (1280, 720), dk.ROOT / "k.mkv")
    assert command[command.index("-s") + 1] == "2304x1296"
    assert command[command.index("-framerate") + 1] == "30"
    assert command[command.index("-vf") + 1] == "scale=1280:720:flags=area"
    assert "libx264" in command
    assert "-vf" not in kamera_kaydi.ffmpeg_command(1280, 720, (1280, 720), dk.ROOT / "k.mkv")
    assert "-vf" not in kamera_kaydi.ffmpeg_command(1280, 720, None, dk.ROOT / "k.mkv")


@pytest.mark.parametrize(
    ("text", "size"),
    [("yayin", "yayin"), ("720p", (1280, 720)), ("1080p", (1920, 1080)), ("tam", None), ("640x360", (640, 360))],
)
def test_the_size_of_the_video_is_given_by_name_or_in_pixels(text, size):
    assert kamera_kaydi.parse_size(text) == size


@pytest.mark.parametrize("text", ["büyük", "641x360", "x360"])
def test_a_size_that_is_not_one_is_refused(text):
    with pytest.raises(Exception, match="boyut"):
        kamera_kaydi.parse_size(text)


@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="ffmpeg yok")
def test_frames_from_gazebo_become_a_video_with_its_frame_times(tmp_path):
    recorder = kamera_kaydi.Recorder(tmp_path, (16, 8))
    for n in [0, 1, 2, 4, 5]:  # frame 3 is lost: the video gets a copy of frame 2
        message = sahte.image(5.0 + n / kamera_kaydi.FPS, width=32, height=16)
        recorder.on_image(message)
        time.sleep(0.01)
    said = recorder.close()
    assert said.startswith("Video: 6 kare") and "kopya 1" in said
    with (tmp_path / dk.FRAMES).open() as file:
        rows = list(csv.DictReader(file))
    assert [r["kopya"] for r in rows] == ["0", "0", "0", "1", "0", "0"]
    assert list(rows[0]) == dk.FRAME_COLUMNS
    count = subprocess.run(
        ["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
         "stream=nb_read_frames,width,height", "-of", "csv=p=0", str(tmp_path / dk.VIDEO)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()  # fmt: skip
    assert count == "16,8,6"


def test_a_frame_of_an_earlier_time_means_the_simulation_was_started_again(tmp_path):
    recorder = kamera_kaydi.Recorder(tmp_path, None)
    recorder.on_image(sahte.image(50.0, width=16, height=8))
    time.sleep(0.05)
    recorder.on_image(sahte.image(2.0, width=16, height=8))
    assert recorder.restarted
    recorder.close()


# --- The sim time of a frame of the stream (Adım 53) -----------------------------------------------------------------


def running_clock(rate=1.0, seconds=1.0, start=60.0, at=100.0):
    """An ArrivalClock that has heard the clock of the world every 4 ms of real time for `seconds`, at the RTF
    `rate`; the real time of its last message."""
    clock = kamera_kaydi.ArrivalClock()
    steps = int(seconds / 0.004)
    for i in range(steps + 1):
        clock.on_clock(start + rate * 0.004 * i, at + 0.004 * i)
    return clock, at + 0.004 * steps, start + rate * 0.004 * steps


def test_a_frame_that_comes_with_a_fresh_clock_gets_its_sim_time_as_it_is():
    clock, now, t = running_clock()
    assert clock.at(now + 0.003) == pytest.approx(t)  # 3 ms after the last clock message: as written before


def test_a_frame_that_comes_while_the_clock_is_late_gets_the_sim_time_carried_forward():
    """At the start of a recording the clock of the world did not come for ~90 ms while three frames did, 28-32 ms
    apart (bi 28.11, frames 10-12: one t_sim, three different pictures): their sim times go on with the real time
    since the last clock message, at the RTF of the last seconds."""
    clock, now, t = running_clock(rate=1.0)
    times = [clock.at(now + late) for late in (0.010, 0.040, 0.070, 0.100)]
    assert times == pytest.approx([t, t + 0.040, t + 0.070, t + 0.100])
    clock, now, t = running_clock(rate=0.9)
    assert clock.at(now + 0.060) == pytest.approx(t + 0.9 * 0.060)


def test_the_sim_time_is_carried_forward_only_so_far_and_never_goes_back():
    clock, now, t = running_clock()
    assert clock.at(now + 2.0) == pytest.approx(t + kamera_kaydi.CLOCK_AHEAD)  # a paused sim: at most this much
    clock.on_clock(t + 0.05, now + 2.01)  # the clock comes again, behind the time already given
    assert clock.at(now + 2.012) == pytest.approx(t + kamera_kaydi.CLOCK_AHEAD)
    clock.on_clock(t + 0.30, now + 2.05)
    assert clock.at(now + 2.051) == pytest.approx(t + 0.30)


def test_without_a_measured_rate_the_latest_clock_is_used():
    clock = kamera_kaydi.ArrivalClock()
    assert clock.at(5.0) is None
    clock.on_clock(41.0, 10.0)  # one message only: no RTF to carry it forward with
    assert clock.at(11.5) == 41.0


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def send_like_gstcamerasystem(port: int, frames: int) -> None:
    """What PX4's GstCameraSystem sends (x264enc, zerolatency, a key frame every 30, rtph264pay with SPS/PPS at every
    key frame), to the broadcast address of the loopback as tez/sim/worlds/duz_alan.sdf has it."""
    subprocess.run(
        ["gst-launch-1.0", "-q", "videotestsrc", f"num-buffers={frames}", "!",
         "video/x-raw,width=64,height=48,framerate=30/1", "!", "x264enc", "tune=zerolatency", "key-int-max=30", "!",
         "rtph264pay", "config-interval=1", "!", "udpsink", "host=127.255.255.255", f"port={port}", "sync=true"],
        check=True, timeout=30,
    )  # fmt: skip


def two_listeners_get_it(port: int) -> list[int]:
    """How many packets each of two sockets on the port gets while the stream is sent (QGroundControl and the
    recorder: both bind 0.0.0.0 with SO_REUSEADDR)."""
    sockets = []
    for _ in range(2):
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind(("0.0.0.0", port))
        s.setblocking(False)
        sockets.append(s)
    send_like_gstcamerasystem(port, 10)
    counts = []
    for s in sockets:
        n = 0
        while True:
            try:
                s.recv(65536)
                n += 1
            except BlockingIOError:
                break
        s.close()
        counts.append(n)
    return counts


needs_gstreamer = pytest.mark.skipif(
    shutil.which("gst-launch-1.0") is None or shutil.which("ffprobe") is None, reason="GStreamer ya da ffmpeg yok"
)


@needs_gstreamer
def test_the_stream_to_the_broadcast_address_reaches_every_program_on_the_port():
    counts = two_listeners_get_it(free_port())
    assert counts[0] > 0 and counts[0] == counts[1]


@needs_gstreamer
def test_the_stream_of_gstcamerasystem_becomes_the_video_as_it_is_with_sim_times(tmp_path):
    port = free_port()
    recorder = kamera_kaydi.StreamRecorder(tmp_path, port)
    recorder.start()
    recorder.on_clock(sahte.clock(41.0))
    time.sleep(0.3)  # the pipelines are playing
    send_like_gstcamerasystem(port, 45)
    time.sleep(0.3)
    said = recorder.close()
    assert said.startswith("Video: 45 kare") and "tamam" in said
    with (tmp_path / dk.FRAMES).open() as file:
        rows = list(csv.DictReader(file))
    assert len(rows) == 45 and {r["t_sim"] for r in rows} == {"41.000"} and {r["kopya"] for r in rows} == {"0"}
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
         "stream=codec_name,width,height,nb_read_frames", "-of", "csv=p=0", str(tmp_path / dk.VIDEO)],
        capture_output=True, text=True, check=True,
    ).stdout.strip()  # fmt: skip
    assert probe == "h264,64,48,45"  # every frame, not encoded again (H.264 at the size it was sent)
    duration = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(tmp_path / dk.VIDEO)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert float(duration) == pytest.approx(45 / kamera_kaydi.FPS, abs=0.05)  # frame n at n / FPS


@needs_gstreamer
def test_without_the_stream_no_video_is_written_and_it_says_why(tmp_path):
    recorder = kamera_kaydi.StreamRecorder(tmp_path, free_port())
    recorder.start()
    assert recorder.close().startswith("Kamera yayını gelmedi")
