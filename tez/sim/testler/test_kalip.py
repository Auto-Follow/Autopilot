"""sim_kalip (tez/sim/kalip.py): every shape is a route file without an error or a warning at its smallest, its own and
its largest size, closes where it says it does, and is started as sim_rota starts an own route."""

import json
import math
from pathlib import Path

import pytest
from test_komutlar import calls, gz

import kalip
import rota

WHOLE_NUMBERS = [(name, size) for name, s in kalip.SHAPES.items() for size in (s.least, s.default, s.most)]


@pytest.fixture
def home(tmp_path: Path, monkeypatch) -> Path:
    folder = tmp_path / "ev"
    folder.mkdir()
    monkeypatch.setenv("HOME", str(folder))
    return folder


def walked(name: str, size: int, home: Path) -> rota.Checked:
    return rota.check(kalip.write(name, size, home), name, True)


@pytest.mark.parametrize(("name", "size"), WHOLE_NUMBERS)
def test_every_shape_is_a_route_without_a_warning(name, size, home):
    checked = walked(name, size, home)
    assert checked.errors == [] and checked.warnings == []
    assert checked.jobs[0].job == "git" and (checked.jobs[0].x, checked.jobs[0].y) == kalip.START
    assert checked.sections[0]["name"] == "baslangic" and len(checked.sections) >= 2


@pytest.mark.parametrize(
    "name", ["ileri_geri", "kare", "dikdortgen", "ucgen", "daire", "elips", "sekiz", "zikzak", "kivrimli"]
)
def test_the_closed_shapes_end_where_they_begin(name, home):
    last = [job for job in walked(name, kalip.SHAPES[name].default, home).jobs if job.job == "git"][-1]
    assert (last.x, last.y) == kalip.START


def test_the_sizes_are_the_shapes_own(home):
    assert walked("kare", 15, home).length_m == pytest.approx(60)
    assert walked("ucgen", 20, home).length_m == pytest.approx(60, abs=0.01)
    assert walked("daire", 16, home).length_m == pytest.approx(2 * math.pi * 16, rel=0.01)  # two turns
    assert walked("sekiz", 24, home).length_m == pytest.approx(2 * math.pi * 12, rel=0.01)  # two loops of 12 m
    points = [(job.x, job.y) for job in walked("elips", 24, home).jobs if job.job == "git"]
    assert max(x for x, _ in points) - min(x for x, _ in points) == pytest.approx(24, abs=0.1)
    assert max(y for _, y in points) - min(y for _, y in points) == pytest.approx(12, abs=0.1)


def turned(jobs: list[rota.Job]) -> float:
    """[deg] how much the walked direction turns along these jobs; + to the left."""
    points = [(job.x, job.y) for job in jobs]
    headings = [math.atan2(b[1] - a[1], b[0] - a[0]) for a, b in zip(points, points[1:], strict=False)]
    return sum(math.degrees(math.remainder(b - a, 2 * math.pi)) for a, b in zip(headings, headings[1:], strict=False))


def test_left_is_left(home):
    jobs = [job for job in walked("daire", 16, home).jobs if job.job == "git"]
    assert turned([job for job in jobs if job.section == "sola_tur"]) > 300
    assert turned([job for job in jobs if job.section == "saga_tur"]) < -300
    eight = [job for job in walked("sekiz", 24, home).jobs if job.job == "git"]
    assert turned([job for job in eight if job.section == "ilk_yarim"]) < -120
    assert turned([job for job in eight if job.section == "ikinci_halka"]) > 300


def test_no_curve_has_a_corner(home):
    for name in ("daire", "elips", "sekiz", "sarmal"):
        jobs = [job for job in walked(name, kalip.SHAPES[name].default, home).jobs if job.job == "git"]
        for section in {job.section for job in jobs} - {"baslangic"}:
            part = [job for job in jobs if job.section == section]
            for a, b, c in zip(part, part[1:], part[2:], strict=False):
                assert abs(turned([a, b, c])) < 60, (name, section, b.line)


def test_one_shape_and_size_is_always_the_same_file(home):
    first = kalip.write("sarmal", 24, home)
    text = first.read_text(encoding="utf-8")
    assert first == home / rota.OWN_FOLDER / "kalip_sarmal_24.txt"
    assert kalip.write("sarmal", 24, home).read_text(encoding="utf-8") == text


@pytest.mark.parametrize("word", ["4", "61", "15,5", "-15", "on", "", "¹5"])
def test_a_size_outside_the_limits_is_refused(word, home, capsys):
    assert kalip.main(["kare", word]) == 1
    assert f'HATA: boyut "{word}" olmaz: kare için 5 ile 60 m arası tam sayı' in capsys.readouterr().out
    assert not (home / rota.OWN_FOLDER).exists()


def test_an_unknown_shape_tells_the_shapes(home, capsys):
    assert kalip.main(["yildiz"]) == 1
    told = capsys.readouterr().out
    assert 'HATA: "yildiz" adında bir kalıp yok.' in told and "kare" in told and "yerinde_don" in told


def test_what_the_interface_reads(home, capsys):
    assert kalip.main(["--json"]) == 0
    shapes = json.loads(capsys.readouterr().out)["kaliplar"]
    assert [s["ad"] for s in shapes] == list(kalip.SHAPES)
    assert shapes[1] == {"ad": "kare", "aciklama": "karenin çevresinde yürür", "boyut": "kenar", "birim": "m",
                         "varsayilan": 15, "en_az": 5, "en_cok": 60}  # fmt: skip
    assert kalip.main(["kare", "20", "--json"]) == 0
    told = json.loads(capsys.readouterr().out)
    assert told["ok"] is True and told["file"] == str(home / rota.OWN_FOLDER / "kalip_kare_20.txt")
    assert told["duration_s"] == pytest.approx(59.1, abs=0.1)
    assert kalip.main(["kare", "99", "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["ok"] is False


def test_it_is_sent_by_its_full_path(home, tmp_path, monkeypatch, capsys):
    stubs = tmp_path / "bin"
    stubs.mkdir()
    gz(stubs, tmp_path / "gz.log", [rota.TOPIC])
    monkeypatch.setenv("PATH", f"{stubs}:/usr/bin:/bin")
    monkeypatch.setattr(rota, "send_route", lambda data, topics, say: sent.append(data) is None)
    sent: list[str] = []
    assert kalip.main(["daire", "10"]) == 0
    assert sent == [str(home / rota.OWN_FOLDER / "kalip_daire_10.txt")]
    told = capsys.readouterr().out
    assert told.startswith("Yazıldı: ~/auto-follow-rotalar/kalip_daire_10.txt\nGönderildi: kalip_daire_10.")
    assert calls(tmp_path / "gz.log") == []


def test_without_a_simulation_the_file_is_written_and_the_reason_told(home, tmp_path, monkeypatch, capsys):
    stubs = tmp_path / "bin"
    stubs.mkdir()
    gz(stubs, tmp_path / "gz.log", [])
    monkeypatch.setenv("PATH", f"{stubs}:/usr/bin:/bin")
    assert kalip.main(["kare"]) == 1
    told = capsys.readouterr().out
    assert "Yazıldı: ~/auto-follow-rotalar/kalip_kare_15.txt" in told and "HATA" in told
    assert (home / rota.OWN_FOLDER / "kalip_kare_15.txt").is_file()
