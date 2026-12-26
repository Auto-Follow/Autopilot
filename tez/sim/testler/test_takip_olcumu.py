"""The follow measurement (takip_olcumu.py): the order of its runs, what makes a run count, the result of every
section and the table. No simulation: the summaries are the parts of ozet.json the measurement reads."""

import json
import os
import signal
import time
from dataclasses import replace
from xml.etree import ElementTree

import numpy as np
import pytest
import yaml

import ornek_deneme
import ozet
import takip_olcumu as to


def summary(percent=100.0, drop=None, speed=1.0, messages=3000, holes=(), sections=to.SECTIONS, last=100.0, walked=1.4):
    """What takip_olcumu reads of ozet.json; percent: of every section, or of some by name."""
    of = percent if isinstance(percent, dict) else {}
    usual = 100.0 if isinstance(percent, dict) else percent
    drops = [] if drop is None else [{"not": drop[1], "bolum": drop[0], "t_rota_s": 32.5, "kosu": 1}]
    return {
        "kart": {"sim": {"sim_hizi_ortalama": speed}},
        "rota": {
            "sure_s": 100.0,
            "basi_sim_s": 50.0,
            "son_yuzde": last,
            "insan_hizi": {"hiz_m_s": walked, "degisti": False},
        },
        "bolumler": {s: {"en_az_yarisi_goruntude_yuzde": of.get(s, usual), "kayip_sayisi": 0} for s in sections},
        "modlar": {
            "takip_girisi": [{"mod": "AUTO FOLLOW", "t_rota_s": -5.0}],
            "takipten_dusus": drops,
            "araliklar": [[45.0, None if drop is None else 82.5]],
        },
        "px4": {
            "genel": {"kabul_edilen_mesaj": messages, "hedef_yok_mesaji": 0},
            "ulog_delikleri": [{"sure_s": s} for s in holes],
        },
    }


LOST = "kayip: takip modu kendisi bıraktı"
PI = to.Case(1.4, "pi", "varsayilan", 1)
LAPTOP = to.Case(1.4, "dizustu", "varsayilan", 1)


def test_the_plan_has_72_runs_and_every_setting_once_before_any_is_repeated():
    plan = to.plan()
    assert len(plan) == len(set(plan)) == 72
    assert len({(c.speed, c.timing, c.setting) for c in plan[:24]}) == 24
    assert [c.repeat for c in plan] == [1] * 24 + [2] * 24 + [3] * 24


def test_the_name_of_a_run_says_its_setting_and_is_read_back():
    case = to.Case(1.4, "pi", "varsayilan", 2)
    assert case.name == "1.4_pi_varsayilan_2"
    assert to.Case.read(case.name) == case
    assert all(to.Case.read(c.name) == c for c in to.plan())


def test_a_section_is_followed_when_half_of_the_person_is_seen_for_95_percent_of_it():
    results = to.section_results(summary({"donus": 95.0, "slalom": 94.9}))
    assert results["donus"] == to.FOLLOWED
    assert results["slalom"] == to.STRUGGLED
    assert set(results) == set(to.SECTIONS)


def test_the_section_the_mode_gave_up_in_is_lost_and_the_later_ones_are_not_measured():
    results = to.section_results(summary(drop=("dur_kalk", LOST)))
    assert [results[s] for s in to.SECTIONS] == [to.FOLLOWED] * 2 + [to.LOST] + [to.NOT_MEASURED] * 4


def test_a_drop_after_the_route_is_no_loss():
    after = summary(drop=("rota sonrası", "rota_sonu: rota bittikten sonra"))
    assert set(to.section_results(after).values()) == {to.FOLLOWED}


def test_a_section_that_is_not_in_the_record_is_not_measured():
    results = to.section_results(summary(sections=("yerinde", "duz")))
    assert results["duz"] == to.FOLLOWED
    assert results["geri"] == to.NOT_MEASURED


def test_a_run_counts_when_the_sim_the_directions_the_mode_and_the_ulog_were_right():
    assert to.invalid_reasons(summary(), PI) == []
    assert to.invalid_reasons(summary(messages=1000), LAPTOP) == []


@pytest.mark.parametrize(
    ("made", "word"),
    [
        (summary(speed=0.94), "sim hızı"),
        (summary(speed=None), "sim hızı"),
        (summary(messages=2600), "yön"),
        (summary(holes=(0.3, 0.3)), "ULog"),
        (summary() | {"px4": None}, "ULog"),
        (summary(drop=("yerinde", "elle: yer istasyonu modu değiştirdi")), "elle"),
        (summary(last=60.0), "yarım"),
        (summary(walked=None), "rotadaki gibi"),  # the chosen speed never reached the plugin (22.12)
        (summary(walked=2.5), "2,5 m/s"),
    ],
)
def test_a_run_does_not_count_and_says_why(made, word):
    reasons = to.invalid_reasons(made, PI)
    assert len(reasons) == 1
    assert word in reasons[0]


def test_a_run_whose_mode_was_not_on_before_the_route_does_not_count():
    late = summary()
    late["modlar"]["araliklar"] = [[51.0, None]]
    assert "AUTO FOLLOW" in to.invalid_reasons(late, PI)[0]


def test_a_route_the_mode_gave_up_on_need_not_be_finished():
    assert to.invalid_reasons(summary(drop=("duz", LOST), last=20.0), PI) == []


def test_a_finished_route_was_last_told_at_99_percent():
    assert to.invalid_reasons(summary(last=99.0), PI) == []


def test_the_directions_are_counted_only_while_the_mode_followed():
    """The mode stops counting when it gives up: 32.5 s of a route of 100 s, 30 a second."""
    assert to.invalid_reasons(summary(drop=("duz", LOST), messages=975), PI) == []


@pytest.mark.parametrize(
    ("three", "text"),
    [
        ([to.FOLLOWED] * 3, "izliyor"),
        ([to.FOLLOWED, to.STRUGGLED, to.FOLLOWED], "zorlanıyor 1/3"),
        ([to.LOST, to.FOLLOWED, to.STRUGGLED], "kaybetti 1/3"),
        ([to.LOST, to.NOT_MEASURED, to.NOT_MEASURED], "kaybetti 1/3"),
        ([to.NOT_MEASURED] * 3, "ölçülemedi"),
        ([to.FOLLOWED, to.NOT_MEASURED, to.NOT_MEASURED], "izliyor 1/3"),
        ([to.FOLLOWED] * 2, "izliyor 2/3"),
        ([], "–"),
    ],
)
def test_three_repeats_become_one_cell(three, text):
    assert to.cell(three) == text


def test_a_speed_is_followed_only_if_every_section_of_every_repeat_is():
    good = dict.fromkeys(to.SECTIONS, to.FOLLOWED)
    assert to.followed([good] * 3)
    assert not to.followed([good] * 2)
    assert not to.followed([good, good, good | {"duz": to.STRUGGLED}])


def test_the_highest_followed_speed_is_a_measured_one_with_no_slower_failure():
    good = dict.fromkeys(to.SECTIONS, to.FOLLOWED)
    bad = good | {"duz": to.LOST}
    runs = {to.Case(v, "pi", "varsayilan", r): good for v in (0.8, 1.4) for r in (1, 2, 3)}
    runs |= {to.Case(2.5, "pi", "varsayilan", r): bad for r in (1, 2, 3)}
    runs |= {to.Case(3.5, "pi", "varsayilan", r): good for r in (1, 2, 3)}
    assert to.highest_followed(runs, "pi", "varsayilan") == 1.4
    assert to.highest_followed(runs, "pi", "hizli") is None


def write_run(root, case, attempt, made):
    made["rota"]["insan_hizi"]["hiz_m_s"] = case.speed
    trial = root / case.name / str(attempt) / "2026-12-22_18-00-00_x"
    trial.mkdir(parents=True)
    (trial / "ozet.json").write_text(json.dumps(made), encoding="utf-8")


def test_a_finished_run_is_not_run_again_and_an_invalid_one_is_until_the_limit(tmp_path):
    first, second, third = to.plan()[:3]
    write_run(tmp_path, first, 1, summary(messages=99999))
    for attempt in range(1, to.ATTEMPTS + 1):
        write_run(tmp_path, second, attempt, summary(speed=0.5))
    write_run(tmp_path, third, 1, summary(speed=0.5))
    waiting = to.remaining(tmp_path, to.plan())
    assert first not in waiting
    assert second not in waiting  # reported, not tried for ever
    assert waiting[0] == third
    assert to.next_folder(tmp_path, third.name) == tmp_path / third.name / "2"


def test_the_table_reads_the_valid_attempt(tmp_path):
    case = to.plan()[0]
    write_run(tmp_path, case, 1, summary(speed=0.5, percent=0.0))
    write_run(tmp_path, case, 2, summary(messages=99999))
    runs = to.valid_runs(tmp_path)
    assert list(runs) == [case]
    assert set(to.section_results(runs[case]).values()) == {to.FOLLOWED}


def test_the_preset_of_a_run_has_its_own_drone_ports_and_folder(tmp_path):
    vision = tmp_path / "Vision"
    (vision / "config/tarifler").mkdir(parents=True)
    (vision / "config/profil").mkdir()
    (vision / "config/tarifler/p.yaml").write_text("ad: p\nprofil: sim\nbozucu: {gecikme_ms: 45, her: 1}\n")
    (vision / "config/profil/sim.yaml").write_text("kare_kaynagi: {tur: gz, dunya: duz_alan, dron: x500_kamera_35_0}\n")
    told = yaml.safe_load(to.chain_preset(vision, "p", 2, tmp_path).read_text(encoding="utf-8"))
    assert told["bozucu"] == {"gecikme_ms": 45, "her": 1}  # the preset itself stays
    assert told["kare_kaynagi"]["dron"] == "x500_kamera_35_2"
    assert told["mavlink"]["baglanti"] == "udpin:127.0.0.1:14542"  # PX4 instance 2 sends there
    ports = [told["durum"]["adresler"][0], told["komut"]["adres"]]
    other = yaml.safe_load(to.chain_preset(vision, "p", 1, tmp_path).read_text(encoding="utf-8"))
    assert not {*ports} & {other["durum"]["adresler"][0], other["komut"]["adres"], "127.0.0.1:5610", "127.0.0.1:5611"}
    assert told["kayit"]["kok"].startswith(str(tmp_path))


def test_instance_0_is_the_teams_own_sim():
    with pytest.raises(SystemExit):
        to.arguments(["kos", "1.4_pi_varsayilan_1", "--vision", "x", "--kok", "y", "--ornek", "0"])


def test_the_world_of_a_run_is_the_teams_without_the_video_stream_and_the_playback_record(tmp_path):
    """The stream (x264, ~2 cores a simulation) goes to QGroundControl, which no run has, and nobody plays a run again
    (half of its disk space); everything else stays."""
    own = to.world_without_stream(tmp_path).read_text(encoding="utf-8")
    teams = (to.SIM / "worlds/duz_alan.sdf").read_text(encoding="utf-8")
    assert "GstCameraSystem" in teams
    assert "GstCameraSystem" not in own
    assert "gz::sim::systems::LogRecord" in teams
    assert "gz::sim::systems::LogRecord" not in own
    assert own.count("<plugin") == teams.count("<plugin") - 2
    assert own.count("</plugin>") == teams.count("</plugin>") - 1
    assert "gz-sim-sensors-system" in own
    ElementTree.fromstring(own)


def test_the_largest_tilt_and_turn_are_those_of_the_following_only():
    t = np.array([0.0, 1.0, 2.0, 3.0])
    half = np.radians([0.0, 10.0, 20.0, 60.0]) / 2  # pitch; the last one after the mode was left
    attitude = {"timestamp": t * 1e6, "q[1]": np.zeros(4), "q[2]": np.sin(half)}
    rates = {"timestamp": t * 1e6, "xyz[2]": np.radians([0.0, -30.0, 5.0, 90.0])}
    found = to.motion(attitude, rates, [(0.5, 2.5)])
    assert found["egim_en_cok_derece"] == pytest.approx(20.0)
    assert found["donus_en_cok_derece_s"] == pytest.approx(30.0)


def test_the_second_table_gives_the_worst_repeat(tmp_path):
    for repeat, (error, tilt) in enumerate([(1.0, 5.0), (3.0, 25.0)], start=1):
        made = summary(messages=99999)
        made["px4"]["genel"] |= {"kayip_bekle_girisi": 0, "gecikme_ortanca_ms": 60.0}
        case = to.Case(0.8, "pi", "varsayilan", repeat)
        write_run(tmp_path, case, 1, made)
        trial = next((tmp_path / case.name / "1").glob("20*"))
        moved = {"egim_en_cok_derece": tilt, "donus_en_cok_derece_s": 9.0}
        moved |= {"uzaklik_hatasi_mutlak_p95_m": error, "en_uzun_kayip_s": 0.0}
        (trial / to.MOTION).write_text(json.dumps(moved))
    row = next(
        r for r in to.table(tmp_path).split("Hareket")[1].splitlines() if r.startswith("| pi | varsayılan | 0.8")
    )
    assert [c.strip() for c in row.strip("|").split("|")][3:] == ["3.0", "0.0", "0", "25", "9", "60"]


def test_the_distance_is_measured_only_while_the_mode_followed(tmp_path):
    """After Hold the person walks on and the drone stays: that distance says nothing about the following."""
    folder = ornek_deneme.make(tmp_path, "ft")
    whole = ozet.write_summary(folder)
    trial = ozet.read_trial(folder)
    found = to.followed_metrics(trial, to.spans(whole))
    assert found["en_uzun_kayip_s"] <= whole["genel"]["en_uzun_kayip_s"]
    inside = trial.truth[(trial.truth.t >= to.spans(whole)[0][0]) & (trial.truth.t <= to.spans(whole)[-1][1])]
    assert found["takip_s"] == pytest.approx(sum(b - a for a, b in to.spans(whole)), abs=0.05)
    assert found["uzaklik_hatasi_mutlak_p95_m"] <= abs(inside.ground_distance - 11.4).max() + 1e-6


def test_the_settings_are_named_by_their_parameters_in_the_table():
    assert to.setting_text("varsayilan") == "varsayılan"
    assert to.setting_text("hizli") == "AF_VEL_MAX 5, AF_K_FF 1"
    assert to.setting_text("hizsiniri") == "AF_VEL_MAX 5"


# --- part C: a run of A with one thing nearer to the real flight -----------------------------------------------------


def model_case(speed=1.4, setting="varsayilan", repeat=1, condition="model"):
    return to.Case(speed, "pi", setting, repeat, condition)


def test_the_name_of_a_run_of_part_c_ends_with_its_condition():
    case = model_case(repeat=2, condition="model15m")
    assert case.name == "1.4_pi_varsayilan_2_model15m"
    assert to.Case.read(case.name) == case
    assert to.Case.read("1.4_pi_varsayilan_2").condition == ""  # the names of A stay
    with pytest.raises(ValueError, match="bilinmeyen"):
        to.Case.read("1.4_pi_varsayilan_2_bilinmeyen")


def test_part_c_has_the_two_followed_speeds_with_the_settings_that_follow_them():
    plan = to.plan_c(["model", "model15m"])
    assert len(plan) == len(set(plan)) == 2 * 2 * to.REPEATS
    assert {(c.speed, c.setting) for c in plan} == {(1.4, "varsayilan"), (2.5, "hizsiniri")}
    assert {c.speed for c in plan[: 2 * to.REPEATS]} == {1.4}  # the slower speed first: it decides about the faster


def test_a_faster_speed_is_not_run_where_the_slower_one_is_not_followed(tmp_path):
    plan = to.plan_c(["model", "model15m"])
    for case in plan:
        if case.speed == 1.4:
            lost = summary(messages=99999, drop=("duz", LOST), speed=to.MODEL_SPEED)
            write_run(tmp_path, case, 1, lost if case.name == "1.4_pi_varsayilan_2_model15m" else good_run())
    waiting = to.remaining(tmp_path, plan)
    assert {c.condition for c in waiting} == {"model"}
    assert {c.speed for c in waiting} == {2.5}


def good_run():
    return summary(messages=99999, speed=to.MODEL_SPEED)


def test_the_faster_speed_waits_for_every_repeat_of_the_slower_one(tmp_path):
    plan = to.plan_c(["model"])
    for case in plan[:2]:
        write_run(tmp_path, case, 1, good_run())
    assert [c.name for c in to.remaining(tmp_path, plan)] == ["1.4_pi_varsayilan_3_model"]


def test_a_run_with_the_real_model_counts_at_its_own_slower_sim_speed():
    """The laptop needs ~90 ms for a frame, the Pi 33: the simulation is slowed, so that no frame is left out."""
    assert to.invalid_reasons(summary(speed=to.MODEL_SPEED), model_case()) == []
    assert "sim hızı" in to.invalid_reasons(summary(speed=0.9 * to.MODEL_SPEED), model_case())[0]
    assert to.invalid_reasons(summary(speed=1.0), model_case(condition="15m")) == []


def vision_with(tmp_path, preset):
    vision = tmp_path / "Vision"
    (vision / "config/tarifler").mkdir(parents=True)
    (vision / "config/profil").mkdir()
    (vision / f"config/tarifler/{to.MODEL_PRESET}.yaml").write_text(preset)
    (vision / "config/profil/sim.yaml").write_text("kare_kaynagi: {tur: gz, dunya: duz_alan, dron: x500_kamera_35_0}\n")
    return vision


def test_the_directions_of_the_real_model_are_as_old_as_on_the_pi(tmp_path):
    """Its preset, with the Pi's 45 ms; the model file is the user's (the home folder of a run is empty)."""
    preset = "ad: m\nprofil: sim\nalgilayici: {tur: opencv_onnx, model: ~/m.onnx, guven: 0.4}\n"
    told = yaml.safe_load(
        to.chain_preset(vision_with(tmp_path, preset), to.MODEL_PRESET, 1, tmp_path, to.MODEL_AGE_MS).read_text()
    )
    assert told["bozucu"] == {"gecikme_ms": 45, "her": 1}
    assert told["algilayici"]["model"] == str(to.Path.home() / "m.onnx")
    assert told["algilayici"]["guven"] == 0.4


def test_the_wind_is_written_into_the_world_of_the_run_only(tmp_path):
    calm = to.own_world(tmp_path / "a", to.CONDITIONS["model"]).read_text(encoding="utf-8")
    windy = to.own_world(tmp_path / "b", to.CONDITIONS["modelruzgar"]).read_text(encoding="utf-8")
    assert "<wind>" not in calm
    world = ElementTree.fromstring(windy.lstrip("\ufeff")).find("world")
    assert world.findtext("wind/linear_velocity") == f"{to.WIND_SPEED:g} 0 0"
    assert [p.get("name") for p in world.iter("plugin")].count("gz::sim::systems::WindEffects") == 1


def test_the_height_of_a_run_is_the_take_off_height_and_the_settings_stay():
    assert to.parameters(model_case(condition="model15m")) == {"MIS_TAKEOFF_ALT": 15}
    assert to.parameters(model_case(2.5, "hizsiniri")) == {"AF_VEL_MAX": 5}  # 9 m is the airframe's own
    assert to.parameters(PI) == {}


def test_the_model_is_judged_only_while_the_mode_followed(tmp_path):
    """Found frames and the longest time without the person, of the frames in the time the mode was on."""
    folder = ornek_deneme.make(tmp_path, "ft", vision=True)
    trial = ozet.read_trial(folder)
    during = [(trial.route_start, trial.route_start + 10.0)]
    found = to.model_metrics(trial, during)
    d = trial.detections
    assert found["kare"] == int(((d.t_kare >= during[0][0]) & (d.t_kare <= during[0][1])).sum())
    assert 0 <= found["yakalama_yuzde"] <= 100
    assert found["en_uzun_bulunamama_s"] >= 0


def test_the_longest_time_without_the_person_is_between_two_found_frames():
    t = np.array([0.0, 0.1, 0.2, 0.3, 0.4, 0.5])
    found = np.array([True, False, False, True, False, True])
    assert to.longest_gap(t, found) == pytest.approx(0.3)
    assert to.longest_gap(t, np.zeros(6, dtype=bool)) == pytest.approx(0.5)


def test_the_table_of_part_c_names_the_condition(tmp_path):
    for case in to.plan_c(["model"]):
        write_run(tmp_path, case, 1, good_run())
    text = to.table_c(tmp_path)
    row = next(r for r in text.splitlines() if r.startswith("| gerçek model, 9 m | varsayılan | 1.4"))
    assert row.count("izliyor") == len(to.SECTIONS)
    assert "72" not in text.splitlines()[0]


# --- part D: how late a direction may be and how long the person may be hidden ---------------------------------------


def hidden_case(speed=1.4, setting="varsayilan", repeat=1, condition="sakla0.5"):
    return to.Case(speed, "pi", setting, repeat, condition)


def test_part_d_has_42_runs_and_every_value_once_before_any_is_repeated():
    plan = to.plan_d()
    assert len(plan) == len(set(plan)) == 42
    assert [c.repeat for c in plan] == [1] * 14 + [2] * 14 + [3] * 14
    assert all(to.Case.read(c.name) == c for c in plan)
    assert {c.setting for c in plan if c.speed == 1.4} == {"varsayilan"}
    assert {c.setting for c in plan if c.speed == 2.5} == {"hizsiniri"}
    assert not {c.name for c in plan} & {c.name for c in [*to.plan(), *to.plan_c(to.CONDITIONS)]}


def test_the_delay_and_the_rate_of_part_d_are_changed_one_at_a_time():
    changed = {name: (t.age_ms, t.rate) for name, t in to.TIMINGS_D.items()}
    assert changed.pop("seyrek") == (45, 10)  # the Pi's delay, the laptop's rate
    assert {rate for _, rate in changed.values()} == {30}
    assert sorted(age for age, _ in changed.values()) == [90, 130, 200, 300, 400]


def test_the_disturber_of_the_preset_gets_the_delay_and_the_rate(tmp_path):
    vision = vision_with(tmp_path, "ad: p\nprofil: sim\n")
    told = yaml.safe_load(to.chain_preset(vision, to.MODEL_PRESET, 1, tmp_path, 45, 3).read_text(encoding="utf-8"))
    assert told["bozucu"] == {"gecikme_ms": 45, "her": 3}


def test_a_faster_speed_of_part_d_does_not_wait_for_the_slower_one(tmp_path):
    for repeat in (1, 2, 3):
        write_run(tmp_path, to.Case(1.4, "g130", "varsayilan", repeat), 1, summary(messages=99999, drop=("duz", LOST)))
    left = to.remaining(tmp_path, to.plan_d())
    assert len(left) == 39
    assert to.Case(2.5, "g130", "hizsiniri", 1) in left


def test_the_person_is_hidden_at_other_places_of_the_route_in_every_repeat():
    first = [to.hide_times(hidden_case(repeat=r), 60) for r in (1, 2, 3)]
    assert first == [[10, 25, 40, 55], [15, 30, 45, 60], [20, 35, 50]]
    assert to.hide_times(to.Case(1.4, "g200", "varsayilan", 1), 60) == []


@pytest.mark.parametrize(("sent", "waits", "counts"), [(6, 6, True), (6, 5, True), (6, 4, False), (0, 0, False)])
def test_a_run_whose_hiding_did_not_reach_the_mode_does_not_count(sent, waits, counts):
    made = summary() | {"hareket": {"saklama": sent}}
    made["px4"]["genel"]["kayip_bekle_girisi"] = waits
    reasons = to.invalid_reasons(made, hidden_case())
    assert (not reasons) == counts
    if not counts:
        assert "kaybol" in reasons[0]


def test_the_table_of_part_d_has_part_a_to_compare_with(tmp_path):
    write_run(tmp_path, to.Case(1.4, "pi", "varsayilan", 1), 1, summary(messages=99999))
    for case in to.plan_d():
        if case.timing == "g200":
            write_run(tmp_path, case, 1, summary(messages=99999))
    lines = to.table_d(tmp_path).splitlines()
    rows = [r for r in lines if r.startswith("| 45 ms, 30 yön/sn | varsayılan | 1.4")]
    assert "izliyor 1/3" in rows[0]
    row = next(r for r in lines if r.startswith("| 200 ms, 30 yön/sn | varsayılan | 1.4"))
    assert row.count("izliyor") == len(to.SECTIONS)


def test_part_d3_changes_only_the_acceleration_of_the_runs_that_lost_the_person(tmp_path):
    plan = to.plan_d3()
    assert len(plan) == len(set(plan)) == 18
    assert [c.repeat for c in plan] == [1] * 6 + [2] * 6 + [3] * 6
    assert all(to.Case.read(c.name) == c for c in plan)
    assert {(c.speed, c.timing) for c in plan} == {(2.5, "pi")}
    changed = [to.parameters(c) for c in plan]
    assert {p.pop("AF_ACC_MAX") for p in changed} == {1, 1.5}
    assert all(p == to.SETTINGS["hizsiniri"] for p in changed)
    write_run(tmp_path, plan[0], 1, summary(messages=99999))
    row = next(r for r in to.table_d3(tmp_path).splitlines() if "AF_ACC_MAX 1.5" in r)
    assert row.startswith("| 45 ms, 30 yön/sn | AF_VEL_MAX 5, AF_ACC_MAX 1.5 | 2.5")


# --- part E: no direction at all for a moment ------------------------------------------------------------------------


def silent_case(condition="sus0.4", repeat=1):
    return to.Case(1.4, "pi", "varsayilan", repeat, condition)


def test_part_e_has_15_runs_with_the_settings_of_part_d():
    plan = to.plan_e()
    assert len(plan) == len(set(plan)) == 15
    assert [c.repeat for c in plan] == [1] * 5 + [2] * 5 + [3] * 5
    assert all(to.Case.read(c.name) == c for c in plan)
    assert {(c.speed, c.timing, c.setting) for c in plan} == {(1.4, "pi", "varsayilan"), (2.5, "pi", "hizsiniri")}
    assert not {c.name for c in plan} & {c.name for c in [*to.plan(), *to.plan_d(), *to.plan_d3()]}


def test_the_directions_stop_where_the_person_was_hidden_in_part_d():
    for repeat in (1, 2, 3):
        assert to.hide_times(silent_case(repeat=repeat), 60) == to.hide_times(hidden_case(repeat=repeat), 60)


def test_the_silences_are_the_gaps_between_the_directions_px4_got():
    """The log has the last arrival 50 times a second: the same one again is no new direction."""
    t = np.arange(0, 10, 1 / 50)
    arrived = np.floor(t * 30) / 30
    stopped = np.where((t >= 4) & (t < 4.4), arrived[np.searchsorted(t, 4)], arrived)
    during = [(1.0, 9.0)]
    assert to.silences(arrived * 1e6, during, 0.4) == []
    (one,) = to.silences(stopped * 1e6, during, 0.4)
    assert one == pytest.approx(0.4, abs=0.05)
    assert to.silences(stopped * 1e6, during, 0.8) == []
    assert to.silences(stopped * 1e6, [(5.0, 9.0)], 0.4) == []


@pytest.mark.parametrize(("sent", "gaps", "counts"), [(6, 6, True), (6, 5, True), (6, 4, False), (0, 0, False)])
def test_a_run_whose_silences_are_not_in_the_log_does_not_count(sent, gaps, counts):
    made = summary() | {"hareket": {"kesinti": sent, "sessizlik": gaps}}
    reasons = to.invalid_reasons(made, silent_case())
    assert (not reasons) == counts
    if not counts:
        assert "kesildi" in reasons[0]


def test_a_frozen_chain_goes_on_after_the_time(tmp_path):
    run = to.Run(tmp_path, 1, tmp_path)
    child = run.start("zincir", ["sleep", "30"])

    def becomes(stopped):
        """Whether the process gets there: on a busy computer a signal takes a moment."""
        end = time.monotonic() + 5
        while (to.process_state(child.pid) == "T") != stopped and time.monotonic() < end:
            time.sleep(0.01)
        return (to.process_state(child.pid) == "T") == stopped

    try:
        waited = []
        run.rest = lambda seconds: waited.append((seconds, becomes(stopped=True)))
        run.freeze(0.4)
        assert waited == [(0.4, True)]
        assert becomes(stopped=False)
        assert run.disturbed == 1
    finally:
        child.kill()
        child.wait()


def test_the_table_of_part_e_has_the_hidden_person_of_part_d_beside_the_silence(tmp_path):
    for condition, key in (("sakla0.5", "saklama"), ("sus0.4", "kesinti")):
        made = summary(messages=99999)
        made["px4"]["genel"]["kayip_bekle_girisi"] = 1
        write_run(tmp_path, silent_case(condition), 1, made)
        (moved,) = tmp_path.glob(f"*_{condition}/1/*/ozet.json")
        moved.with_name(to.MOTION).write_text(json.dumps({key: 1, "sessizlik": 1}), encoding="utf-8")
    names = [r.split(" | ")[0] for r in to.table_e(tmp_path).splitlines() if r.startswith("| ") and "1.4" in r]
    assert names[:2] == ["| insan 15 sn'de bir 0,5 sn kayboluyor", "| mesaj 15 sn'de bir 0,4 sn kesiliyor"]


# --- part F: the chain waits before it says "no target" --------------------------------------------------------------


def test_part_f_has_15_runs_that_no_other_part_has_but_for_the_faster_model():
    plan = to.plan_f()
    assert len(plan) == len(set(plan)) == 15
    assert [c.repeat for c in plan] == [1] * 5 + [2] * 5 + [3] * 5
    assert all(to.Case.read(c.name) == c for c in plan)
    others = {c.name for c in [*to.plan(), *to.plan_c(to.CONDITIONS), *to.plan_d(), *to.plan_d3(), *to.plan_e()]}
    assert {c.name for c in plan} & others == {f"2.5_pi_hizsiniri_{r}_model" for r in (1, 2, 3)}


def test_a_run_of_part_f_changes_only_the_wait():
    for name, condition in to.CONDITIONS_F.items():
        without = to.ALL_CONDITIONS[name.removesuffix("bekle")]
        assert (condition.hold_s, without.hold_s) == (0.3, 0)
        assert (condition.model, condition.hidden_s, condition.height) == (
            without.model,
            without.hidden_s,
            without.height,
        )
        assert condition.text.startswith(without.text)


def test_the_wait_is_written_into_the_preset_only_when_asked(tmp_path):
    vision = vision_with(tmp_path, "ad: p\nprofil: sim\ngonderici: {en_eski_s: 0.4}\n")
    waits = to.chain_preset(vision, to.MODEL_PRESET, 1, tmp_path, 45, hold_s=0.3).read_text(encoding="utf-8")
    assert yaml.safe_load(waits)["gonderici"] == {"en_eski_s": 0.4, "yok_bekletme_s": 0.3}
    plain = to.chain_preset(vision, to.MODEL_PRESET, 1, tmp_path, 45).read_text(encoding="utf-8")
    assert yaml.safe_load(plain)["gonderici"] == {"en_eski_s": 0.4}


def test_part_f_runs_the_faster_model_although_the_slower_one_was_lost(tmp_path):
    for repeat in (1, 2, 3):
        write_run(tmp_path, model_case(repeat=repeat), 1, summary(messages=99999, drop=("duz", LOST)))
    fast = to.Case(2.5, "pi", "hizsiniri", 1, "model")
    assert fast in to.remaining(tmp_path, to.plan_f())
    assert fast not in to.remaining(tmp_path, to.plan_c(["model"]))


def test_with_the_wait_the_frames_count_not_the_messages():
    waits = to.Case(1.4, "pi", "varsayilan", 1, "modelbekle")
    made = summary(messages=1000, speed=0.3)
    assert to.invalid_reasons(made | {"hareket": {"kare": 3000}}, waits) == []
    assert "yön" in to.invalid_reasons(made | {"hareket": {"kare": 2000}}, waits)[0]
    assert "yön" in to.invalid_reasons(made | {"hareket": {"kare": 3000}}, replace(waits, condition="model"))[0]


@pytest.mark.parametrize(("sent", "gaps", "counts"), [(6, 6, True), (6, 5, True), (6, 4, False), (0, 0, False)])
def test_with_the_wait_the_chain_tells_that_the_person_was_hidden(sent, gaps, counts):
    made = summary(messages=1000) | {"hareket": {"kare": 3000, "saklama": sent, "bulunamama": gaps}}
    reasons = to.invalid_reasons(made, to.Case(2.5, "pi", "hizsiniri", 1, "sakla0.2bekle"))
    assert any("kez bulamadı" in r for r in reasons) != counts


def test_the_table_of_part_f_has_the_same_run_without_the_wait_before_it(tmp_path):
    for condition in ("model", "modelbekle"):
        case = to.Case(1.4, "pi", "varsayilan", 1, condition)
        write_run(tmp_path, case, 1, summary(messages=99999))
        (moved,) = tmp_path.glob(f"{case.name}/1/*/ozet.json")
        moved.with_name(to.MOTION).write_text(json.dumps({"kare": 99999}), encoding="utf-8")
    names = [r.split(" | ")[0] for r in to.table_f(tmp_path).splitlines() if r.startswith("| ") and "1.4" in r]
    assert names[:2] == ["| gerçek model, 9 m", '| gerçek model, 9 m; "hedef yok" 0,3 sn bekletiliyor']


# --- part G: PX4's own Follow Target on the same route ---------------------------------------------------------------

FT = to.Case(2.5, "pi", "varsayilan", 1, "ft")


def follow_target_summary(rate=2.0, mode="Follow Target"):
    """A summary of a run with Follow Target: PX4 tells of the shared positions, not of the directions."""
    made = summary(walked=2.5)
    made["px4"]["genel"] = {"konum_mesaji_hizi_hz": rate}
    made["modlar"]["takip_girisi"] = [{"mod": mode, "t_rota_s": -12.0}]
    return made


def write_way(folder, distances, seen=100.0):
    """takip_olcumu.csv of a run whose mode was on from 45 s (the route from 50 s): a row a second."""
    rows = [f"{t},{d},{seen},1" for t, d in enumerate(distances, start=45)]
    (folder / "takip_olcumu.csv").write_text(
        "\n".join(["t_sim,uzaklik_m,gorunen_yuzde,takip_modunda", *rows]), encoding="utf-8"
    )


def test_part_g_has_18_runs_of_follow_target_and_every_value_once_before_any_is_repeated():
    plan = to.plan_g()
    assert len(plan) == len(set(plan)) == 18
    assert [c.repeat for c in plan] == [1] * 6 + [2] * 6 + [3] * 6
    assert all(to.Case.read(c.name) == c for c in plan)
    assert {c.speed for c in plan} == {1.4, 2.5, 3.5}
    assert {to.ALL_CONDITIONS[c.condition].position_error for c in plan} == {0, 3}


def test_only_part_g_flies_follow_target():
    for name, condition in to.ALL_CONDITIONS.items():
        assert to.MODES[condition.mode] == ("Follow Target" if name in to.CONDITIONS_G else "AUTO FOLLOW")
    assert to.parameters(FT) == {}


def test_a_run_with_follow_target_counts_by_its_positions_not_by_directions():
    assert to.invalid_reasons(follow_target_summary(), FT) == []
    assert "konum" in to.invalid_reasons(follow_target_summary(rate=1.5), FT)[0]
    assert "konum" in to.invalid_reasons(follow_target_summary(rate=None), FT)[0]


def test_a_run_that_flew_the_other_mode_does_not_count():
    assert "Follow Target" in to.invalid_reasons(follow_target_summary(mode="AUTO FOLLOW"), FT)[0]


def test_the_distance_and_the_picture_are_those_of_the_route_only(tmp_path):
    write_way(tmp_path, [2.0] * 5 + [10.0, 12.0, 14.0])
    made = summary() | {"klasor": tmp_path}
    assert to.way_metrics(made) == {"goruntude_yuzde": 100.0, "uzaklik_ortanca_m": 12.0, "en_yakin_m": 10.0}


def test_the_table_of_part_g_has_auto_follow_at_the_same_speed_before_follow_target(tmp_path):
    for case, made in (
        (to.Case(2.5, "pi", "hizsiniri", 1), summary(walked=2.5, messages=99999)),
        (FT, follow_target_summary()),
    ):
        write_run(tmp_path, case, 1, made)
        (path,) = tmp_path.glob(f"{case.name}/1/*/ozet.json")
        write_way(path.parent, [11.0] * 20)
    rows = [r for r in to.table_g(tmp_path).splitlines() if r.startswith("| 2,5")]
    assert [r.split(" | ")[1].split(",")[0] for r in rows] == ["AUTO FOLLOW", "Follow Target"] * 2
    assert "11,0" in rows[-1]


def test_the_ulogs_of_a_trial_are_read_as_one(tmp_path, monkeypatch):
    """Follow Target's topics appear with the mode: the record starts PX4's logger again, the route is in px4_2.ulg."""

    class Log:
        def __init__(self, path, _topics):
            first = path.endswith("px4.ulg")
            self.data_list = [ornek_data("a", {"timestamp": np.array([1, 2] if first else [3])})]
            self.data_list += [] if first else [ornek_data("b", {"timestamp": np.array([4])})]

    def ornek_data(name, values):
        return type("Data", (), {"name": name, "data": values})

    monkeypatch.setattr("pyulog.ULog", Log)
    for name in ("px4.ulg", "px4_2.ulg"):
        (tmp_path / name).touch()
    logged = to.logged(tmp_path, ["a", "b"])
    assert logged["a"]["timestamp"].tolist() == [1, 2, 3]
    assert logged["b"]["timestamp"].tolist() == [4]


def test_only_the_first_sigterm_ends_the_run_the_closing_is_not_cut_short():
    before = signal.getsignal(signal.SIGTERM)
    closed = False
    try:
        to.end_on_sigterm()
        with pytest.raises(SystemExit):
            try:
                os.kill(os.getpid(), signal.SIGTERM)
                time.sleep(5)
            finally:  # close()
                os.kill(os.getpid(), signal.SIGTERM)
                time.sleep(0.05)
                closed = True
    finally:
        signal.signal(signal.SIGTERM, before)
    assert closed
