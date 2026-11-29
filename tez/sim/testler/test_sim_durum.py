"""The common parts of the live state of the boxes of the SİM row (sim_ortak.py; m06 spec requirement 13): the
message on /auto_follow/sim_durum (the keys of a slot of the Vision chain's status version 2, one JSON line, at most
2 KB), the window of the last 30 sim seconds and its median and p95, the rate of the last 2 wall seconds."""

import json
import math

import pytest

import sim_ortak
from sim_ortak import RateCounter, Window, quantile, status_entry, status_text

# the keys of a slot of the Vision chain's status version 2 (m12 spec "Varsayımlar"), in its order
SLOT_KEYS = [
    "slot", "option", "name", "status", "reason", "hz", "ms", "input", "output", "ayarlar", "metrikler", "gercek",
]  # fmt: skip


def test_the_topic_and_the_rate() -> None:
    assert sim_ortak.STATUS_TOPIC == "/auto_follow/sim_durum"
    assert sim_ortak.STATUS_PERIOD == 0.5  # twice a second
    assert sim_ortak.STATUS_WINDOW == 30.0


def test_an_entry_has_every_key_of_a_vision_slot() -> None:
    entry = status_entry("sim_kutu_paylas", 12.5, "ground_truth", "acik", "kutu_paylas.py", "running")
    assert list(entry) == ["surum", "program", "t_sim", *SLOT_KEYS]
    assert entry["surum"] == sim_ortak.STATUS_VERSION == 1
    assert (entry["hz"], entry["ms"], entry["input"], entry["output"], entry["reason"]) == (None,) * 5
    assert (entry["ayarlar"], entry["metrikler"], entry["gercek"]) == ({}, {"window_s": 30}, False)
    # a key of its own goes after the common ones
    entry = status_entry("sim_kayit", None, "kayit", "yayin", "x", "warning", warnings=["video yok"])
    assert list(entry)[-1] == "warnings"


def test_a_wrong_status_is_refused() -> None:
    with pytest.raises(ValueError, match="status"):
        status_entry("sim_kayit", 1.0, "kayit", "yayin", "x", "calisiyor")


def test_the_text_is_one_line_of_json_without_nan() -> None:
    entry = status_entry(
        "sim_konum_paylas", 1.0, "konum_kaynagi", "sim_konum_paylas", "konum_paylas.py", "running",
        reason="ölçü yok", metrikler={"window_s": 30, "pos_err_median_m": math.nan, "inf": math.inf},
        output={"position": [1.234567, float("nan")]},
    )  # fmt: skip
    text = status_text(entry)
    assert "\n" not in text and "NaN" not in text and "Infinity" not in text
    back = json.loads(text)
    assert back["reason"] == "ölçü yok"  # Turkish letters as they are
    assert back["metrikler"]["pos_err_median_m"] is None and back["metrikler"]["inf"] is None
    assert back["output"]["position"] == [1.234567, None]


def test_a_message_too_large_is_refused() -> None:
    entry = status_entry("sim_kayit", 1.0, "kayit", "yayin", "x" * 3000, "running")
    with pytest.raises(ValueError, match="2048"):
        status_text(entry)


def test_the_window_keeps_the_last_30_sim_seconds() -> None:
    window = Window(30.0)
    for k in range(100):
        window.add(float(k), k)
    assert window.values() == list(range(69, 100))  # 69 ... 99: t >= 99 - 30
    window.add(5.0, -1)  # the sim time went back: the simulation was started again
    assert window.values() == [-1]


def test_a_window_of_two_clocks_puts_an_earlier_time_in_its_place() -> None:
    """The PX4 bridge (r2's D3): the samples of the stream and MAVLink's time write into one window; an earlier time
    is put in its place instead of forgetting the window (the bridge forgets it itself when PX4 starts again)."""
    window = Window(30.0, in_order=True)
    for t in (10.0, 10.5, 11.0, 12.0):
        window.add(t, t)
    window.add(11.8, 11.8)
    window.add(-50.0, -50.0)  # older than the window: not kept
    assert [t for t, _ in window.items] == [10.0, 10.5, 11.0, 11.8, 12.0]
    window.add(41.0, 41.0)
    assert [t for t, _ in window.items] == [11.0, 11.8, 12.0, 41.0]  # t >= 41 - 30


def test_quantile_as_numpy_does_it() -> None:
    values = [3.0, 1.0, 2.0, 10.0]
    assert quantile(values, 50) == pytest.approx(2.5)
    assert quantile(values, 95) == pytest.approx(8.95)  # numpy.percentile(values, 95), linear
    assert quantile([7.0], 95) == 7.0
    assert quantile([], 50) is None
    assert quantile([1.0, math.nan, 3.0], 50) == pytest.approx(2.0)


def test_the_rate_of_the_last_two_seconds() -> None:
    rate = RateCounter()
    for k in range(40):  # 10 a second for 4 s
        rate.tick(100.0 + k / 10)
    assert rate.per_second(103.95) == pytest.approx(10.0)
    assert rate.per_second(110.0) == 0.0
    assert RateCounter().per_second(1.0) == 0.0
