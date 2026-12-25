"""The measurement of where AUTO FOLLOW can be opened (mod_acma.py): the places and the walk of the person, the moment
the mode is opened, what counts as taken over, and what makes a run count. No simulation."""

import math

import numpy as np
import pytest

import mod_acma as ma
import rota

RATE = 50
STANDING, LEAVING, COMING, CROSSING = (ma.Case(m, 12, 1) for m in ("duran", "uzaklasan", "yaklasan", "yana"))


# --- the cases ---


def test_the_name_of_a_run_is_the_motion_the_distance_and_the_repeat():
    assert STANDING.name == "duran_12_1"
    assert ma.Case("kenar", 20, 3, model=True).name == "kenar_20_3_model"
    for case in ma.plan():
        assert ma.Case.read(case.name) == case
    assert ma.Case.read("duran_7_2_model") == ma.Case("duran", 7, 2, model=True)
    assert ma.Case.read("duran_7_2_modelbekle") == ma.Case("duran", 7, 2, model=True, hold=True)
    assert ma.Case.read("duran_7_2_modelbekle").name == "duran_7_2_modelbekle"


@pytest.mark.parametrize(
    "wrong", ["duran_12", "duran_13_1", "kosan_12_1", "duran_12_4", "duran_12_0", "duran_12_1_x", "duran_12_1_bekle"]
)
def test_a_run_that_is_not_of_the_measurement_is_refused(wrong):
    with pytest.raises(ValueError):
        ma.Case.read(wrong)


def test_the_plan_has_every_place_once_before_any_of_them_again():
    plan = ma.plan()
    assert len(plan) == len(set(plan)) == 54
    assert {c.repeat for c in plan[:18]} == {1}


# --- the route ---


@pytest.mark.parametrize("case", ma.plan()[:18], ids=lambda c: c.name)
def test_the_route_of_every_run_is_one_the_plugin_takes(case, tmp_path):
    file = tmp_path / "modu_acma.txt"
    file.write_text(ma.route_text(case), encoding="utf-8")
    checked = rota.check(file, "modu_acma", True, None)
    assert (checked.ok, checked.errors) == (True, [])
    assert [s["name"] for s in checked.sections] == ["yer", case.motion]


@pytest.mark.parametrize("case", ma.plan()[:18], ids=lambda c: c.name)
def test_the_person_stays_on_the_detailed_ground_while_it_is_measured(case):
    """The coarse ground around it looks different to the camera."""
    start, end = ma.way(case)
    walked = ma.RUN_UP_M + ma.WALK * ma.WINDOW_S
    part = walked / math.dist(start, end) if end else 0
    x, y = (a + part * (b - a) for a, b in zip(start, end or start, strict=True))
    west, south, east, north = rota.DETAILED
    assert west - 1e-6 <= x <= east and south <= y <= north


def test_the_person_begins_at_the_place_or_walks_to_it():
    assert ma.way(STANDING) == ((12, 0), None)
    start, _ = ma.way(ma.Case("kenar", 20, 1))
    assert math.hypot(*start) == pytest.approx(20)
    assert math.degrees(math.atan2(start[1], start[0])) == pytest.approx(-30)  # right of a drone that looks east
    assert ma.way(LEAVING)[0] == (8, 0)
    assert ma.way(COMING)[0] == (16, 0)
    assert ma.way(CROSSING)[0] == (12, -4)


@pytest.mark.parametrize("case", [LEAVING, COMING, CROSSING], ids=lambda c: c.name)
def test_a_walk_lasts_longer_than_the_measured_time(case):
    start, end = ma.way(case)
    assert math.dist(start, end) >= ma.RUN_UP_M + ma.WALK * (ma.WINDOW_S + 4)


# --- the moment the mode is opened ---


def told(case, *places, step=0.1, drone=(0.0, 0.0)):
    """The index of the place at which the mode is opened (None: never); the places come every `step` s."""
    opening = ma.Opening(case)
    for i, person in enumerate(places):
        if opening.now(i * step, drone, person):
            return i
    return None


def test_a_standing_person_must_have_stood_at_the_place_for_two_seconds():
    walk = [(13 - 0.1 * i, 0.0) for i in range(10)]
    assert told(STANDING, *walk, *[(12.0, 0.0)] * 40) == pytest.approx(9 + 20, abs=4)
    assert told(STANDING, *[(13.0, 0.0)] * 100) is None


def test_the_mode_opens_when_the_walking_person_is_at_the_distance():
    there = [(8.0, 0.0)] * 15
    walk = [(8 + 0.14 * i, 0.0) for i in range(60)]
    i = told(LEAVING, *there, *walk)
    assert (there + walk)[i][0] == pytest.approx(12, abs=0.15)
    there = [(16.0, 0.0)] * 15
    walk = [(16 - 0.14 * i, 0.0) for i in range(60)]
    i = told(COMING, *there, *walk)
    assert (there + walk)[i][0] == pytest.approx(12, abs=0.15)


def test_the_mode_does_not_open_on_the_way_to_the_beginning():
    """From 13 m to the beginning at 8 m the person goes through 12 m."""
    assert told(LEAVING, *[(13 - 0.35 * i, 0.0) for i in range(14)]) is None


def test_a_crossing_person_is_in_front_of_the_drone_when_the_mode_opens():
    there, walk = [(12.0, -4.0)] * 15, [(12.0, -4 + 0.14 * i) for i in range(60)]
    i = told(CROSSING, *there, *walk)
    assert (there + walk)[i][1] == pytest.approx(0, abs=0.15)


# --- the measure ---


def test_the_distance_has_settled_when_it_stays_inside_the_band_until_the_end():
    t = np.arange(0, 10, 1 / RATE)
    error = np.where(t < 4, 5.0, 0.5)
    assert ma.settled(t, error, 1.0) == pytest.approx(4.0)
    error[(t >= 6) & (t < 7)] = -1.5
    assert ma.settled(t, error, 1.0) == pytest.approx(7.0)
    assert ma.settled(t, np.zeros(len(t)), 1.0) == 0
    assert ma.settled(t, np.full(len(t), 2.0), 1.0) is None


@pytest.mark.parametrize(
    ("given_up", "in_view", "said"),
    [(False, 100, "tuttu"), (False, 95, "tuttu"), (False, 94.9, "zorlandı"), (True, 100, "bıraktı")],
)
def test_what_a_run_says(given_up, in_view, said):
    assert ma.result(given_up, in_view) == said


def test_the_band_is_wider_for_a_walking_person():
    """1.4 m/s behind a gain of 0.5 is 2.8 m for good."""
    assert (STANDING.band, ma.Case("kenar", 9, 1).band, COMING.band) == (1.0, 1.0, 3.5)


def test_the_tilt_is_that_of_roll_and_pitch_together():
    assert ma.tilt(np.array([0.0, math.radians(10)]), np.array([math.radians(5), 0.0])) == pytest.approx([5, 10])


# --- the runs that count ---


def summary(speed=1.0, drops=(), holes=()):
    """What mod_acma reads of ozet.json."""
    return {
        "kart": {"sim": {"sim_hizi_ortalama": speed}},
        "modlar": {"takipten_dusus": [{"not": n} for n in drops]},
        "px4": {"ulog_delikleri": [{"sure_s": s} for s in holes]},
    }


GOOD = {
    "sonuc": "tuttu",
    "sure_s": 30.0,
    "yon_hizi": 30.0,
    "acilis_uzaklik_m": 12.2,
    "acilis_yon_derece": 0.5,
    "acilis_dron_hizi_m_s": 0.02,
    "insan_hizi_m_s": 0.0,
}


def test_a_run_counts_when_everything_was_as_asked():
    assert ma.invalid_reasons(summary(), GOOD, STANDING) == []
    assert ma.invalid_reasons(summary(0.29), GOOD, ma.Case("duran", 12, 1, model=True)) == []
    assert ma.invalid_reasons(summary(), GOOD | {"acilis_yon_derece": -29.0}, ma.Case("kenar", 12, 1)) == []
    assert ma.invalid_reasons(summary(), GOOD | {"insan_hizi_m_s": 1.4}, LEAVING) == []


def test_a_mode_that_gave_up_early_counts():
    early = GOOD | {"sonuc": "bıraktı", "sure_s": 2.1}
    assert ma.invalid_reasons(summary(drops=["kayip: takip modu kendisi bıraktı"]), early, STANDING) == []


@pytest.mark.parametrize(
    ("made", "measured", "word"),
    [
        (summary(speed=0.9), {}, "sim hızı"),
        (summary(speed=None), {}, "sim hızı"),
        (summary(drops=["elle: yer istasyonu modu değiştirdi"]), {}, "elle"),
        (summary(holes=[0.3, 0.3]), {}, "delik"),
        (summary(), {"yon_hizi": 26.0}, "yön"),
        (summary(), {"sure_s": 21.0}, "21"),
        (summary(), {"acilis_uzaklik_m": 13.1}, "uzaklık"),
        (summary(), {"acilis_yon_derece": 6.0}, "derece"),
        (summary(), {"acilis_dron_hizi_m_s": 0.5}, "asılı"),
        (summary(), {"insan_hizi_m_s": 1.4}, "yürüdü"),
    ],
)
def test_a_run_does_not_count_and_says_why(made, measured, word):
    (reason,) = ma.invalid_reasons(made, GOOD | measured, STANDING)
    assert word in reason


# --- the table ---


def run(said="tuttu", in_view=100.0, settled=3.0, waits=0, tilt=5.0, near=11.0, far=13.0):
    return GOOD | {
        "sonuc": said,
        "goruntude_yuzde": in_view,
        "oturma_s": settled,
        "hedefsiz_bekleyis": waits,
        "egim_en_cok_derece": tilt,
        "en_yakin_m": near,
        "en_uzak_m": far,
    }


def test_the_table_has_a_row_for_every_place_with_the_worst_of_the_repeats():
    runs = {
        ma.Case("duran", 12, 1): run(settled=2.0),
        ma.Case("duran", 12, 2): run(settled=4.0, tilt=7.0, near=10.5),
        ma.Case("duran", 25, 1): run("bıraktı", 60.0, None, 3),
    }
    _, _, *rows = ma.table(runs).splitlines()
    assert rows[0] == "| duran | 12 | tuttu 2/2 | 100,0 | 4,0 | 0 | 7 | 10,5 | 13,0 | – |"
    assert rows[1] == "| duran | 25 | bıraktı 1/1 | 60,0 | – | 3 | 5 | 11,0 | 13,0 | – |"


def test_the_repeats_that_differ_are_all_told():
    runs = {ma.Case("duran", 12, r): run(said) for r, said in ((1, "tuttu"), (2, "bıraktı"), (3, "tuttu"))}
    assert "| tuttu 2/3, bıraktı 1/3 |" in ma.table(runs)


def test_the_table_tells_the_fastest_growth_of_the_distance_at_the_end():
    runs = {ma.Case("duran", 12, r): run() | {"uzaklik_egilimi_m_s": v} for r, v in ((1, -0.2), (2, 0.94), (3, 0.1))}
    assert ma.table(runs).splitlines()[-1].endswith("| 0,9 |")


# --- the chain waits before it says "no target" ---


def test_with_the_wait_the_frames_of_the_chain_count_not_its_messages():
    waits, plain = (ma.Case("duran", 12, 1, model=True, hold=hold) for hold in (True, False))
    few = GOOD | {"yon_hizi": 20.0, "kare_hizi": 30.0}
    assert ma.invalid_reasons(summary(0.3), few, waits) == []
    assert "20.0 yön" in ma.invalid_reasons(summary(0.3), few, plain)[0]
    assert "26.0 yön" in ma.invalid_reasons(summary(0.3), GOOD | {"kare_hizi": 26.0}, waits)[0]


def test_the_chain_of_a_run_waits_only_where_the_name_says_so():
    assert ma.Case.read("uzaklasan_16_1_modelbekle").condition.hold_s == 0.3
    assert ma.Case.read("uzaklasan_16_1_modelbekle").condition.model
    assert ma.Case.read("uzaklasan_16_1_model").condition.hold_s == 0
    assert ma.Case.read("uzaklasan_16_1").condition.hold_s == 0
