"""The follow measurement (takip_olcumu.py): the order of its runs, what makes a run count, the result of every
section and the table. No simulation: the summaries are the parts of ozet.json the measurement reads."""

import json
from xml.etree import ElementTree

import numpy as np
import pytest
import yaml

import takip_olcumu as to


def summary(percent=100.0, drop=None, speed=1.0, messages=3000, holes=(), sections=to.SECTIONS, last=100.0):
    """What takip_olcumu reads of ozet.json; percent: of every section, or of some by name."""
    of = percent if isinstance(percent, dict) else {}
    usual = 100.0 if isinstance(percent, dict) else percent
    drops = [] if drop is None else [{"not": drop[1], "bolum": drop[0], "t_rota_s": 32.5, "kosu": 1}]
    return {
        "kart": {"sim": {"sim_hizi_ortalama": speed}},
        "rota": {"sure_s": 100.0, "basi_sim_s": 50.0, "son_yuzde": last},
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


def test_the_plan_has_48_runs_and_every_setting_once_before_any_is_repeated():
    plan = to.plan()
    assert len(plan) == len(set(plan)) == 48
    assert len({(c.speed, c.timing, c.setting) for c in plan[:16]}) == 16
    assert [c.repeat for c in plan] == [1] * 16 + [2] * 16 + [3] * 16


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
    assert to.invalid_reasons(summary(), "pi") == []
    assert to.invalid_reasons(summary(messages=1000), "dizustu") == []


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
    ],
)
def test_a_run_does_not_count_and_says_why(made, word):
    reasons = to.invalid_reasons(made, "pi")
    assert len(reasons) == 1
    assert word in reasons[0]


def test_a_run_whose_mode_was_not_on_before_the_route_does_not_count():
    late = summary()
    late["modlar"]["araliklar"] = [[51.0, None]]
    assert "AUTO FOLLOW" in to.invalid_reasons(late, "pi")[0]


def test_a_route_the_mode_gave_up_on_need_not_be_finished():
    assert to.invalid_reasons(summary(drop=("duz", LOST), last=20.0), "pi") == []


def test_a_finished_route_was_last_told_at_99_percent():
    assert to.invalid_reasons(summary(last=99.0), "pi") == []


def test_the_directions_are_counted_only_while_the_mode_followed():
    """The mode stops counting when it gives up: 32.5 s of a route of 100 s, 30 a second."""
    assert to.invalid_reasons(summary(drop=("duz", LOST), messages=975), "pi") == []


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
    assert to.next_folder(tmp_path, third) == tmp_path / third.name / "2"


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


def test_the_world_of_a_run_is_the_teams_without_the_video_stream(tmp_path):
    """The stream (x264, ~2 cores a simulation) goes to QGroundControl, which no run has; everything else stays."""
    own = to.world_without_stream(tmp_path).read_text(encoding="utf-8")
    teams = (to.SIM / "worlds/duz_alan.sdf").read_text(encoding="utf-8")
    assert "GstCameraSystem" in teams
    assert "GstCameraSystem" not in own
    assert own.count("<plugin") == teams.count("<plugin") - 1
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
        made["genel"] = {"uzaklik_hatasi_mutlak_p95_m": error, "en_uzun_kayip_s": 0.0}
        made["px4"]["genel"] |= {"kayip_bekle_girisi": 0, "gecikme_ortanca_ms": 60.0}
        case = to.Case(0.8, "pi", "varsayilan", repeat)
        write_run(tmp_path, case, 1, made)
        trial = next((tmp_path / case.name / "1").glob("20*"))
        (trial / to.MOTION).write_text(json.dumps({"egim_en_cok_derece": tilt, "donus_en_cok_derece_s": 9.0}))
    row = next(
        r for r in to.table(tmp_path).split("Hareket")[1].splitlines() if r.startswith("| pi | varsayilan | 0.8")
    )
    assert [c.strip() for c in row.strip("|").split("|")][3:] == ["3.0", "0.0", "0", "25", "9", "60"]
