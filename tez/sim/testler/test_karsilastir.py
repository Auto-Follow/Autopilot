"""Two made-up trials side by side (karsilastir.py): the table, the verdict, the files it writes, the PlotJuggler layout
and the videos side by side (made with a real ffmpeg from two small test videos)."""

import shutil
import subprocess
import xml.etree.ElementTree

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


def test_the_side_by_side_video_begins_before_the_route_of_each_trial():
    summaries = [
        {"deneme": "a", "klasor": "/x/a", "kamera": {"rota_basi_video_s": 12.0, "sure_s": 100.0}},
        {"deneme": "b", "klasor": "/x/b", "kamera": {"rota_basi_video_s": 3.0, "sure_s": 100.0}},
    ]
    command = karsilastir.side_by_side_command(summaries, [7.0, 0.0], 50.0, dk.ROOT / "y.mp4")
    assert command[command.index("-ss") + 1] == "7.000"
    assert command.count("-i") == 2 and "/x/a/kamera.mkv" in command and "/x/b/kamera.mkv" in command
    graph = command[command.index("-filter_complex") + 1]
    assert "hstack=inputs=2" in graph and "scale=-2:360" in graph


def test_video_start_is_five_seconds_before_the_route_and_never_before_the_video(tmp_path):
    (tmp_path / dk.VIDEO).write_bytes(b"x")
    assert karsilastir.video_start({"klasor": str(tmp_path), "kamera": {"rota_basi_video_s": 12.0}}) == 7.0
    assert karsilastir.video_start({"klasor": str(tmp_path), "kamera": {"rota_basi_video_s": 2.0}}) == 0.0
    assert karsilastir.video_start({"klasor": str(tmp_path), "kamera": None}) is None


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


def test_every_setting_that_differs_is_a_line_of_its_own_in_the_report(two, tmp_path, monkeypatch):
    """Two long parameter names in the cell "Farklı ayarlar" ran into each other: one a line, and a long name may
    break."""
    slow, fast = two
    card = dk.read_card(fast)
    card["bloklar"]["takipci"]["px4_parametreleri"]["FLW_TGT_DST"] = 8.0
    dk.write_card(fast, card)
    code, out = run(tmp_path, monkeypatch, "yavas", "hizli")
    assert code == 0
    page = (out / "rapor.html").read_text(encoding="utf-8")
    assert "<td class=s>FLW_TGT_DST 11.4<br>FLW_TGT_MAX_VEL 2</td>" in page
    assert "<td class=s>FLW_TGT_DST 8<br>FLW_TGT_MAX_VEL 5</td>" in page
    assert "overflow-wrap: anywhere" in page and "Rota boyunca (ground truth)" in page
