"""A PX4 setting changed while a trial is recorded: the card keeps the values at the start of
the route (px4_parametreleri, varsayilandan_farkli) and every change of the recording with its sim time
(bloklar.takipci.parametre_degisimleri); ozet tells those on the route, karsilastir gives no verdict on a trial whose
setting changed on the route (as on one whose person's speed did). And the percent of the route the plugin of the
person tells never goes back: a new speed weighs only the rest of the route anew (RotaDosyasi.hpp,
RoutePercentShown)."""

import datetime
import re
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest
from test_insan_hizi import with_speed
from test_kayit import arguments

import deneme_klasoru as dk
import ekran_karti
import karsilastir
import kayit
import ornek_deneme
import ozet
import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent
PLUGIN = SIM / "plugins" / "insan_hareket"
SOURCE = (PLUGIN / "InsanHareket.cpp").read_text()

# --- the card ---------------------------------------------------------------------------------------------------------


class FakeULog:
    """Two ULogs of one trial: px4.ulg from 10 s, px4_2.ulg (the logger started again) from 30 s."""

    LOGS = {
        "px4.ulg": {
            "start": 10_000_000,
            "initial": {"AF_K_DIST": 0.5, "AF_VEL_MAX": 2.0, "MAV_SYS_ID": 1, "MPC_XY_VEL_MAX": 12.0, "SDLOG_MODE": 0},
            # before the start (the values PX4 had when the logger began), a change, the same value again, one PX4's
            # SITL sets by itself, an INT32 one
            "changed": [(9_000_000, "AF_VEL_MAX", 2.0), (14_500_000, "AF_K_DIST", 1.0), (15_000_000, "AF_K_DIST", 1.0),
                        (16_000_000, "MAV_SYS_ID", 2), (25_250_000, "SDLOG_MODE", 1)],
        },
        "px4_2.ulg": {
            "start": 30_000_000,
            # changed between the two logs: told at the start of the second
            "initial": {"AF_K_DIST": 1.0, "AF_VEL_MAX": 3.0, "MAV_SYS_ID": 2, "MPC_XY_VEL_MAX": 12.0, "SDLOG_MODE": 1},
            "changed": [(41_000_000, "MPC_XY_VEL_MAX", 8.0)],
        },
    }  # fmt: skip

    def __init__(self, path, topics=None, parse_header_only=False):
        log = self.LOGS[Path(path).name]
        self.start_timestamp = log["start"]
        self.initial_parameters = dict(log["initial"])
        self.changed_parameters = list(log["changed"])
        self.data_list = []
        self.logged_messages = []
        self.has_default_parameters = False
        self.msg_info_dict = {}


@pytest.fixture
def fake_ulog(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyulog", types.SimpleNamespace(ULog=FakeULog))


CHANGES = [
    {"t_sim": 14.5, "ad": "AF_K_DIST", "eski": 0.5, "yeni": 1.0},
    {"t_sim": 25.25, "ad": "SDLOG_MODE", "eski": 0, "yeni": 1},
    {"t_sim": 30.0, "ad": "AF_VEL_MAX", "eski": 2.0, "yeni": 3.0},
    {"t_sim": 41.0, "ad": "MPC_XY_VEL_MAX", "eski": 12.0, "yeni": 8.0},
]


def test_every_change_of_a_setting_during_the_record_with_its_time_and_old_value(fake_ulog, tmp_path):
    changes = dk.ulog_parameter_changes([tmp_path / "px4.ulg", tmp_path / "px4_2.ulg"])
    assert changes == CHANGES
    assert isinstance(changes[1]["eski"], int) and isinstance(changes[1]["yeni"], int)
    assert dk.ulog_parameter_changes([tmp_path / "px4.ulg"]) == CHANGES[:2]
    assert dk.ulog_parameter_changes([]) == []


def test_the_card_keeps_the_start_of_the_route_and_lists_the_changes(fake_ulog, tmp_path):
    px4 = kayit.Px4(1, 0, tmp_path, tmp_path)
    recording = kayit.Recording(tmp_path, arguments("yok"), px4, print)
    card = kayit.first_card(tmp_path, arguments("yok"), px4, datetime.datetime(2026, 12, 6, 12, 0, 0))
    assert card["bloklar"]["takipci"]["parametre_degisimleri"] is None  # not known until the end
    (tmp_path / dk.TRUTH).write_text("t,route\n12.0,\n13.0,takip_testi\n20.0,takip_testi\n21.0,\n")
    ulogs = [tmp_path / "px4.ulg", tmp_path / "px4_2.ulg"]
    kayit.finish_card(card, recording, ulogs, None, kayit.VisionStatus(0), proc=tmp_path / "proc", blocks={})
    follower = card["bloklar"]["takipci"]
    assert follower["px4_parametreleri"]["AF_K_DIST"] == 0.5  # at the start of the route (13 s), as before
    assert follower["parametre_degisimleri"] == CHANGES


def test_the_card_says_which_graphics_card_drew_the_sim_and_warns_of_the_weak_one(tmp_path, monkeypatch):
    monkeypatch.setenv("GZ_PARTITION", "k")
    card = kayit.first_card(tmp_path, arguments("yok"), kayit.Px4(1, 0, tmp_path, tmp_path), datetime.datetime.now())
    assert card["sim"]["ekran_karti"] is None
    asked = []

    def look(renderer):
        return lambda partition: asked.append(partition) or ekran_karti.judge(renderer, "DRI_PRIME=1", 1)

    assert kayit.graphics_card(card, look("AMD Radeon RX 6600M (radeonsi, navi23)")) is None
    assert card["sim"]["ekran_karti"] == {"kart": "AMD Radeon RX 6600M", "durum": "iyi", "neden": "ayrı ekran kartı"}
    said = kayit.graphics_card(card, look("AMD Radeon Graphics (radeonsi, renoir)"))
    assert said.startswith("UYARI: Ekran kartı: AMD Radeon Graphics: güçlü kart istendi (DRI_PRIME=1)")
    assert card["sim"]["ekran_karti"]["durum"] == "zayif" and asked == ["k", "k"]


def test_a_ulog_that_cannot_be_read_leaves_the_changes_unknown(monkeypatch, tmp_path):
    def broken(*_args, **_kwargs):
        raise ValueError("bozuk ULog")

    monkeypatch.setitem(sys.modules, "pyulog", types.SimpleNamespace(ULog=broken))
    px4 = kayit.Px4(1, 0, tmp_path, tmp_path)
    said = []
    recording = kayit.Recording(tmp_path, arguments("yok"), px4, said.append)
    card = kayit.first_card(tmp_path, arguments("yok"), px4, datetime.datetime(2026, 12, 6, 12, 0, 0))
    kayit.finish_card(card, recording, [tmp_path / "px4.ulg"], None, kayit.VisionStatus(0), proc=tmp_path, blocks={})
    assert card["bloklar"]["takipci"]["parametre_degisimleri"] is None
    assert any("ULog okunamadı" in s for s in said)


# --- ozet -------------------------------------------------------------------------------------------------------------


def with_changes(folder: Path, changes: list[dict] | None, start: dict | None = None) -> Path:
    """The card of a made-up trial (route 5.00-14.98 s) with these changes of the recording (None: a card of before
    06.12, which has none) and these values at the start of the route."""
    card = dk.read_card(folder)
    follower = card["bloklar"]["takipci"]
    follower["px4_parametreleri"] |= start or {}
    if changes is not None:
        follower["parametre_degisimleri"] = changes
    dk.write_card(folder, card)
    return folder


def test_ozet_tells_only_the_changes_on_the_route(tmp_path):
    folder = with_changes(
        ornek_deneme.make(tmp_path, "a"),
        [{"t_sim": 2.0, "ad": "AF_K_DIST", "eski": 0.3, "yeni": 0.5},  # before the route: in its start values
         {"t_sim": 8.0, "ad": "AF_K_DIST", "eski": 0.5, "yeni": 1.0},
         {"t_sim": 9.5, "ad": "AF_VEL_MAX", "eski": 2, "yeni": 5},
         {"t_sim": 16.0, "ad": "AF_K_DIST", "eski": 1.0, "yeni": 0.5}],  # after it
        {"AF_K_DIST": 0.5},
    )  # fmt: skip
    told = ozet.parameter_changes(ozet.read_trial(folder, with_ulog=False))
    assert told["degisti"] is True
    assert told["degisimler"] == [
        {"t_rota_s": 3.0, "ad": "AF_K_DIST", "eski": 0.5, "yeni": 1.0},
        {"t_rota_s": 4.5, "ad": "AF_VEL_MAX", "eski": 2, "yeni": 5},
    ]
    assert told["etiket"] == "değişti: AF_K_DIST 0,5 → 1 (rota başından 3,0 sn sonra); AF_VEL_MAX 2 → 5 (4,5 sn)"
    summary = ozet.write_summary(folder)
    assert summary["rota"]["px4_ayari"]["degisti"] is True
    text = (folder / "ozet.txt").read_text(encoding="utf-8")
    assert f"PX4 ayarı (rotada): {told['etiket']}" in text
    # ozet's numbers of AF_VEL_MAX (the clipped share) are of the value at the start of the route: said so
    assert "rota başındaki değeri kullanır: AF_VEL_MAX" in text


def test_ozet_says_no_change_and_unknown(tmp_path):
    same = with_changes(ornek_deneme.make(tmp_path, "ayni", minute=1), [])
    told = ozet.parameter_changes(ozet.read_trial(same, with_ulog=False))
    assert told == {"etiket": "değişmedi", "degisti": False, "degisimler": []}
    ozet.write_summary(same)
    text = (same / "ozet.txt").read_text(encoding="utf-8")
    assert "PX4 ayarı (rotada): değişmedi" in text and "rota başındaki değeri kullanır" not in text
    # a card whose ULog could not be read and no event of a ULog: nothing is known
    unknown = with_changes(ornek_deneme.make(tmp_path, "bilinmez", minute=2, follows=False), None)
    card = dk.read_card(unknown)
    card["bloklar"]["takipci"]["parametre_degisimleri"] = None
    dk.write_card(unknown, card)
    told = ozet.parameter_changes(ozet.read_trial(unknown, with_ulog=False))
    assert told["degisti"] is False and told["etiket"].startswith("bilinmiyor")


def test_a_card_of_before_takes_the_changes_from_the_events_of_the_ulog(tmp_path):
    """A card of before 06.12 has no list: the events "parametre: AD = değer" olaylar.txt got from the ULog tell them;
    the old value is the one at the start of the route (or of the change before)."""
    folder = ornek_deneme.make(
        tmp_path, "eski", events=(dk.Event(8.0, "ulog", "parametre: AF_K_DIST = 1"),
                                  dk.Event(10.0, "ulog", "parametre: AF_K_DIST = 1.5"),
                                  dk.Event(11.0, "ulog", "parametre: MPC_Z_P = 1"),
                                  dk.Event(3.0, "ulog", "parametre: AF_VEL_MAX = 4")),
    )  # fmt: skip
    with_changes(folder, None, {"AF_K_DIST": 0.5})
    told = ozet.parameter_changes(ozet.read_trial(folder, with_ulog=False))
    assert told["degisimler"] == [
        {"t_rota_s": 3.0, "ad": "AF_K_DIST", "eski": 0.5, "yeni": 1.0},
        {"t_rota_s": 5.0, "ad": "AF_K_DIST", "eski": 1.0, "yeni": 1.5},
        {"t_rota_s": 6.0, "ad": "MPC_Z_P", "eski": None, "yeni": 1.0},
    ]
    assert "MPC_Z_P ? → 1" in told["etiket"]
    # the made-up trial's own events (mod: from the ULog) and no parameter: no change
    plain = ozet.parameter_changes(ozet.read_trial(ornek_deneme.make(tmp_path, "duz", minute=3), with_ulog=False))
    assert plain["etiket"] == "değişmedi"


def test_every_parameter_ozet_computes_with_is_named():
    used = set(re.findall(r'\.param\("(\w+)"', Path(ozet.__file__).read_text()))
    assert used and used == set(ozet.PARAMS_COMPUTED)


# --- karsilastir ------------------------------------------------------------------------------------------------------


def compare(tmp_path, monkeypatch, *names):
    out = tmp_path / "karsilastirma"
    options = ["--kok", str(tmp_path / "denemeler"), "--cikti-klasoru", str(out), "--pdf-yok", "--video-yok"]
    monkeypatch.setattr("sys.argv", ["karsilastir", *names, *options])
    return karsilastir.main(), out


def test_a_trial_whose_setting_changed_on_the_route_gets_no_verdict(tmp_path, monkeypatch, capsys):
    root = tmp_path / "denemeler"
    with_changes(ornek_deneme.make(root, "sabit", minute=1, lost=(8.0, 9.0)), [], {"AF_K_DIST": 0.5})
    changed = [{"t_sim": 8.0, "ad": "AF_K_DIST", "eski": 0.5, "yeni": 1.0}]
    with_changes(ornek_deneme.make(root, "degisen", minute=2, lost=(8.0, 8.4)), changed, {"AF_K_DIST": 0.5})
    code, out = compare(tmp_path, monkeypatch, "sabit", "degisen")
    printed = capsys.readouterr().out
    assert code == 0
    assert "Karar yok: PX4 ayarı rota sırasında değişti (degisen: AF_K_DIST 0,5 → 1)." in printed
    assert "Daha iyi" not in printed
    table = (out / "karsilastirma.txt").read_text(encoding="utf-8")
    # a long value: the row is written under the table, a trial a line
    assert re.search(r"PX4 ayarı \(rotada\)\s+sabit: değişmedi\s+degisen: değişti: AF_K_DIST 0,5 → 1 \(rota", table), (
        table
    )
    assert "parametre_degisimleri" not in table  # the list itself is not a setting row


@pytest.mark.parametrize("one", [True, False], ids=["in one trial", "in two"])
def test_the_speed_and_a_setting_changed_on_the_route_are_both_told(tmp_path, monkeypatch, capsys, one):
    """kck (07.12.2026): the person's speed and a PX4 setting changed on the route (in one trial, or each in its own):
    the sentence told only the speed, the setting was only in the table "Farklı ayarlar"."""
    root = tmp_path / "denemeler"
    a = with_changes(ornek_deneme.make(root, "a", minute=1, lost=(8.0, 9.0)), [])
    b = with_changes(ornek_deneme.make(root, "b", minute=2, lost=(8.0, 8.4)), [CHANGES[0] | {"t_sim": 8.0}])
    with_speed(b if one else a, [(1.0, None), (9.0, 3.5)])
    code, out = compare(tmp_path, monkeypatch, "a", "b")
    printed = capsys.readouterr().out
    assert code == 0 and "Daha iyi" not in printed
    sentence = (
        f"Karar yok: rota sırasında insanın hızı değişti ({'b' if one else 'a'}) ve PX4 ayarı değişti "
        "(b: AF_K_DIST 0,5 → 1)."
    )
    assert sentence in printed
    assert sentence in (out / "karsilastirma.txt").read_text(encoding="utf-8")
    assert sentence in (out / "rapor.html").read_text(encoding="utf-8").replace("<b>", "").replace("</b>", "")


def test_changes_outside_the_route_do_not_stop_the_verdict(tmp_path, monkeypatch, capsys):
    root = tmp_path / "denemeler"
    before = [{"t_sim": 2.0, "ad": "AF_K_DIST", "eski": 0.3, "yeni": 0.5}]
    after = [{"t_sim": 17.0, "ad": "AF_K_DIST", "eski": 0.5, "yeni": 2.0}]
    with_changes(ornek_deneme.make(root, "a", minute=1, lost=(8.0, 9.0)), before, {"AF_K_DIST": 0.5})
    with_changes(ornek_deneme.make(root, "b", minute=2, lost=(8.0, 8.4)), after, {"AF_K_DIST": 0.5})
    code, out = compare(tmp_path, monkeypatch, "a", "b")
    printed = capsys.readouterr().out
    assert code == 0 and "Daha iyi: b." in printed
    assert "rota sırasında değişti" not in printed
    assert "PX4 ayarı (rotada)" not in (out / "karsilastirma.txt").read_text(encoding="utf-8")


# --- the percent of the route -----------------------------------------------------------------------------------------

# The driver: RoutePercentShown of RotaDosyasi.hpp, fed "<share done>:<speed in force>" one after the other ("reset":
# a new route); prints the percent shown after each.
DRIVER = r"""
#include <cstdlib>
#include <iostream>
#include <string>
#include "RotaDosyasi.hpp"

int main(int argc, char **argv)
{
	auto_follow::RoutePercentShown shown;

	for (int i = 1; i < argc; ++i) {
		const std::string step = argv[i];

		if (step == "reset") {
			shown.Reset();
			continue;
		}

		const std::size_t colon = step.find(':');
		const double done = std::atof(step.substr(0, colon).c_str());
		std::cout << shown.Show(done, std::atof(step.substr(colon + 1).c_str())) << "\n";
	}

	return 0;
}
"""


@pytest.fixture(scope="module")
def driver(tmp_path_factory: pytest.TempPathFactory) -> Path:
    compiler = shutil.which("g++")
    if compiler is None:
        pytest.skip("g++ yok")
    folder = tmp_path_factory.mktemp("yuzde_surucu")
    (folder / "surucu.cpp").write_text(DRIVER)
    program = folder / "surucu"
    build = [compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", str(PLUGIN), str(folder / "surucu.cpp")]
    subprocess.run([*build, "-o", str(program)], check=True, capture_output=True, text=True)
    return program


def shown(driver: Path, *steps: str) -> list[float]:
    out = subprocess.run([str(driver), *steps], capture_output=True, text=True, check=True).stdout
    return [float(x) for x in out.split()]


def test_without_a_new_speed_the_percent_is_the_share_done(driver):
    assert shown(driver, "0:0", "0.3:0", "0.6:0", "1:0") == [0, 30, 60, 100]
    assert shown(driver, "0.4:3.5", "0.5:3.5") == [40, 50]  # a section started: from where it begins


def test_a_faster_person_does_not_make_the_percent_jump_forward(driver):
    # at 50 % the person runs: at the new speed the rest weighs less, the share done jumps to 60 %
    assert shown(driver, "0.5:0", "0.6:3.5", "0.8:3.5", "1:3.5") == [50, 50, 75, 100]


def test_a_slower_person_does_not_make_the_percent_go_back(driver):
    # at 50 % the person walks slower: the share done falls to 40 %; the percent stays and the rest is weighed anew
    assert shown(driver, "0.5:3.5", "0.4:1.4", "0.7:1.4", "1:1.4") == [50, 50, 75, 100]
    # back to the route's own speeds: from where it is again
    assert shown(driver, "0.5:0", "0.4:1.4", "0.7:1.4", "0.75:0", "1:0") == [50, 50, 75, 75, 100]


def test_the_percent_never_goes_back_and_a_new_route_starts_again(driver):
    assert shown(driver, "0.8:0", "0.79:0", "0.81:0") == [80, 80, 81]
    assert shown(driver, "0.9:0", "reset", "0.1:3.5") == [90, 10]


def test_the_plugin_shows_the_percent_through_it():
    def body(name: str) -> str:
        return SOURCE[SOURCE.index(f"InsanHareket::{name}(") :].split("\n}\n", 1)[0]

    percent = body("RoutePercent")
    assert "_percent_shown.Show(" in percent and "_chosen_speed" in percent
    assert "_percent_shown.Reset();" in body("OnRoute")  # a new route starts from its own percent
