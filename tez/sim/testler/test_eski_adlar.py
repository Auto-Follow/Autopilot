"""The commands, options and variables renamed on 23.12.2026 (m06 spec "Adlandırma düzeni", criterion 3): what the
team or the interface uses goes on working by its old name until the tag after the next one, and says the new name;
the old name is not in --help. An old name nothing used is gone."""

import argparse
import os
import subprocess
import sys
from pathlib import Path

import pytest

import sim_ortak
from sim_ortak import add_px4_gone_argument, add_renamed_option

SIM = Path(__file__).resolve().parents[1]
# script, its command, old option, new option, a value
STILL_READ = [
    ("konum_paylas.py", "--tohum", "--seed", "7"),
    ("konum_paylas.py", "--dolasma", "--hata-suresi", "60"),
    ("konum_paylas.py", "--px4-gidince-dur", "--px4-yoksa-dur", "10"),
    ("yon_paylas.py", "--her", "--kare-araligi", "3"),
    ("gercek_degerler.py", "--cikti", "--cikti-dosyasi", "x.csv"),
    ("karsilastir.py", "--cikti", "--cikti-klasoru", "x"),
]
GONE = [
    ("ozet.py", "--kurt-betigi", "--takip-analizi"),
    ("kamera_kaydi.py", "--kapi", "--port"),
    ("kayit.py", "--video-kapisi", "--video-portu"),
    ("px4_kopru.py", "--istek-kapisi", "--istek-portu"),
]


def helped(script: str) -> str:
    """What <script> --help says, on wide lines."""
    done = subprocess.run(
        [sys.executable, SIM / script, "--help"], env=os.environ | {"COLUMNS": "300"}, capture_output=True, text=True
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


@pytest.mark.parametrize("script", sorted({row[0] for row in [*STILL_READ, *GONE]}))
def test_help_has_the_new_names_only(script):
    words = set(helped(script).replace(",", " ").replace("]", " ").replace("[", " ").replace(")", " ").split())
    for name, old, new, *_ in [*STILL_READ, *GONE]:
        if name == script:
            assert new in words and old not in words, (old, new)


@pytest.mark.parametrize("script, old, new, value", STILL_READ)
def test_every_old_option_of_a_script_is_declared(script, old, new, value):
    assert f'"{old}"' in (SIM / script).read_text() or f'"{old}"' in (SIM / "sim_ortak.py").read_text()


def test_an_old_option_gives_the_same_value_and_says_the_new_name(capsys):
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=4)
    add_renamed_option(parser, "--tohum", "--seed")
    assert parser.parse_args([]).seed == 4 and parser.parse_args(["--seed", "5"]).seed == 5
    assert capsys.readouterr().err == ""
    assert vars(parser.parse_args(["--tohum", "7"])) == {"seed": 7}
    assert capsys.readouterr().err == "Not: --tohum seçeneğinin yeni adı --seed; eskisi bir süre daha çalışır.\n"
    with pytest.raises(SystemExit):
        parser.parse_args(["--tohum", "x"])
    assert "--tohum" not in parser.format_help()


@pytest.mark.parametrize("name", ["AUTO_FOLLOW_PX4_YOKSA_DUR", "SIM_PX4_GIDINCE_DUR"])
def test_an_interface_of_before_still_stops_its_helpers(name, monkeypatch):
    for variable in ("AUTO_FOLLOW_PX4_YOKSA_DUR", "SIM_PX4_GIDINCE_DUR"):
        monkeypatch.delenv(variable, raising=False)
    monkeypatch.setenv(name, "10")
    parser = argparse.ArgumentParser()
    add_px4_gone_argument(parser)
    assert parser.parse_args([]).px4_yoksa_dur == 10.0
    assert sim_ortak.PX4_GONE_VARIABLE == "AUTO_FOLLOW_PX4_YOKSA_DUR"


@pytest.mark.parametrize("old, new", [("ozet", "sim_ozet"), ("karsilastir", "sim_karsilastir")])
def test_an_old_command_runs_the_new_one_and_says_so(old, new, tmp_path):
    """Through a link in another folder, as kur.sh makes them in ~/.local/bin."""
    (tmp_path / old).symlink_to(SIM / "komutlar" / old)
    done = subprocess.run([tmp_path / old, "--help"], capture_output=True, text=True, cwd=tmp_path)
    assert done.returncode == 0, done.stderr
    assert f"Not: {old} komutunun yeni adı {new}; eskisi bir süre daha çalışır." in done.stderr
    assert f"usage: {new}" in done.stdout and old + ".py" not in done.stdout
