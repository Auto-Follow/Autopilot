"""The trial folder (deneme_klasoru.py): its names, the card, olaylar.txt, the size of the trials, and what a ULog
tells, on the sim clock. A ULog is played by a stand-in of pyulog's ULog with the fields the functions read."""

import datetime
import os
import sys
import types

import numpy
import pytest

import deneme_klasoru as dk

NOW = datetime.datetime(2026, 11, 24, 3, 10, 5)


def test_a_name_goes_into_file_names_without_turkish_letters_dots_or_spaces():
    assert dk.clean_name("FT hızlı.2 (şimdi)") == "FT_hizli_2_simdi"
    assert dk.clean_name("Çığ-öğün") == "Cig-ogun"
    assert dk.clean_name("  ") == "deneme"


def test_a_new_trial_gets_its_own_folder_with_date_time_and_name(tmp_path):
    first = dk.new_folder(tmp_path, "ft hızlı", NOW)
    second = dk.new_folder(tmp_path, "ft hızlı", NOW)
    assert first.name == "2026-11-24_03-10-05_ft_hizli"
    assert second.name == "2026-11-24_03-10-05_ft_hizli_2"
    assert (first / dk.TERMINAL).is_dir()
    assert dk.trial_name(first) == "ft_hizli"


def test_a_trial_is_found_by_its_name_its_folder_name_or_its_path_and_the_newest_wins(tmp_path):
    old = dk.new_folder(tmp_path, "ft", NOW)
    new = dk.new_folder(tmp_path, "ft", NOW + datetime.timedelta(minutes=5))
    other = dk.new_folder(tmp_path, "af", NOW + datetime.timedelta(minutes=9))
    assert dk.find_trial("ft", tmp_path) == new
    assert dk.find_trial(old.name, tmp_path) == old
    assert dk.find_trial(str(other), tmp_path) == other
    assert dk.latest_trials(tmp_path, 2) == [new, other]
    with pytest.raises(FileNotFoundError, match="Deneme bulunamadı: yok"):
        dk.find_trial("yok", tmp_path)


@pytest.mark.parametrize("name", ["koşu", "hızlı koşu 1", "v0.2 denemesi"])
def test_a_trial_is_found_by_the_name_sim_kayit_was_given(tmp_path, name):
    """The folder has the name in plain Latin letters (clean_name): "koşu" was not found, "kosu" was."""
    folder = dk.new_folder(tmp_path, name, NOW)
    dk.new_folder(tmp_path, "baska", NOW + datetime.timedelta(minutes=5))
    assert dk.find_trial(name, tmp_path) == dk.find_trial(dk.trial_name(folder), tmp_path) == folder


# --- The folder the records were in before (until 23.12.2026) ---------------------------------------------------------


@pytest.fixture
def two_roots(tmp_path, monkeypatch):
    """~/auto-follow-kayitlar and the ~/auto_follow_kayitlar of before, in a home of the test's own."""
    new, old = tmp_path / "auto-follow-kayitlar", tmp_path / "auto_follow_kayitlar"
    monkeypatch.setattr(dk, "ROOT", new / "denemeler")
    monkeypatch.setattr(dk, "OLD_ROOT", old / "denemeler")
    return new / "denemeler", old / "denemeler"


def test_the_records_go_into_the_folder_with_hyphens():
    assert dk.ROOT == dk.Path.home() / "auto-follow-kayitlar" / "denemeler"
    assert dk.COMPARISONS == dk.Path.home() / "auto-follow-kayitlar" / "karsilastirmalar"


def test_the_trials_in_the_folder_of_before_are_still_found(two_roots, tmp_path):
    root, before = two_roots
    old = dk.new_folder(before, "ft", NOW)
    assert dk.latest_trials(root, 1) == [old]  # no new one yet: the new folder is not even there
    new = dk.new_folder(root, "ft", NOW + datetime.timedelta(minutes=5))
    last = dk.new_folder(before, "af", NOW + datetime.timedelta(minutes=9))
    assert dk.latest_trials(root, 3) == [old, new, last]  # by their time, not by their folder
    assert dk.find_trial("ft", root) == new
    assert dk.find_trial(old.name, root) == old
    assert dk.find_trial("af", root) == last
    elsewhere = dk.new_folder(tmp_path / "baska", "x", NOW)
    assert dk.latest_trials(tmp_path / "baska", 5) == [elsewhere]  # --kok: only that folder


def test_a_link_between_the_two_folders_does_not_show_a_trial_twice(two_roots):
    root, before = two_roots
    trial = dk.new_folder(root, "ft", NOW)
    before.parent.symlink_to(root.parent)
    assert dk.latest_trials(root, 5) == [trial]
    assert dk.move_note() is None


def test_where_the_old_trials_are_and_how_to_move_them_is_said_once(two_roots):
    root, before = two_roots
    assert dk.move_note() is None  # nothing from before
    dk.new_folder(before, "ft", NOW)
    note = dk.move_note()
    assert str(before) in note and "listede görünmeye" in note
    assert f"mv -n {before}/* {root}/" in note
    dk.new_folder(root, "ft", NOW)  # the first trial in the new folder: said then
    assert dk.move_note() is None


def test_the_trials_of_both_folders_count_for_the_storage(two_roots, tmp_path):
    root, before = two_roots
    for folder in (dk.new_folder(root, "a", NOW), dk.new_folder(before, "b", NOW)):
        (folder / "px4.ulg").write_bytes(b"x" * 1000)
    assert dk.storage_warning(root, limit=1500, gazebo=tmp_path / "yok").startswith("UYARI")
    assert dk.storage_warning(root, limit=2500, gazebo=tmp_path / "yok") is None


def test_the_card_is_written_whole_and_read_back(tmp_path):
    card = {"deneme": {"ad": "ft", "amac": "hız 5 m/s"}, "sim": {"insan_boyu_m": 1.72}}
    dk.write_card(tmp_path, card)
    assert dk.read_card(tmp_path) == card
    assert (tmp_path / dk.CARD).read_text(encoding="utf-8").startswith("# Deneme kartı")
    assert not (tmp_path / (dk.CARD + ".yeni")).exists()
    assert dk.read_card(tmp_path / "yok") == {}


def test_a_card_of_before_the_renaming_is_read_with_the_new_names_of_its_blocks(tmp_path):
    old = {new: old for old, new in dk.OLD_BLOCK_NAMES.items()}
    many = [{"ad": old["sim_konum_paylas"], "program": "/r/tez/sim/konum_paylas.py"}, {"ad": "baska"}]
    card = {
        "bloklar": {
            "yon_kaynagi": {"ad": old["sim_yon_paylas"], "program": "/r/tez/sim/yon_paylas.py"},
            "konum_kaynagi": {"ad": "birden çok", "programlar": many},
            "takipci": {"ad": "Follow Target"},
            "vision_zinciri": None,
        }
    }
    dk.write_card(tmp_path, card)
    blocks = dk.read_card(tmp_path)["bloklar"]
    assert blocks["yon_kaynagi"] == {"ad": "sim_yon_paylas", "program": "/r/tez/sim/yon_paylas.py"}
    assert [p["ad"] for p in blocks["konum_kaynagi"]["programlar"]] == ["sim_konum_paylas", "baska"]
    assert blocks["takipci"] == {"ad": "Follow Target"} and blocks["vision_zinciri"] is None
    text = (tmp_path / dk.CARD).read_text(encoding="utf-8")
    assert f"ad: {old['sim_yon_paylas']}" in text and "sim_yon_paylas" not in text  # the file is not changed


def test_events_are_added_with_a_header_and_read_back_in_the_order_of_sim_time(tmp_path):
    dk.add_events(tmp_path, [dk.Event(12.5, "kayit", "kayıt başladı", "a\tb"), dk.Event(3.25, "ulog", "ARM")])
    dk.add_events(tmp_path, [dk.Event(7.0, "vision", "eşik 0.4")])
    text = (tmp_path / dk.EVENTS).read_text(encoding="utf-8")
    assert text.count("t_sim\tkaynak\tolay\tnot\n") == 1
    assert "12.500\tkayit\tkayıt başladı\ta b\n" in text  # a tab inside a text does not make a column
    assert dk.read_events(tmp_path / dk.EVENTS) == [
        dk.Event(3.25, "ulog", "ARM", ""),
        dk.Event(7.0, "vision", "eşik 0.4", ""),
        dk.Event(12.5, "kayit", "kayıt başladı", "a b"),
    ]
    dk.sort_events(tmp_path)
    lines = (tmp_path / dk.EVENTS).read_text(encoding="utf-8").splitlines()
    assert [line.split("\t")[0] for line in lines if line[0].isdigit()] == ["3.250", "7.000", "12.500"]


def test_the_events_of_the_k1_prototype_are_read_by_their_header(tmp_path):
    (tmp_path / dk.EVENTS).write_text(
        "# eski\nt_sim\tt_pilot\tkaynak\tolay\tnot\n63.43\t45.8\tulog\tmod: AUTO FOLLOW\t\n"
        "18.77\t0.8\tpilot\tmod: Hold\tilk_durum\nbozuk satır\n",
        encoding="utf-8",
    )
    assert dk.read_events(tmp_path / dk.EVENTS) == [
        dk.Event(18.77, "pilot", "mod: Hold", "ilk_durum"),
        dk.Event(63.43, "ulog", "mod: AUTO FOLLOW", ""),
    ]


def test_the_size_counts_a_hard_linked_file_once_and_warns_above_the_limit(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "px4.ulg").write_bytes(b"x" * 1000)
    os.link(tmp_path / "a" / "px4.ulg", tmp_path / "kopya.ulg")
    assert dk.folder_size(tmp_path) == 1000
    gazebo = tmp_path / "gz"
    assert dk.storage_warning(tmp_path, limit=2000, gazebo=gazebo) is None
    gazebo.mkdir()
    (gazebo / "state.tlog").write_bytes(b"x" * 1500)
    warning = dk.storage_warning(tmp_path / "a", limit=2000, gazebo=gazebo)  # 1000 + 1500 bytes
    assert warning.startswith("UYARI: kayıtlar 0.0 GB") and "Hiçbir şey silinmedi" in warning
    assert (tmp_path / "a" / "px4.ulg").exists()


def test_the_file_list_has_size_and_sha256_but_not_the_files_made_again(tmp_path):
    (tmp_path / "gercek_degerler.csv").write_text("t\n1\n")
    (tmp_path / dk.CARD).write_text("x")
    (tmp_path / dk.SUMMARY_JSON).write_text("{}")
    files = dk.file_list(tmp_path)
    assert list(files) == ["gercek_degerler.csv"]
    assert files["gercek_degerler.csv"]["boyut_bayt"] == 4
    assert files["gercek_degerler.csv"]["sha256"].startswith("a613c9")


# --- What a ULog tells ----------------------------------------------------------------------------------------------


class FakeData:
    def __init__(self, name, data):
        self.name, self.multi_id, self.data = name, 0, {k: numpy.array(v) for k, v in data.items()}


class FakeMessage:
    def __init__(self, timestamp, level, text):
        self.timestamp, self.log_level, self.message = timestamp, level, text

    def log_level_str(self):
        return {ord("4"): "WARNING", ord("6"): "INFO"}[self.log_level]


class FakeULog:
    """What deneme_klasoru reads of pyulog's ULog: timestamps in microseconds of the sim clock."""

    def __init__(self, path, topics=None, parse_header_only=False):
        self.start_timestamp = 10_000_000
        self.data_list = [
            FakeData(
                "vehicle_status",
                {
                    "timestamp": [10_000_000, 26_060_000, 63_430_000, 200_000_000],
                    "arming_state": [1, 2, 2, 1],
                    "nav_state": [4, 17, 19, 4],
                },
            ),  # fmt: skip
            FakeData(
                "vehicle_command",
                {
                    "timestamp": [63_400_000],
                    "command": [176],
                    "param1": [1.0],
                    "param2": [4.0],
                    "param3": [8.0],
                    "source_system": [255],
                    "source_component": [190],
                },
            ),  # fmt: skip
        ]
        self.changed_parameters = [(5_000_000, "FLW_TGT_DST", 11.4), (17_780_000, "FLW_TGT_MAX_VEL", 5.0)]
        self.logged_messages = [
            FakeMessage(27_800_000, ord("6"), "Takeoff detected"),
            FakeMessage(30_000_000, ord("6"), "ignored info"),
            FakeMessage(40_000_000, ord("4"), "Wind estimate"),
        ]
        self.initial_parameters = {"FLW_TGT_DST": 11.4, "FLW_TGT_MAX_VEL": 2.0, "SDLOG_MODE": 0, "MC_ROLL_P": 6.5}
        self.has_default_parameters = True
        self.msg_info_dict = {"ver_sw": "d6f12ad1c4c0ffee"}

    def get_default_parameters(self, kind):
        return {"FLW_TGT_MAX_VEL": 2.0, "MC_ROLL_P": 6.5}


@pytest.fixture
def fake_ulog(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyulog", types.SimpleNamespace(ULog=FakeULog))


def test_a_ulog_becomes_events_on_the_sim_clock_with_mode_names(fake_ulog, tmp_path):
    events = dk.ulog_events(tmp_path / "px4.ulg")
    assert [(round(e.t_sim, 6), e.olay) for e in events] == [
        (10.0, "mod: Hold"),
        (17.78, "parametre: FLW_TGT_MAX_VEL = 5"),
        (26.06, "ARM"),
        (26.06, "mod: Takeoff"),
        (27.8, "PX4: Takeoff detected"),
        (40.0, "PX4: Wind estimate"),
        (63.4, "komut: DO_SET_MODE 1 4 8"),
        (63.43, "mod: Follow Target"),
        (200.0, "DISARM"),
        (200.0, "mod: Hold"),
    ]
    assert all(e.kaynak == "ulog" for e in events)
    assert events[0].not_ == "kaydın başında"
    assert next(e for e in events if e.olay.startswith("komut")).not_ == "sistem 255, bileşen 190"


def test_the_card_takes_the_parameters_at_the_start_of_the_route_and_those_unlike_their_default(fake_ulog, tmp_path):
    before, changed_before = dk.ulog_parameters(tmp_path / "px4.ulg", at=15.0)
    after, changed_after = dk.ulog_parameters(tmp_path / "px4.ulg", at=None)
    assert before == {"FLW_TGT_DST": 11.4, "FLW_TGT_MAX_VEL": 2.0, "SDLOG_MODE": 0}
    assert changed_before == {}
    assert after["FLW_TGT_MAX_VEL"] == 5.0
    assert changed_after == {"FLW_TGT_MAX_VEL": 5.0}
    assert dk.ulog_version(tmp_path / "px4.ulg") == "d6f12ad1c4"


def test_a_ulog_that_goes_on_from_an_earlier_one_has_no_events_for_its_first_state(fake_ulog, tmp_path):
    whole = dk.ulog_events(tmp_path / "px4.ulg")
    continued = dk.ulog_events(tmp_path / "px4_2.ulg", continued=True)
    assert continued == [e for e in whole if e.not_ != "kaydın başında"]
    assert len(continued) == len(whole) - 1


def test_the_ulogs_of_a_trial_are_in_their_order_and_the_one_of_a_moment_is_found(fake_ulog, tmp_path):
    for name in ("px4_10.ulg", "px4_2.ulg", "px4.ulg", "px4_x.ulg", "eski.ulg"):
        (tmp_path / name).write_bytes(b"")
    paths = dk.ulog_files(tmp_path)
    assert [p.name for p in paths] == ["px4.ulg", "px4_2.ulg", "px4_10.ulg"]
    assert dk.ulog_at(paths, None) == paths[-1]
    assert dk.ulog_at(paths, 5.0) == paths[0]  # every ULog here starts at 10 s (FakeULog)
    assert dk.ulog_at(paths, 12.0) == paths[-1]
    assert dk.ulog_files(tmp_path / "yok") == []


def test_a_card_of_before_adim_51_is_read_on(tmp_path):
    """A card written before the stream delay and the list of the slots were in it: the stream delay comes from its
    video's option (the same stream, the same measurement), the list is empty; a card of now has both."""
    old = {"kayitlar": {"video": {"dosya": dk.VIDEO, "boyut": "yayin"}}, "saat": {"kayit_basi_sim_s": 1.0}}
    assert dk.card_stream_delay(old) == (60.0, "eski kart: " + dk.stream_delay("yayin")[1])
    assert dk.card_stream_delay({}) == (None, "eski kart: video yok")
    assert dk.card_slots(old) == {} and dk.card_slots({}) == {}
    new = {"saat": {"yayin_gecikmesi_ms": 0.0, "yayin_gecikmesi_kaynagi": "Gazebo'nun damgası"},
           "bloklar": {"yuvalar": {"kayit": {"option": "720p"}}}}  # fmt: skip
    assert dk.card_stream_delay(new) == (0.0, "Gazebo'nun damgası")
    assert dk.card_slots(new) == {"kayit": {"option": "720p"}}


def test_the_list_of_files_does_not_read_a_folder_it_is_told_to_leave(tmp_path, monkeypatch):
    """rv's D8: the card's list of files read the whole Gazebo log of the session (gazebo/state.tlog, ~1.1 GB an
    hour of flying) for its sha256, then left it out."""
    (tmp_path / "gazebo").mkdir()
    (tmp_path / "gazebo" / "state.tlog").write_bytes(b"x" * 100)
    (tmp_path / dk.TRUTH).write_text("t\n1\n")
    hashed = []
    real = dk.sha256
    monkeypatch.setattr(dk, "sha256", lambda path: hashed.append(path.name) or real(path))
    files = dk.file_list(tmp_path, skip=("gazebo",))
    assert list(files) == [dk.TRUTH] and hashed == [dk.TRUTH]


@pytest.mark.parametrize(
    ("times", "kept"),
    [
        ([10_500_000, 63_400_000], [10.5, 63.4]),  # the first command 0.5 s after the start is of the trial
        ([9_700_000, 9_900_000, 10_500_000], [10.5]),  # two of before the start (the logger's queue): not
    ],
)
def test_only_the_commands_from_before_the_start_of_the_ulog_are_left_out(times, kept, monkeypatch, tmp_path):
    """rv's D9: the first vehicle_command row of a ULog was left out if it was in its first second. A new logger
    writes the topic's last value(s) from before it started, with their own stamps (7 real ULogs, 29.11: the first
    row 0.3-40 s before the start, unchanged; bi's px4_2 begins with px4's DO_SET_MODE of 75.904 s); a real first
    command in the first second is of the trial."""

    class CommandsULog(FakeULog):
        def __init__(self, path, topics=None, parse_header_only=False):
            super().__init__(path, topics, parse_header_only)
            n = len(times)
            self.data_list[1] = FakeData(
                "vehicle_command",
                {"timestamp": times, "command": [176] * n, "param1": [1.0] * n, "param2": [4.0] * n,
                 "param3": [8.0] * n, "source_system": [255] * n, "source_component": [190] * n},
            )  # fmt: skip

    monkeypatch.setitem(sys.modules, "pyulog", types.SimpleNamespace(ULog=CommandsULog))
    events = dk.ulog_events(tmp_path / "px4.ulg")
    assert [round(e.t_sim, 6) for e in events if e.olay.startswith("komut")] == kept
