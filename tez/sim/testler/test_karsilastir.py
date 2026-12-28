"""Two made-up trials side by side (karsilastir.py): the table, the verdict, the files it writes, the PlotJuggler layout
and the videos side by side (made with a real ffmpeg from two small test videos)."""

import copy
import itertools
import shutil
import subprocess
import xml.etree.ElementTree

import numpy as np
import pandas as pd
import pytest

import deneme_klasoru as dk
import karsilastir
import ornek_deneme
import ozet


def run(tmp_path, monkeypatch, *names, video=False):
    out = tmp_path / "karsilastirma"
    options = ["--kok", str(tmp_path / "denemeler"), "--cikti", str(out), "--pdf-yok"]
    monkeypatch.setattr("sys.argv", ["karsilastir", *names, *options, *([] if video else ["--video-yok"])])
    return karsilastir.main(), out


@pytest.fixture
def two(tmp_path):
    root = tmp_path / "denemeler"
    slow = ornek_deneme.make(root, "yavas", minute=1, lost=(8.0, 9.0))
    fast = ornek_deneme.make(root, "hizli", minute=2, lost=(8.0, 8.4), max_speed=5.0)
    return slow, fast


def test_two_trials_are_compared_by_their_names(two, tmp_path, monkeypatch, capsys):
    code, out = run(tmp_path, monkeypatch, "yavas", "hizli")
    printed = capsys.readouterr().out
    assert code == 0
    for name in ("karsilastirma.txt", "zaman.png", "bolumler.png", "rapor.html", "karsilastirma.csv"):
        assert (out / name).is_file(), name
    assert "Daha iyi: hizli." in printed
    assert "FLW_TGT_MAX_VEL 2 → 5" in printed
    table = (out / "karsilastirma.txt").read_text(encoding="utf-8")
    assert "İnsanın en az yarısı görüntüde" in table and "+6,0 %" in table


def test_without_names_the_two_newest_trials_are_compared(two, tmp_path, monkeypatch, capsys):
    code, _ = run(tmp_path, monkeypatch)
    assert code == 0
    assert "Deneme karşılaştırması" not in capsys.readouterr().err


def test_a_trial_that_is_not_there_is_said_in_turkish(two, tmp_path, monkeypatch, capsys):
    code, _ = run(tmp_path, monkeypatch, "yavas", "yok")
    assert code == 1
    assert "Deneme bulunamadı: yok" in capsys.readouterr().out


def test_only_the_settings_that_differ_are_listed(two):
    summaries = [ozet.write_summary(folder) for folder in two]
    differ = dict(karsilastir.differing_settings(summaries))
    assert differ == {"FLW_TGT_MAX_VEL": ["2", "5"]}


def test_a_trial_of_before_the_renaming_has_the_same_blocks_as_a_new_one(tmp_path):
    """The card of a trial recorded before Adım 47 gives its blocks the old names: they are the same programs."""
    root = tmp_path / "denemeler"
    trials = [ornek_deneme.make(root, "eski", minute=1, old_names=True), ornek_deneme.make(root, "yeni", minute=2)]
    summaries = [ozet.write_summary(folder) for folder in trials]
    assert karsilastir.differing_settings(summaries) == []
    for s in summaries:
        assert karsilastir.block_name(s["kart"], "yon_kaynagi") == "sim_yon_paylas"
        assert karsilastir.block_name(s["kart"], "konum_kaynagi") == "sim_konum_paylas"
        assert "Yön kaynağı: sim_yon_paylas " in ozet.text_report(s)


def test_a_row_no_trial_has_is_left_out_of_the_tables(two):
    summaries = [ozet.write_summary(folder) for folder in two]
    keys = [row[1] for row in karsilastir.shown_rows(summaries)]
    assert "en_az_yarisi_goruntude_yuzde" in keys
    assert "kayip_bekle_girisi" not in keys and "yakalama_yuzde" not in keys


def test_the_plotjuggler_layout_loads_both_tables_with_their_names_as_prefixes(two, tmp_path, monkeypatch):
    _, out = run(tmp_path, monkeypatch, "yavas", "hizli")
    root = xml.etree.ElementTree.parse(out / "plotjuggler_karsilastir.xml").getroot()
    files = root.findall("previouslyLoaded_Datafiles/fileInfo")
    assert [f.get("prefix") for f in files] == ["yavas", "hizli"]
    for f in files:
        assert (out / f.get("filename")).resolve().is_file()
        assert f.find("plugin/parameters").get("time_axis") == "t_rota"
    curves = [c.get("name") for c in root.iter("curve")]
    assert "yavas/uzaklik_m" in curves and "hizli/dron_hizi_m_s" in curves
    assert root.find("use_relative_time_offset").get("enabled") == "0"


# --- The videos side by side on the sim clock (Adım 53) ------------------------------------------------------
# A test video whose every frame shows its own number: BITS stripes in its lower half, white for a 1, black for a 0
SMALL = (320, 180)
BITS = 12


def numbered_video(path, count):
    """A video of `count` frames, 30 a second of video as kamera.mkv is (frame n at n / 30 s); frame n shows n."""
    width, height = SMALL
    frames = np.zeros((count, height, width, 3), dtype=np.uint8)
    for n in range(count):
        for bit in range(BITS):
            if n >> bit & 1:
                frames[n, 100:170, 16 + 24 * bit : 16 + 24 * bit + 24] = 255
    subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
         "-framerate", "30", "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-qp", "10", "-g", "30", str(path)],
        input=frames.tobytes(), check=True,
    )  # fmt: skip


def numbers_shown(video, halves):
    """The number every frame of the side-by-side video shows in each half (each half 640 x 360)."""
    raw = subprocess.run(
        ["ffmpeg", "-loglevel", "error", "-i", str(video), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True, check=True,
    ).stdout  # fmt: skip
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 360, 640 * halves)
    scale = 360 / SMALL[1]
    row = int(135 * scale)
    columns = [int((16 + 24 * bit + 12) * scale) for bit in range(BITS)]
    return np.array([
        [sum(1 << bit for bit, x in enumerate(columns) if frame[row, 640 * h + x] > 128) for h in range(halves)]
        for frame in frames
    ])  # fmt: skip


def frame_times(folder, t_sim, delay_ms=None):
    """kamera_kareler.csv with these sim times (one frame each), and the card's stream delay."""
    pd.DataFrame({"kare_no": range(len(t_sim)), "t_sim": np.round(t_sim, 3), "t_duvar": 0.0, "kopya": 0}).to_csv(
        folder / dk.FRAMES, index=False
    )
    if delay_ms is not None:
        card = dk.read_card(folder)
        card["saat"] = {"yayin_gecikmesi_ms": delay_ms}
        dk.write_card(folder, card)


@pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None, reason="ffmpeg yok")
def test_the_videos_side_by_side_show_the_same_moment_of_their_routes_whatever_the_rtf(tmp_path, monkeypatch):
    """Frame n of kamera.mkv is at n / 30 s of the video, but its picture is of the sim time its row of
    kamera_kareler.csv tells (minus the stream delay of the card): the side-by-side video shows, at every one of its
    frames, the frame of each trial whose picture is the newest not later than the same moment of the route. One trial
    has 30 frames a sim second (as 720p, delay 0), the other more (a video 30 frames a wall second at RTF 0.9, delay
    60 ms) and three frames of the same sim time (the stale clock of the recorder, kept as it was written)."""
    root = tmp_path / "denemeler"
    one = ornek_deneme.make(root, "a", minute=1)
    two = ornek_deneme.make(root, "b", minute=2)
    count = 12 * 30
    times = {
        one: 4.0 + np.arange(count) / 30,
        two: 4.5 + 0.9 * np.arange(count) / 30,
    }
    times[one][100:103] = times[one][100]  # three frames with one sim time
    for folder, delay in ((one, None), (two, 60.0)):
        numbered_video(folder / dk.VIDEO, count)
        frame_times(folder, times[folder], delay)
    code, out = run(tmp_path, monkeypatch, "a", "b", video=True)
    assert code == 0
    shown = numbers_shown(out / "yan_yana.mp4", 2)
    route = 5.0  # the made-up trials' routes begin at sim time 5
    pictures = [np.round(times[one], 3) - route, np.round(times[two], 3) - 0.060 - route]
    begin = max(-karsilastir.BEFORE_ROUTE_S, pictures[0][0], pictures[1][0])  # the later video begins later
    assert begin == pytest.approx(4.5 - 0.06 - route)
    moments = begin + np.arange(len(shown)) / 30
    for half, picture in enumerate(pictures):
        expected = np.searchsorted(picture, moments + 1e-6, side="right") - 1
        assert (shown[:, half] == expected).all(), f"yarı {half}: {np.flatnonzero(shown[:, half] != expected)[:5]}"
        assert (picture[shown[:, half]] <= moments + 1e-6).all()  # never a picture of later than the moment
        later = np.append(picture[1:], np.inf)[shown[:, half]]
        assert (later > moments + 1e-6).all()  # ... and the newest one: the next frame's picture is later
    # the two halves show the same moment, within one frame of each video (but where the three frames of one sim
    # time are: their picture is held for three frames)
    held = (moments >= pictures[0][100]) & (moments < pictures[0][103])
    apart = np.abs(pictures[0][shown[:, 0]] - pictures[1][shown[:, 1]])
    assert apart[~held].max() < 1 / 30 + 1e-6 and apart[held].max() < 3 / 30 + 1e-6
    assert len(shown) == int((min(p[-1] for p in pictures) - begin) * 30 + 1e-6) + 1
    # of three frames with one sim time the last is shown (its picture is the newest of that moment)
    assert 102 in shown[:, 0] and 100 not in shown[:, 0] and 101 not in shown[:, 0]
    assert (np.diff(shown, axis=0) >= 0).all()  # never back in time


def test_the_label_of_the_side_by_side_video_is_the_route_clock_from_where_it_begins():
    command = karsilastir.side_by_side_writer(["a", "b"], [640, 640], -4.56, dk.ROOT / "y.mp4")
    graph = command[command.index("-vf") + 1]
    assert graph.count("drawtext") == 2 and "x=10:" in graph and "x=650:" in graph
    # a millisecond more: the frame of t_rota 2 s must not say 1 for a rounding of the start (seen on yan_yana_kare)
    assert "floor(t-4.560+0.001)" in graph and "t_rota" in graph
    assert command[command.index("-s") + 1] == "1280x360" and command[command.index("-framerate") + 1] == "30"


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg yok")
def test_two_videos_are_put_side_by_side_with_a_frame_of_them(tmp_path, monkeypatch):
    root = tmp_path / "denemeler"
    for minute, name in ((1, "a"), (2, "b")):
        folder = ornek_deneme.make(root, name, minute=minute, vision=True)
        subprocess.run(
            ["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=size=320x180:rate=30:duration=12",
             "-c:v", "libx264", "-preset", "ultrafast", str(folder / dk.VIDEO)],
            check=True,
        )  # fmt: skip
    code, out = run(tmp_path, monkeypatch, "a", "b", video=True)
    assert code == 0
    probe = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of",
         "csv=p=0", str(out / "yan_yana.mp4")],
        capture_output=True, text=True, check=True,
    ).stdout.strip()  # fmt: skip
    assert probe == "1280,360"
    assert (out / "yan_yana_kare.png").is_file()


def test_an_old_card_and_a_card_with_the_slots_side_by_side(two):
    """A card of before Adım 51 next to one with the list of the slots: both are read; an option that differs is a
    setting that differs, where it came from is not."""
    slow, fast = two
    card = dk.read_card(fast)
    card["bloklar"]["yuvalar"] = {"konum_kaynagi": {"option": "sim_konum_paylas", "kaynak": "sim_durum"}}
    card["saat"] = {"yayin_gecikmesi_ms": 60.0}
    dk.write_card(fast, card)
    summaries = [ozet.write_summary(folder) for folder in two]
    differ = dict(karsilastir.differing_settings(summaries))
    assert differ["bloklar.yuvalar.konum_kaynagi.option"] == ["–", "sim_konum_paylas"]
    assert not any(key.endswith(".kaynak") for key in differ)


def test_every_setting_that_differs_is_a_row_of_its_own_in_the_report(two, tmp_path, monkeypatch):
    """Two long parameter names in the cell "Farklı ayarlar" ran into each other; then (Adım 60) the cell of long
    paths filled the page: a table of its own under the two, a setting a row, a long value may break."""
    slow, fast = two
    card = dk.read_card(fast)
    card["bloklar"]["takipci"]["px4_parametreleri"]["FLW_TGT_DST"] = 8.0
    dk.write_card(fast, card)
    code, out = run(tmp_path, monkeypatch, "yavas", "hizli")
    assert code == 0
    page = (out / "rapor.html").read_text(encoding="utf-8")
    assert "<tr><th>FLW_TGT_DST</th><td class=s>11.4</td><td class=s>8</td></tr>" in page
    assert "<tr><th>FLW_TGT_MAX_VEL</th><td class=s>2</td><td class=s>5</td></tr>" in page
    assert "overflow-wrap: anywhere" in page and "Rota boyunca (ground truth)" in page


def test_long_names_and_paths_do_not_run_together_and_nothing_is_left_out(tmp_path, monkeypatch, capsys):
    """01.12: the heads of the columns of two long trial names ran into each other (in the report and in
    karsilastirma.txt), and the paths of the programs filled the first page. The paths and command lines are listed
    apart, whole; a program's file name stays in the table if it differs; the parameters of the other follower are
    one row."""
    root = tmp_path / "denemeler"
    one = ornek_deneme.make(root, "uctan_A_follow_target", minute=1)
    two = ornek_deneme.make(root, "uctan_C_auto_follow_kff1", minute=2)
    long_path = "/tmp/deneme/a/very/long/folder/of/a/copy/of/home/Desktop/Projects/Auto-Follow/Autopilot"
    for folder, program, extra in (
        (one, f"{long_path}/tez/sim/kutu_paylas.py", {}),
        (two, "/m15/kutu.py", {"AF_K_FF": 1.0}),
    ):
        card = dk.read_card(folder)
        card["bloklar"]["ground_truth"] = {"ad": "sim_kutu_paylas", "program": program, "argumanlar": ["--dron", "x"]}
        card["bloklar"]["takipci"]["px4_parametreleri"] |= extra
        dk.write_card(folder, card)
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "uctan_A_follow_target", "uctan_C_auto_follow_kff1")
    assert " uctan_A_follow_target  uctan_C_auto_follow_kff1" in table.splitlines()[0]
    assert "uctan_<wbr>A_<wbr>follow_<wbr>target" in page  # a head may break after "_"
    assert "<tr><th>ground_truth.program</th><td class=s>kutu_paylas.py</td><td class=s>kutu.py</td></tr>" in page
    side = page[page.index("<p class=yollar>") :].split("</p>")[0]
    assert (
        f"uctan_A_follow_target: {long_path}/tez/sim/kutu_paylas.py" in side
        and "uctan_C_auto_follow_kff1: /m15/kutu.py" in side
    )
    assert long_path not in page.replace(side, "")  # nowhere else on the page
    assert (
        "<tr><th>PX4 parametreleri (yalnız bazılarının kartında)</th><td class=s>–</td><td class=s>AF_K_FF 1</td>"
        in page
    )
    assert f"      uctan_A_follow_target: {long_path}/tez/sim/kutu_paylas.py" in table  # whole in the text too
    assert "Ayar farkı: 1 PX4 parametresi yalnız bazı denemelerin kartında (ayarlar tablosunda)." in printed


def test_two_pairs_of_trials_of_one_name_get_two_folders_and_no_old_picture(tmp_path, monkeypatch):
    """sim_kayit names every trial "deneme" unless told; the output folder was <ad1>__<ad2>, so a second
    pair wrote over the first, and rapor.html showed the frame of the videos of the first pair."""
    root = tmp_path / "denemeler"
    a, b, c, d = (ornek_deneme.make(root, "deneme", minute=m) for m in (1, 2, 3, 4))
    monkeypatch.setattr(dk, "COMPARISONS", tmp_path / "karsilastirmalar")

    def compare(*folders):
        monkeypatch.setattr("sys.argv", ["karsilastir", *map(str, folders), "--kok", str(root), "--pdf-yok",
                                         "--video-yok"])  # fmt: skip
        assert karsilastir.main() == 0

    compare(a, b)
    (first,) = (tmp_path / "karsilastirmalar").iterdir()
    assert first.name == f"{a.name}__{b.name}"
    (first / "yan_yana_kare.png").write_bytes(b"a frame of the videos of a and b")
    compare(c, d)
    assert sorted(p.name for p in (tmp_path / "karsilastirmalar").iterdir()) == [first.name, f"{c.name}__{d.name}"]
    compare(a, b)  # the same pair again, into its own folder: what it made before is made again or gone
    assert not (first / "yan_yana_kare.png").exists()
    assert "Yan yana video karesi" not in (first / "rapor.html").read_text(encoding="utf-8")


# --- The verdict (Adım 60): the part every trial recorded, the follow mode first, the share in the picture last -----


def compare(tmp_path, monkeypatch, capsys, *names):
    """karsilastir on the made-up trials: (what it printed, karsilastirma.txt, rapor.html)."""
    code, out = run(tmp_path, monkeypatch, *names)
    assert code == 0
    return (
        capsys.readouterr().out,
        (out / "karsilastirma.txt").read_text(encoding="utf-8"),
        (out / "rapor.html").read_text(encoding="utf-8"),
    )


def unmarked(text: str) -> str:
    """The report without its bold marks."""
    return text.replace("<b>", "").replace("</b>", "")


def test_a_trial_that_lost_the_follow_mode_on_a_shorter_route_is_not_better(tmp_path, monkeypatch, capsys):
    """01.12 (uctan_A ↔ uctan_C): the route of one trial was cut short after its follow mode had dropped; on its
    shorter route the person was in the picture a little more, and it was called better. The part both recorded is
    compared (the first 8 s), and in it one dropped out of the follow mode and the other did not."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "tam", minute=1, drop=None, lost=(8.0, 9.0))  # 10 s, never drops, 90 % (87,5 % in 8 s)
    ornek_deneme.make(root, "kesik", minute=2, drop=11.0, end=13.0, lost=(8.0, 8.2))  # 8 s, drops at 6 s, 97,5 %
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "tam", "kesik")
    for text in (printed, table, page):  # the terminal, karsilastirma.txt and the report say the same
        assert "Daha iyi: tam." in text and "Daha iyi: kesik" not in text
        assert "ilk 8,0 saniyesi" in text  # the part it rests on and its length
        assert "kesik 6,0 sn'de koptu" in text and "%87,5" in text and "%97,5" in text
    assert 'class="b"' not in page  # no bold on numbers of routes of different lengths


def test_a_trial_that_lost_the_follow_mode_only_after_the_common_part_is_better_there(tmp_path, monkeypatch, capsys):
    """uctan_B ↔ uctan_C: one dropped at 5 s and its record ended at 6 s; the other dropped too, but at 9 s."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "erken", minute=1, drop=10.0, end=11.0, lost=(8.0, 8.2))
    ornek_deneme.make(root, "gec", minute=2, drop=14.0, lost=(8.0, 9.0))
    printed, _, _ = compare(tmp_path, monkeypatch, capsys, "erken", "gec")
    assert "Daha iyi: gec." in printed and "ilk 6,0 saniyesi" in printed
    assert "erken 5,0 sn'de koptu" in printed
    assert "gec rota başladıktan 9,0 sn sonra koptu" in printed and "karşılaştırılan kısımdan sonra" in printed


def test_three_trials_are_put_in_order_on_the_part_all_three_recorded(tmp_path, monkeypatch, capsys):
    """Over their whole routes c has more of the person in the picture than a; in the first 6 s (all that b
    recorded) a has more: the order is of the 6 s. b dropped in them."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "a", minute=1, drop=None, lost=(12.0, 13.0))  # 90 %; 100 % in 6 s
    ornek_deneme.make(root, "b", minute=2, drop=10.0, end=11.0, lost=(8.0, 8.2))
    ornek_deneme.make(root, "c", minute=3, drop=14.0, lost=(8.0, 8.5))  # 95 %; 91,7 % in 6 s
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "a", "b", "c")
    for text in (printed, table, page):
        assert "Daha iyi: a." in text and "Sıra: a, c, b." in text and "ilk 6,0 saniyesi" in text
        assert "a ve c kendi aralarında daha uzun bir kısımda karşılaştırılabilir: karsilastir a c" in text
    assert 'class="b"' not in page


def test_a_trial_that_never_followed_is_not_better_and_two_of_them_get_no_verdict(tmp_path, monkeypatch, capsys):
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "girmedi", minute=1, follows=False, lost=(8.0, 8.2))
    ornek_deneme.make(root, "girdi", minute=2)
    printed, _, _ = compare(tmp_path, monkeypatch, capsys, "girmedi", "girdi")
    assert "Daha iyi: girdi." in printed and "girmedi takip moduna hiç girmedi" in printed
    ornek_deneme.make(root, "o_da_girmedi", minute=3, follows=False)
    printed, _, page = compare(tmp_path, monkeypatch, capsys, "girmedi", "o_da_girmedi")
    assert "Daha iyi" not in printed and "Karar yok: hiçbir deneme takip moduna girmedi." in printed
    assert 'class="b"' not in page


def test_what_follows_a_drop_by_hand_is_not_compared(tmp_path, monkeypatch, capsys):
    """A ground station took one trial out of the follow mode at 6 s: up to there both followed, and in those 6 s it
    had more of the person in the picture (its share over the whole route is lower)."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "elle", minute=1, drop=11.0, command_before_drop=True, lost=(12.0, 13.0))
    ornek_deneme.make(root, "kendi", minute=2, drop=12.0, lost=(8.0, 8.2))
    printed, _, _ = compare(tmp_path, monkeypatch, capsys, "elle", "kendi")
    assert "Daha iyi: elle." in printed and "ilk 6,0 saniyesi" in printed
    assert "elle rota başladıktan 6,0 sn sonra elle takip modundan çıkarıldı" in printed


def test_two_trials_of_the_same_part_that_both_followed_get_bold_numbers_as_the_verdict(
    two, tmp_path, monkeypatch, capsys
):
    """Both dropped at 7 s, both recorded 10 s: the share in the picture decides, and its bold is the winner's."""
    printed, _, page = compare(tmp_path, monkeypatch, capsys, "yavas", "hizli")
    assert "Daha iyi: hizli." in printed and "kaydedilen 10,0 saniyesi (hepsinde aynı)" in printed
    row = page[page.index("<th>İnsanın en az yarısı görüntüde</th>") :].split("</tr>")[0]
    assert row.count('class="b"') == 1 and '<td class="b">96,0 %</td>' in row


def test_a_parameter_two_of_three_trials_have_is_named_if_they_differ(tmp_path):
    """A Follow Target trial next to two AUTO FOLLOW ones (01.12, A–B–C): AF_K_FF 0 → 1 is the difference of the two."""
    root = tmp_path / "denemeler"
    folders = [ornek_deneme.make(root, n, minute=m) for m, n in ((1, "ft"), (2, "af0"), (3, "af1"))]
    extras = ({}, {"AF_K_FF": 0.0, "AF_VEL_MAX": 5.0}, {"AF_K_FF": 1.0, "AF_VEL_MAX": 5.0})
    for folder, extra in zip(folders, extras, strict=True):
        card = dk.read_card(folder)
        card["bloklar"]["takipci"]["px4_parametreleri"] |= extra
        dk.write_card(folder, card)
    summaries = [ozet.write_summary(folder) for folder in folders]
    assert karsilastir.settings_sentence(summaries) == [
        "Ayar farkı: AF_K_FF – → 0 → 1, 1 PX4 parametresi yalnız bazı denemelerin kartında (ayarlar tablosunda)."
    ]


# --- Adım 60c (r10): only the compared part, [0, its end], tells whether a trial followed and lost the person --------


def test_a_trial_that_never_entered_a_follow_mode_has_no_name_for_it() -> None:
    """26.12: the card of such a trial has the follower's name empty; the report wrote "takipçi None"."""
    card = {"bloklar": {"takipci": {"ad": None}, "yon_kaynagi": {"ad": "sim_yon_paylas"}}}
    assert karsilastir.block_name(card, "takipci") == "–"
    assert karsilastir.block_name(card, "yon_kaynagi") == "sim_yon_paylas"


def test_a_loss_before_the_route_after_which_the_trial_followed_the_whole_route_is_not_a_loss_of_the_part(
    tmp_path, monkeypatch, capsys
):
    """r10 O1: the follow mode gave up 0,6 s before the route began, was entered again before it and held the whole
    route; the other trial lost the person at 7 s. The first is better, and nothing says it lost the person."""
    root = tmp_path / "denemeler"
    again = (dk.Event(4.4, "ulog", "mod: Hold"), dk.Event(4.7, "ulog", "mod: Follow Target"))
    ornek_deneme.make(root, "geri_girdi", minute=1, drop=None, events=again)
    ornek_deneme.make(root, "kopan", minute=2, drop=12.0, lost=(8.0, 8.2))
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "geri_girdi", "kopan")
    for text in (printed, table, page):
        assert "Daha iyi: geri_girdi." in text and "kopan 7,0 sn'de koptu, geri_girdi kopmadı" in text
        assert "geri_girdi: takip modunda kaldı" in text and "geri_girdi hiç kopmadı" in text
        assert "−0,6 sn'de koptu" not in text and "−0,6 sn sonra koptu" not in text


def test_a_trial_taken_out_of_the_follow_mode_by_hand_before_the_route_did_not_follow_in_it(
    tmp_path, monkeypatch, capsys
):
    """r10 O2: a ground station took one trial out of the follow mode 0,4 s before the route and it was not entered
    again: it was not in a follow mode on the route at all, and the trial that followed (and lost the person at 7 s)
    is better."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "takip", minute=1, drop=12.0)
    ornek_deneme.make(root, "elle_once", minute=2, drop=4.6, command_before_drop=True)
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "takip", "elle_once")
    for text in (printed, table, page):
        assert "Daha iyi: takip." in text and "Bu kısımda elle_once takip moduna hiç girmedi" in text
        assert "elle_once: takip moduna girmedi" in text and "elle_once hiç kopmadı" not in text
        assert "elle_once rota boyunca takip modunda değildi" in text


def test_two_trials_of_a_route_without_known_sections_and_of_different_lengths_are_compared(
    tmp_path, monkeypatch, capsys
):
    """r10 O3: ozet.SECTIONS has no section of model_testi, so its trials have no bolumler; one stopped early. The
    comparison (before Adım 60 it ran) is written, the part named by its length alone."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "tam", minute=1, drop=None, route="model_testi")
    ornek_deneme.make(root, "kisa", minute=2, drop=12.0, end=13.0, route="model_testi")
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "tam", "kisa")
    for text in (printed, table, page):
        assert "Daha iyi: tam." in text and "Dayanak: rotanın ilk 8,0 saniyesi, hepsinin kaydettiği kısım." in text
        assert "tam hiç kopmadı" in text and "(kaydedilen 10,0 sn boyunca)." in text  # no weakest section
    assert table.count(ozet.NO_SECTIONS) == 1 and "Bölüm bölüm: " not in table  # said once, not seven rows of "–"
    assert not any(line.strip().startswith(tuple(ozet.SECTION_NAMES.values())) for line in table.splitlines())


def test_two_whole_records_a_line_apart_are_of_the_same_part(tmp_path, monkeypatch, capsys):
    """r10 D1: 9,96 s and 9,94 s, one line (0,02 s) apart, are 10,0 and 9,9 in the tables: the same part, with bold."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "yavas", minute=1, lost=(8.0, 9.0), end=14.95)  # rows up to 14,94: 9,96 s
    ornek_deneme.make(root, "hizli", minute=2, lost=(8.0, 8.4), end=14.93)  # 9,94 s
    printed, _, page = compare(tmp_path, monkeypatch, capsys, "yavas", "hizli")
    assert "Daha iyi: hizli." in printed and "farklı uzunluklarını" not in printed and "yarım" not in printed
    assert "kaydedilen 9,9 saniyesi (hepsinde aynı; kayıtlar en çok bir satır, 0,02 sn farklı)" in printed
    row = page[page.index("<th>İnsanın en az yarısı görüntüde</th>") :].split("</tr>")[0]
    assert row.count('class="b"') == 1


def test_a_first_trial_in_no_section_of_its_route_is_compared(tmp_path, monkeypatch, capsys):
    """sr (01.12, kosu2): the route was started again during the first trial's record, and the person only went to
    where it begins; the trial is on the route but in none of its sections. zaman.png took its section starts and
    stopped (zip). The comparison is written, without a verdict: nothing of the route is in that record."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "basa_sardi", minute=1, sections=False)
    ornek_deneme.make(root, "bolumlu", minute=2, lost=(8.0, 8.4))
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "basa_sardi", "bolumlu")
    for text in (printed, table, page):
        assert "Karar yok: rota kayıtta hiç başlamamış (basa_sardi)." in text and "Daha iyi" not in text
        assert "None" not in text
    assert "basa_sardi rota başladıktan 7,0 sn sonra koptu (bölüm dışında)" in printed
    assert ozet.NO_SECTIONS not in table and section_row(table, "Düz")[0] == "–"  # the other trial has sections


# --- A section, or a part, of too few lines to measure (prv, 04.12.2026): "–", and the rest is compared ---------------
TEXT_FILES = ("karsilastirma.txt", "rapor.html", "karsilastirma.csv", "plotjuggler_karsilastir.xml")


def put_section(folder, section, *times):
    """Puts the lines of the ground truth at these sim times into another section of the route (None: into none)."""
    rows = pd.read_csv(folder / dk.TRUTH, dtype={"section": object})  # (a column with no section is read as numbers)
    rows.loc[rows.t.isin(times), "section"] = section
    rows.to_csv(folder / dk.TRUTH, index=False)


def section_row(table, name):
    """The cells of a section in karsilastirma.txt."""
    part = table[table.index("Bölüm bölüm") :]
    return next(line for line in part.splitlines() if line.strip().startswith(name)).replace(name, "").split()


@pytest.mark.parametrize("which", [(0,), (1,), (0, 1)], ids=["the first trial", "the second", "both"])
@pytest.mark.parametrize("time", [5.0, 9.0, 14.98], ids=["its first line", "inside", "its last line"])
def test_a_section_of_one_line_is_not_measured_and_the_rest_is_compared(tmp_path, monkeypatch, capsys, time, which):
    """prv: the record began at the last moment of the route that ran before, so one line was of its section Dönüş;
    the comparison stopped (KeyError) and no report was written. A line cannot be measured: "–" in the tables."""
    root = tmp_path / "denemeler"
    folders = [
        ornek_deneme.make(root, "yavas", minute=1, drop=None, lost=(8.0, 9.0)),
        ornek_deneme.make(root, "hizli", minute=2, drop=None, lost=(8.0, 8.4)),
    ]
    for i in which:
        put_section(folders[i], "slalom", time)
    if len(which) == 1:  # the other trial has a whole section of it: its number is shown
        put_section(folders[1 - which[0]], "slalom", *np.round(13.0 + np.arange(50) / 50, 2))
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "yavas", "hizli")
    for name in TEXT_FILES + ("zaman.png", "bolumler.png"):
        assert (tmp_path / "karsilastirma" / name).stat().st_size > 0, name
    for text in (printed, table, page):
        assert "Daha iyi: hizli." in text and "yavas hiç kopmadı" in text and "hizli hiç kopmadı" in text
        assert text.count("En zayıf bölüm Düz") == 2  # of the sections that were measured
    assert section_row(table, "Slalom") == sum((["–"] if i in which else ["100,0", "%"] for i in (0, 1)), [])
    assert section_row(table, "Düz")[0] != "–"


def test_a_section_only_one_of_the_trials_has_is_compared_as_before(tmp_path, monkeypatch, capsys):
    root = tmp_path / "denemeler"
    folder = ornek_deneme.make(root, "yavas", minute=1, drop=None)
    put_section(folder, "slalom", *np.round(13.0 + np.arange(50) / 50, 2))
    ornek_deneme.make(root, "hizli", minute=2, drop=None, lost=(8.0, 8.4))
    printed, table, _ = compare(tmp_path, monkeypatch, capsys, "yavas", "hizli")
    assert "Daha iyi: hizli." in printed
    assert section_row(table, "Slalom") == ["100,0", "%", "–"] and section_row(table, "Daire") == ["–", "–"]


def test_three_trials_one_of_them_with_a_section_of_one_line(tmp_path, monkeypatch, capsys):
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "bir", minute=1, drop=None, lost=(8.0, 9.0))
    put_section(ornek_deneme.make(root, "iki", minute=2, drop=None, lost=(8.0, 8.4)), "geri", 5.0)
    put_section(ornek_deneme.make(root, "uc", minute=3, drop=None, lost=(8.0, 8.6)), "yerinde", 5.0)
    printed, table, _ = compare(tmp_path, monkeypatch, capsys, "bir", "iki", "uc")
    assert "Daha iyi: iki." in printed and "Sıra: iki, uc, bir." in printed
    assert section_row(table, "Yerinde") == ["–", "–", "–"] and section_row(table, "Geri") == ["–", "–", "–"]


def test_a_trial_with_no_section_that_can_be_measured_is_compared(tmp_path, monkeypatch, capsys):
    """Only its first line is in a section: nothing to name as the weakest section."""
    root = tmp_path / "denemeler"
    folder = ornek_deneme.make(root, "basa_sardi", minute=1, drop=None)
    put_section(folder, None, *ornek_deneme.read_rows(folder).t)
    put_section(folder, "donus", 5.0)
    ornek_deneme.make(root, "bolumlu", minute=2, drop=None, lost=(8.0, 8.4))
    printed, table, _ = compare(tmp_path, monkeypatch, capsys, "basa_sardi", "bolumlu")
    assert "Daha iyi: bolumlu." in printed and printed.count("En zayıf bölüm") == 1
    assert section_row(table, "Dönüş") == ["–", "100,0", "%"]


def test_the_last_section_of_the_compared_part_is_of_one_line(tmp_path, monkeypatch, capsys):
    """Two lengths (the part's sections are named), the last of them a single line of the shorter trial."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "tam", minute=1, drop=None, lost=(8.0, 8.4))
    put_section(ornek_deneme.make(root, "kisa", minute=2, drop=None, end=12.99), "geri", 12.98)
    printed, table, _ = compare(tmp_path, monkeypatch, capsys, "tam", "kisa")
    assert "Daha iyi: tam." in printed and "ilk 8,0 saniyesi (Düz → Geri)" in printed
    assert section_row(table, "Geri") == ["–", "–"]


def test_a_route_with_a_section_ozet_does_not_know_is_named_by_its_length(tmp_path, monkeypatch, capsys):
    """kck (07.12.2026): kayit_ayar_0612's short route of its own has the sections ileri and geri; ozet knew geri (a
    section of takip_testi has that name) but not ileri, so the part, all of ileri and half of geri, was named "(Geri,
    Geri yarım)". As on model_testi, the part is named by its length alone and no section is measured."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "tam", minute=1, drop=None, route="kisa_rota")
    ornek_deneme.make(root, "kisa", minute=2, drop=12.0, end=13.0, route="kisa_rota")
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "tam", "kisa")
    for text in (printed, table, page):
        assert "Daha iyi: tam." in text and "Dayanak: rotanın ilk 8,0 saniyesi, hepsinin kaydettiği kısım." in text
        assert "yarım" not in text and "En zayıf bölüm" not in text
    assert table.count(ozet.NO_SECTIONS) == 1 and "  Geri" not in table  # its own geri is not takip_testi's
    assert "kisa rota başladıktan 7,0 sn sonra koptu (Geri bölümü)" in printed  # the section it dropped in


@pytest.mark.parametrize(
    ("end", "part"),
    [(9.0, "ilk 4,0 saniyesi (Düz yarım)"), (13.0, "ilk 8,0 saniyesi (Düz → Dönüş, Dönüş yarım)")],
    ids=["in one section", "in two"],
)
def test_a_part_that_ends_inside_a_section_names_it_half(tmp_path, monkeypatch, capsys, end, part):
    """kck (07.12.2026): a part that began and ended in one section, not all of it, was "(Düz, Düz yarım)"."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "tam", minute=1, drop=None, lost=(8.0, 8.4))
    ornek_deneme.make(root, "kisa", minute=2, drop=None, end=end)
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "tam", "kisa")
    for text in (printed, table, page):
        assert f"Dayanak: rotanın {part}, hepsinin kaydettiği kısım." in text


def test_the_bar_of_a_section_that_was_not_measured_is_a_dash(tmp_path, monkeypatch):
    root = tmp_path / "denemeler"
    folders = [ornek_deneme.make(root, "yavas", minute=1), ornek_deneme.make(root, "hizli", minute=2)]
    put_section(folders[0], "slalom", 5.0)
    put_section(folders[1], "slalom", *np.round(13.0 + np.arange(50) / 50, 2))
    summaries = [ozet.write_summary(folder) for folder in folders]
    figures = []
    monkeypatch.setattr(karsilastir.plt, "close", figures.append)
    karsilastir.plt.switch_backend("Agg")
    karsilastir.plot_sections(summaries, [ozet.read_trial(f) for f in folders], tmp_path / "bolumler.png")
    figure = next(f for f in figures if f != "all")
    for axes in figure.axes[:2]:  # Düz, Dönüş, Slalom of the first trial, then of the second
        texts = [t.get_text() for t in axes.texts]
        assert texts[2] == "–" and "–" not in texts[:2] + texts[3:] and len(texts) == 6
    monkeypatch.undo()
    karsilastir.plt.close(figure)


@pytest.mark.parametrize("ends", [(5.01, 20.0), (20.0, 5.01), (5.01, 5.01), (5.01, 5.03)])
def test_a_record_with_one_line_of_the_route_is_compared_without_a_verdict(tmp_path, monkeypatch, capsys, ends):
    """The record stopped as the route began (or the route was stopped at once): nothing of the part is measured, so
    neither trial is better and they are not the same either."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "bir", minute=1, drop=None, end=ends[0])
    ornek_deneme.make(root, "iki", minute=2, drop=None, end=ends[1])
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "bir", "iki")
    for text in (printed, table, page):
        assert "Karar yok: insanın görüntüdeki payı bu kısımda ölçülemedi." in text and "Daha iyi" not in text
    if 20.0 in ends:
        row = next(line for line in table.splitlines() if line.startswith("İnsanın en az yarısı görüntüde"))
        assert "–" in row and "90,0 %" in row


# --- The compared records have to be of the same moments of the route ------------------------------------------------


def test_one_flight_recorded_with_a_walk_to_the_route_and_without_gets_no_winner(tmp_path, monkeypatch, capsys):
    """A second record in the same simulation began with a walk of 14 s to where the route begins; it was part of
    the route, the two trials were compared at other moments of it, and the second was "better" (70 % against 82 %)."""
    root = tmp_path / "denemeler"
    ornek_deneme.flight(root, "ilk_kayit", minute=1)
    ornek_deneme.flight(root, "ikinci_kayit", minute=2, walk=ornek_deneme.WALK_S)
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "ilk_kayit", "ikinci_kayit")
    for text in (printed, table, page):
        assert "İnsanı görüntüde tutmada fark yok: en iyi denemeler bu kısımda aynı." in unmarked(text)
        assert "Daha iyi" not in text
        assert "farklı uzunluklarını" not in text
        assert "ikinci_kayit: insan önce 14,0 sn rotanın başına yürüdü. Bu yürüyüş sayılarda yok" in unmarked(text)
        assert "ilk_kayit: insan önce" not in unmarked(text)
    row = next(line for line in table.splitlines() if line.startswith("İnsanın en az yarısı görüntüde"))
    assert row.count("70,0 %") == 2


def test_two_flights_that_keep_the_person_in_view_alike_still_tell_their_distances(tmp_path, monkeypatch, capsys):
    """26.12: a setting tried on the whole route, the person in view all the time in both: the report said only "Fark
    yok ... aynı" though the distance error had gone from 3,1 to 7,2 m."""
    root = tmp_path / "denemeler"
    ornek_deneme.flight(root, "eski", minute=1)
    far = ornek_deneme.flight(root, "yeni", minute=2) / dk.TRUTH
    rows = pd.read_csv(far)
    rows["ground_distance"] += 4.0
    rows.to_csv(far, index=False)
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "eski", "yeni")
    for text in (printed, table, page):
        assert "İnsanı görüntüde tutmada fark yok: en iyi denemeler bu kısımda aynı." in unmarked(text)
        assert (
            "Uzaklık: eski medyan 11,0 m, hata %95 sınırı 0,4 m; yeni medyan 15,0 m, hata %95 sınırı 3,6 m."
            in unmarked(text)
        )


def test_the_better_of_two_flights_is_better_whatever_walk_is_before_it(tmp_path, monkeypatch, capsys):
    root = tmp_path / "denemeler"
    ornek_deneme.flight(root, "iyi", minute=1, lost=2.0)
    ornek_deneme.flight(root, "kotu", minute=2, walk=ornek_deneme.WALK_S, lost=6.0)
    printed, _, _ = compare(tmp_path, monkeypatch, capsys, "iyi", "kotu")
    assert "Daha iyi: iyi." in printed and "iyi: %90,0, kotu: %70,0" in printed


@pytest.mark.parametrize("order", [("tekrar", "duzgun"), ("duzgun", "tekrar"), ("duzgun", "tekrar", "ucuncu")])
def test_a_record_with_two_runs_of_the_route_gets_no_verdict(tmp_path, monkeypatch, capsys, order):
    root = tmp_path / "denemeler"
    folder = ornek_deneme.make(root, "tekrar", minute=1, drop=None)
    ornek_deneme.restart_route(folder, at=7.0, walk=1.0, percent=0)
    ornek_deneme.make(root, "duzgun", minute=2, drop=None, lost=(8.0, 8.4))
    ornek_deneme.make(root, "ucuncu", minute=3, drop=None, lost=(8.0, 8.6))
    printed, table, page = compare(tmp_path, monkeypatch, capsys, *order)
    for text in (printed, table, page):
        assert "Karar yok: rota aynı kayıtta birden çok kez başlatılmış (tekrar: 2 kez)." in text
        assert "kayıtta rota 2 kez başlatılmış: yalnız 2. koşu ölçüldü" in text and "Daha iyi" not in text
        assert "Her koşuyu ayrı kaydet." in text
    assert 'class="b"' not in page  # no bold: no row tells a better trial


def test_records_that_begin_at_other_places_of_the_route_get_no_verdict(tmp_path, monkeypatch, capsys):
    """The route ran for 2 s before the second record: its first second is the third of the other."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "bastan", minute=1, drop=None)
    ornek_deneme.make(root, "gec", minute=2, drop=None, lost=(8.0, 8.4), begin=7.0)
    printed, table, page = compare(tmp_path, monkeypatch, capsys, "bastan", "gec")
    for text in (printed, table, page):
        assert "Karar yok: kayıtlar rotanın aynı yerinden başlamıyor (bastan: %0, gec: %20)." in text
        assert "Dayanak: her kaydın rotadaki ilk 8,0 sn'si, rotanın aynı kısmı değil." in text
        assert "hepsinin kaydettiği" not in text and "hepsinde aynı" not in text
        assert "Daha iyi" not in text


def test_two_records_of_one_section_of_the_route_get_a_verdict(tmp_path, monkeypatch, capsys):
    """Both routes were started from the same section: they begin at the same percent."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "yavas", minute=1, drop=None, lost=(11.0, 12.0), begin=10.0)
    ornek_deneme.make(root, "hizli", minute=2, drop=None, lost=(11.0, 11.4), begin=10.0)
    printed, _, _ = compare(tmp_path, monkeypatch, capsys, "yavas", "hizli")
    assert "Daha iyi: hizli." in printed


@pytest.mark.parametrize("first_section", [None, 8.0])
def test_two_trials_of_a_route_of_ones_own_get_a_verdict(two, tmp_path, monkeypatch, capsys, first_section):
    """Its lines in no section are told with a percent: they are of the route."""
    for folder in two:
        ornek_deneme.own_route(folder, first_section)
    printed, _, _ = compare(tmp_path, monkeypatch, capsys, "yavas", "hizli")
    assert "Daha iyi: hizli." in printed


def test_two_records_of_before_the_percent_column_get_a_verdict(two, tmp_path, monkeypatch, capsys):
    for folder in two:
        ornek_deneme.read_rows(folder).drop(columns="progress").to_csv(folder / dk.TRUTH, index=False)
    printed, _, _ = compare(tmp_path, monkeypatch, capsys, "yavas", "hizli")
    assert "Daha iyi: hizli." in printed


def test_three_trials_get_the_same_verdict_in_every_order(tmp_path):
    """One trial 100 %, one 0 %, one not measured, all of one part and none lost: the one not measured was put in
    order as 0 %, and three of the six orders had a winner, the other three none."""
    folder = ornek_deneme.make(tmp_path / "denemeler", "bir", drop=None)
    summary, trial = ozet.write_summary(folder), ozet.read_trial(folder)
    made = [
        copy.deepcopy(summary) | {"deneme": name, "genel": numbers}
        for name, numbers in (
            ("tam", {karsilastir.SHARE: 100.0}),
            ("hic", {karsilastir.SHARE: 0.0}),
            ("olcusuz", {}),
        )
    ]
    said = set()
    for order in itertools.permutations(range(3)):
        d = karsilastir.decide([made[i] for i in order], [trial] * 3)
        said.add(d.no_verdict if d.winner is None else made[order[d.winner]]["deneme"])
    assert said == {"insanın görüntüdeki payı bu kısımda ölçülemedi"}


def test_the_sections_are_named_in_the_order_they_begin():
    """zaman.png writes each name between its start and the next one's; they went in the order of ozet.SECTIONS."""
    s = {"bolumler": {k: {"basi_t_rota_s": t} for k, t in (("yerinde", 16.7), ("donus", 0.0), ("slalom", 8.0))}}
    assert karsilastir.section_starts(s) == [("Dönüş", 0.0), ("Slalom", 8.0), ("Yerinde", 16.7)]


def test_the_plotjuggler_layout_loads_the_table_of_a_trial_named_as_a_record(tmp_path, monkeypatch, capsys):
    """Its table has another file name than the trial (ozet.table_name); the curves keep the name of the trial."""
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "algilama", minute=1, vision=True)
    ornek_deneme.make(root, "hizli", minute=2, lost=(8.0, 8.4))
    compare(tmp_path, monkeypatch, capsys, "algilama", "hizli")
    layout = tmp_path / "karsilastirma" / "plotjuggler_karsilastir.xml"
    files = xml.etree.ElementTree.parse(layout).findall(".//fileInfo")
    assert [f.get("prefix") for f in files] == ["algilama", "hizli"]
    for f in files:
        assert "t_rota" in (layout.parent / f.get("filename")).read_text(encoding="utf-8").splitlines()[0]


def test_a_trial_without_its_ground_truth_is_said_in_turkish(two, tmp_path, monkeypatch, capsys):
    (two[1] / dk.TRUTH).unlink()
    code, out = run(tmp_path, monkeypatch, "yavas", "hizli")
    printed = capsys.readouterr().out
    assert code == 1 and printed.startswith("HATA: ") and "gercek_degerler.csv yok ya da boş" in printed
    assert str(two[1]) in printed and not out.exists()


@pytest.mark.parametrize("what", ["too slow", "cannot run", "fails"])
def test_the_result_is_on_the_screen_whatever_becomes_of_the_pdf(two, tmp_path, monkeypatch, capsys, what):
    """Chrome took more than 120 s: the program stopped before it printed the result."""
    chrome = tmp_path / "google-chrome"
    chrome.write_text("#!/bin/sh\n" + ("exec sleep 30\n" if what == "too slow" else "exit 1\n"))
    chrome.chmod(0o644 if what == "cannot run" else 0o755)
    monkeypatch.setattr(karsilastir.shutil, "which", lambda name: str(chrome))
    real = subprocess.run  # Chrome gets 0.3 s here instead of the two minutes of PDF_WAIT
    monkeypatch.setattr(karsilastir.subprocess, "run", lambda *args, **keys: real(*args, **keys | {"timeout": 0.3}))
    monkeypatch.setattr(karsilastir, "CHROME_PROFILE", tmp_path / "profil")
    out = tmp_path / "karsilastirma"
    options = ["--kok", str(tmp_path / "denemeler"), "--cikti", str(out), "--video-yok"]
    monkeypatch.setattr("sys.argv", ["karsilastir", "yavas", "hizli", *options])
    assert karsilastir.main() == 0
    printed = capsys.readouterr().out
    assert "Daha iyi: hizli." in printed and "PDF üretilemedi" in printed
    assert printed.index("Daha iyi: hizli.") < printed.index("Yazıldı: ") and (out / "rapor.html").is_file()


@pytest.mark.parametrize(("drop", "measured", "run"), [(6.0, 2, 1), (17.0, 1, 2)])
def test_a_trial_lost_in_a_run_that_is_not_measured_is_not_said_to_have_held(
    tmp_path, monkeypatch, capsys, drop, measured, run
):
    """It was "hiç kopmadı"; a loss in a run after the measured one is not "rota başladıktan 12,0 s sonra" either."""
    root = tmp_path / "denemeler"
    back = (dk.Event(6.5, "ulog", "mod: Follow Target"),) if run == 1 else ()  # following again before the next run
    ornek_deneme.two_runs(root, "tekrar", drop, measured, minute=1, events=back)
    ornek_deneme.make(root, "duzgun", minute=2, drop=None)
    printed, table, page = (unmarked(text) for text in compare(tmp_path, monkeypatch, capsys, "tekrar", "duzgun"))
    for text in (printed, table, page):
        assert "tekrar ölçülen koşuda kopmadı" in text and "duzgun hiç kopmadı" in text
        assert f"Ölçülmeyen koşularda 1 kez koptu ({run}. koşu: Düz bölümü)." in text
        assert "tekrar hiç kopmadı" not in text and "sonra koptu" not in text
    assert f"(kayip, ölçülmeyen {run}. koşu)" in page


@pytest.mark.parametrize("entry", [15.5, 16.5], ids=["between the runs", "in the other run"])
def test_a_trial_that_followed_only_in_a_run_that_is_not_measured_is_said_so(tmp_path, monkeypatch, capsys, entry):
    """Its last drop is not before the route: "rota başlamadan 12,0 s önce takip modundan çıktı"."""
    root = tmp_path / "denemeler"
    entered = (dk.Event(entry, "ulog", "mod: Follow Target"), dk.Event(17.0, "ulog", "mod: Hold"))
    ornek_deneme.two_runs(root, "sonra", None, 1, minute=1, follows=False, events=entered)
    ornek_deneme.make(root, "duzgun", minute=2, drop=None)
    for text in map(unmarked, compare(tmp_path, monkeypatch, capsys, "sonra", "duzgun")):
        assert "sonra ölçülen koşuda takip modunda değildi." in text and "rota başlamadan" not in text
        assert "Ölçülmeyen koşularda 1 kez koptu (2. koşu: Düz bölümü)." in text


@pytest.mark.parametrize(
    ("first", "second", "verdict"),
    [
        ({karsilastir.SHARE: 72.84}, {karsilastir.SHARE: 72.76}, None),  # both are shown as 72,8
        ({karsilastir.SHARE: 72.84}, {karsilastir.SHARE: 72.94}, 1),  # 72,8 and 72,9
        (
            {karsilastir.SHARE: 70.0, "loss": 6.02},
            {karsilastir.SHARE: 80.0, "loss": 5.98},
            1,
        ),  # both at 6,0 s: the share decides
        ({karsilastir.SHARE: 70.0, "loss": 6.06}, {karsilastir.SHARE: 80.0, "loss": 5.98}, 0),  # 6,1 s and 6,0 s
    ],
)
def test_two_numbers_that_look_the_same_do_not_make_a_trial_better(two, first, second, verdict):
    """A real pair was "better" with "%72,8 ve %72,8"."""
    summaries, trials = [ozet.write_summary(f) for f in two], [ozet.read_trial(f) for f in two]
    for s, change in zip(summaries, (first, second), strict=True):
        s["genel"][karsilastir.SHARE] = change[karsilastir.SHARE]
        drop = {"t_rota_s": change.get("loss"), "not": "kayip: ", "bolum": "duz", "kosu": 1, "mod": "Hold"}
        s["modlar"]["takipten_dusus"] = [drop] if "loss" in change else []
    decision = karsilastir.decide(summaries, trials)
    assert decision.winner == verdict
    assert (decision.no_verdict or "en iyi").startswith("en iyi")
    if "loss" in first and verdict == 1:
        assert "aynı anda (6,0 sn) koptu" in karsilastir.reason(["a", "b"], decision)
    row = ("genel", karsilastir.SHARE, "cok", [0, 1], 1)
    assert (karsilastir.best_index(summaries, *row) is None) == (verdict is None)


def test_a_record_that_began_as_its_route_ran_is_said(tmp_path, monkeypatch, capsys):
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "tam", minute=1, drop=None)
    ornek_deneme.make(root, "gec", minute=2, drop=None, begin=5.12)
    for text in compare(tmp_path, monkeypatch, capsys, "tam", "gec"):
        assert "gec: kayıt rota yürürken başlamış (%1): " in text and "tam: kayıt rota yürürken" not in text


@pytest.mark.parametrize("other", ["another route", "never begun"])
def test_the_part_is_not_called_one_every_trial_recorded_if_it_is_not(tmp_path, monkeypatch, capsys, other):
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "tam", minute=1, drop=None)
    options = {"route": "model_testi"} if other == "another route" else {"sections": False}
    ornek_deneme.make(root, "baska", minute=2, drop=None, **options)
    for text in compare(tmp_path, monkeypatch, capsys, "tam", "baska"):
        assert "Karar yok: " in text and "rotanın aynı kısmı değil." in text
        assert "hepsinin kaydettiği" not in text and "hepsinde aynı" not in text
