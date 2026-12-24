"""The measurement of how fast a returning person is found (yeniden_bulma.py): when a return begins, over which edge,
when the model finds the person and when it finds them without a break, and what makes a run count. No simulation."""

import numpy as np
import pytest

import yeniden_bulma as yb

SIZE = (1920, 1080)
INSIDE = (900.0, 400.0, 1000.0, 700.0)
BEYOND = {  # the true box of a person who shows only a little over an edge
    "sağ": (1900.0, 400.0, 2000.0, 700.0),
    "sol": (-80.0, 400.0, 20.0, 700.0),
    "yakın": (900.0, 1060.0, 1000.0, 1360.0),
    "uzak": (900.0, -280.0, 1000.0, 20.0),
}
RATE = 30


def frames(*parts):
    """(t, visible, found, box) of (seconds, visible, found) parts, 30 frames a second."""
    visible = np.concatenate([np.full(round(s * RATE), v, dtype=float) for s, v, _ in parts])
    found = np.concatenate([np.full(round(s * RATE), f, dtype=bool) for s, _, f in parts])
    box = np.tile(np.array(INSIDE), (len(visible), 1))
    return np.arange(len(visible)) / RATE, visible, found, box


def test_a_return_is_measured_from_the_first_frame_with_a_part_of_the_person():
    t, visible, found, box = frames((1, 1, True), (1, 0, False), (0.5, 0.2, False), (0.5, 0.6, False), (2, 1, True))
    (one,) = yb.returns(t, visible, found, box, SIZE)
    assert one.t == pytest.approx(2.0)
    assert one.first == pytest.approx(1.0)  # 0.5 s with 20 % and 0.5 s with 60 % of the person
    assert one.after_half == pytest.approx(0.5)
    assert one.steady == pytest.approx(1.0)
    assert one.share == pytest.approx(100.0)


def test_a_person_found_before_half_of_them_is_seen_has_a_negative_time_after_half():
    t, visible, found, box = frames((1, 0, False), (0.5, 0.3, False), (0.5, 0.3, True), (2, 1, True))
    (one,) = yb.returns(t, visible, found, box, SIZE)
    assert (one.first, one.after_half) == (pytest.approx(0.5), pytest.approx(-0.5))
    assert one.share == pytest.approx(30.0)


def test_the_steady_time_waits_for_a_whole_second_without_a_missed_frame():
    t, visible, found, box = frames((1, 0, False), (0.5, 1, True), (0.1, 1, False), (0.9, 1, True), (0.1, 1, False), (2, 1, True))  # fmt: skip  # noqa: E501
    (one,) = yb.returns(t, visible, found, box, SIZE)
    assert one.first == pytest.approx(0.0)
    assert one.steady == pytest.approx(1.6)


def test_the_share_of_the_person_is_told_for_the_first_and_for_the_steady_find():
    t, visible, found, box = frames((1, 0, False), (0.1, 0.2, True), (1, 0.5, False), (2, 0.9, True))
    (one,) = yb.returns(t, visible, found, box, SIZE)
    assert (one.share, one.steady_share) == (pytest.approx(20.0), pytest.approx(90.0))


def test_a_person_who_leaves_again_before_a_second_was_found_but_not_steadily():
    t, visible, found, box = frames((1, 0, False), (0.8, 1, True), (1, 0, False))
    (one,) = yb.returns(t, visible, found, box, SIZE)
    assert one.first == pytest.approx(0.0)
    assert (one.steady, one.steady_share) == (None, None)


def test_a_person_who_is_never_found_has_no_times():
    t, visible, found, box = frames((1, 0, False), (1, 0.8, False), (1, 0, False), (2, 1, True))
    first, second = yb.returns(t, visible, found, box, SIZE)
    assert (first.first, first.after_half, first.steady, first.share) == (None, None, None, None)
    assert second.first == pytest.approx(0.0)


def test_less_than_a_third_of_a_second_out_of_the_picture_is_no_return():
    t, visible, found, box = frames((1, 1, True), (0.2, 0, False), (1, 1, True))
    assert yb.returns(t, visible, found, box, SIZE) == []


@pytest.mark.parametrize("edge", BEYOND)
def test_the_edge_is_the_side_the_true_box_goes_beyond_most(edge):
    t, visible, found, box = frames((1, 0, False), (2, 0.1, False))
    box[:] = BEYOND[edge]
    (one,) = yb.returns(t, visible, found, box, SIZE)
    assert one.edge == edge


def summary(speed=0.3, walked=1.4, last=100.0):
    """What yeniden_bulma reads of ozet.json."""
    return {
        "kart": {"sim": {"sim_hizi_ortalama": speed}},
        "rota": {"son_yuzde": last, "insan_hizi": {"hiz_m_s": walked, "degisti": False}},
    }


GOOD = {"kenarlar": ["sağ", "sol", "yakın", "uzak"], "kare_hizi": 29.9}
WALK = yb.Case(1.4, 1)


def test_a_run_counts_when_the_sim_the_frames_the_person_and_the_edges_were_right():
    assert yb.invalid_reasons(summary(), GOOD, WALK) == []


@pytest.mark.parametrize(
    ("made", "measured", "word"),
    [
        (summary(speed=0.28), GOOD, "sim hızı"),
        (summary(speed=None), GOOD, "sim hızı"),
        (summary(walked=3.5), GOOD, "yürüdü"),
        (summary(last=80.0), GOOD, "yarım kaldı"),
        (summary(), GOOD | {"kare_hizi": 26.0}, "kare"),
        (summary(), GOOD | {"kenarlar": ["sağ", "sol", "yakın"]}, "dönüş"),
        (summary(), GOOD | {"kenarlar": ["sol", "sağ", "yakın", "uzak"]}, "dönüş"),
    ],
)
def test_a_run_does_not_count_and_says_why(made, measured, word):
    (reason,) = yb.invalid_reasons(made, measured, WALK)
    assert word in reason


def test_the_name_of_a_run_is_its_speed_and_repeat():
    assert WALK.name == "1.4_1"
    assert yb.Case.read("3.5_2") == yb.Case(3.5, 2)
    for wrong in ("1.4", "2.5_1", "1.4_4", "1.4_0"):
        with pytest.raises(ValueError):
            yb.Case.read(wrong)


def one(edge, first, after_half=0.1, steady=0.2, share=60.0):
    return {
        "kenar": edge,
        "ilk_s": first,
        "yarisindan_s": after_half,
        "kesintisiz_s": steady,
        "gorunen_yuzde": share,
        "kesintisiz_gorunen_yuzde": None if steady is None else 90.0,
    }


def test_the_table_has_the_middle_and_the_worst_of_the_repeats_and_counts_those_not_found():
    runs = {
        yb.Case(1.4, 1): [one("sağ", 0.2), one("uzak", 1.0, steady=2.0)],
        yb.Case(1.4, 2): [one("sağ", 0.4), one("uzak", None, None, None, None)],
        yb.Case(1.4, 3): [one("sağ", 0.9), one("uzak", 3.0, steady=None)],
    }
    lines = yb.table(runs).splitlines()
    assert "| 1,4 | sağ | 3/3 | 0,40 (0,90) | 0,10 (0,10) | 60 (60) | 0,20 (0,20) | 90 (90) |" in lines
    far = next(line for line in lines if line.startswith("| 1,4 | uzak")).split(" | ")
    assert far[2:4] == ["2/3", "2,00 (3,00); 1/3 yok"]
    assert far[-2:] == ["2,00 (2,00); 2/3 yok", "90 (90); 2/3 yok |"]
