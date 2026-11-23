"""gercek_degerler.py: the record file (its columns come from one table), names with a comma, a file that is there
already, and the end of the record when the simulation starts again."""

import argparse
import csv
import sys
from pathlib import Path

import pytest

import gercek_degerler
import sahte
import sim_ortak
from sahte import SahteSim

COLUMNS = list(gercek_degerler.COLUMNS)


def recorder(path: Path) -> gercek_degerler.Recorder:
    names = argparse.Namespace(cikti=str(path), dron=sim_ortak.DRONE, insan=sim_ortak.PERSON)
    result = gercek_degerler.Recorder(names)
    result.on_camera(sahte.camera_info())
    return result


def rows(path: Path) -> list[list[str]]:
    with open(path, newline="") as file:
        return list(csv.reader(file))


def test_every_column_of_the_table_gets_a_value(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    record = recorder(tmp_path / "kayit.csv")
    record.on_route_state(sahte.text("takip_testi donus %12"))
    for k in range(5):
        record.on_poses(sahte.poses(1.0 + 0.02 * k, (13.0 + 0.03 * k, 0.0, 1.0)))
    record.close()
    header, *lines = rows(tmp_path / "kayit.csv")
    assert header == COLUMNS and len(COLUMNS) == 37
    assert len(lines) == 5
    for line in lines:
        assert len(line) == len(COLUMNS) and all(line)  # the person is in the picture and on a route: no empty cell
    line = dict(zip(COLUMNS, lines[-1], strict=True))
    assert (line["t"], line["route"], line["section"], line["progress"]) == ("1.080", "takip_testi", "donus", "12")
    assert (line["person_z"], line["person_speed"], line["visible"]) == ("0.000", "1.500", "1.000")
    for name, form in gercek_degerler.COLUMNS.items():
        if form:  # a number, with as many decimals as the table says (".3f": 3)
            assert len(line[name].split(".")[1]) == int(form[1]), name
    assert "5 satır yazıldı" in capsys.readouterr().out


def test_no_picture_leaves_its_columns_empty(tmp_path: Path) -> None:
    record = recorder(tmp_path / "kayit.csv")
    record.on_route_state(sahte.text("rota yok"))
    record.on_poses(sahte.poses(1.0, (-15.0, 0.0, 1.0)))  # behind the camera
    record.close()
    line = dict(zip(COLUMNS, rows(tmp_path / "kayit.csv")[1], strict=True))
    empty = ["center_u", "center_v", "box_u_min", "box_v_min", "box_u_max", "box_v_max", "route", "section", "progress"]
    assert [name for name, value in line.items() if not value] == empty
    assert line["visible"] == "0.000"


def test_going_to_where_a_section_begins_is_in_no_section(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """K10: the person runs to where the route or the section begins; that is on the route but not part of it, so
    the record puts it in no section and gives it no percent. Then the section begins as before."""
    record = recorder(tmp_path / "kayit.csv")
    record.on_route_state(sahte.text("takip_testi donus %45"))
    record.on_poses(sahte.poses(1.0, (13.0, 0.0, 1.0)))
    record.on_route_state(sahte.text("takip_testi slalom başına gidiyor"))
    record.on_poses(sahte.poses(2.0, (14.0, 0.0, 1.0)))
    record.on_route_state(sahte.text("takip_testi - başına gidiyor"))  # a route without sections
    record.on_poses(sahte.poses(3.0, (15.0, 0.0, 1.0)))
    record.on_route_state(sahte.text("takip_testi slalom %55"))
    record.on_poses(sahte.poses(4.0, (16.0, 0.0, 1.0)))
    record.on_route_state(sahte.text("takip_testi slalom başına koşuyor"))  # not a message of the plugin: no route
    record.on_poses(sahte.poses(5.0, (16.0, 0.0, 1.0)))
    record.close()
    lines = [dict(zip(COLUMNS, line, strict=True)) for line in rows(tmp_path / "kayit.csv")[1:]]
    assert [(line["route"], line["section"], line["progress"]) for line in lines] == [
        ("takip_testi", "donus", "45"),
        ("takip_testi", "", ""),
        ("takip_testi", "", ""),
        ("takip_testi", "slalom", "55"),
        ("", "", ""),
    ]
    screen = capsys.readouterr().out.splitlines()
    assert screen[1].endswith("   takip_testi slalom başına gidiyor")  # as the plugin tells it
    assert screen[3].endswith("   takip_testi slalom %55")


def test_a_comma_in_a_name_is_quoted(tmp_path: Path) -> None:
    """f1 0014: a route or a section with a comma in its name does not shift the columns."""
    record = recorder(tmp_path / "kayit.csv")
    record.on_route_state(sahte.text("rota,a bolum,b %40"))
    record.on_poses(sahte.poses(1.0, (13.0, 0.0, 1.0)))
    record.close()
    text = (tmp_path / "kayit.csv").read_text()
    assert text.splitlines()[1].endswith(',"rota,a","bolum,b",40')
    line = dict(zip(COLUMNS, rows(tmp_path / "kayit.csv")[1], strict=True))
    assert (line["route"], line["section"], line["progress"]) == ("rota,a", "bolum,b", "40")


def test_the_record_ends_when_the_simulation_starts_again(tmp_path: Path) -> None:
    """f1 0022: the time going back means a new run of the simulation; the record of the first one ends."""
    record = recorder(tmp_path / "kayit.csv")
    for t in (1.00, 1.02, 1.04, 1.04):  # the last one again: a paused simulation, the record goes on
        record.on_poses(sahte.poses(t, (13.0, 0.0, 1.0)))
    assert not record.restarted and record.lines == 3
    record.on_poses(sahte.poses(1.06, (13.0, 0.0, 1.0)))
    record.on_poses(sahte.poses(0.02, (13.0, 0.0, 1.0)))  # back to the start
    assert record.restarted
    for t in (0.04, 1.08, 2.0):
        record.on_poses(sahte.poses(t, (13.0, 0.0, 1.0)))
    record.close()
    assert [line[0] for line in rows(tmp_path / "kayit.csv")[1:]] == ["1.000", "1.020", "1.040", "1.060"]


def test_main_stops_by_itself_when_the_simulation_starts_again(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    def hip(t: float) -> tuple[float, float, float]:
        return (13.0, 0.0, 1.0)

    events = sahte.scenario(2.0, hip) + [(e[0] + 2.5, e[1], e[2]) for e in sahte.scenario(1.0, hip)]
    sim = SahteSim(monkeypatch, gercek_degerler, events)
    monkeypatch.setattr(sys, "argv", ["gercek_degerler.py", "--cikti", str(tmp_path / "kayit.csv")])
    assert gercek_degerler.main() is None
    assert not sim.interrupted  # it ended before the Ctrl+C at the end of the scenario
    out = capsys.readouterr().out
    assert "Simülasyon yeniden başladı; kayıt durdu." in out
    times = [float(line[0]) for line in rows(tmp_path / "kayit.csv")[1:]]
    assert times == sorted(times) and times[-1] == pytest.approx(2.0)
    assert f"{len(times)} satır yazıldı" in out


def test_a_file_that_is_there_already_is_kept(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    """f1 0024: --cikti never overwrites a file; the script says so and ends with 1, before Gazebo."""

    def no_gazebo() -> None:
        raise AssertionError("Gazebo's Node was made")

    old = tmp_path / "eski.csv"
    old.write_text("eski kayit\n")
    monkeypatch.setattr(gercek_degerler, "Node", no_gazebo)
    monkeypatch.setattr(sys, "argv", ["gercek_degerler.py", "--cikti", str(old)])
    assert gercek_degerler.main() == 1
    assert old.read_text() == "eski kayit\n"
    assert f"Bu dosya zaten var: {old}. Başka bir ad verin (--cikti)." in capsys.readouterr().out
