"""The set-up check (sim_kur --denetle = kur.sh --denetle, tez/sim/kurulum_denetimi.py; m06 spec requirement 15).

It runs as a program against a made-up repository (a git repository with its own world, model, airframe, plugin and
short commands, a PX4 build that is a few files) and a made-up HOME (~/.local/bin, .venv-tez whose Python is a small
script that tells the versions, ~/.gz/sim/log). Nothing of the real repository or of the real HOME is looked at or
changed, and every test also checks that the check itself changed nothing.
"""

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

import sim_ortak

SIM = Path(sim_ortak.__file__).resolve().parent
REPO = SIM.parents[1]
COMMANDS = sorted(path.name for path in (SIM / "komutlar").iterdir())
GIT_ENV = {
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@t",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@t",
    "PATH": "/usr/bin:/bin",
}
# What the made-up .venv-tez has: the pins of tez/env (both files) and the two apt packages, all as pinned.
PINNED = {}
for _file in ("analiz-requirements.txt", "requirements-lock.txt"):
    for _line in (REPO / "tez" / "env" / _file).read_text().splitlines():
        if "==" in _line and not _line.startswith("#"):
            _name, _version = _line.split("==")
            PINNED[_name.strip()] = _version.strip()
PINNED |= {"PyYAML": "6.0.1", "PyGObject": "3.48.2"}


def git(*args: str, cwd: Path) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, env={**GIT_ENV, "HOME": str(cwd)}, check=True, capture_output=True, text=True
    ).stdout.strip()


def made_up_repo(root: Path) -> Path:
    """A repository as kur.sh leaves it after a good run: its own things in tez/sim, the links into PX4 (pointing
    here), a PX4 build with the make target of the world and the built plugin, newer than its source."""
    sim = root / "tez" / "sim"
    for folder in ("worlds", "models/insan", "airframes", "plugins/insan_hareket", "komutlar", "testler"):
        (sim / folder).mkdir(parents=True)
    shutil.copy2(SIM / "kurulum_denetimi.py", sim / "kurulum_denetimi.py")
    shutil.copy2(SIM / "kur.sh", sim / "kur.sh")
    (root / "tez" / "env").mkdir(parents=True)
    for name in ("analiz-requirements.txt", "requirements-lock.txt"):
        shutil.copy2(REPO / "tez" / "env" / name, root / "tez" / "env" / name)
    (sim / "worlds" / "duz_alan.sdf").write_text("<sdf/>\n")
    (sim / "models" / "insan" / "model.config").write_text("<model/>\n")
    (sim / "airframes" / "22001_gz_x500_kamera_35").write_text("airframe\n")
    (sim / "airframes" / "22001_gz_x500_kamera_35.post").write_text("mavlink start\n")
    (sim / "plugins" / "insan_hareket" / "InsanHareket.cpp").write_text("// source\n")
    for name in COMMANDS:
        shutil.copy2(SIM / "komutlar" / name, sim / "komutlar" / name)
    build = root / "build" / "px4_sitl_default"
    (build / "bin").mkdir(parents=True)
    (build / "CMakeCache.txt").write_text("")
    (build / "bin" / "px4").write_text("")
    (build / "build.ninja").write_text("build gz_x500_kamera_35_duz_alan: phony\nbuild gz_x500: phony\n")
    lib = root / "build" / "tez_sim_plugins" / "insan_hareket" / "libInsanHareket.so"
    lib.parent.mkdir(parents=True)
    lib.write_text("lib\n")
    old = time.time() - 3600
    os.utime(sim / "plugins" / "insan_hareket" / "InsanHareket.cpp", (old, old))  # the source is older than the build
    airframe = sim / "airframes" / "22001_gz_x500_kamera_35"
    romfs = "ROMFS/px4fmu_common/init.d-posix/airframes"
    built = "build/px4_sitl_default/etc/init.d-posix/airframes"
    links = {
        "Tools/simulation/gz/worlds/duz_alan.sdf": sim / "worlds" / "duz_alan.sdf",
        "Tools/simulation/gz/models/insan": sim / "models" / "insan",
        f"{romfs}/22001_gz_x500_kamera_35": airframe,
        f"{built}/22001_gz_x500_kamera_35": airframe,
        f"{built}/22001_gz_x500_kamera_35.post": airframe.with_name("22001_gz_x500_kamera_35.post"),
        "build/px4_sitl_default/src/modules/simulation/gz_plugins/libInsanHareket.so": lib,
    }
    for at, to in links.items():
        (root / at).parent.mkdir(parents=True, exist_ok=True)
        (root / at).symlink_to(to)
    (root / ".gitignore").write_text("build/\nTools/\nROMFS/\n")
    git("init", "-q", "-b", "main", cwd=root)
    git("add", "tez", ".gitignore", cwd=root)
    git("commit", "-q", "-m", "repo", cwd=root)
    return root


def made_up_home(home: Path, repo: Path, versions: dict[str, str | None] | None = None) -> Path:
    """A HOME with the short commands of repo in ~/.local/bin and a .venv-tez whose Python tells these versions
    (the pinned ones if none are given)."""
    bin_folder = home / ".local" / "bin"
    bin_folder.mkdir(parents=True)
    for name in COMMANDS:
        (bin_folder / name).symlink_to(repo / "tez" / "sim" / "komutlar" / name)
    python = home / "Desktop" / "Projects" / "Auto-Follow" / ".venv-tez" / "bin" / "python"
    python.parent.mkdir(parents=True)
    python.write_text(f"#!/bin/sh\necho '{json.dumps(PINNED if versions is None else versions)}'\n")
    python.chmod(0o755)
    return home


def snapshot(*folders: Path) -> dict[str, tuple]:
    """Every entry under the folders: what a link shows, or the size and time of a file; to see that nothing
    changed."""
    seen = {}
    for folder in folders:
        for path in [folder, *folder.rglob("*")]:
            if path.is_symlink():
                seen[str(path)] = ("link", os.readlink(path))
            elif path.is_file():
                info = path.stat()
                seen[str(path)] = ("file", info.st_size, info.st_mtime_ns)
            else:
                seen[str(path)] = ("folder",)
    return seen


def check(repo: Path, home: Path, *args: str, path: str | None = None) -> subprocess.CompletedProcess[str]:
    """Runs the check of repo (through kur.sh --denetle, as sim_kur --denetle does) with this HOME; ~/.local/bin of
    it on the PATH unless path is given."""
    assert home.resolve() != Path.home().resolve() and Path.home().resolve() not in home.resolve().parents
    before = snapshot(repo, home)
    result = subprocess.run(
        ["bash", str(repo / "tez" / "sim" / "kur.sh"), "--denetle", *args],
        env={"HOME": str(home), "PATH": path or f"{home}/.local/bin:/usr/bin:/bin"},
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )
    assert snapshot(repo, home) == before, "the check changed something"
    return result


def as_json(repo: Path, home: Path, **kwargs: str) -> dict:
    result = check(repo, home, "--json", **kwargs)
    assert result.stderr == ""
    return json.loads(result.stdout)


def by_name(report: dict) -> dict[str, dict]:
    return {entry["name"]: entry for entry in report["checks"]}


@pytest.fixture
def setup(tmp_path: Path) -> tuple[Path, Path]:
    repo = made_up_repo(tmp_path / "repo")
    return repo, made_up_home(tmp_path / "home", repo)


def test_a_good_set_up_is_all_ok(setup):
    repo, home = setup
    result = check(repo, home)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.startswith(f"Kurulum denetimi: {repo} (dal main, ")
    assert "  HATA " not in result.stdout
    report = as_json(repo, home)
    assert report["surum"] == 1
    assert report["repo"]["path"] == str(repo) and report["repo"]["worktree"] is False
    assert report["repo"]["main"] == str(repo) and report["repo"]["branch"] == "main"
    # the free space is that of the disk the tests run on: not part of a made-up set-up
    assert {entry["status"] for entry in report["checks"] if entry["name"] != "disk"} == {"ok"}
    assert report["counts"]["error"] == 0
    assert {entry["group"] for entry in report["checks"]} == {
        "px4",
        "baglar",
        "eklentiler",
        "kisa_komutlar",
        "python",
        "gazebo_kaydi",
    }
    for entry in report["checks"]:
        assert set(entry) == {"group", "name", "status", "text", "fix", "details"}


def test_without_a_px4_build_it_says_how_to_build(setup):
    repo, home = setup
    shutil.rmtree(repo / "build" / "px4_sitl_default")
    result = check(repo, home)
    assert result.returncode == 1
    assert "HATA PX4 derlenmemiş" in result.stdout
    assert "make px4_sitl" in result.stdout
    entry = by_name(as_json(repo, home))["px4_derlemesi"]
    assert entry["status"] == "error" and "make px4_sitl" in entry["fix"]


def test_a_missing_make_target_is_a_warning(setup):
    repo, home = setup
    (repo / "build" / "px4_sitl_default" / "build.ninja").write_text("build gz_x500: phony\n")
    result = check(repo, home)
    assert result.returncode == 0
    entry = by_name(as_json(repo, home))["make_hedefleri"]
    assert entry["status"] == "warning"
    assert "gz_x500_kamera_35_duz_alan" in entry["text"]
    assert entry["fix"][-1] == "sim_kur"  # the short command of this repository


def test_a_link_into_another_repository_is_an_error_with_its_place(setup, tmp_path):
    repo, home = setup
    other = tmp_path / "other" / "tez" / "sim" / "models" / "insan"
    other.mkdir(parents=True)
    link = repo / "Tools" / "simulation" / "gz" / "models" / "insan"
    link.unlink()
    link.symlink_to(other)
    result = check(repo, home)
    assert result.returncode == 1
    assert f"HATA model insan: başka bir yeri gösteriyor ({other})" in result.stdout
    entry = by_name(as_json(repo, home))["model insan"]
    assert entry["status"] == "error" and entry["details"]["shows"] == str(other)


@pytest.mark.parametrize("state", ["missing", "broken", "real"])
def test_every_way_a_link_can_be_wrong(setup, state):
    repo, home = setup
    link = repo / "Tools" / "simulation" / "gz" / "worlds" / "duz_alan.sdf"
    link.unlink()
    if state == "broken":
        link.symlink_to(repo / "tez" / "sim" / "worlds" / "silindi.sdf")
    elif state == "real":
        link.write_text("PX4's own\n")
    entry = by_name(as_json(repo, home))["dünya duz_alan.sdf"]
    assert entry["status"] == {"missing": "error", "broken": "error", "real": "warning"}[state]
    assert entry["fix"][-1] == "sim_kur"


def test_a_post_file_in_romfs_is_an_error(setup):
    repo, home = setup
    romfs = repo / "ROMFS" / "px4fmu_common" / "init.d-posix" / "airframes" / "22001_gz_x500_kamera_35.post"
    romfs.symlink_to(repo / "tez" / "sim" / "airframes" / "22001_gz_x500_kamera_35.post")
    entry = by_name(as_json(repo, home))["airframe 22001_gz_x500_kamera_35.post"]
    assert entry["status"] == "error"
    assert "rm " in entry["fix"][-1] and entry["fix"][-1].endswith("22001_gz_x500_kamera_35.post")


def test_a_plugin_older_than_its_source_or_not_built(setup):
    repo, home = setup
    source = repo / "tez" / "sim" / "plugins" / "insan_hareket" / "InsanHareket.cpp"
    source.write_text("// changed\n")  # newer than the library now
    entry = by_name(as_json(repo, home))["eklenti insan_hareket"]
    assert entry["status"] == "warning" and "kaynaktan eski" in entry["text"]
    (repo / "build" / "tez_sim_plugins" / "insan_hareket" / "libInsanHareket.so").unlink()
    entry = by_name(as_json(repo, home))["eklenti insan_hareket"]
    assert entry["status"] == "error" and "derlenmemiş" in entry["text"]


def test_short_commands_of_a_worktree_are_shown_with_the_fix(tmp_path):
    """27.11: the short commands showed a git worktree, not the clone, and nobody saw it."""
    main = made_up_repo(tmp_path / "Autopilot")
    git("worktree", "add", "-q", "-b", "deney/x", str(tmp_path / "Autopilot-deney"), cwd=main)
    worktree = tmp_path / "Autopilot-deney"
    home = made_up_home(tmp_path / "home", worktree)
    result = check(main, home)
    assert result.returncode == 0  # a warning: the commands work, but run the code of the worktree
    assert f"uyarı {len(COMMANDS)} kısa komut bir worktree'yi gösteriyor: {worktree}" in result.stdout
    assert "find ~/.local/bin -lname '*/tez/sim/komutlar/*' -delete" in result.stdout
    entry = by_name(as_json(main, home))["kisa_komutlar"]
    assert entry["status"] == "warning"
    # one of them missing too: the same two lines set all of them up, they are not given twice
    (home / ".local" / "bin" / "sim_kare").unlink()
    missing = by_name(as_json(main, home))["kisa_komutlar"]
    assert missing["status"] == "error" and missing["fix"] == entry["fix"]
    (home / ".local" / "bin" / "sim_kare").symlink_to(worktree / "tez" / "sim" / "komutlar" / "sim_kare")
    assert entry["fix"][-2:] == [
        "find ~/.local/bin -lname '*/tez/sim/komutlar/*' -delete",
        f"bash {main}/tez/sim/kur.sh",
    ]
    # Run from the worktree, the same is said, and the main clone is named
    report = as_json(worktree, home)
    assert report["repo"]["worktree"] is True and report["repo"]["main"] == str(main)
    assert by_name(report)["kisa_komutlar"]["status"] == "warning"
    # a command of the worktree's branch that the main clone has not: no short command can show it yet
    stub = worktree / "tez" / "sim" / "komutlar" / "sim_yeni"
    stub.write_text("#!/usr/bin/env bash\n")
    entry = by_name(as_json(worktree, home))["kisa_komutlar"]
    assert entry["details"]["only_here"] == ["sim_yeni"] and entry["details"]["missing"] == []
    assert f"bash {worktree}/tez/sim/komutlar/sim_yeni" in entry["fix"]
    stub.unlink()
    # short commands of the main clone are what a worktree should have too
    made_up_home(tmp_path / "home2", main)
    assert by_name(as_json(worktree, tmp_path / "home2"))["kisa_komutlar"]["status"] == "ok"


def test_short_commands_that_are_missing_broken_or_shadowed(setup, tmp_path):
    repo, home = setup
    bin_folder = home / ".local" / "bin"
    (bin_folder / "sim_rota").unlink()
    (bin_folder / "sim_dur").unlink()
    (bin_folder / "sim_dur").symlink_to("/old/clone/tez/sim/komutlar/sim_dur")  # broken
    (bin_folder / "sim_kare").unlink()
    (bin_folder / "sim_kare").write_text("someone's own program\n")
    shadow = tmp_path / "shadow"
    shadow.mkdir()
    (shadow / "ozet").write_text("#!/bin/sh\n")
    (shadow / "ozet").chmod(0o755)
    result = check(repo, home, path=f"{shadow}:{bin_folder}:/usr/bin:/bin")
    assert result.returncode == 1
    checks = by_name(as_json(repo, home, path=f"{shadow}:{bin_folder}:/usr/bin:/bin"))
    entry = checks["kisa_komutlar"]
    assert entry["status"] == "error"
    assert entry["details"]["missing"] == ["sim_rota"] and entry["details"]["broken"] == ["sim_dur"]
    assert entry["details"]["not_links"] == ["sim_kare"]
    assert checks["kisa_komutlar_path"]["status"] == "warning"
    assert f"ozet: önce {shadow}/ozet çalışır" in checks["kisa_komutlar_path"]["text"]
    # the fix of a repository whose sim_kur is not a short command of it: kur.sh by its long path
    assert entry["fix"][-1] == "sim_kur"


def test_local_bin_not_on_the_path(setup):
    repo, home = setup
    entry = by_name(as_json(repo, home, path="/usr/bin:/bin"))["kisa_komutlar_path"]
    assert entry["status"] == "warning" and "PATH'te değil" in entry["text"]
    assert "source ~/.profile" in entry["fix"]


def test_the_pinned_versions_of_venv_tez(setup, tmp_path):
    repo, home = setup
    assert by_name(as_json(repo, home))["venv_tez"]["status"] == "ok"
    wrong = {**PINNED, "onnx": "1.18.0", "PyYAML": None}
    home2 = made_up_home(tmp_path / "home2", repo, wrong)
    entry = by_name(as_json(repo, home2))["venv_tez"]
    assert entry["status"] == "warning"
    assert "onnx: 1.17.0 bekleniyor, kurulu 1.18.0" in entry["text"]
    assert "PyYAML: 6.0.1 bekleniyor, kurulu değil" in entry["text"]
    assert entry["details"]["wrong"] == {"onnx": ["1.17.0", "1.18.0"], "PyYAML": ["6.0.1", None]}
    # no .venv-tez: how to make it, from VERSIONS.md
    shutil.rmtree(home2 / "Desktop")
    entry = by_name(as_json(repo, home2))["venv_tez"]
    assert entry["status"] == "warning" and "yok" in entry["text"]
    assert "python3 -m venv --system-site-packages ~/Desktop/Projects/Auto-Follow/.venv-tez" in entry["fix"]


def test_the_apt_pins_are_those_of_versions_md():
    text = (REPO / "tez" / "env" / "VERSIONS.md").read_text()
    assert "PyYAML **6.0.1**" in text and "PyGObject 3.48.2" in text


def write_session(home: Path, name: str, size: int) -> Path:
    log = home / ".gz" / "sim" / "log" / name / "state.tlog"
    log.parent.mkdir(parents=True)
    log.write_bytes(b"x" * size)
    return log


def test_the_gazebo_session_log_is_measured_and_nothing_is_deleted(setup, tmp_path):
    repo, home = setup
    entry = by_name(as_json(repo, home))["gazebo_kaydi"]
    assert entry["status"] == "ok" and entry["details"]["sessions"] == 0
    write_session(home, "2026-11-20T10:00:00.1", 3000)
    shared = write_session(home, "2026-11-28T04:25:01.8", 5000)
    trial = tmp_path / "trial_state.tlog"
    os.link(shared, trial)  # sim_kayit's hard link in a trial folder
    entry = by_name(as_json(repo, home))["gazebo_kaydi"]
    assert entry["status"] == "ok"
    details = entry["details"]
    assert details["sessions"] == 2 and details["bytes"] == 8000 and details["shared_bytes"] == 5000
    assert details["recorded"] == 2
    assert details["oldest"] == "2026-11-20T10:00:00.1" and details["newest"] == "2026-11-28T04:25:01.8"
    text = check(repo, home).stdout
    assert "✓ Gazebo oturum kaydı ~/.gz/sim/log: 0.0 MB, 2 oturum" in text


def test_a_large_gazebo_session_log_is_a_warning_that_deletes_nothing(setup):
    repo, home = setup
    write_session(home, "2026-11-28T04:25:01.8", 2000)
    # the limit [MB] can be made small for the test (the real one: 2000 MB)
    entry = by_name(as_json(repo, home, path=f"{home}/.local/bin:/usr/bin:/bin"))["gazebo_kaydi"]
    assert entry["status"] == "ok"
    result = subprocess.run(
        ["python3", "-B", str(repo / "tez" / "sim" / "kurulum_denetimi.py"), "--json", "--gazebo-esigi", "0.001"],
        env={"HOME": str(home), "PATH": f"{home}/.local/bin:/usr/bin:/bin"},
        capture_output=True,
        text=True,
    )
    entry = by_name(json.loads(result.stdout))["gazebo_kaydi"]
    assert entry["status"] == "warning"
    assert "silinmedi" in entry["text"]
    assert any("~/.gz/sim/log" in line for line in entry["fix"])
    assert (home / ".gz" / "sim" / "log" / "2026-11-28T04:25:01.8" / "state.tlog").exists()


def test_the_free_space_check_is_there(setup):
    repo, home = setup
    entry = by_name(as_json(repo, home))["disk"]
    assert entry["status"] in ("ok", "warning") and entry["details"]["free_bytes"] > 0


def test_the_help_of_sim_kur_names_the_check():
    text = (SIM / "komutlar" / "sim_kur").read_text()
    assert "sim_kur --denetle" in text


def test_kur_sh_checks_before_it_needs_a_build(setup):
    """--denetle runs also where kur.sh itself would stop (no PX4 build), and links nothing."""
    repo, home = setup
    shutil.rmtree(repo / "build" / "px4_sitl_default")
    result = check(repo, home)
    assert "Kurulum denetimi" in result.stdout and "PX4 henüz derlenmemiş (" not in result.stdout
