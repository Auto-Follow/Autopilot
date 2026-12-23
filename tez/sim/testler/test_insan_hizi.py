"""The person's speed chosen live (05.12, Ahmet: "yürüyüş ve koşu için"): /model/insan/hiz (gz.msgs.Double; 0 = the
route's own speeds) replaces the speed of every "git" line of a route, at once, also while it is walked; "don" and
"bekle" stay. The plugin (InsanHareket, RotaDosyasi.hpp) tells the speed in force in the message of the box Rota
(ayarlar.secilen_hiz_m_s), sim_rota sends it (--hiz), the record writes when it changed (olaylar.txt, deneme.yaml
sim.insan_hizi), ozet tells it for the route and karsilastir gives no verdict on trials walked at different speeds."""

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from test_komutlar import command_of, made_up_repo, run, stub

import deneme_klasoru as dk
import karsilastir
import kayit
import ornek_deneme
import ozet
import rota
import sahte
import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent
PLUGIN = SIM / "plugins" / "insan_hareket"
SOURCE = (PLUGIN / "InsanHareket.cpp").read_text()
HEADER = (PLUGIN / "RotaDosyasi.hpp").read_text()

# --- The plugin -------------------------------------------------------------------------------------------------------

# The driver: tries the speed functions of RotaDosyasi.hpp.
#   choose <asked>                  ok, speed, error (one per line)
#   job <line speed> <chosen> <0|1 approach>
#   status <chosen>                 the JSON of the box Rota with that speed in force
DRIVER = r"""
#include <iostream>
#include <string>
#include "RotaDosyasi.hpp"

int main(int, char **argv)
{
	const std::string what = argv[1];

	if (what == "choose") {
		const auto_follow::SpeedChoice c = auto_follow::ChooseSpeed(std::stod(argv[2]));
		std::cout << c.ok << "\n" << c.speed << "\n" << c.error << "\n";

	} else if (what == "job") {
		std::cout << auto_follow::JobSpeed(std::stod(argv[2]), std::stod(argv[3]), std::string(argv[4]) == "1") << "\n";

	} else if (what == "status") {
		auto_follow::RouteStatus s;
		s.chosen_speed = std::stod(argv[2]);
		std::cout << auto_follow::StatusJson(s);
	}

	return 0;
}
"""


@pytest.fixture(scope="module")
def driver(tmp_path_factory: pytest.TempPathFactory) -> Path:
    compiler = shutil.which("g++")
    if compiler is None:
        pytest.skip("g++ yok")
    folder = tmp_path_factory.mktemp("hiz_surucu")
    (folder / "surucu.cpp").write_text(DRIVER)
    program = folder / "surucu"
    build = [compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror", "-I", str(PLUGIN), str(folder / "surucu.cpp")]
    subprocess.run([*build, "-o", str(program)], check=True, capture_output=True, text=True)
    return program


def drive(driver: Path, *args: str) -> str:
    return subprocess.run([str(driver), *args], capture_output=True, text=True, check=True).stdout


def choose(driver: Path, asked: str) -> tuple[bool, float, str]:
    ok, speed, error = drive(driver, "choose", asked).split("\n")[:3]
    return ok == "1", float(speed), error


def test_the_plugin_takes_zero_or_a_speed_from_a_slow_walk_to_its_fastest_run(driver):
    assert choose(driver, "0") == (True, 0.0, "")
    assert choose(driver, "0.3") == (True, 0.3, "")
    assert choose(driver, "3.5") == (True, 3.5, "")
    assert choose(driver, "6") == (True, 6.0, "")
    for bad in ("0.29", "6.01", "-1", "nan", "inf"):
        ok, speed, error = choose(driver, bad)
        assert not ok and speed == 0.0, bad
        assert "0 (rotadaki gibi) ya da 0,3–6 m/s" in error, bad


def test_the_chosen_speed_replaces_the_lines_but_not_the_approach(driver):
    assert float(drive(driver, "job", "1.6", "0", "0")) == 1.6  # the route's own
    assert float(drive(driver, "job", "1.6", "3.5", "0")) == 3.5
    assert float(drive(driver, "job", "6", "1.4", "0")) == 1.4
    assert float(drive(driver, "job", "3.5", "1.4", "1")) == 3.5  # the run to where the route begins is not of it


def test_the_box_rota_tells_the_speed_in_force(driver):
    message = json.loads(drive(driver, "status", "0"))
    assert message["ayarlar"] == {"secilen_hiz_m_s": None}
    message = json.loads(drive(driver, "status", "3.5"))
    assert message["ayarlar"] == {"secilen_hiz_m_s": 3.5}
    assert json.loads(drive(driver, "status", "0.35"))["ayarlar"]["secilen_hiz_m_s"] == 0.35
    assert len(drive(driver, "status", "1.4").encode()) <= sim_ortak.STATUS_LIMIT


def test_the_numbers_of_the_plugin_and_of_sim_ortak_are_the_same():
    assert float(re.search(r"kChosenSpeedMin = ([\d.]+);", HEADER).group(1)) == sim_ortak.CHOSEN_SPEED_MIN
    assert float(re.search(r"kChosenSpeedMax = ([\d.]+);", HEADER).group(1)) == sim_ortak.CHOSEN_SPEED_MAX
    assert sim_ortak.CHOSEN_SPEED_MAX == rota.MAX_SPEED
    assert sim_ortak.person_topic("hiz") == "/model/insan/hiz"


def body(name: str) -> str:
    return SOURCE[SOURCE.index(f"InsanHareket::{name}(") :].split("\n}\n", 1)[0]


def test_the_plugin_listens_for_the_speed_and_uses_it_live():
    configure = body("Configure")
    assert '"/hiz"' in configure and "&InsanHareket::OnSpeed" in configure
    on_speed = body("OnSpeed")
    assert "ChooseSpeed(" in on_speed and "_chosen_speed =" in on_speed and "lock_guard" in on_speed
    # every speed of a job the route asks for goes through JobSpeed: the chosen one, read at every step
    route_command = body("RouteCommand")
    assert "job.speed" not in route_command.replace("JobSpeed(job.speed", "")
    assert route_command.count("JobSpeed(") >= 1
    # the expected time (the percent) of a "git" is its way at the speed in force
    assert "JobSpeed(" in body("RoutePercent")
    tell = body("TellStatus")
    assert "status.chosen_speed = _chosen_speed;" in tell
    told = tell[tell.index("const std::string told") :].split(";", 1)[0]
    assert "chosen_speed" in told  # a new speed is told at once


# --- sim_rota --hiz ---------------------------------------------------------------------------------------------------


def test_a_speed_is_a_number_of_m_s_or_a_word():
    assert rota.speed_of("rota") == 0.0
    assert rota.speed_of("0") == 0.0
    assert rota.speed_of("yuruyus") == 1.4
    assert rota.speed_of("yürüyüş") == 1.4
    assert rota.speed_of("kosu") == 3.5
    assert rota.speed_of("koşu") == 3.5
    assert rota.speed_of("2.5") == 2.5
    assert rota.speed_of("2,5") == 2.5  # as a Turkish keyboard writes it
    for bad in ("0.2", "6.5", "-1", "hızlı", "nan", ""):
        with pytest.raises(rota.RouteError, match="0,3 ile 6 m/s arası"):
            rota.speed_of(bad)


def test_the_expected_time_at_a_chosen_speed(tmp_path):
    file = tmp_path / "k.txt"
    file.write_text("git 0 0 1\ngit 10 0 1\nbekle 5\ngit 10 7 2\n")
    assert rota.check(file, "k", True).duration_s == pytest.approx(10 + 5 + 3.5)
    assert rota.check(file, "k", True, speed=3.5).duration_s == pytest.approx(10 / 3.5 + 5 + 7 / 3.5)
    assert "insanın hızı 3,5 m/s" in rota.summary(rota.check(file, "k", True, speed=3.5))


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = made_up_repo(tmp_path / "repo", "sim_rota")
    for script in ("rota.py", "sim_ortak.py"):
        shutil.copy2(SIM / script, repo / "tez" / "sim" / script)
    routes = repo / "tez" / "sim" / "models" / "insan" / "rotalar"
    routes.mkdir(parents=True)
    (routes / "kare.txt").write_text("bolum ilk\ngit 13 0 1.6\ngit 20 0 1.6\n")
    return repo


def sim_rota(repo: Path, tmp_path: Path, *args: str, topics=("/clock", "/model/insan/rota", "/model/insan/hiz")):
    """sim_rota with a gz that lists these topics and writes down every other call, one line each."""
    log = tmp_path / "gz.log"
    listing = "\\n".join(topics)
    stub(tmp_path / "bin" / "gz", f"if [ \"$2\" = -l ]; then printf '{listing}\\n'; exit 0; fi\necho \"$*\" >> '{log}'")
    return run(command_of(repo, "sim_rota"), *args, home=tmp_path / "home", stubs=tmp_path / "bin")


def sent(tmp_path: Path) -> list[str]:
    log = tmp_path / "gz.log"
    return log.read_text().splitlines() if log.exists() else []


def test_sim_rota_sends_only_the_speed(repo, tmp_path):
    result = sim_rota(repo, tmp_path, "--hiz", "3,5")
    assert result.returncode == 0, result.stdout
    assert sent(tmp_path) == ["topic -t /model/insan/hiz -m gz.msgs.Double -p data: 3.5"]
    assert result.stdout.startswith("Gönderildi: insanın hızı 3,5 m/s")
    result = sim_rota(repo, tmp_path, "--hiz", "rota")
    assert sent(tmp_path)[-1] == "topic -t /model/insan/hiz -m gz.msgs.Double -p data: 0"
    assert result.stdout.startswith("Gönderildi: insanın hızı rotadaki gibi")


def test_sim_rota_sends_the_speed_before_the_route(repo, tmp_path):
    result = sim_rota(repo, tmp_path, "kare", "ilk", "--hiz", "kosu")
    assert result.returncode == 0, result.stdout
    assert sent(tmp_path) == [
        "topic -t /model/insan/hiz -m gz.msgs.Double -p data: 3.5",
        'topic -t /model/insan/rota -m gz.msgs.StringMsg -p data: "kare ilk"',
    ]


def lossy_gz(tmp_path: Path, lost_speeds: int = 0, lost_routes: int = 0, asked: str | None = None) -> Path:
    """A gz whose plugin tells the speed in force and the last route asked for (sim_durum) and does not hear the first
    messages of each kind; asked: a route it was asked for before."""
    log, plugin = tmp_path / "gz.log", tmp_path / "plugin.py"
    plugin.write_text(f"""import json, pathlib, sys, time
log, words = pathlib.Path({str(log)!r}), sys.argv[1:]
def heard(topic, lost):
    sent = [l.split("data: ")[1] for l in log.read_text().splitlines() if topic in l] if log.exists() else []
    return sent[lost:][-1:]
if words[1] == "-l":
    print("/model/insan/rota\\n/model/insan/hiz\\n/auto_follow/sim_durum")
elif words[1] == "-e":
    while True:
        speed, route = heard("insan/hiz", {lost_speeds}), heard("insan/rota", {lost_routes})
        data = json.loads(route[0]) if route else {asked!r}
        request = {{"data": data, "result": "started", "reason": None}} if data else None
        box = {{"slot": "rota", "output": {{"request": request}},
               "ayarlar": {{"secilen_hiz_m_s": (float(speed[0]) or None) if speed else None}}}}
        print(json.dumps({{"data": json.dumps({{"slot": "insan"}})}}), flush=True)
        print(json.dumps({{"data": json.dumps(box)}}), flush=True)
        time.sleep(0.05)
else:
    with log.open("a") as file:
        file.write(" ".join(words) + "\\n")
""")
    stub(tmp_path / "bin" / "gz", f"exec '{sys.executable}' '{plugin}' \"$@\"")
    return log


SPEED_SENT = "topic -t /model/insan/hiz -m gz.msgs.Double -p data: 0.8"
ROUTE_SENT = 'topic -t /model/insan/rota -m gz.msgs.StringMsg -p data: "kare"'


@pytest.mark.parametrize(("speeds", "routes"), [(0, 0), (2, 0), (0, 2), (1, 1)])
def test_sim_rota_sends_a_lost_speed_or_route_again(repo, tmp_path, speeds, routes):
    """A message to the plugin can get lost (22.12: 3 of 76 speeds, so that the person walked at the route's own
    speeds, and 1 route, so that nobody walked), although sim_rota said it was sent."""
    log = lossy_gz(tmp_path, speeds, routes)
    result = run(command_of(repo, "sim_rota"), "kare", "--hiz", "0,8", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 0, result.stdout
    assert log.read_text().splitlines() == [SPEED_SENT] * (speeds + 1) + [ROUTE_SENT] * (routes + 1)


def test_sim_rota_does_not_send_the_route_when_the_speed_never_arrives(repo, tmp_path):
    log = lossy_gz(tmp_path, lost_speeds=99)
    result = run(command_of(repo, "sim_rota"), "kare", "--hiz", "0,8", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert "HATA: insanın hızı sime ulaşmadı" in result.stdout
    assert "insan/rota" not in log.read_text()


def test_sim_rota_says_when_the_route_never_arrives(repo, tmp_path):
    lossy_gz(tmp_path, lost_routes=99)
    result = run(command_of(repo, "sim_rota"), "kare", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 1
    assert "HATA: rota sime ulaşmadı" in result.stdout


def test_a_route_asked_for_again_is_sent_once(repo, tmp_path):
    """The plugin tells the last request: the same one again cannot be told from the first, and sent twice the person
    would begin twice."""
    log = lossy_gz(tmp_path, lost_routes=99, asked="kare")
    result = run(command_of(repo, "sim_rota"), "kare", home=tmp_path / "home", stubs=tmp_path / "bin")
    assert result.returncode == 0
    assert log.read_text().splitlines() == [ROUTE_SENT]


def test_sim_rota_refuses_a_bad_speed_and_a_plugin_that_cannot_take_one(repo, tmp_path):
    result = sim_rota(repo, tmp_path, "kare", "--hiz", "9")
    assert result.returncode == 1 and "0,3 ile 6 m/s arası" in result.stdout
    assert sent(tmp_path) == []
    result = sim_rota(repo, tmp_path, "kare", "--hiz")
    assert result.returncode == 1 and "--hiz" in result.stdout
    # a plugin built before the speed could be chosen: nothing is sent, not even the route
    result = sim_rota(repo, tmp_path, "kare", "--hiz", "kosu", topics=("/clock", "/model/insan/rota"))
    assert result.returncode == 1 and "eklenti hız seçimini bilmiyor" in result.stdout
    assert sent(tmp_path) == []


def test_the_help_tells_the_speed_in_turkish(repo, tmp_path):
    result = run(command_of(repo, "sim_rota"), "--help", home=tmp_path / "home")
    assert "--hiz" in result.stdout and "yuruyus" in result.stdout and "kosu" in result.stdout
    assert "rotadaki gibi" in result.stdout


def test_the_check_tells_the_expected_time_at_a_speed(repo, tmp_path):
    result = run(command_of(repo, "sim_rota"), "--denetle", "kare", "--hiz", "3.5", home=tmp_path / "home",
                 stubs=tmp_path / "nothing")  # fmt: skip
    assert result.returncode == 0, result.stdout
    assert "insanın hızı 3,5 m/s" in result.stdout


# --- The record -------------------------------------------------------------------------------------------------------


def rota_status(speed: float | None) -> object:
    entry = sim_ortak.status_entry("InsanHareket", 1.0, "rota", "takip_testi", None, "running",
                                   ayarlar={"secilen_hiz_m_s": speed})  # fmt: skip
    return sahte.text(sim_ortak.status_text(entry))


def test_the_record_notes_every_change_of_the_speed_in_force(tmp_path):
    times = iter([10.0, 10.5, 11.0, 20.0, 20.5])
    told = []
    sim = kayit.SimStates(lambda: next(times), told.append)
    for speed in (None, None, 3.5, 3.5, None):
        sim.on_message(rota_status(speed))
    assert sim.speeds == [(10.0, None), (11.0, 3.5), (20.5, None)]
    assert told == [None, 3.5, None]
    # a plugin built before the speed could be chosen says nothing of it
    old = kayit.SimStates(lambda: 1.0)
    old.on_message(sahte.text(sim_ortak.status_text(sim_ortak.status_entry(
        "InsanHareket", 1.0, "rota", "yok", None, "no_data"))))  # fmt: skip
    assert old.speeds == []


def test_the_card_and_the_events_tell_the_speed(tmp_path):
    px4 = kayit.Px4(1, 0, tmp_path, tmp_path)
    arguments = argparse.Namespace(video="yok", video_portu=5600, dunya="duz_alan", dron="x500_kamera_35_0", amac=None)
    recording = kayit.Recording(tmp_path, arguments, px4, print)
    recording.on_clock(sahte.clock(12.0))
    recording.sim_states.on_message(rota_status(3.5))
    assert [e.olay for e in recording.pending] == ["insan hızı: 3,5 m/s (rotanın git hızları yerine)"]
    recording.on_clock(sahte.clock(30.0))
    recording.sim_states.on_message(rota_status(None))
    assert recording.pending[-1].olay == "insan hızı: rotadaki gibi"
    card = kayit.speed_card(recording.sim_states.speeds)
    assert card["secim"] == "değişti"
    assert card["degisimler"] == [{"t_sim": 12.0, "hiz_m_s": 3.5}, {"t_sim": 30.0, "hiz_m_s": None}]
    assert kayit.speed_card([(5.0, 1.4)])["secim"] == "1,4 m/s"
    assert kayit.speed_card([(5.0, None)])["secim"] == "rotadaki gibi"
    unheard = kayit.speed_card([])
    assert unheard["secim"] == "rotadaki gibi" and "gelmedi" in unheard["kaynak"]


# --- ozet and karsilastir ---------------------------------------------------------------------------------------------


def with_speed(folder: Path, changes: list[tuple[float | None, float | None]] | None) -> Path:
    """The card of a made-up trial (route 5.00-14.98 s) with the speed in force: changes [(t_sim, m/s or None)]."""
    card = dk.read_card(folder)
    if changes is not None:
        card["sim"]["insan_hizi"] = kayit.speed_card(changes)
    dk.write_card(folder, card)
    return folder


def test_ozet_tells_the_speed_on_the_route():
    def on_route(changes):
        card = {"sim": {"insan_hizi": kayit.speed_card(changes)}} if changes is not None else {"sim": {}}
        return ozet.person_speed(card, 5.0, 14.98)

    assert on_route(None) == {"etiket": "rotadaki gibi", "hiz_m_s": None, "degisti": False}  # a card of before 05.12
    assert on_route([(0.5, 3.5)]) == {"etiket": "3,5 m/s", "hiz_m_s": 3.5, "degisti": False}
    assert on_route([(0.5, None), (4.0, 1.4)])["etiket"] == "1,4 m/s"  # changed before the route began
    assert on_route([(5.3, 1.4)])["etiket"] == "1,4 m/s"  # first heard just after the route began: the state, no change
    assert on_route([(0.5, None), (16.0, 3.5)])["etiket"] == "rotadaki gibi"  # after the route ended
    during = on_route([(0.5, None), (8.0, 3.5)])
    assert during["degisti"] and during["hiz_m_s"] is None
    assert during["etiket"] == "değişti: rotadaki gibi → 3,5 m/s (rota başından 3,0 sn sonra)"


def test_the_summary_tells_the_speed(tmp_path):
    folder = with_speed(ornek_deneme.make(tmp_path, "kosu"), [(1.0, 3.5)])
    summary = ozet.write_summary(folder)
    assert summary["rota"]["insan_hizi"]["etiket"] == "3,5 m/s"
    assert "İnsanın hızı (rotada): 3,5 m/s" in (folder / "ozet.txt").read_text(encoding="utf-8")


def compare(tmp_path, monkeypatch, *names):
    out = tmp_path / "karsilastirma"
    options = ["--kok", str(tmp_path / "denemeler"), "--cikti", str(out), "--pdf-yok", "--video-yok"]
    monkeypatch.setattr("sys.argv", ["karsilastir", *names, *options])
    return karsilastir.main(), out


def test_trials_at_different_speeds_get_no_verdict(tmp_path, monkeypatch, capsys):
    root = tmp_path / "denemeler"
    with_speed(ornek_deneme.make(root, "yuru", minute=1, lost=(8.0, 9.0)), [(1.0, 1.4)])
    with_speed(ornek_deneme.make(root, "kos", minute=2, lost=(8.0, 8.4), max_speed=5.0), [(1.0, 3.5)])
    code, out = compare(tmp_path, monkeypatch, "yuru", "kos")
    printed = capsys.readouterr().out
    assert code == 0
    assert "Karar yok: insan denemelerde farklı hızda yürüdü (yuru: 1,4 m/s, kos: 3,5 m/s)." in printed
    assert "Daha iyi" not in printed
    table = (out / "karsilastirma.txt").read_text(encoding="utf-8")
    assert re.search(r"insanın hızı \(rotada\)\s+1,4 m/s\s+3,5 m/s", table), table


def test_a_trial_whose_speed_changed_on_the_route_gets_no_verdict(tmp_path, monkeypatch, capsys):
    root = tmp_path / "denemeler"
    ornek_deneme.make(root, "eski", minute=1)  # a card of before 05.12: the route's own speeds
    with_speed(ornek_deneme.make(root, "degisen", minute=2, lost=(8.0, 8.4)), [(1.0, None), (8.0, 3.5)])
    code, _ = compare(tmp_path, monkeypatch, "eski", "degisen")
    printed = capsys.readouterr().out
    assert code == 0
    assert "Karar yok: insanın hızı rota sırasında değişti (degisen)" in printed


def test_trials_at_the_same_chosen_speed_are_compared(tmp_path, monkeypatch, capsys):
    root = tmp_path / "denemeler"
    with_speed(ornek_deneme.make(root, "a", minute=1, lost=(8.0, 9.0)), [(1.0, 3.5)])
    with_speed(ornek_deneme.make(root, "b", minute=2, lost=(8.0, 8.4)), [(0.2, 3.5)])
    code, _ = compare(tmp_path, monkeypatch, "a", "b")
    printed = capsys.readouterr().out
    assert code == 0 and "Daha iyi: b." in printed
    assert "farklı hızda" not in printed and "hızı rota sırasında" not in printed
    assert math.isclose(sim_ortak.CHOSEN_SPEED_MIN, 0.3)
