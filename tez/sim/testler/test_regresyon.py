"""sim_regresyon (regresyon.py): when a measure counts as changed, the one word of the whole test, what the safety
flight is read from, and what keeps the test from beginning. No simulation."""

import json
import os
from pathlib import Path

import numpy as np
import pytest

import regresyon as rg
import rota
import takip_olcumu as to

DISTANCE = rg.MEASURES["uzaklik"]  # less is better, margin 0.15
FINE = {"davranis": {}, "olculer": {}, "sayilmaz": [], "bozuk": [], "birakildi": None}
REFERENCE = {"birakildi": [False, False], "olculer": {"uzaklik": [2.8, 2.9]}}


# --- one measure -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("now", "told"),
    [(2.85, rg.SAME), (3.04, rg.SAME), (2.66, rg.SAME), (3.06, rg.WORSE), (2.6, rg.BETTER)],
)
def test_a_value_counts_as_changed_beyond_the_reference_and_the_margin(now, told):
    assert rg.judge(DISTANCE, now, [2.8, 2.9]) == told


def test_a_reference_that_spreads_more_than_the_margin_gives_more_room():
    assert rg.judge(DISTANCE, 3.9, [2.0, 3.0]) == rg.SAME
    assert rg.judge(DISTANCE, 4.1, [2.0, 3.0]) == rg.WORSE


def test_more_of_the_person_in_the_picture_is_better_and_a_later_hold_is_only_a_change():
    assert rg.judge(rg.MEASURES["gorunme"], 90, [100, 100]) == rg.WORSE
    assert rg.judge(rg.MEASURES["gorunme"], 100, [90, 91]) == rg.BETTER
    assert rg.judge(rg.MEASURES["kayip_hold"], 2.0, [1.0, 1.05]) == rg.CHANGED


# --- the flights and the whole test ----------------------------------------------------------------------------------


def words(told, reference=REFERENCE):
    return [row.verdict for row in rg.compare_flight("yuruyus", FINE | told, reference)]


def test_a_person_given_up_is_broken_unless_the_reference_gave_up_too():
    assert words({"birakildi": "duz bölümünde"}) == [rg.BROKEN]
    assert words({"birakildi": "duz bölümünde"}, REFERENCE | {"birakildi": [True, False]}) == []


def test_a_safety_behaviour_that_is_gone_is_broken():
    assert words({"davranis": {"stick": False, "susma": True}}) == [rg.BROKEN, rg.SAME]


def test_a_flight_that_does_not_count_says_why_and_compares_nothing():
    (row,) = rg.compare_flight("yuruyus", FINE | {"sayilmaz": ["sim yavaş"], "olculer": {"uzaklik": 9}}, REFERENCE)
    assert (row.text, row.verdict) == ("sim yavaş", rg.UNKNOWN)


@pytest.mark.parametrize(
    ("found", "told"),
    [
        ([rg.SAME, rg.SAME], rg.SAME),
        ([rg.SAME, rg.BETTER], rg.BETTER),
        ([rg.SAME, rg.WORSE], rg.WORSE),
        ([rg.BETTER, rg.WORSE], rg.CHANGED),
        ([rg.CHANGED], rg.CHANGED),
        ([rg.WORSE, rg.UNKNOWN], rg.UNKNOWN),
        ([rg.UNKNOWN, rg.BROKEN], rg.BROKEN),
        ([], rg.UNKNOWN),
    ],
)
def test_the_whole_test_is_one_word(found, told):
    assert rg.verdict([rg.Row("yuruyus", "", "", "", v) for v in found]) == told


def test_the_report_marks_only_what_changed_and_ends_with_the_verdict():
    rows = rg.compare_flight("yuruyus", FINE | {"olculer": {"uzaklik": 4.0}}, REFERENCE)
    text = rg.report(rows, {"tarih": "29.12.2026", "commit": "abc"}, "def")
    assert "4,00" in text and "2,80–2,90" in text and "← DAHA KÖTÜ" in text
    assert text.endswith("SONUÇ: DAHA KÖTÜ (1 daha kötü)")


def test_a_person_who_leaves_the_picture_is_worse_whatever_else_got_better():
    reference = REFERENCE | {"olculer": {"uzaklik": [2.8, 2.9], "gorunme": [100, 100]}}
    rows = rg.compare_flight("yuruyus", FINE | {"olculer": {"uzaklik": 1.7, "gorunme": 93}}, reference)
    assert [row.verdict for row in rows] == [rg.BETTER, rg.WORSE]
    assert rg.verdict(rows) == rg.WORSE


# --- the safety flight -----------------------------------------------------------------------------------------------

MARKS = {"kisa_kayip": 10, "uzun_kayip": 13, "uzun_kayip_sonu": 18, "susma": 20, "stick": 25, "son": 28}


def flown(modes, states, last_direction=20.1, stick_at=25.1):
    """The series of a flight from (from when, value) steps, fifty times a second."""
    t = np.arange(0, 30, 0.02)

    def steps(parts):
        return t, np.array([[v for a, v in parts if a <= now + 1e-9][-1] for now in t], dtype=float)

    arrival = t, np.where((t >= last_direction) & (t < 24), last_direction, t)
    stick = t, np.where((t >= stick_at) & (t < stick_at + 0.6), 0.5, 0.0)
    return rg.safety(MARKS, steps(modes), steps(states), arrival, stick)


AF, HOLD, POSITION = to.AUTO_FOLLOW, rg.HOLD, rg.POSITION
GOOD_MODES = [(0, AF), (14.2, HOLD), (18.2, AF), (21.6, HOLD), (24.2, AF), (25.2, POSITION)]
GOOD_STATES = [
    (0, 1),
    (10.2, 2),
    (10.8, 1),
    (13.2, 2),
    (14.2, 0),
    (18.3, 1),
    (20.6, 2),
    (21.6, 0),
    (24.3, 1),
    (25.2, 0),
]


def test_a_good_safety_flight():
    found = flown(GOOD_MODES, GOOD_STATES)
    assert all(found["davranis"].values()) and set(found["davranis"]) == set(rg.BEHAVIOURS)
    assert found["olculer"]["kayip_hold"] == pytest.approx(1.0, abs=0.05)
    assert found["olculer"]["susma_hold"] == pytest.approx(1.5, abs=0.05)
    assert found["olculer"]["stick_position"] == pytest.approx(0.1, abs=0.05)
    assert found["sayilmaz"] == []


@pytest.mark.parametrize(
    ("gone", "modes"),
    [
        ("kisa_kayip", [(0, AF), (10.4, HOLD)]),
        ("uzun_kayip", [(0, AF), (21.6, HOLD), (24.2, AF), (25.2, POSITION)]),
        ("kendiliginden", [(0, AF), (14.2, HOLD), (16.5, AF), (21.6, HOLD), (24.2, AF), (25.2, POSITION)]),
        ("susma", [(0, AF), (14.2, HOLD), (18.2, AF), (25.2, POSITION)]),
        ("stick", [(0, AF), (14.2, HOLD), (18.2, AF), (21.6, HOLD), (24.2, AF)]),
    ],
)
def test_every_behaviour_that_is_gone_is_seen(gone, modes):
    assert flown(modes, GOOD_STATES)["davranis"][gone] is False


def test_a_flight_in_which_the_person_was_not_hidden_does_not_count():
    assert flown(GOOD_MODES, [(0, 1)])["sayilmaz"] == ["insan saklanmadı"]


# --- what a flight that stopped means --------------------------------------------------------------------------------


class Stopped:
    def __init__(self, code):
        self.children = {"px4": self}
        self.poll = lambda: code


def test_a_step_that_needs_the_follow_code_is_its_fault_and_the_others_are_not():
    assert "kabul etmiyor" in rg.fault(to.RunError("ilk yönler: 40 sn'de olmadı"), Stopped(None))
    assert rg.fault(to.RunError("Arm ve Takeoff: 90 sn'de olmadı"), Stopped(None)) is None
    assert "çöktü" in rg.fault(to.RunError("kayıt koşu bitmeden durdu"), Stopped(-11))


def test_directions_that_px4_refuses_do_not_make_the_flight_uncounted(monkeypatch):
    monkeypatch.setattr(to, "invalid_reasons", lambda *_: ["saniyede 0.0 yön geldi (beklenen 30)", "ULog yok"])
    monkeypatch.setattr(to, "followed_seconds", lambda _: (10.0, True))
    case = rg.FLIGHTS["yuruyus"].case
    assert rg.unusable({"hareket": {"kare": 300}}, case) == ["ULog yok"]
    assert "zincir saniyede 10.0" in rg.unusable({"hareket": {"kare": 100}}, case)[1]


# --- before the test -------------------------------------------------------------------------------------------------


def test_code_newer_than_the_build_is_found(tmp_path):
    code, built = tmp_path / rg.FOLLOW_CODE / "AutoFollow.cpp", tmp_path / "build/bin/px4"
    for i, file in enumerate((code, built)):
        file.parent.mkdir(parents=True)
        file.touch()
        os.utime(file, (100 + i, 100 + i))
    assert rg.stale(tmp_path, tmp_path / "build") is None
    os.utime(code, (200, 200))
    assert rg.stale(tmp_path, tmp_path / "build") == code


def test_nothing_begins_beside_another_test(monkeypatch):
    monkeypatch.setattr(to, "other_simulation", lambda: None)
    monkeypatch.setattr(to, "processes", lambda: [1, 2])
    monkeypatch.setattr(to, "environment", lambda pid: {"GZ_PARTITION": f"{to.PARTITION}1"} if pid == 2 else {})
    assert "sürüyor" in rg.not_ready(rg.arguments([]), Path("/yok"), Path("/yok"))


def test_a_preset_is_a_file_or_a_name_in_the_repository_or_an_own_one(tmp_path, monkeypatch):
    vision, own = tmp_path / "Vision", tmp_path / "own"
    monkeypatch.setattr(rg, "OWN_PRESETS", own)
    for file in (vision / "config/tarifler/ortak.yaml", own / "benim.yaml"):
        file.parent.mkdir(parents=True)
        file.touch()
    assert rg.preset_file("ortak", vision).parent.name == "tarifler"
    assert rg.preset_file("benim", vision) == own / "benim.yaml"
    assert rg.preset_file(str(own / "benim.yaml"), vision) == own / "benim.yaml"
    assert rg.preset_file("yok", vision) is None


@pytest.mark.parametrize(
    "wrong", [["--ayar", "AF_K_FF"], ["--referans-yaz", "1"], ["--referans-yaz", "6", "--ayar", "A=1"]]
)
def test_wrong_options_are_refused(wrong):
    with pytest.raises(SystemExit):
        rg.arguments(wrong)


def test_a_preset_gets_the_home_folder_of_the_user():
    told = to.without_tilde({"algilayici": {"model": "~/m.onnx", "giris": [384, 640]}, "ad": "a~b"})
    assert told == {"algilayici": {"model": str(Path.home() / "m.onnx"), "giris": [384, 640]}, "ad": "a~b"}


# --- what is in the repository ---------------------------------------------------------------------------------------


@pytest.mark.parametrize("speed", [f.case.speed for f in rg.FLIGHTS.values() if f.case])
def test_the_route_is_one_the_simulation_takes(speed):
    checked = rota.check(rg.ROUTE, rg.ROUTE.stem, True, speed)
    assert checked.ok and not checked.warnings


def test_the_reference_has_every_flight_and_measure():
    reference = json.loads(rg.REFERENCE.read_text(encoding="utf-8"))
    assert set(reference) == set(rg.FLIGHTS)
    for name, told in reference.items():
        repeats = len(told["birakildi"])
        assert repeats >= 3 and all(len(values) == repeats for values in told["olculer"].values()), name
        timed = {"kayip_hold", "susma_hold", "stick_position"}
        wanted = set(rg.MEASURES) - timed - (set() if name == "algilama" else set(rg.ONLY_MODEL))
        assert set(told["olculer"]) == (timed if name == "guvenlik" else wanted), name
