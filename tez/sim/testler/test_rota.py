"""sim_rota's own route files and its check (tez/sim/rota.py; m06 spec requirement 15): where a route is found (the
repository, ~/auto-follow-rotalar, a full path; the names of the repository first), what the check finds (with line
numbers), its JSON, and that sim_rota checks before it sends. The plugin reads the files by the same rules:
test_rota_dosyasi.py gives both the same lines. HOME is a temporary folder in every run of the command."""

import json
import re
import shutil
from pathlib import Path

import pytest
from test_komutlar import calls, command_of, gz, made_up_repo, run

import rota
import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent
PLUGIN = (SIM / "plugins" / "insan_hareket" / "InsanHareket.cpp").read_text()
HEADER = (SIM / "plugins" / "insan_hareket" / "RotaDosyasi.hpp").read_text()


def checked(tmp_path: Path, text: str, name: str = "deneme") -> rota.Checked:
    file = tmp_path / f"{name}.txt"
    file.write_text(text, encoding="utf-8")
    return rota.check(file, name, True)


def problems(found: list[rota.Problem]) -> list[tuple[int | None, str]]:
    return [(problem.line, problem.text) for problem in found]


# --- The same numbers as the plugin and the ground --------------------------------------------------------------------


def test_the_numbers_are_those_of_the_plugin_and_of_the_ground():
    assert float(re.search(r"const double kMaxSpeed = ([\d.]+);", PLUGIN).group(1)) == rota.MAX_SPEED
    assert float(re.search(r"const double kRouteDefaultTurn = ([\d.]+);", PLUGIN).group(1)) == rota.DEFAULT_TURN
    assert re.search(r'kOwnRouteFolder = "([^"]+)"', HEADER).group(1) == rota.OWN_FOLDER == "auto-follow-rotalar"
    assert re.search(r'kOldRouteFolder = "([^"]+)"', HEADER).group(1) == rota.OLD_FOLDER == "auto_follow_rotalar"
    ground = (SIM / "zemin_uret.py").read_text()

    def constant(name: str) -> str:
        return re.search(rf"^{name} = (.+?)  #", ground, re.MULTILINE).group(1)

    whole, size = float(constant("WHOLE")), float(constant("SIZE"))
    cx, cy = (float(v) for v in constant("CENTRE").strip("()").split(","))
    assert rota.GROUND == (-whole / 2, -whole / 2, whole / 2, whole / 2)
    assert rota.DETAILED == (cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2)
    assert rota.ROUTES == SIM / "models" / "insan" / "rotalar"


# --- The check ------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("route", sorted(rota.ROUTES.glob("*.txt")), ids=lambda p: p.stem)
def test_the_routes_of_the_repository_have_no_error_and_no_warning(route):
    found = rota.check(route, route.stem, False)
    assert found.errors == [] and found.warnings == []
    assert found.jobs and found.sections and found.length_m > 0


def test_the_summary_of_takip_testi_is_what_the_spec_says():
    """m06 spec requirement 6: the person walks takip_testi in ~2 min 43 s (163.4 s), 336 m. The check adds the
    straight lines between the points (the person rounds the corners: a shorter way) and the expected time of the
    plugin's percent (way / speed, no speeding up or slowing down)."""
    found = rota.check(rota.ROUTES / "takip_testi.txt", "takip_testi", False)
    assert 336 < found.length_m < 400
    assert abs(found.duration_s - 163.4) < 5
    assert [entry["name"] for entry in found.sections] == [
        "yerinde",
        "duz",
        "dur_kalk",
        "donus",
        "slalom",
        "daire",
        "geri",
    ]


def test_every_line_that_cannot_be_read_is_told_with_its_number(tmp_path):
    found = checked(tmp_path, "bolum a\ngit 1 2 1.6\ngit 1 2\n# not\nzipla 3\ndon 90 0\nbekle 1\n")
    assert not found.ok
    assert problems(found.errors) == [
        (3, "okunamadı: git 1 2 (beklenen: git <x> <y> <hız>: üç sayı, hız 0'dan büyük [m/s])"),
        (5, 'okunamadı: zipla 3 (beklenen: bilinmeyen komut "zipla": git, don, bekle ya da bolum)'),
        (6, "okunamadı: don 90 0 (beklenen: don <derece> [<derece/sn>]: bir ya da iki sayı, hız 0'dan büyük)"),
    ]


def test_an_invisible_character_is_named_and_marked_in_the_line_shown():
    """A carriage return in a line moved the terminal's cursor over the error itself (rf, 29.11): it is shown as
    <U+000D>, as is any character the readers refuse (the plugin's text is the same, test_rota_dosyasi.py)."""
    errors = rota.read("git 13 0 1.5\rgit 20 0 1.5\n")[2]
    assert [(e.line, e.text) for e in errors] == [
        (1, "okunamadı: git 13 0 1.5<U+000D>git 20 0 1.5 (görünmez karakter U+000D, satır başı CR: yerine boşluk ya "
            "da sekme yaz)")
    ]  # fmt: skip


def test_points_outside_the_ground_and_outside_the_detailed_ground(tmp_path):
    found = checked(tmp_path, "git 13 0 1.6\ngit 95 0 1.6\ngit 300 0 1.6\n")
    assert problems(found.errors) == [(3, "nokta (300, 0) zeminin dışında (x ve y -250…250 m): insan boşlukta yürür")]
    assert problems(found.warnings) == [
        (2, "nokta (95, 0) ayrıntılı zeminin dışında (x -30…90, y -42…78 m): orada yol yok, zemin kaba")
    ]


def test_what_the_plugin_takes_but_is_most_likely_a_mistake(tmp_path):
    text = "bekle 1\nbolum a\ngit 1 1 7\nbolum b\nbolum a\ngit 2 2 1\nbolum c\n"
    found = checked(tmp_path, text)
    assert found.ok
    assert problems(found.warnings) == [
        (1, "rota bir git satırıyla başlamıyor: insan nerede duruyorsa oradan yürür, her denemede aynı yol olmaz"),
        (3, "hız 7 m/s: eklenti 6 m/s'ye kısar"),
        (4, '"b" bölümünde iş yok: oradan başlatılınca insan hiçbir şey yapmaz'),
        (5, '"a" adlı 2 bölüm var: rota bu bölümden başlatılınca sonuncusundan başlar'),
        (7, '"c" bölümünde iş yok: oradan başlatılınca insan hiçbir şey yapmaz'),
    ]


def test_a_file_without_jobs_and_a_file_that_is_not_utf8(tmp_path):
    assert problems(checked(tmp_path, "# not\nbolum a\n").errors) == [
        (None, "rotada hiç iş yok (git, don ya da bekle satırı)")
    ]
    file = tmp_path / "latin.txt"
    file.write_bytes("git 1 1 1  # köpek\n".encode("latin-1"))
    found = rota.check(file, "latin", True)
    assert found.ok and "UTF-8 değil" in found.warnings[0].text


def test_the_length_and_the_expected_time(tmp_path):
    found = checked(tmp_path, "git 0 0 1\ngit 3 4 2\ndon 90 45\nbekle 1.5\ngit 3 0 8\n")
    assert found.length_m == pytest.approx(9.0)
    assert found.duration_s == pytest.approx(5 / 2 + 2 + 1.5 + 4 / 6)  # 8 m/s is walked at 6


# --- Finding the file -------------------------------------------------------------------------------------------------


@pytest.fixture
def home(tmp_path: Path) -> Path:
    own = tmp_path / "home" / rota.OWN_FOLDER
    own.mkdir(parents=True)
    (own / "benim.txt").write_text("bolum ilk\ngit 13 0 1.6\ngit 20 0 1.6\n")
    (own / "takip_testi.txt").write_text("bolum x\ngit 13 0 1.6\n")  # the name of a route of the repository
    return tmp_path / "home"


def test_by_name_the_repository_comes_first_then_the_own_folder(home):
    assert rota.locate("takip_testi", home) == (rota.ROUTES / "takip_testi.txt", "takip_testi", False)
    assert rota.locate("benim", home) == (home / rota.OWN_FOLDER / "benim.txt", "benim", True)
    with pytest.raises(rota.RouteError, match='"yok" adında bir rota yok.'):
        rota.locate("yok", home)


def test_a_route_in_the_folder_of_before_is_found_after_the_new_one(home):
    before = home / rota.OLD_FOLDER
    before.mkdir()
    (before / "eski.txt").write_text("git 13 0 1.6\n")
    (before / "benim.txt").write_text("git 99 0 1.6\n")
    assert rota.locate("eski", home) == (before / "eski.txt", "eski", True)
    assert rota.locate("benim", home)[0] == home / rota.OWN_FOLDER / "benim.txt"
    text = "\n".join(rota.listing(home))
    assert text.count("  benim:") == 1 and "  eski:" in text


def test_a_path_is_that_file_but_not_one_with_the_name_of_a_route_of_the_repository(home, tmp_path):
    other = tmp_path / "x" / "kosu.txt"
    other.parent.mkdir()
    other.write_text("git 1 1 1\n")
    assert rota.locate(str(other), home) == (other, "kosu", True)
    assert rota.locate(str(rota.ROUTES / "model_testi.txt"), home)[2] is False
    with pytest.raises(rota.RouteError, match=r"^depoda \[takip_testi\] adlı bir rota var; kendi dosyanın adını"):
        rota.locate(str(home / rota.OWN_FOLDER / "takip_testi.txt"), home)
    with pytest.raises(rota.RouteError, match="yok$"):
        rota.locate(str(tmp_path / "yok.txt"), home)
    for bad in (str(tmp_path / "a b.txt"), 'a"b', "a\\b"):
        with pytest.raises(rota.RouteError, match="boşluk, tırnak ya da ters bölü olmasın"):
            rota.locate(bad, home)


def test_an_own_file_whose_full_path_has_a_space_is_refused(home, tmp_path, monkeypatch):
    """r2's D2 (c4): an own file goes to the plugin by its full path, which the plugin splits at a space. Given by a
    relative path from a folder with a space ("Yeni Klasör", Nautilus's name of a new folder), the check passed and
    the plugin looked for another file. The full path is checked too; so is the own folder of a home with a space."""
    folder = tmp_path / "Yeni Klasör"
    folder.mkdir()
    (folder / "x.txt").write_text("git 13 0 1.6\n")
    monkeypatch.chdir(folder)
    with pytest.raises(rota.RouteError, match=r"tam yolunda .*Yeni Klasör/x.txt.* ~/auto-follow-rotalar/ altına"):
        rota.locate("./x.txt", home)
    assert rota.main(["--denetle", "./x.txt"]) == 1
    spaced = tmp_path / "ev 2"
    (spaced / rota.OWN_FOLDER).mkdir(parents=True)
    (spaced / rota.OWN_FOLDER / "benim.txt").write_text("git 13 0 1.6\n")
    with pytest.raises(rota.RouteError, match="tam yolunda"):
        rota.locate("benim", spaced)


# --- The command ----------------------------------------------------------------------------------------------------


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = made_up_repo(tmp_path / "repo", "sim_rota")
    for script in ("rota.py", "sim_ortak.py"):
        shutil.copy2(SIM / script, repo / "tez" / "sim" / script)
    routes = repo / "tez" / "sim" / "models" / "insan" / "rotalar"
    routes.mkdir(parents=True)
    (routes / "kare.txt").write_text("bolum ilk\ngit 13 0 1.6\ngit 20 0 1.6\n")
    return repo


def sim_rota(repo: Path, home: Path, tmp_path: Path, *args: str):
    gz(tmp_path / "bin", tmp_path / "gz.log", ["/clock", "/model/insan/rota"])
    return run(command_of(repo, "sim_rota"), *args, home=home, stubs=tmp_path / "bin")


def test_an_own_route_is_sent_by_its_full_path(repo, home, tmp_path):
    result = sim_rota(repo, home, tmp_path, "benim", "ilk")
    assert result.returncode == 0, result.stdout
    own = home / rota.OWN_FOLDER / "benim.txt"
    assert calls(tmp_path / "gz.log")[-1] == f'data: "{own} ilk"'
    assert result.stdout.startswith("Gönderildi: benim (ilk bölümünden).")
    # by its path, ~ as the user types it
    result = sim_rota(repo, home, tmp_path, str(own))
    assert result.returncode == 0 and calls(tmp_path / "gz.log")[-1] == f'data: "{own}"'


def test_a_route_of_the_repository_is_sent_by_its_name_and_an_own_one_of_its_name_is_refused(repo, home, tmp_path):
    (home / rota.OWN_FOLDER / "kare.txt").write_text("git 1 1 1\n")
    result = sim_rota(repo, home, tmp_path, "kare")
    assert calls(tmp_path / "gz.log")[-1] == 'data: "kare"'  # the repository's
    (tmp_path / "gz.log").unlink()
    result = sim_rota(repo, home, tmp_path, str(home / rota.OWN_FOLDER / "kare.txt"))
    assert result.returncode == 1 and result.stdout.startswith("HATA: depoda [kare] adlı bir rota var")
    assert calls(tmp_path / "gz.log") == []


def test_a_route_with_an_error_is_not_sent_and_warnings_are_told_after_sending(repo, home, tmp_path):
    (home / rota.OWN_FOLDER / "bozuk.txt").write_text("git 13 0 1.6\ngit 1 2\n")
    result = sim_rota(repo, home, tmp_path, "bozuk")
    assert result.returncode == 1
    assert result.stdout.splitlines()[:2] == [
        "HATA: bozuk rotası yürütülemez (~/auto-follow-rotalar/bozuk.txt):",
        "  HATA satır 2: okunamadı: git 1 2 (beklenen: git <x> <y> <hız>: üç sayı, hız 0'dan büyük [m/s])",
    ]
    assert calls(tmp_path / "gz.log") == []
    (home / rota.OWN_FOLDER / "uzak.txt").write_text("git 13 0 1.6\ngit 95 0 1.6\n")
    result = sim_rota(repo, home, tmp_path, "uzak")
    assert result.returncode == 0
    assert result.stdout.splitlines()[1:] == [
        "1 uyarı (rota yine de gönderildi):",
        "  uyarı satır 2: nokta (95, 0) ayrıntılı zeminin dışında (x -30…90, y -42…78 m): orada yol yok, zemin kaba",
    ]


def test_the_check_needs_no_simulation_and_says_it_by_line(repo, home, tmp_path):
    (home / rota.OWN_FOLDER / "bozuk.txt").write_text("bolum a\ngit 13 0 1.6\nbekle -1\n")
    result = run(command_of(repo, "sim_rota"), "--denetle", "bozuk", home=home, stubs=tmp_path / "nothing")
    assert result.returncode == 1
    assert result.stdout.splitlines() == [
        "Rota denetimi: bozuk (~/auto-follow-rotalar/bozuk.txt; kendi dosyan)",
        "  HATA satır 3: okunamadı: bekle -1 (beklenen: bekle <saniye>: bir sayı, 0 ya da büyük)",
        "Özet: 1 HATA, 0 uyarı",
    ]
    result = run(command_of(repo, "sim_rota"), "--denetle", "benim", home=home, stubs=tmp_path / "nothing")
    assert result.returncode == 0
    assert (
        "  ✓ 2 iş, 1 bölüm (ilk); noktalar arası 7 m; beklenen süre 0 dk 4 sn (eklentinin yüzde hesabı" in result.stdout
    )
    result = run(command_of(repo, "sim_rota"), "--denetle", "yok", home=home, stubs=tmp_path / "nothing")
    assert result.returncode == 1 and result.stdout == 'HATA: "yok" adında bir rota yok.\n'


def test_the_json_of_the_check(repo, home, tmp_path):
    result = run(command_of(repo, "sim_rota"), "--denetle", "benim", "--json", home=home, stubs=tmp_path / "x")
    report = json.loads(result.stdout)
    assert report["surum"] == 1 and report["ok"] is True and report["own"] is True and report["route"] == "benim"
    assert report["file"] == str(home / rota.OWN_FOLDER / "benim.txt")
    assert report["errors"] == [] and report["warnings"] == []
    assert report["sections"] == [{"name": "ilk", "line": 1}]
    assert report["jobs"][0] == {"line": 2, "text": "git 13 0 1.6", "job": "git", "section": "ilk", "x": 13.0,
                                 "y": 0.0, "speed": 1.6}  # fmt: skip
    assert (report["length_m"], report["duration_s"]) == (7.0, 4.4)
    result = run(command_of(repo, "sim_rota"), "--denetle", "yok", "--json", home=home, stubs=tmp_path / "x")
    assert result.returncode == 1 and json.loads(result.stdout)["errors"][0]["line"] is None


def test_the_help_lists_the_own_routes_too(repo, home, tmp_path):
    (home / rota.OWN_FOLDER / "kare.txt").write_text("git 1 1 1\n")  # the name of a route of this repository
    result = run(command_of(repo, "sim_rota"), "--help", home=home, stubs=tmp_path / "x")
    assert result.stdout.endswith(
        "Rotalar ve bölümleri:\n  kare: ilk\nKendi rotaların (~/auto-follow-rotalar):\n  benim: ilk\n"
        "  kare: (depodaki bir rotanın adı: kullanılmaz, adını değiştir)\n  takip_testi: x\n"
    )
    assert "~/auto-follow-rotalar/<ad>.txt" in result.stdout


def test_the_listing_reads_a_file_as_the_check_and_the_plugin_do(home):
    """A file whose lines end in a carriage return alone is one line that cannot be read, for the check and for the
    plugin (r2's D1): the list of --help says so too, not the sections a text reading with universal line ends sees
    in it (Adım 56m)."""
    (home / rota.OWN_FOLDER / "cr.txt").write_bytes(b"bolum a\rgit 13 0 1.6\r")
    assert not rota.check(home / rota.OWN_FOLDER / "cr.txt", "cr", True).ok
    assert "  cr: (okunamıyor: satır 1; sim_rota --denetle cr)" in rota.listing(home)


def test_the_catalogue_names_what_the_box_rota_tells():
    """bloklar/rota.yaml: the options the plugin tells in its message (a route of the repository, dosya, klavye;
    yok for nothing) and where the own files are."""
    import yaml

    card = yaml.safe_load((SIM / "bloklar" / "rota.yaml").read_text(encoding="utf-8"))
    options = {option["option"]: option for option in card["options"]}
    assert set(options) == {path.stem for path in rota.ROUTES.glob("*.txt")} | {"dosya", "klavye"}
    assert (
        f"~/{rota.OWN_FOLDER}/<ad>.txt" in options["dosya"]["code"] and "sim_rota --denetle" in options["dosya"]["code"]
    )
    source = (SIM / "plugins" / "insan_hareket" / "InsanHareket.cpp").read_text()
    told = set(re.findall(r'status\.option = "(\w+)";', source)) | set(re.findall(r'\? "(\w+)" : _route_name', source))
    assert told == {"dosya", "klavye"}
    assert 'std::string option{"yok"};' in HEADER
    assert "/auto_follow/sim_durum" in card["output"]["text"]
