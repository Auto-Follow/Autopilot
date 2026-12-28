"""The summary of a trial (ozet.py) on a made-up trial whose numbers are known by hand (ornek_deneme.py). That the
numbers are those of the first version of sim_kayit was checked on its two real runs of 24.11 (190 and 360 numbers, the
50 Hz tables cell by cell); the measurements here are the same functions."""

import json

import numpy as np
import pandas as pd
import pytest

import deneme_klasoru as dk
import ornek_deneme
import ozet
import sim_ortak


@pytest.fixture
def summary(tmp_path):
    return ozet.write_summary(ornek_deneme.make(tmp_path, "ft"))


def test_the_route_and_how_much_of_it_the_person_was_in_the_picture(summary):
    route, whole = summary["rota"], summary["genel"]
    assert (route["ad"], route["basi_sim_s"], route["sonu_sim_s"]) == ("takip_testi", 5.0, 14.98)
    assert whole["en_az_yarisi_goruntude_yuzde"] == pytest.approx(90.0)
    assert whole["hic_goruntude_degil_yuzde"] == pytest.approx(10.0)
    assert whole["en_uzun_kayip_s"] == pytest.approx(1.0)
    assert whole["en_uzun_kayip_basi_t_rota_s"] == pytest.approx(3.0)
    assert whole["kayip_sayisi"] == 1


def test_follow_target_is_a_follow_mode_and_its_distance_is_flw_tgt_dst(summary):
    whole = summary["genel"]
    assert whole["takip_modunda_yuzde"] == pytest.approx(70.0)
    assert whole["istenen_uzaklik_ortanca_m"] == pytest.approx(11.4)
    assert whole["uzaklik_hatasi_ortanca_m"] == pytest.approx(-0.4)
    assert whole["yon_hatasi_mutlak_ortalama_derece"] == pytest.approx(5.7296, abs=1e-4)


def test_the_sections_are_measured_one_by_one(summary):
    sections = summary["bolumler"]
    assert list(sections) == ["duz", "donus"]
    assert sections["duz"]["en_az_yarisi_goruntude_yuzde"] == pytest.approx(80.0)
    assert sections["donus"]["en_az_yarisi_goruntude_yuzde"] == pytest.approx(100.0)
    assert sections["donus"]["basi_t_rota_s"] == pytest.approx(5.0)


def header(folder):
    """The words of the header of ozet.txt's table of the ground truth after its title: Rota and the sections."""
    text = (folder / "ozet.txt").read_text(encoding="utf-8")
    return next(line for line in text.splitlines() if line.startswith("Ölçümler (ground truth'tan)")).split()[3:]


def test_the_seven_sections_of_takip_testi_keep_their_names_and_numbers(tmp_path):
    folder = ornek_deneme.make(tmp_path, "yedi")
    rows = pd.read_csv(folder / dk.TRUTH, dtype={"section": object})
    on = rows.section.notna()
    rows.loc[on, "section"] = np.repeat(ozet.SECTIONS, np.diff(np.linspace(0, on.sum(), 8).astype(int)))
    rows.to_csv(folder / dk.TRUTH, index=False)
    summary = ozet.write_summary(folder)
    assert list(summary["bolumler"]) == ozet.SECTIONS
    assert header(folder) == ["Rota", "Yerinde", "Düz", "Dur-kalk", "Dönüş", "Slalom", "Daire", "Geri"]
    table = pd.read_csv(folder / ozet.table_name("yedi"))
    assert list(dict.fromkeys(table.bolum_no[table.bolum_no > 0])) == [1, 2, 3, 4, 5, 6, 7]


def test_a_route_with_a_section_ozet_does_not_know_is_measured_as_a_whole(tmp_path):
    """kck (07.12.2026): kayit_ayar_0612's short route of its own has the sections ileri and geri; ozet measured geri
    (a section of takip_testi has that name) and left ileri out without a word. A route with a section ozet does not
    know is measured as a whole only, as model_testi is."""
    folder = ornek_deneme.make(tmp_path, "kisa", route="kisa_rota")
    summary = ozet.write_summary(folder)
    assert summary["bolumler"] == {}
    assert summary["genel"]["en_az_yarisi_goruntude_yuzde"] == pytest.approx(90.0)  # the whole route as before
    assert header(folder) == ["Rota"]
    assert set(pd.read_csv(folder / ozet.table_name("kisa")).bolum_no) == {0}
    assert summary["modlar"]["takipten_dusus"][0]["bolum"] == "geri"  # where it dropped: as its route file names it
    # a record of it that is only in geri (the route started from geri) is in sections ozet knows: measured
    only = ornek_deneme.make(tmp_path, "yalniz_geri", minute=1, route="kisa_rota")
    rows = pd.read_csv(only / dk.TRUTH, dtype={"section": object})
    rows.loc[rows.section.notna(), "section"] = "geri"
    rows.to_csv(only / dk.TRUTH, index=False)
    assert list(ozet.write_summary(only)["bolumler"]) == ["geri"]


def test_a_drop_out_of_the_follow_mode_in_the_route_is_a_loss_with_its_route_time(summary):
    modes = summary["modlar"]
    assert modes["takip_modu"] == "Follow Target"
    assert [d["t_rota_s"] for d in modes["takip_girisi"]] == [-1.0]
    drop = modes["takipten_dusus"][0]
    assert (drop["mod"], drop["t_rota_s"], drop["bolum"]) == ("Hold", 7.0, "donus")
    assert drop["not"].startswith("kayip")
    assert modes["ilk_takip_kaybi_t_rota_s"] == 7.0


def test_a_drop_just_after_a_mode_command_of_a_ground_station_is_by_hand(tmp_path):
    s = ozet.write_summary(ornek_deneme.make(tmp_path, "elle", command_before_drop=True))
    assert s["modlar"]["takipten_dusus"][0]["not"].startswith("elle")
    assert s["modlar"]["ilk_takip_kaybi_t_rota_s"] is None


def test_without_a_ulog_the_summary_says_what_it_could_not_measure(summary):
    assert summary["px4"] is None
    assert any(u.startswith("PX4 ULog yok") for u in summary["uyarilar"])


def test_the_records_of_a_perfect_vision_chain_are_read_if_they_are_there(tmp_path):
    s = ozet.write_summary(ornek_deneme.make(tmp_path, "vision", vision=True))
    found, los, camera = s["algilama"], s["af_los"], s["kamera"]
    assert found["yakalama_yuzde"] == pytest.approx(100.0)
    assert found["iou_ortanca"] == pytest.approx(1.0)
    assert found["yanlis_alarm_yuzde"] == pytest.approx(100 / 30, abs=0.01)  # 1 of the 30 frames without the person
    assert found["model_ms_ortanca"] == 55.0
    assert los["yon_farki_ortanca_derece"] == pytest.approx(0.0, abs=1e-6)
    assert los["hedef_uyusmasi_yuzde"] == pytest.approx(100.0)
    assert los["gonderilen"] == 300 and los["yas_ortanca_ms"] == 40.0
    assert los["kararlar"] == {"gonder": 270, "yok": 30}
    assert (camera["kare"], camera["kopya_kare"], camera["rota_basi_video_s"]) == (360, 3, 1.0)


def test_a_record_made_before_af_los_had_the_frame_number_gives_the_same_numbers(tmp_path):
    folder = ornek_deneme.make(tmp_path, "vision", vision=True)
    rows = pd.read_csv(folder / dk.LOS)
    assert list(rows.columns) == dk.LOS_COLUMNS and dk.LOS_COLUMNS[-1] == "kare_no"  # last, as the Vision chain
    new = ozet.write_summary(folder)["af_los"]
    rows.drop(columns="kare_no").to_csv(folder / dk.LOS, index=False)
    assert ozet.write_summary(folder)["af_los"] == new


def add_vision_rows(folder, times):
    """The Vision chain goes on writing into the folder: its last line again at these times, as a slow model and
    a message sent in each."""
    for name in (dk.DETECTIONS, dk.LOS):
        rows = pd.read_csv(folder / name)
        more = pd.concat([rows.iloc[[-1]]] * len(times), ignore_index=True).assign(t_kare=times)
        if name == dk.DETECTIONS:
            more["model_ms"] = 900.0
        pd.concat([rows, more], ignore_index=True).to_csv(folder / name, index=False)


@pytest.mark.parametrize(
    "times",
    [
        pytest.param(np.round(20.1 + np.arange(400) / 30, 4), id="the chain goes on after the record"),
        pytest.param(np.round(5.0 + np.arange(400) / 30, 4), id="the simulation is opened again"),
        pytest.param([20.1, 20.2, np.nan, 5.0, 5.1], id="both"),
    ],
)
def test_what_the_vision_chain_writes_after_the_record_does_not_change_the_summary(tmp_path, times):
    """zny's finding (04.12.2026): nothing tells the chain that the record ended, so it goes on writing into the
    folder; karsilastir writes the summary again, and the messages sent grew from 569 to 1264."""
    folder = ornek_deneme.make(tmp_path, "vision", vision=True)
    first = ozet.write_summary(folder)
    add_vision_rows(folder, times)
    second = ozet.write_summary(folder)
    assert second["af_los"] == first["af_los"] and second["algilama"] == first["algilama"]


def test_the_vision_rows_of_the_record_and_before_it_are_kept(tmp_path):
    folder = ornek_deneme.make(tmp_path, "vision", vision=True)  # the ground truth ends at 19.98
    add_vision_rows(folder, [19.5, 19.2, 19.97, 19.9995])  # two frames out of order; the last is paired with 19.98
    rows = pd.read_csv(folder / dk.LOS)
    rows.loc[0, "t_kare"] = -0.5  # the chain was told the folder before the first line of the ground truth
    rows.to_csv(folder / dk.LOS, index=False)
    trial = ozet.read_trial(folder)
    assert (len(trial.detections), len(trial.los)) == (304, 304)
    assert trial.los.t_kare.iloc[0] == -0.5


def test_rows_the_chain_delays_by_a_second_are_not_taken_for_a_simulation_opened_again(tmp_path):
    """r13's Z-a: the chain can send a direction up to 1000 ms late on purpose (the block Bozucu); on a busy computer
    its row comes a little later still, after rows of frames more than 1 s newer. Every row after it was left out."""
    folder = ornek_deneme.make(tmp_path, "vision", vision=True)
    rows = len(ozet.read_trial(folder).los)
    add_vision_rows(folder, [19.0, 17.8, 19.1, 19.2])
    assert len(ozet.read_trial(folder).los) == rows + 4


def test_a_chain_that_wrote_only_after_the_record_has_no_numbers(tmp_path):
    folder = ornek_deneme.make(tmp_path, "vision", vision=True)
    for name in (dk.DETECTIONS, dk.LOS):
        rows = pd.read_csv(folder / name)
        rows["t_kare"] += 30.0
        rows.to_csv(folder / name, index=False)
    s = ozet.write_summary(folder)
    assert s["algilama"] is None and s["af_los"] is None


def test_a_frame_is_paired_with_the_ground_truth_as_the_ground_truth_preset_pairs_it(tmp_path):
    """sim_yon_paylas and sim_kutu_paylas pair a frame with the newest pose not later than it
    (places_of_frame); ozet paired it with the nearest line of gercek_degerler.csv, the next one for a third of the
    frames. A chain that gives back the ground truth of its own frames (the ground truth preset) must get no
    direction error and IoU 1 while the drone turns (60°/s) and the box moves (2000 px/s); the frames are 30 a second
    on the 4 ms steps of the physics, the poses 50 a second."""
    truth = ornek_deneme.truth()
    t = truth.t.to_numpy()
    turn = np.radians(60.0) * t
    truth["los_x"], truth["los_y"], truth["los_z"] = np.cos(turn), np.sin(turn), 0.0
    truth["box_u_min"], truth["box_u_max"] = 100 + 100 * t, 200 + 100 * t
    truth["visible"] = 1.0
    frames = np.round(np.round(np.arange(5.0, 14.9, 1 / 30) / 0.004) * 0.004, 3)
    history = [(float(x),) for x in t]
    rows = truth.iloc[[history.index(sim_ortak.places_of_frame(history, f)) for f in frames]].reset_index(drop=True)
    los = pd.DataFrame({"t_kare": frames, "los_x": rows.los_x, "los_y": rows.los_y, "los_z": rows.los_z, "hedef": 1,
                        "yas_ms": 0.0, "gonderildi": 1, "karar": "gonder"})  # fmt: skip
    found = pd.DataFrame({"t_kare": frames, "u_min": rows.box_u_min, "v_min": rows.box_v_min, "u_max": rows.box_u_max,
                          "v_max": rows.box_v_max, "kutu_sayisi": 1, "model_ms": 0.0, "atlanan": 0})  # fmt: skip
    trial = ozet.Trial(tmp_path, {}, truth, [], 5.0, 14.98, los=los, detections=found)
    direction, boxes = ozet.los_metrics(trial), ozet.detection_metrics(trial)
    assert direction["yon_farki_en_cok_derece"] == pytest.approx(0.0, abs=1e-6)
    assert boxes["iou_ortanca"] == pytest.approx(1.0) and boxes["kare_eslesen"] == len(frames)
    assert boxes["yakalama_yuzde"] == pytest.approx(100.0)


def test_a_frame_without_a_line_of_the_ground_truth_in_the_pose_period_before_it_is_not_paired():
    times = [0.0, 0.02, 0.04, 0.10]  # the lines of 0.06 and 0.08 were lost
    index, near = ozet.truth_rows(times, np.array([-0.01, 0.0, 0.039, 0.0400005, 0.07, 0.085]))
    assert index.tolist() == [-1, 0, 1, 2, 2, 2]
    assert near.tolist() == [False, True, True, True, False, False]


def test_without_the_vision_records_their_parts_are_empty(summary):
    assert summary["algilama"] is None and summary["af_los"] is None and summary["kamera"] is None


def test_the_files_of_the_summary_are_written_into_the_folder(tmp_path):
    folder = ornek_deneme.make(tmp_path, "ft hızlı")
    ozet.write_summary(folder)
    data = json.loads((folder / dk.SUMMARY_JSON).read_text(encoding="utf-8"))
    assert data["deneme"] == "ft hızlı"
    assert "takip_analizi" in data and not [key for key in data if "kurt" in key]  # no person's name in the record
    text = (folder / dk.SUMMARY_TEXT).read_text(encoding="utf-8")
    assert "Follow Target'a giriş   t_rota −1,0 s" in text
    assert "Hold'a düşüş   t_rota 7,0 s" in text
    table = (folder / "ft_hizli.csv").read_text().splitlines()
    assert table[0].startswith("t_rota,t_sim,uzaklik_m,istenen_uzaklik_m,gorunen_yuzde")
    assert len(table) == 1 + 20 * ornek_deneme.RATE


def test_the_table_of_a_trial_has_a_name_plotjuggler_does_not_cut():
    assert ozet.table_name("deneme.hızlı 2") == "deneme_hizli_2.csv"


def test_the_command_finds_the_newest_trial_and_says_when_there_is_none(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["ozet", "--kok", str(tmp_path)])
    assert ozet.main() == 1
    assert "içinde deneme yok" in capsys.readouterr().out
    ornek_deneme.make(tmp_path, "eski", minute=1)
    newest = ornek_deneme.make(tmp_path, "yeni", minute=2)
    assert ozet.main() == 0
    assert f"Klasör: {newest}" in capsys.readouterr().out


def test_the_ulogs_of_a_trial_are_joined_topic_by_topic_in_time_order():
    first = {"vehicle_status": pd.DataFrame({"timestamp": [1, 2, 3], "nav_state": [4, 19, 19]})}
    second = {
        "vehicle_status": pd.DataFrame({"timestamp": [3, 4], "nav_state": [19, 4]}),
        "follow_target_estimator": pd.DataFrame({"timestamp": [3, 4], "valid": [1, 1]}),
    }
    joined = ozet.join_ulogs([first, second])
    assert list(joined) == ["vehicle_status", "follow_target_estimator"]
    assert joined["vehicle_status"].timestamp.tolist() == [1, 2, 3, 4]  # the row both have, once
    assert joined["vehicle_status"].nav_state.tolist() == [4, 19, 19, 4]
    assert joined["follow_target_estimator"].valid.tolist() == [1, 1]


def trial_with_a_ulog(tmp_path, gaps, events):
    """The made-up trial with a ULog of vehicle_local_position at 50 Hz that has these gaps [(start, length)] and these
    events in olaylar.txt."""
    folder = ornek_deneme.make(tmp_path, "delik")
    dk.add_events(folder, events)
    trial = ozet.read_trial(folder, with_ulog=False)
    t = [trial.route_start - 20.0 + 0.02 * i for i in range(4000)]
    for start, length in gaps:
        t = [x for x in t if not start < x < start + length]
    lp = pd.DataFrame({"t": t, "timestamp": [round(x * 1e6) for x in t]})
    for column in ("x", "y", "vx", "vy"):
        lp[column] = 0.0
    trial.ulog = {"vehicle_local_position": lp}
    return trial


def test_the_holes_of_the_ulog_are_named_by_the_events_of_the_bridge(tmp_path):
    probe = ozet.read_trial(ornek_deneme.make(tmp_path / "x", "x"), with_ulog=False)
    r = probe.route_start
    events = [
        dk.Event(r - 10.0, dk.BRIDGE, dk.BRIDGE_STARTED, "PX4'ün ULog dosyasında delik ..."),
        dk.Event(r + 5.0, "kayit", dk.LOGGER_RESTARTED + ": yeni topic'ler ULog'a girsin", "follow_target"),
        dk.Event(r + 20.0, dk.BRIDGE, dk.BRIDGE_STOPPED, "LOGGING_STOP"),
    ]
    trial = trial_with_a_ulog(tmp_path, [(r - 10.01, 1.7), (r + 5.0, 0.5), (r + 20.0, 0.25), (r + 30.0, 0.6)], events)
    holes = ozet.ulog_holes(trial)
    assert [(round(h["basi_t_rota_s"]), h["neden"]) for h in holes] == [
        (-10, "delik (köprü akışı başladı)"),
        (5, "delik (kaydedici yeniden başladı)"),
        (30, "delik (nedeni bilinmiyor)"),
    ]  # the stop's 0.25 s (+ one sample) is under HOLE_MIN_S
    assert holes[0]["sure_s"] == pytest.approx(1.72, abs=0.03)
    s = ozet.summarize(trial)
    assert s["px4"]["ulog_delikleri"] == holes
    assert "delik (köprü akışı başladı)" in ozet.text_report(ozet.clean(s))


def test_a_hole_of_the_stop_of_the_bridge_is_named_too(tmp_path):
    probe = ozet.read_trial(ornek_deneme.make(tmp_path / "x", "x"), with_ulog=False)
    r = probe.route_start
    trial = trial_with_a_ulog(tmp_path, [(r + 20.0, 0.4)], [dk.Event(r + 20.1, dk.BRIDGE, dk.BRIDGE_STOPPED, "")])
    assert [h["neden"] for h in ozet.ulog_holes(trial)] == ["delik (köprü akışı durdu)"]
    assert "PX4 ULog'unda delik yok" in ozet.text_report(
        ozet.clean(ozet.summarize(trial_with_a_ulog(tmp_path / "y", [], [])))
    )


def test_ozet_txt_tells_which_preset_of_the_vision_chain_ran(tmp_path):
    """A trial with the Vision chain says its preset and model in ozet.txt; one recorded before Adım 61 has the whole
    "tarif" mapping in the card, and its name is read from it. A trial without the chain has no such line."""
    folder = ornek_deneme.make(tmp_path / "zincir", "zincir")
    card = dk.read_card(folder)
    card["bloklar"]["vision_zinciri"] = {
        "tarif": "v02_onnx",
        "model": {"dosya": "/home/u/auto-follow-modeller/v0.2_384x640.onnx", "sha256": "cd" * 32},
        "guven_esigi": 0.25,
    }
    dk.write_card(folder, card)
    assert "Vision zinciri: v02_onnx   model: v0.2_384x640.onnx   güven eşiği: 0,25" in ozet.text_report(
        ozet.write_summary(folder)
    )
    card["bloklar"]["vision_zinciri"] = {"tarif": {"ad": "ground_truth", "kip": "golge"}, "model": {"dosya": None}}
    dk.write_card(folder, card)
    assert "Vision zinciri: ground_truth   model: –   güven eşiği: –" in ozet.text_report(ozet.write_summary(folder))
    plain = ornek_deneme.make(tmp_path / "duz", "duz")
    assert "Vision zinciri:" not in ozet.text_report(ozet.write_summary(plain))


def test_a_stream_video_has_no_copies_counted_not_none_of_them(tmp_path):
    """Design §6 "Kamera yayını": the yayin video has no copies (GstCameraSystem repeats no frame) and they are not
    counted per trial, so ozet does not say "%0": it says none and why; its frames a sim second are measured."""
    folder = ornek_deneme.make(tmp_path, "yayin", vision=True)
    card = dk.read_card(folder)
    card["kayitlar"] = {"video": {"boyut": "yayin", "kopya_kare": 0, "eksik_kare": 2}}  # a card of before: 0
    dk.write_card(folder, card)
    s = ozet.write_summary(folder)
    camera = s["kamera"]
    assert camera["kopya_kare"] is None and camera["kopya_yuzde"] is None and "kopya kare yok" in camera["kopya_notu"]
    assert camera["kare_hizi_sim_hz"] == pytest.approx(30.0) and camera["eksik_kare"] == 2
    text = ozet.text_report(s)
    said = "kopya kare yok (yayın: GstCameraSystem kare tekrarlamaz; ölçülmez), Gazebo'nun karesine göre eksik 2"
    assert said in text
    assert "%0" not in text.split("Kamera videosu")[1].split("\n")[0]


def test_a_video_that_lacks_frames_is_told(tmp_path):
    """Over 2 % of Gazebo's frames not in the video: its picture was found 2.2 s behind its time list (real trials of
    5.5 and 14 %), at 0.4 % it was not. A card without the counts says nothing."""
    folder = ornek_deneme.make(tmp_path, "eksik", vision=True)
    card = dk.read_card(folder)

    def told(gazebo, missing):
        card["kayitlar"] = {"video": {"boyut": "yayin", "gazebo_karesi": gazebo, "eksik_kare": missing}}
        dk.write_card(folder, card)
        s = ozet.write_summary(folder)
        return s["kamera"]["eksik_yuzde"], [u for u in s["uyarilar"] if "kamera videosunda" in u], ozet.text_report(s)

    share, warnings, text = told(16599, 907)
    assert share == 5.46 and len(warnings) == 1 and "%5,5'i eksik (907 / 16599)" in warnings[0]
    assert "Uyarı: kamera videosunda karelerin" in text
    assert told(2755, 11)[:2] == (0.4, [])
    assert told(1000, 20)[:2] == (2.0, [])
    assert told(None, None)[:2] == (None, [])
    assert told(0, 0)[:2] == (None, [])


# --- The route is the lines with a percent: the walk to where it begins is not part of it ---------------------------


def test_the_walk_to_where_the_route_begins_is_not_part_of_the_route(tmp_path):
    """The same flight, recorded once with the person where the route begins and once with a walk of 14 s to it (a
    second record in the same simulation; real: ft_hizli, 27.11.2026, 14.7 s): the same numbers of the route."""
    near = ozet.write_summary(ornek_deneme.flight(tmp_path, "yakin"))
    far = ozet.write_summary(ornek_deneme.flight(tmp_path, "uzak", minute=1, walk=ornek_deneme.WALK_S))
    assert far["rota"]["basi_sim_s"] == pytest.approx(5.0 + ornek_deneme.WALK_S)
    assert far["rota"]["sure_s"] == near["rota"]["sure_s"] == pytest.approx(20.0)
    assert near["genel"]["en_az_yarisi_goruntude_yuzde"] == pytest.approx(70.0)
    assert far["genel"] == pytest.approx(near["genel"])
    for name, numbers in near["bolumler"].items():
        assert far["bolumler"][name] == pytest.approx(numbers), name


def test_the_summary_and_the_table_tell_the_walk_before_the_route(tmp_path):
    folder = ornek_deneme.flight(tmp_path, "uzak", walk=ornek_deneme.WALK_S)
    summary = ozet.write_summary(folder)
    assert summary["rota"]["yuruyus_s"] == pytest.approx(14.0)
    assert "İnsan önce 14,0 sn rotanın başına yürüdü: rotadan sayılmadı" in (folder / "ozet.txt").read_text("utf-8")
    table = pd.read_csv(folder / ozet.table_name("uzak"))
    assert table.bolum_no[table.t_rota >= 0].iloc[0] == 2  # t_rota 0: the first line of the section duz
    assert (table.bolum_no[table.t_rota < 0] == 0).all()
    assert ozet.write_summary(ornek_deneme.flight(tmp_path, "yakin", minute=1))["rota"]["yuruyus_s"] == 0.0


def test_a_record_of_before_the_percent_column_is_read_as_before(tmp_path):
    folder = ornek_deneme.make(tmp_path, "eski_kayit", sections=False)
    ornek_deneme.read_rows(folder).drop(columns="progress").to_csv(folder / dk.TRUTH, index=False)
    summary = ozet.write_summary(folder)
    route = summary["rota"]
    assert (route["basi_sim_s"], route["sonu_sim_s"], route["sure_s"]) == (5.0, 14.98, 10.0)
    assert route["not"] is None and summary["genel"]["en_az_yarisi_goruntude_yuzde"] == pytest.approx(90.0)


@pytest.mark.parametrize("first_section", [None, 8.0])
def test_a_route_of_ones_own_is_measured_from_its_first_line(tmp_path, first_section):
    """A route file without a "bolum" line, or with work before its first one: those lines have no section but a
    percent, they are of the route."""
    folder = ornek_deneme.make(tmp_path, "kendi")
    ornek_deneme.own_route(folder, first_section)
    route = ozet.write_summary(folder)["rota"]
    assert (route["ad"], route["basi_sim_s"], route["sure_s"]) == ("benim_rotam", 5.0, 10.0)
    assert route["not"] is None


def test_of_a_route_walked_twice_in_one_record_the_first_whole_run_is_measured(tmp_path):
    """The wait between the two runs, and the second one, were taken for the route: a person always in the picture
    on the route was in it for 60 % of it."""
    folder = ornek_deneme.flight(tmp_path, "iki_kez", lost=0.0)
    rows = ornek_deneme.read_rows(folder)
    wait = rows.head(20 * ornek_deneme.RATE).assign(route=None, section=None, progress=None, visible=0.0)
    twice = pd.concat([rows[rows.t < 25.0], wait, rows[rows.route.notna()]], ignore_index=True)
    twice["t"] = np.round(np.arange(len(twice)) / ornek_deneme.RATE, 3)
    twice.to_csv(folder / dk.TRUTH, index=False)
    summary = ozet.write_summary(folder)
    route = summary["rota"]
    assert (route["kosu"], route["kosu_sayisi"], route["basi_sim_s"], route["sure_s"]) == (1, 2, 5.0, 20.0)
    assert summary["genel"]["en_az_yarisi_goruntude_yuzde"] == pytest.approx(100.0)
    said = "Uyarı: kayıtta rota 2 kez başlatılmış: yalnız 1. koşu ölçüldü (takip_testi, %0–%99, sim 5,0 → 25,0 sn)"
    assert said in (folder / "ozet.txt").read_text("utf-8")


@pytest.mark.parametrize("walk", [1.0, 0.0], ids=["with a walk to it", "where the person stands"])
def test_of_a_route_started_again_the_run_that_covers_the_most_is_measured(tmp_path, walk):
    """Stopped at 19 % and started again from the beginning: the second run."""
    folder = ornek_deneme.make(tmp_path, "yeniden")
    ornek_deneme.restart_route(folder, at=7.0, walk=walk, percent=0)
    route = ozet.write_summary(folder)["rota"]
    assert (route["kosu"], route["kosu_sayisi"], route["basi_sim_s"]) == (2, 2, 7.0 + walk)
    assert "yalnız 2. koşu ölçüldü" in route["not"] and route["yuruyus_s"] == walk


def test_a_later_section_started_during_the_record_is_a_run_of_its_own(tmp_path):
    """39 %, then the person goes to the section that begins at 48 %: the percent never went back."""
    folder = ornek_deneme.make(tmp_path, "ileri_bolum")
    ornek_deneme.restart_route(folder, at=9.0, walk=1.0, percent=48)
    route = ozet.write_summary(folder)["rota"]
    assert (route["kosu_sayisi"], route["kosu"], route["ilk_yuzde"], route["son_yuzde"]) == (2, 2, 48, 97)


def test_a_percent_that_goes_back_by_one_is_not_a_route_started_again(tmp_path):
    """18 real records: the percent goes back by one by itself (96 → 95)."""
    folder = ornek_deneme.make(tmp_path, "geri_bir")
    rows = ornek_deneme.read_rows(folder)
    rows.loc[rows.t.between(14.1, 14.2), "progress"] = "89"  # after 90
    rows.to_csv(folder / dk.TRUTH, index=False)
    route = ozet.write_summary(folder)["rota"]
    assert (route["kosu_sayisi"], route["sure_s"], route["not"]) == (1, 10.0, None)


def test_a_percent_that_goes_back_from_four_to_zero_is_the_route_started_again(tmp_path):
    """takip_testi: the person stands where the route begins for its first 5 % (7.2 s); started again there, the
    percent goes back by less than in any other place, and there is no walk."""
    folder = ornek_deneme.make(tmp_path, "bas_yeniden")
    ornek_deneme.restart_route(folder, at=5.5, walk=0.0, percent=0)  # 4 -> 0
    route = ozet.write_summary(folder)["rota"]
    assert (route["kosu"], route["kosu_sayisi"], route["basi_sim_s"]) == (2, 2, 5.5)


@pytest.mark.parametrize(
    ("told", "runs"),
    [((6.99, "takip_testi"), 2), ((6.99, "/ev/takip_testi.txt duz"), 2), ((6.99, "takpi_testi"), 1),
     ((5.02, "takip_testi"), 1), ((11.0, "takip_testi"), 1), (None, 1)],
    ids=["again", "by its file", "a name refused", "the first start, noted late", "past the beginning", "no command"],
)  # fmt: skip
def test_the_command_tells_a_route_started_again_where_the_percent_cannot(tmp_path, told, runs):
    """The percent was 0 and is 0 again: only the command in the events tells it."""
    events = [dk.Event(4.99, "gazebo", "komut: rota takip_testi")]
    events += [dk.Event(told[0], "gazebo", f"komut: rota {told[1]}")] if told else []
    folder = ornek_deneme.make(tmp_path, "bas_yeniden", events=tuple(events))
    ornek_deneme.restart_route(folder, at=7.0, walk=0.0, percent=0)
    rows = ornek_deneme.read_rows(folder)
    rows.loc[rows.t.between(5.0, 6.999), "progress"] = "0"
    rows.to_csv(folder / dk.TRUTH, index=False)
    route = ozet.write_summary(folder)["rota"]
    assert (route["kosu_sayisi"], route["basi_sim_s"]) == (runs, 7.0 if runs == 2 else 5.0)


def test_a_record_that_ends_on_the_walk_to_a_new_run_leaves_the_walk_out_and_says_so(tmp_path):
    folder = ornek_deneme.make(tmp_path, "yuruyuste_bitti")
    ornek_deneme.restart_route(folder, at=14.0, walk=2.0, percent=0)
    route = ozet.write_summary(folder)["rota"]
    assert (route["kosu_sayisi"], route["sonu_sim_s"], route["sure_s"]) == (1, 13.98, 9.0)
    assert route["not"].startswith("rota sonra yeniden başlatılmış")


def test_a_record_whose_person_only_walked_to_where_the_route_begins_says_so(tmp_path):
    route = ozet.write_summary(ornek_deneme.make(tmp_path, "yalniz_yuruyus", sections=False))["rota"]
    assert route["ilk_yuzde"] is None and route["not"].startswith("rota kayıtta hiç başlamamış")


@pytest.mark.parametrize(("begin", "percent"), [(7.0, 20), (5.12, 1), (5.02, 0)])
def test_a_record_that_began_after_its_route_says_where_in_it(tmp_path, begin, percent):
    """Also in the first 1 %: such a record is up to 3 s of takip_testi later than one of the whole route."""
    begun = (dk.Event(begin, "kayit", "kayıt başladı"),)
    route = ozet.write_summary(ornek_deneme.make(tmp_path, "gec", begin=begin, events=begun))["rota"]
    assert route["ilk_yuzde"] == percent
    assert route["not"].startswith(f"kayıt rota yürürken başlamış (%{percent}): ") and "önce başlat" in route["not"]


def test_a_route_started_in_the_first_second_of_the_record_did_not_run_before_it(tmp_path):
    command = (dk.Event(4.99, "gazebo", "komut: rota takip_testi"),)
    folder = ornek_deneme.make(tmp_path, "hemen", begin=4.5, events=command)
    assert ozet.write_summary(folder)["rota"]["not"] is None
    unknown = ornek_deneme.make(tmp_path, "kayitsiz", minute=1, begin=5.0)  # not recorded by sim_kayit: no commands
    assert ozet.write_summary(unknown)["rota"]["not"] is None


def test_a_route_started_at_a_section_during_the_record_says_where_in_it(tmp_path):
    folder = ornek_deneme.make(tmp_path, "bolumden")
    rows = ornek_deneme.read_rows(folder)
    rows.loc[rows.t < 10.0, ["route", "section", "progress"]] = None
    rows.to_csv(folder / dk.TRUTH, index=False)
    route = ozet.write_summary(folder)["rota"]
    assert route["ilk_yuzde"] == 50 and route["not"].startswith("ölçülen kısım rotanın %50 noktasından başlıyor")


# --- The summary never writes over a record -------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["algılama", "algilama", "af_los", "gercek_degerler", "kamera_kareler"])
def test_the_summary_of_a_trial_named_as_a_record_leaves_the_record_as_it_is(tmp_path, name):
    """Its table was written over the record of that name: the first summary said nothing, the next one stopped."""
    folder = ornek_deneme.make(tmp_path, name, vision=True)
    raw = {f.name: f.read_bytes() for f in folder.iterdir() if f.is_file()}
    first = ozet.write_summary(folder)
    again = ozet.write_summary(folder)
    assert {n: (folder / n).read_bytes() for n in raw} == raw
    assert again == first and again["algilama"]["kare"] == 300
    table = pd.read_csv(folder / ozet.table_name(name))
    assert ozet.table_name(name) == f"{dk.clean_name(name)}_tablo.csv" and "t_rota" in table


# --- A record cut short ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize("content", [b"", b"ULog\x01\x12\x35\x01", b"not a ULog at all, but long enough to be read"])
def test_a_ulog_that_cannot_be_read_is_a_warning_and_the_rest_is_measured(tmp_path, content):
    """PX4 or the computer stopped as the log began: the summary stopped with it, the ground truth unmeasured."""
    folder = ornek_deneme.make(tmp_path, "kesik")
    (folder / dk.ULOG).write_bytes(content)
    summary = ozet.write_summary(folder)
    assert summary["px4"] is None and summary["genel"]["en_az_yarisi_goruntude_yuzde"] == pytest.approx(90.0)
    assert "Uyarı: px4.ulg okunamadı, dosya boş ya da bozuk" in (folder / "ozet.txt").read_text(encoding="utf-8")


def test_a_ulog_that_ended_before_the_position_of_the_drone_is_a_warning(tmp_path, monkeypatch):
    folder = ornek_deneme.make(tmp_path, "cok_kisa")
    (folder / dk.ULOG).write_bytes(b"")
    status = pd.DataFrame({"timestamp": [5_000_000], "nav_state": [4], "t": [5.0]})
    monkeypatch.setattr(ozet, "read_ulog", lambda path: {"vehicle_status": status})
    summary = ozet.write_summary(folder)
    assert summary["px4"] is None and any("dronun konumu yok" in u for u in summary["uyarilar"])


@pytest.mark.parametrize("content", [None, b""], ids=["not there", "empty"])
def test_without_the_ground_truth_the_command_says_so_in_turkish(tmp_path, monkeypatch, capsys, content):
    folder = ornek_deneme.make(tmp_path, "yarim")
    (folder / dk.TRUTH).unlink()
    if content is not None:
        (folder / dk.TRUTH).write_bytes(content)
    monkeypatch.setattr("sys.argv", ["ozet", "yarim", "--kok", str(tmp_path)])
    assert ozet.main() == 1
    printed = capsys.readouterr().out
    assert printed.startswith("HATA: ") and "gercek_degerler.csv yok ya da boş" in printed and "Errno" not in printed


@pytest.mark.parametrize("cut", ["progress", "section"])
def test_a_last_line_cut_short_is_not_read(tmp_path, cut):
    """The computer lost its power: "99" ended as "9", and the route was "2 kez başlatılmış"; cut in the name of the
    section it was "sonra yeniden başlatılmış"."""
    folder = ornek_deneme.make(tmp_path, "elektrik", end=14.995)
    path = folder / dk.TRUTH
    whole = path.read_text("utf-8").splitlines(keepends=True)
    last = next(i for i, line in enumerate(whole) if line.endswith(",99\n"))
    line = whole[last].rstrip("\n")
    path.write_text("".join(whole[:last]) + (line[:-1] if cut == "progress" else line[: line.rindex(",") - 2]), "utf-8")
    route = ozet.write_summary(folder)["rota"]
    assert (route["kosu_sayisi"], route["son_yuzde"], route["not"]) == (1, 98, None)
    assert route["sonu_sim_s"] == float(whole[last - 1].split(",")[0])


# --- The losses in the runs of the route that are not measured ------------------------------------------------------


@pytest.mark.parametrize(
    ("drop", "measured", "run", "section"), [(6.0, 2, 1, "duz"), (17.0, 1, 2, "duz"), (16.9, 1, 2, "duz")]
)
def test_a_loss_in_a_run_that_is_not_measured_has_its_own_reason_section_and_run(
    tmp_path, drop, measured, run, section
):
    """The record of 05.12 13:19: a loss on model_testi was "rota_sonu: rota bittikten sonra" in "rota sonrası"."""
    folder = ornek_deneme.two_runs(tmp_path, "iki_kosu", drop, measured)
    summary = ozet.write_summary(folder)
    assert (summary["rota"]["kosu"], summary["rota"]["kosu_sayisi"]) == (measured, 2)
    (lost,) = summary["modlar"]["takipten_dusus"]
    assert lost["not"] == f"kayip: takip modu kendisi bıraktı (ölçülmeyen {run}. koşuda)"
    assert (lost["bolum"], lost["kosu"]) == (section, run)
    assert summary["modlar"]["ilk_takip_kaybi_t_rota_s"] is None  # t_rota is the measured run's
    assert f"bölüm {section})  kayip: " in (folder / "ozet.txt").read_text("utf-8")


def test_a_mode_changed_by_hand_in_a_run_that_is_not_measured_stays_by_hand(tmp_path):
    folder = ornek_deneme.two_runs(tmp_path, "elle", 6.0, 2, command_before_drop=True)
    (left,) = ozet.write_summary(folder)["modlar"]["takipten_dusus"]
    assert left["not"].startswith("elle: ") and left["kosu"] == 1  # the interface counts those that begin with "elle"


def test_a_loss_between_two_runs_is_after_the_route(tmp_path):
    (left,) = ozet.write_summary(ornek_deneme.two_runs(tmp_path, "arada", 15.5, 1))["modlar"]["takipten_dusus"]
    assert (left["not"], left["bolum"], left["kosu"]) == ("rota_sonu: rota bittikten sonra", "rota sonrası", None)


def test_a_flight_of_follow_target_is_measured_by_its_own_topics_although_m15_publishes_too(tmp_path):
    """m15 publishes auto_follow_status in every mode: a ULog of Follow Target has it too (25.12.2026)."""
    trial = trial_with_a_ulog(tmp_path, [], [])
    t = trial.ulog["vehicle_local_position"].t
    estimate = {"t": t, "valid": 1, "stale": 0, "pos_est[0]": 0.0, "pos_est[1]": 0.0}
    trial.ulog["follow_target_estimator"] = pd.DataFrame(estimate)
    trial.ulog["follow_target"] = pd.DataFrame({"t": t[::25]})
    trial.ulog["auto_follow_status"] = pd.DataFrame({"t": t})
    px4 = ozet.summarize(trial)["px4"]
    assert "Follow Target" in px4["kaynak"]
    assert px4["genel"]["konum_mesaji_hizi_hz"] == pytest.approx(2.0, abs=0.1)


def test_the_summary_says_why_there_is_nothing_section_by_section(tmp_path):
    """A route without takip_testi's sections (model_testi, a route of one's own): the reason once, not only silence."""
    own = ornek_deneme.make(tmp_path, "kendi", minute=1, route="model_testi")
    known = ornek_deneme.make(tmp_path, "bilinen", minute=2)
    assert ozet.text_report(ozet.clean(ozet.write_summary(own))).count(ozet.NO_SECTIONS) == 1
    assert ozet.NO_SECTIONS not in ozet.text_report(ozet.clean(ozet.write_summary(known)))
